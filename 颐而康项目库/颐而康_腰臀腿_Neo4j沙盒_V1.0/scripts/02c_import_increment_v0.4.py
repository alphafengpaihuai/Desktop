#!/usr/bin/env python3
"""
V0.4 增量导入脚本 — 诊断/鉴别/病程/预后/证据结构
- MERGE 模式，不清空数据库
- batch_id = LB_V04_DIAG_EVIDENCE_002
"""

import csv, json, os, sys, argparse
from collections import Counter, defaultdict
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except ImportError: pass

try:
    from neo4j import GraphDatabase
except ImportError:
    print("请安装 neo4j: pip install neo4j"); sys.exit(1)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)

GRAPH_SCOPE = "low_back_core"
GRAPH_VERSION = "v0.4"
BATCH_ID = "LB_V04_DIAG_EVIDENCE_002"

ALLOWED_NODE_TYPES = {
    "DiseaseDirection", "DiagnosticCriterion", "DifferentialPoint",
    "Prognosis", "EvidenceSource", "Symptom", "BodyRegion",
    "EvidenceProfile", "Investigation", "CourseStage",
    "ExpectedCourse", "ReassessmentWindow",
}

ALLOWED_RELATION_TYPES = {
    "HAS_DIAGNOSTIC_CRITERION", "HAS_DIFFERENTIAL_POINT",
    "HAS_PROGNOSIS", "SUPPORTED_BY", "HAS_EVIDENCE_PROFILE",
    "HAS_EXPECTED_COURSE", "REQUIRES_REASSESSMENT_AFTER",
    "HAS_COURSE_STAGE", "REQUIRES_TEST", "DIFFERENTIATES_FROM",
}

PROTECTED_PROPS = {"certainty", "review_status", "source_record_ids",
                    "source_record_id_primary", "graph_scope", "graph_version"}

def load_csv(fp):
    with open(fp, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def parse_json(val):
    if not val or not str(val).strip(): return None
    try: return json.loads(val)
    except: return None

def safe_prop(value):
    if value is None: return None
    if isinstance(value, str) and value.strip() == "": return None
    return value

def get_neo4j_config():
    return (os.getenv("NEO4J_URI","bolt://localhost:7687"),
            os.getenv("NEO4J_USER","neo4j"),
            os.getenv("NEO4J_PASSWORD","neo4j"),
            os.getenv("NEO4J_DATABASE","neo4j"))

def run_safety_checks(nodes_data, edges_data):
    node_map = {n["node_id"].strip(): n for n in nodes_data}
    node_id_set = set(node_map.keys())
    unknown_nt = sorted({n.get("node_type","").strip() for n in nodes_data
                        if n.get("node_type","").strip() not in ALLOWED_NODE_TYPES})
    unknown_rt = sorted({e.get("relation_type","").strip() for e in edges_data
                        if e.get("relation_type","").strip() not in ALLOWED_RELATION_TYPES})
    orphan = [e.get("edge_id","") for e in edges_data
              if e.get("source_node_id","").strip() not in node_id_set
              or e.get("target_node_id","").strip() not in node_id_set]
    return {
        "unknown_node_types": unknown_nt, "unknown_relation_types": unknown_rt,
        "orphan_edges": orphan, "total_nodes": len(nodes_data),
        "total_edges": len(edges_data),
        "node_types": dict(Counter(n.get("node_type","") for n in nodes_data)),
        "relation_types": dict(Counter(e.get("relation_type","") for e in edges_data)),
        "all_pass": len(unknown_nt)==0 and len(unknown_rt)==0 and len(orphan)==0,
    }

def build_node_props(node):
    props = {}
    for key, value in node.items():
        if key == "node_type": continue
        if key == "attributes_json":
            parsed = parse_json(value)
            if parsed and isinstance(parsed, dict):
                for pk, pv in parsed.items():
                    sp = safe_prop(pv)
                    if sp is not None: props[pk] = sp
            continue
        sp = safe_prop(value)
        if sp is not None: props[key] = sp
    return props

def import_nodes_upsert(driver, nodes_data, database, dry_run=False):
    imported, errors = 0, 0
    with driver.session(database=database) as session:
        for node in nodes_data:
            nt = node.get("node_type","").strip()
            nid = node.get("node_id","").strip()
            if not nid or nt not in ALLOWED_NODE_TYPES: continue
            if dry_run: imported += 1; continue

            props = build_node_props(node)
            create_pairs = ["n:Entity"] + [f"n.`{k}` = ${k}" for k,v in props.items()]
            create_pairs.extend([f"n.graph_scope = $gs", f"n.graph_version = $gv",
                                 f"n.batch_id = $bid", "n.created_new = true"])
            create_set = ", ".join(create_pairs)

            query = (
                f"MERGE (n:YikangSandbox {{node_id: $nid}}) "
                f"ON CREATE SET {create_set} "
                f"ON MATCH SET n.batch_id = coalesce(n.batch_id, $bid) "
                f"SET n:{nt}"
            )
            try:
                session.run(query, nid=nid, gs=GRAPH_SCOPE, gv=GRAPH_VERSION, bid=BATCH_ID, **props)
                imported += 1
            except Exception as e:
                print(f"    ❌ node {nid}: {e}"); errors += 1
    return imported, errors

def import_edges_upsert(driver, edges_data, database, dry_run=False):
    imported, errors = 0, 0
    with driver.session(database=database) as session:
        for edge in edges_data:
            rt = edge.get("relation_type","").strip()
            eid, src, tgt = edge.get("edge_id","").strip(), edge.get("source_node_id","").strip(), edge.get("target_node_id","").strip()
            if not (eid and src and tgt) or rt not in ALLOWED_RELATION_TYPES: continue
            if dry_run: imported += 1; continue

            props = {}
            for key in ("certainty","evidence_polarity","source_record_id","source_type",
                         "source_level","review_status","applicable_role","conditions","raw_text"):
                val = safe_prop(edge.get(key))
                if val is not None: props[key] = val

            query = (
                f"MATCH (a:YikangSandbox {{node_id: $src}}) "
                f"MATCH (b:YikangSandbox {{node_id: $tgt}}) "
                f"MERGE (a)-[r:{rt} {{edge_id: $eid}}]->(b) "
                "ON CREATE SET r.graph_scope = $gs, r.graph_version = $gv, r.batch_id = $bid"
            )
            if props:
                set_pairs = [f"r.`{k}` = ${k}" for k in props]
                query += ", " + ", ".join(set_pairs)

            try:
                session.run(query, src=src, tgt=tgt, eid=eid, gs=GRAPH_SCOPE,
                            gv=GRAPH_VERSION, bid=BATCH_ID, **props)
                imported += 1
            except Exception as e:
                print(f"    ❌ edge {eid}: {e}"); errors += 1
    return imported, errors

def import_sources_upsert(driver, sources_data, database, dry_run=False):
    imported, errors = 0, 0
    with driver.session(database=database) as session:
        for src in sources_data:
            sid = src.get("source_record_id","").strip()
            if not sid: continue
            if dry_run: imported += 1; continue
            props = {"graph_scope": GRAPH_SCOPE, "graph_version": GRAPH_VERSION, "batch_id": BATCH_ID}
            for key in ("source_type","source_level","raw_text","display_name","review_status",
                         "source_file","source_sheet","source_version","source_sha256"):
                sp = safe_prop(src.get(key))
                if sp is not None: props[key] = sp
            try:
                session.run(
                    "MERGE (s:EvidenceSource:YikangSandbox:Entity {node_id: $sid}) "
                    "ON CREATE SET s += $props "
                    "ON MATCH SET s.batch_id = coalesce(s.batch_id, $bid)",
                    sid=sid, gs=GRAPH_SCOPE, gv=GRAPH_VERSION, bid=BATCH_ID, props=props)
                imported += 1
            except Exception as e:
                print(f"    ❌ source {sid}: {e}"); errors += 1
    return imported, errors

def main():
    parser = argparse.ArgumentParser(description="V0.4 增量导入")
    parser.add_argument("--increment-dir", default="data/increments/LB_V03_FOLLOWUP_TEMPORAL_002")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    inc_dir = os.path.join(PROJECT_ROOT, args.increment_dir)
    nodes_data = load_csv(os.path.join(inc_dir, "nodes_upsert.csv"))
    edges_data = load_csv(os.path.join(inc_dir, "edges_upsert.csv"))
    sources_data = load_csv(os.path.join(inc_dir, "sources_increment.csv"))

    print(f"V0.4 增量导入: batch_id={BATCH_ID}")
    print(f"  graph_scope={GRAPH_SCOPE}, graph_version={GRAPH_VERSION}")
    print(f"  {'DRY-RUN' if args.dry_run else '正式导入'}")
    print(f"  节点:{len(nodes_data)} 关系:{len(edges_data)} 来源:{len(sources_data)}")

    checks = run_safety_checks(nodes_data, edges_data)
    print(f"\n安全: unknown_nt={checks['unknown_node_types']}, unknown_rt={checks['unknown_relation_types']}, orphans={len(checks['orphan_edges'])}, all_pass={checks['all_pass']}")

    if args.dry_run:
        status = "✅ 通过" if checks["all_pass"] else "❌ 未通过"
        print(f"\nDry-run: {status}")
        report = {"batch_id": BATCH_ID, "timestamp": datetime.now().isoformat(),
                   "mode": "dry_run", "checks": checks,
                   "nodes_upsert": len(nodes_data), "edges_upsert": len(edges_data),
                   "sources_increment": len(sources_data)}
        json.dump(report, open(os.path.join(REPORTS_DIR,"v0.4_increment_dry_run.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)
        with open(os.path.join(REPORTS_DIR,"v0.4_increment_dry_run.md"),"w",encoding="utf-8") as f:
            f.write(f"# V0.4 Dry-run\n\nbatch_id={BATCH_ID}\n节点={len(nodes_data)}\n关系={len(edges_data)}\nall_pass={'✅' if checks['all_pass'] else '❌'}\n")
            for nt,c in checks["node_types"].items(): f.write(f"- {nt}: {c}\n")
        print(f"  报告: reports/v0.4_increment_dry_run.md")
        return

    if not checks["all_pass"]: print("\n❌ 安全检查未通过"); return

    uri, user, pw, db = get_neo4j_config()
    driver = GraphDatabase.driver(uri, auth=(user, pw))
    driver.verify_connectivity()
    print("\n✅ Neo4j 已连接")

    ns, es = import_sources_upsert(driver, sources_data, db)
    print(f"Sources: {ns} upserted, {es} errors")
    nn, en = import_nodes_upsert(driver, nodes_data, db)
    print(f"Nodes: {nn} upserted, {en} errors")
    ne, ee = import_edges_upsert(driver, edges_data, db)
    print(f"Edges: {ne} upserted, {ee} errors")
    driver.close()

    report = {"batch_id": BATCH_ID, "timestamp": datetime.now().isoformat(),
               "mode": "imported", "nodes": nn, "edges": ne, "sources": ns,
               "errors": en+ee+es}
    json.dump(report, open(os.path.join(REPORTS_DIR,"v0.4_increment_import.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)
    with open(os.path.join(REPORTS_DIR,"v0.4_increment_import.md"),"w",encoding="utf-8") as f:
        f.write(f"# V0.4 导入\n\nbatch_id={BATCH_ID}\nnodes={nn}\nedges={ne}\nsources={ns}\nerrors={en+ee+es}\n")
    print(f"\n✅ 导入完成: nodes={nn}, edges={ne}, sources={ns}, errors={en+ee+es}")

if __name__ == "__main__":
    main()
