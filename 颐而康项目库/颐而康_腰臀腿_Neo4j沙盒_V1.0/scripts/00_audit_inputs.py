#!/usr/bin/env python3
"""输入审计脚本：分析4个CSV文件的表头、编码、行数、字段类型、唯一性、引用完整性、JSON合法性。"""

import csv
import json
import os
import re
from collections import Counter, defaultdict

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = os.path.join(PROJECT_ROOT, "source")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)

FILES = {
    "nodes": "06_nodes_节点表.csv",
    "edges": "07_edges_关系表.csv",
    "aliases": "08_aliases_同义词表.csv",
    "sources": "09_source_records_来源追溯表.csv",
}


def detect_encoding(filepath):
    """尝试检测文件编码，优先检测BOM"""
    encodings = ["utf-8-sig", "utf-8", "gbk", "gb2312", "latin-1"]
    for enc in encodings:
        try:
            with open(filepath, "r", encoding=enc) as f:
                f.read(4096)
            return enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return "unknown"


def read_csv_safe(filepath, encoding):
    """安全读取CSV，返回表头和数据行"""
    with open(filepath, "r", encoding=encoding, newline="") as f:
        reader = csv.reader(f)
        headers = next(reader)
        rows = []
        for row in reader:
            # 跳过完全空行
            if row and any(cell.strip() for cell in row):
                rows.append(row)
    return headers, rows


def infer_field_types(headers, rows, sample_size=500):
    """推断每个字段的类型"""
    field_samples = defaultdict(list)
    for i, h in enumerate(headers):
        for row in rows[:sample_size]:
            if i < len(row) and row[i].strip():
                field_samples[h].append(row[i].strip())

    field_types = {}
    for h in headers:
        samples = field_samples.get(h, [])
        if not samples:
            field_types[h] = "empty_all_samples"
            continue
        int_cnt = 0
        float_cnt = 0
        bool_cnt = 0
        json_cnt = 0
        empty_cnt = 0
        for v in samples:
            if v == "":
                empty_cnt += 1
                continue
            # bool
            if v.lower() in ("true", "false"):
                bool_cnt += 1
            # int
            try:
                int(v)
                int_cnt += 1
            except ValueError:
                pass
            # float
            try:
                float(v)
                float_cnt += 1
            except ValueError:
                pass
            # json
            if v.startswith("{") or v.startswith("["):
                try:
                    json.loads(v)
                    json_cnt += 1
                except (json.JSONDecodeError, ValueError):
                    pass

        total = len(samples)
        if bool_cnt > total * 0.8:
            field_types[h] = "boolean"
        elif int_cnt > total * 0.8:
            field_types[h] = "integer"
        elif float_cnt > total * 0.8:
            field_types[h] = "float"
        elif json_cnt > total * 0.5:
            field_types[h] = "json"
        elif empty_cnt > total * 0.8:
            field_types[h] = "mostly_empty"
        else:
            field_types[h] = "string"

    return field_types


def check_json_field(rows, col_idx, field_name):
    """检查JSON字段合法性"""
    errors = []
    for row_idx, row in enumerate(rows, start=2):
        if col_idx < len(row):
            val = row[col_idx].strip()
            if val and val != "{}":
                try:
                    json.loads(val)
                except (json.JSONDecodeError, ValueError) as e:
                    errors.append({"row": row_idx, "field": field_name, "value_preview": val[:100], "error": str(e)})
    return errors


def analyze_nodes(filepath, encoding):
    """分析节点表"""
    headers, rows = read_csv_safe(filepath, encoding)
    print(f"  节点表: {len(headers)} 列, {len(rows)} 行数据")
    print(f"  表头: {headers}")

    field_types = infer_field_types(headers, rows)

    # node_id 唯一性
    node_id_idx = headers.index("node_id")
    node_ids = []
    for row in rows:
        if node_id_idx < len(row):
            node_ids.append(row[node_id_idx].strip())

    node_id_counter = Counter(node_ids)
    dupes = {k: v for k, v in node_id_counter.items() if v > 1}
    empty_node_ids = sum(1 for nid in node_ids if not nid)

    # node_type 分布
    nt_idx = headers.index("node_type") if "node_type" in headers else -1
    node_types = Counter()
    if nt_idx >= 0:
        for row in rows:
            if nt_idx < len(row):
                node_types[row[nt_idx].strip()] += 1

    # review_status 分布
    rs_idx = headers.index("review_status") if "review_status" in headers else -1
    review_statuses = Counter()
    if rs_idx >= 0:
        for row in rows:
            if rs_idx < len(row):
                review_statuses[row[rs_idx].strip()] += 1

    # canonical_key 有值比例
    ck_idx = headers.index("canonical_key") if "canonical_key" in headers else -1
    canonical_key_count = 0
    if ck_idx >= 0:
        for row in rows:
            if ck_idx < len(row) and row[ck_idx].strip():
                canonical_key_count += 1

    # attributes_json 合法性
    aj_idx = headers.index("attributes_json") if "attributes_json" in headers else -1
    json_errors = []
    if aj_idx >= 0:
        json_errors = check_json_field(rows, aj_idx, "attributes_json")

    # source_record_id_primary 有值比例
    srp_idx = headers.index("source_record_id_primary") if "source_record_id_primary" in headers else -1
    primary_source_count = 0
    if srp_idx >= 0:
        for row in rows:
            if srp_idx < len(row) and row[srp_idx].strip():
                primary_source_count += 1

    result = {
        "file": os.path.basename(filepath),
        "encoding": encoding,
        "columns": len(headers),
        "data_rows": len(rows),
        "headers": headers,
        "field_types": field_types,
        "node_id_unique": len(dupes) == 0 and empty_node_ids == 0,
        "node_id_duplicates": dupes,
        "node_id_empty_count": empty_node_ids,
        "node_types": dict(node_types),
        "review_statuses": dict(review_statuses),
        "canonical_key_filled_count": canonical_key_count,
        "canonical_key_total": len(rows),
        "primary_source_filled_count": primary_source_count,
        "primary_source_total": len(rows),
        "json_errors_count": len(json_errors),
        "json_error_samples": json_errors[:20],
    }
    return result, rows, node_ids, headers


def analyze_edges(filepath, encoding):
    """分析关系表"""
    headers, rows = read_csv_safe(filepath, encoding)
    print(f"  关系表: {len(headers)} 列, {len(rows)} 行数据")
    print(f"  表头: {headers}")

    field_types = infer_field_types(headers, rows)

    # edge_id 唯一性
    eid_idx = headers.index("edge_id")
    edge_ids = []
    for row in rows:
        if eid_idx < len(row):
            edge_ids.append(row[eid_idx].strip())

    edge_id_counter = Counter(edge_ids)
    dupes = {k: v for k, v in edge_id_counter.items() if v > 1}
    empty_edge_ids = sum(1 for eid in edge_ids if not eid)

    # source_node_id 和 target_node_id 收集
    sn_idx = headers.index("source_node_id")
    tn_idx = headers.index("target_node_id")
    source_nodes = set()
    target_nodes = set()
    for row in rows:
        if sn_idx < len(row):
            source_nodes.add(row[sn_idx].strip())
        if tn_idx < len(row):
            target_nodes.add(row[tn_idx].strip())

    # relation_type 分布
    rt_idx = headers.index("relation_type")
    relation_types = Counter()
    for row in rows:
        if rt_idx < len(row):
            relation_types[row[rt_idx].strip()] += 1

    # certainty 分布
    cert_idx = headers.index("certainty") if "certainty" in headers else -1
    certainties = Counter()
    if cert_idx >= 0:
        for row in rows:
            if cert_idx < len(row):
                certainties[row[cert_idx].strip()] += 1

    # review_status 分布
    rs_idx = headers.index("review_status") if "review_status" in headers else -1
    review_statuses = Counter()
    if rs_idx >= 0:
        for row in rows:
            if rs_idx < len(row):
                review_statuses[row[rs_idx].strip()] += 1

    # source_record_id 有值比例
    sri_idx = headers.index("source_record_id") if "source_record_id" in headers else -1
    source_filled = 0
    if sri_idx >= 0:
        for row in rows:
            if sri_idx < len(row) and row[sri_idx].strip():
                source_filled += 1

    result = {
        "file": os.path.basename(filepath),
        "encoding": encoding,
        "columns": len(headers),
        "data_rows": len(rows),
        "headers": headers,
        "field_types": field_types,
        "edge_id_unique": len(dupes) == 0 and empty_edge_ids == 0,
        "edge_id_duplicates": dupes,
        "edge_id_empty_count": empty_edge_ids,
        "unique_source_node_ids": len(source_nodes),
        "unique_target_node_ids": len(target_nodes),
        "relation_types": dict(relation_types),
        "certainties": dict(certainties),
        "review_statuses": dict(review_statuses),
        "source_record_filled_count": source_filled,
        "source_record_total": len(rows),
        "source_nodes": list(source_nodes),
        "target_nodes": list(target_nodes),
    }
    return result, rows, headers


def analyze_aliases(filepath, encoding):
    """分析同义词表"""
    headers, rows = read_csv_safe(filepath, encoding)
    print(f"  同义词表: {len(headers)} 列, {len(rows)} 行数据")
    print(f"  表头: {headers}")

    field_types = infer_field_types(headers, rows)

    # alias_id 唯一性
    aid_idx = headers.index("alias_id")
    alias_ids = []
    for row in rows:
        if aid_idx < len(row):
            alias_ids.append(row[aid_idx].strip())

    alias_id_counter = Counter(alias_ids)
    dupes = {k: v for k, v in alias_id_counter.items() if v > 1}

    # target_entity_id 收集
    tei_idx = headers.index("target_entity_id")
    target_entities = set()
    for row in rows:
        if tei_idx < len(row):
            target_entities.add(row[tei_idx].strip())

    # alias_type 分布
    at_idx = headers.index("alias_type") if "alias_type" in headers else -1
    alias_types = Counter()
    if at_idx >= 0:
        for row in rows:
            if at_idx < len(row):
                alias_types[row[at_idx].strip()] += 1

    # review_status 分布
    rs_idx = headers.index("review_status") if "review_status" in headers else -1
    review_statuses = Counter()
    if rs_idx >= 0:
        for row in rows:
            if rs_idx < len(row):
                review_statuses[row[rs_idx].strip()] += 1

    # source_record_id 有值比例
    sri_idx = headers.index("source_record_id") if "source_record_id" in headers else -1
    source_filled = 0
    if sri_idx >= 0:
        for row in rows:
            if sri_idx < len(row) and row[sri_idx].strip():
                source_filled += 1

    result = {
        "file": os.path.basename(filepath),
        "encoding": encoding,
        "columns": len(headers),
        "data_rows": len(rows),
        "headers": headers,
        "field_types": field_types,
        "alias_id_unique": len(dupes) == 0,
        "alias_id_duplicates": dupes,
        "unique_target_entity_ids": len(target_entities),
        "target_entities": list(target_entities),
        "alias_types": dict(alias_types),
        "review_statuses": dict(review_statuses),
        "source_record_filled_count": source_filled,
        "source_record_total": len(rows),
    }
    return result, rows, headers


def analyze_sources(filepath, encoding):
    """分析来源追溯表"""
    headers, rows = read_csv_safe(filepath, encoding)
    print(f"  来源表: {len(headers)} 列, {len(rows)} 行数据")
    print(f"  表头: {headers}")

    field_types = infer_field_types(headers, rows)

    # source_record_id 唯一性
    sri_idx = headers.index("source_record_id")
    source_ids = []
    for row in rows:
        if sri_idx < len(row):
            source_ids.append(row[sri_idx].strip())

    source_id_counter = Counter(source_ids)
    dupes = {k: v for k, v in source_id_counter.items() if v > 1}

    # source_type 分布
    st_idx = headers.index("source_type") if "source_type" in headers else -1
    source_types = Counter()
    if st_idx >= 0:
        for row in rows:
            if st_idx < len(row):
                source_types[row[st_idx].strip()] += 1

    # raw_record_json 合法性
    rrj_idx = headers.index("raw_record_json") if "raw_record_json" in headers else -1
    json_errors = []
    if rrj_idx >= 0:
        json_errors = check_json_field(rows, rrj_idx, "raw_record_json")

    result = {
        "file": os.path.basename(filepath),
        "encoding": encoding,
        "columns": len(headers),
        "data_rows": len(rows),
        "headers": headers,
        "field_types": field_types,
        "source_record_id_unique": len(dupes) == 0,
        "source_record_id_duplicates": dupes,
        "source_types": dict(source_types),
        "json_errors_count": len(json_errors),
        "json_error_samples": json_errors[:20],
    }
    return result, rows, source_ids, headers


def build_reference_report(nodes_rows, node_headers, edges_rows, edge_headers, aliases_rows, alias_headers, source_ids):
    """构建引用完整性报告"""
    nodes_all = [row[node_headers.index("node_id")].strip() for row in nodes_rows if node_headers.index("node_id") < len(row)]
    node_id_set = set(nodes_all)

    sn_idx = edge_headers.index("source_node_id")
    tn_idx = edge_headers.index("target_node_id")

    missing_source = []
    missing_target = []
    for row in edges_rows:
        src = row[sn_idx].strip() if sn_idx < len(row) else ""
        tgt = row[tn_idx].strip() if tn_idx < len(row) else ""
        if src and src not in node_id_set:
            missing_source.append(src)
        if tgt and tgt not in node_id_set:
            missing_target.append(tgt)

    # alias target 是否指向存在的节点
    tei_idx = alias_headers.index("target_entity_id")
    missing_alias_target = []
    for row in aliases_rows:
        tgt = row[tei_idx].strip() if tei_idx < len(row) else ""
        if tgt and tgt not in node_id_set:
            missing_alias_target.append(tgt)

    # 所有被引用的 source_record_id 是否在 sources 中存在
    source_ids_set = set(source_ids)

    # 收集所有被引用的 source_record_id
    ref_source_ids = set()
    # 节点: primary + list
    srp_idx = node_headers.index("source_record_id_primary") if "source_record_id_primary" in node_headers else -1
    srs_idx = node_headers.index("source_record_ids") if "source_record_ids" in node_headers else -1
    for row in nodes_rows:
        if srp_idx >= 0 and srp_idx < len(row) and row[srp_idx].strip():
            ref_source_ids.add(row[srp_idx].strip())
        if srs_idx >= 0 and srs_idx < len(row) and row[srs_idx].strip():
            for sid in row[srs_idx].strip().split(";"):
                sid = sid.strip()
                if sid:
                    ref_source_ids.add(sid)

    # 边: source_record_id
    sri_edges = edge_headers.index("source_record_id") if "source_record_id" in edge_headers else -1
    for row in edges_rows:
        if sri_edges >= 0 and sri_edges < len(row) and row[sri_edges].strip():
            ref_source_ids.add(row[sri_edges].strip())

    # alias: source_record_id
    sri_aliases = alias_headers.index("source_record_id") if "source_record_id" in alias_headers else -1
    for row in aliases_rows:
        if sri_aliases >= 0 and sri_aliases < len(row) and row[sri_aliases].strip():
            ref_source_ids.add(row[sri_aliases].strip())

    missing_sources = ref_source_ids - source_ids_set

    return {
        "edges_missing_source_node": {"count": len(missing_source), "samples": missing_source[:20]},
        "edges_missing_target_node": {"count": len(missing_target), "samples": missing_target[:20]},
        "aliases_missing_target_node": {"count": len(missing_alias_target), "samples": missing_alias_target[:20]},
        "orphan_source_record_ids": {
            "count": len(missing_sources),
            "total": len(ref_source_ids),
            "samples": list(missing_sources)[:20],
        },
    }


def generate_report_md(nodes_info, edges_info, aliases_info, sources_info, ref_report, stats):
    """生成 Markdown 报告"""
    md = []
    md.append("# 输入文件审计报告\n")
    md.append(f"**审计时间**: 自动生成\n")
    md.append(f"**项目**: 颐而康_腰臀腿_Neo4j沙盒_V1.0\n\n")

    md.append("## 1. 文件概览\n")
    md.append("| 文件 | 编码 | 列数 | 数据行数 |")
    md.append("|------|------|------|----------|")
    md.append(f"| {nodes_info['file']} | {nodes_info['encoding']} | {nodes_info['columns']} | {nodes_info['data_rows']} |")
    md.append(f"| {edges_info['file']} | {edges_info['encoding']} | {edges_info['columns']} | {edges_info['data_rows']} |")
    md.append(f"| {aliases_info['file']} | {aliases_info['encoding']} | {aliases_info['columns']} | {aliases_info['data_rows']} |")
    md.append(f"| {sources_info['file']} | {sources_info['encoding']} | {sources_info['columns']} | {sources_info['data_rows']} |")
    md.append("")

    md.append("## 2. 节点表 (06_nodes_节点表.csv)\n")
    md.append(f"- **node_id 唯一**: {'✅ 是' if nodes_info['node_id_unique'] else '❌ 否 (有重复)'}")
    if nodes_info['node_id_duplicates']:
        md.append(f"- **重复 node_id**: {list(nodes_info['node_id_duplicates'].keys())[:5]}")
    md.append(f"- **空 node_id**: {nodes_info['node_id_empty_count']}")
    md.append(f"- **canonical_key 有值**: {nodes_info['canonical_key_filled_count']}/{nodes_info['canonical_key_total']}")
    md.append(f"- **primary source 有值**: {nodes_info['primary_source_filled_count']}/{nodes_info['primary_source_total']}")
    md.append(f"- **JSON 错误**: {nodes_info['json_errors_count']}")
    md.append("")

    md.append("### 2.1 node_type 分布\n")
    md.append("| node_type | 数量 |")
    md.append("|-----------|------|")
    for nt, cnt in sorted(nodes_info['node_types'].items(), key=lambda x: -x[1]):
        md.append(f"| {nt} | {cnt} |")
    md.append("")

    md.append("### 2.2 review_status 分布\n")
    md.append("| status | 数量 |")
    md.append("|--------|------|")
    for rs, cnt in sorted(nodes_info['review_statuses'].items(), key=lambda x: -x[1]):
        md.append(f"| {rs} | {cnt} |")
    md.append("")

    md.append("### 2.3 字段类型推断\n")
    md.append("| 字段 | 推断类型 |")
    md.append("|------|----------|")
    for h, t in nodes_info['field_types'].items():
        md.append(f"| {h} | {t} |")
    md.append("")

    md.append("## 3. 关系表 (07_edges_关系表.csv)\n")
    md.append(f"- **edge_id 唯一**: {'✅ 是' if edges_info['edge_id_unique'] else '❌ 否 (有重复)'}")
    if edges_info['edge_id_duplicates']:
        md.append(f"- **重复 edge_id**: {list(edges_info['edge_id_duplicates'].keys())[:5]}")
    md.append(f"- **空 edge_id**: {edges_info['edge_id_empty_count']}")
    md.append(f"- **唯一起点**: {edges_info['unique_source_node_ids']}")
    md.append(f"- **唯一终点**: {edges_info['unique_target_node_ids']}")
    md.append(f"- **source_record_id 有值**: {edges_info['source_record_filled_count']}/{edges_info['source_record_total']}")
    md.append("")

    md.append("### 3.1 relation_type 分布\n")
    md.append("| relation_type | 数量 |")
    md.append("|---------------|------|")
    for rt, cnt in sorted(edges_info['relation_types'].items(), key=lambda x: -x[1]):
        md.append(f"| {rt} | {cnt} |")
    md.append("")

    md.append("### 3.2 certainty 分布\n")
    md.append("| certainty | 数量 |")
    md.append("|-----------|------|")
    for c, cnt in sorted(edges_info['certainties'].items(), key=lambda x: -x[1]):
        md.append(f"| {c} | {cnt} |")
    md.append("")

    md.append("### 3.3 review_status 分布\n")
    md.append("| status | 数量 |")
    md.append("|--------|------|")
    for rs, cnt in sorted(edges_info['review_statuses'].items(), key=lambda x: -x[1]):
        md.append(f"| {rs} | {cnt} |")
    md.append("")

    md.append("## 4. 同义词表 (08_aliases_同义词表.csv)\n")
    md.append(f"- **alias_id 唯一**: {'✅ 是' if aliases_info['alias_id_unique'] else '❌ 否 (有重复)'}")
    md.append(f"- **唯一目标实体**: {aliases_info['unique_target_entity_ids']}")
    md.append("")

    md.append("### 4.1 alias_type 分布\n")
    md.append("| alias_type | 数量 |")
    md.append("|------------|------|")
    for at, cnt in sorted(aliases_info['alias_types'].items(), key=lambda x: -x[1]):
        md.append(f"| {at} | {cnt} |")
    md.append("")

    md.append("## 5. 来源追溯表 (09_source_records_来源追溯表.csv)\n")
    md.append(f"- **source_record_id 唯一**: {'✅ 是' if sources_info['source_record_id_unique'] else '❌ 否 (有重复)'}")
    md.append(f"- **JSON 错误**: {sources_info['json_errors_count']}")
    md.append("")

    md.append("### 5.1 source_type 分布\n")
    md.append("| source_type | 数量 |")
    md.append("|-------------|------|")
    for st, cnt in sorted(sources_info['source_types'].items(), key=lambda x: -x[1]):
        md.append(f"| {st} | {cnt} |")
    md.append("")

    md.append("## 6. 引用完整性检查\n")
    md.append(f"- **边的起点不存在于节点表**: {ref_report['edges_missing_source_node']['count']}")
    if ref_report['edges_missing_source_node']['samples']:
        md.append(f"  - 样本: {ref_report['edges_missing_source_node']['samples'][:5]}")
    md.append(f"- **边的终点不存在于节点表**: {ref_report['edges_missing_target_node']['count']}")
    if ref_report['edges_missing_target_node']['samples']:
        md.append(f"  - 样本: {ref_report['edges_missing_target_node']['samples'][:5]}")
    md.append(f"- **alias目标不存在于节点表**: {ref_report['aliases_missing_target_node']['count']}")
    md.append(f"- **来源记录缺失**(被引用但不在source表): {ref_report['orphan_source_record_ids']['count']}/{ref_report['orphan_source_record_ids']['total']}")
    md.append("")

    md.append("## 7. 整体统计\n")
    md.append(f"- **总节点数**: {nodes_info['data_rows']}")
    md.append(f"- **总关系数**: {edges_info['data_rows']}")
    md.append(f"- **总同义词数**: {aliases_info['data_rows']}")
    md.append(f"- **总来源记录数**: {sources_info['data_rows']}")
    md.append("")

    return "\n".join(md)


def build_statistics_json(nodes_info, edges_info, aliases_info, sources_info, ref_report):
    """构建 JSON 统计"""
    return {
        "nodes": {
            "file": nodes_info["file"],
            "data_rows": nodes_info["data_rows"],
            "node_id_unique": nodes_info["node_id_unique"],
            "node_id_duplicate_count": len(nodes_info["node_id_duplicates"]),
            "node_id_empty_count": nodes_info["node_id_empty_count"],
            "canonical_key_filled_ratio": round(nodes_info["canonical_key_filled_count"] / max(nodes_info["canonical_key_total"], 1), 4),
            "primary_source_filled_ratio": round(nodes_info["primary_source_filled_count"] / max(nodes_info["primary_source_total"], 1), 4),
            "json_errors_count": nodes_info["json_errors_count"],
            "node_types": nodes_info["node_types"],
            "review_statuses": nodes_info["review_statuses"],
        },
        "edges": {
            "file": edges_info["file"],
            "data_rows": edges_info["data_rows"],
            "edge_id_unique": edges_info["edge_id_unique"],
            "edge_id_duplicate_count": len(edges_info["edge_id_duplicates"]),
            "relation_types": edges_info["relation_types"],
            "certainties": edges_info["certainties"],
            "review_statuses": edges_info["review_statuses"],
        },
        "aliases": {
            "file": aliases_info["file"],
            "data_rows": aliases_info["data_rows"],
            "alias_id_unique": aliases_info["alias_id_unique"],
            "unique_target_entity_ids": aliases_info["unique_target_entity_ids"],
            "alias_types": aliases_info["alias_types"],
        },
        "sources": {
            "file": sources_info["file"],
            "data_rows": sources_info["data_rows"],
            "source_record_id_unique": sources_info["source_record_id_unique"],
            "source_types": sources_info["source_types"],
            "json_errors_count": sources_info["json_errors_count"],
        },
        "referential_integrity": {
            "edges_missing_source_node_count": ref_report["edges_missing_source_node"]["count"],
            "edges_missing_target_node_count": ref_report["edges_missing_target_node"]["count"],
            "aliases_missing_target_node_count": ref_report["aliases_missing_target_node"]["count"],
            "orphan_source_record_ids_count": ref_report["orphan_source_record_ids"]["count"],
            "total_referenced_source_ids": ref_report["orphan_source_record_ids"]["total"],
        },
    }


def main():
    print("=" * 60)
    print("输入文件审计")
    print("=" * 60)

    # 1. 节点表
    print("\n[1/4] 分析节点表...")
    node_path = os.path.join(SOURCE_DIR, FILES["nodes"])
    node_enc = detect_encoding(node_path)
    print(f"  编码: {node_enc}")
    nodes_info, nodes_rows, node_ids, node_headers = analyze_nodes(node_path, node_enc)

    # 2. 关系表
    print("\n[2/4] 分析关系表...")
    edge_path = os.path.join(SOURCE_DIR, FILES["edges"])
    edge_enc = detect_encoding(edge_path)
    print(f"  编码: {edge_enc}")
    edges_info, edges_rows, edge_headers = analyze_edges(edge_path, edge_enc)

    # 3. 同义词表
    print("\n[3/4] 分析同义词表...")
    alias_path = os.path.join(SOURCE_DIR, FILES["aliases"])
    alias_enc = detect_encoding(alias_path)
    print(f"  编码: {alias_enc}")
    aliases_info, aliases_rows, alias_headers = analyze_aliases(alias_path, alias_enc)

    # 4. 来源表
    print("\n[4/4] 分析来源表...")
    source_path = os.path.join(SOURCE_DIR, FILES["sources"])
    source_enc = detect_encoding(source_path)
    print(f"  编码: {source_enc}")
    sources_info, sources_rows, source_ids, source_headers = analyze_sources(source_path, source_enc)

    # 5. 引用完整性
    print("\n[5/5] 检查引用完整性...")
    ref_report = build_reference_report(
        nodes_rows, node_headers,
        edges_rows, edge_headers,
        aliases_rows, alias_headers,
        source_ids
    )

    # 生成报告
    stats = {}
    md_report = generate_report_md(nodes_info, edges_info, aliases_info, sources_info, ref_report, stats)
    json_report = build_statistics_json(nodes_info, edges_info, aliases_info, sources_info, ref_report)

    # 写入文件
    md_path = os.path.join(REPORTS_DIR, "input_schema_report.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_report)
    print(f"\n✅ 已生成: {md_path}")

    json_path = os.path.join(REPORTS_DIR, "input_statistics.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(json_report, f, ensure_ascii=False, indent=2)
    print(f"✅ 已生成: {json_path}")

    # 摘要输出
    print("\n" + "=" * 60)
    print("审计结果摘要")
    print("=" * 60)
    print(f"节点: {nodes_info['data_rows']} | 边: {edges_info['data_rows']} | 别名: {aliases_info['data_rows']} | 来源: {sources_info['data_rows']}")
    print(f"node_id唯一: {nodes_info['node_id_unique']} | edge_id唯一: {edges_info['edge_id_unique']}")
    print(f"边起点缺失: {ref_report['edges_missing_source_node']['count']} | 边终点缺失: {ref_report['edges_missing_target_node']['count']}")
    print(f"alias目标缺失: {ref_report['aliases_missing_target_node']['count']} | 来源记录缺失: {ref_report['orphan_source_record_ids']['count']}")
    print(f"JSON错误(节点): {nodes_info['json_errors_count']} | JSON错误(来源): {sources_info['json_errors_count']}")

    return nodes_info, edges_info, aliases_info, sources_info, ref_report


if __name__ == "__main__":
    main()
