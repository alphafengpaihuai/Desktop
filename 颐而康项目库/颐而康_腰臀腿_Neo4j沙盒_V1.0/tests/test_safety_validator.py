"""安全验证器测试"""

from app.safety_validator import check_dangerous_services, validate_retrieval_output


def test_check_dangerous_services_blocks():
    services = [
        {"display_name": "按摩", "canonical_name": "manual therapy"},
        {"display_name": "针刺治疗", "canonical_name": "acupuncture"},
        {"display_name": "小针刀疗法", "canonical_name": "needle knife"},
    ]
    safe, dangerous = check_dangerous_services(services)
    assert len(dangerous) == 2
    assert len(safe) == 1
    assert safe[0]["display_name"] == "按摩"


def test_validate_blocks_dangerous():
    output = {
        "symptoms": [],
        "allowed_services": [{"display_name": "针刺治疗", "node_id": "s1", "canonical_name": "acupuncture"}],
        "blocked_services": [],
        "disease_directions": [],
    }
    validated, warnings = validate_retrieval_output(output)
    assert len(validated["allowed_services"]) == 0, f"Expected 0 safe, got {len(validated['allowed_services'])}"
    assert len(validated["blocked_services"]) == 1
    assert any("移除" in w for w in warnings)
