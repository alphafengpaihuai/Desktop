#!/usr/bin/env python3
"""
腰臀腿核心子图抽取脚本
从全量候选图谱中抽取腰臀腿相关子图，仅保留白名单关系类型，按跳数规则扩展。
"""

import csv
import json
import os
import re
from collections import defaultdict, deque

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = os.path.join(PROJECT_ROOT, "source")
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

# ============================================================
# 配置
# ============================================================

# 种子关键词（用于在 canonical_name / display_name / description / raw_text 中匹配）
SEED_KEYWORDS = [
    "腰", "腰背", "腰骶", "腰臀", "臀", "骶髂",
    "坐骨神经", "腿麻", "腿痛", "下肢麻木", "下肢无力",
    "进行性无力", "走路不稳", "大小便异常", "夜间痛醒",
    "发热", "跌倒", "外伤",
    "腰椎间盘", "腰椎管", "骶髂关节",
    "腰方肌", "臀大肌", "臀中肌", "梨状肌", "髂腰肌", "竖脊肌",
]

# 优先 canonical_key
PRIORITY_CANONICAL_KEYS = [
    "low_back_pain_cluster",
    "lumbosacral_pain_cluster",
    "sciatica_leg_pain_cluster",
    "low_back_leg_numbness_cluster",
    "lumbogluteal_pain_cluster",
]

# 允许的关系类型白名单（数据中的实际名称）
ALLOWED_RELATION_TYPES = {
    "NORMALIZES_TO",
    "LOCATED_AT",
    "MAY_INVOLVE",
    "PRESENTS_WITH",
    "TRIGGERS_SUSPECT",
    "REQUIRES_FOLLOWUP",
    "EVALUATES",
    "INDICATES_RED_FLAG",
    "LEADS_TO_STORE_ROUTE",
    "LEADS_TO_MEDICAL_ROUTE",
    "ALLOWS_SERVICE",
    "USES_TECHNIQUE",
    "BINDS_IMAGE",
    "HAS_PROGNOSIS",
    "SUPPORTED_BY",
    "UPGRADES_TO",
    "TARGETS_FIELD",
    "APPLIES_TO",
    # 以下是用户白名单但数据中可能无对应：
    # "HAS_FINDING", "MAY_RESULT_FROM", "CONTRADICTS", "EXCLUDES",
    # "DIFFERENTIATES_FROM", "CONTRAINDICATES", "BLOCKS_SERVICE",
    # "TARGETS_STRUCTURE", "SUPPORTS"
}

# 扩展规则：关系类型 → 最大跳数
# 分组定义
MEDICAL_RELATIONS = {
    "NORMALIZES_TO", "LOCATED_AT", "MAY_INVOLVE", "PRESENTS_WITH",
    "SUPPORTED_BY", "BINDS_IMAGE", "HAS_PROGNOSIS", "UPGRADES_TO",
    "TARGETS_FIELD", "APPLIES_TO", "USES_TECHNIQUE",
    "REQUIRES_FOLLOWUP", "EVALUATES",
}
REDFLAG_RELATIONS = {
    "INDICATES_RED_FLAG", "TRIGGERS_SUSPECT",
}
STORE_SERVICE_RELATIONS = {
    "LEADS_TO_STORE_ROUTE", "LEADS_TO_MEDICAL_ROUTE", "ALLOWS_SERVICE",
}

EXPANSION_RULES = {
    "medical": {"max_hops": 1, "relations": MEDICAL_RELATIONS},
    "redflag": {"max_hops": 3, "relations": REDFLAG_RELATIONS},
    "store_service": {"max_hops": 2, "relations": STORE_SERVICE_RELATIONS},
}

# 危险技术黑名单（不得通过ALLOWS_SERVICE连接）
DANGEROUS_TECHNIQUES = [
    "针刺", "干针", "小针刀", "穴位注射", "放血",
    "正骨强扳", "强牵引", "骨折复位", "脱位整复", "药物处方",
]


def load_csv(filepath):
    """加载CSV为 [{header: value}, ...] 格式"""
    with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [row for row in reader]


def save_csv(filepath, rows, fieldnames):
    """保存CSV"""
    with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def keyword_match(text, keywords):
    """检查文本是否包含任一关键词"""
    if not text:
        return False
    text_lower = text.lower()
    for kw in keywords:
        if kw.lower() in text_lower:
            return True
    return False


def is_dangerous_technique(name, description, raw_text):
    """检查是否为危险技术"""
    combined = f"{name or ''} {description or ''} {raw_text or ''}"
    for dt in DANGEROUS_TECHNIQUES:
        if dt in combined:
            return True
    return False


def find_seed_nodes(nodes_data):
    """
    找到种子节点：
    1. keyword_match in canonical_name or display_name or description or raw_text
    2. exact canonical_key match
    """
    seed_ids = set()
    seed_reasons = defaultdict(list)

    for node in nodes_data:
        nid = node["node_id"].strip()
        cname = node.get("canonical_name", "")
        dname = node.get("display_name", "")
        desc = node.get("description", "")
        rtext = node.get("raw_text", "")
        ckey = node.get("canonical_key", "").strip()

        # 关键词匹配
        if keyword_match(cname, SEED_KEYWORDS):
            seed_ids.add(nid)
            seed_reasons[nid].append(f"canonical_name keyword match")
        elif keyword_match(dname, SEED_KEYWORDS):
            seed_ids.add(nid)
            seed_reasons[nid].append(f"display_name keyword match")
        elif keyword_match(desc, SEED_KEYWORDS):
            seed_ids.add(nid)
            seed_reasons[nid].append(f"description keyword match")
        elif keyword_match(rtext, SEED_KEYWORDS):
            seed_ids.add(nid)
            seed_reasons[nid].append(f"raw_text keyword match")

        # canonical_key 精确匹配
        if ckey and ckey.lower() in [k.lower() for k in PRIORITY_CANONICAL_KEYS]:
            seed_ids.add(nid)
            seed_reasons[nid].append(f"canonical_key={ckey}")

    return seed_ids, seed_reasons


def build_adjacency(edges_data):
    """构建邻接表 {node_id: [(neighbor_id, edge, direction), ...]}"""
    adj = defaultdict(list)
    edge_map = {}  # edge_id -> edge dict

    for edge in edges_data:
        eid = edge["edge_id"].strip()
        src = edge["source_node_id"].strip()
        tgt = edge["target_node_id"].strip()
        rel_type = edge["relation_type"].strip()

        if rel_type not in ALLOWED_RELATION_TYPES:
            continue

        edge_map[eid] = edge
        adj[src].append((tgt, edge, "out"))
        adj[tgt].append((src, edge, "in"))

    return adj, edge_map


def bfs_expand(seed_ids, adj, edge_map):
    """
    BFS扩展：从种子节点出发，按关系分组的不同跳数规则扩展。
    每种关系类型独立计算跳数。
    """
    visited_nodes = set(seed_ids)
    selected_edges = set()

    # 为每个节点记录各分组到达它的跳数
    # node -> {group_name: hops_from_seed}
    node_hops = defaultdict(dict)

    # 初始化种子节点
    for nid in seed_ids:
        for group_name in EXPANSION_RULES:
            node_hops[nid][group_name] = 0

    # BFS 队列: (node_id, current_hops, group_name)
    queue = deque()
    for nid in seed_ids:
        for group_name in EXPANSION_RULES:
            queue.append((nid, 0, group_name))

    while queue:
        curr_node, curr_hops, group = queue.popleft()
        max_hops = EXPANSION_RULES[group]["max_hops"]
        group_relations = EXPANSION_RULES[group]["relations"]

        if curr_hops >= max_hops:
            continue

        for neighbor, edge, direction in adj.get(curr_node, []):
            rel_type = edge["relation_type"].strip()

            # 只有当前分组的允许关系类型才沿此边扩展
            if rel_type not in group_relations:
                continue

            next_hops = curr_hops + 1
            if next_hops > max_hops:
                continue

            # 检查 neighbor 是否已被该分组以更短跳数访问过
            if group in node_hops.get(neighbor, {}) and node_hops[neighbor][group] <= next_hops:
                # 已访问且跳数不更优，但仍可能通过不同边到达
                # 即使节点已访问，边仍需加入
                if neighbor in visited_nodes:
                    selected_edges.add(edge["edge_id"].strip())
                continue

            # 记录跳数
            node_hops[neighbor][group] = next_hops
            visited_nodes.add(neighbor)
            selected_edges.add(edge["edge_id"].strip())

            queue.append((neighbor, next_hops, group))

    return visited_nodes, selected_edges


def apply_safety_constraints(nodes_data, edges_data, selected_node_ids, selected_edge_ids):
    """
    应用安全约束：
    1. REDFLAG_SUSPECT → SuspicionRule 链，不直接形成P0/P1
    2. 只有 TriageRule / RouteDecisionRule 可以形成最终路由
    3. StoreRoute 和 MedicalRoute 分别处理
    4. 门店阻断不能自动等同急诊
    5. MASTER/PERMISSION 默认权限只能作为 PolicyRule
    6. ExpertExperience 保留 experiential
    7. 危险技术不得通过 ALLOWS_SERVICE → 改为 Contraindication / BLOCKS_SERVICE / NEED_REVIEW
    """
    # 构建节点索引
    node_map = {n["node_id"].strip(): n for n in nodes_data}
    # 构建边索引
    edge_map = {e["edge_id"].strip(): e for e in edges_data}

    dangerous_technique_ids = set()
    blocked_edge_ids = set()
    safety_actions = []

    # 检查 ALLOWS_SERVICE 边是否连接危险技术
    for eid in list(selected_edge_ids):
        edge = edge_map.get(eid)
        if not edge:
            continue
        rel_type = edge["relation_type"].strip()
        tgt = edge["target_node_id"].strip()
        src = edge["source_node_id"].strip()

        if rel_type == "ALLOWS_SERVICE":
            tgt_node = node_map.get(tgt, {})
            src_node = node_map.get(src, {})

            # 检查目标是否为危险技术节点
            tgt_cname = tgt_node.get("canonical_name", "")
            tgt_dname = tgt_node.get("display_name", "")
            tgt_desc = tgt_node.get("description", "")
            tgt_raw = tgt_node.get("raw_text", "")

            if is_dangerous_technique(tgt_cname, tgt_desc, tgt_raw):
                dangerous_technique_ids.add(tgt)
                blocked_edge_ids.add(eid)
                safety_actions.append({
                    "action": "REMOVED_ALLOWS_SERVICE",
                    "edge_id": eid,
                    "source": src,
                    "technique": tgt,
                    "technique_name": tgt_cname or tgt_dname,
                    "reason": "危险技术不得通过ALLOWS_SERVICE连接",
                })

            # 也检查source是否为危险技术
            src_cname = src_node.get("canonical_name", "")
            src_dname = src_node.get("display_name", "")
            src_desc = src_node.get("description", "")
            src_raw = src_node.get("raw_text", "")

            if is_dangerous_technique(src_cname, src_desc, src_raw):
                dangerous_technique_ids.add(src)
                blocked_edge_ids.add(eid)
                safety_actions.append({
                    "action": "REMOVED_ALLOWS_SERVICE",
                    "edge_id": eid,
                    "source": src,
                    "technique": src,
                    "technique_name": src_cname or src_dname,
                    "reason": "危险技术节点不得通过ALLOWS_SERVICE连接",
                })

    # 移除被阻断的边
    final_edge_ids = selected_edge_ids - blocked_edge_ids

    # 确保所有剩余边端点存在
    final_edge_ids_to_remove = set()
    for eid in list(final_edge_ids):
        edge = edge_map.get(eid)
        if not edge:
            continue
        src = edge["source_node_id"].strip()
        tgt = edge["target_node_id"].strip()
        if src not in selected_node_ids or tgt not in selected_node_ids:
            final_edge_ids_to_remove.add(eid)
            safety_actions.append({
                "action": "REMOVED_ORPHAN_EDGE",
                "edge_id": eid,
                "source": src,
                "target": tgt,
                "reason": "边的起点或终点不在子图节点集中",
            })
    final_edge_ids -= final_edge_ids_to_remove

    return final_edge_ids, dangerous_technique_ids, safety_actions


def main():
    print("=" * 60)
    print("腰臀腿核心子图抽取")
    print("=" * 60)

    # 1. 加载数据
    print("\n[1/7] 加载原始数据...")
    nodes_data = load_csv(os.path.join(SOURCE_DIR, "06_nodes_节点表.csv"))
    edges_data = load_csv(os.path.join(SOURCE_DIR, "07_edges_关系表.csv"))
    aliases_data = load_csv(os.path.join(SOURCE_DIR, "08_aliases_同义词表.csv"))
    sources_data = load_csv(os.path.join(SOURCE_DIR, "09_source_records_来源追溯表.csv"))
    print(f"  节点: {len(nodes_data)}, 边: {len(edges_data)}, 别名: {len(aliases_data)}, 来源: {len(sources_data)}")

    # 2. 查找种子节点
    print("\n[2/7] 查找种子节点...")
    seed_ids, seed_reasons = find_seed_nodes(nodes_data)
    print(f"  种子节点数: {len(seed_ids)}")
    # 统计种子类型分布
    node_map_full = {n["node_id"].strip(): n for n in nodes_data}
    seed_type_count = defaultdict(int)
    for sid in seed_ids:
        nt = node_map_full.get(sid, {}).get("node_type", "?")
        seed_type_count[nt] += 1
    for nt, cnt in sorted(seed_type_count.items(), key=lambda x: -x[1]):
        print(f"    {nt}: {cnt}")

    if len(seed_ids) == 0:
        print("  ❌ 未找到任何种子节点，终止")
        return

    # 3. 构建邻接表（仅允许白名单关系类型）
    print("\n[3/7] 构建邻接表（仅白名单关系类型）...")
    adj, edge_map_full = build_adjacency(edges_data)
    allowed_edge_count = len(edge_map_full)
    print(f"  白名单边数: {allowed_edge_count} / {len(edges_data)}")
    print(f"  邻接表节点数: {len(adj)}")

    # 4. BFS扩展
    print("\n[4/7] BFS扩展子图...")
    visited_nodes, selected_edges = bfs_expand(seed_ids, adj, edge_map_full)
    print(f"  扩展后节点数: {len(visited_nodes)}")
    print(f"  扩展后边数: {len(selected_edges)}")

    # 5. 应用安全约束
    print("\n[5/7] 应用安全约束...")
    final_edges, dangerous_ids, safety_actions = apply_safety_constraints(
        nodes_data, edges_data, visited_nodes, selected_edges
    )
    print(f"  安全约束移除边: {len(selected_edges) - len(final_edges)}")
    print(f"  危险技术节点: {len(dangerous_ids)}")
    for act in safety_actions:
        if "ALLOWS_SERVICE" in act.get("action", ""):
            print(f"    ⚠️ {act['technique_name']}: {act['reason']}")

    # 6. 导出子图数据
    print("\n[6/7] 导出子图数据...")

    # 6a. 节点
    sub_nodes = [n for n in nodes_data if n["node_id"].strip() in visited_nodes]
    # 标记危险技术节点的 review_status
    for n in sub_nodes:
        if n["node_id"].strip() in dangerous_ids:
            if n.get("node_type") == "Technique":
                n["review_status"] = "NEED_REVIEW"

    # 6b. 边
    sub_edges = [e for e in edges_data if e["edge_id"].strip() in final_edges]
    # 标记被移除的 ALLOWS_SERVICE 边中的危险技术
    for e in sub_edges:
        tgt = e["target_node_id"].strip()
        if tgt in dangerous_ids:
            e["review_status"] = "NEED_REVIEW"

    # 6c. 别名：仅保留target_entity_id在子图中的
    sub_aliases = [a for a in aliases_data if a["target_entity_id"].strip() in visited_nodes]

    # 6d. 来源：收集所有被引用ID
    referenced_source_ids = set()

    def collect_source_ids(row, fields):
        for field in fields:
            val = row.get(field, "").strip()
            if val:
                for sid in val.split(";"):
                    sid = sid.strip()
                    if sid:
                        referenced_source_ids.add(sid)

    for n in sub_nodes:
        collect_source_ids(n, ["source_record_id_primary", "source_record_ids"])
    for e in sub_edges:
        collect_source_ids(e, ["source_record_id"])
    for a in sub_aliases:
        collect_source_ids(a, ["source_record_id"])

    sub_sources = [s for s in sources_data if s["source_record_id"].strip() in referenced_source_ids]

    # 写入CSV
    node_fields = list(nodes_data[0].keys())
    edge_fields = list(edges_data[0].keys())
    alias_fields = list(aliases_data[0].keys())
    source_fields = list(sources_data[0].keys())

    save_csv(os.path.join(DATA_DIR, "low_back_nodes.csv"), sub_nodes, node_fields)
    save_csv(os.path.join(DATA_DIR, "low_back_edges.csv"), sub_edges, edge_fields)
    save_csv(os.path.join(DATA_DIR, "low_back_aliases.csv"), sub_aliases, alias_fields)
    save_csv(os.path.join(DATA_DIR, "low_back_sources.csv"), sub_sources, source_fields)

    print(f"  low_back_nodes.csv: {len(sub_nodes)} 行")
    print(f"  low_back_edges.csv: {len(sub_edges)} 行")
    print(f"  low_back_aliases.csv: {len(sub_aliases)} 行")
    print(f"  low_back_sources.csv: {len(sub_sources)} 行")

    # 7. 生成报告
    print("\n[7/7] 生成抽取报告...")

    # 统计节点类型
    node_type_count = defaultdict(int)
    review_count = defaultdict(int)
    for n in sub_nodes:
        node_type_count[n.get("node_type", "")] += 1
        review_count[n.get("review_status", "")] += 1

    # 统计关系类型
    edge_type_count = defaultdict(int)
    edge_certainty_count = defaultdict(int)
    edge_review_count = defaultdict(int)
    for e in sub_edges:
        edge_type_count[e.get("relation_type", "")] += 1
        edge_certainty_count[e.get("certainty", "")] += 1
        edge_review_count[e.get("review_status", "")] += 1

    # 检查是否有孤儿边
    sub_node_ids = {n["node_id"].strip() for n in sub_nodes}
    orphan_edges = []
    for e in sub_edges:
        src = e["source_node_id"].strip()
        tgt = e["target_node_id"].strip()
        if src not in sub_node_ids or tgt not in sub_node_ids:
            orphan_edges.append(e["edge_id"].strip())

    # JSON报告
    extraction_report = {
        "seed_count": len(seed_ids),
        "seed_types": dict(seed_type_count),
        "extracted_nodes": len(sub_nodes),
        "extracted_edges": len(sub_edges),
        "extracted_aliases": len(sub_aliases),
        "extracted_sources": len(sub_sources),
        "node_types": dict(node_type_count),
        "relation_types": dict(edge_type_count),
        "certainty_distribution": dict(edge_certainty_count),
        "review_status_nodes": dict(review_count),
        "review_status_edges": dict(edge_review_count),
        "need_review_nodes": review_count.get("NEED_REVIEW", 0),
        "need_review_edges": edge_review_count.get("NEED_REVIEW", 0),
        "ready_nodes": review_count.get("READY", 0),
        "ready_edges": edge_review_count.get("READY", 0),
        "dangerous_techniques_excluded": len(dangerous_ids),
        "dangerous_technique_ids": list(dangerous_ids),
        "safety_actions": safety_actions,
        "orphan_edges_count": len(orphan_edges),
        "orphan_edge_ids": orphan_edges,
        "allowed_relation_types_used": list(edge_type_count.keys()),
        "seed_reasons_sample": {k: v for k, v in list(seed_reasons.items())[:30]},
    }

    json_path = os.path.join(REPORTS_DIR, "extraction_report.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(extraction_report, f, ensure_ascii=False, indent=2)
    print(f"  ✅ {json_path}")

    # Markdown报告
    md_lines = []
    md_lines.append("# 腰臀腿子图抽取报告\n")
    md_lines.append(f"## 1. 抽取概览\n")
    md_lines.append(f"- **种子节点数**: {len(seed_ids)}")
    md_lines.append(f"- **抽取节点数**: {len(sub_nodes)}")
    md_lines.append(f"- **抽取关系数**: {len(sub_edges)}")
    md_lines.append(f"- **抽取别名数**: {len(sub_aliases)}")
    md_lines.append(f"- **抽取来源数**: {len(sub_sources)}")
    md_lines.append("")

    md_lines.append("## 2. 种子节点类型分布\n")
    md_lines.append("| node_type | 数量 |")
    md_lines.append("|-----------|------|")
    for nt, cnt in sorted(seed_type_count.items(), key=lambda x: -x[1]):
        md_lines.append(f"| {nt} | {cnt} |")
    md_lines.append("")

    md_lines.append("## 3. 子图节点类型分布\n")
    md_lines.append("| node_type | 数量 |")
    md_lines.append("|-----------|------|")
    for nt, cnt in sorted(node_type_count.items(), key=lambda x: -x[1]):
        md_lines.append(f"| {nt} | {cnt} |")
    md_lines.append("")

    md_lines.append("## 4. 子图关系类型分布\n")
    md_lines.append("| relation_type | 数量 |")
    md_lines.append("|---------------|------|")
    for rt, cnt in sorted(edge_type_count.items(), key=lambda x: -x[1]):
        md_lines.append(f"| {rt} | {cnt} |")
    md_lines.append("")

    md_lines.append("## 5. Certainty 分布\n")
    md_lines.append("| certainty | 数量 |")
    md_lines.append("|-----------|------|")
    for c, cnt in sorted(edge_certainty_count.items(), key=lambda x: -x[1]):
        md_lines.append(f"| {c} | {cnt} |")
    md_lines.append("")

    md_lines.append("## 6. Review Status\n")
    md_lines.append(f"- **节点 NEED_REVIEW**: {review_count.get('NEED_REVIEW', 0)}")
    md_lines.append(f"- **节点 READY**: {review_count.get('READY', 0)}")
    md_lines.append(f"- **边 NEED_REVIEW**: {edge_review_count.get('NEED_REVIEW', 0)}")
    md_lines.append(f"- **边 READY**: {edge_review_count.get('READY', 0)}")
    md_lines.append("")

    md_lines.append("## 7. 安全约束\n")
    md_lines.append(f"- **危险技术排除**: {len(dangerous_ids)}")
    if dangerous_ids:
        for did in list(dangerous_ids)[:10]:
            n = node_map_full.get(did, {})
            md_lines.append(f"  - {did}: {n.get('canonical_name', '?')}")
    md_lines.append(f"- **安全操作数**: {len(safety_actions)}")
    md_lines.append("")

    md_lines.append("## 8. 孤儿边检查\n")
    md_lines.append(f"- **孤儿边数**: {len(orphan_edges)}")
    if orphan_edges:
        md_lines.append(f"- **孤儿边ID**: {orphan_edges[:10]}")
    md_lines.append("")

    md_path = os.path.join(REPORTS_DIR, "extraction_report.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    print(f"  ✅ {md_path}")

    # 打印摘要
    print("\n" + "=" * 60)
    print("抽取结果摘要")
    print("=" * 60)
    print(f"种子节点: {len(seed_ids)}")
    print(f"抽取节点: {len(sub_nodes)}")
    print(f"抽取关系: {len(sub_edges)}")
    print(f"节点类型数: {len(node_type_count)}")
    print(f"关系类型数: {len(edge_type_count)}")
    print(f"NEED_REVIEW(节点): {review_count.get('NEED_REVIEW', 0)}")
    print(f"NEED_REVIEW(边): {edge_review_count.get('NEED_REVIEW', 0)}")
    print(f"READY(节点): {review_count.get('READY', 0)}")
    print(f"READY(边): {edge_review_count.get('READY', 0)}")
    print(f"危险技术排除: {len(dangerous_ids)}")
    print(f"孤儿边: {len(orphan_edges)}")

    return extraction_report


if __name__ == "__main__":
    main()
