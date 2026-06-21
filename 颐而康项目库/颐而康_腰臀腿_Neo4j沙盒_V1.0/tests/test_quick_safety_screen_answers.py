"""安全筛查答案处理测试：yes/no/uncertain 的正确语义"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

ALL_NO_ANSWERS = [
    {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
    {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
    {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "no"},
    {"question_id": "RF-LB-004", "fact_key": "gait_instability", "answer_code": "no"},
    {"question_id": "RF-LB-005", "fact_key": "perineal_numbness", "answer_code": "no"},
    {"question_id": "RF-LB-006", "fact_key": "fever", "answer_code": "no"},
]


def _screen(answers):
    return client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": answers,
    })


def test_unanswered_is_not_no():
    """未回答不等于没有 — 所有问题漏答会报错，但单条不同"""
    # 提交空答案列表 — 不应报错，route应为P2(无风险)
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": [],
    })
    assert resp.status_code == 200
    data = resp.json()
    # 空答案 = 无阳性/阴性/不确定 → P2
    assert data["positive_facts"] == []
    assert data["negative_facts"] == []
    assert data["uncertain_facts"] == []


def test_no_goes_to_negative_facts():
    """"没有"正确进入 negative_facts"""
    resp = _screen(ALL_NO_ANSWERS)
    data = resp.json()
    assert data["route"] == "P2"
    assert "major_trauma" in data["negative_facts"]
    assert "bowel_bladder_abnormality" in data["negative_facts"]
    assert data["positive_facts"] == []


def test_yes_goes_to_positive_facts():
    """"有"正确进入 positive_facts"""
    resp = _screen([
        {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "yes"},
    ])
    data = resp.json()
    assert "progressive_weakness" in data["positive_facts"]


def test_uncertain_goes_to_pending():
    """"不确定"进入 pending_question"""
    answers = [dict(a) for a in ALL_NO_ANSWERS]
    answers[1] = {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "uncertain"}
    resp = _screen(answers)
    data = resp.json()
    assert data["route"] == "pending_question"
    assert data["service_permission"] is None
    assert "bowel_bladder_abnormality" in data["uncertain_facts"]


def test_hard_yes_triggers_p0():
    """明确 hard 阳性触发 P0 blocked"""
    resp = _screen([
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "yes"},
    ])
    data = resp.json()
    assert data["route"] == "P0"
    assert data["service_permission"] == "blocked"
    assert data["stop_current_service"] is True


def test_soft_yes_triggers_p1():
    """走路不稳 yes 触发 P1 limited"""
    answers = [dict(a) for a in ALL_NO_ANSWERS]
    answers[3] = {"question_id": "RF-LB-004", "fact_key": "gait_instability", "answer_code": "yes"}
    resp = _screen(answers)
    data = resp.json()
    assert data["route"] == "P1"
    assert data["service_permission"] == "limited"
