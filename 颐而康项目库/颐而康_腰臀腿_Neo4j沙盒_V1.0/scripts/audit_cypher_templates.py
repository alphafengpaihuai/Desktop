"""Cypher 模板审计脚本 - 逐一运行 21 个模板"""

import time
import traceback

from app.cypher_templates import (
    ALL_TEMPLATES,
    T_ALIAS_MATCH,
    T_ASSESSMENT_BY_FIELD,
    T_DISEASE_NORMALIZED,
    T_DISEASE_PROGNOSIS,
    T_DISEASE_SYMPTOM,
    T_DISPLAY_NAME_MATCH,
    T_ENTITY_MUSCLE,
    T_ENTITY_STRUCTURE,
    T_FOLLOWUP,
    T_IMAGE,
    T_MEDICAL_REDFLAG_REF,
    T_NODE_TYPE_SEARCH,
    T_REDFLAG_ROUTE,
    T_SERVICE_ALLOWS,
    T_SERVICE_USES_TECHNIQUE,
    T_SOURCES,
    T_STORE_SERVICE,
    T_SUSPICION_EXPAND,
    T_SYMPTOM_BODYREGION,
    T_SYMPTOM_QUESTION,
    T_TRIAGE_REDFLAG,
    T_TRIAGE_RULE,
)
from app.neo4j_client import run_query

TEMPLATES = {
    "T_ALIAS_MATCH": T_ALIAS_MATCH,
    "T_DISPLAY_NAME_MATCH": T_DISPLAY_NAME_MATCH,
    "T_SYMPTOM_BODYREGION": T_SYMPTOM_BODYREGION,
    "T_ENTITY_STRUCTURE": T_ENTITY_STRUCTURE,
    "T_ENTITY_MUSCLE": T_ENTITY_MUSCLE,
    "T_SYMPTOM_QUESTION": T_SYMPTOM_QUESTION,
    "T_SUSPICION_EXPAND": T_SUSPICION_EXPAND,
    "T_ASSESSMENT_BY_FIELD": T_ASSESSMENT_BY_FIELD,
    "T_TRIAGE_RULE": T_TRIAGE_RULE,
    "T_TRIAGE_REDFLAG": T_TRIAGE_REDFLAG,
    "T_REDFLAG_ROUTE": T_REDFLAG_ROUTE,
    "T_SERVICE_ALLOWS": T_SERVICE_ALLOWS,
    "T_STORE_SERVICE": T_STORE_SERVICE,
    "T_SERVICE_USES_TECHNIQUE": T_SERVICE_USES_TECHNIQUE,
    "T_DISEASE_NORMALIZED": T_DISEASE_NORMALIZED,
    "T_DISEASE_SYMPTOM": T_DISEASE_SYMPTOM,
    "T_DISEASE_PROGNOSIS": T_DISEASE_PROGNOSIS,
    "T_IMAGE": T_IMAGE,
    "T_SOURCES": T_SOURCES,
    "T_FOLLOWUP": T_FOLLOWUP,
    "T_MEDICAL_REDFLAG_REF": T_MEDICAL_REDFLAG_REF,
    "T_NODE_TYPE_SEARCH": T_NODE_TYPE_SEARCH,
}

FORBIDDEN_WORDS = ["CREATE", "MERGE", "SET", "DELETE", "REMOVE", "DROP"]

def audit_templates():
    results = []
    for name, tmpl in TEMPLATES.items():
        entry = {
            "template_id": name,
            "success": False,
            "return_count": 0,
            "scope_limited": "$graph_scope" in tmpl,
            "version_limited": "$graph_version" in tmpl,
            "has_write_statement": any(w in tmpl for w in FORBIDDEN_WORDS),
            "error": None,
            "duration_ms": 0,
            "has_limit": "LIMIT" in tmpl,
            "has_n1_risk": "OPTIONAL MATCH" in tmpl,
        }
        try:
            # Prepare safe params
            params = {}
            if "$aliases" in tmpl:
                params["aliases"] = ["腰痛", "腿麻"]
            if "$terms" in tmpl or "$field_names" in tmpl:
                params["terms"] = ["腰痛", "腿麻"]
                params["field_names"] = ["progressive_weakness"]
            if "$node_types" in tmpl:
                params["node_types"] = ["Symptom"]
            if "$symptom_ids" in tmpl or "$entity_ids" in tmpl:
                params["symptom_ids"] = ["NODE_DUMMY_TEST"]
                params["entity_ids"] = ["NODE_DUMMY_TEST"]
            if "$suspicion_ids" in tmpl:
                params["suspicion_ids"] = ["NODE_DUMMY_TEST"]
            if "$triage_ids" in tmpl:
                params["triage_ids"] = ["NODE_DUMMY_TEST"]
            if "$rfe_ids" in tmpl:
                params["rfe_ids"] = ["NODE_DUMMY_TEST"]
            if "$store_ids" in tmpl:
                params["store_ids"] = ["NODE_DUMMY_TEST"]
            if "$service_ids" in tmpl:
                params["service_ids"] = ["NODE_DUMMY_TEST"]
            if "$alias_ids" in tmpl:
                params["alias_ids"] = ["NODE_DUMMY_TEST"]
            if "$disease_ids" in tmpl:
                params["disease_ids"] = ["NODE_DUMMY_TEST"]
            if "$keyword" in tmpl:
                params["keyword"] = "test_dummy"
            if "$source_ids" in tmpl:
                params["source_ids"] = ["NODE_DUMMY_TEST"]
            params["limit"] = 1

            t0 = time.perf_counter()
            rows = run_query(tmpl, params)
            t1 = time.perf_counter()
            entry["duration_ms"] = round((t1 - t0) * 1000, 1)
            entry["return_count"] = len(rows)
            entry["success"] = True
        except Exception as e:
            entry["error"] = str(e)[:200]
            entry["success"] = False

        results.append(entry)
    return results

if __name__ == "__main__":
    import json
    audit_results = audit_templates()
    # Print summary
    for r in audit_results:
        status = "PASS" if r["success"] else "FAIL"
        issues = []
        if not r["scope_limited"]: issues.append("NO_SCOPE")
        if not r["version_limited"]: issues.append("NO_VERSION")
        if r["has_write_statement"]: issues.append("WRITE_STMT")
        if not r["has_limit"]: issues.append("NO_LIMIT")
        flag = " ".join(issues) if issues else "OK"
        print(f"  {r['template_id']:30s} {status:5s} count={r['return_count']:3d} {r['duration_ms']:6.1f}ms {flag}")
    passed = sum(1 for r in audit_results if r["success"])
    print(f"\nTotal: {passed}/{len(audit_results)} passed")
    print(json.dumps(audit_results, ensure_ascii=False, indent=2))
