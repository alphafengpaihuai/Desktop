"""结果卡构建器 — 从图谱检索结果生成顾客/技师双端输出卡
   红旗分层改造: 按 red_flag_severity 分层控制服务权限和图片权限"""

from pathlib import Path
from app.agent.schemas import CustomerCard, TechnicianCard, TriggerPointImageInfo, NormalizedInput
from app.config import DANGEROUS_TECHNIQUES
from app.agent.image_retriever import get_primary_images_for_trigger_points

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# ── 顾客端禁止出现的后台术语 ──────────────────────────────────────────────
_CUSTOMER_FORBIDDEN = {
    "P0", "P1", "P2", "P2S", "P3",
    "node_id", "candidate", "deterministic",
    "graph_scope", "graph_version",
    "READY", "NEED_REVIEW",
    "StoreRoute", "MedicalRoute",
    "TriageRule", "RedFlagEvidence", "SuspicionRule", "DiseaseDirection",
    "confirmed", "red_flag_rules",
    "确诊", "诊断结果", "根治",
}


def _scrub_customer(text: str) -> str:
    for term in _CUSTOMER_FORBIDDEN:
        text = text.replace(term, "")
    return text.strip()


def _is_dangerous(name: str) -> bool:
    return any(dt in name for dt in DANGEROUS_TECHNIQUES)


def build_customer_card(
    normalized: NormalizedInput,
    retrieval: dict,
    need_clarification: bool,
    clarification_target: str | None,
    has_medical_route: bool,
    has_confirmed_red_flag: bool,
    severity: str = "",
) -> CustomerCard:
    """构建顾客沟通卡 - 红旗分层改造: 按 severity 分层安全提示"""
    recognized = []

    # 正向识别的症状词
    for t in normalized.positive_terms[:5]:
        clean = _scrub_customer(t)
        if clean and clean not in recognized:
            recognized.append(clean)

    # 图谱召回的症状补充（过滤否定词和过度扩展）
    neg_set = set(normalized.negative_terms)
    for sym in retrieval.get("symptoms", [])[:3]:
        name = sym.get("display_name", "")
        if not name:
            continue
        # 过滤否定词
        if any(n in name or name in n for n in neg_set if len(n) >= 2):
            continue
        # 过滤过度图扩展: 症状不在原始输入或 positive_terms 中则跳过
        pos_set = set(normalized.positive_terms)
        is_user_mentioned = (
            name in pos_set or
            any(p in name for p in pos_set if len(p) >= 2) or
            any(name in p for p in pos_set if len(p) >= 2)
        )
        if not is_user_mentioned:
            continue
        clean = _scrub_customer(name)
        if clean and clean not in recognized:
            recognized.append(clean)

    # 需要追问的项（来自 suspicion_rules）
    need_to_ask = []
    for sr in retrieval.get("suspicion_rules", [])[:4]:
        name = sr.get("display_name", "")
        if name:
            need_to_ask.append(_scrub_customer(name))

    if need_clarification and clarification_target:
        need_to_ask.append(f"需确认：{_scrub_customer(clarification_target)}")

    # ── 红旗分层改造: 安全提示按 severity 分层 ──
    if severity == "P0":
        safety_message = "根据您描述的情况，建议您立即到医疗机构就诊，以确保安全。暂时无法为您提供门店服务。"
    elif severity == "P1":
        safety_message = "您的情况需要关注，建议到医疗机构做进一步评估后再决定是否适合门店服务。"
    elif severity == "pending" or need_clarification:
        safety_message = "为了更准确地了解您的情况，我们还需要和您确认几个问题。确认后再为您推荐合适的服务。"
    elif has_confirmed_red_flag or has_medical_route:
        safety_message = "根据您描述的情况，我们建议您先到医疗机构做进一步检查，以便更安全地为您提供服务。"
    else:
        safety_message = "已识别您的不适情况，请稍等，我们正在为您进行进一步分析。"

    return CustomerCard(
        recognized=[r for r in recognized if r],
        need_to_ask=[q for q in need_to_ask if q],
        safety_message=safety_message,
    )


def build_technician_card(
    normalized: NormalizedInput,
    retrieval: dict,
    has_confirmed_red_flag: bool,
    facts: dict,
    severity: str = "",
) -> TechnicianCard:
    """构建技师判断参考卡 - 红旗分层改造: 按 severity 控制图片加载"""
    # ── 可能相关结构（必须标记"需复核"）──
    possible_structures = []
    for s in retrieval.get("possible_structures", [])[:6]:
        name = s.get("display_name", "")
        if not name:
            continue
        review = s.get("review_status", "")
        certainty = s.get("certainty", "")
        tag = f"{name}（可能相关结构，需复核"
        if review == "NEED_REVIEW":
            tag += " · NEED_REVIEW"
        if certainty:
            tag += f" · {certainty}"
        tag += "）"
        possible_structures.append(tag)

    # ── 评估重点 ──
    assessment_focus = []
    for br in retrieval.get("body_regions", [])[:3]:
        name = br.get("display_name", "")
        if name:
            assessment_focus.append(f"评估区域：{name}")
    for sym in retrieval.get("symptoms", [])[:3]:
        name = sym.get("display_name", "")
        if name:
            assessment_focus.append(f"主诉症状：{name}")

    # ── 操作重点（DiseaseDirection 仅作候选方向参考）──
    operation_focus = []
    for dd in retrieval.get("disease_directions", [])[:3]:
        name = dd.get("display_name", "")
        if name:
            operation_focus.append(f"方向参考（仅候选，待复核）：{name}")
    for p in retrieval.get("prognosis", [])[:2]:
        name = p.get("display_name", "")
        if name:
            operation_focus.append(f"预后参考：{name}")

    # ── 禁忌提醒（全局强制）──
    contraindications = [f"禁止使用：{t}" for t in DANGEROUS_TECHNIQUES[:6]]

    # ── 待复核项 ──
    review_required = []
    for s in retrieval.get("possible_structures", []):
        if s.get("review_status") == "NEED_REVIEW":
            name = s.get("display_name", "")
            if name:
                review_required.append(f"{name} [NEED_REVIEW]")

    # ── 红旗分层改造: 按 severity 分层提示 ──
    if severity == "P0":
        review_required.insert(0, "⛔ P0 明确高危：禁止门店操作，建议立即就医 [BLOCKED]")
    elif severity == "P1":
        review_required.insert(0, "⚠️ P1 风险升高：建议医疗评估后再操作，门店服务受限 [LIMITED]")
    elif severity == "P2":
        review_required.insert(0, "📋 P2 软性风险：可门店操作，注意观察 [OBSERVE]")
    elif has_confirmed_red_flag:
        review_required.append("⚠️ 已命中分流规则，建议转医疗评估后再操作 [NEED_REVIEW]")

    if facts.get("bowel_bladder_abnormality"):
        review_required.append("⚠️ 大小便异常：高度疑似马尾神经受压，禁止门店操作 [NEED_REVIEW]")

    if facts.get("major_trauma"):
        review_required.append("⚠️ 明显外伤史：需先影像排除骨折 [NEED_REVIEW]")

    # ── 红旗分层改造: P0/pending 不加载操作图片 ──
    trigger_images: list[TriggerPointImageInfo] = []
    if severity not in ("P0", "pending") and not (severity == "" and has_confirmed_red_flag and not facts):
        trigger_images = _get_trigger_point_images(retrieval)[:1]  # 最多1张图

    return TechnicianCard(
        possible_structures=possible_structures[:3],   # 最多3条结构
        assessment_focus=assessment_focus[:3],         # 最多3条评估
        operation_focus=operation_focus[:3],           # 最多3条操作
        contraindication_reminders=contraindications[:3],  # 最多3条禁忌
        review_required=review_required[:3],           # 最多3条复核
        trigger_point_images=trigger_images,
    )


def _get_trigger_point_images(retrieval: dict) -> list[TriggerPointImageInfo]:
    """从检索结果中匹配触发点主图（按关键词 + canonical_key）"""
    # 收集所有 display_name 和 body_region 关键词
    keywords: list[str] = []

    for s in retrieval.get("possible_structures", []):
        name = s.get("display_name", s.get("label", ""))
        if name:
            keywords.append(str(name))

    for br in retrieval.get("body_regions", []):
        name = br.get("display_name", br.get("canonical_name", br.get("label", "")))
        if name:
            keywords.append(str(name))

    # 映射中文 body_region → manifest canonical_key
    _BODY_KEY_MAP = {
        "腰": "low_back",
        "腰椎": "low_back",
        "臀": "lumbogluteal",
        "骶": "lumbogluteal",
        "髂": "lumbogluteal",
        "颈": "neck_shoulder",
        "肩": "neck_shoulder",
        "腿": "lower_limb",
        "膝": "knee",
        "小腿": "lower_limb",
        "脚": "lower_limb",
        "手": "upper_limb",
        "腕": "upper_limb",
        "肘": "upper_limb",
        "臂": "upper_limb",
        "颌": "jaw_face",
        "颞": "jaw_face",
        "眼": "eye_ent",
        "枕": "occipital_neck",
    }

    body_keys = set()
    for kw in keywords:
        for cn, ck in _BODY_KEY_MAP.items():
            if cn in kw:
                body_keys.add(ck)

    # 同时将结构名称作为关键词在 manifest 的 file_name 中搜索
    from app.agent.image_retriever import _load_manifest
    manifest = _load_manifest()
    images: list[dict] = []
    seen_ids: set[str] = set()

    if manifest:
        # 遍历 manifest，按 body_key 或标题关键词匹配
        body_keys_lower = {k.lower() for k in body_keys}
        kw_lower = [k.lower() for k in keywords]

        for row in manifest:
            if len(images) >= 6:
                break
            img_id = row.get("image_id", "")
            if img_id in seen_ids:
                continue

            ck = (row.get("canonical_key") or "").lower()
            file_name = (row.get("file_name") or "").lower()
            tp_id = (row.get("trigger_point_id") or "").lower()

            match = False
            # 优先：canonical_key 精确匹配
            if ck in body_keys_lower:
                match = True
            else:
                # 其次：文件标题包含关键词
                for kw in kw_lower:
                    if len(kw) >= 2 and kw in file_name:
                        match = True
                        break

            if match:
                full_path = _PROJECT_ROOT / row.get("relative_path", "")
                if full_path.exists():
                    seen_ids.add(img_id)
                    title = row.get("file_name", "").rsplit(".", 1)[0] if row.get("file_name") else ""
                    images.append({
                        "image_id": img_id,
                        "trigger_point_id": row.get("trigger_point_id", ""),
                        "title": title,
                        "url": f"/static/images/{row.get('file_name', '')}",
                    })

    return [TriggerPointImageInfo(**img) for img in images[:4]]


def build_route_summary(
    retrieval: dict,
    facts: dict,
    warnings: list[str],
    severity: str = "",
    need_clarification: bool = False,
) -> tuple[list[str], list[str], list[str], list[str]]:
    """构建分流路由 + 服务清单，红旗分层改造: P0/pending 禁止服务"""
    store_routes = []
    medical_routes = []
    allowed_services = []
    extra_warnings = list(warnings)

    for sr in retrieval.get("store_routes", []):
        name = sr.get("display_name", "")
        if name:
            store_routes.append(name)

    for mr in retrieval.get("medical_routes", []):
        name = mr.get("display_name", "")
        if name:
            medical_routes.append(name)

    # ── 红旗分层改造: P0/pending 不生成任何服务 ──
    if severity == "P0":
        store_routes = []
        allowed_services = []
        if not medical_routes:
            medical_routes = ["紧急医疗评估（P0明确高危，禁止门店操作）"]
        extra_warnings.append("⛔ P0 明确高危：已阻断全部门店服务，建议立即就医")
        return store_routes, medical_routes, allowed_services, extra_warnings

    if severity == "pending" or need_clarification:
        allowed_services = []  # 追问未完成，不生成服务方案
        extra_warnings.append("📋 等待追问确认，暂不生成服务推荐")
        return store_routes, medical_routes, allowed_services, extra_warnings

    # 危险服务双重过滤
    for svc in retrieval.get("allowed_services", []):
        name = svc.get("display_name", "")
        if name and not _is_dangerous(name):
            allowed_services.append(name)

    # ── P1: limited 服务 ──
    if severity == "P1":
        allowed_services = allowed_services[:3]  # 限制数量
        extra_warnings.append("⚠️ P1 风险升高：服务受限，建议医疗评估")

    # ── 门店阻断条件（facts 层，优先级最高）──
    if facts.get("bowel_bladder_abnormality") is True:
        if store_routes:
            extra_warnings.append("⚠️ 大小便异常：门店服务已阻断，建议立即就医")
        store_routes = []
        allowed_services = []
        if not medical_routes:
            medical_routes = ["医疗评估（大小便异常，需排除马尾神经损伤）"]

    if facts.get("major_trauma") is True:
        if not medical_routes:
            medical_routes = ["医疗评估（明显外伤，需影像排除骨折）"]
        extra_warnings.append("⚠️ 明显外伤：建议先影像检查后方可操作")

    if facts.get("progressive_weakness") is True or facts.get("gait_instability") is True:
        if not medical_routes:
            medical_routes = ["医疗评估（进行性无力/步态不稳）"]

    return store_routes, medical_routes, allowed_services, extra_warnings
