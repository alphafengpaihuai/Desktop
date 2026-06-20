"""图谱极性黄金测试
校验: 腿麻不被图谱扩展为下肢放射痛; 否定不反向覆盖; positive/negative 不被混入
"""

import json
import pytest
from pathlib import Path

from app.semantic_matcher import detect_negation
from app.agent.planner import classify_terms, _SUSPICION

FIXTURE = Path(__file__).parent / "fixtures" / "semantic_golden_cases.json"
with open(FIXTURE) as f:
    GOLDEN = json.load(f)["cases"]


class TestGraphPolarity:
    """图谱: 否定不反向覆盖，腿麻不扩展为放射痛"""

    def test_leg_tingling_is_positive_not_negated(self):
        """腿麻为阳性，非否定"""
        norm = classify_terms("腿麻", {})
        assert "腿麻" in norm.positive_terms or "麻" in norm.positive_terms, \
            f"腿麻 should be positive, got {norm.positive_terms}"

    def test_radiating_pain_not_in_leg_tingling_positive(self):
        """单纯腿麻不生成放射痛 positive"""
        norm = classify_terms("腿麻", {})
        for exp in ("下肢放射痛", "放射痛", "放射"):
            assert exp not in norm.positive_terms, f"{exp} should not be in positive from 腿麻 alone"

    def test_suspicion_list_does_not_contain_放射痛_direct(self):
        """_SUSPICION 词表不直接含放射痛"""
        assert "放射痛" not in _SUSPICION
        assert "下肢放射" not in _SUSPICION

    def test_negated_NOT_in_positive_classify(self):
        """classify_terms: negated 词不在 positive"""
        norm = classify_terms("没有大小便异常", {})
        assert "大小便" not in norm.positive_terms, f"negated 大小便 should not be positive"

    def test_negation_detect_covers_会阴麻木_interaction(self):
        """没有会阴麻木 -> 会阴麻木 被否定"""
        neg = detect_negation("腰痛，大小便正常，没有会阴麻木")
        assert any("会阴" in n for n in neg), f"会阴 should be negated, got {neg}"
        assert any("麻木" in n for n in neg), f"麻木 should be negated, got {neg}"

    def test_severity_pending_blocks_service(self):
        """pending severity blocks services"""
        from app.agent.planner import _allow_service_for_severity
        assert not _allow_service_for_severity("pending", False)
        assert not _allow_service_for_severity("P0", False)
        assert _allow_service_for_severity("P1", False)
        assert _allow_service_for_severity("", False)

    def test_severity_pending_blocks_image(self):
        """pending severity blocks images"""
        from app.agent.planner import _allow_image_for_severity
        assert not _allow_image_for_severity("pending", False)
        assert not _allow_image_for_severity("P0", False)
        assert _allow_image_for_severity("P1", False)
        assert _allow_image_for_severity("", False)
