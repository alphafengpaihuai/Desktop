"""否定传播黄金测试
校验: 否定事实不得被图谱反向覆盖，不得出现在 customer recognized 或 need_to_ask 中
"""

import json
import pytest
from pathlib import Path

from app.semantic_matcher import detect_negation, normalize
from app.agent.planner import classify_terms, _determine_severity

FIXTURE = Path(__file__).parent / "fixtures" / "semantic_golden_cases.json"
with open(FIXTURE) as f:
    GOLDEN = json.load(f)["cases"]


class TestNegationPropagation:
    """否定语义不得被关键词反向覆盖"""

    def test_detect_negation_handles_double_negation(self):
        """没有无力 -> 无力是被否定项"""
        neg = detect_negation("腰痛伴腿麻，没有无力")
        assert any("无力" in n for n in neg), f"无力 should be negated, got {neg}"

    def test_detect_negation_handles_也_negation(self):
        """也没有放射痛 -> 放射痛是被否定项"""
        neg = detect_negation("腿麻，但没有腿痛，也没有放射痛")
        assert any("放射痛" in n for n in neg), f"放射痛 should be negated, got {neg}"

    def test_normal_negation_reduces_red_flag(self):
        """大小便正常 不得触发红旗"""
        from app.agent.planner import _has_red_flag_in_text
        neg = detect_negation("腰痛，大小便正常，没有会阴麻木")
        has_rf = _has_red_flag_in_text("腰痛，大小便正常，没有会阴麻木", neg)
        assert not has_rf, "大小便正常 should not trigger red flag"

    def test_normal_negation_on_会阴(self):
        """没有会阴麻木 -> 会阴麻木 被否定"""
        neg = detect_negation("腰痛，大小便正常，没有会阴麻木")
        assert any("会阴" in n or "麻木" in n for n in neg), f"会阴麻木 should be negated, got {neg}"

    def test_negation_reduces_severity(self):
        """没有胸痛，最近腰痛 -> severity 不应为 P0"""
        severity = _determine_severity(
            "没有胸痛，最近腰痛",
            {},
            ["胸痛"],
        )
        assert severity != "P0", f"no chest pain should not trigger P0, got {severity}"

    def test_negation_persists_through_classify(self):
        """否定词在 classify_terms 中正确进入 negative_terms"""
        norm = classify_terms("腰痛伴腿麻，没有无力", {})
        # 无力 应在 negative （由 segment_terms 追加或关键词表匹配）
        has_neg = "无力" in norm.negative_terms or any("无力" in n for n in norm.negative_terms)
        assert has_neg, f"无力 should be in negative_terms through classify, got {norm.negative_terms}"

    def test_negation_of_发热(self):
        """没有发热，就是腰疼 -> 发热不应在 positive"""
        from app.agent.planner import _STRONG_RED_FLAG
        text = "没有发热，就是腰疼"
        neg = detect_negation(text)
        norm = normalize(text)
        positive = [kw for kw in _STRONG_RED_FLAG if kw in norm and not any(kw in n for n in neg)]
        assert "发热" not in positive, f"发热 should not be in positive (negated)"

    def test_negation_fragments_are_not_acceptable(self):
        """negative_terms 不应包含无意义的碎片子串"""
        norm = classify_terms("腰痛，大小便正常，没有会阴麻木", {})
        # 碎片如 "有会" "阴麻" 等不应出现
        fragments = {"有会", "阴麻", "有阴", "会麻"}
        for frag in fragments:
            assert frag not in norm.negative_terms, f"fragment '{frag}' should not be in negative_terms"

    def test_classify_sets_positive_not_from_negated_text(self):
        """classify_terms: 否定词不在 positive"""
        norm = classify_terms("没有外伤，最近腰痛", {})
        assert "外伤" not in norm.positive_terms, f"外伤 should not be positive"
        assert "腰痛" in norm.positive_terms or "腰疼" in norm.positive_terms
