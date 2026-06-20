#!/usr/bin/env python3
"""
图谱数据质检脚本 v1.0
- 基于 Neo4j 只读查询，检测4类质量问题
- 规则可扩展，通过 RULES 字典配置
- 输出问题清单 CSV 和 Markdown 报告
- 支持 --fix 模式（生成修复建议 Cypher，不自动执行）

用法:
  python scripts/quality_check.py                     # 运行所有质检
  python scripts/quality_check.py --rule 1 2          # 仅运行规则1和2
  python scripts/quality_check.py --output-dir ./qc   # 指定输出目录
  python scripts/quality_check.py --fix               # 额外生成修复建议 Cypher
"""

import argparse
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

try:
    from dotenv import load_dotenv

    load_dotenv(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            ".env",
        )
    )
except ImportError:
    pass

try:
    from neo4j import GraphDatabase
except ImportError:
    print("请安装 neo4j: pip install neo4j python-dotenv")
    sys.exit(1)

# ── 配置 ────────────────────────────────────────────────────────────
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")
GRAPH_SCOPE = "low_back_core"

# ── 质检规则定义 ────────────────────────────────────────────────────
# 每条规则包含: id, name, cypher, check_description, fix_suggestion

RULES = [
    {
        "id": 1,
        "name": "孤立症状",
        "description": "Symptom 节点必须至少有一条 MAY_INVOLVE 或 HAS_RED_FLAG_EVIDENCE 关系",
        "cypher": """
            MATCH (s:Symptom {graph_scope: $scope})
            WHERE NOT (s)-[:MAY_INVOLVE]->() AND NOT (s)-[:HAS_RED_FLAG_EVIDENCE]->()
            RETURN s.node_id AS entity_id,
                   'Symptom' AS node_type,
                   s.canonical_name AS name,
                   '孤立症状' AS issue_type,
                   'Symptom 节点缺少 MAY_INVOLVE 或 HAS_RED_FLAG_EVIDENCE 关系' AS current_state,
                   '请补充至少一条 MAY_INVOLVE (关联疾病方向) 或 HAS_RED_FLAG_EVIDENCE (关联红旗证据)' AS suggestion
        """,
        "fix_template": """
            -- 为 {entity_id} ({name}) 补充关联
            MATCH (s:Symptom {{node_id: '{entity_id}'}}), (t:YikangSandbox {{graph_scope: '{scope}'}})
            WHERE t:DiseaseDirection OR t:RedFlagEvidence
            -- 请替换 {target_id} 为实际目标节点
            -- MERGE (s)-[:MAY_INVOLVE {{...}}]->(t)
        """,
    },
    {
        "id": 2,
        "name": "未关联手法",
        "description": "Technique 节点必须至少有一条 ALLOWS_SERVICE 或 USES_TECHNIQUE 或 APPLIES_TO 关系",
        "cypher": """
            MATCH (t:Technique {graph_scope: $scope})
            WHERE NOT (t)-[:ALLOWS_SERVICE]->()
              AND NOT (t)-[:USES_TECHNIQUE]->()
              AND NOT (t)-[:APPLIES_TO]->()
              AND NOT (t)-[:TARGETS_STRUCTURE]->()
            RETURN t.node_id AS entity_id,
                   'Technique' AS node_type,
                   t.canonical_name AS name,
                   '未关联手法' AS issue_type,
                   'Technique 节点缺少 ALLOWS_SERVICE / USES_TECHNIQUE / APPLIES_TO / TARGETS_STRUCTURE 关系' AS current_state,
                   '请补充至少一条出边：ALLOWS_SERVICE→Service, APPLIES_TO→DiseaseDirection, 或 USES_TECHNIQUE' AS suggestion
        """,
        "fix_template": """
            -- 为 {entity_id} ({name}) 补充关联
            MATCH (t:Technique {{node_id: '{entity_id}'}}), (target:YikangSandbox {{graph_scope: '{scope}'}})
            WHERE target:Service OR target:DiseaseDirection OR target:AnatomicalStructure
            -- 请替换 {target_id} 为实际目标节点
            -- MERGE (t)-[:ALLOWS_SERVICE {{...}}]->(target)
        """,
    },
    {
        "id": 3,
        "name": "跨层连接",
        "description": "Contraindication 节点不能直接连接到 Symptom 节点（必须通过 Service 或 Technique 中转）",
        "cypher": """
            MATCH (c:Contraindication {graph_scope: $scope})-[r]->(s:Symptom)
            RETURN c.node_id AS entity_id,
                   'Contraindication' AS node_type,
                   c.canonical_name AS name,
                   '跨层连接' AS issue_type,
                   'Contraindication 直接连接到 Symptom: ' + type(r) + ' → ' + s.canonical_name AS current_state,
                   '禁忌应通过 Service 或 Technique 中转：Contraindication→(Service|Technique)→Symptom' AS suggestion
        """,
        "fix_template": """
            -- {entity_id} ({name}) 跨层连接到 Symptom
            -- 建议: 删除直接连接，改为通过 Service 或 Technique 中转
            -- MATCH (c:Contraindication {{node_id: '{entity_id}'}})-[r]->(:Symptom) DELETE r
            -- 然后建立: (c)-[:APPLIES_TO]->(svc:Service)-[...]->(s:Symptom)
        """,
    },
    {
        "id": 4,
        "name": "来源缺失",
        "description": "所有关系必须有 source 或 source_record_id 字段",
        "cypher": """
            MATCH ()-[r]->()
            WHERE r.graph_scope = $scope
              AND (r.source IS NULL OR r.source = '')
              AND (r.source_record_id IS NULL OR r.source_record_id = '')
            RETURN coalesce(r.edge_id, 'unknown_' + id(r)) AS entity_id,
                   type(r) AS node_type,
                   '' AS name,
                   '来源缺失' AS issue_type,
                   '关系缺少 source 和 source_record_id 字段' AS current_state,
                   '请补充 source 字段标记数据来源，如 source=\'expert_review_202506\'' AS suggestion
        """,
        "fix_template": """
            -- 为缺失来源的关系补充 source
            MATCH ()-[r {{edge_id: '{entity_id}'}}]->()
            SET r.source = 'manual_review_202506', r.source_record_id = 'MANUAL_QC_FIX'
        """,
    },
    {
        "id": 5,
        "name": "SuspicionRule 直接路由",
        "description": "SuspicionRule 节点不得直接连接到 StoreRoute 或 MedicalRoute（必须通过 TriageRule 中转）",
        "cypher": """
            MATCH (sr:SuspicionRule)-[r]->(route)
            WHERE route:StoreRoute OR route:MedicalRoute
            RETURN sr.node_id AS entity_id,
                   'SuspicionRule' AS node_type,
                   sr.canonical_name AS name,
                   'SuspicionRule直接路由' AS issue_type,
                   'SuspicionRule 直接连接到 ' + labels(route)[2] + ' (' + type(r) + ')' AS current_state,
                   'SuspicionRule 只能触发追问，不能直接形成路由。路由应由 TriageRule 决定' AS suggestion
        """,
        "fix_template": """
            -- {entity_id} 直接路由到 StoreRoute/MedicalRoute
            -- 删除直接路由: MATCH (sr:SuspicionRule {{node_id: '{entity_id}'}})-[r]->(route) DELETE r
            -- 改为: (sr)-[:TRIGGERS_SUSPECT]->(tr:TriageRule)-[:LEADS_TO_STORE_ROUTE]->(route)
        """,
    },
    {
        "id": 6,
        "name": "危险手法泄漏",
        "description": "检查 ALLOWS_SERVICE 关系中是否包含危险手法（针刺、干针、小针刀等）",
        "cypher": """
            MATCH (t:Technique)-[:ALLOWS_SERVICE]->(s:Service)
            WHERE t.canonical_name =~ '.*(针刺|干针|小针刀|穴位注射|放血|正骨|强扳|强牵引).*'
               OR s.canonical_name =~ '.*(针刺|干针|小针刀|穴位注射|放血|正骨|强扳|强牵引).*'
            RETURN t.node_id AS entity_id,
                   'Technique' AS node_type,
                   t.canonical_name AS name,
                   '危险手法泄漏' AS issue_type,
                   t.canonical_name + ' 通过 ALLOWS_SERVICE 连接到 ' + s.canonical_name AS current_state,
                   '该手法属于门店禁用白名单外操作，请移除 ALLOWS_SERVICE 关系或标记为 forbidden' AS suggestion
        """,
        "fix_template": """
            -- {entity_id} 包含危险手法，应移除 ALLOWS_SERVICE
            -- MATCH (t:Technique {{node_id: '{entity_id}'}})-[r:ALLOWS_SERVICE]->(:Service) DELETE r
        """,
    },
]

# ── Neo4j 查询 ──────────────────────────────────────────────────────


def get_driver():
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def run_quality_query(query: str, scope: str) -> list[dict]:
    """执行质检 Cypher 查询，返回问题清单"""
    driver = get_driver()
    issues = []
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            result = session.run(query, scope=scope)
            for rec in result:
                issues.append(dict(rec))
    except Exception as e:
        print(f"  ❌ 查询执行失败: {e}")
    finally:
        driver.close()
    return issues


# ── 报告生成 ────────────────────────────────────────────────────────


def generate_report(
    all_issues: list[dict],
    rule_stats: dict,
    output_dir: str,
    fix_mode: bool = False,
) -> tuple[str, str]:
    """生成 Markdown 报告和 CSV 问题清单"""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    # ── CSV 输出 ──
    csv_path = os.path.join(output_dir, f"quality_check_issues_{ts}.csv")
    csv_fields = ["entity_id", "node_type", "name", "issue_type", "current_state", "suggestion"]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(all_issues)

    # ── Markdown 报告 ──
    total = sum(rule_stats.values())
    lines = [
        "# 图谱数据质检报告",
        f"\n**生成时间**: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"**graph_scope**: `{GRAPH_SCOPE}`",
        f"\n## 总览",
        f"| 检查规则 | 问题数 | 状态 |",
        f"|----------|--------|------|",
    ]
    for rule in RULES:
        cnt = rule_stats.get(rule["id"], 0)
        status = "✅ 通过" if cnt == 0 else f"❌ {cnt} 个问题"
        lines.append(f"| {rule['id']}. {rule['name']} | {cnt} | {status} |")
    lines.append(f"| **合计** | **{total}** | |")

    if total == 0:
        lines.append("\n**🎉 所有质检规则通过，未发现问题。**")
    else:
        lines.append(f"\n## 问题明细（共 {total} 项）")

        # 按规则分组输出
        for rule in RULES:
            rule_issues = [i for i in all_issues if i.get("issue_type") == rule["name"]]
            if not rule_issues:
                continue

            lines.append(f"\n### 规则 {rule['id']}: {rule['name']}")
            lines.append(f"**说明**: {rule['description']}\n")
            lines.append(
                "| 节点/关系ID | 类型 | 名称 | 当前状态 | 建议操作 |"
            )
            lines.append(
                "|-------------|------|------|----------|----------|"
            )
            for issue in rule_issues:
                lines.append(
                    f"| {issue.get('entity_id','')} "
                    f"| {issue.get('node_type','')} "
                    f"| {issue.get('name','')} "
                    f"| {issue.get('current_state','')} "
                    f"| {issue.get('suggestion','')} |"
                )

        # ── 修复建议 ──
        if fix_mode:
            lines.append("\n## 修复建议 (Cypher)")
            lines.append("> ⚠️ 以下 Cypher 仅供人工审核后执行，不自动运行\n")
            for rule in RULES:
                rule_issues = [
                    i for i in all_issues if i.get("issue_type") == rule["name"]
                ]
                if not rule_issues:
                    continue
                lines.append(f"\n### {rule['name']}")
                for issue in rule_issues[:10]:  # 限制每个规则最多10条
                    fix = rule["fix_template"]
                    fix = fix.replace(
                        "{entity_id}", issue.get("entity_id", "N/A")
                    )
                    fix = fix.replace("{name}", issue.get("name", "N/A"))
                    fix = fix.replace("{scope}", GRAPH_SCOPE)
                    lines.append(f"```cypher\n{fix}\n```")

    lines.append(f"\n---\n*CSV 问题清单: `{csv_path}`*")

    md_path = os.path.join(output_dir, f"quality_check_report_{ts}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return csv_path, md_path


# ── 主函数 ──────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="图谱数据质检脚本 — 检测孤立节点、跨层连接、来源缺失等问题"
    )
    parser.add_argument(
        "--rule",
        type=int,
        nargs="+",
        help="仅运行指定编号的质检规则（如 --rule 1 3）",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=REPORTS_DIR,
        help=f"输出目录（默认: {REPORTS_DIR}）",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="额外生成修复建议 Cypher 语句",
    )
    parser.add_argument(
        "--json-summary",
        action="store_true",
        help="额外输出 JSON 格式摘要",
    )
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    # 筛选规则
    if args.rule:
        selected_rules = [r for r in RULES if r["id"] in args.rule]
    else:
        selected_rules = RULES

    if not selected_rules:
        print("未选中任何规则")
        return

    print("=" * 60)
    print("图谱数据质检脚本 v1.0")
    print(f"graph_scope: {GRAPH_SCOPE}")
    print(f"选中规则: {[r['name'] for r in selected_rules]}")
    print("=" * 60)

    # 连通性测试
    driver = get_driver()
    try:
        driver.verify_connectivity()
        print("✅ Neo4j 连接成功")
    except Exception as e:
        print(f"❌ Neo4j 连接失败: {e}")
        driver.close()
        sys.exit(1)
    driver.close()

    # 逐规则执行
    all_issues = []
    rule_stats = {}

    for rule in selected_rules:
        print(f"\n{'─' * 40}")
        print(f"规则 {rule['id']}: {rule['name']}")
        print(f"说明: {rule['description']}")

        issues = run_quality_query(rule["cypher"], GRAPH_SCOPE)
        rule_stats[rule["id"]] = len(issues)

        # 补充 rule 元数据到每条 issue（如果查询未返回）
        for issue in issues:
            if "issue_type" not in issue or not issue.get("issue_type"):
                issue["issue_type"] = rule["name"]
            if "suggestion" not in issue or not issue.get("suggestion"):
                issue["suggestion"] = rule["description"]

        all_issues.extend(issues)

        if len(issues) == 0:
            print(f"  ✅ 通过 — 0 个问题")
        else:
            print(f"  ❌ 发现 {len(issues)} 个问题:")
            for issue in issues[:5]:
                print(
                    f"     - {issue.get('entity_id','?')} | {issue.get('current_state','')}"
                )
            if len(issues) > 5:
                print(f"     ... 还有 {len(issues) - 5} 个问题")

    # 生成报告
    print(f"\n{'─' * 40}")
    csv_path, md_path = generate_report(
        all_issues, rule_stats, args.output_dir, fix_mode=args.fix
    )
    print(f"✅ CSV 问题清单: {csv_path}")
    print(f"✅ Markdown 报告: {md_path}")

    if args.json_summary:
        json_path = md_path.replace(".md", ".json")
        summary = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "graph_scope": GRAPH_SCOPE,
            "total_issues": sum(rule_stats.values()),
            "rule_stats": {r["name"]: rule_stats.get(r["id"], 0) for r in selected_rules},
            "issues": all_issues[:200],  # 限制大小
        }
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"✅ JSON 摘要: {json_path}")

    total = sum(rule_stats.values())
    print(f"\n{'=' * 60}")
    print(f"质检完成: 共 {len(selected_rules)} 条规则, 发现 {total} 个问题")
    if total == 0:
        print("🎉 全部通过！")
    else:
        print("⚠️ 请根据报告修复上述问题")
    print("=" * 60)

    sys.exit(0 if total == 0 else 1)


if __name__ == "__main__":
    main()
