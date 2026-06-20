#!/usr/bin/env python3
"""
Neo4j 导入脚本 v2.0
- --input-dir: 指定输入目录（默认 data/core_v0.2）
- --dry-run: 干运行，不写入数据库，输出完整检查报告
- --reset: 仅清除 graph_scope='low_back_core' 的节点
- 所有节点: Entity + YikangSandbox + 具体node_type 标签
- 所有节点/关系: graph_scope='low_back_core', graph_version='v0.2'
"""

import csv
import json
import os
import sys
import argparse
from collections import Counter, defaultdict

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except ImportError:
    pass

try:
    from neo4j import GraphDatabase
except ImportError:
    print("请安装 neo4j: pip install neo4j python-dotenv")
    sys.exit(1)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)

GRAPH_SCOPE = "low_back_core"
GRAPH_VERSION = "v0.2"
BATCH_SIZE = 500

# --- 白名单 ---
ALLOWED_NODE_TYPES = {
    "Acupoint", "AliasTerm", "AnatomicalStructure", "AssessmentField",
    "BodyRegion", "CommunicationTemplate", "Contraindication",
    "CustomerExpression", "DiagnosticCriterion", "DifferentialPoint",
    "DiseaseDirection", "EvidenceSource", "ExpertExperience",
    "FollowupRule", "ImageAsset", "LanguageRule", "MedicalRoute",
    "Muscle", "PolicyRule", "Prognosis", "Question",
    "RedFlagEvidence", "RouteDecisionRule", "Service", "StoreRoute",
    "SuspicionRule", "Symptom", "Technique", "TriageRule", "WorkflowRule",
}

ALLOWED_RELATION_TYPES = {
    "NORMALIZES_TO", "LOCATED_AT", "MAY_INVOLVE", "PRESENTS_WITH",
    "TRIGGERS_SUSPECT", "REQUIRES_FOLLOWUP", "EVALUATES",
    "INDICATES_RED_FLAG", "LEADS_TO_STORE_ROUTE", "LEADS_TO_MEDICAL_ROUTE",
    "ALLOWS_SERVICE", "USES_TECHNIQUE", "BINDS_IMAGE", "HAS_PROGNOSIS",
    "SUPPORTED_BY", "UPGRADES_TO", "TARGETS_FIELD", "APPLIES_TO",
    "HAS_RED_FLAG_EVIDENCE", "HAS_DIAGNOSTIC_CRITERION",
    "HAS_DIFFERENTIAL_POINT", "HAS_CONTRAINDICATION", "HAS_DEFAULT_POLICY",
}

DANGEROUS_TECHNIQUES = [
    "针刺", "干针", "小针刀", "穴位注射", "放血",
    "正骨强扳", "强牵引", "骨折复位", "脱位整复", "药物处方",
]


def load_csv(filepath):
    with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_bool(val):
    if isinstance(val, bool):
        return val
    if not val or not str(val).strip():
        return None
    v = str(val).strip().lower()
    if v == "true":
        return True
    elif v == "false":
        return False
    return None


def parse_json(val):
    if not val or not str(val).strip():
        return None
    try:
        return json.loads(val)
    except (json.JSONDecodeError, ValueError):
        return None


def safe_prop(value):
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def get_neo4j_config():
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "neo4j")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    return uri, user, password, database


# ============================================================
# 安全检查（dry-run 和实际导入共用）
# ============================================================

def run_safety_checks(nodes_data, edges_data):
    """执行全部安全检查，返回检查结果字典"""
    checks = {}

    # 构建索引
    node_id_set = {n["node_id"].strip() for n in nodes_data}
    node_map = {n["node_id"].strip(): n for n in nodes_data}

    # 未知类型检查
    unknown_nt = set()
    for n in nodes_data:
        nt = n.get("node_type", "").strip()
        if nt and nt not in ALLOWED_NODE_TYPES:
            unknown_nt.add(nt)
    checks["unknown_node_types"] = sorted(unknown_nt)

    unknown_rt = set()
    for e in edges_data:
        rt = e.get("relation_type", "").strip()
        if rt and rt not in ALLOWED_RELATION_TYPES:
            unknown_rt.add(rt)
    checks["unknown_relation_types"] = sorted(unknown_rt)

    # 孤儿关系
    orphan_edges = []
    for e in edges_data:
        src = e.get("source_node_id", "").strip()
        tgt = e.get("target_node_id", "").strip()
        if src not in node_id_set or tgt not in node_id_set:
            orphan_edges.append(e.get("edge_id", ""))
    checks["orphan_edges"] = orphan_edges

    # 危险 ALLOWS_SERVICE
    dangerous_as = []
    for e in edges_data:
        if e.get("relation_type") == "ALLOWS_SERVICE":
            tgt = node_map.get(e.get("target_node_id", "").strip(), {})
            combined = f"{tgt.get('canonical_name','')} {tgt.get('description','')} {tgt.get('raw_text','')}"
            if any(dt in combined for dt in DANGEROUS_TECHNIQUES):
                dangerous_as.append(e.get("edge_id", ""))
    checks["dangerous_allows_service"] = dangerous_as

    # SuspicionRule 直接路由
    sus_ids = {nid for nid, n in node_map.items() if n.get("node_type") == "SuspicionRule"}
    route_types = {"StoreRoute", "MedicalRoute"}
    direct_suspicion_route = []
    for e in edges_data:
        src = e.get("source_node_id", "").strip()
        tgt = e.get("target_node_id", "").strip()
        if src in sus_ids and node_map.get(tgt, {}).get("node_type") in route_types:
            direct_suspicion_route.append(e.get("edge_id", ""))
        elif tgt in sus_ids and node_map.get(src, {}).get("node_type") in route_types:
            direct_suspicion_route.append(e.get("edge_id", ""))
    checks["suspicion_direct_route"] = direct_suspicion_route

    # HAS_RED_FLAG_EVIDENCE 专项
    hrfe_edges = [(e, node_map.get(e.get("source_node_id", "").strip(), {}),
                   node_map.get(e.get("target_node_id", "").strip(), {}))
                  for e in edges_data if e.get("relation_type") == "HAS_RED_FLAG_EVIDENCE"]
    hrfe_src_types = Counter(n2.get("node_type", "?") for _, n2, _ in hrfe_edges)
    hrfe_tgt_types = Counter(n3.get("node_type", "?") for _, _, n3 in hrfe_edges)
    hrfe_certainty = Counter(e.get("certainty", "") for e, _, _ in hrfe_edges)
    hrfe_review = Counter(e.get("review_status", "") for e, _, _ in hrfe_edges)

    # 检查HRFE是否被不当用作最终路由（起点为Route节点）
    hrfe_from_route = [e.get("edge_id", "") for e, s, _ in hrfe_edges
                       if s.get("node_type") in ("StoreRoute", "MedicalRoute", "RouteDecisionRule")]
    # 检查HRFE的目标是否作为分流终点
    hrfe_to_route = [e.get("edge_id", "") for e, _, t in hrfe_edges
                     if t.get("node_type") in ("StoreRoute", "MedicalRoute")]

    checks["has_red_flag_evidence"] = {
        "count": len(hrfe_edges),
        "source_types": dict(hrfe_src_types),
        "target_types": dict(hrfe_tgt_types),
        "certainty": dict(hrfe_certainty),
        "review_status": dict(hrfe_review),
        "used_as_route_endpoint": len(hrfe_from_route),
        "target_is_route": len(hrfe_to_route),
        "safe_as_medical_reference": (
            len(hrfe_from_route) == 0
            and all(t.get("node_type") == "RedFlagEvidence" for _, _, t in hrfe_edges)
        ),
    }

    # 来源追溯
    missing_source_nodes = sum(1 for n in nodes_data
                                if not (n.get("source_record_id_primary", "") or "").strip()
                                and not (n.get("source_record_ids", "") or "").strip())
    missing_source_edges = sum(1 for e in edges_data
                                if not (e.get("source_record_id", "") or "").strip())
    checks["missing_source"] = {
        "nodes_without_source": missing_source_nodes,
        "edges_without_source": missing_source_edges,
    }

    # 节点/关系类型分布
    checks["node_types"] = dict(Counter(n.get("node_type", "") for n in nodes_data))
    checks["relation_types"] = dict(Counter(e.get("relation_type", "") for e in edges_data))
    checks["total_nodes"] = len(nodes_data)
    checks["total_edges"] = len(edges_data)

    # 整体评估
    all_pass = (
        len(checks["unknown_node_types"]) == 0
        and len(checks["unknown_relation_types"]) == 0
        and len(checks["orphan_edges"]) == 0
        and len(checks["dangerous_allows_service"]) == 0
        and len(checks["suspicion_direct_route"]) == 0
        and checks["has_red_flag_evidence"]["safe_as_medical_reference"]
    )
    checks["all_pass"] = all_pass

    return checks


# ============================================================
# Dry-run 报告生成
# ============================================================

def generate_dry_run_report(checks, input_dir):
    json_path = os.path.join(REPORTS_DIR, "core_v0.2_import_dry_run.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(checks, f, ensure_ascii=False, indent=2)

    md = []
    md.append("# v0.2 导入干运行报告\n")
    md.append(f"**输入目录**: `{input_dir}`\n")
    md.append(f"**待导入节点**: {checks['total_nodes']}")
    md.append(f"**待导入关系**: {checks['total_edges']}")
    md.append("")

    md.append("## 1. 节点类型分布\n")
    md.append("| node_type | 数量 |")
    md.append("|-----------|------|")
    for nt, cnt in sorted(checks["node_types"].items(), key=lambda x: -x[1]):
        md.append(f"| {nt} | {cnt} |")
    md.append("")

    md.append("## 2. 关系类型分布\n")
    md.append("| relation_type | 数量 |")
    md.append("|---------------|------|")
    for rt, cnt in sorted(checks["relation_types"].items(), key=lambda x: -x[1]):
        md.append(f"| {rt} | {cnt} |")
    md.append("")

    md.append("## 3. 安全检查\n")
    md.append(f"| 检查项 | 结果 |")
    md.append(f"|--------|------|")
    md.append(f"| 未知节点类型 | {len(checks['unknown_node_types'])} {'✅' if len(checks['unknown_node_types'])==0 else '❌ '+str(checks['unknown_node_types'])} |")
    md.append(f"| 未知关系类型 | {len(checks['unknown_relation_types'])} {'✅' if len(checks['unknown_relation_types'])==0 else '❌ '+str(checks['unknown_relation_types'])} |")
    md.append(f"| 孤儿关系 | {len(checks['orphan_edges'])} {'✅' if len(checks['orphan_edges'])==0 else '❌'} |")
    md.append(f"| 危险 ALLOWS_SERVICE | {len(checks['dangerous_allows_service'])} {'✅' if len(checks['dangerous_allows_service'])==0 else '❌'} |")
    md.append(f"| SuspicionRule 直接路由 | {len(checks['suspicion_direct_route'])} {'✅' if len(checks['suspicion_direct_route'])==0 else '❌'} |")
    md.append("")

    hrfe = checks["has_red_flag_evidence"]
    md.append("## 4. HAS_RED_FLAG_EVIDENCE 专项\n")
    md.append(f"- **数量**: {hrfe['count']}")
    md.append(f"- **起点类型**: {hrfe['source_types']}")
    md.append(f"- **终点类型**: {hrfe['target_types']}")
    md.append(f"- **用作路由终点**: {hrfe['used_as_route_endpoint']}")
    md.append(f"- **目标为 Route**: {hrfe['target_is_route']}")
    md.append(f"- **safe_as_medical_reference**: {'✅ 是' if hrfe['safe_as_medical_reference'] else '❌ 否'}")
    md.append(f"- **certainty**: {hrfe['certainty']}")
    md.append(f"- **review_status**: {hrfe['review_status']}")
    md.append("")

    md.append("## 5. 来源追溯\n")
    md.append(f"- 无来源节点: {checks['missing_source']['nodes_without_source']}")
    md.append(f"- 无来源边: {checks['missing_source']['edges_without_source']}")
    md.append("")

    md.append("## 6. Reset 范围\n")
    md.append("```cypher")
    md.append("MATCH (n:YikangSandbox)")
    md.append("WHERE n.graph_scope = 'low_back_core'")
    md.append("DETACH DELETE n")
    md.append("```")
    md.append(f"- 仅删除 `graph_scope='low_back_core'` 的沙盒数据")
    md.append(f"- 不删除其他范围或其他沙盒数据")
    md.append("")

    md.append("## 7. 导入判定\n")
    if checks["all_pass"]:
        md.append("**✅ 全部检查通过，可以正式导入**")
    else:
        md.append("**❌ 存在未通过检查，禁止导入**")
    md.append("")

    md_path = os.path.join(REPORTS_DIR, "core_v0.2_import_dry_run.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    return md_path, json_path


# ============================================================
# Neo4j 操作
# ============================================================

def reset_sandbox(driver, database):
    """仅清除 low_back_core 沙盒数据"""
    with driver.session(database=database) as session:
        print("  清除 low_back_core 沙盒数据...")
        result = session.run(
            "MATCH (n:YikangSandbox) WHERE n.graph_scope = $scope "
            "DETACH DELETE n "
            "RETURN count(n) AS deleted",
            scope=GRAPH_SCOPE
        )
        deleted = result.single()["deleted"]
        print(f"  已删除 {deleted} 个节点")
        try:
            session.run("DROP CONSTRAINT yikang_sandbox_node_id IF EXISTS")
        except Exception:
            pass


def create_constraints(driver, database):
    with driver.session(database=database) as session:
        try:
            session.run(
                "CREATE CONSTRAINT yikang_sandbox_node_id IF NOT EXISTS "
                "FOR (n:YikangSandbox) REQUIRE n.node_id IS UNIQUE"
            )
            print("  ✅ 约束: YikangSandbox.node_id IS UNIQUE")
        except Exception as e:
            print(f"  ⚠️ 约束创建: {e}")


def build_node_props(node, extra_props=None):
    """从CSV行构建Neo4j属性字典"""
    props = {"graph_scope": GRAPH_SCOPE, "graph_version": GRAPH_VERSION}
    if extra_props:
        props.update(extra_props)
    for key, value in node.items():
        if key == "node_type":
            continue
        if key == "attributes_json":
            parsed = parse_json(value)
            if parsed and isinstance(parsed, dict):
                for pk, pv in parsed.items():
                    sp = safe_prop(pv)
                    if sp is not None:
                        props[pk] = sp
            continue
        if key in ("store_applicable", "medical_applicable"):
            bv = parse_bool(value)
            if bv is not None:
                props[key] = bv
            continue
        sp = safe_prop(value)
        if sp is not None:
            props[key] = sp
    return props


def import_nodes(driver, database, nodes_data):
    by_type = defaultdict(list)
    unknown = []
    for node in nodes_data:
        nt = node.get("node_type", "").strip()
        if nt not in ALLOWED_NODE_TYPES:
            unknown.append(nt)
            continue
        by_type[nt].append(node)

    if unknown:
        print(f"  ❌ 存在未知节点类型: {set(unknown)}，终止导入")
        return 0, len(unknown)

    imported = 0
    for nt, batch_nodes in by_type.items():
        print(f"  导入 {nt}: {len(batch_nodes)} 个...")
        for i in range(0, len(batch_nodes), BATCH_SIZE):
            batch = batch_nodes[i:i + BATCH_SIZE]
            with driver.session(database=database) as session:
                for node in batch:
                    nid = node.get("node_id", "").strip()
                    if not nid:
                        continue
                    props = build_node_props(node)
                    # 标签: Entity, YikangSandbox, 具体node_type
                    query = (
                        f"MERGE (n:Entity:YikangSandbox:`{nt}` {{node_id: $node_id}}) "
                        "SET n += $props"
                    )
                    try:
                        session.run(query, node_id=nid, props=props)
                        imported += 1
                    except Exception as e:
                        print(f"    ❌ {nid}: {e}")
    print(f"  节点导入完成: {imported}/{len(nodes_data)}")
    return imported, 0


def import_edges(driver, database, edges_data, node_id_set):
    by_type = defaultdict(list)
    unknown = []
    for edge in edges_data:
        rt = edge.get("relation_type", "").strip()
        if rt not in ALLOWED_RELATION_TYPES:
            unknown.append(rt)
            continue
        by_type[rt].append(edge)

    if unknown:
        print(f"  ❌ 存在未知关系类型: {set(unknown)}，终止导入")
        return 0, 0, len(unknown)

    imported = 0
    skipped = 0
    for rt, batch_edges in by_type.items():
        print(f"  导入 {rt}: {len(batch_edges)} 个...")
        for i in range(0, len(batch_edges), BATCH_SIZE):
            batch = batch_edges[i:i + BATCH_SIZE]
            with driver.session(database=database) as session:
                for edge in batch:
                    src = edge.get("source_node_id", "").strip()
                    tgt = edge.get("target_node_id", "").strip()
                    eid = edge.get("edge_id", "").strip()
                    if not src or not tgt:
                        continue

                    # 预先检查端点
                    check = session.run(
                        "OPTIONAL MATCH (a:YikangSandbox {node_id: $src}) "
                        "OPTIONAL MATCH (b:YikangSandbox {node_id: $tgt}) "
                        "RETURN a IS NOT NULL AS a_ok, b IS NOT NULL AS b_ok",
                        src=src, tgt=tgt
                    ).single()
                    if not check or not check["a_ok"] or not check["b_ok"]:
                        skipped += 1
                        continue

                    props = {
                        "graph_scope": GRAPH_SCOPE,
                        "graph_version": GRAPH_VERSION,
                    }
                    for key, value in edge.items():
                        if key in ("source_node_id", "target_node_id", "relation_type"):
                            continue
                        if key == "attributes_json":
                            parsed = parse_json(value)
                            if parsed and isinstance(parsed, dict):
                                for pk, pv in parsed.items():
                                    sp = safe_prop(pv)
                                    if sp is not None:
                                        props[pk] = sp
                            continue
                        if key in ("store_applicable", "medical_applicable"):
                            bv = parse_bool(value)
                            if bv is not None:
                                props[key] = bv
                            continue
                        sp = safe_prop(value)
                        if sp is not None:
                            props[key] = sp

                    query = (
                        f"MATCH (a:YikangSandbox {{node_id: $src}}) "
                        f"MATCH (b:YikangSandbox {{node_id: $tgt}}) "
                        f"MERGE (a)-[r:`{rt}` {{edge_id: $edge_id}}]->(b) "
                        "SET r += $props"
                    )
                    try:
                        session.run(query, src=src, tgt=tgt, edge_id=eid, props=props)
                        imported += 1
                    except Exception as e:
                        print(f"    ❌ {eid}: {e}")

    print(f"  边导入完成: {imported}/{len(edges_data)}, 跳过: {skipped}")
    return imported, skipped, 0


# ============================================================
# main
# ============================================================

def main():
    parser = argparse.ArgumentParser(description="Neo4j 沙盒导入脚本 v2.0")
    parser.add_argument("--input-dir", default=None,
                        help="输入目录 (默认 data/core_v0.2)")
    parser.add_argument("--dry-run", action="store_true",
                        help="干运行，不写入数据库")
    parser.add_argument("--reset", action="store_true",
                        help="导入前清除 low_back_core 沙盒数据")
    args = parser.parse_args()

    if args.input_dir:
        data_dir = args.input_dir
    else:
        data_dir = os.path.join(PROJECT_ROOT, "data", "core_v0.2")

    print("=" * 60)
    print("Neo4j 导入脚本 v2.0")
    print(f"输入目录: {data_dir}")
    print(f"模式: {'DRY-RUN' if args.dry_run else '正式导入'}")
    print("=" * 60)

    # 加载数据
    print("\n[1] 加载数据...")
    nodes_data = load_csv(os.path.join(data_dir, "low_back_nodes.csv"))
    edges_data = load_csv(os.path.join(data_dir, "low_back_edges.csv"))
    print(f"  节点: {len(nodes_data)}, 边: {len(edges_data)}")

    # 安全检查
    print("\n[2] 执行安全检查...")
    checks = run_safety_checks(nodes_data, edges_data)

    # 生成 dry-run 报告
    print("\n[3] 生成检查报告...")
    md_path, json_path = generate_dry_run_report(checks, data_dir)
    print(f"  ✅ {md_path}")
    print(f"  ✅ {json_path}")

    # 打印摘要
    print("\n" + "-" * 40)
    print("安全检查摘要:")
    print(f"  待导入节点: {checks['total_nodes']}")
    print(f"  待导入关系: {checks['total_edges']}")
    print(f"  未知节点类型: {len(checks['unknown_node_types'])} {'✅' if len(checks['unknown_node_types'])==0 else '❌'}")
    print(f"  未知关系类型: {len(checks['unknown_relation_types'])} {'✅' if len(checks['unknown_relation_types'])==0 else '❌'}")
    print(f"  孤儿关系: {len(checks['orphan_edges'])} {'✅' if len(checks['orphan_edges'])==0 else '❌'}")
    print(f"  危险ALLOWS_SERVICE: {len(checks['dangerous_allows_service'])} {'✅' if len(checks['dangerous_allows_service'])==0 else '❌'}")
    print(f"  SuspicionRule直连Route: {len(checks['suspicion_direct_route'])} {'✅' if len(checks['suspicion_direct_route'])==0 else '❌'}")
    print(f"  HRFE安全: {'✅' if checks['has_red_flag_evidence']['safe_as_medical_reference'] else '❌'}")
    print(f"  整体评估: {'✅ 通过' if checks['all_pass'] else '❌ 未通过'}")

    if args.dry_run:
        print("\n[DRY-RUN] 模式，不写入数据库")
        if checks["all_pass"]:
            print("✅ 干运行通过，可执行正式导入")
        else:
            print("❌ 干运行未通过，请修复问题后重试")
        return 0 if checks["all_pass"] else 1

    if not checks["all_pass"]:
        print("\n❌ 安全检查未通过，停止导入")
        return 1

    # 连接 Neo4j
    uri, user, password, database = get_neo4j_config()
    print(f"\n[4] 连接 Neo4j: {uri} (db={database})")
    driver = GraphDatabase.driver(uri, auth=(user, password))

    try:
        driver.verify_connectivity()
        print("  ✅ 连接成功")

        # Reset
        if args.reset:
            print("\n[5] 重置沙盒...")
            reset_sandbox(driver, database)

        # 约束
        print("\n[6] 创建约束...")
        create_constraints(driver, database)

        # 导入节点
        print("\n[7] 导入节点...")
        node_count, node_unknown = import_nodes(driver, database, nodes_data)
        if node_unknown:
            driver.close()
            return 1

        # 导入边
        print("\n[8] 导入边...")
        node_id_set = {n["node_id"].strip() for n in nodes_data}
        edge_count, edge_skipped, edge_unknown = import_edges(driver, database, edges_data, node_id_set)
        if edge_unknown:
            driver.close()
            return 1

        # 验证
        print("\n[9] 验证导入...")
        with driver.session(database=database) as session:
            nodes_in_db = session.run(
                "MATCH (n:YikangSandbox {graph_scope: $scope}) RETURN count(n) AS c",
                scope=GRAPH_SCOPE
            ).single()["c"]
            edges_in_db = session.run(
                "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
                "RETURN count(r) AS c",
                scope=GRAPH_SCOPE
            ).single()["c"]
            print(f"  数据库中节点: {nodes_in_db}")
            print(f"  数据库中关系: {edges_in_db}")

        print("\n✅ Neo4j 导入完成")
        print(f"   节点: {nodes_in_db}, 关系: {edges_in_db}")

    except Exception as e:
        print(f"\n❌ 导入失败: {e}")
        raise
    finally:
        driver.close()


if __name__ == "__main__":
    sys.exit(main())
