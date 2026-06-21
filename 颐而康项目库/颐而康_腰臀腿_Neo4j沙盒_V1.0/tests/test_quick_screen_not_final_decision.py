"""Quick Screen 不输出最终决策测试"""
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


def test_all_no_returns_cleared_not_p2_allowed():
    """全部 no → cleared + collect_detail_symptoms，不得 P2 allowed"""
    resp = _screen(ALL_NO_ANSWERS)
    data = resp.json()
    assert data["safety_screen_status"] == "cleared"
    assert data["next_action"] == "collect_detail_symptoms"
    assert data["workflow_stage"] == "detail_collection"
    assert data["policy_decision"] is None, "全否且无详细症状时 policy_decision 应为 null"


def test_all_no_without_detail_facts_no_p2():
    """全部 no 且无详细症状 → 不得 P2 allowed"""
    # 即使传更多 no，没有详细症状就不应有 final
    resp = _screen(ALL_NO_ANSWERS)
    data = resp.json()
    # 不应包含任何 final 权限字段
    assert data.get("route") is None or data.get("route") == ""
    assert data["policy_decision"] is None


def test_all_no_with_detail_facts_goes_through_agent():
    """全部 no + 完整详细事实 → 经过 /agent/assist 后才可 P2"""
    # 快速筛查只输出 cleared，最终决策由 /agent/assist 处理
    resp = _screen(ALL_NO_ANSWERS)
    data = resp.json()
    assert data["safety_screen_status"] == "cleared"
    # 确认 /agent/assist 仍可用
    agent_resp = client.post("/agent/assist", json={
        "text": "腰痛，坐久了酸，没有无力，大小便正常",
        "facts": {},
        "role": "technician",
    })
    assert agent_resp.status_code == 200
    agent_data = agent_resp.json()
    # /agent/assist 可以输出最终权限
    assert "service_permission" in agent_data


def test_blocked_does_not_show_technician_card():
    """筛查 blocked 时不生成技师卡/操作图"""
    resp = _screen([
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "yes"},
    ])
    data = resp.json()
    assert data["safety_screen_status"] == "blocked"
    # blocked 时 policy_decision 存在，但 allow_image 应为 False
    assert data["policy_decision"]["allow_image"] is False


def test_uncertain_no_final_advice():
    """不确定 → pending_question，不输出允许服务"""
    resp = _screen([
        {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
        {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "uncertain"},
    ])
    data = resp.json()
    assert data["safety_screen_status"] == "pending"
    assert data["next_action"] == "clarify_risk"
    assert data["safety_screen_status"] != "cleared"
