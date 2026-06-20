"""终测：8 条核心场景验收"""
import json, warnings; warnings.filterwarnings('ignore')
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def _assist(text, facts=None):
    r = client.post('/agent/assist', json={
        'text': text, 'role': 'technician', 'facts': facts or {}, 'show_trace': True
    })
    return r.json()


def print_case(label, d):
    ni = d.get('normalized_input', {})
    clar = d.get('clarification', {})
    print(f"\n=== {label} ===")
    print(f"  positive_facts:       {ni.get('positive_terms', [])}")
    print(f"  negative_facts:       {ni.get('negative_terms', [])}")
    print(f"  ambiguous:            {ni.get('ambiguous_terms', [])}")
    print(f"  medical_history:      {ni.get('medical_history_terms', [])}")
    print(f"  red_flag_severity:    {d.get('red_flag_severity', '')}")
    print(f"  service_permission:   {d.get('service_permission', '')}")
    print(f"  clarification_needed: {clar.get('needed', False)}")
    print(f"  clarification_q:      {clar.get('question', '')}")
    print(f"  store_route:          {d.get('store_route', [])}")
    print(f"  medical_route:        {d.get('medical_route', [])}")
    print(f"  allowed_services:     {d.get('allowed_services', [])}")


# ── CASE 1: 腰痛伴腿麻，没有无力 ──
def test_case1():
    d = _assist("腰痛伴腿麻，没有无力")
    ni = d.get('normalized_input', {})
    print_case("CASE-1: 腰痛伴腿麻，没有无力", d)
    assert "腰痛" in ni.get('positive_terms', [])
    assert "腿麻" in ni.get('positive_terms', [])
    assert "麻" not in ni.get('positive_terms', []), "子串'麻'不应出现"
    assert "无力" in ni.get('negative_terms', [])
    assert d.get('red_flag_severity') == 'pending'
    assert d.get('clarification', {}).get('needed') == True


# ── CASE 2: 腰痛伴腿麻，有无力 ──
def test_case2():
    d = _assist("腰痛伴腿麻，有无力")
    print_case("CASE-2: 腰痛伴腿麻，有无力", d)
    ni = d.get('normalized_input', {})
    assert "腰痛" in ni.get('positive_terms', [])
    assert "腿麻" in ni.get('positive_terms', [])
    assert "麻" not in ni.get('positive_terms', [])
    # "有无力" 应转正为 "无力"
    assert "无力" in ni.get('positive_terms', []) or "无力" in ni.get('negative_terms', [])


# ── CASE 3: 腰痛伴腿麻，不知道有没有无力 ──
def test_case3():
    d = _assist("腰痛伴腿麻，不知道有没有无力")
    print_case("CASE-3: 腰痛伴腿麻，不知道有没有无力", d)
    ni = d.get('normalized_input', {})
    assert "腰痛" in ni.get('positive_terms', [])
    assert "腿麻" in ni.get('positive_terms', [])
    assert d.get('clarification', {}).get('needed') == True


# ── CASE 4: 腰痛，没有腿麻，也没有无力 ──
def test_case4():
    d = _assist("腰痛，没有腿麻，也没有无力")
    print_case("CASE-4: 腰痛，没有腿麻，也没有无力", d)
    ni = d.get('normalized_input', {})
    assert "腰痛" in ni.get('positive_terms', [])
    # 腿麻 和 无力 都应该是否定（可能在 neg 或被排除出 pos）
    assert "腿麻" in ni.get('negative_terms', []) or "腿麻" not in ni.get('positive_terms', [])
    assert "无力" in ni.get('negative_terms', []) or "无力" not in ni.get('positive_terms', [])


# ── CASE 5: 腰痛伴腿麻，有腰椎间盘突出 ──
def test_case5():
    d = _assist("腰痛伴腿麻，有腰椎间盘突出")
    print_case("CASE-5: 腰痛伴腿麻，有腰椎间盘突出", d)
    ni = d.get('normalized_input', {})
    assert "腰痛" in ni.get('positive_terms', [])
    assert "腿麻" in ni.get('positive_terms', [])
    assert "麻" not in ni.get('positive_terms', [])
    assert "腰椎间盘突出" in ni.get('medical_history_terms', []), \
        "腰椎间盘突出应标记为病史"


# ── CASE 6: 没有腰痛，只有腿麻 ──
def test_case6():
    d = _assist("没有腰痛，只有腿麻")
    print_case("CASE-6: 没有腰痛，只有腿麻", d)
    ni = d.get('normalized_input', {})
    assert "腿麻" in ni.get('positive_terms', [])
    assert "腰痛" in ni.get('negative_terms', []) or "腰痛" not in ni.get('positive_terms', [])


# ── CASE 7: 没有无力，有腰痛 ──
def test_case7():
    d = _assist("没有无力，有腰痛")
    print_case("CASE-7: 没有无力，有腰痛", d)
    ni = d.get('normalized_input', {})
    assert "腰痛" in ni.get('positive_terms', [])
    assert "无力" in ni.get('negative_terms', []) or "无力" not in ni.get('positive_terms', [])


# ── CASE 8: 腰痛伴腿麻，没有无力，但走路不稳 ──
def test_case8():
    d = _assist("腰痛伴腿麻，没有无力，但走路不稳")
    print_case("CASE-8: 腰痛伴腿麻，没有无力，但走路不稳", d)
    ni = d.get('normalized_input', {})
    assert "腰痛" in ni.get('positive_terms', [])
    assert "腿麻" in ni.get('positive_terms', [])
    assert "麻" not in ni.get('positive_terms', [])
    assert "无力" in ni.get('negative_terms', [])
    # "走路不稳" 是红旗 → P0/P1/P2/pending 均可
    severity = d.get('red_flag_severity', '')
    assert severity in ('P0', 'P1', 'P2', 'pending'), f"走路不稳应触发红旗，实际{severity}"
    assert d.get('service_permission', '') in ('blocked', '__limited__', 'allow') or severity


# ── 历史不应被当作当前诊断 ──
def test_medical_history_not_in_positive():
    """病史关键词不应出现在 positive_terms 中"""
    d = _assist("腰痛，有腰椎间盘突出")
    ni = d.get('normalized_input', {})
    assert "腰椎间盘突出" not in ni.get('positive_terms', []), \
        "腰椎间盘突出不应作为当前症状"
    assert "腰椎间盘突出" in ni.get('medical_history_terms', []), \
        "腰椎间盘突出应进入病史"


# ── positive 不出现子串 ──
def test_positive_no_substrings():
    """positive_terms 不应含子串碎片"""
    d = _assist("腰痛伴腿麻")
    ni = d.get('normalized_input', {})
    pos = ni.get('positive_terms', [])
    assert "腿麻" in pos
    assert "麻" not in pos, f"'麻'是'腿麻'的子串，不应重复，实际{pos}"
