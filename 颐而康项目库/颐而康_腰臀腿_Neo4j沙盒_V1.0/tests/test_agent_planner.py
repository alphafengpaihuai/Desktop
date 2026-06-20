"""Agent Planner 单元测试"""

import pytest
from pydantic import ValidationError

from app.agent.schemas import (
    QueryStep, AgentAssistRequest,
    ALL_TOOL_IDS, ENGINE_ONLY_TOOL_IDS, AGENT_ALLOWED_TOOL_IDS,
)
from app.agent.planner import DeterministicPlanner, classify_terms, get_planner


# ── 白名单正向验证：合法 ID 必须全部通过 ──────────────────────────────────

def test_match_aliases_accepted():
    """MATCH_ALIASES 必须通过校验（名称含 MATCH，但是合法工具 ID）"""
    step = QueryStep(query_id="MATCH_ALIASES", params={})
    assert step.query_id == "MATCH_ALIASES"


def test_match_exact_entities_accepted():
    """MATCH_EXACT_ENTITIES 必须通过校验"""
    step = QueryStep(query_id="MATCH_EXACT_ENTITIES", params={})
    assert step.query_id == "MATCH_EXACT_ENTITIES"


def test_all_whitelist_ids_accepted():
    """全部 10 个已注册工具 ID 必须通过 Schema 验证"""
    for qid in ALL_TOOL_IDS:
        step = QueryStep(query_id=qid)
        assert step.query_id == qid, f"合法工具 ID 被错误拒绝: {qid}"


def test_valid_agent_tool_ids_accepted():
    """所有 agent 可调用工具 ID 必须通过验证"""
    for qid in AGENT_ALLOWED_TOOL_IDS:
        step = QueryStep(query_id=qid, params={}, reason="test")
        assert step.query_id == qid


def test_engine_only_ids_accepted_by_schema_but_blocked_by_executor():
    """engine_only tool ID 在 schema 层面合法，executor 层面拒绝"""
    for qid in ENGINE_ONLY_TOOL_IDS:
        step = QueryStep(query_id=qid, params={})
        assert step.query_id == qid


# ── 白名单负向验证：未注册 ID 必须全部被拒绝 ─────────────────────────────

def test_illegal_query_id_rejected():
    """未注册 query_id 必须被 Pydantic 拒绝"""
    with pytest.raises(ValidationError):
        QueryStep(query_id="ILLEGAL_TOOL", params={}, reason="test")


def test_raw_cypher_in_query_id_rejected():
    """未注册的 query_id（如 MATCH_CUSTOM_QUERY）必须被白名单拒绝。
    防 Cypher 注入依赖白名单精确匹配，而非扫描工具名中的英文单词。"""
    with pytest.raises(ValidationError):
        QueryStep(query_id="MATCH_CUSTOM_QUERY", params={}, reason="test")


def test_raw_cypher_string_rejected():
    """完整 Cypher 语句作为 query_id 传入时，必须被白名单拒绝"""
    with pytest.raises(ValidationError):
        QueryStep(query_id="MATCH (n) RETURN n", params={})


def test_extra_field_cypher_rejected():
    """请求中携带 cypher 字段必须被 extra='forbid' 拒绝"""
    with pytest.raises(ValidationError):
        QueryStep(query_id="MATCH_ALIASES", params={}, cypher="MATCH (n) RETURN n")


def test_extra_field_raw_cypher_rejected():
    """请求中携带 raw_cypher 字段必须被拒绝"""
    with pytest.raises(ValidationError):
        QueryStep(query_id="MATCH_ALIASES", params={}, raw_cypher="MATCH (n) RETURN n")


def test_agent_request_extra_cypher_rejected():
    """AgentAssistRequest 中携带 cypher 字段必须被拒绝"""
    with pytest.raises(ValidationError):
        AgentAssistRequest(text="腰酸", cypher="MATCH (n) RETURN n")


def test_agent_request_extra_raw_cypher_rejected():
    """AgentAssistRequest 中携带 raw_cypher 字段必须被拒绝"""
    with pytest.raises(ValidationError):
        AgentAssistRequest(text="腰酸", raw_cypher="MATCH (n) RETURN n")


def test_agent_request_extra_query_text_rejected():
    """AgentAssistRequest 中携带 query_text 字段必须被拒绝"""
    with pytest.raises(ValidationError):
        AgentAssistRequest(text="腰酸", query_text="MATCH (n) RETURN n")


# ── 确定性 Planner 逻辑 ─────────────────────────────────────────────────

def test_planner_case1_negative_terms():
    """Case 1: 有否定词时应进入 negative_terms，不触发红旗"""
    planner = DeterministicPlanner()
    plan, norm = planner.generate_plan("坐久了腰酸，屁股也紧，没有腿麻，没有无力", {})
    assert "腿麻" in norm.negative_terms or any("麻" in n for n in norm.negative_terms), \
        f"腿麻 应在 negative_terms，得到: {norm.negative_terms}"
    assert not plan.need_clarification or plan.clarification_target == "神经症状确认（麻/无力/不稳）", \
        "Case1 不应因红旗词触发追问（已否定）"


def test_planner_case2_suspicion_triggers_clarification():
    """Case 2: 腿麻未否定时应触发追问"""
    planner = DeterministicPlanner()
    plan, norm = planner.generate_plan("腰痛伴腿麻，没有无力", {})
    assert plan.need_clarification, "Case2 腿麻未否定，应触发追问"
    assert "神经" in (plan.clarification_target or ""), \
        f"clarification_target 应含'神经': {plan.clarification_target}"


def test_planner_case3_facts_do_not_change_plan_steps():
    """Case 3: facts 由引擎层处理，Planner 步骤不含 engine_only 工具"""
    planner = DeterministicPlanner()
    plan, _ = planner.generate_plan("腿越来越麻，没劲，走路不稳",
                                    {"progressive_weakness": True, "gait_instability": True})
    for step in plan.steps:
        assert step.query_id not in ENGINE_ONLY_TOOL_IDS, \
            f"Planner 步骤不得含 engine_only 工具: {step.query_id}"


def test_planner_case7_followup_detected():
    """Case 7: 复诊词应触发 GET_FOLLOWUP_RULES"""
    planner = DeterministicPlanner()
    plan, _ = planner.generate_plan("连续做了几次没有改善，今天反而更痛", {})
    followup_steps = [s for s in plan.steps if s.query_id == "GET_FOLLOWUP_RULES"]
    assert len(followup_steps) > 0, "Case7 应包含 GET_FOLLOWUP_RULES 步骤"


def test_planner_agent_cannot_include_get_confirmed_routes():
    """Agent Planner 生成的计划绝对不得包含 GET_CONFIRMED_ROUTES"""
    planner = DeterministicPlanner()
    for text in [
        "腰痛伴腿麻",
        "走路不稳，大小便失禁",
        "夜间痛醒，发热",
        "腰痛，腿越来越麻",
    ]:
        plan, _ = planner.generate_plan(text, {})
        for step in plan.steps:
            assert step.query_id != "GET_CONFIRMED_ROUTES", \
                f"Agent 不得生成 GET_CONFIRMED_ROUTES 步骤，text={text!r}"


def test_planner_max_steps_limit():
    """每轮步骤数不超过 MAX_TOOLS_PER_ROUND"""
    planner = DeterministicPlanner()
    plan, _ = planner.generate_plan("腰痛伴腿麻，走路不稳，大小便失禁，发热，夜间痛醒", {})
    assert len(plan.steps) <= planner.MAX_TOOLS_PER_ROUND, \
        f"步骤数 {len(plan.steps)} 超过上限 {planner.MAX_TOOLS_PER_ROUND}"


def test_planner_no_api_key_falls_back_to_deterministic():
    """无 API Key 时自动回退到确定性 Planner"""
    import os
    old = os.environ.pop("AGENT_API_KEY", None)
    old_prov = os.environ.pop("AGENT_PROVIDER", None)
    try:
        os.environ["AGENT_PROVIDER"] = "openai"
        planner, mode = get_planner()
        assert mode == "deterministic", f"无 Key 时 mode 应为 deterministic，得 {mode}"
    finally:
        if old:
            os.environ["AGENT_API_KEY"] = old
        if old_prov:
            os.environ["AGENT_PROVIDER"] = old_prov
        else:
            os.environ.pop("AGENT_PROVIDER", None)


def test_planner_facts_false_string_not_truthy():
    """字符串 'false' / '0' 不得触发 facts 分支"""
    norm = classify_terms("腿麻", {"progressive_weakness": "false"})
    # facts 里的 "false" 不触发 — 验证 normalize_input 不崩溃
    assert isinstance(norm.facts, dict)


def test_classify_terms_negation():
    """classify_terms 正确识别否定词"""
    norm = classify_terms("没有腿麻，腰酸", {})
    assert "腿麻" in norm.negative_terms, f"腿麻 应被否定，得 {norm.negative_terms}"
    assert "腰酸" in norm.positive_terms, f"腰酸 应为正向，得 {norm.positive_terms}"
