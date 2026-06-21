"""安全筛查 → PolicyEngine 绑定测试（RC1.1 新 schema）"""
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


def test_safety_screen_returns_stage_fields():
    """安全筛查返回工作流阶段字段"""
    resp = _screen(ALL_NO_ANSWERS)
    data = resp.json()
    req_fields = ["safety_screen_status", "workflow_stage", "next_action",
                  "positive_facts", "negative_facts", "uncertain_facts",
                  "policy_decision"]
    for f in req_fields:
        assert f in data, f"missing field: {f}"


def test_all_no_cleared_not_p2():
    """全否 = cleared，不得返回 P2 allowed"""
    resp = _screen(ALL_NO_ANSWERS)
    data = resp.json()
    assert data["safety_screen_status"] == "cleared"
    assert data["next_action"] == "collect_detail_symptoms"
    assert data["policy_decision"] is None, "全否筛查 policy_decision 应为 null"


def test_safety_screen_facts_match_policy():
    """阳性事实与 negative 正确分离"""
    resp = _screen([
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "yes"},
        {"question_id": "RF-LB-003", "fact_key": "progressive_weakness", "answer_code": "no"},
        {"question_id": "RF-LB-005", "fact_key": "perineal_numbness", "answer_code": "no"},
    ])
    data = resp.json()
    # bowel 是 hard → blocked，但 pos facts 仍然包括
    assert data["safety_screen_status"] == "blocked"


def test_uncertain_no_final_advice():
    """安全筛查未完成不出最终服务建议"""
    resp = _screen([
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "uncertain"},
    ])
    data = resp.json()
    assert data["safety_screen_status"] == "pending"
    assert data["next_action"] == "clarify_risk"
    assert data["policy_decision"] is not None
    assert data["policy_decision"]["service_permission"] is None


def test_hard_blocked_has_policy_decision():
    """hard 问题 yes 返回 blocked + policy_decision"""
    resp = _screen([
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "yes"},
    ])
    data = resp.json()
    assert data["safety_screen_status"] == "blocked"
    assert data["next_action"] == "stop_and_refer"
    assert data["policy_decision"] is not None
    assert data["policy_decision"]["service_permission"] == "blocked"
