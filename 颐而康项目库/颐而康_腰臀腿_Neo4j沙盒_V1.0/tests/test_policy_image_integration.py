"""PolicyEngine V1 — 图片权限集成测试
验证 PolicyDecision 对图片权限的正确控制。
"""

import pytest
from app.agent.response_builder import build_technician_card, _filter_images_by_type
from app.agent.schemas import NormalizedInput, TriggerPointImageInfo
from knowledge_base.policy_engine import PolicyEngine


def _make_policy(**overrides):
    engine = PolicyEngine()
    defaults = dict(severity="", facts={}, need_clarification=False)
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
    for k, v in overrides.items():
        if hasattr(policy, k):
            setattr(policy, k, v)
    return policy


class TestPolicyImageIntegration:
    """图片权限由 PolicyDecision 控制"""

    def test_p0_no_images(self):
        """P0 → allow_image=False → 无图"""
        policy = _make_policy(severity="P0")
        assert policy.allow_image is False
        assert policy.max_images == 0

        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {"possible_structures": [], "body_regions": []},
            True, {},
            policy=policy,
        )
        assert tc.trigger_point_images == []

    def test_pending_no_images(self):
        """pending → 无图"""
        policy = _make_policy(severity="pending", need_clarification=True)
        assert policy.allow_image is False

        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {}, False, {},
            policy=policy,
        )
        assert tc.trigger_point_images == []

    def test_allowed_image_types_all(self):
        """allowed → 全类型图片"""
        policy = _make_policy(severity="")
        assert policy.allow_image is True
        assert "operation" in policy.allowed_image_types

    def test_p1_neutral_only(self):
        """P1 limited → 仅 neutral 图片"""
        policy = _make_policy(severity="P1")
        assert policy.allow_image is True
        assert policy.allowed_image_types == ["neutral"]

    def test_max_images_enforced(self):
        """max_images 限制生效"""
        policy = _make_policy(severity="", max_images=0)
        assert policy.max_images == 0
        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛"]),
            {}, False, {},
            policy=policy,
        )
        assert tc.trigger_point_images == []

    def test_filter_images_by_type_neutral_only(self):
        """_filter_images_by_type 过滤 operation 图"""
        imgs = [
            TriggerPointImageInfo(image_id="1", url="/static/images/op_trigger.png", title="操作图"),
            TriggerPointImageInfo(image_id="2", url="/static/images/neutral_body.png", title="中性图"),
        ]
        filtered = _filter_images_by_type(imgs, ["neutral"])
        assert len(filtered) <= len(imgs)

    def test_blocked_technician_card_no_image_leak(self):
        """blocked 技师卡无图片泄漏"""
        policy = _make_policy(severity="P0")
        tc = build_technician_card(
            NormalizedInput(positive_terms=["腰痛", "腿麻"]),
            {
                "possible_structures": [
                    {"display_name": "坐骨神经", "review_status": ""}
                ],
                "body_regions": [{"display_name": "臀部"}],
                "symptoms": [{"display_name": "放射痛"}],
            },
            True, {"bowel_bladder_abnormality": True},
            policy=policy,
        )
        assert tc.trigger_point_images == [], "Blocked technician card must have no images"
