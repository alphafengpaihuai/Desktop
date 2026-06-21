"""安全筛查状态机测试"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_demo_page_has_step_indicator():
    """/demo 页面包含步骤指示器"""
    resp = client.get("/demo")
    content = resp.text
    assert "safety-step-indicator" in content, "缺少步骤指示器"
    assert "安全确认" in content or "safety" in content.lower(), "缺少安全确认步骤"


def test_demo_page_has_region_selection():
    """/demo 页面包含部位选择"""
    resp = client.get("/demo")
    content = resp.text
    assert "region-select" in content or "region-card" in content, "缺少部位选择区域"


def test_demo_page_has_safety_questions_area():
    """/demo 页面包含安全筛查问题区域"""
    resp = client.get("/demo")
    content = resp.text
    assert "safety-questions" in content, "缺少 safety-questions 区域"


def test_demo_page_has_safety_submit_button():
    """/demo 页面包含提交安全筛查按钮"""
    resp = client.get("/demo")
    content = resp.text
    assert "submitSafetyScreen" in content or "safety-submit-btn" in content, "缺少提交安全筛查按钮"


def test_demo_page_has_confirm_overlay():
    """/demo 页面包含二次确认弹窗"""
    resp = client.get("/demo")
    content = resp.text
    assert "confirm-overlay" in content, "缺少二次确认弹窗"


def test_demo_page_no_p0_in_customer_html():
    """顾客端 HTML 不应含 P0/P1/P2 等后台术语"""
    resp = client.get("/demo")
    content = resp.text
    # 在 page-cust 到 page-tech 之间的部分不应含后台术语
    cust_start = content.find("page-cust")
    cust_end = content.find("page-tech")
    if cust_start >= 0 and cust_end > cust_start:
        cust_section = content[cust_start:cust_end]
        for term in ["P0", "P1", "P2", "red_flag", "soft/hard", "service_permission"]:
            assert term not in cust_section, f"顾客端含后台术语: {term}"


def test_safety_submit_requires_all_questions():
    """所有安全检查未答完不进入最终建议"""
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛",
        "answers": [
            {"question_id": "RF-LB-001", "fact_key": "major_trauma", "answer_code": "no"},
            # 只回答了1个问题，其余未答
        ],
    })
    data = resp.json()
    # 只要答案合法就不能报错，但未回答的问题不计入
    assert resp.status_code == 200
    # 未回答≠没有，未回答的问题不计入 negative_facts
    assert "bowel_bladder_abnormality" not in data["negative_facts"]
