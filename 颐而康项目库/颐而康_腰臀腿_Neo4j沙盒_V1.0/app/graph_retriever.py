"""图谱检索器 - 组合 Cypher 模板完成语义到图谱的检索"""

from app.config import GRAPH_SCOPE, GRAPH_VERSION
from app.cypher_templates import (
    T_ALIAS_MATCH,
    T_DISEASE_NORMALIZED,
    T_DISEASE_PROGNOSIS,
    T_DISEASE_SYMPTOM,
    T_ENTITY_MUSCLE,
    T_ENTITY_STRUCTURE,
    T_IMAGE,
    T_MEDICAL_REDFLAG_REF,
    T_REDFLAG_ROUTE,
    T_SERVICE_ALLOWS,
    T_SERVICE_USES_TECHNIQUE,
    T_STORE_SERVICE,
    T_SYMPTOM_BODYREGION,
    T_SYMPTOM_QUESTION,
    T_TRIAGE_REDFLAG,
    T_TRIAGE_RULE,
)
from app.neo4j_client import run_query
from app.semantic_matcher import detect_negation, normalize, segment_terms
from app.trace_builder import TraceBuilder

# 已知的节点类型标签（排除 Entity / YikangSandbox）
_KNOWN_NODE_LABELS = {
    "Symptom", "BodyRegion", "AnatomicalStructure", "Muscle",
    "DiseaseDirection", "RedFlagEvidence", "TriageRule", "SuspicionRule",
    "AssessmentField", "Question", "StoreRoute", "MedicalRoute",
    "Service", "Technique", "AliasTerm", "CustomerExpression",
    "Prognosis", "ImageAsset", "EvidenceSource", "FollowupRule",
    "DiagnosticCriterion", "DifferentialPoint",
    "EvidenceProfile", "Investigation", "CourseStage",
    "ExpectedCourse", "ReassessmentWindow", "ExpertExperience",
}


def _extract_node_type(node: dict) -> str:
    """从 Neo4j labels 或 node 数据中提取节点类型"""
    labels = node.get("labels")
    if isinstance(labels, list):
        for lbl in labels:
            if lbl in _KNOWN_NODE_LABELS:
                return lbl
    # fallback: node_type 属性（可能已注入）
    nt = node.get("node_type", "")
    if nt and isinstance(nt, str):
        return nt
    return ""


def build_alias_map() -> dict[str, list[dict]]:
    """加载所有 AliasTerm 构建别名映射"""
    results = run_query(
        "MATCH (a:AliasTerm {graph_scope: $graph_scope, graph_version: $graph_version}) "
        "RETURN a.canonical_name AS key, a {.*} AS node, labels(a) AS labels"
    )
    alias_map = {}
    for r in results:
        key = str(r.get("key", "")).lower()
        if key:
            if key not in alias_map:
                alias_map[key] = []
            alias_map[key].append(r.get("node", {}))
    return alias_map


def _entity_from_record(rec: dict) -> dict:
    """将 Neo4j 记录转为标准 EntityRef"""
    node = rec.get("node") or rec.get("symptom") or rec.get("entity") or rec.get("structure") or rec.get(
        "muscle") or rec.get("disease") or rec.get("suspicion_rule") or rec.get("triage_rule") or rec.get(
        "redflag") or rec.get("route") or rec.get("service") or rec.get("technique") or rec.get(
        "prognosis") or rec.get("field") or rec.get("image") or rec.get("target") or rec.get(
        "followup") or rec
    if not isinstance(node, dict):
        return {"node_id": "", "display_name": str(node) if node else "?"}
    return node


def match_entities(text: str, trace: TraceBuilder) -> dict:
    """从用户输入文本匹配实体"""
    normalized = normalize(text)
    terms = segment_terms(text)
    negated = detect_negation(text)

    trace.add("normalize", f"normalized_text={normalized}")
    trace.add("segment", f"terms_count={len(terms)}, terms={terms[:10]}")
    trace.add("negation", f"negated={negated}")

    # 检索 AliasTerm
    alias_map = build_alias_map()
    trace.add("alias_load", f"alias_map_size={len(alias_map)}")

    # 别名匹配
    matched_aliases = []
    term_set = {normalize(t) for t in terms}
    for alias_key, nodes in alias_map.items():
        if alias_key in term_set or any(t in alias_key for t in term_set):
            for node in nodes:
                matched_aliases.append(node)

    # 去重
    seen_ids = set()
    matched_aliases_unique = []
    for a in matched_aliases:
        nid = a.get("node_id", "")
        if nid not in seen_ids:
            seen_ids.add(nid)
            matched_aliases_unique.append(a)

    trace.add("alias_match", f"matched_aliases={len(matched_aliases_unique)}")

    return {
        "normalized": normalized,
        "terms": terms,
        "negated": negated,
        "matched_aliases": matched_aliases_unique,
    }


def retrieve_for_text(text: str, include_candidate: bool = True, max_results: int = 20,
                      facts: dict = None, trace: TraceBuilder = None) -> dict:
    """核心检索逻辑"""
    if trace is None:
        trace = TraceBuilder()

    match_result = match_entities(text, trace)
    alias_ids = [a.get("node_id", "") for a in match_result["matched_aliases"]]

    output = {
        "symptoms": [],
        "body_regions": [],
        "questions": [],
        "assessment_fields": [],
        "suspicion_rules": [],
        "confirmed_red_flag_rules": [],
        "red_flag_evidence": [],
        "store_routes": [],
        "medical_routes": [],
        "possible_structures": [],
        "disease_directions": [],
        "differential_points": [],
        "prognosis": [],
        "allowed_services": [],
        "blocked_services": [],
        "images": [],
        "sources": [],
        "warnings": [],
    }

    if not alias_ids:
        trace.add("no_match", "没有匹配到任何实体")
        return output

    # 步骤1: Alias → DiseaseDirection
    dd_results = run_query(T_DISEASE_NORMALIZED, {"alias_ids": alias_ids, "limit": max_results})
    disease_ids = set()
    for r in dd_results:
        dd = r.get("disease", {})
        if dd.get("node_id"):
            disease_ids.add(dd["node_id"])
            output["disease_directions"].append(dd)
    trace.add("disease_direction", f"found={len(disease_ids)}")

    # 步骤2: Symptom → BodyRegion
    symptom_ids = set()
    for a in match_result["matched_aliases"]:
        nid = a.get("node_id", "")
        node = a
        nt = _extract_node_type(node)

        if nt == "Symptom":
            symptom_ids.add(nid)
            output["symptoms"].append(node)
        elif nt == "BodyRegion":
            output["body_regions"].append(node)
        elif nt == "CustomerExpression":
            output["symptoms"].append(node)
            symptom_ids.add(nid)
        elif nt == "DiseaseDirection":
            disease_ids.add(nid)

    trace.add("entity_classify", f"symptoms={len(symptom_ids)}, body_regions={len(output['body_regions'])}, diseases={len(disease_ids)}")

    # 步骤3: Symptom → BodyRegion (via LOCATED_AT)
    if symptom_ids:
        br_results = run_query(T_SYMPTOM_BODYREGION, {"symptom_ids": list(symptom_ids), "limit": max_results})
        seen_br = {b.get("node_id") for b in output["body_regions"]}
        for r in br_results:
            br = r.get("body_region", {})
            if br.get("node_id") and br["node_id"] not in seen_br:
                seen_br.add(br["node_id"])
                output["body_regions"].append(br)
        trace.add("body_region_link", f"found={len(br_results)}")

    # 步骤4: Symptom → Question (via TRIGGERS_SUSPECT)
    if symptom_ids:
        q_results = run_query(T_SYMPTOM_QUESTION, {"symptom_ids": list(symptom_ids), "limit": max_results})
        for r in q_results:
            su = r.get("suspicion_rule", {})
            if su.get("node_id"):
                output["suspicion_rules"].append(su)
        trace.add("suspicion", f"found={len(output['suspicion_rules'])}")

    # 步骤5: 实体 → 结构 (MAY_INVOLVE → AnatomicalStructure + Muscle)
    all_entity_ids = list(symptom_ids | disease_ids)
    if all_entity_ids:
        struct_results = run_query(T_ENTITY_STRUCTURE, {"entity_ids": all_entity_ids, "limit": max_results})
        for r in struct_results:
            st = r.get("structure", {})
            rel = r.get("relation", {})
            if st.get("node_id"):
                entry = dict(st)
                entry["certainty"] = rel.get("certainty", "")
                entry["review_status"] = rel.get("review_status", "")
                output["possible_structures"].append(entry)
        trace.add("structure", f"found={len(struct_results)}")

        muscle_results = run_query(T_ENTITY_MUSCLE, {"entity_ids": all_entity_ids, "limit": max_results})
        for r in muscle_results:
            m = r.get("muscle", {})
            rel = r.get("relation", {})
            if m.get("node_id"):
                entry = dict(m)
                entry["certainty"] = rel.get("certainty", "")
                entry["review_status"] = rel.get("review_status", "")
                output["possible_structures"].append(entry)
        trace.add("muscle", f"found={len(muscle_results)}")

    # 步骤6: TriageRule 检索（基于 facts 或关键词）
    triage_rules = []
    if facts:
        # 基于 facts 查找 TriageRule — 仅当 value 为真值
        fact_to_keyword = {
            "progressive_weakness": "weakness",
            "bowel_bladder_abnormality": "bowel",
            "fever": "fever",
            "major_trauma": "trauma",
            "night_pain": "night",
            "gait_instability": "gait",
        }
        for fact_key, fact_val in facts.items():
            # string "false", None, False, 0, "" 均不触发
            if fact_val is True or (isinstance(fact_val, str) and fact_val.lower() not in ("false", "0", "no", "none", "")):
                kw = fact_to_keyword.get(fact_key, fact_key)
                tr_results = run_query(T_TRIAGE_RULE, {"keyword": kw, "limit": max_results})
                for r in tr_results:
                    rule = r.get("rule", {})
                    if rule.get("node_id"):
                        triage_rules.append(rule)
    trace.add("triage", f"triage_rules_from_facts={len(triage_rules)}")

    # 步骤7: Triage → RedFlag + AssessmentField
    triage_ids = [tr.get("node_id") for tr in triage_rules]
    if triage_ids and facts:
        rf_results = run_query(T_TRIAGE_REDFLAG, {"triage_ids": triage_ids, "limit": max_results})
        for r in rf_results:
            tr = r.get("triage_rule", {})
            rfe = r.get("redflag", {})
            af = r.get("assessment_field", {})
            if tr.get("node_id"):
                output["confirmed_red_flag_rules"].append(tr)
            if af.get("node_id"):
                output["assessment_fields"].append(af)
            if rfe.get("node_id"):
                output["red_flag_evidence"].append(rfe)
        trace.add("redflag_from_triage", f"confirmed={len(output['confirmed_red_flag_rules'])}")

    # 步骤8: 如果无 facts，通过 HAS_RED_FLAG_EVIDENCE 仅做医学参考
    elif disease_ids:
        hrfe_results = run_query(T_MEDICAL_REDFLAG_REF, {"disease_ids": list(disease_ids), "limit": max_results})
        for r in hrfe_results:
            rfe = r.get("redflag", {})
            if rfe.get("node_id"):
                rfe["_source"] = "medical_reference_only"
                output["red_flag_evidence"].append(rfe)
        trace.add("medical_hrfe", f"reference_only={len(hrfe_results)}")
        output["warnings"].append("HAS_RED_FLAG_EVIDENCE 仅为医学参考，不驱动分流")

    # 步骤9: RedFlag → Routes
    rfe_ids = [rfe.get("node_id") for rfe in output["red_flag_evidence"] if rfe.get("node_id")]
    if rfe_ids:
        route_results = run_query(T_REDFLAG_ROUTE, {"rfe_ids": rfe_ids, "limit": max_results})
        for r in route_results:
            route = r.get("route", {})
            rt = r.get("relation_type", "")
            if rt == "LEADS_TO_STORE_ROUTE":
                output["store_routes"].append(route)
            elif rt == "LEADS_TO_MEDICAL_ROUTE":
                output["medical_routes"].append(route)
        trace.add("routes", f"store={len(output['store_routes'])}, medical={len(output['medical_routes'])}")

    # 步骤10: DiseaseDirection → Symptom / Prognosis
    if disease_ids:
        ds_results = run_query(T_DISEASE_SYMPTOM, {"disease_ids": list(disease_ids), "limit": max_results})
        for r in ds_results:
            sym = r.get("symptom", {})
            if sym.get("node_id"):
                output["symptoms"].append(sym)
        trace.add("disease_symptom", f"found={len(ds_results)}")

        prog_results = run_query(T_DISEASE_PROGNOSIS, {"disease_ids": list(disease_ids), "limit": max_results})
        for r in prog_results:
            p = r.get("prognosis", {})
            if p.get("node_id"):
                output["prognosis"].append(p)
        trace.add("prognosis", f"found={len(prog_results)}")

    # 步骤11: ALLOWS_SERVICE
    svc_entity_ids = list(disease_ids) + [sr.get("node_id") for sr in output["store_routes"] if sr.get("node_id")]
    if svc_entity_ids:
        svc_results = run_query(T_SERVICE_ALLOWS, {"entity_ids": svc_entity_ids, "limit": max_results})
        for r in svc_results:
            svc = r.get("service", {})
            if svc.get("node_id"):
                output["allowed_services"].append(svc)
        trace.add("services", f"allowed={len(svc_results)}")

    # 步骤12: Images
    if all_entity_ids:
        img_results = run_query(T_IMAGE, {"entity_ids": all_entity_ids, "limit": max_results})
        for r in img_results:
            img = r.get("image", {})
            if img.get("node_id"):
                output["images"].append(img)

    # 步骤13: Service → Technique
    svc_ids = [s.get("node_id") for s in output["allowed_services"] if s.get("node_id")]
    if svc_ids:
        tech_results = run_query(T_SERVICE_USES_TECHNIQUE, {"service_ids": svc_ids, "limit": max_results})
        for r in tech_results:
            t = r.get("technique", {})
            if t.get("node_id"):
                output["allowed_services"].append(t)

    # 去重
    for key in ["symptoms", "body_regions", "disease_directions", "possible_structures",
                 "allowed_services", "red_flag_evidence", "store_routes", "medical_routes"]:
        seen = set()
        unique = []
        for item in output[key]:
            nid = item.get("node_id", "")
            if nid and nid not in seen:
                seen.add(nid)
                unique.append(item)
        output[key] = unique

    # 注入 node_type: 从 Neo4j labels 提取（node_type 属性在目前图数据中不存在）
    for key in output:
        if isinstance(output[key], list):
            for item in output[key]:
                if isinstance(item, dict) and not item.get("node_type"):
                    item["node_type"] = _extract_node_type(item)

    return output
