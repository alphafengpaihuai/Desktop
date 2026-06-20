#!/usr/bin/env python3
"""
V0.3 增量导入脚本 — FollowupRule / UPGRADES_TO / REQUIRES_FOLLOWUP / APPLIES_TO
- MERGE 模式，不清空数据库
- 对已存在节点只补充标签/属性，不覆盖 certainty/review_status/source_record_ids
- batch_id = LB_V03_FOLLOWUP_TEMPORAL_001
"""

import csv
import json
import os
import sys
import argparse
from collections import Counter, defaultdict
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except ImportError:
    pass

try:
    from neo4j import GraphDatabase
except ImportError:
    print("请安装 neo4j: pip install neo4j")
    sys.exit(1)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)

GRAPH_SCOPE = "low_back_core"
GRAPH_VERSION = "v0.3"
BATCH_ID = "LB_V03_FOLLOWUP_TEMPORAL_001"

ALLOWED_NODE_TYPES = {
    "FollowupRule", "MedicalRoute", "StoreRoute", "ExpertExperience", "BodyRegion",
    "AliasTerm", "Symptom", "TriageRule", "RedFlagEvidence",
    "SuspicionRule", "Prognosis", "DiseaseDirection",
    "EvidenceSource", "Service", "Technique",
}

ALLOWED_RELATION_TYPES = {
    "REQUIRES_FOLLOWUP", "UPGRADES_TO", "APPLIES_TO",
    "NORMALIZES_TO", "LEADS_TO_STORE_ROUTE", "LEADS_TO_MEDICAL_ROUTE",
    "ALLOWS_SERVICE", "EVALUATES", "INDICATES_RED_FLAG",
}

DANGEROUS_TECHNIQUES = [
    "针刺", "干针", "小针刀", "穴位注射", "放血",
    "正骨强扳", "强牵引", "骨折复位", "脱位整复", "药物处方",
]

# 受保护属性：对已存在节点不覆盖
PROTECTED_PROPS = {"certainty", "review_status", "source_record_ids",
                    "source_record_id_primary", "graph_scope", "graph_version"}


def load_csv(filepath):
    with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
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
    return (
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        os.getenv("NEO4J_USER", "neo4j"),
        os.getenv("NEO4J_PASSWORD", "neo4j"),
        os.getenv("NEO4J_DATABASE", "neo4j"),
    )


def run_safety_checks(nodes_data, edges_data):
    checks = {}
    node_id_set = {n["node_id"].strip() for n in nodes_data}
    node_map = {n["node_id"].strip(): n for n in nodes_data}

    unknown_nt = sorted({n.get("node_type", "").strip() for n in nodes_data
                         if n.get("node_type", "").strip() not in ALLOWED_NODE_TYPES})
    checks["unknown_node_types"] = unknown_nt

    unknown_rt = sorted({e.get("relation_type", "").strip() for e in edges_data
                         if e.get("relation_type", "").strip() not in ALLOWED_RELATION_TYPES})
    checks["unknown_relation_types"] = unknown_rt

    orphan_edges = [e.get("edge_id", "") for e in edges_data
                    if e.get("source_node_id", "").strip() not in node_id_set
                    or e.get("target_node_id", "").strip() not in node_id_set]
    checks["orphan_edges"] = orphan_edges

    checks["total_nodes"] = len(nodes_data)
    checks["total_edges"] = len(edges_data)
    checks["node_types"] = dict(Counter(n.get("node_type", "") for n in nodes_data))
    checks["relation_types"] = dict(Counter(e.get("relation_type", "") for e in edges_data))

    all_pass = (len(unknown_nt) == 0 and len(unknown_rt) == 0 and len(orphan_edges) == 0)
    checks["all_pass"] = all_pass
    return checks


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
    imported_new, skipped, errors = 0, 0, 0
    with driver.session(database=database) as session:
        for node in nodes_data:
            nt = node.get("node_type", "").strip()
            nid = node.get("node_id", "").strip()
            if not nid or nt not in ALLOWED_NODE_TYPES:
                continue
            if dry_run:
                imported_new += 1
                continue

            props = build_node_props(node)
            # ON CREATE: all properties + Entity label
            create_pairs = ["n:Entity"] + [f"n.`{k}` = ${k}" for k, v in props.items()]
            create_pairs.append("n.graph_scope = $gs")
            create_pairs.append("n.graph_version = $gv")
            create_pairs.append("n.batch_id = $bid")
            create_set = ", ".join(create_pairs)

            query = (
                f"MERGE (n:YikangSandbox {{node_id: $nid}}) "
                f"ON CREATE SET {create_set} "
                f"ON MATCH SET n.batch_id = coalesce(n.batch_id, $bid) "
                f"SET n:{nt}"
            )

            try:
                session.run(query, nid=nid, gs=GRAPH_SCOPE, gv=GRAPH_VERSION,
                            bid=BATCH_ID, **props)
                imported_new += 1
            except Exception as e:
                print(f"    ❌ node {nid}: {e}")
                errors += 1
    return imported_new, errors


def import_edges_upsert(driver, edges_data, database, dry_run=False):
    imported_new, errors = 0, 0
    with driver.session(database=database) as session:
        for edge in edges_data:
            rt = edge.get("relation_type", "").strip()
            eid = edge.get("edge_id", "").strip()
            src = edge.get("source_node_id", "").strip()
            tgt = edge.get("target_node_id", "").strip()
            if not (eid and src and tgt) or rt not in ALLOWED_RELATION_TYPES:
                continue
            if dry_run:
                imported_new += 1
                continue

            props = {}
            for key in ("certainty", "evidence_polarity", "source_record_id",
                         "source_type", "source_level", "review_status",
                         "applicable_role", "conditions", "raw_text"):
                val = safe_prop(edge.get(key))
                if val is not None: props[key] = val

            set_pairs = [
                f"r.`{k}` = coalesce(r.`{k}`, ${k})" if k in PROTECTED_PROPS
                else f"r.`{k}` = ${k}"
                for k in props
            ]
            set_clause = ", ".join(set_pairs) if set_pairs else ""

            query = (
                f"MATCH (a:YikangSandbox {{node_id: $src}}) "
                f"MATCH (b:YikangSandbox {{node_id: $tgt}}) "
                f"MERGE (a)-[r:{rt} {{edge_id: $eid}}]->(b) "
                "ON CREATE SET r.graph_scope = $gs, r.graph_version = $gv, r.batch_id = $bid"
            )
            if set_clause:
                query += ", " + set_clause

            try:
                session.run(query, src=src, tgt=tgt, eid=eid,
                            gs=GRAPH_SCOPE, gv=GRAPH_VERSION, bid=BATCH_ID, **props)
                imported_new += 1
            except Exception as e:
                print(f"    ❌ edge {eid}: {e}")
                errors += 1
    return imported_new, errors


def import_aliases_upsert(driver, aliases_data, database, dry_run=False):
    imported, errors = 0, 0
    with driver.session(database=database) as session:
        for alias in aliases_data:
            aid = alias.get("alias_id", "").strip()
            # 支持多种列名格式
            target_id = (alias.get("target_entity_id") or alias.get("target_id") or "").strip()
            canonical = (alias.get("canonical_name") or alias.get("alias") or "").strip()
            display = (alias.get("alias") or alias.get("display_name") or "").strip()
            if not aid or not target_id:
                continue
            if dry_run:
                imported += 1
                continue

            props = {"canonical_name": canonical, "display_name": display,
                     "graph_scope": GRAPH_SCOPE, "graph_version": GRAPH_VERSION,
                     "batch_id": BATCH_ID, "review_status": "READY"}
            try:
                session.run(
                    "MERGE (a:AliasTerm:YikangSandbox:Entity {node_id: $aid}) "
                    "ON CREATE SET a += $props "
                    "ON MATCH SET a.batch_id = coalesce(a.batch_id, $bid) "
                    "WITH a "
                    "MATCH (t:YikangSandbox {node_id: $target_id}) "
                    "MERGE (a)-[r:NORMALIZES_TO]->(t) "
                    "ON CREATE SET r.graph_scope = $gs, r.graph_version = $gv, r.batch_id = $bid",
                    aid=aid, target_id=target_id, gs=GRAPH_SCOPE, gv=GRAPH_VERSION,
                    bid=BATCH_ID, props=props
                )
                imported += 1
            except Exception as e:
                print(f"    ❌ alias {aid}: {e}")
                errors += 1
    return imported, errors


def import_sources_upsert(driver, sources_data, database, dry_run=False):
    imported, errors = 0, 0
    with driver.session(database=database) as session:
        for src in sources_data:
            sid = src.get("source_record_id", "").strip()
            if not sid:
                continue
            if dry_run:
                imported += 1
                continue

            props = {"graph_scope": GRAPH_SCOPE, "graph_version": GRAPH_VERSION, "batch_id": BATCH_ID}
            for key in ("source_type", "source_level", "raw_text", "display_name", "review_status"):
                sp = safe_prop(src.get(key))
                if sp is not None: props[key] = sp

            try:
                session.run(
                    "MERGE (s:EvidenceSource:YikangSandbox:Entity {node_id: $sid}) "
                    "ON CREATE SET s += $props "
                    "ON MATCH SET s.batch_id = coalesce(s.batch_id, $bid)",
                    sid=sid, gs=GRAPH_SCOPE, gv=GRAPH_VERSION, bid=BATCH_ID, props=props
                )
                imported += 1
            except Exception as e:
                print(f"    ❌ source {sid}: {e}")
                errors += 1
    return imported, errors


def main():
    parser = argparse.ArgumentParser(description="V0.3 增量导入")
    parser.add_argument("--increment-dir", default="data/increments/LB_V03_FOLLOWUP_TEMPORAL_001")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    inc_dir = os.path.join(PROJECT_ROOT, args.increment_dir)
    nodes_path = os.path.join(inc_dir, "nodes_upsert.csv")
    edges_path = os.path.join(inc_dir, "edges_upsert.csv")
    aliases_path = os.path.join(inc_dir, "aliases_increment.csv")
    sources_path = os.path.join(inc_dir, "sources_increment.csv")

    print(f"V0.3 增量导入: batch_id={BATCH_ID}")
    print(f"  graph_scope={GRAPH_SCOPE}, graph_version={GRAPH_VERSION}")
    print(f"  {'DRY-RUN 模式' if args.dry_run else '正式导入模式'}")

    nodes_data = load_csv(nodes_path)
    edges_data = load_csv(edges_path)
    aliases_data = load_csv(aliases_path)
    sources_data = load_csv(sources_path)

    print(f"  节点: {len(nodes_data)}, 关系: {len(edges_data)}, 别名: {len(aliases_data)}, 来源: {len(sources_data)}")

    checks = run_safety_checks(nodes_data, edges_data)
    print(f"\n安全检查:")
    print(f"  未知节点类型: {checks['unknown_node_types']}")
    print(f"  未知关系类型: {checks['unknown_relation_types']}")
    print(f"  孤儿关系: {len(checks['orphan_edges'])}")
    print(f"  all_pass: {checks['all_pass']}")

    if args.dry_run:
        if checks["all_pass"]:
            print("\n✅ Dry-run 检查通过，可正式导入")
        else:
            print("\n❌ Dry-run 检查未通过")

        report = {"batch_id": BATCH_ID, "timestamp": datetime.now().isoformat(),
                   "mode": "dry_run", "checks": checks,
                   "nodes_upsert": len(nodes_data), "edges_upsert": len(edges_data),
                   "aliases_increment": len(aliases_data),
                   "sources_increment": len(sources_data)}
        json_path = os.path.join(REPORTS_DIR, "v0.3_increment_dry_run.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        md_path = os.path.join(REPORTS_DIR, "v0.3_increment_dry_run.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("# V0.3 增量 Dry-run 报告\n\n")
            f.write(f"- **batch_id**: {BATCH_ID}\n")
            f.write(f"- **节点**: {len(nodes_data)} (upsert)\n")
            f.write(f"- **关系**: {len(edges_data)} (upsert)\n")
            f.write(f"- **all_pass**: {'✅' if checks['all_pass'] else '❌'}\n")
            f.write("\n## 节点类型\n\n")
            for nt, c in checks["node_types"].items():
                f.write(f"- {nt}: {c}\n")
            f.write("\n## 关系类型\n\n")
            for rt, c in checks["relation_types"].items():
                f.write(f"- {rt}: {c}\n")
        print(f"  报告: {md_path}")
        return

    if not checks["all_pass"]:
        print("\n❌ 安全检查未通过，终止导入")
        return

    # --- 正式导入 ---
    uri, user, password, database = get_neo4j_config()
    driver = GraphDatabase.driver(uri, auth=(user, password))
    driver.verify_connectivity()
    print("\n✅ Neo4j 已连接")

    n_src, e_src = import_sources_upsert(driver, sources_data, database)
    print(f"Sources: {n_src} upserted, {e_src} errors")

    n_nodes, e_nodes = import_nodes_upsert(driver, nodes_data, database)
    print(f"Nodes: {n_nodes} upserted, {e_nodes} errors")

    n_edges, e_edges = import_edges_upsert(driver, edges_data, database)
    print(f"Edges: {n_edges} upserted, {e_edges} errors")

    n_alias, e_alias = import_aliases_upsert(driver, aliases_data, database)
    print(f"Aliases: {n_alias} upserted, {e_alias} errors")

    driver.close()

    report = {"batch_id": BATCH_ID, "timestamp": datetime.now().isoformat(),
               "mode": "imported",
               "nodes_upserted": n_nodes, "edges_upserted": n_edges,
               "aliases_upserted": n_alias, "sources_upserted": n_src}
    json_path = os.path.join(REPORTS_DIR, "v0.3_increment_import.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    md_path = os.path.join(REPORTS_DIR, "v0.3_increment_import.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("# V0.3 增量导入报告\n\n")
        f.write(f"- **batch_id**: {BATCH_ID}\n")
        f.write(f"- **nodes**: {n_nodes}\n")
        f.write(f"- **edges**: {n_edges}\n")
        f.write(f"- **aliases**: {n_alias}\n")
        f.write(f"- **sources**: {n_src}\n")

    print(f"\n✅ 导入完成: nodes={n_nodes}, edges={n_edges}, aliases={n_alias}, sources={n_src}")


if __name__ == "__main__":
    main()
