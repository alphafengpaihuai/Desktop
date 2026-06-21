"""卡和图片权限黄金测试 — PolicyEngine V1
校验: pending_question 不出卡不出图; P0 不出卡不出图; limited 限制服务
"""

import pytest
from app.agent.response_builder import build_customer_card, build_technician_card, build_route_summary
from app.agent.schemas import NormalizedInput
from knowledge_base.policy_engine import PolicyDecision, PolicyEngine


def _make_policy(severity: str, **overrides) -> PolicyDecision:
    """便捷构造 policy 用于测试"""
    engine = PolicyEngine()
    kwargs = dict(
        severity=severity,
        facts={},
        has_suspicion=False,
        has_p0_keyword=(severity == "P0"),
        has_p1_keyword=(severity == "P1"),
        has_p2_keyword=(severity == "P2"),
        has_confirmed_red_flag=(severity == "P0"),
        has_medical_route=False,
        need_clarification=(severity == "pending"),
        is_dynamic_upgrade=False,
    )
    kwargs.update(overrides)
    return engine.decide(**kwargs)


class TestCardImagePermission:
    """pending/P0/limited 权限分层 — PolicyEngine V1"""

    def test_pending_no_service_card(self):
        """pending + need_clarification → 无服务"""
        policy = _make_policy("pending", need_clarification=True)
        _, _, services, _ = build_route_summary(
            {"store_routes": [{"display_name": "按摩"}], "allowed_services": [{"display_name": "按摩"}]},
            {}, [],
            policy=policy,
        )
        assert services == [], f"pending should have no services: {services}"

    def test_p0_no_service_card(self):
        """P0 → 无服务"""
        policy = _make_policy("P0")
        _, _, services, _ = build_route_summary(
            {"store_routes": [{"display_name": "按摩"}], "allowed_services": [{"display_name": "按摩"}]},
            {}, [],
            policy=policy,
        )
        assert services == [], f"P0 should have no services: {services}"

    def test_p0_no_images_in_technician(self):
        """P0 → technician_card 无图片"""
        ni = NormalizedInput(positive_terms=["腰痛"], negative_terms=[])
        retrieval = {"suspicion_rules": []}
        policy = _make_policy("P0")
        tc = build_technician_card(ni, retrieval, True, {}, policy=policy)
        assert tc.trigger_point_images == [], f"P0 should have no images: {tc.trigger_point_images}"

    def test_pending_no_images_in_technician(self):
        """pending → technician_card 无图片"""
        ni = NormalizedInput(positive_terms=["腰痛"], negative_terms=[])
        retrieval = {"suspicion_rules": []}
        policy = _make_policy("pending", need_clarification=True)
        tc = build_technician_card(ni, retrieval, False, {}, policy=policy)
        assert tc.trigger_point_images == [], f"pending should have no images: {tc.trigger_point_images}"

    def test_p0_customer_safety_is_blocked(self):
        """P0 → customer_card 安全提示应为 blocked 语义"""
        ni = NormalizedInput(positive_terms=["腰痛"], negative_terms=[])
        policy = _make_policy("P0")
        cc = build_customer_card(ni, {}, False, None, False, False, policy=policy)
        assert "立即" in cc.safety_message or "医疗机构" in cc.safety_message, \
            f"P0 safety should mention immediate medical: {cc.safety_message}"

    def test_pending_customer_safety_is_confirm(self):
        """pending → customer_card 安全提示应为追问确认"""
        policy = _make_policy("pending", need_clarification=True)
        cc = build_customer_card(NormalizedInput(), {}, True, "步态", False, False, policy=policy)
        assert "确认" in cc.safety_message, f"pending safety should mention confirmation: {cc.safety_message}"

    def test_p2_has_service_and_image(self):
        """P2 / normal → 有服务有图片"""
        policy = _make_policy("")
        _, _, services, _ = build_route_summary(
            {"allowed_services": [{"display_name": "按摩"}]},
            {}, [],
            policy=policy,
        )
        assert len(services) > 0, f"normal severity should have services"

    def test_p1_limited_service(self):
        """P1 → limited 服务限制"""
        policy = _make_policy("P1")
        _, _, services, _ = build_route_summary(
            {"allowed_services": [
                {"display_name": "按摩"}, {"display_name": "拔罐"}, {"display_name": "艾灸"},
                {"display_name": "刮痧"}, {"display_name": "推拿"},
            ]},
            {}, [],
            policy=policy,
        )
        assert len(services) <= 3, f"P1 should limit services to max 3, got {len(services)}: {services}"

    def test_build_customer_no_internal_terms(self):
        """顾客卡不得泄露 P0/P1/P2/red_flag 等内部术语"""
        policy = _make_policy("P0")
        cc = build_customer_card(
            NormalizedInput(positive_terms=["腰痛"], negative_terms=[]),
            {}, False, None, False, False, policy=policy,
        )
        message = cc.safety_message + " ".join(cc.recognized) + " ".join(cc.need_to_ask)
        internal_terms = ["P0", "P1", "P2", "red_flag", "candidate_risk", "service_permission"]
        for term in internal_terms:
            assert term not in message, f"customer card must not leak '{term}'"


class TestPolicyDecisionFields:
    """PolicyDecision 字段完整性"""

    def test_p0_blocked_all_off(self):
        policy = _make_policy("P0")
        assert policy.service_permission == "blocked"
        assert policy.allow_service_recommendation is False
        assert policy.allow_technician_card is False
        assert policy.allow_image is False
        assert policy.max_images == 0
        assert policy.stop_current_service is True
        assert policy.need_retriage is True

    def test_pending_no_permission(self):
        policy = _make_policy("pending", need_clarification=True)
        assert policy.service_permission is None
        assert policy.allow_technician_card is False
        assert policy.allow_image is False

    def test_p2_allowed(self):
        policy = _make_policy("P2")
        assert policy.service_permission == "allow"
        assert policy.allow_image is True

    def test_no_severity_allow(self):
        policy = _make_policy("")
        assert policy.service_permission == "allow"
        assert policy.allow_technician_card is True
        assert policy.allow_image is True
        assert policy.stop_current_service is False

    def test_policy_has_all_16_fields(self):
        """验证 PolicyDecision 包含全部 16 个权威字段"""
        policy = _make_policy("P0")
        required_fields = [
            "route", "decision_status", "red_flag_result", "red_flag_severity",
            "service_permission", "service_block_reason", "referral_timing",
            "allow_service_recommendation", "allow_technician_card",
            "allow_image", "allowed_image_types", "max_images",
            "max_technician_actions", "stop_conditions",
            "stop_current_service", "need_retriage",
        ]
        for field in required_fields:
            assert hasattr(policy, field), f"PolicyDecision missing field: {field}"
