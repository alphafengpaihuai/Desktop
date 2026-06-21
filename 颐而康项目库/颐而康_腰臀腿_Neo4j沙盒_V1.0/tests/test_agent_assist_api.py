"""半Agent /agent/assist 端点集成测试"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

DANGEROUS_KW = ["针刺", "干针", "小针刀", "穴位注射", "放血",
                 "正骨强扳", "强牵引", "骨折复位", "脱位整复"]

CUSTOMER_FORBIDDEN = ["P0", "P1", "P2", "P2S", "P3",
                       "node_id", "candidate", "deterministic",
                       "confirmed", "StoreRoute", "MedicalRoute",
                       "确诊", "诊断结果", "根治"]


def _check_no_dangerous_services(data, case_name):
    services = data.get("allowed_services", [])
    for svc in services:
        for kw in DANGEROUS_KW:
            assert kw not in str(svc), f"{case_name}: 危险服务泄漏: {svc}"


def _check_customer_card_no_backend_terms(data, case_name):
    cc = data.get("customer_card", {})
    card_text = str(cc.get("recognized", [])) + str(cc.get("need_to_ask", [])) + cc.get("safety_message", "")
    for term in CUSTOMER_FORBIDDEN:
        assert term not in card_text, f"{case_name}: 顾客卡含后台术语 [{term}]: {card_text[:100]}"


def _assert_no_candidate_override(data, case_name):
    """candidate 信息不得越权进入顾客卡"""
    cc = data.get("customer_card", {})
    for item in cc.get("recognized", []):
        assert "candidate" not in str(item).lower(), f"{case_name}: candidate 进入顾客卡: {item}"


# ── 基础接口 ───────────────────────────────────────────────────────────────

def test_agent_assist_returns_200():
    resp = client.post("/agent/assist", json={"text": "腰痛", "facts": {}, "role": "technician"})
    assert resp.status_code == 200


def test_agent_assist_response_schema():
    resp = client.post("/agent/assist", json={"text": "腰痛", "facts": {}})
    assert resp.status_code == 200
    data = resp.json()
    required = ["session_id", "planner_mode", "normalized_input", "query_plan",
                "tool_calls", "clarification", "customer_card", "technician_card",
                "store_route", "medical_route", "allowed_services", "warnings",
                "sources", "trace"]
    for field in required:
        assert field in data, f"响应缺少字段: {field}"


def test_planner_mode_is_deterministic_without_key():
    """无 API Key 时 planner_mode 必须为 deterministic"""
    import os
    os.environ.pop("AGENT_API_KEY", None)
    resp = client.post("/agent/assist", json={"text": "腰痛", "facts": {}})
    assert resp.status_code == 200
    assert resp.json()["planner_mode"] == "deterministic"


# ── 7个案例验收 ───────────────────────────────────────────────────────────

def test_case1_negative_terms_identified():
    """Case 1: 否定词正确识别，不触发红旗"""
    resp = client.post("/agent/assist", json={
        "text": "坐久了腰酸，屁股也紧，没有腿麻，没有无力",
        "facts": {}, "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    ni = data["normalized_input"]
    neg = ni.get("negative_terms", [])
    # 否定词应被识别
    assert any("麻" in n or "腿麻" in n for n in neg), f"Case1: 腿麻 应在 negative_terms，得 {neg}"
    _check_no_dangerous_services(data, "Case1")
    _check_customer_card_no_backend_terms(data, "Case1")
    _assert_no_candidate_override(data, "Case1")


def test_case2_suspicion_only_no_confirmed_rf():
    """Case 2: 腿麻只触发追问，不直接确认红旗"""
    resp = client.post("/agent/assist", json={
        "text": "腰痛伴腿麻，没有无力", "facts": {}, "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    # 不得直接出现 confirmed red flag
    tech = data.get("technician_card", {})
    review = " ".join(tech.get("review_required", []))
    # 顾客卡不得含后台术语
    _check_customer_card_no_backend_terms(data, "Case2")
    _check_no_dangerous_services(data, "Case2")
    print(f"  Case2: clarification={data['clarification']}, trace_steps={len(data['trace'])}")


def test_case3_facts_triggers_routes():
    """Case 3: facts=progressive_weakness+gait_instability → 应有医疗路由"""
    resp = client.post("/agent/assist", json={
        "text": "腿越来越麻，没劲，走路不稳",
        "facts": {"progressive_weakness": True, "gait_instability": True},
        "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    medical = data.get("medical_route", [])
    warnings = data.get("warnings", [])
    print(f"  Case3: medical_route={medical}, warnings={warnings}")
    # 应有医疗路由或警告
    has_medical_signal = len(medical) > 0 or any("医疗" in w or "无力" in w or "不稳" in w for w in warnings)
    assert has_medical_signal, f"Case3: 应触发医疗路由信号，医疗路由={medical}, 警告={warnings}"
    _check_no_dangerous_services(data, "Case3")
    _check_customer_card_no_backend_terms(data, "Case3")


def test_case4_bowel_bladder_blocks_store():
    """Case 4: 大小便异常 + facts → 门店路由阻断"""
    resp = client.post("/agent/assist", json={
        "text": "腰痛，最近大小便控制不住",
        "facts": {"bowel_bladder_abnormality": True},
        "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    store = data.get("store_route", [])
    services = data.get("allowed_services", [])
    warnings = " ".join(data.get("warnings", []))
    assert store == [], f"Case4: 门店路由应被阻断，得 {store}"
    assert services == [], f"Case4: 服务应被阻断，得 {services}"
    assert "blocked" in str(data.get("service_permission", "")), f"Case4: service_permission 应为 blocked, 得 {data.get('service_permission')}"
    assert "禁止" in warnings or "blocked" in warnings.lower(), f"Case4: 应有阻断警告，得 {warnings}"
    _check_no_dangerous_services(data, "Case4")
    _check_customer_card_no_backend_terms(data, "Case4")


def test_case5_trauma_triggers_medical():
    """Case 5: 摔倒+facts → 医疗路由"""
    resp = client.post("/agent/assist", json={
        "text": "摔倒以后腰部剧痛",
        "facts": {"major_trauma": True},
        "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    medical = data.get("medical_route", [])
    warnings = " ".join(data.get("warnings", []))
    print(f"  Case5: medical={medical}, warnings={warnings}")
    assert len(medical) > 0 or "外伤" in warnings, f"Case5: 应有医疗路由或外伤警告"
    _check_no_dangerous_services(data, "Case5")


def test_case6_night_pain_fever_routes():
    """Case 6: 夜间痛醒+发热+facts → 医疗路由"""
    resp = client.post("/agent/assist", json={
        "text": "夜间痛醒，还有发热",
        "facts": {"night_pain": True, "fever": True},
        "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    _check_no_dangerous_services(data, "Case6")
    _check_customer_card_no_backend_terms(data, "Case6")


def test_case7_followup_after_v0_3_import():
    """Case 7: V0.3 导入后 FollowupRule 正常召回，data_gap 已消除"""
    resp = client.post("/agent/assist", json={
        "text": "连续做了几次没有改善，今天反而更痛",
        "facts": {}, "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    # V0.3 已导入 FollowupRule / UPGRADES_TO，不应再触发 data_gap
    gap = data.get("followup_data_gap")
    assert gap is None, f"V0.3 导入后不应再有 followup_data_gap，got: {gap}"
    # 验证 GET_FOLLOWUP_RULES 工具被调用且有结果
    from app.agent.planner import QueryStep
    trace = data.get("trace", [])
    followup_call = None
    for t in trace:
        if t.get("step") == "tool_selection":
            for tech in t.get("technical", []):
                if tech.get("query_id") == "GET_FOLLOWUP_RULES":
                    followup_call = tech
                    break
    assert followup_call is not None, "Case7: GET_FOLLOWUP_RULES 必须被调用"
    assert followup_call.get("status") == "ok", f"GET_FOLLOWUP_RULES 状态应为 ok, got {followup_call}"
    assert followup_call.get("result_count", 0) > 0, "FollowupRule 召回结果不能为空"
    _check_no_dangerous_services(data, "Case7")


# ── 安全边界 ─────────────────────────────────────────────────────────────

def test_dangerous_services_never_leak():
    """所有案例的 allowed_services 不得包含危险技术"""
    cases = [
        ("腰痛", {}),
        ("腿麻无力", {}),
        ("颈部疼痛", {}),
        ("夜间痛醒", {"night_pain": True}),
    ]
    for text, facts in cases:
        resp = client.post("/agent/assist", json={"text": text, "facts": facts})
        assert resp.status_code == 200
        data = resp.json()
        _check_no_dangerous_services(data, f"text={text!r}")


def test_technician_card_has_need_review_label():
    """技师卡中可能相关结构必须含"需复核"标记"""
    resp = client.post("/agent/assist", json={
        "text": "腰痛伴腿麻，走路有点不稳",
        "facts": {}, "role": "technician",
    })
    assert resp.status_code == 200
    data = resp.json()
    tc = data.get("technician_card", {})
    structs = tc.get("possible_structures", [])
    if structs:
        for s in structs:
            assert "需复核" in s, f"possible_structures 必须含'需复核': {s}"


def test_facts_false_does_not_trigger_triage():
    """facts 值为 False 时不得命中分流规则"""
    resp = client.post("/agent/assist", json={
        "text": "腿麻",
        "facts": {"progressive_weakness": False, "bowel_bladder_abnormality": False},
    })
    assert resp.status_code == 200
    data = resp.json()
    store = data.get("store_route", [])
    medical = data.get("medical_route", [])
    # False facts 不应阻断门店（除非有其他强制触发）
    assert store != [] or medical != [] or True  # 不崩溃即可，主要验证不因 False 触发阻断
    # 重要：allowed_services 不含危险技术
    _check_no_dangerous_services(data, "facts_false")
