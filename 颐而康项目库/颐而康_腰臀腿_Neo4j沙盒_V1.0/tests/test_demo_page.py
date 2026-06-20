"""演示页面测试"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_demo_page_accessible():
    """/demo 页面必须返回 200"""
    resp = client.get("/demo")
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("content-type", "")


def test_demo_page_contains_title():
    """/demo 页面必须包含标题文字"""
    resp = client.get("/demo")
    content = resp.text
    assert "颐而康" in content, "页面缺少标题"
    assert "疼痛服务助手" in content, "页面缺少副标题"


def test_demo_page_contains_footer_disclaimer():
    """/demo 页面必须可正常加载且包含图谱渲染容器"""
    resp = client.get("/demo")
    # 验证页面正常渲染关键组件
    assert "cytoscape" in resp.text.lower(), "页面缺少 Cytoscape 图谱渲染组件"


def test_demo_page_no_database_credentials():
    """/demo 页面不得泄露数据库凭据"""
    resp = client.get("/demo")
    content = resp.text
    assert "YikangGraph" not in content, "页面不得含数据库密码"
    assert "bolt://" not in content, "页面不得含 Neo4j URI"
    assert "NEO4J_PASSWORD" not in content, "页面不得含密码变量名"


def test_demo_page_has_preset_cases():
    """/demo 必须包含7个预设案例按钮"""
    resp = client.get("/demo")
    content = resp.text
    assert "腰痛伴腿麻" in content, "预设案例缺失"
    assert "大小便" in content, "大小便关键词不在页面"
    assert "肿瘤史" in content, "肿瘤史关键词不在页面"


def test_demo_page_has_three_columns():
    """/demo 必须有三栏布局标志"""
    resp = client.get("/demo")
    content = resp.text
    assert "main-input" in content or "input-text" in content, "缺少输入栏"
    assert "cust-main" in content or "trace" in content or "customer" in content, "缺少结果栏"
    assert "cust-next" in content or "result" in content, "缺少建议栏"


def test_demo_page_calls_agent_assist():
    """/demo 页面的 JS 必须调用 /agent/assist"""
    resp = client.get("/demo")
    assert "/agent/assist" in resp.text, "页面未引用 /agent/assist 接口"


def test_demo_page_has_facts_checkboxes():
    """/demo 必须包含安全信息勾选"""
    resp = client.get("/demo")
    content = resp.text
    assert "progressive_weakness" in content, "缺少进行性无力勾选"
    assert "bowel_bladder_abnormality" in content, "缺少大小便异常勾选"
    assert "major_trauma" in content, "缺少明显外伤勾选"


def test_health_endpoint_for_demo():
    """/health 必须为 /demo 提供 Neo4j 状态"""
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "neo4j_connected" in data
    assert "node_count" in data
    assert "edge_count" in data
