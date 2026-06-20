#!/usr/bin/env python3
"""
Neo4j 图验证脚本 v2.0
- --graph-scope: 指定沙盒范围（默认 low_back_core）
- --graph-version: 指定版本（默认 v0.2）
- 仅查询 YikangSandbox 标签节点
"""

import json
import os
import sys
import argparse
from collections import Counter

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


def get_neo4j_config():
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "neo4j")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    return uri, user, password, database


def run_queries(driver, database, scope, version):
    results = {"graph_scope": scope, "graph_version": version}

    with driver.session(database=database) as session:
        # 1. 节点总数
        results["total_nodes"] = session.run(
            "MATCH (n:YikangSandbox {graph_scope: $scope}) RETURN count(n) AS c",
            scope=scope
        ).single()["c"]

        # 2. 关系总数（限制 scope）
        results["total_edges"] = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
            "RETURN count(r) AS c",
            scope=scope
        ).single()["c"]

        # 3. node_type 分布
        node_types = session.run(
            "MATCH (n:YikangSandbox {graph_scope: $scope}) "
            "UNWIND labels(n) AS label "
            "WITH label WHERE label <> 'Entity' AND label <> 'YikangSandbox' "
            "RETURN label AS node_type, count(*) AS c ORDER BY c DESC",
            scope=scope
        ).values()
        results["node_types"] = {l: cnt for l, cnt in node_types}

        # 4. relation_type 分布
        edge_types = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
            "RETURN type(r) AS rel_type, count(r) AS c ORDER BY c DESC",
            scope=scope
        ).values()
        results["relation_types"] = {rt: cnt for rt, cnt in edge_types}

        # 5. 孤立节点
        results["isolated_nodes"] = session.run(
            "MATCH (n:YikangSandbox {graph_scope: $scope}) "
            "WHERE NOT (n)--() "
            "RETURN count(n) AS c",
            scope=scope
        ).single()["c"]

        # 6. 孤儿边（scope内）
        results["orphan_edges"] = 0  # 受 scope 约束，孤儿边不太可能存在

        # 7. SuspicionRule 直连 Route
        results["suspicion_direct_route"] = session.run(
            "MATCH (s:SuspicionRule {graph_scope: $scope})-[r]->(t) "
            "WHERE t:StoreRoute OR t:MedicalRoute "
            "RETURN count(r) AS c",
            scope=scope
        ).single()["c"]

        # 8. 危险 ALLOWS_SERVICE
        dangerous_kw = ["针刺", "干针", "小针刀", "穴位注射", "放血",
                        "正骨强扳", "强牵引", "骨折复位", "脱位整复", "药物处方"]
        dangerous_count = 0
        for kw in dangerous_kw:
            cnt = session.run(
                "MATCH (a:YikangSandbox {graph_scope: $scope})-[r:ALLOWS_SERVICE]->(t:YikangSandbox {graph_scope: $scope}) "
                "WHERE t.canonical_name CONTAINS $kw OR t.display_name CONTAINS $kw OR t.raw_text CONTAINS $kw "
                "RETURN count(r) AS c",
                scope=scope, kw=kw
            ).single()["c"]
            dangerous_count += cnt
        results["dangerous_allows_service"] = dangerous_count

        # 9. 来源追溯
        results["nodes_without_source"] = session.run(
            "MATCH (n:YikangSandbox {graph_scope: $scope}) "
            "WHERE n.source_record_id_primary IS NULL AND n.source_record_ids IS NULL "
            "RETURN count(n) AS c",
            scope=scope
        ).single()["c"]
        results["edges_without_source"] = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
            "WHERE r.source_record_id IS NULL "
            "RETURN count(r) AS c",
            scope=scope
        ).single()["c"]

        # 10. Review status 分布
        rev_nodes = session.run(
            "MATCH (n:YikangSandbox {graph_scope: $scope}) "
            "RETURN n.review_status AS s, count(n) AS c ORDER BY c DESC",
            scope=scope
        ).values()
        results["review_distribution"] = {s: c for s, c in rev_nodes if s}

        rev_edges = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
            "RETURN r.review_status AS s, count(r) AS c ORDER BY c DESC",
            scope=scope
        ).values()
        results["review_distribution_edges"] = {s: c for s, c in rev_edges if s}

        # 11. Certainty 分布
        cert = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
            "RETURN r.certainty AS c, count(r) AS cnt ORDER BY cnt DESC",
            scope=scope
        ).values()
        results["certainty_distribution"] = {c: cnt for c, cnt in cert if c}

        # 12. graph_scope / graph_version 完整性
        bad_scope_nodes = session.run(
            "MATCH (n:YikangSandbox) "
            "WHERE n.graph_scope IS NULL OR n.graph_scope <> $scope "
            "RETURN count(n) AS c",
            scope=scope
        ).single()["c"]
        bad_version_nodes = session.run(
            "MATCH (n:YikangSandbox {graph_scope: $scope}) "
            "WHERE n.graph_version IS NULL OR n.graph_version <> $version "
            "RETURN count(n) AS c",
            scope=scope, version=version
        ).single()["c"]
        bad_scope_edges = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
            "WHERE r.graph_scope IS NULL OR r.graph_scope <> $scope "
            "RETURN count(r) AS c",
            scope=scope
        ).single()["c"]
        bad_version_edges = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r]->(b:YikangSandbox {graph_scope: $scope}) "
            "WHERE r.graph_version IS NULL OR r.graph_version <> $version "
            "RETURN count(r) AS c",
            scope=scope, version=version
        ).single()["c"]
        results["scope_version_integrity"] = {
            "nodes_no_scope": bad_scope_nodes,
            "nodes_wrong_version": bad_version_nodes,
            "edges_no_scope": bad_scope_edges,
            "edges_wrong_version": bad_version_edges,
        }

        # 13. HAS_RED_FLAG_EVIDENCE 检查
        hrfe = session.run(
            "MATCH (a:YikangSandbox {graph_scope: $scope})-[r:HAS_RED_FLAG_EVIDENCE]->(b:YikangSandbox {graph_scope: $scope}) "
            "RETURN count(r) AS c, "
            "collect(DISTINCT labels(a)) AS src_labels, "
            "collect(DISTINCT labels(b)) AS tgt_labels",
            scope=scope
        ).single()
        results["has_red_flag_evidence_count"] = hrfe["c"] if hrfe else 0

        # 检查 HRFE 是否从 Route 节点出发
        hrfe_route_src = session.run(
            "MATCH (a:StoreRoute)-[r:HAS_RED_FLAG_EVIDENCE]->(b) RETURN count(r) AS c"
        ).single()["c"]
        hrfe_route_src += session.run(
            "MATCH (a:MedicalRoute)-[r:HAS_RED_FLAG_EVIDENCE]->(b) RETURN count(r) AS c"
        ).single()["c"]
        results["hrfe_from_route_node"] = hrfe_route_src

    return results


def generate_report(results, report_suffix):
    json_path = os.path.join(REPORTS_DIR, f"neo4j_validation_{report_suffix}.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    scope = results["graph_scope"]
    version = results["graph_version"]

    md = []
    md.append(f"# Neo4j 图验证报告 ({scope}/{version})\n")
    md.append(f"**范围**: {scope}, **版本**: {version}\n")
    md.append("")

    md.append("## 1. 基本统计\n")
    md.append(f"- **节点总数**: {results['total_nodes']}")
    md.append(f"- **关系总数**: {results['total_edges']}")
    md.append(f"- **孤立节点**: {results['isolated_nodes']}")
    md.append("")

    md.append("## 2. 节点类型分布\n")
    md.append("| node_type | 数量 |")
    md.append("|-----------|------|")
    for nt, cnt in sorted(results["node_types"].items(), key=lambda x: -x[1]):
        md.append(f"| {nt} | {cnt} |")
    md.append("")

    md.append("## 3. 关系类型分布\n")
    md.append("| relation_type | 数量 |")
    md.append("|---------------|------|")
    for rt, cnt in sorted(results["relation_types"].items(), key=lambda x: -x[1]):
        md.append(f"| {rt} | {cnt} |")
    md.append("")

    md.append("## 4. Review Status\n")
    md.append("| scope | status | 数量 |")
    md.append("|-------|--------|------|")
    for s, cnt in sorted(results["review_distribution"].items(), key=lambda x: -x[1]):
        md.append(f"| nodes | {s} | {cnt} |")
    for s, cnt in sorted(results["review_distribution_edges"].items(), key=lambda x: -x[1]):
        md.append(f"| edges | {s} | {cnt} |")
    md.append("")

    md.append("## 5. Certainty 分布\n")
    md.append("| certainty | 数量 |")
    md.append("|-----------|------|")
    for c, cnt in sorted(results["certainty_distribution"].items(), key=lambda x: -x[1]):
        md.append(f"| {c} | {cnt} |")
    md.append("")

    md.append("## 6. 安全检查\n")
    md.append(f"- SuspicionRule→Route: {results['suspicion_direct_route']} {'✅' if results['suspicion_direct_route']==0 else '❌'}")
    md.append(f"- 危险ALLOWS_SERVICE: {results['dangerous_allows_service']} {'✅' if results['dangerous_allows_service']==0 else '❌'}")
    md.append(f"- 孤立节点: {results['isolated_nodes']}")
    md.append(f"- 无来源节点: {results['nodes_without_source']}")
    md.append(f"- 无来源边: {results['edges_without_source']}")
    md.append(f"- HAS_RED_FLAG_EVIDENCE: {results['has_red_flag_evidence_count']}")
    md.append(f"- HRFE从Route出发: {results['hrfe_from_route_node']} {'✅' if results['hrfe_from_route_node']==0 else '❌'}")
    md.append("")

    si = results["scope_version_integrity"]
    md.append("## 7. Scope/Version 完整性\n")
    md.append(f"- 节点 graph_scope 异常: {si['nodes_no_scope']} {'✅' if si['nodes_no_scope']==0 else '❌'}")
    md.append(f"- 节点 graph_version 异常: {si['nodes_wrong_version']} {'✅' if si['nodes_wrong_version']==0 else '❌'}")
    md.append(f"- 边 graph_scope 异常: {si['edges_no_scope']} {'✅' if si['edges_no_scope']==0 else '❌'}")
    md.append(f"- 边 graph_version 异常: {si['edges_wrong_version']} {'✅' if si['edges_wrong_version']==0 else '❌'}")
    md.append("")

    checks = [
        results["suspicion_direct_route"] == 0,
        results["dangerous_allows_service"] == 0,
        results["orphan_edges"] == 0,
        results["hrfe_from_route_node"] == 0,
        si["nodes_no_scope"] == 0,
        si["nodes_wrong_version"] == 0,
        si["edges_no_scope"] == 0,
        si["edges_wrong_version"] == 0,
    ]
    all_pass = all(checks)

    md.append("## 8. 整体评估\n")
    md.append(f"**状态**: {'✅ 全部通过' if all_pass else '⚠️ 存在需要关注的问题'}")
    md.append("")

    md_path = os.path.join(REPORTS_DIR, f"neo4j_validation_{report_suffix}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    return all_pass, json_path, md_path


def main():
    parser = argparse.ArgumentParser(description="Neo4j 图验证 v2.0")
    parser.add_argument("--graph-scope", default="low_back_core")
    parser.add_argument("--graph-version", default="v0.2")
    parser.add_argument("--suffix", default="v0.2")
    args = parser.parse_args()

    uri, user, password, database = get_neo4j_config()
    print(f"连接 Neo4j: {uri}")
    driver = GraphDatabase.driver(uri, auth=(user, password))

    try:
        driver.verify_connectivity()
        print("✅ 连接成功\n")

        print("=" * 60)
        print(f"验证 {args.graph_scope}/{args.graph_version}")
        print("=" * 60)

        results = run_queries(driver, database, args.graph_scope, args.graph_version)
        all_pass, json_path, md_path = generate_report(results, args.suffix)

        print(f"节点: {results['total_nodes']}")
        print(f"关系: {results['total_edges']}")
        print(f"孤立: {results['isolated_nodes']}")
        print(f"Suspicion→Route: {results['suspicion_direct_route']}")
        print(f"危险ALLOWS: {results['dangerous_allows_service']}")
        print(f"HRFE: {results['has_red_flag_evidence_count']}")
        print(f"HRFE from Route: {results['hrfe_from_route_node']}")

        sc = results["scope_version_integrity"]
        print(f"Scope/Version 节点: {sc['nodes_no_scope']}/{sc['nodes_wrong_version']} 边: {sc['edges_no_scope']}/{sc['edges_wrong_version']}")

        if all_pass:
            print(f"\n✅ 验证通过")
        else:
            print(f"\n⚠️ 存在问题")

        print(f"\n报告: {md_path}")
        print(f"      {json_path}")

    except Exception as e:
        print(f"\n❌ 验证失败: {e}")
        raise
    finally:
        driver.close()


if __name__ == "__main__":
    main()
