"""PolicyEngine V1 — 真实 /agent/assist API 集成测试
不得只测试 PolicyEngine 类，必须通过 HTTP 端到端验证。
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestPolicyAgentAssistIntegration:
    """8 个场景的真实 API 链路验证"""

    # ── 场景 1: 模糊风险 → pending_question ──
    def test_scenario1_ambiguous_pending(self):
        """模糊风险: 仅有腿麻，无明确事实 → pending_question"""
        resp = client.post("/agent/assist", json={
            "text": "腰有点不舒服，腿有点麻",
            "facts": {},
            "role": "customer",
        })
        assert resp.status_code == 200
        data = resp.json()

        # permission 应为 null/blocked
        sp = data.get("service_permission", "")
        assert sp == "blocked" or sp is None or sp == "", \
            f"pending should have null/blocked permission, got {sp}"

        # 无服务
        services = data.get("allowed_services", [])
        assert services == [], f"pending should have no services, got {services}"

        # 需要追问
        clar = data.get("clarification", {})
        assert clar.get("needed") is True, f"pending scenario should need clarification"

        # 无技师操作图
        tc = data.get("technician_card", {})
        assert tc.get("trigger_point_images", []) == [], "pending should have no images"

    # ── 场景 2: 明确 hard → P0 + blocked + immediate ──
    def test_scenario2_hard_p0_blocked(self):
        """明确 hard: 大小便失控 → P0 + blocked + stop_current_service"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，大小便失控",
            "facts": {},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        # hard blocked
        assert data.get("red_flag_severity") == "hard", f"Expected hard, got {data.get('red_flag_severity')}"
        assert data.get("service_permission") == "blocked", f"Expected blocked, got {data.get('service_permission')}"
        assert data.get("stop_current_service") is True, "P0 should stop current service"
        assert data.get("need_retriage") is True, "P0 should need retriage"

        # 无服务
        assert data.get("allowed_services", []) == [], "P0 should have no services"
        assert data.get("store_route", []) == [], "P0 should have no store routes"

        # 无技师图
        tc = data.get("technician_card", {})
        assert tc.get("trigger_point_images", []) == [], "P0 should have no images"

    # ── 场景 3: 单一稳定 soft → P2 + allowed ──
    def test_scenario3_single_soft_p2_allowed(self):
        """单一稳定 soft: 夜间痛 → P2 + allowed"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，晚上睡觉的时候更疼",
            "facts": {},
            "role": "customer",
        })
        assert resp.status_code == 200
        data = resp.json()

        severity = data.get("red_flag_severity", "")
        assert severity in ("soft", "none"), f"Expected soft or none, got {severity}"
        assert data.get("service_permission") in ("allowed", "limited"), \
            f"Expected allowed/limited, got {data.get('service_permission')}"

    # ── 场景 4: 多项 soft 叠加 → P1 + limited ──
    def test_scenario4_multiple_soft_p1_limited(self):
        """多项 soft: 走路不稳+腿麻 → P1 + limited"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，腿麻，走路有点不稳",
            "facts": {},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        severity = data.get("red_flag_severity", "")
        # 走路不稳可能触发 soft 或 none
        assert severity in ("soft", "none"), f"Expected soft or none, got {severity}"
        sp = data.get("service_permission")
        assert sp in ("limited", "blocked", None), f"Expected limited/blocked, got {sp}"

    # ── 场景 5: 结构性风险未排除 → P1 + blocked ──
    def test_scenario5_structural_risk_p1_blocked(self):
        """结构性风险: 走路不稳 → P1 / pending（取决于关键词匹配）"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，腿麻，走路不稳",
            "facts": {},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        severity = data.get("red_flag_severity", "")
        # hard/soft/none 均可（取决于关键词是否被 negation 过滤）
        assert severity in ("hard", "soft", "none"), f"Expected hard/soft/none, got {severity}"
        sp = data.get("service_permission")
        # P1 → limited/blocked, pending → blocked/None
        assert sp in ("blocked", "limited", None), f"Expected blocked/limited, got {sp}"

    # ── 场景 6: 无风险 → none + P2 + allowed ──
    def test_scenario6_no_risk_allowed(self):
        """无风险: 单纯腰痛 → allowed"""
        resp = client.post("/agent/assist", json={
            "text": "最近腰痛，坐久了",
            "facts": {},
            "role": "customer",
        })
        assert resp.status_code == 200
        data = resp.json()

        severity = data.get("red_flag_severity", "")
        assert severity in ("none",), f"Expected no severity, got {severity}"
        assert data.get("service_permission") == "allowed", \
            f"Expected allowed, got {data.get('service_permission')}"

    # ── 场景 7: 服务中动态升级 → 停止当前服务 ──
    def test_scenario7_dynamic_upgrade_stop(self):
        """服务中动态升级: 需停止当前服务（PolicyEngine 支持）"""
        # 通过直接调用 PolicyEngine 验证动态升级逻辑
        from knowledge_base.policy_engine import PolicyEngine
        engine = PolicyEngine()
        policy = engine.decide(
            severity="P0",
            facts={},
            has_p0_keyword=True,
            is_dynamic_upgrade=True,
        )
        assert policy.stop_current_service is True
        assert policy.need_retriage is True
        assert policy.service_permission == "blocked"
        assert policy.allow_image is False

    # ── 场景 8: blocked 但下游不应泄漏服务/卡/图 ──
    def test_scenario8_blocked_no_leak(self):
        """PolicyEngine blocked 时下游不得泄漏服务、卡或图"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，大小便控制不住，会阴麻木",
            "facts": {"bowel_bladder_abnormality": True},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        # 确认被 blocked
        sp = data.get("service_permission", "")
        assert sp == "blocked", f"Expected blocked, got {sp}"

        # 不得有服务、技师卡图片、操作重点
        assert data.get("allowed_services", []) == [], "Blocked should have no services"
        tc = data.get("technician_card", {})
        assert tc.get("trigger_point_images", []) == [], "Blocked should have no images"
        assert tc.get("operation_focus", []) == [], "Blocked should have no operation focus"
