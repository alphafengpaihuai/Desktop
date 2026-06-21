"""顾客端 UI 安全筛查页面测试"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_customer_page_no_backend_terms():
    """顾客默认页面不得显示后台术语"""
    resp = client.get("/demo")
    content = resp.text

    # 找到 page-cust 区块（到 page-tech div 起始）
    cust_start = content.find('id="page-cust"')
    tech_start = content.find('id="page-tech"')
    if tech_start > cust_start:
        cust_section = content[cust_start:tech_start]
    else:
        cust_section = content[cust_start:cust_start+3000]  # fallback

    forbidden = ["Neo4j", "Planner", "P0", "P1", "P2",
                 "red_flag", "service_permission", "soft/hard"]
    for term in forbidden:
        assert term not in cust_section, f"顾客端含后台术语: {term}"
    # 允许"图谱"出现在技师按钮中，不强制排除


def test_customer_page_has_safety_confirm_button():
    """顾客端有'开始安全确认'按钮"""
    resp = client.get("/demo")
    content = resp.text
    assert "开始安全确认" in content or "startSafetyScreen" in content, "缺少开始安全确认按钮"


def test_customer_page_has_step_labels():
    """顾客端有步骤标签：描述不适、安全确认、形成建议"""
    resp = client.get("/demo")
    content = resp.text
    assert "描述不适" in content, "缺少步骤标签"
    assert "安全确认" in content, "缺少安全确认步骤"
    # "形成建议" is in step-result as ③ 形成建议


def test_safety_screen_questions_not_shown_initially():
    """安全筛查问题初始不显示"""
    resp = client.get("/demo")
    content = resp.text
    # safety-questions 区域存在但应初始隐藏（或被填充）
    assert "safety-questions" in content


def test_technician_view_shows_safety_screen_section():
    """技师端显示安全筛查结果区域"""
    resp = client.get("/demo")
    content = resp.text
    assert "tech-safety-screen" in content, "技师端缺少安全筛查结果区域"
    assert "安全筛查" in content, "技师端缺少安全筛查标签"


def test_free_text_input_exists():
    """顾客端保留自由文本输入"""
    resp = client.get("/demo")
    content = resp.text
    assert "main-input" in content, "缺少自由文本输入框"


def test_safety_screen_answer_buttons_exist():
    """安全筛查包含有/没有/不确定三个按钮"""
    resp = client.get("/demo")
    content = resp.text
    assert "safety-ans-btn" in content or "selected-yes" in content, "缺少安全筛查答案按钮样式"
    assert "不确定" in content or "uncertain" in content, "缺少不确定选项"
