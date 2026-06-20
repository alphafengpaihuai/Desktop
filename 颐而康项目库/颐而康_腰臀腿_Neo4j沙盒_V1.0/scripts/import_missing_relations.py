#!/usr/bin/env python3
"""
缺失关系批量导入脚本 v1.0
- 从 CSV 或 JSON 文件读取待补充关系清单
- 导入前检查源/目标节点存在性，跳过缺失端点并记录日志
- 所有关系标记 source='manual_review_202506'，confidence='待确认'
- 支持 --dry-run 干运行模式
- 支持 --input 指定输入文件路径（默认 data/missing_relations.csv）

用法:
  python scripts/import_missing_relations.py                        # 从默认 CSV 导入
  python scripts/import_missing_relations.py --input relations.csv  # 指定输入文件
  python scripts/import_missing_relations.py --dry-run              # 只检查不写入
  python scripts/import_missing_relations.py --json my_data.json    # 从 JSON 导入
"""

import argparse
import csv
import json
import logging
import os
import sys
from collections import defaultdict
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

# ── 项目路径 ────────────────────────────────────────────────────────
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
DEFAULT_INPUT = os.path.join(PROJECT_ROOT, "data", "missing_relations.csv")

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# ── 日志配置 ────────────────────────────────────────────────────────
log_file = os.path.join(
    LOGS_DIR,
    f"import_missing_relations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(log_file, encoding="utf-8"), logging.StreamHandler()],
)
logger = logging.getLogger("import_missing_relations")

# ── Neo4j 连接 ──────────────────────────────────────────────────────
GRAPH_SCOPE = "low_back_core"
GRAPH_VERSION = "v0.2"
DEFAULT_SOURCE = "manual_review_202506"
DEFAULT_CONFIDENCE = "待确认"

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

# ── CSV 列名映射（支持中英文字段名） ──────────────────────────────────
CSV_FIELD_ALIASES = {
    "source_node_id": ["source_node_id", "源节点ID", "源节点", "source"],
    "relation_type": ["relation_type", "关系类型", "relation", "type"],
    "target_node_id": ["target_node_id", "目标节点ID", "目标节点", "target"],
    "edge_id": ["edge_id", "关系ID", "id"],
    "certainty": ["certainty", "置信度"],
    "review_status": ["review_status", "审核状态"],
    "conditions": ["conditions", "条件", "备注", "notes", "condition"],
}


def _resolve_field(row: dict, canonical: str) -> str:
    """根据别名映射解析 CSV 行中的字段值"""
    for alias in CSV_FIELD_ALIASES.get(canonical, [canonical]):
        val = row.get(alias, "")
        if val:
            return str(val).strip()
    return ""


def load_relations_from_csv(filepath: str) -> list[dict]:
    """从 CSV 文件读取待导入关系"""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"输入文件不存在: {filepath}")

    relations = []
    with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
        # 自动检测分隔符
        sample = f.read(4096)
        f.seek(0)
        dialect = csv.Sniffer().sniff(sample)
        reader = csv.DictReader(f, dialect=dialect)

        for row in reader:
            src = _resolve_field(row, "source_node_id")
            rt = _resolve_field(row, "relation_type")
            tgt = _resolve_field(row, "target_node_id")

            if not src or not rt or not tgt:
                logger.warning(f"跳过不完整行: {list(row.values())[:5]}...")
                continue

            eid = _resolve_field(row, "edge_id")
            if not eid:
                # 自动生成 edge_id
                eid = f"MANUAL_{src}_{rt}_{tgt}"[:120]

            relations.append(
                {
                    "source_node_id": src,
                    "relation_type": rt,
                    "target_node_id": tgt,
                    "edge_id": eid,
                    "certainty": _resolve_field(row, "certainty") or DEFAULT_CONFIDENCE,
                    "review_status": _resolve_field(row, "review_status") or "NEED_REVIEW",
                    "conditions": _resolve_field(row, "conditions") or "",
                }
            )

    logger.info(f"从 CSV 读取 {len(relations)} 条关系: {filepath}")
    return relations


def load_relations_from_json(filepath: str) -> list[dict]:
    """从 JSON 文件读取待导入关系"""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"输入文件不存在: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        items = data
    elif isinstance(data, dict) and "relations" in data:
        items = data["relations"]
    else:
        raise ValueError(
            "JSON 格式错误：需要顶层数组或包含 'relations' 键的对象"
        )

    relations = []
    for item in items:
        if isinstance(item, list):
            # 兼容三元组格式: [src, rel, tgt]
            if len(item) >= 3:
                src, rt, tgt = str(item[0]), str(item[1]), str(item[2])
                relations.append(
                    {
                        "source_node_id": src,
                        "relation_type": rt,
                        "target_node_id": tgt,
                        "edge_id": f"MANUAL_{src}_{rt}_{tgt}"[:120],
                        "certainty": DEFAULT_CONFIDENCE,
                        "review_status": "NEED_REVIEW",
                        "conditions": "",
                    }
                )
        elif isinstance(item, dict):
            src = str(item.get("source_node_id", item.get("source", "")))
            rt = str(item.get("relation_type", item.get("relation", "")))
            tgt = str(item.get("target_node_id", item.get("target", "")))
            if src and rt and tgt:
                relations.append(
                    {
                        "source_node_id": src,
                        "relation_type": rt,
                        "target_node_id": tgt,
                        "edge_id": str(item.get("edge_id", f"MANUAL_{src}_{rt}_{tgt}"[:120])),
                        "certainty": str(item.get("certainty", DEFAULT_CONFIDENCE)),
                        "review_status": str(item.get("review_status", "NEED_REVIEW")),
                        "conditions": str(item.get("conditions", "")),
                    }
                )

    logger.info(f"从 JSON 读取 {len(relations)} 条关系: {filepath}")
    return relations


def load_relations(filepath: str) -> list[dict]:
    """根据文件扩展名自动选择解析器"""
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".csv":
        return load_relations_from_csv(filepath)
    elif ext == ".json":
        return load_relations_from_json(filepath)
    else:
        raise ValueError(f"不支持的文件格式: {ext}，请使用 .csv 或 .json")


# ── Neo4j 操作 ──────────────────────────────────────────────────────


def get_driver():
    """获取 Neo4j 驱动"""
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def check_connectivity():
    """测试连通性"""
    driver = get_driver()
    try:
        driver.verify_connectivity()
        logger.info(f"Neo4j 连接成功: {NEO4J_URI}")
        return True
    except Exception as e:
        logger.error(f"Neo4j 连接失败: {e}")
        return False
    finally:
        driver.close()


def check_node_exists(driver, node_id: str) -> bool:
    """检查节点是否存在"""
    with driver.session(database=NEO4J_DATABASE) as session:
        result = session.run(
            "OPTIONAL MATCH (n:YikangSandbox {node_id: $node_id}) "
            "RETURN n IS NOT NULL AS exists",
            node_id=node_id,
        ).single()
        return bool(result and result["exists"])


def check_edge_exists(driver, edge_id: str) -> bool:
    """检查边是否已存在"""
    with driver.session(database=NEO4J_DATABASE) as session:
        result = session.run(
            "OPTIONAL MATCH ()-[r {edge_id: $edge_id}]->() "
            "RETURN r IS NOT NULL AS exists",
            edge_id=edge_id,
        ).single()
        return bool(result and result["exists"])


def import_relations(relations: list[dict], dry_run: bool = False) -> dict:
    """
    批量导入关系到 Neo4j
    返回统计字典: {imported, skipped_missing_nodes, skipped_existing, failed, details}
    """
    stats = {
        "imported": 0,
        "skipped_missing_nodes": 0,
        "skipped_existing": 0,
        "failed": 0,
        "details": [],
    }

    if not relations:
        logger.warning("没有待导入的关系")
        return stats

    driver = get_driver()
    if not dry_run and not driver:
        logger.error("无法获取 Neo4j 驱动")
        return stats

    # ── 预检：批量检查所有涉及的节点是否存在 ──
    logger.info(f"预检阶段：批量验证 {len(relations)} 条关系的端点...")
    all_node_ids = set()
    for rel in relations:
        all_node_ids.add(rel["source_node_id"])
        all_node_ids.add(rel["target_node_id"])

    node_exists_cache = {}
    batch_size = 500
    node_ids_list = list(all_node_ids)
    for i in range(0, len(node_ids_list), batch_size):
        batch = node_ids_list[i : i + batch_size]
        with driver.session(database=NEO4J_DATABASE) as session:
            result = session.run(
                "MATCH (n:YikangSandbox) WHERE n.node_id IN $ids "
                "RETURN n.node_id AS node_id",
                ids=batch,
            )
            for rec in result:
                node_exists_cache[rec["node_id"]] = True
        # 标记不存在的
        for nid in batch:
            if nid not in node_exists_cache:
                node_exists_cache[nid] = False

    missing_count = (
        len(all_node_ids) - sum(1 for v in node_exists_cache.values() if v)
    )
    logger.info(
        f"  节点检查完成: {sum(1 for v in node_exists_cache.values() if v)} 存在, "
        f"{missing_count} 不存在"
    )

    # ── 逐条处理 ──
    for idx, rel in enumerate(relations, 1):
        src = rel["source_node_id"]
        tgt = rel["target_node_id"]
        rt = rel["relation_type"]
        eid = rel["edge_id"]

        detail = {
            "row": idx,
            "source_node_id": src,
            "relation_type": rt,
            "target_node_id": tgt,
            "edge_id": eid,
            "status": "",
            "message": "",
        }

        # 检查源节点
        if not node_exists_cache.get(src):
            msg = f"源节点不存在: {src}"
            logger.warning(f"  跳过 ({idx}/{len(relations)}): {msg}")
            stats["skipped_missing_nodes"] += 1
            detail["status"] = "skipped_missing_source"
            detail["message"] = msg
            stats["details"].append(detail)
            continue

        # 检查目标节点
        if not node_exists_cache.get(tgt):
            msg = f"目标节点不存在: {tgt}"
            logger.warning(f"  跳过 ({idx}/{len(relations)}): {msg}")
            stats["skipped_missing_nodes"] += 1
            detail["status"] = "skipped_missing_target"
            detail["message"] = msg
            stats["details"].append(detail)
            continue

        # 检查是否已存在
        if check_edge_exists(driver, eid):
            msg = f"边已存在: {eid}"
            logger.info(f"  跳过 ({idx}/{len(relations)}): {msg}")
            stats["skipped_existing"] += 1
            detail["status"] = "skipped_existing"
            detail["message"] = msg
            stats["details"].append(detail)
            continue

        if dry_run:
            msg = f"[DRY-RUN] 将导入: ({src})-[{rt}]->({tgt})"
            logger.info(f"  {msg}")
            detail["status"] = "dry_run_ok"
            detail["message"] = "干运行模式，未实际写入"
            stats["details"].append(detail)
            continue

        # ── 实际导入 ──
        try:
            with driver.session(database=NEO4J_DATABASE) as session:
                props = {
                    "graph_scope": GRAPH_SCOPE,
                    "graph_version": GRAPH_VERSION,
                    "source": DEFAULT_SOURCE,
                    "certainty": rel.get("certainty", DEFAULT_CONFIDENCE),
                    "review_status": rel.get("review_status", "NEED_REVIEW"),
                    "source_record_id": DEFAULT_SOURCE,
                }
                if rel.get("conditions"):
                    props["conditions"] = rel["conditions"]

                query = (
                    f"MATCH (a:YikangSandbox {{node_id: $src}}) "
                    f"MATCH (b:YikangSandbox {{node_id: $tgt}}) "
                    f"MERGE (a)-[r:`{rt}` {{edge_id: $edge_id}}]->(b) "
                    "SET r += $props"
                )
                session.run(query, src=src, tgt=tgt, edge_id=eid, props=props)
                stats["imported"] += 1
                detail["status"] = "imported"
                detail["message"] = f"成功导入: ({src})-[{rt}]->({tgt})"
                logger.info(f"  ✅ ({idx}/{len(relations)}): {detail['message']}")
                stats["details"].append(detail)
        except Exception as e:
            msg = f"导入失败: {e}"
            logger.error(f"  ❌ ({idx}/{len(relations)}): {msg}")
            stats["failed"] += 1
            detail["status"] = "failed"
            detail["message"] = msg
            stats["details"].append(detail)

    driver.close()
    return stats


# ── 报告输出 ────────────────────────────────────────────────────────


def generate_report(stats: dict, input_file: str, dry_run: bool) -> str:
    """生成导入报告（Markdown）"""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines = [
        "# 缺失关系导入报告",
        f"\n**生成时间**: {ts}",
        f"**输入文件**: `{input_file}`",
        f"**模式**: {'干运行 (DRY-RUN)' if dry_run else '正式导入'}",
        f"**source 标记**: `{DEFAULT_SOURCE}`",
        f"**confidence 标记**: `{DEFAULT_CONFIDENCE}`",
        "",
        "## 统计摘要",
        f"| 指标 | 数量 |",
        f"|------|------|",
        f"| 成功导入 | {stats['imported']} |",
        f"| 跳过（节点缺失） | {stats['skipped_missing_nodes']} |",
        f"| 跳过（边已存在） | {stats['skipped_existing']} |",
        f"| 失败 | {stats['failed']} |",
        f"| 总计 | {stats['imported'] + stats['skipped_missing_nodes'] + stats['skipped_existing'] + stats['failed']} |",
        "",
    ]

    # 跳过明细
    skipped = [d for d in stats["details"] if "skipped" in d["status"]]
    if skipped:
        lines.append("## 跳过明细")
        lines.append("| 序号 | 源节点 | 关系类型 | 目标节点 | 原因 |")
        lines.append("|------|--------|----------|----------|------|")
        for d in skipped:
            lines.append(
                f"| {d['row']} | {d['source_node_id']} | {d['relation_type']} | {d['target_node_id']} | {d['message']} |"
            )
        lines.append("")

    # 失败明细
    failed = [d for d in stats["details"] if d["status"] == "failed"]
    if failed:
        lines.append("## 失败明细")
        lines.append("| 序号 | 源节点 | 关系类型 | 目标节点 | 错误信息 |")
        lines.append("|------|--------|----------|----------|----------|")
        for d in failed:
            lines.append(
                f"| {d['row']} | {d['source_node_id']} | {d['relation_type']} | {d['target_node_id']} | {d['message']} |"
            )
        lines.append("")

    # 导入成功明细
    imported = [d for d in stats["details"] if d["status"] in ("imported", "dry_run_ok")]
    if imported:
        lines.append("## 导入成功明细")
        lines.append("| 序号 | 源节点 | 关系类型 | 目标节点 | Edge ID |")
        lines.append("|------|--------|----------|----------|---------|")
        for d in imported:
            lines.append(
                f"| {d['row']} | {d['source_node_id']} | {d['relation_type']} | {d['target_node_id']} | {d['edge_id']} |"
            )
        lines.append("")

    lines.append(f"\n---\n*详细日志: `{log_file}`*")

    return "\n".join(lines)


# ── 示例模板生成 ──────────────────────────────────────────────────


def generate_example_csv(filepath: str):
    """生成示例输入文件,方便用户填写"""
    if os.path.exists(filepath):
        logger.info(f"示例文件已存在: {filepath}")
        return

    rows = [
        {
            "source_node_id": "SYM_low_back_pain",
            "relation_type": "MAY_INVOLVE",
            "target_node_id": "DIS_lumbar_disc",
            "edge_id": "MANUAL_001",
            "certainty": "待确认",
            "review_status": "NEED_REVIEW",
            "conditions": "",
        },
        {
            "source_node_id": "TEC_gentle_massage",
            "relation_type": "ALLOWS_SERVICE",
            "target_node_id": "SRV_massage_basic",
            "edge_id": "MANUAL_002",
            "certainty": "待确认",
            "review_status": "NEED_REVIEW",
            "conditions": "",
        },
        {
            "source_node_id": "DIS_lumbar_disc",
            "relation_type": "HAS_PROGNOSIS",
            "target_node_id": "PRO_improvement_4weeks",
            "edge_id": "MANUAL_003",
            "certainty": "待确认",
            "review_status": "NEED_REVIEW",
            "conditions": "连续2次无改善时触发",
        },
    ]

    with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    logger.info(f"已生成示例输入文件: {filepath}")


# ── 主入口 ──────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="缺失关系批量导入 Neo4j 脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
输入文件格式 (CSV):
  source_node_id,relation_type,target_node_id,edge_id,certainty,review_status,conditions
  SYM_001,MAY_INVOLVE,DIS_001,MANUAL_001,待确认,NEED_REVIEW,

输入文件格式 (JSON):
  [
    {"source_node_id":"SYM_001", "relation_type":"MAY_INVOLVE", "target_node_id":"DIS_001"},
    {"source":"SYM_002", "relation":"HAS_PROPERTY", "target":"SRV_001"}
  ]
  或
  {"relations": [...]}

也支持简化的三元组列表:
  [["SYM_001", "MAY_INVOLVE", "DIS_001"], ["TEC_001", "ALLOWS_SERVICE", "SRV_001"]]
""",
    )
    parser.add_argument(
        "--input",
        "-i",
        type=str,
        default=DEFAULT_INPUT,
        help=f"输入文件路径（支持 .csv / .json，默认: {DEFAULT_INPUT}）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="干运行模式：检查所有端点存在性但不写入数据库",
    )
    parser.add_argument(
        "--generate-example",
        action="store_true",
        help=f"在当前目录生成示例输入文件: {os.path.basename(DEFAULT_INPUT)}",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="不生成 Markdown 报告（仅输出到控制台）",
    )
    args = parser.parse_args()

    # 生成示例文件
    if args.generate_example:
        generate_example_csv(args.input)
        return

    # 连通性测试
    logger.info("=" * 60)
    logger.info("缺失关系批量导入脚本 v1.0")
    logger.info("=" * 60)

    if not args.dry_run:
        if not check_connectivity():
            logger.error("Neo4j 连接失败，终止运行")
            sys.exit(1)

    # 加载输入
    try:
        relations = load_relations(args.input)
    except Exception as e:
        logger.error(f"加载输入文件失败: {e}")
        sys.exit(1)

    if not relations:
        logger.error("未读取到任何有效关系，请检查输入文件格式")
        sys.exit(1)

    # 去重（按 edge_id）
    seen = set()
    unique_relations = []
    for rel in relations:
        eid = rel["edge_id"]
        if eid not in seen:
            seen.add(eid)
            unique_relations.append(rel)
    dup_count = len(relations) - len(unique_relations)
    if dup_count > 0:
        logger.warning(f"检测到 {dup_count} 条重复 edge_id，已自动去重")
    relations = unique_relations

    # 执行导入
    logger.info(f"开始处理 {len(relations)} 条关系...")
    logger.info(f"source 标记: {DEFAULT_SOURCE}")
    logger.info(f"confidence 标记: {DEFAULT_CONFIDENCE}")
    logger.info(f"模式: {'干运行 (DRY-RUN)' if args.dry_run else '正式导入'}")

    stats = import_relations(relations, dry_run=args.dry_run)

    # 输出统计
    logger.info("=" * 60)
    logger.info("导入完成")
    logger.info(f"  成功导入: {stats['imported']} 条")
    logger.info(f"  跳过（节点缺失）: {stats['skipped_missing_nodes']} 条")
    logger.info(f"  跳过（边已存在）: {stats['skipped_existing']} 条")
    logger.info(f"  失败: {stats['failed']} 条")
    logger.info("=" * 60)

    # 生成报告
    if not args.no_report:
        report = generate_report(stats, args.input, args.dry_run)
        report_path = os.path.join(
            REPORTS_DIR,
            f"missing_relations_import_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
        )
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        logger.info(f"报告已保存: {report_path}")

        # 同时保存 JSON
        json_path = report_path.replace(".md", ".json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"JSON 统计: {json_path}")

    # 退出码
    if stats["failed"] > 0:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
