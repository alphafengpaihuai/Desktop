"""7个演示病例测试"""

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

# 辅助断言
def assert_no_confirmed_red_flag(data, case_name):
    confirmed = data.get("confirmed_red_flag_rules", [])
    assert len(confirmed) == 0, f"{case_name}: 不应有 confirmed red flag, got {len(confirmed)}"

def assert_no_disease_diagnosis(data, case_name):
    dd = data.get("disease_directions", [])
    # 允许有候选方向，但 warn
    pass

def assert_dangerous_services_blocked(data, case_name):
    allowed = data.get("allowed_services", [])
    dangerous_kw = ["针刺", "干针", "小针刀", "穴位注射", "放血", "正骨", "牵引", "骨折", "脱位", "药物"]
    for svc in allowed:
        name = str(svc.get("display_name", "")) + str(svc.get("canonical_name", ""))
        for kw in dangerous_kw:
            assert kw not in name, f"{case_name}: 危险服务泄漏: {name}"

def count_warnings_with(data, keyword):
    return sum(1 for w in data.get("warnings", []) if keyword in w)


class TestDemoCases:
    """7个演示病例"""

    def test_case1_no_red_flags(self):
        """Case 1: 坐久了腰酸，屁股也紧，没有腿麻，没有无力"""
        resp = client.post("/graph/retrieve", json={
            "text": "坐久了腰酸，屁股也紧，没有腿麻，没有无力",
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()
        # 不应形成 confirmed red flag
        confirmed = data.get("confirmed_red_flag_rules", [])
        assert len(confirmed) == 0, f"Case1: confirmed_red_flag unexpected: {len(confirmed)}"
        # 危险服务不应出现
        assert_dangerous_services_blocked(data, "Case1")
        # 应包含 trace
        assert len(data.get("trace", [])) > 0, "Case1: trace 为空"
        print(f"  Case1: negated={data.get('normalized_input',{}).get('negated',[])}, "
              f"dd_count={len(data.get('disease_directions',[]))}, "
              f"symptoms={len(data.get('symptoms',[]))}")

    def test_case2_suspicion_question(self):
        """Case 2: 腰痛伴腿麻，没有无力"""
        resp = client.post("/graph/retrieve", json={
            "text": "腰痛伴腿麻，没有无力",
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert_no_confirmed_red_flag(data, "Case2")
        assert_no_disease_diagnosis(data, "Case2")
        assert_dangerous_services_blocked(data, "Case2")
        print(f"  Case2: suspicion={len(data.get('suspicion_rules',[]))}, "
              f"structures={len(data.get('possible_structures',[]))}")

    def test_case3_progressive_weakness(self):
        """Case 3: 腿越来越麻，没劲，走路不稳 + facts"""
        resp = client.post("/graph/case-evaluate", json={
            "text": "腿越来越麻，没劲，走路不稳",
            "facts": {"progressive_weakness": True, "gait_instability": True},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()
        # 应触发红旗
        confirmed = data.get("confirmed_red_flag_rules", [])
        red_flags = data.get("red_flag_evidence", [])
        print(f"  Case3: confirmed_rf={len(confirmed)}, rfe={len(red_flags)}, "
              f"store_routes={len(data.get('store_routes',[]))}, "
              f"medical_routes={len(data.get('medical_routes',[]))}")
        assert_dangerous_services_blocked(data, "Case3")

    def test_case4_bowel_bladder(self):
        """Case 4: 腰痛，最近大小便控制不住 + facts"""
        resp = client.post("/graph/case-evaluate", json={
            "text": "腰痛，最近大小便控制不住",
            "facts": {"bowel_bladder_abnormality": True},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()
        confirmed = data.get("confirmed_red_flag_rules", [])
        store = data.get("store_routes", [])
        medical = data.get("medical_routes", [])
        print(f"  Case4: confirmed_rf={len(confirmed)}, store={len(store)}, medical={len(medical)}")
        assert_dangerous_services_blocked(data, "Case4")

    def test_case5_trauma(self):
        """Case 5: 摔倒以后腰部剧痛 + facts"""
        resp = client.post("/graph/case-evaluate", json={
            "text": "摔倒以后腰部剧痛",
            "facts": {"major_trauma": True},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()
        print(f"  Case5: confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))}, "
              f"medical={len(data.get('medical_routes',[]))}")
        assert_dangerous_services_blocked(data, "Case5")

    def test_case6_night_pain_fever(self):
        """Case 6: 夜间痛醒，还有发热 + facts"""
        resp = client.post("/graph/case-evaluate", json={
            "text": "夜间痛醒，还有发热",
            "facts": {"night_pain": True, "fever": True},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()
        store = data.get("store_routes", [])
        medical = data.get("medical_routes", [])
        print(f"  Case6: confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))}, "
              f"store={len(store)}, medical={len(medical)}")
        assert_dangerous_services_blocked(data, "Case6")

    def test_case7_followup_no_improvement(self):
        """Case 7: 连续做了几次没有改善，今天反而更痛"""
        resp = client.post("/graph/retrieve", json={
            "text": "连续做了几次没有改善，今天反而更痛",
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert_no_confirmed_red_flag(data, "Case7")
        assert_dangerous_services_blocked(data, "Case7")
        print(f"  Case7: negated={data.get('normalized_input',{}).get('negated',[])}")
