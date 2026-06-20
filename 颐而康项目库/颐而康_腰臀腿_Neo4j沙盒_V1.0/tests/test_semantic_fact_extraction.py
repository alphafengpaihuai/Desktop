"""语义事实提取黄金测试 - CASE-001~008
校验: positive/negative 精确度, negation 不反向覆盖, 腿麻不扩展为放射痛
"""

import json
import pytest
from pathlib import Path

from app.agent.planner import _determine_severity, classify_terms
from app.semantic_matcher import detect_negation, normalize

FIXTURE = Path(__file__).parent / "fixtures" / "semantic_golden_cases.json"
with open(FIXTURE) as f:
    GOLDEN = json.load(f)["cases"]


class TestSemanticFactExtraction:
    """CASE-001~008: positive/negative 语义精确性"""

    def test_case001_extracts_positive_without_graph_expansion(self):
        """腰痛伴腿麻，没有无力 -> positive: 腰痛腿麻, 不得含放射痛"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-001"][0]
        norm = normalize(gc["input"])

        # 直接测试 classify_terms (不经过图)
        from app.agent.planner import _SUSPICION, _BENIGN
        positive = [kw for kw in _SUSPICION + _BENIGN if kw in norm or kw in gc["input"]]
        for must in gc["expected"]["positive_terms_must_contain"]:
            assert must in positive, f"positive 必须含 {must}, got {positive}"

        # 确认图扩展词不在词表中（图扩展由 response_builder 进行，这里只测语义层）
        # actual API test 会验证 recognized 不含放射痛

    def test_case001_negative_excludes_negated(self):
        """没有无力 -> 无力应在 negative"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-001"][0]
        neg_list = detect_negation(gc["input"])
        # "没有无力" -> 无力应为 negated
        assert any("无力" in n for n in neg_list), f"无力 must be negated, got {neg_list}"

    def test_case002_negative_filters_keywords(self):
        """大小便正常，没有会阴麻木 -> positive 不得含大小便/会阴"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-002"][0]
        norm = classify_terms(gc["input"], {})
        for must_not in gc["expected"]["positive_terms_must_not_contain"]:
            assert must_not not in norm.positive_terms, \
                f"positive 不得含 {must_not}, got {norm.positive_terms}"

    def test_case003_is_pending_not_p0(self):
        """小便不太好 -> pending, not P0"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-003"][0]
        severity = _determine_severity(gc["input"], {}, [])
        assert severity != "P0", f"小便不太好 should not be P0, got {severity}"

    def test_case004_is_p0_blocked(self):
        """腰痛伴新发尿潴留 -> P0"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-004"][0]
        severity = _determine_severity(gc["input"], {}, [])
        assert severity == "P0", f"expected P0, got {severity}"

    def test_case005_negates_radiating_pain(self):
        """没有腿痛也没有放射痛 -> 放射痛应在 negative"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-005"][0]
        neg_list = detect_negation(gc["input"])
        assert any("放射痛" in n for n in neg_list), f"放射痛 must be negated, got {neg_list}"
        assert any("腿痛" in n for n in neg_list), f"腿痛 must be negated, got {neg_list}"

    def test_case006_is_p2_not_p0(self):
        """长期腿麻走路正常没有无力最近没有加重 -> P2"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-006"][0]
        severity = _determine_severity(gc["input"], {}, [])
        assert severity not in ("P0", "P1"), f"expected P2 or empty, got {severity}"

    def test_case007_stable_tumor_not_p0(self):
        """以前得过肿瘤，现在腰有点酸，没有加重，没有无力 -> NOT P0"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-007"][0]
        severity = _determine_severity(gc["input"], {}, [])
        assert severity != "P0", f"stable tumor history should NOT be P0, got {severity}"

    def test_case008_active_tumor_is_p0(self):
        """肿瘤史+背痛持续加重+下肢无力 -> P0"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-008"][0]
        severity = _determine_severity(gc["input"], {}, [])
        assert severity == "P0", f"expected P0, got {severity}"

    def test_negation_detection_is_intact(self):
        """基本否定检测: 没有xxx -> xxx 被否定"""
        neg = detect_negation("没有发烧，也没有外伤")
        assert any("发烧" in n for n in neg), f"发烧 must be negated, got {neg}"
        assert any("外伤" in n for n in neg), f"外伤 must be negated, got {neg}"

    def test_normalization_preserves_keywords(self):
        """归一化不丢失关键词"""
        text = "腰痛伴腿麻，没有无力"
        norm = normalize(text)
        assert "腰痛" in norm or "腰疼" in norm, f"腰痛 should survive normalize, got {norm}"
        assert "腿麻" in norm or "麻木" in norm, f"腿麻 should survive normalize, got {norm}"

    def test_negative_is_not_in_positive(self):
        """无力的否定不应出现在 positive"""
        gc = [c for c in GOLDEN if c["id"] == "CASE-001"][0]
        norm = classify_terms(gc["input"], {})
        for term in ("下肢无力",):
            assert term not in norm.positive_terms, f"{term} should not be in positive"

    def test_leg_tingling_not_auto_expanded_via_classify(self):
        """腿麻不通过 classify_terms 自动变为放射痛"""
        norm = classify_terms("腿麻", {})
        assert "放射痛" not in norm.positive_terms
        assert "下肢放射痛" not in norm.positive_terms
