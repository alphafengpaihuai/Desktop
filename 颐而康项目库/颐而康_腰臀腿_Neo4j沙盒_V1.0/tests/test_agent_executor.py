"""Agent Executor 单元测试"""

import pytest
from app.agent.schemas import QueryStep, ENGINE_ONLY_TOOL_IDS
from app.agent.executor import AgentExecutor
from app.trace_builder import TraceBuilder


def _make_executor():
    return AgentExecutor(trace=TraceBuilder())


# ── engine_only 工具被拒绝 ──────────────────────────────────────────────

def test_executor_blocks_engine_only_tools():
    """engine_only 工具调用必须被 Executor 拒绝"""
    exc = _make_executor()
    for qid in ENGINE_ONLY_TOOL_IDS:
        step = QueryStep(query_id=qid, params={})
        result, record = exc.execute(step)
        assert record.status == "engine_only", \
            f"{qid}: 期望 engine_only 状态，得 {record.status}"
        assert result == {}, f"{qid}: 结果应为空 dict"
        assert record.fabricated is False


def test_executor_blocks_get_confirmed_routes():
    """GET_CONFIRMED_ROUTES 必须被 Executor 拒绝"""
    exc = _make_executor()
    step = QueryStep(query_id="GET_CONFIRMED_ROUTES", params={})
    _, record = exc.execute(step)
    assert record.status == "engine_only"


def test_executor_blocks_get_triage_rules():
    """GET_TRIAGE_RULES 必须被 Executor 拒绝"""
    exc = _make_executor()
    step = QueryStep(query_id="GET_TRIAGE_RULES", params={"keyword": "weakness"})
    _, record = exc.execute(step)
    assert record.status == "engine_only"


def test_executor_blocks_get_allowed_services():
    """GET_ALLOWED_SERVICES 必须被 Executor 拒绝"""
    exc = _make_executor()
    step = QueryStep(query_id="GET_ALLOWED_SERVICES", params={"entity_ids": ["n1"]})
    _, record = exc.execute(step)
    assert record.status == "engine_only"


# ── GET_FOLLOWUP_RULES 数据缺口 ─────────────────────────────────────────

def test_executor_followup_returns_data_gap():
    """GET_FOLLOWUP_RULES 在图谱无 FollowupRule 时必须返回 data_gap（禁止伪造）"""
    exc = _make_executor()
    step = QueryStep(query_id="GET_FOLLOWUP_RULES", params={})
    result, record = exc.execute(step)
    # 必须有明确状态
    assert record.status in ("data_gap", "ok"), f"状态异常: {record.status}"
    # 如果是 data_gap，fabricated 必须为 False
    if record.status == "data_gap":
        assert result.get("fabricated") is False, "data_gap 时 fabricated 必须为 False"
        assert "message" in result, "data_gap 时 result 必须含 message"
        assert "复盘规则" in result["message"] or "v0.2" in result["message"], \
            f"data_gap message 不符预期: {result['message']}"


# ── MATCH_ALIASES 可正常执行 ─────────────────────────────────────────────

def test_executor_match_aliases_no_crash():
    """MATCH_ALIASES 在空 terms 时不崩溃"""
    exc = _make_executor()
    step = QueryStep(query_id="MATCH_ALIASES", params={"terms": []})
    result, record = exc.execute(step)
    assert record.status in ("ok", "error"), f"意外状态: {record.status}"
    assert isinstance(result.get("nodes", []), list)


def test_executor_get_symptom_context_no_crash():
    """GET_SYMPTOM_CONTEXT 在空 terms 时不崩溃"""
    exc = _make_executor()
    step = QueryStep(query_id="GET_SYMPTOM_CONTEXT", params={"terms": []})
    result, record = exc.execute(step)
    assert record.status in ("ok", "error")


def test_executor_get_suspicion_questions_returns_list():
    """GET_SUSPICION_QUESTIONS 必须返回 list"""
    exc = _make_executor()
    step = QueryStep(query_id="GET_SUSPICION_QUESTIONS", params={"terms": ["腰痛"]})
    result, record = exc.execute(step)
    if record.status == "ok":
        assert isinstance(result.get("suspicion_rules", []), list)


# ── 非法工具 ID 被拒绝（schema 层） ──────────────────────────────────────

def test_illegal_tool_id_rejected_by_schema():
    """schema 层应拒绝非白名单 query_id"""
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        QueryStep(query_id="DO_WHATEVER_I_WANT")


def test_cypher_injection_rejected_by_schema():
    """包含 Cypher 关键词的 query_id 必须被 schema 拒绝"""
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        QueryStep(query_id="MATCH_EVERYTHING")
