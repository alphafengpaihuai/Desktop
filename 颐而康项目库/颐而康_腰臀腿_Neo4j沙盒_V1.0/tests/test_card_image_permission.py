"""卡和图片权限黄金测试
校验: pending_question 不出卡不出图; P0 不出卡不出图; limited 限制服务
"""

import pytest
from app.agent.response_builder import build_customer_card, build_technician_card, build_route_summary
from app.agent.schemas import NormalizedInput


class TestCardImagePermission:
    """pending/P0/limited 权限分层"""

    def test_pending_no_service_card(self):
        """pending severity + need_clarification → 无服务"""
        _, _, services, _ = build_route_summary(
            {"store_routes": [{"display_name": "按摩"}], "allowed_services": [{"display_name": "按摩"}]},
            {}, [],
            severity="pending", need_clarification=True,
        )
        assert services == [], f"pending should have no services: {services}"

    def test_p0_no_service_card(self):
        """P0 → 无服务"""
        _, _, services, _ = build_route_summary(
            {"store_routes": [{"display_name": "按摩"}], "allowed_services": [{"display_name": "按摩"}]},
            {}, [],
            severity="P0", need_clarification=False,
        )
        assert services == [], f"P0 should have no services: {services}"

    def test_p0_no_images_in_technician(self):
        """P0 → technician_card 无图片"""
        ni = NormalizedInput(positive_terms=["腰痛"], negative_terms=[])
        retrieval = {"suspicion_rules": []}
        tc = build_technician_card(ni, retrieval, True, {}, severity="P0")
        assert tc.trigger_point_images == [], f"P0 should have no images: {tc.trigger_point_images}"

    def test_pending_no_images_in_technician(self):
        """pending → technician_card 无图片"""
        ni = NormalizedInput(positive_terms=["腰痛"], negative_terms=[])
        retrieval = {"suspicion_rules": []}
        tc = build_technician_card(ni, retrieval, False, {}, severity="pending")
        assert tc.trigger_point_images == [], f"pending should have no images: {tc.trigger_point_images}"

    def test_p0_customer_safety_is_blocked(self):
        """P0 → customer_card 安全提示应为 blocked 语义"""
        ni = NormalizedInput(positive_terms=["腰痛"], negative_terms=[])
        cc = build_customer_card(ni, {}, False, None, False, False, severity="P0")
        assert "立即" in cc.safety_message or "医疗机构" in cc.safety_message, \
            f"P0 safety should mention immediate medical: {cc.safety_message}"

    def test_pending_customer_safety_is_confirm(self):
        """pending → customer_card 安全提示应为追问确认"""
        cc = build_customer_card(NormalizedInput(), {}, True, "步态", False, False, severity="pending")
        assert "确认" in cc.safety_message, f"pending safety should mention confirmation: {cc.safety_message}"

    def test_p2_has_service_and_image(self):
        """P2 / normal → 有服务有图片"""
        ni = NormalizedInput(positive_terms=["腰痛"], negative_terms=[])
        retrieval = {"suspicion_rules": []}
        _, _, services, _ = build_route_summary(
            {"allowed_services": [{"display_name": "按摩"}]},
            {}, [],
            severity="", need_clarification=False,
        )
        assert len(services) > 0, f"normal severity should have services"

    def test_p1_limited_service(self):
        """P1 → limited 服务限制"""
        _, _, services, _ = build_route_summary(
            {"allowed_services": [
                {"display_name": "按摩"}, {"display_name": "拔罐"}, {"display_name": "艾灸"},
                {"display_name": "刮痧"}, {"display_name": "推拿"},
            ]},
            {}, [],
            severity="P1", need_clarification=False,
        )
        assert len(services) <= 3, f"P1 should limit services to max 3, got {len(services)}: {services}"

    def test_build_customer_no_internal_terms(self):
        """顾客卡不得泄露 P0/P1/P2/red_flag 等内部术语"""
        cc = build_customer_card(
            NormalizedInput(positive_terms=["腰痛"], negative_terms=[]),
            {}, False, None, False, False, severity="P0",
        )
        message = cc.safety_message + " ".join(cc.recognized) + " ".join(cc.need_to_ask)
        internal_terms = ["P0", "P1", "P2", "red_flag", "candidate_risk", "service_permission"]
        for term in internal_terms:
            assert term not in message, f"customer card must not leak '{term}'"
