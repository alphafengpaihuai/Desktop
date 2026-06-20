"""技师百科追问单元测试（不需要 Neo4j）"""
import pytest
from pydantic import ValidationError
from unittest.mock import patch

from app.agent.schemas import KnowledgeAskRequest, InterruptType
from app.agent.knowledge import classify_interrupt, _extract_entities, _make_resume_token, get_resume_context


# ── 中断类型分类 ─────────────────────────────────────────────────────────────

def test_classify_knowledge_question():
    assert classify_interrupt("坐骨神经在哪里？") == InterruptType.KNOWLEDGE_QUESTION


def test_classify_why_question():
    assert classify_interrupt("为什么腰痛要问大小便？") == InterruptType.KNOWLEDGE_QUESTION


def test_classify_workflow_pause():
    assert classify_interrupt("暂停一下") == InterruptType.WORKFLOW_COMMAND


def test_classify_workflow_resume():
    assert classify_interrupt("继续原来的评估") == InterruptType.WORKFLOW_COMMAND


def test_classify_fact_update():
    assert classify_interrupt("刚才发现她有大小便问题") == InterruptType.CASE_FACT_UPDATE


def test_classify_fact_update_confirm():
    assert classify_interrupt("确认了，他有进行性无力") == InterruptType.CASE_FACT_UPDATE


# ── 实体提取 ─────────────────────────────────────────────────────────────────

def test_extract_entity_from_location_q():
    terms = _extract_entities("坐骨神经在哪里？")
    assert any("坐骨神经" in t or "坐骨" in t for t in terms), f"未提取到坐骨神经: {terms}"


def test_extract_multi_entities():
    terms = _extract_entities("梨状肌和神经根怎么区分？")
    assert len(terms) >= 1, "应提取至少 1 个实体词"


# ── resume token ─────────────────────────────────────────────────────────────

def test_resume_token_roundtrip():
    ctx = {"text": "腰酸", "facts": {"progressive_weakness": False}}
    token = _make_resume_token("sess-001", ctx)
    assert len(token) == 12
    recovered = get_resume_context(token)
    assert recovered is not None
    assert recovered["case_context"] == ctx


def test_resume_token_invalid_returns_none():
    result = get_resume_context("nonexistent-token-xyz")
    assert result is None


# ── Request Schema 边界 ──────────────────────────────────────────────────────

def test_knowledge_ask_request_valid():
    req = KnowledgeAskRequest(
        session_id="s1",
        question="坐骨神经在哪里？",
        current_case_context={"text": "腰酸"},
        role="technician",
    )
    assert req.question == "坐骨神经在哪里？"


def test_knowledge_ask_request_empty_question_rejected():
    with pytest.raises(ValidationError):
        KnowledgeAskRequest(question="", session_id="s1")


def test_knowledge_ask_request_extra_field_rejected():
    with pytest.raises(ValidationError):
        KnowledgeAskRequest(question="腰痛", cypher="MATCH (n) RETURN n")


# ── KnowledgeEngine 集成（mock Neo4j）────────────────────────────────────────

def test_engine_returns_data_gap_when_graph_empty():
    """当图谱查询无结果时应返回 data_gap，不编造答案"""
    from app.agent.knowledge import KnowledgeEngine
    engine = KnowledgeEngine()
    with patch("app.agent.knowledge.run_query", return_value=[]):
        req = KnowledgeAskRequest(question="坐骨神经在哪里？", session_id="s1")
        resp = engine.ask(req)
    assert resp.knowledge_card is not None
    assert resp.knowledge_card.data_gap is True
    assert resp.knowledge_card.not_diagnostic is True


def test_engine_workflow_command_returns_resume_token():
    from app.agent.knowledge import KnowledgeEngine
    engine = KnowledgeEngine()
    req = KnowledgeAskRequest(question="暂停一下", session_id="s1")
    resp = engine.ask(req)
    assert resp.interrupt_type == InterruptType.WORKFLOW_COMMAND
    assert resp.workflow_action == "pause"
    assert len(resp.resume_token) > 0


def test_engine_fact_update_sets_replan():
    from app.agent.knowledge import KnowledgeEngine
    engine = KnowledgeEngine()
    req = KnowledgeAskRequest(
        question="刚才发现她有大小便问题",
        session_id="s1",
        current_case_context={"bowel_bladder_abnormality": False},
    )
    resp = engine.ask(req)
    assert resp.interrupt_type == InterruptType.CASE_FACT_UPDATE
    assert resp.replan_required is True
    assert resp.updated_facts.get("bowel_bladder_abnormality") is True


def test_engine_knowledge_question_does_not_modify_facts():
    """knowledge_question 绝对不修改 updated_facts"""
    from app.agent.knowledge import KnowledgeEngine
    engine = KnowledgeEngine()
    with patch("app.agent.knowledge.run_query", return_value=[]):
        req = KnowledgeAskRequest(
            question="坐骨神经在哪里？",
            session_id="s1",
            current_case_context={"progressive_weakness": False},
        )
        resp = engine.ask(req)
    assert resp.updated_facts is None, "knowledge_question 不得修改 facts"
    assert resp.replan_required is False
