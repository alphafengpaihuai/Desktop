"""安全筛查配置加载测试"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_config_json_served():
    """配置文件可通过 /static 访问"""
    resp = client.get("/static/config/safety_screen_questions.json")
    assert resp.status_code == 200
    data = resp.json()
    assert "regions" in data
    assert "low_back_leg" in data["regions"]


def test_low_back_leg_has_6_priority_questions():
    """腰臀腿首屏应有 6 个安全问题"""
    resp = client.get("/static/config/safety_screen_questions.json")
    data = resp.json()
    pq = data["regions"]["low_back_leg"]["priority_questions"]
    assert len(pq) == 6, f"expected 6 priority questions, got {len(pq)}"


def test_questions_have_required_fields():
    """每个问题包含必需字段"""
    resp = client.get("/static/config/safety_screen_questions.json")
    data = resp.json()
    pq = data["regions"]["low_back_leg"]["priority_questions"]
    required = ["question_id", "display_text", "fact_key", "answer_options", "priority", "policy_input_key", "enabled"]
    for q in pq:
        for field in required:
            assert field in q, f"question {q.get('question_id')} missing {field}"


def test_hard_questions_have_confirm_on_yes():
    """hard 风险问题应设置 confirm_on_yes"""
    resp = client.get("/static/config/safety_screen_questions.json")
    data = resp.json()
    pq = data["regions"]["low_back_leg"]["priority_questions"]
    hard_qs = [q for q in pq if q.get("risk_level") == "hard"]
    for q in hard_qs:
        assert q.get("confirm_on_yes") in (True, False), f"hard question {q['question_id']} must have confirm_on_yes"


def test_config_answer_labels():
    """配置包含答案标签映射"""
    resp = client.get("/static/config/safety_screen_questions.json")
    data = resp.json()
    labels = data.get("answer_labels", {})
    assert labels.get("yes") == "有"
    assert labels.get("no") == "没有"
    assert labels.get("uncertain") == "不确定"
    assert labels.get("unanswered") == "未回答"


def test_regions_include_all_body_parts():
    """配置覆盖所有身体区域"""
    resp = client.get("/static/config/safety_screen_questions.json")
    data = resp.json()
    regions = data["regions"]
    expected = ["low_back_leg", "neck_shoulder_arm", "chest_back", "knee_ankle_foot", "head_neck"]
    for r in expected:
        assert r in regions, f"missing region: {r}"
