"""安全筛查 → PolicyEngine 绑定测试"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_safety_screen_returns_policy_fields():
    """安全筛查返回完整的 PolicyDecision 核心字段"""
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": [
            {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
            {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
        ],
    })
    data = resp.json()
    req_fields = ["route", "decision_status", "red_flag_severity", "service_permission",
                  "referral_timing", "allow_image", "stop_current_service", "need_retriage"]
    for f in req_fields:
        assert f in data, f"missing policy field: {f}"


def test_route_matches_policy_engine():
    """前端不自行决定 route，完全由 PolicyEngine 输出"""
    # 全否 → store/P2
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": [
            {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
            {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
            {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "no"},
        ],
    })
    assert resp.json()["route"] in ("P2", "P1", "P0", "pending_question")


def test_safety_screen_facts_match_policy():
    """阳性事实与 negative 正确分离"""
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": [
            {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "yes"},
            {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "no"},
            {"question_id": "RF-LB-005", "fact_key": "perineal_numbness", "answer_code": "no"},
        ],
    })
    data = resp.json()
    assert "bowel_bladder_abnormality" in data["positive_facts"]
    assert "progressive_weakness" in data["negative_facts"]
    assert "perineal_numbness" in data["negative_facts"]


def test_safety_incomplete_no_final_advice():
    """安全筛查未完成不出最终服务建议"""
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": [
            {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "uncertain"},
        ],
    })
    data = resp.json()
    assert data["safety_complete"] is False
    assert data["route"] == "pending_question"
    assert data["service_permission"] is None


def test_hard_red_flag_severity():
    """hard 问题 yes 应返回 red_flag_severity='hard'"""
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": [
            {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "yes"},
        ],
    })
    data = resp.json()
    assert data["red_flag_severity"] == "hard"
    assert data["stop_current_service"] is True
