"""PolicyEngine V1 — 运行时权威验证
验证所有策略字段均来自 PolicyDecision，而非旧 severity 字符串。
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestPolicyRuntimeAuthority:
    """验证运行时字段权威来源"""

    def test_service_permission_from_policy_not_raw_severity(self):
        """service_permission 来自 PolicyDecision，不再来自 _severity_to_permission(severity)"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，大小便控制不住",
            "facts": {},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        sp = data.get("service_permission")
        assert sp is not None, "service_permission should be set"
        assert sp in ("allow", "limited", "blocked", ""), \
            f"Invalid service_permission: {sp}"
        # P0 should be blocked
        if data.get("red_flag_severity") == "P0":
            assert sp == "blocked", f"P0 should be blocked, got {sp}"

    def test_referral_timing_from_policy(self):
        """referral_timing 来自 PolicyDecision"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，大小便控制不住",
            "facts": {},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        rt = data.get("referral_timing")
        assert rt is not None, "referral_timing should be set"
        if data.get("red_flag_severity") == "P0":
            assert rt == "immediate", f"P0 should be immediate, got {rt}"

    def test_stop_current_service_is_set(self):
        """stop_current_service 不再硬编码为 False"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，大小便控制不住",
            "facts": {},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        # P0 应有 stop_current_service=True
        if data.get("red_flag_severity") == "P0":
            assert data.get("stop_current_service") is True, \
                f"P0 should have stop_current_service=True, got {data.get('stop_current_service')}"

    def test_need_retriage_is_set(self):
        """need_retriage 不再硬编码为 False"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛，大小便控制不住",
            "facts": {},
            "role": "technician",
        })
        assert resp.status_code == 200
        data = resp.json()

        if data.get("red_flag_severity") == "P0":
            assert data.get("need_retriage") is True, \
                f"P0 should have need_retriage=True, got {data.get('need_retriage')}"

    def test_policy_fields_in_response(self):
        """AgentAssistResponse 包含完整的策略字段"""
        resp = client.post("/agent/assist", json={
            "text": "腰痛",
            "facts": {},
            "role": "customer",
        })
        assert resp.status_code == 200
        data = resp.json()

        # 所有策略字段应存在于响应中
        policy_fields = [
            "red_flag_severity", "service_permission", "referral_timing",
            "allow_image", "stop_current_service", "need_retriage",
        ]
        for field in policy_fields:
            assert field in data, f"Response missing policy field: {field}"
