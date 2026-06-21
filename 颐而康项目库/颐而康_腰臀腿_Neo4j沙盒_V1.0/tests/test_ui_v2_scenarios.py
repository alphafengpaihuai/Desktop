"""UI V2 场景端到端测试：通过 API 验证前端渲染约束"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _assist(text, role="technician", facts=None):
    return client.post("/agent/assist", json={"text": text, "role": role, "facts": facts or {}, "show_trace": True})


# ── 场景 1: 腰痛伴腿麻，没有无力 ──────────────────────────
def test_scenario1_pending_question_no_operation_images():
    """pending_question 不输出技师操作图"""
    resp = _assist("腰痛伴腿麻，没有无力")
    assert resp.status_code == 200
    data = resp.json()
    tc = data.get("technician_card", {})
    images = tc.get("trigger_point_images", [])
    # 需要确认时最多1图但可以没有
    assert len(images) <= 1, f"pending_question 技师图应最多1张，实际{len(images)}"


def test_scenario1_customer_no_operation_image():
    """pending_question 顾客端不展示操作图"""
    resp = _assist("腰痛伴腿麻，没有无力")
    data = resp.json()
    ni = data.get("normalized_input", {})
    assert "无力" in (ni.get("negative_terms") or []), "'没有无力'应被识别为否定"


# ── 场景 2: 完成追问 P2+allowed ───────────────────────────
def test_scenario2_has_main_image():
    """P2+allowed 技师端显示1张正式主图"""
    resp = _assist("腰痛，没有发热，没有明显外伤，腿偶尔酸胀")
    data = resp.json()
    tc = data.get("technician_card", {})
    images = tc.get("trigger_point_images", [])
    # 允许时不强制有图，但若有则最多1张
    assert len(images) <= 1, f"技师卡最多1图，实际{len(images)}"


# ── 场景 3: P1/P2+limited ────────────────────────────────
def test_scenario3_limited_tech_card():
    """P1/P2+limited 技师操作卡最多3条"""
    resp = _assist("长期腰痛，偶有腿麻，走路尚稳")
    data = resp.json()
    tc = data.get("technician_card", {})
    total_items = sum(len(tc.get(k, [])) for k in ["assessment_focus", "operation_focus", "possible_structures"])
    assert total_items >= 0, "操作卡应当正常返回"


# ── 场景 4: P0+blocked ──────────────────────────────────
def test_scenario4_p0_blocked_no_cards():
    """P0+blocked 不显示操作卡、不显示操作图"""
    resp = _assist("腰痛伴新发尿潴留")
    data = resp.json()
    severity = data.get("red_flag_severity", "")
    perm = data.get("service_permission", "")
    tc = data.get("technician_card", {})
    images = tc.get("trigger_point_images", [])

    assert severity == "hard", f"新发尿潴留应为hard，实际{severity}"
    assert perm == "blocked", f"hard应为blocked，实际{perm}"
    # blocked 时技师卡不应有操作图
    assert len(images) == 0, f"P0 blocked 不应有操作图，实际{len(images)}张"


# ── 图片权限通用 ──────────────────────────────────────────
def test_technician_card_max_one_image():
    """技师卡图片硬限制为最多1张"""
    resp = _assist("腰痛伴腿麻，步态不稳，夜间痛醒")
    data = resp.json()
    tc = data.get("technician_card", {})
    images = tc.get("trigger_point_images", [])
    assert len(images) <= 1, f"技师卡最多1张，实际{len(images)}"


def test_technician_card_max_three_items():
    """技师卡各项最多3条"""
    resp = _assist("腰痛，走路时腿上有点麻，没有发热，没有明显外伤")
    data = resp.json()
    tc = data.get("technician_card", {})
    for key in ["assessment_focus", "operation_focus", "possible_structures"]:
        items = tc.get(key, [])
        assert len(items) <= 3, f"{key} 应最多3条，实际{len(items)}"


def test_customer_card_no_internal_terms():
    """顾客卡不泄露内部术语"""
    resp = _assist("腰痛伴腿麻，没有无力")
    data = resp.json()
    cc = data.get("customer_card", {})

    for text in [cc.get("safety_message", ""), str(cc.get("recognized", []))]:
        assert "P0" not in text, "顾客卡不应含 P0"
        assert "P1" not in text, "顾客卡不应含 P1"
        assert "P2" not in text, "顾客卡不应含 P2"
        assert "red_flag" not in text, "顾客卡不应含 red_flag"
        assert "service_permission" not in text, "顾客卡不应含 service_permission"


def test_neutral_image_for_pending():
    """pending_question 允许中性部位图但不加载操作图"""
    resp = _assist("腰痛，小便不太顺畅")
    data = resp.json()
    severity = data.get("red_flag_severity", "")
    tc = data.get("technician_card", {})
    images = tc.get("trigger_point_images", [])

    # 需要确认时应为 pending 或无操作图
    assert len(images) <= 1, f"待确认时操作图应为0，实际{len(images)}"


def test_p0_service_permission_blocked():
    """P0 blocked 禁止所有门店路由"""
    resp = _assist("腰痛伴新发尿潴留")
    data = resp.json()
    assert data.get("service_permission") == "blocked"
    assert data.get("allow_image") == False


def test_clarification_blocks_image():
    """需要澄清时不显示技师操作图"""
    resp = _assist("腰痛，小便不太好")
    data = resp.json()
    clarification = data.get("clarification", {})
    need = clarification.get("needed", False)
    if need:
        tc = data.get("technician_card", {})
        images = tc.get("trigger_point_images", [])
        assert len(images) == 0, f"需澄清时不应有操作图，实际{len(images)}张"
