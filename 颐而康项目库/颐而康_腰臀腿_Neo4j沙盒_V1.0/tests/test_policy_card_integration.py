"""PolicyEngine V1 — 卡权限集成测试
验证 PolicyDecision 对双卡片权限的正确控制。
"""

import pytest
from app.agent.response_builder import build_customer_card, build_technician_card
from app.agent.schemas import NormalizedInput
from knowledge_base.policy_engine import PolicyEngine


def _make_policy(**overrides):
    engine = PolicyEngine()
    defaults = dict(severity="", facts={}, need_clarification=False)
    # Split: PolicyDecision fields go to overrides, engine fields go to decide()
    engine_kwargs = {}
    for k in list(overrides.keys()):
        if k in ("severity", "facts", "has_suspicion", "has_p0_keyword", "has_p1_keyword",
                 "has_p2_keyword", "has_confirmed_red_flag", "has_medical_route",
                 "need_clarification", "is_dynamic_upgrade"):
            engine_kwargs[k] = overrides.pop(k)
    for k, v in defaults.items():
        if k not in engine_kwargs:
            engine_kwargs[k] = v
    policy = engine.decide(**engine_kwargs)
    # Override PolicyDecision fields directly
    for k, v in overrides.items():
        if hasattr(policy, k):
            setattr(policy, k, v)
    return policy


class TestPolicyCardIntegration:
    """卡片权限由 PolicyDecision 控制"""

    def test_p0_technician_card_is_empty(self):
        """P0 → 技师操作卡为空"""
        policy = _make_policy(severity="P0")
        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {"possible_structures": [{"display_name": "腰椎"}], "body_regions": [{"display_name": "腰部"}]},
            True, {},
            policy=policy,
        )
        assert tc.possible_structures == []
        assert tc.assessment_focus == []
        assert tc.operation_focus == []
        assert tc.trigger_point_images == []
        assert tc.stop_conditions != [], "stop_conditions should be non-empty for P0"

    def test_pending_technician_card_is_empty(self):
        """pending → 技师操作卡为空"""
        policy = _make_policy(severity="pending", need_clarification=True)
        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {"possible_structures": [{"display_name": "腰椎"}]},
            False, {},
            policy=policy,
        )
        assert tc.possible_structures == []
        assert tc.trigger_point_images == []

    def test_allow_technician_card_has_content(self):
        """allow → 技师操作卡有内容"""
        policy = _make_policy(severity="")
        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛", "腿麻"]),
            {
                "possible_structures": [{"display_name": "腰椎", "review_status": ""}],
                "body_regions": [{"display_name": "腰部"}],
                "symptoms": [{"display_name": "腰痛"}],
            },
            False, {},
            policy=policy,
        )
        assert len(tc.possible_structures) > 0
        assert len(tc.assessment_focus) > 0

    def test_max_technician_actions_enforced(self):
        """max_technician_actions 硬限制生效"""
        policy = _make_policy(severity="", max_technician_actions=2)
        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {
                "possible_structures": [
                    {"display_name": "结构A"}, {"display_name": "结构B"},
                    {"display_name": "结构C"}, {"display_name": "结构D"},
                ],
                "body_regions": [
                    {"display_name": "区域1"}, {"display_name": "区域2"},
                    {"display_name": "区域3"},
                ],
                "symptoms": [{"display_name": "症状1"}, {"display_name": "症状2"}],
            },
            False, {},
            policy=policy,
        )
        assert len(tc.possible_structures) <= 2, f"max 2 structures, got {len(tc.possible_structures)}"
        assert len(tc.assessment_focus) <= 2, f"max 2 assessment items"

    def test_customer_card_safety_from_policy(self):
        """顾客卡安全消息来自 policy"""
        policy = _make_policy(severity="P0")
        cc = build_customer_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {}, False, None, False, False,
            policy=policy,
        )
        assert "立即" in cc.safety_message

    def test_stop_conditions_standalone(self):
        """stop_conditions 作为独立字段出现在技师卡中"""
        policy = _make_policy(severity="P0", has_p0_keyword=True)
        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {}, True, {},
            policy=policy,
        )
        assert len(tc.stop_conditions) > 0, "P0 should have stop_conditions"
        assert any("禁止" in sc for sc in tc.stop_conditions), \
            f"stop_conditions should mention prohibition: {tc.stop_conditions}"
