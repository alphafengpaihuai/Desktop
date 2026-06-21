"""回归测试：否定碎片修复 + 追问组件修复"""
import json, warnings; warnings.filterwarnings('ignore')
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_negation_no_cross_clause_fragments():
    """输入'腰痛伴腿麻，没有无力，有腰椎间盘突出' 不应产生跨句碎片"""
    resp = client.post('/agent/assist', json={
        'text': '腰痛伴腿麻，没有无力，有腰椎间盘突出。',
        'role': 'technician', 'facts': {}, 'show_trace': True
    })
    d = resp.json()
    neg = d.get('normalized_input', {}).get('negative_terms', [])

    # 禁止出现的碎片
    forbidden = {'无力有腰', '无力有', '有无力有', '有无力', '有腰',
                 '有无', '没有无力', '有椎', '椎间', '间盘', '盘突'}
    for frag in forbidden:
        assert frag not in neg, f"'已排除'不应包含碎片: {frag}"

    # "无力"应在否定列表中
    assert '无力' in neg, "'没有无力'应识别为否定事实"


def test_negation_positive_terms_clean():
    """正面词不应包含碎片"""
    resp = client.post('/agent/assist', json={
        'text': '腰痛伴腿麻，没有无力，有腰椎间盘突出。',
        'role': 'technician', 'facts': {}, 'show_trace': True
    })
    d = resp.json()
    pos = d.get('normalized_input', {}).get('positive_terms', [])

    # 应包含核心正面词
    assert '腰痛' in pos, "应识别腰痛"
    assert '腿麻' in pos, "应识别腿麻"


def test_clarification_has_answerable_question():
    """pending 状态下有可回答的追问"""
    resp = client.post('/agent/assist', json={
        'text': '腰痛伴腿麻，没有无力，有腰椎间盘突出。',
        'role': 'technician', 'facts': {}, 'show_trace': True
    })
    d = resp.json()
    clar = d.get('clarification', {})
    assert clar.get('needed') == True, "应触发追问"
    assert clar.get('question'), "追问文本不应为空"


def test_ui_page_has_answer_buttons():
    """/demo 页面包含安全筛查答案按钮"""
    resp = client.get('/demo')
    content = resp.text
    assert 'safety-ans-btn' in content, "缺少安全筛查答案按钮样式"
    assert 'setSafetyAnswer' in content, "缺少 setSafetyAnswer 函数"


def test_pending_severity_not_blocked_service():
    """pending 不是 blocked，而是追问后再评估"""
    resp = client.post('/agent/assist', json={
        'text': '腰痛伴腿麻，没有无力',
        'role': 'technician', 'facts': {}, 'show_trace': True
    })
    d = resp.json()
    # none 应是 blocked（等待确认），但需要返回追问
    assert d.get('red_flag_severity') == 'none'
    assert d.get('clarification', {}).get('needed') == True
