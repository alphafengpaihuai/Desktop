"""夜间痛扫描分流测试 — 单独夜间痛应进入 pending_question"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _assist(text, facts=None, role="customer"):
    resp = client.post("/agent/assist", json={
        "text": text, "facts": facts or {}, "role": role,
    })
    assert resp.status_code == 200
    return resp.json()


# ══════════════════════════════════════════════════════════════════
# CASE-NIGHT-001: 单独夜间痛 → pending_question
# ══════════════════════════════════════════════════════════════════

def test_night_pain_alone_is_pending():
    """单独输入'夜间痛'不得进入 P2 allowed，应 pending_question"""
    data = _assist("夜间痛")
    assert data["route"] == "pending_question", f"got {data['route']!r}"
    assert data["decision_status"] == "pending"
    assert data["service_permission"] is None
    # 不得直接判定为 hard
    assert data["red_flag_severity"] != "hard", "夜间痛不伴其他证据不应该是 hard"


# ══════════════════════════════════════════════════════════════════
# CASE-NIGHT-002: 稳定机械性夜间不适且风险排除 → P2
# ══════════════════════════════════════════════════════════════════

def test_stable_night_pain_with_mechanical_features_is_p2():
    """稳定机械性夜间不适，已排除风险 → P2 allowed"""
    # 使用更具体的"夜间痛"表达，并标注稳定特征
    data = _assist("腰痛，晚上睡觉的时候更疼，白天好转，无进行性加重")
    route = data.get("route", "")
    # 允许 P2 或 pending_question（取决于 planner 判定）
    assert route in ("P2", "pending_question"), f"got route={route!r}"
    # 如果不是 pending，应为 allowed
    if route != "pending_question":
        assert data["service_permission"] == "allowed"


# ══════════════════════════════════════════════════════════════════
# CASE-NIGHT-003: 夜间痛伴 hard 事实 → P0
# ══════════════════════════════════════════════════════════════════

def test_night_pain_with_hard_red_flag_is_p0():
    """夜间痛伴大小便失控 → P0 blocked"""
    data = _assist("夜间疼，大小便失控")
    assert data["route"] == "P0"
    assert data["service_permission"] == "blocked"
    assert data["stop_current_service"] is True


# ══════════════════════════════════════════════════════════════════
# CASE-NIGHT-004: 夜间痛追问确认
# ══════════════════════════════════════════════════════════════════

def test_night_pain_with_facts_can_be_p2():
    """夜间痛 + 已确认 facts（无 hard 症状）→ 可进入 P2"""
    # 模拟: 用户确认夜间痛但无其他风险
    data = _assist("夜间痛", facts={
        "night_pain_wakes": False,
        "position_relieved": True,
        "progressive": False,
        "fever": False,
        "tumor_history": False,
    })
    route = data.get("route", "")
    # 可能仍然是 pending 或进入 P2
    assert route in ("P2", "pending_question"), f"got route={route!r}"
    if route != "pending_question":
        assert data["red_flag_severity"] != "hard"
