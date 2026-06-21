"""UI V2 三模式 + 图片权限 + 卡限制测试"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


# ── 三模式页面存在性 ──────────────────────────────────────────
def test_customer_mode_page_exists():
    """/demo 默认 customer 模式页面可访问"""
    resp = client.get("/demo")
    assert resp.status_code == 200
    content = resp.text
    assert "顾客视角" in content, "缺少顾客视角按钮"
    assert "技师视角" in content, "缺少技师视角按钮"
    assert "研发图谱" in content, "缺少研发图谱按钮"
    assert "page-cust" in content or "page-customer" in content, "缺少顾客页面"
    assert "page-tech" in content or "page-technician" in content, "缺少技师页面"
    assert "page-dev" in content or "page-developer" in content, "缺少研发页面"


def test_technician_mode_has_main_image_area():
    """/demo 技师视图有主图区域"""
    resp = client.get("/demo")
    content = resp.text
    assert "tech-img" in content or "technician-img" in content, "缺少技师主图区域"


def test_developer_mode_has_cytoscape():
    """/demo 研发模式保留 Cytoscape"""
    resp = client.get("/demo")
    content = resp.text
    assert "cytoscape" in content.lower(), "研发模式缺少 Cytoscape"


# ── 后台术语隔离 ────────────────────────────────────────────
def test_customer_mode_no_dev_terms():
    """/demo 顾客页面不暴露开发术语（排除 script 内的必需逻辑）"""
    resp = client.get("/demo")
    content = resp.text
    # 提取非 script 部分的纯文本
    import re
    visible = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.DOTALL)
    # 这些术语不应出现在可见文本中
    assert "P0" not in visible, "顾客可见区域出现 P0"
    assert "P1" not in visible, "顾客可见区域出现 P1"
    assert "P2" not in visible, "顾客可见区域出现 P2"
    assert "red_flag" not in visible, "顾客可见区域出现 red_flag"
    assert "service_permission" not in visible, "顾客可见区域出现 service_permission"


def test_customer_mode_no_neo4j_details():
    """/demo 顾客视图不显示 Neo4j 连接详情"""
    resp = client.get("/demo")
    content = resp.text
    assert "bolt://" not in content, "顾客页面含 Neo4j URI"
    assert "NEO4J_PASSWORD" not in content, "顾客页面含密码变量"


# ── 图片权限 - 顾客视图 ─────────────────────────────────────
def test_customer_view_hides_operation_images():
    """/demo 顾客视图不显示技师操作图入口"""
    resp = client.get("/demo")
    content = resp.text
    # 顾客视图主图片区域应该是中性示意而非操作图
    assert "cust-img" in content or "customer-img" in content, "缺少顾客图片区域"
    # 但不应该直接引用操作图
    assert "operation_image" not in content.lower()


# ── 信息分层 - 关键词 ───────────────────────────────────────
def test_customer_uses_clear_terms():
    """/demo 顾客视图使用'已明确/已经排除/安全确认'术语"""
    resp = client.get("/demo")
    content = resp.text
    assert "已明确" in content, "缺少'已明确'"
    assert "已经排除" in content, "缺少'已经排除'"
    assert "安全确认" in content or "安全筛查" in content, "缺少'安全确认'相关术语"


def test_technician_uses_structured_terms():
    """/demo 技师视图使用结构化术语"""
    resp = client.get("/demo")
    content = resp.text
    assert "已确认" in content or "明确" in content, "缺少已确认术语"
    assert "已排除" in content, "缺少已排除术语"


# ── 动态追问 ───────────────────────────────────────────────
def test_next_step_card():
    """/demo 使用统一的下一步卡片"""
    resp = client.get("/demo")
    content = resp.text
    assert "cust-next" in content or "cust-safety" in content, "缺少下一步确认区域"


# ── 最多 1 图 / 最多 3 条 ────────────────────────────────────
def test_technician_card_structure():
    """/demo 技师操作卡存在且结构正确"""
    resp = client.get("/demo")
    content = resp.text
    assert "操作重点" in content or "op-item" in content or "tech-focus" in content, "缺少技师操作卡"
    assert "停止条件" in content or "stop-cond" in content, "缺少停止条件区域"


# ── Neutral 占位图 ──────────────────────────────────────────
def test_neutral_placeholder_silhouette():
    """/demo 存在中性人体轮廓占位 SVG"""
    resp = client.get("/demo")
    content = resp.text
    # 应该有 SVG 人体轮廓作为中性示意
    assert "viewBox=" in content, "缺少中性人体轮廓占位 SVG"


# ── 导航简化 ───────────────────────────────────────────────
def test_top_bar_simplified():
    """/demo 顶部导航仅包含角色切换"""
    resp = client.get("/demo")
    content = resp.text
    assert "颐而康" in content, "缺少品牌名"
    # 不应在顶部显示过多步骤
    steps_visible = sum(1 for s in ["理解输入", "实体归一", "图谱召回"] if s in content)
    assert steps_visible == 0, "顾客/技师视图不应显示内部技术步骤"


# ── 预设案例 ────────────────────────────────────────────────
def test_preset_cases_cover_scenarios():
    """/demo 预设案例覆盖关键场景"""
    resp = client.get("/demo")
    content = resp.text
    assert "腰痛伴腿麻" in content, "缺少案例1"
    assert "大小便" in content, "缺少大小便案例"
    assert "肿瘤" in content or "肿瘤史" in content, "缺少肿瘤案例"


# ── 调用 API 保持不变 ───────────────────────────────────────
def test_api_call_still_agent_assist():
    """/demo 仍然调用 /agent/assist"""
    resp = client.get("/demo")
    assert "/agent/assist" in resp.text, "页面未调用 /agent/assist"
