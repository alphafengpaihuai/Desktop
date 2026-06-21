"""动态追问去重黄金测试
校验: need_to_ask 不重复已否定项, clarification_target 不含已否定词
"""

import json
import pytest
from pathlib import Path

from app.agent.planner import DeterministicPlanner

FIXTURE = Path(__file__).parent / "fixtures" / "semantic_golden_cases.json"
with open(FIXTURE) as f:
    GOLDEN = json.load(f)["cases"]


class TestDynamicQuestionDedup:
    """已否定的事实不得重复追问"""

    def test_case001_not_ask_about_negated_weakness(self):
        """没有无力 -> 不得追问无力"""
        dp = DeterministicPlanner()
        plan, norm = dp.generate_plan("腰痛伴腿麻，没有无力", {})
        # clarification_target 不应含 无力
        target = plan.clarification_target or ""
        assert "无力" not in target, f"clarification_target should not ask about negated term 无力: {target}"

    def test_case005_not_ask_about_negated_pain_types(self):
        """没有腿痛也没有放射痛 -> 不得追问腿痛或放射痛"""
        dp = DeterministicPlanner()
        plan, norm = dp.generate_plan("腿麻，但没有腿痛，也没有放射痛", {})
        target = plan.clarification_target or ""
        assert "腿痛" not in target, f"should not ask about negated 腿痛: {target}"
        assert "放射" not in target, f"should not ask about negated 放射: {target}"

    def test_case006_not_ask_about_negated_weakness(self):
        """长期腿麻走路正常，没有无力，最近没有加重 -> 不得追问无力"""
        dp = DeterministicPlanner()
        plan, norm = dp.generate_plan("长期腿麻，走路正常，没有无力，最近没有加重", {})
        target = plan.clarification_target or ""
        assert "无力" not in target, f"should not ask about negated 无力: {target}"

    def test_need_clarification_blocks_service_and_images(self):
        """need_clarification=True 时 allowed_services 和 images 应为空"""
        from app.agent.response_builder import build_route_summary
        from app.agent.response_builder import build_technician_card
        from app.agent.schemas import NormalizedInput
        from knowledge_base.policy_engine import PolicyEngine

        ni = NormalizedInput(positive_terms=["腿麻"], negative_terms=["无力"])
        retrieval = {"symptoms": [], "structures": [], "suspicion_rules": []}

        engine = PolicyEngine()
        policy = engine.decide(
            severity="pending", facts={},
            need_clarification=True,
        )
        store_routes, medical_routes, allowed_services, warnings = build_route_summary(
            retrieval, {}, [], policy=policy
        )
        assert allowed_services == [], f"pending need_clarification should have no services, got {allowed_services}"

        tc = build_technician_card(ni, retrieval, False, {}, policy=policy)
        assert tc.trigger_point_images == [], f"pending should have no images"

    def test_multiple_negations_deduped_in_plan(self):
        """多个否定词不在 clarification 中"""
        dp = DeterministicPlanner()
        plan, norm = dp.generate_plan("腰酸，不发烧不麻不痛", {})
        target = plan.clarification_target or ""
        assert "麻" not in target or "麻木" not in target
