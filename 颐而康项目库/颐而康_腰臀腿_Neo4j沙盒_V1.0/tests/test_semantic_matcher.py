"""语义匹配器测试"""

import pytest

from app.semantic_matcher import detect_negation, normalize, segment_terms


def test_normalize_chinese():
    assert normalize("腰痛") == "腰痛"
    assert normalize("腰　痛") == "腰痛"
    assert normalize("腰痛！") == "腰痛"


def test_segment_chinese():
    terms = segment_terms("坐久了腰酸")
    assert "腰酸" in terms or "坐久" in terms


def test_negation_detection():
    text = "没有腿麻，没有无力"
    negated = detect_negation(text)
    assert any("腿麻" in n or "无力" in n for n in negated), f"got {negated}"


def test_negation_limited_scope():
    # 否定词后面限定范围内
    text = "没有腿麻和不适"
    negated = detect_negation(text)
    print(f"negated: {negated}")


def test_no_negation():
    text = "腰酸痛"
    negated = detect_negation(text)
    assert len(negated) == 0, f"unexpected {negated}"
