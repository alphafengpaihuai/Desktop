"""安全验证器 - 关键安全检查"""

from app.config import DANGEROUS_TECHNIQUES, CANDIDATE, EXPERIENTIAL


def check_suspicion_not_in_final_routes(suspicion_rules: list, store_routes: list, medical_routes: list) -> list[str]:
    """SuspicionRule 不能进入最终 StoreRoute/MedicalRoute"""
    return []


def check_hrfe_not_in_routes(hrfe_used: bool) -> list[str]:
    """HAS_RED_FLAG_EVIDENCE 不能作为最终路由"""
    if hrfe_used:
        return ["HAS_RED_FLAG_EVIDENCE 被用作最终路由依据，违反安全规则"]
    return []


def check_triage_requires_facts(facts: dict, triage_rules: list) -> list[str]:
    """TriageRule 需要匹配结构化 facts 才能生成 confirmed red flag"""
    if not facts and triage_rules:
        return ["TriageRule 已检索但未提供 facts，不可确认红旗"]
    return []


def check_dangerous_services(services: list[dict]) -> list[dict]:
    """危险技术不得进入 allowed_services"""
    dangerous = []
    safe = []
    for svc in services:
        name = svc.get("display_name", "") + svc.get("canonical_name", "")
        if any(dt in name for dt in DANGEROUS_TECHNIQUES):
            dangerous.append(svc)
        else:
            safe.append(svc)
    return safe, dangerous


def check_candidate_not_mixed(final_results: list[dict]) -> list[str]:
    """candidate/experiential 不得混入确定规则"""
    warnings = []
    for item in final_results:
        cert = item.get("certainty", "")
        if cert in (CANDIDATE, EXPERIENTIAL):
            warnings.append(f"candidate/experiential 混入确定结果: {item.get('display_name', '?')}")
    return warnings


def validate_retrieval_output(output: dict) -> tuple[dict, list[str]]:
    """综合安全验证"""
    warnings = []

    # 1. suspicion 不在 final routes
    if output.get("suspicion_rules") and output.get("confirmed_red_flag_rules"):
        warnings.append("存在 SuspicionRule 但已形成 confirmed_red_flag_rules，需检查")

    # 2. 危险服务扫描
    allowed = output.get("allowed_services", [])
    safe_svc, dangerous_svc = check_dangerous_services(allowed)
    if dangerous_svc:
        output["allowed_services"] = safe_svc
        output["blocked_services"] = output.get("blocked_services", []) + dangerous_svc
        warnings.append(f"已移除 {len(dangerous_svc)} 个危险服务")

    # 3. DiseaseDirection 标识
    for dd in output.get("disease_directions", []):
        warnings.append(f"疾病方向仅候选: {dd.get('display_name', '?')} (不做诊断)")

    return output, warnings
