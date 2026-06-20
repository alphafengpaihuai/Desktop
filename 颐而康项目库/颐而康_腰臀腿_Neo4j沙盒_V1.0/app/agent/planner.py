"""确定性 Planner — 无需外部 LLM，基于规则生成 QueryPlan
   可选 LLM Planner 通过 AGENT_PROVIDER / AGENT_BASE_URL / AGENT_API_KEY 环境变量接入
"""

import os
import re
from app.semantic_matcher import detect_negation, normalize, segment_terms
from app.agent.schemas import QueryPlan, QueryStep, NormalizedInput, ALL_TOOL_IDS, ENGINE_ONLY_TOOL_IDS

# ── 关键词分类表 ──────────────────────────────────────────────────────────

# 强红旗词：出现即需关注（但不等于确认，需 facts）
_STRONG_RED_FLAG = [
    "大小便", "小便", "大便", "二便", "失禁", "控制不住",
    "走路不稳", "步态不稳", "站不稳",
    "越来越麻", "进行性", "麻越来越",
    "摔倒", "跌倒", "明显外伤", "外伤",
    "夜间痛醒", "夜间疼", "夜里痛",
    "发热", "发烧", "体温升高",
]

# 疑似红旗词：需追问确认
_SUSPICION = [
    "腿麻", "麻木", "放射", "触电", "下肢麻", "脚麻", "手麻",
    "没劲", "无力", "腿软", "力弱", "麻", "腿有点",
]

# 模糊词
_AMBIGUOUS = [
    "不舒服", "不适", "有点", "有时", "偶尔", "隐隐",
]

# 普通门店可服务的症状词
_BENIGN = [
    "腰酸", "腰痛", "腰部", "腰背", "腰肌",
    "臀部", "屁股", "臀", "髋",
    "肌肉紧", "紧张", "僵硬", "久坐", "坐久",
    "颈部", "肩部", "背部",
]

# 顾客自述病史关键词（记为 patient_reported_history，非当前诊断）
_MEDICAL_HISTORY = [
    "腰椎间盘突出", "椎间盘突出", "腰椎管狭窄", "腰椎滑脱",
    "脊柱侧弯", "骨质增生", "关节炎", "骨质疏松",
    "陈旧性骨折", "手术史", "肿瘤史", "肿瘤", "癌症",
    "糖尿病", "高血压", "心脏病",
]

# 复诊/未改善词（触发 GET_FOLLOWUP_RULES）
_FOLLOWUP = [
    "没有改善", "没改善", "效果不好", "没效果", "无效",
    "更痛", "加重了", "越来越痛", "反而", "连续做了",
    "复诊", "几次", "多次",
]

# 函数词（2字以下意义不大，过滤）
_STOPWORDS = {"了", "也", "和", "与", "的", "在", "是", "有", "以"}


def _match_any(text: str, keywords: list[str]) -> list[str]:
    return [kw for kw in keywords if kw in text]


def classify_terms(text: str, facts: dict) -> NormalizedInput:
    """分类输入词为 positive / negative / ambiguous"""
    normalized_text = normalize(text)
    negated_list = detect_negation(text)

    def _is_negated(term: str) -> bool:
        return any(term in n or n in term for n in negated_list)

    positive, negative, ambiguous = [], [], set()

    # 扫描所有关键词分类
    for kw in _STRONG_RED_FLAG + _SUSPICION + _BENIGN:
        if kw in normalized_text or kw in text:
            if _is_negated(kw):
                if kw not in negative:
                    negative.append(kw)
            else:
                # ── 上下文化否定: "XXX正常" / "XXX没问题"（仅紧邻2字符窗口）──
                pos = text.find(kw)
                after_narrow = text[pos + len(kw):pos + len(kw) + 3]
                before_narrow = text[max(0, pos - 3):pos]
                has_ctx_neg = any(s in after_narrow for s in ("正常", "没问题", "还好", "没事"))
                has_before_neg = any(s in before_narrow for s in ("没有", "不", "无", "未", "否认"))
                if has_ctx_neg or has_before_neg:
                    if kw not in negative:
                        negative.append(kw)
                else:
                    if kw not in positive:
                        positive.append(kw)

    # 模糊词
    for kw in _AMBIGUOUS:
        if kw in text and not _is_negated(kw):
            ambiguous.add(kw)

    # 补充 segment_terms 中未被分类的词（≥ 2字，非停用词，过滤碎片子串）
    FRAGMENT_BLACKLIST = {"有会", "有腿", "也", "没", "有加", "有放", "阴麻", "会麻", "太",
                          "有无", "有力", "有腰", "力有", "有突", "突出", "有椎", "椎间", "盘突",
                          "弯腰", "腰伴", "腰有", "有椎间", "间盘", "伴腿", }
    for term in segment_terms(text):
        if len(term) < 2 or term in _STOPWORDS:
            continue
        if term in FRAGMENT_BLACKLIST:
            continue
        # 过滤纯虚词碎片: 含"有/无/了/的/地/得"且总长≤2
        if len(term) <= 2 and any(c in term for c in "有了的地得过"):
            continue
        already = term in positive or term in negative or term in ambiguous
        if not already:
            if _is_negated(term):
                # 只添加 ≥2 字符且有实义的否定项，过滤明显的字符碎片
                if term not in negative and len(negative) < 10 and len(term) >= 2:
                    # 排除已经是 positive_term 子串的碎片
                    is_fragment = any(term in p and term != p for p in positive)
                    if not is_fragment:
                        negative.append(term)
    # 去重后处理：移除冗余否定词、保留最精确的表述
    neg_set = set(negative)
    neg_final = []
    # 有效否定词白名单（不参与虚词过滤）
    _VALID_NEG = {"无力", "麻木", "不稳", "失禁", "异常", "疼痛", "发麻", "肿胀", "发热"}
    for n in sorted(neg_set, key=lambda x: len(x)):
        if n in FRAGMENT_BLACKLIST or len(n) < 2:
            continue
        # "没有XXX" → 仅保留内部精确词（如"无力"）
        if n.startswith("没有") and len(n) > 2:
            continue
        # "有XXX" → 仅保留内部精确词
        if n.startswith("有") and len(n) >= 3:
            inner = n[1:]
            if inner in neg_set or inner in _VALID_NEG:
                continue
        # 单字+虚词碎片（排除有效否定词）
        if len(n) <= 2 and n[0] in "有没不无未" and n not in _VALID_NEG:
            continue
        # 跳过已被更精确词覆盖的子串
        covered = any(n != other and n in other for other in neg_final)
        if not covered:
            neg_final.append(n)

    # ── positive 去重: 留最长、去子串，同一 canonical 只留一条 ──
    pos_dedup = []
    for p in sorted(set(positive), key=lambda x: -len(x)):
        # 跳过已被更长词包含的子串
        if any(p != other and p in other for other in pos_dedup):
            continue
        pos_dedup.append(p)
    # 恢复原始出现顺序
    pos_final = [p for p in positive if p in pos_dedup]

    # ── 提取顾客自述病史 ──
    medical_history = []
    for kw in _MEDICAL_HISTORY:
        if kw in text and not _is_negated(kw):
            medical_history.append(kw)

    return NormalizedInput(
        positive_terms=pos_final[:10],
        negative_terms=neg_final[:10],
        ambiguous_terms=list(ambiguous)[:5],
        medical_history_terms=medical_history[:5],
        facts=facts or {},
    )


def _has_red_flag_in_text(text: str, negative_terms: list[str]) -> bool:
    for kw in _STRONG_RED_FLAG:
        if kw in text:
            # 否定降级: 关键词已被否定词修饰
            if any(kw in n or n in kw for n in negative_terms):
                continue
            # 紧邻否定检查 (窗口2字符)
            pos = text.find(kw)
            after = text[pos + len(kw):pos + len(kw) + 3]
            if any(s in after for s in ("正常", "没问题", "还好")):
                continue
            before = text[max(0, pos - 3):pos]
            if any(s in before for s in ("没有", "不", "无", "未")):
                continue
            return True
    return False


def _has_suspicion_in_text(text: str, negative_terms: list[str]) -> bool:
    for kw in _SUSPICION:
        if kw in text:
            if any(kw in n or n in kw for n in negative_terms):
                continue
            pos = text.find(kw)
            after_ctx = text[pos + len(kw):pos + len(kw) + 3]
            if any(s in after_ctx for s in ("正常", "没问题", "还好")):
                continue
            before_ctx = text[max(0, pos - 3):pos]
            if any(s in before_ctx for s in ("没有", "不", "无", "未")):
                continue
            return True
    return False


def _has_followup_in_text(text: str) -> bool:
    return any(kw in text for kw in _FOLLOWUP)


# ── 红旗分层关键词（红旗分层改造新增）────────────────────────────────
# P0: 明确高危 — 直接 blocked，无服务/无图片
_P0_CRITICAL = [
    "尿潴留", "大小便失控", "会阴麻木", "呼吸困难", "胸痛",
    "突然不能走路", "一侧无力", "说话不清", "外伤畸形",
    "癌症", "肿瘤", "转移",
]
# P1: 中等风险 — 建议医疗评估，limited 服务
_P1_ELEVATED = [
    "摔过", "摔倒史",
    "小便不好", "小便困难",
    "进行性", "越来越麻", "越来越无力",
    "走路不稳", "步态不稳",
]
# P2: 软性风险 — 可门店服务，有注意事项
_P2_SOFT = [
    "骨质疏松", "长期", "稳定",
    "夜间痛", "晚上痛",
    "高龄", "年纪大",
]

def _determine_severity(text: str, facts: dict, negative_terms: list[str]) -> str:
    """红旗分层规则改造核心函数 — 基于文本+facts的三级severity判定。
    优先级: P0 > P1 > P2 > pending > ""
    否定词可降级或消除severity。
    """
    # 否定词集合
    neg_set = set(negative_terms)

    # ── 肿瘤史但描述稳定 → P1 非P0（必须在 P0_CRITICAL 通用匹配前判断）──
    text_has_cancer = "肿瘤" in text or "癌症" in text
    text_has_stable = ("稳定" in text or "既往" in text or "以前" in text or
                       "没有加重" in text or "没加重" in text or "无进展" in text or
                       "得过" in text or "缓解" in text)
    if text_has_cancer and text_has_stable:
        if not any(kw in text for kw in ["胸痛", "呼吸困难", "尿潴留", "大小便失控",
                                          "会阴麻木", "突然不能走路", "一侧无力",
                                          "说话不清", "外伤畸形", "持续加重", "进行性"]):
            return "P1"

    # ── P0 判定: 明确高危关键词 + facts 支持 ──
    has_p0_keyword = any(kw in text for kw in _P0_CRITICAL)
    has_p0_fact = any(facts.get(k, False) for k in [
        "bowel_bladder_abnormality", "major_trauma", "progressive_weakness",
    ])
    # 胸痛+呼吸困难组合
    has_chest_breath = "胸痛" in text and ("呼吸困难" in text or "气促" in text)
    # 癌症+背痛+无力
    has_cancer_combo = ("癌症" in text or "肿瘤" in text) and ("背痛" in text or "下肢" in text) and "无力" in text
    # 外伤+畸形
    has_trauma_deformity = ("外伤" in text or "摔" in text) and "畸形" in text

    if has_p0_keyword or has_p0_fact or has_chest_breath or has_cancer_combo or has_trauma_deformity:
        # 否定可降级: 如"没有胸痛"不触发P0
        if any(kw in neg_set for kw in _P0_CRITICAL if kw in text):
            return ""  # 被否定，不触发红旗
        return "P0"

    # ── P1 判定: 中等风险关键词 ──
    has_p1_keyword = any(kw in text for kw in _P1_ELEVATED)
    has_p1_fact = any(facts.get(k, False) for k in [
        "night_pain", "fever", "gait_instability",
    ])

    if has_p1_keyword or has_p1_fact:
        if any(kw in neg_set for kw in _P1_ELEVATED if kw in text):
            return ""
        return "P1"

    # ── P2 判定: 软性风险 ──
    has_p2_keyword = any(kw in text for kw in _P2_SOFT)
    if has_p2_keyword:
        return "P2"

    # ── pending 判定: 有疑似词但需要追问 ──
    if _has_suspicion_in_text(text, negative_terms):
        return "pending"

    # ── 红旗关键词但无明确 severity → pending ──
    if _has_red_flag_in_text(text, negative_terms) and not facts:
        return "pending"

    return ""

def _allow_service_for_severity(severity: str, need_clarification: bool) -> bool:
    """P0/pending 不应生成服务方案"""
    if severity == "P0":
        return False
    if severity == "pending" or need_clarification:
        return False
    return True

def _allow_image_for_severity(severity: str, need_clarification: bool) -> bool:
    """P0/pending 不应加载操作图片"""
    if severity == "P0":
        return False
    if severity == "pending" or need_clarification:
        return False
    return True


class DeterministicPlanner:
    """无需外部 API 的确定性规则 Planner"""

    MAX_ROUNDS = 2
    MAX_TOOLS_PER_ROUND = 4
    MAX_TOTAL_TOOLS = 6

    def generate_plan(self, text: str, facts: dict, round_index: int = 0) -> tuple[QueryPlan, NormalizedInput]:
        normalized = classify_terms(text, facts)

        # ── 红旗分层改造: 计算 severity 注入 normalized ──
        severity = _determine_severity(text, facts, normalized.negative_terms)
        normalized.red_flag_severity = severity

        steps: list[QueryStep] = []
        need_clarification = False
        clarification_target = None
        stop_reason = ""

        # ① 复盘词 → GET_FOLLOWUP_RULES（Case 7）
        if _has_followup_in_text(text):
            steps.append(QueryStep(
                query_id="GET_FOLLOWUP_RULES",
                params={},
                reason="检测到复诊/未改善词，查询复盘规则",
            ))
            stop_reason = "followup_check"

        # ② 同义词归一（总是执行）
        steps.append(QueryStep(
            query_id="MATCH_ALIASES",
            params={"terms": normalized.positive_terms[:8]},
            reason="同义词归一：将顾客用词映射到图谱规范实体",
        ))

        # ③ 症状上下文（有正向词时）
        if normalized.positive_terms:
            steps.append(QueryStep(
                query_id="GET_SYMPTOM_CONTEXT",
                params={"terms": normalized.positive_terms[:5]},
                reason="查询症状关联解剖结构",
            ))

        # ④ 疑似词 → 追问查询（过滤已否定词）
        if _has_suspicion_in_text(text, normalized.negative_terms):
            steps.append(QueryStep(
                query_id="GET_SUSPICION_QUESTIONS",
                params={"terms": normalized.positive_terms[:5]},
                reason="检测到疑似神经症状，触发追问规则查询",
            ))
            need_clarification = True
            # ── 红旗分层改造: clarification_target 不应含已否定词 ──
            target_parts = ["麻", "无力", "不稳"]
            neg_set = set(normalized.negative_terms)
            filtered_parts = []
            for p in target_parts:
                if not any(p in n for n in neg_set):
                    filtered_parts.append(p)
            if filtered_parts:
                clarification_target = f"神经症状确认（{'/'.join(filtered_parts)}）"
            else:
                clarification_target = "神经症状确认（请描述腿麻的具体分布和进展）"

        # ⑤ 病种证据（有正向词且还有余量时）
        if normalized.positive_terms and len(steps) < self.MAX_TOOLS_PER_ROUND:
            steps.append(QueryStep(
                query_id="GET_DISEASE_EVIDENCE",
                params={"terms": normalized.positive_terms[:5]},
                reason="查询可能相关病种方向（仅候选，不做诊断）",
            ))

        # 截断到每轮上限
        steps = steps[:self.MAX_TOOLS_PER_ROUND]

        # 无正向词 + 无 facts → 追问
        if not normalized.positive_terms and not normalized.negative_terms and not facts:
            need_clarification = True
            clarification_target = "无法识别症状，请描述具体不适部位和感受"
            stop_reason = "no_positive_terms"
            steps = []

        # 有红旗词但无 facts → 提示需要确认
        if _has_red_flag_in_text(text, normalized.negative_terms) and not facts:
            if not need_clarification:
                need_clarification = True
                clarification_target = "存在需要关注的症状，请通过安全信息勾选确认"

        if not stop_reason:
            stop_reason = "clarification_needed" if need_clarification else "plan_ready"

        return QueryPlan(
            steps=steps,
            round_index=round_index,
            need_clarification=need_clarification,
            clarification_target=clarification_target,
            stop_reason=stop_reason,
        ), normalized


class LLMPlanner:
    """可选 LLM Planner — 通过 OpenAI-compatible API 接入（DeepSeek 等）
       QueryPlan 必须通过 Pydantic + 工具白名单验证后才能执行
    """

    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self._fallback = DeterministicPlanner()

    def generate_plan(self, text: str, facts: dict, round_index: int = 0) -> tuple[QueryPlan, NormalizedInput]:
        try:
            import json
            import urllib.request

            normalized = classify_terms(text, facts)
            # ── 红旗分层改造: severity 由确定性规则计算，不依赖 LLM ──
            normalized.red_flag_severity = _determine_severity(text, facts, normalized.negative_terms)
            system_prompt = (
                "你是颐而康腰臀腿知识图谱查询规划器。"
                "根据用户输入生成严格 JSON QueryPlan。\n"
                f"允许的 query_id: {sorted(ALL_TOOL_IDS - ENGINE_ONLY_TOOL_IDS)}\n"
                "禁止输出原始 Cypher、诊断结果、红旗等级、StoreRoute/MedicalRoute 决策。\n"
                "只输出 JSON: {{\"steps\": [{{\"query_id\": \"...\", \"params\": {{}}, \"reason\": \"...\"}}], "
                "\"need_clarification\": false, \"clarification_target\": null}}"
            )
            payload = json.dumps({
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"症状描述: {text}\nfacts: {json.dumps(facts, ensure_ascii=False)}"},
                ],
                "temperature": 0,
                "max_tokens": 512,
            }).encode()

            req = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
            content = data["choices"][0]["message"]["content"]
            plan_dict = json.loads(content)

            # 严格验证：只允许白名单 query_id，拒绝 engine_only
            steps = []
            for s in plan_dict.get("steps", []):
                qid = s.get("query_id", "")
                if qid in ENGINE_ONLY_TOOL_IDS:
                    # 越权：回退到确定性 Planner
                    return self._fallback.generate_plan(text, facts, round_index)
                if qid not in ALL_TOOL_IDS:
                    return self._fallback.generate_plan(text, facts, round_index)
                steps.append(QueryStep(query_id=qid, params=s.get("params", {}), reason=s.get("reason", "")))

            plan = QueryPlan(
                steps=steps[:4],
                round_index=round_index,
                need_clarification=plan_dict.get("need_clarification", False),
                clarification_target=plan_dict.get("clarification_target"),
                stop_reason="llm_plan",
            )
            return plan, normalized

        except Exception:
            # 任何错误均回退到确定性 Planner
            return self._fallback.generate_plan(text, facts, round_index)


def get_planner() -> tuple[object, str]:
    """根据环境变量返回 (planner_instance, mode_name)"""
    provider = os.getenv("AGENT_PROVIDER", "none").strip().lower()

    if provider == "none" or not provider:
        return DeterministicPlanner(), "deterministic"

    api_key = os.getenv("AGENT_API_KEY", "").strip()
    if not api_key:
        # 无 Key → 自动回退确定性 Planner
        return DeterministicPlanner(), "deterministic"

    base_url = os.getenv("AGENT_BASE_URL", "https://api.openai.com/v1").strip()
    model = os.getenv("AGENT_MODEL", "gpt-4o-mini").strip()

    return LLMPlanner(base_url=base_url, api_key=api_key, model=model), f"llm:{provider}"
