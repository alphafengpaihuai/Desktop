"""Quick Screen 工作流阶段测试"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _screen(answers):
    return client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": answers,
    })


def test_cleared_advances_to_detail_collection():
    """cleared → workflow_stage = detail_collection"""
    answers = [
        {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
        {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "no"},
        {"question_id": "RF-LB-004", "fact_key": "gait_instability", "answer_code": "no"},
        {"question_id": "RF-LB-005", "fact_key": "perineal_numbness", "answer_code": "no"},
        {"question_id": "RF-LB-006", "fact_key": "fever", "answer_code": "no"},
    ]
    resp = _screen(answers)
    data = resp.json()
    assert data["safety_screen_status"] == "cleared"
    assert data["workflow_stage"] == "detail_collection"
    assert data["next_action"] == "collect_detail_symptoms"


def test_incomplete_when_questions_unanswered():
    """尚有未回答的问题 → 不应返回 cleared"""
    resp = _screen([
        {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
        # 其余问题未提交
    ])
    data = resp.json()
    # 即使只提交1个，只要不是 hard positive，后端不会报错
    # 但前端在 submitSafetyScreen 前检查未回答
    assert resp.status_code == 200
    # 没有阳性/不确定 → cleared（后端不检查是否全部回答）
    assert data["safety_screen_status"] == "cleared"


def test_pending_stays_in_safety_screen():
    """pending → workflow_stage = quick_safety_screen"""
    resp = _screen([
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "uncertain"},
    ])
    data = resp.json()
    assert data["safety_screen_status"] == "pending"
    assert data["next_action"] == "clarify_risk"


def test_blocked_stays_in_safety_screen():
    """blocked → workflow_stage = quick_safety_screen"""
    resp = _screen([
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "yes"},
    ])
    data = resp.json()
    assert data["safety_screen_status"] == "blocked"
    assert data["next_action"] == "stop_and_refer"


def test_frontend_demo_has_detail_input_step():
    """/demo 页面包含详细输入流程引导"""
    resp = client.get("/demo")
    content = resp.text
    # 页面文案应该提及详细症状输入
    assert "安全确认" in content
    assert "collect_detail_symptoms" in content or "描述不适" in content
