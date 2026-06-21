"""步态/无力 onset 确认测试"""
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


def test_gait_yes_requires_onset_confirmation():
    """走路不稳 yes → 需要 onset 确认，不直接 P1"""
    answers = [
        {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
        {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "no"},
        {"question_id": "RF-LB-004", "fact_key": "gait_instability", "answer_code": "yes"},
        {"question_id": "RF-LB-005", "fact_key": "perineal_numbness", "answer_code": "no"},
        {"question_id": "RF-LB-006", "fact_key": "fever", "answer_code": "no"},
    ]
    resp = _screen(answers)
    data = resp.json()
    assert data["safety_screen_status"] == "pending"
    assert "gait_instability" in data["onset_confirmation_needed"]
    assert data["policy_decision"] is not None
    assert data["policy_decision"]["route"] == "pending_question"


def test_weakness_yes_requires_onset_confirmation():
    """无力 yes → 需要 onset 确认，不直接 P1"""
    answers = [
        {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
        {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "yes"},
        {"question_id": "RF-LB-004", "fact_key": "gait_instability", "answer_code": "no"},
        {"question_id": "RF-LB-005", "fact_key": "perineal_numbness", "answer_code": "no"},
        {"question_id": "RF-LB-006", "fact_key": "fever", "answer_code": "no"},
    ]
    resp = _screen(answers)
    data = resp.json()
    assert data["safety_screen_status"] == "pending"
    assert "progressive_weakness" in data["onset_confirmation_needed"]


def test_chronic_stable_gait_not_auto_p0():
    """长期稳定步态问题 → 不自动触发 P0 blocked"""
    # 长期稳定 = 没有 positive facts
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
    assert data["safety_screen_status"] != "blocked"


def test_new_onset_gait_pending_not_blocked():
    """新发进行性步态异常 → pending，由 /agent/assist 再次分流"""
    answers = [
        {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
        {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "no"},
        {"question_id": "RF-LB-004", "fact_key": "gait_instability", "answer_code": "yes"},
        {"question_id": "RF-LB-005", "fact_key": "perineal_numbness", "answer_code": "no"},
        {"question_id": "RF-LB-006", "fact_key": "fever", "answer_code": "no"},
    ]
    resp = _screen(answers)
    data = resp.json()
    assert data["safety_screen_status"] != "blocked"
    # gait onset confirmation → pending
    assert data["safety_screen_status"] == "pending"


def test_config_has_onset_fields():
    """配置文件中步态/无力有 onset 字段"""
    resp = client.get("/static/config/safety_screen_questions.json")
    data = resp.json()
    gait = [q for q in data["regions"]["low_back_leg"]["priority_questions"] if q["question_id"] == "RF-LB-004"][0]
    weak = [q for q in data["regions"]["low_back_leg"]["priority_questions"] if q["question_id"] == "RF-LB-003"][0]
    assert gait.get("needs_onset_confirmation") is True
    assert weak.get("needs_onset_confirmation") is True
    assert gait.get("risk_level") == "onset_confirm"
    assert weak.get("risk_level") == "onset_confirm"
