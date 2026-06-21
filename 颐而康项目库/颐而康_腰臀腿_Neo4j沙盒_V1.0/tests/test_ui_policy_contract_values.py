"""UI V2 契约值域校验 — 验证 API 返回值严格遵循 PolicyDecision 契约"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _assist(text, facts=None):
    resp = client.post("/agent/assist", json={
        "text": text, "facts": facts or {}, "role": "customer",
    })
    assert resp.status_code == 200
    return resp.json()


# ══════════════════════════════════════════════════════════════════
# 域校验
# ══════════════════════════════════════════════════════════════════

def test_severity_must_be_hard_soft_none():
    """red_flag_severity 只能为 none/soft/hard"""
    for text in ["腰痛", "腰痛，大小便失控", "走路不稳"]:
        data = _assist(text)
        sev = data.get("red_flag_severity", "")
        assert sev in ("hard", "soft", "none"), f"'{text}' severity={sev!r}"


def test_route_must_be_valid_contract():
    """route 只能为 P0/P1/P2/pending_question"""
    for text in ["腰痛", "腰痛，大小便失控", "夜间痛"]:
        data = _assist(text)
        route = data.get("route", "")
        assert route in ("P0", "P1", "P2", "pending_question"), f"'{text}' route={route!r}"


def test_decision_status_must_be_pending_or_final():
    """decision_status 只能为 pending/final"""
    for text in ["腰痛", "腰痛，大小便失控", "夜间痛"]:
        data = _assist(text)
        ds = data.get("decision_status", "")
        assert ds in ("pending", "final"), f"'{text}' decision_status={ds!r}"


def test_service_permission_must_be_valid():
    """service_permission 只能为 null/allowed/limited/blocked"""
    for text in ["腰痛", "腰痛，大小便失控", "走路不稳"]:
        data = _assist(text)
        sp = data.get("service_permission")
        assert sp in (None, "allowed", "limited", "blocked"), f"'{text}' sp={sp!r}"


def test_referral_timing_must_be_valid():
    """referral_timing 只能为 none/after_service/before_next_service/immediate"""
    for text in ["腰痛", "腰痛，大小便失控"]:
        data = _assist(text)
        rt = data.get("referral_timing", "")
        assert rt in ("none", "after_service", "before_next_service", "immediate"), \
            f"'{text}' referral_timing={rt!r}"


# ══════════════════════════════════════════════════════════════════
# 禁止旧值
# ══════════════════════════════════════════════════════════════════

FORBIDDEN_SEVERITY = {"P0", "P1", "P2", "pending"}
FORBIDDEN_PERMISSION = {"", "allow"}


def test_no_forbidden_severity():
    """禁止出现旧 severity 值"""
    data = _assist("腰痛，大小便失控")
    sev = data.get("red_flag_severity", "")
    assert sev not in FORBIDDEN_SEVERITY, f"severity={sev!r} is forbidden"


def test_no_forbidden_service_permission():
    """禁止出现旧 service_permission 值"""
    data = _assist("搬东西后腰疼，走路姿势正常，无其他异常")
    sp = data.get("service_permission")
    assert sp not in FORBIDDEN_PERMISSION, f"service_permission={sp!r} is forbidden"


# ══════════════════════════════════════════════════════════════════
# pending → service_permission 必须为 None
# ══════════════════════════════════════════════════════════════════

def test_pending_route_maps_to_null_permission():
    """pending_question 时 service_permission 必须为 None"""
    data = _assist("夜间痛")
    assert data["route"] == "pending_question"
    assert data["service_permission"] is None
    assert data["decision_status"] == "pending"


# ══════════════════════════════════════════════════════════════════
# allowed → service_permission 必须为 "allowed"
# ══════════════════════════════════════════════════════════════════

def test_allowed_maps_to_string_allowed():
    """非风险/非阻断 → service_permission === 'allowed'"""
    data = _assist("搬东西后腰疼，走路姿势正常，无其他异常")
    assert data["service_permission"] == "allowed", f"got {data['service_permission']!r}"


# ══════════════════════════════════════════════════════════════════
# blocked + stop_current_service 必须同时为 True
# ══════════════════════════════════════════════════════════════════

def test_hard_p0_blocked_stops_service():
    """hard → blocked + stop_current_service=True"""
    data = _assist("腰痛，大小便失控")
    assert data["red_flag_severity"] == "hard"
    assert data["route"] == "P0"
    assert data["service_permission"] == "blocked"
    assert data["stop_current_service"] is True
    assert data["need_retriage"] is True
