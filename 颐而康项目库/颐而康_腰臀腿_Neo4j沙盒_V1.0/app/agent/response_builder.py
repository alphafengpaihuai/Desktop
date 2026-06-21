"""结果卡构建器 — 从图谱检索结果生成顾客/技师双端输出卡
   PolicyEngine V1: 所有策略字段取自 PolicyDecision，不再自行判断 severity"""

from pathlib import Path
from app.agent.schemas import CustomerCard, TechnicianCard, TriggerPointImageInfo, NormalizedInput
from app.config import DANGEROUS_TECHNIQUES
from app.agent.image_retriever import get_primary_images_for_trigger_points
from knowledge_base.policy_engine import PolicyDecision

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
    policy: PolicyDecision,
) -> CustomerCard:
    """构建顾客沟通卡 - PolicyEngine V1: 所有安全提示来自 policy"""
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
        if any(n in name or name in n for n in neg_set if len(n) >= 2):
            continue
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

    # 需要追问的项
    need_to_ask = []
    for sr in retrieval.get("suspicion_rules", [])[:4]:
        name = sr.get("display_name", "")
        if name:
            need_to_ask.append(_scrub_customer(name))

    if need_clarification and clarification_target:
        need_to_ask.append(f"需确认：{_scrub_customer(clarification_target)}")

    # ── PolicyEngine V1: 安全提示从 policy 生成，不再手动判断 severity ──
    if policy.red_flag_severity == "P0":
        safety_message = "根据您描述的情况，建议您立即到医疗机构就诊，以确保安全。暂时无法为您提供门店服务。"
    elif policy.red_flag_severity == "P1":
        safety_message = "您的情况需要关注，建议到医疗机构做进一步评估后再决定是否适合门店服务。"
    elif policy.red_flag_severity == "pending" or need_clarification:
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
    policy: PolicyDecision,
) -> TechnicianCard:
    """构建技师判断参考卡 - PolicyEngine V1: 图片/卡片权限均取自 policy

    规则:
    - policy.allow_technician_card == False → 返回空卡
    - policy.max_technician_actions → 操作重点硬限制
    - policy.stop_conditions → 独立字段
    - policy.allow_image / allowed_image_types / max_images → 图片权限
    """

    # ── 空卡快速退出 ──
    if not policy.allow_technician_card:
        return TechnicianCard(
            possible_structures=[],
            assessment_focus=[],
            operation_focus=[],
            contraindication_reminders=[],
            review_required=[],
            stop_conditions=list(policy.stop_conditions),
            trigger_point_images=[],
        )

    # ── 可能相关结构 ──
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

    # ── 操作重点 ──
    operation_focus = []
    for dd in retrieval.get("disease_directions", [])[:3]:
        name = dd.get("display_name", "")
        if name:
            operation_focus.append(f"方向参考（仅候选，待复核）：{name}")
    for p in retrieval.get("prognosis", [])[:2]:
        name = p.get("display_name", "")
        if name:
            operation_focus.append(f"预后参考：{name}")

    # ── 禁忌提醒 ──
    contraindications = [f"禁止使用：{t}" for t in DANGEROUS_TECHNIQUES[:6]]

    # ── 待复核项 (从图谱) ──
    review_required = []
    for s in retrieval.get("possible_structures", []):
        if s.get("review_status") == "NEED_REVIEW":
            name = s.get("display_name", "")
            if name:
                review_required.append(f"{name} [NEED_REVIEW]")

    # ── PolicyEngine V1: 按 policy 分层提示 ──
    if policy.red_flag_severity == "P0":
        review_required.insert(0, "⛔ P0 明确高危：禁止门店操作，建议立即就医 [BLOCKED]")
    elif policy.red_flag_severity == "P1":
        review_required.insert(0, "⚠️ P1 风险升高：建议医疗评估后再操作，门店服务受限 [LIMITED]")
    elif policy.red_flag_severity == "P2":
        review_required.insert(0, "📋 P2 软性风险：可门店操作，注意观察 [OBSERVE]")
    elif has_confirmed_red_flag:
        review_required.append("⚠️ 已命中分流规则，建议转医疗评估后再操作 [NEED_REVIEW]")

    if facts.get("bowel_bladder_abnormality"):
        review_required.append("⚠️ 大小便异常：高度疑似马尾神经受压，禁止门店操作 [NEED_REVIEW]")

    if facts.get("major_trauma"):
        review_required.append("⚠️ 明显外伤史：需先影像排除骨折 [NEED_REVIEW]")

    # ── PolicyEngine V1: 图片权限只取自 policy ──
    trigger_images: list[TriggerPointImageInfo] = []
    if policy.allow_image:
        imgs = _get_trigger_point_images(retrieval)
        # 按 allowed_image_types 过滤
        filtered = _filter_images_by_type(imgs, policy.allowed_image_types)
        trigger_images = filtered[:policy.max_images]

    return TechnicianCard(
        possible_structures=possible_structures[:policy.max_technician_actions],
        assessment_focus=assessment_focus[:policy.max_technician_actions],
        operation_focus=operation_focus[:policy.max_technician_actions],
        contraindication_reminders=contraindications[:policy.max_technician_actions],
        review_required=review_required[:policy.max_technician_actions],
        stop_conditions=list(policy.stop_conditions),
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


def _filter_images_by_type(images: list[TriggerPointImageInfo], allowed_types: list[str]) -> list[TriggerPointImageInfo]:
    """按 policy.allowed_image_types 过滤图片"""
    if not allowed_types or "operation" in allowed_types:
        return images  # 全量通过
    # 只允许 neutral 类型时过滤 operation 类型
    # 当前 TriggerPointImageInfo 无 type 字段，通过 url 关键词推断
    neutral_keywords = ["neutral", "silhouette", "轮廓", "中性", "placeholder"]
    if "neutral" in allowed_types and "operation" not in allowed_types:
        return [img for img in images if any(kw in img.url.lower() for kw in neutral_keywords)]
    return images


def build_route_summary(
    retrieval: dict,
    facts: dict,
    warnings: list[str],
    policy: PolicyDecision,
) -> tuple[list[str], list[str], list[str], list[str]]:
    """构建分流路由 + 服务清单 — PolicyEngine V1: 只消费 policy"""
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

    # ── PolicyEngine V1: policy.service_permission 决策 ──
    if policy.service_permission is None:
        # pending_question: service_permission=null, 不生成服务卡
        allowed_services = []
        extra_warnings.append("📋 等待追问确认，暂不生成服务推荐")
        return store_routes, medical_routes, allowed_services, extra_warnings

    if policy.service_permission == "blocked":
        store_routes = []
        allowed_services = []
        if not medical_routes:
            medical_routes = ["紧急医疗评估（禁止门店操作）"]
        extra_warnings.append(f"⛔ {policy.service_block_reason}")
        return store_routes, medical_routes, allowed_services, extra_warnings

    # ── allow / limited: 生成服务，危险服务双重过滤 ──
    for svc in retrieval.get("allowed_services", []):
        name = svc.get("display_name", "")
        if name and not _is_dangerous(name):
            allowed_services.append(name)

    if policy.service_permission == "limited":
        allowed_services = allowed_services[:3]
        extra_warnings.append(f"⚠️ {policy.service_block_reason}")

    # ── facts 层补充阻断 ──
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
