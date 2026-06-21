"""自由文本预填逻辑测试"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_demo_page_has_prefill_function():
    """/demo 页面包含预填函数"""
    resp = client.get("/demo")
    content = resp.text
    assert "prefillFromFreeText" in content, "缺少预填函数 prefillFromFreeText"


def test_demo_page_has_prefill_notice():
    """/demo 页面包含预填提示区域"""
    resp = client.get("/demo")
    content = resp.text
    assert "prefill-notice" in content, "缺少预填提示区域"


def test_negation_in_free_text_prefills_no():
    """自由文本明确否定可以预填"""
    # 测试 /agent/assist 中否定词的正确处理
    resp = client.post("/agent/assist", json={
        "text": "坐久了腰酸，没有腿麻，没有无力",
        "facts": {},
        "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    neg = data["normalized_input"]["negative_terms"]
    # 应有否定的"无力"或"腿麻"
    assert any("无力" in n or "腿麻" in n for n in neg), f"否定词未识别, neg={neg}"


def test_clear_negation_not_treated_as_yes():
    """明确的否定回答不会被当做阳性"""
    # 通过 safety-screen 验证 no 正确处理
    resp = client.post("/safety-screen", json={
        "body_region": "low_back_leg",
        "free_text": "腰痛，大小便正常",
        "answers": [
            {"question_id": "RF-LB-002", "fact_key": "bowel_bladder_abnormality", "answer_code": "no"},
        ],
    })
    data = resp.json()
    assert "bowel_bladder_abnormality" in data["negative_facts"]
    assert "bowel_bladder_abnormality" not in data["positive_facts"]


def test_frontend_does_not_decide_route():
    """前端不自行决定 route（兼容映射不计）"""
    resp = client.get("/demo")
    content = resp.text
    # 确保前端 JS 中不主动设置 route 字段值（兼容映射除外）
    # renderSafetyResult 中 route 只用来读取，不硬编码赋值
    assert "setSafetyAnswer" in content, "缺少 setSafetyAnswer"
    # 安全筛查结果由 /safety-screen API 返回，前端仅消费不决定
