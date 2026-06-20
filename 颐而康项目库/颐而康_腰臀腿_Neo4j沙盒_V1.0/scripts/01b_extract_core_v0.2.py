#!/usr/bin/env python3
"""
腰臀腿核心子图抽取 v0.2 - 严格核心版
与 v0.1 的差异：
- 种子仅检查结构化字段（禁止 raw_text, description, attributes_json）
- 首轮种子仅 6 种 node_type
- DiseaseDirection 严控（canonical_key 白名单 + name + LOCATED_AT + symptom 关联）
- RedFlagEvidence 规则驱动（安全场景白名单）
- 阻止公共枢纽反向扩展
- 所有节点/边携带 included_reason
"""

import csv
import json
import os
import re
from collections import Counter, defaultdict, deque

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = os.path.join(PROJECT_ROOT, "source")
DATA_DIR = os.path.join(PROJECT_ROOT, "data", "core_v0.2")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

# ============================================================
# 白名单配置
# ============================================================

# 腰臀腿 canonical_key 白名单（仅这些 DD 可以通过 ck 进入）
BACK_CANONICAL_KEYS = {
    "low_back_pain", "low_back_pain_cluster",
    "lumbosacral_pain", "lumbosacral_pain_cluster",
    "sciatica", "sciatica_leg_pain", "sciatica_leg_pain_cluster",
    "low_back_leg_numbness", "low_back_leg_numbness_cluster",
    "lumbogluteal_pain", "lumbogluteal_pain_cluster",
    "lumbar", "lumbar_spine", "lumbar_disc",
    "pelvis_lower_limb",
}

# 腰臀腿区域关键词（用于 body_region 和 name 匹配）
BACK_REGION_KEYWORDS = [
    "腰背", "腰骶", "腰臀", "骶髂", "臀",
    "下肢", "膝腿", "腰椎",
]

# 名称关键词（canonical_name / display_name 中匹配）
BACK_NAME_KEYWORDS = [
    "腰", "腰椎", "腰骶", "腰臀", "骶髂",
    "坐骨神经", "梨状肌", "臀大肌", "臀中肌", "髂腰肌", "竖脊肌",
    "low_back", "lumbar", "lumbosacral", "sciatic", "sciatica",
    "piriformis", "gluteus", "sacroiliac",
    "下肢麻木", "下肢无力", "腿麻", "腿痛",
]

# 腰臀腿症状关键词（Symptom 类型）
BACK_SYMPTOM_KEYWORDS = [
    "腰痛", "腰背", "腰骶", "腰臀", "臀", "骶髂",
    "坐骨神经", "腿麻", "腿痛", "下肢麻木", "下肢无力",
    "走路不稳", "大小便", "夜间痛", "进行性无力",
    "low_back", "lumbar", "sciatic",
]

# 核心安全场景关键词（RedFlagEvidence 准入条件）- 严格版
# 仅匹配 canonical_name / display_name
BACK_SAFETY_SCENARIOS = [
    "大小便异常", "大小便失禁", "尿潴留", "大便失禁",
    "会阴", "鞍区", "马鞍区", "鞍区感觉",
    "马尾", "马尾神经", "cauda equina",
    "进行性无力", "进行性肌力下降", "progressive weakness",
    "步态不稳", "行走不稳", "走路不稳", "gait",
    "跌倒", "跌倒后", "外伤后剧痛",
    "夜间痛醒", "夜间加重", "痛醒",
    "发热伴", "感染迹象", "明显感染",
    "肿瘤史", "癌症史", "恶性肿瘤",
    "麻木无力加重", "新发麻木",
    "脊髓", "脊髓压迫", "spinal cord",
    "不能负重", "不能行走",
]

# 首轮种子允许的 node_type
SEED_ALLOWED_TYPES = {
    "Symptom",
    "BodyRegion",
    "AnatomicalStructure",
    "DiseaseDirection",
    "CustomerExpression",
    "AliasTerm",
}

# 允许的关系类型白名单（仅核心版用到的）
ALLOWED_RELATIONS = {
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
    "HAS_RED_FLAG_EVIDENCE",
    "HAS_DIAGNOSTIC_CRITERION",
    "HAS_DIFFERENTIAL_POINT",
    "HAS_CONTRAINDICATION",
    "HAS_DEFAULT_POLICY",
}

# 危险技术黑名单
DANGEROUS_TECHNIQUES_KW = [
    "针刺", "干针", "小针刀", "穴位注射", "放血",
    "正骨强扳", "强牵引", "骨折复位", "脱位整复", "药物处方",
]

# 公共枢纽服务（阻止反向扩展）
HUB_SERVICE_IDS = set()  # 运行时填充

# 腰臀腿 Service 白名单
BACK_SERVICE_WHITELIST_KW = [
    "推拿", "按摩", "拉伸", "松解", "热敷", "红外",
    "tuina", "massage", "stretch", "relaxation",
    "软组织", "soft_tissue", "gentle",
]

# ============================================================
# 数据加载
# ============================================================

def load_csv(filepath):
    with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
        return [row for row in csv.DictReader(f)]


def save_csv(filepath, rows, fieldnames):
    with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# 辅助函数
# ============================================================

def kw_in_text(text, keywords):
    """检查文本是否包含任一关键词（严格子串匹配）"""
    if not text:
        return False
    text_lower = text.lower()
    for kw in keywords:
        if kw.lower() in text_lower:
            return True
    return False


def is_dangerous_technique(name, desc, raw_text):
    combined = f"{name or ''} {desc or ''} {raw_text or ''}"
    for dt in DANGEROUS_TECHNIQUES_KW:
        if dt in combined:
            return True
    return False


def extract_single_ckey(ckey_str):
    """将分号分隔的 canonical_key 拆分为单个 key 集合"""
    if not ckey_str:
        return set()
    return {k.strip().lower() for k in ckey_str.split(";") if k.strip()}


def any_ckey_in_back(ckey_str):
    """检查任一 canonical_key 在腰臀腿白名单中"""
    keys = extract_single_ckey(ckey_str)
    return bool(keys & BACK_CANONICAL_KEYS)


# ============================================================
# Phase 1: 种子节点发现（仅结构化字段）
# ============================================================

def find_seed_nodes(nodes_data):
    """
    仅检查结构化字段：
    - node_type（限制 SEED_ALLOWED_TYPES）
    - canonical_name + display_name
    - canonical_key
    - disease_key
    - body_region
    禁止：raw_text, description, attributes_json
    """
    seeds = {}  # node_id -> included_reason

    for node in nodes_data:
        nid = node["node_id"].strip()
        nt = node.get("node_type", "").strip()
        cname = node.get("canonical_name", "").strip()
        dname = node.get("display_name", "").strip()
        ckey = node.get("canonical_key", "").strip()
        dkey = node.get("disease_key", "").strip()
        br = node.get("body_region", "").strip()

        if nt not in SEED_ALLOWED_TYPES:
            continue

        reason = None

        # 1. canonical_key 精确匹配
        if nt == "DiseaseDirection" and ckey and any_ckey_in_back(ckey):
            reason = "seed:canonical_key_whitelist"

        # 2. body_region 匹配
        elif br and kw_in_text(br, BACK_REGION_KEYWORDS):
            reason = f"seed:body_region_contains"

        # 3. canonical_name 或 display_name 匹配
        elif kw_in_text(cname, BACK_NAME_KEYWORDS) or kw_in_text(dname, BACK_NAME_KEYWORDS):
            reason = "seed:canonical_or_display_name_match"

        # 4. Symptom 额外语义匹配
        elif nt == "Symptom" and (kw_in_text(cname, BACK_SYMPTOM_KEYWORDS) or
                                   kw_in_text(dname, BACK_SYMPTOM_KEYWORDS)):
            reason = "seed:symptom_keyword_match"

        # 5. disease_key 匹配
        elif nt == "DiseaseDirection" and dkey and kw_in_text(dkey, BACK_NAME_KEYWORDS):
            reason = "seed:disease_key_match"

        # 6. CustomerExpression 含腰臀腿
        elif nt == "CustomerExpression" and (kw_in_text(cname, BACK_NAME_KEYWORDS) or
                                               kw_in_text(dname, BACK_NAME_KEYWORDS)):
            reason = "seed:customer_expression_match"

        # 7. AliasTerm（alias 表格中的目标实体作为别名节点）
        elif nt == "AliasTerm" and (kw_in_text(cname, BACK_NAME_KEYWORDS) or
                                     kw_in_text(dname, BACK_NAME_KEYWORDS)):
            reason = "seed:alias_term_match"

        if reason:
            seeds[nid] = reason

    return seeds


# ============================================================
# Phase 2: DiseaseDirection 严格过滤
# ============================================================

def filter_disease_directions(nodes_data, seeds, node_map_full, edges_by_src, edges_by_tgt):
    """
    DiseaseDirection 必须满足至少一个：
    1. canonical_key 属于腰臀腿白名单
    2. name 含腰/腰椎/腰骶/骶髂/坐骨神经/腰臀
    3. LOCATED_AT 腰背/腰骶/腰臀/臀/下肢
    4. 与已选 Symptom 存在 PRESENTS_WITH / SUPPORTED_BY 直接关系
    """
    # 获取已选 Symptom
    selected_symptoms = set()
    for nid, reason in seeds.items():
        node = node_map_full.get(nid, {})
        if node.get("node_type") == "Symptom":
            selected_symptoms.add(nid)

    dd_approved = {}
    dd_rejected = []

    for nid, reason in seeds.items():
        node = node_map_full.get(nid, {})
        nt = node.get("node_type", "")
        if nt != "DiseaseDirection":
            dd_approved[nid] = reason
            continue

        cname = node.get("canonical_name", "")
        dname = node.get("display_name", "")
        ckey = node.get("canonical_key", "")
        br = node.get("body_region", "")

        keep = False
        new_reason = None

        # 条件 1: canonical_key 白名单
        if any_ckey_in_back(ckey):
            keep = True
            new_reason = "dd:canonical_key_whitelist"

        # 条件 2: 名称含腰臀腿
        elif kw_in_text(cname, BACK_NAME_KEYWORDS) or kw_in_text(dname, BACK_NAME_KEYWORDS):
            keep = True
            new_reason = "dd:name_contains_back_keyword"

        # 条件 3: LOCATED_AT 腰臀区域
        elif br and kw_in_text(br, BACK_REGION_KEYWORDS):
            keep = True
            new_reason = f"dd:located_at_back_region"

        # 条件 4: 与已选 Symptom 存在 PRESENTS_WITH / SUPPORTED_BY
        else:
            # 检查入边（Symptom → DD via PRESENTS_WITH / SUPPORTED_BY）
            for (src, rel_type) in edges_by_tgt.get(nid, []):
                if src in selected_symptoms and rel_type in ("PRESENTS_WITH", "SUPPORTED_BY"):
                    keep = True
                    new_reason = f"dd:linked_to_symptom_via_{rel_type}"
                    break

        if keep:
            dd_approved[nid] = new_reason or reason
        else:
            dd_rejected.append((nid, cname[:60], ckey[:40], br[:30]))

    # 检查 DD 数量是否在 10~40 范围
    dd_count = sum(1 for nid, r in dd_approved.items()
                   if node_map_full.get(nid, {}).get("node_type") == "DiseaseDirection")
    if dd_count > 40:
        # 需要进一步收紧：仅保留名称直接含腰臀腿关键词的
        excess = []
        for nid in list(dd_approved.keys()):
            node = node_map_full.get(nid, {})
            if node.get("node_type") != "DiseaseDirection":
                continue
            cname = node.get("canonical_name", "")
            if not kw_in_text(cname, BACK_NAME_KEYWORDS):
                excess.append(nid)
        # 保留在 40 以内
        to_remove = excess[:(dd_count - 40)] if len(excess) > (dd_count - 40) else excess
        for nid in to_remove:
            dd_rejected.append((nid,
                (node_map_full.get(nid, {}).get("canonical_name", ""))[:60], "", ""))
            del dd_approved[nid]

    return dd_approved, dd_rejected


# ============================================================
# Phase 3: 受控关系扩展
# ============================================================

def build_adjacency(edges_data):
    """构建出边、入边索引"""
    out_edges = defaultdict(list)  # src -> [(tgt, edge_dict)]
    in_edges = defaultdict(list)   # tgt -> [(src, edge_dict)]
    edge_map = {}

    for edge in edges_data:
        rt = edge["relation_type"].strip()
        if rt not in ALLOWED_RELATIONS:
            continue
        src = edge["source_node_id"].strip()
        tgt = edge["target_node_id"].strip()
        eid = edge["edge_id"].strip()

        edge_map[eid] = edge
        out_edges[src].append((tgt, eid, edge))
        in_edges[tgt].append((src, eid, edge))

    return out_edges, in_edges, edge_map


def expand_medical_1hop(selected_nodes, selected_edges, node_reasons, edge_reasons,
                         out_edges, in_edges, edge_map, node_map_full):
    """医学关系扩展 1 跳（含 DD→RFE via HAS_RED_FLAG_EVIDENCE，但不在此阶段过滤 RFE）"""
    medical_rels = {"NORMALIZES_TO", "LOCATED_AT", "MAY_INVOLVE",
                    "PRESENTS_WITH", "SUPPORTED_BY", "BINDS_IMAGE",
                    "HAS_PROGNOSIS", "UPGRADES_TO", "TARGETS_FIELD",
                    "APPLIES_TO", "REQUIRES_FOLLOWUP", "EVALUATES",
                    "HAS_RED_FLAG_EVIDENCE"}

    new_nodes = set()
    new_edges = set()

    for nid in list(selected_nodes):
        # 出边
        for (tgt, eid, edge) in out_edges.get(nid, []):
            rt = edge["relation_type"].strip()
            if rt in medical_rels and eid not in selected_edges:
                new_edges.add(eid)
                edge_reasons[eid] = f"expand:medical_1hop_out:{rt}"
                if tgt not in selected_nodes and tgt not in new_nodes:
                    new_nodes.add(tgt)
                    node_reasons[tgt] = f"expand:medical_1hop_target:{rt}"
        # 入边（反向扩展 - NORMALIZES_TO）
        for (src, eid, edge) in in_edges.get(nid, []):
            rt = edge["relation_type"].strip()
            if rt == "NORMALIZES_TO" and eid not in selected_edges:
                new_edges.add(eid)
                edge_reasons[eid] = f"expand:medical_1hop_in:{rt}"
                if src not in selected_nodes and src not in new_nodes:
                    new_nodes.add(src)
                    node_reasons[src] = f"expand:medical_1hop_source:{rt}"

    return new_nodes, new_edges


def identify_hub_services(edges_data):
    """识别并标记公共枢纽服务（连接到 100+ DiseaseDirection 的 Service）"""
    service_dd_count = Counter()
    for edge in edges_data:
        if edge["relation_type"].strip() == "ALLOWS_SERVICE":
            service_dd_count[edge["target_node_id"].strip()] += 1
    hubs = {sid for sid, cnt in service_dd_count.items() if cnt >= 100}
    return hubs


def expand_redflag_chain(selected_nodes, selected_edges, node_reasons, edge_reasons,
                          out_edges, in_edges, edge_map, node_map_full):
    """
    红旗链规则驱动扩展。两条独立路径：

    路径A：DD → HAS_RED_FLAG_EVIDENCE → RFE（已通过 medical_1hop 引入）
        对 RFE 按安全场景关键词过滤（仅 canonical_name + display_name，不放 raw_text）

    路径B：低背相关 TriageRule（名称含 RF_LOW_BACK / RF_LUMBAR 等）
        → INDICATES_RED_FLAG → RFE（标记 required_low_back_safety_rule）
        → LEADS_TO_STORE_ROUTE → StoreRoute
        → LEADS_TO_MEDICAL_ROUTE → MedicalRoute
        → EVALUATES → AssessmentField

    路径C：Symptom → TRIGGERS_SUSPECT → SuspicionRule
    """

    # ===== 路径A：过滤已引入的 RFE =====
    all_rfe = {nid for nid in selected_nodes
               if node_map_full.get(nid, {}).get("node_type") == "RedFlagEvidence"}

    passed_rfe = set()
    rejected_rfe_ids = []
    for rfe in all_rfe:
        rfe_node = node_map_full.get(rfe, {})
        cname = rfe_node.get("canonical_name", "")
        dname = rfe_node.get("display_name", "")
        # 仅匹配 structured fields，不放 raw_text！
        desc = rfe_node.get("description", "")

        if kw_in_text(cname, BACK_SAFETY_SCENARIOS) or \
           kw_in_text(dname, BACK_SAFETY_SCENARIOS) or \
           kw_in_text(desc, BACK_SAFETY_SCENARIOS):
            passed_rfe.add(rfe)
            node_reasons[rfe] = "redflag:safety_scenario_match"
        # 额外安全：检查 canonical_name 是否有腰背相关
        elif kw_in_text(cname, ["腰", "低背", "low_back", "lumbar", "spinal",
                                  "spine", "cord", "neuro", "saddle", "cauda"]):
            passed_rfe.add(rfe)
            node_reasons[rfe] = "redflag:low_back_rfe_name"
        else:
            rejected_rfe_ids.append((rfe, cname[:60]))

    # 计算需要移除的 RFE
    rfe_to_remove = all_rfe - passed_rfe

    # 如果路径A的 RFE 超过 53（为路径B留空间），优先级排序并截断
    if len(passed_rfe) > 53:
        priority_keywords = [
            "大小便", "鞍区", "马尾", "cauda",
            "进行性无力", "progressive", "步态", "gait",
            "脊髓", "spinal cord",
            "肿瘤", "cancer",
            "夜间痛醒", "痛醒",
        ]
        scored = []
        for rfe in passed_rfe:
            rfe_node = node_map_full.get(rfe, {})
            cname = rfe_node.get("canonical_name", "")
            score = 0
            for i, pk in enumerate(priority_keywords):
                if pk in cname:
                    score = len(priority_keywords) - i  # 高优先级→高分
                    break
            scored.append((score, rfe))

        scored.sort(key=lambda x: -x[0])
        keep = {rfe for _, rfe in scored[:53]}
        rfe_to_remove |= (passed_rfe - keep)

    edges_to_remove = set()
    for eid in list(selected_edges):
        edge = edge_map.get(eid, {})
        if edge.get("relation_type") == "HAS_RED_FLAG_EVIDENCE":
            tgt = edge.get("target_node_id", "")
            if tgt in rfe_to_remove:
                edges_to_remove.add(eid)

    selected_nodes -= rfe_to_remove
    selected_edges -= edges_to_remove
    for nid in rfe_to_remove:
        node_reasons.pop(nid, None)
    for eid in edges_to_remove:
        edge_reasons.pop(eid, None)

    new_nodes = set()
    new_edges = set()

    # ===== 路径B：低背 TriageRule → expand =====
    # 在所有 TriageRule 中查找低背相关
    back_triage_rules = set()
    for nid, node in node_map_full.items():
        if node.get("node_type") != "TriageRule":
            continue
        cname = node.get("canonical_name", "")
        if kw_in_text(cname, ["RF_LOW_BACK", "RF_LUMBAR", "low_back", "lumbar",
                               "腰椎", "腰背", "腰臀", "腰骶", "骶髂"]):
            back_triage_rules.add(nid)

    tri_rules_added = set()
    for tr in back_triage_rules:
        if tr not in selected_nodes:
            new_nodes.add(tr)
            node_reasons[tr] = "expand:redflag:triage_rule:required_low_back_safety_rule"
            tri_rules_added.add(tr)

        # TR → INDICATES_RED_FLAG → RFE（不在此处过滤，标记为安全规则）
        for (tgt, eid, edge) in out_edges.get(tr, []):
            rt = edge["relation_type"].strip()
            if rt == "INDICATES_RED_FLAG":
                if eid not in selected_edges and eid not in new_edges:
                    new_edges.add(eid)
                    edge_reasons[eid] = "expand:redflag:indicates_red_flag:required_safety_rule"
                    if tgt not in selected_nodes and tgt not in new_nodes:
                        new_nodes.add(tgt)
                        node_reasons[tgt] = "expand:redflag:rfe:required_low_back_safety_rule"

            elif rt == "EVALUATES":
                if eid not in selected_edges and eid not in new_edges:
                    new_edges.add(eid)
                    edge_reasons[eid] = "expand:redflag:evaluates"
                    if tgt not in selected_nodes and tgt not in new_nodes:
                        new_nodes.add(tgt)
                        node_reasons[tgt] = "expand:redflag:assessment_field"

    # 从 TR 连接的 RFE 出发 → StoreRoute / MedicalRoute
    tr_connected_rfes = set()
    for tr in back_triage_rules | tri_rules_added:
        for (tgt, eid, edge) in out_edges.get(tr, []):
            if edge["relation_type"].strip() == "INDICATES_RED_FLAG":
                tr_connected_rfes.add(tgt)

    for rfe in tr_connected_rfes | passed_rfe:
        for (tgt, eid, edge) in out_edges.get(rfe, []):
            rt = edge["relation_type"].strip()
            if rt in ("LEADS_TO_STORE_ROUTE", "LEADS_TO_MEDICAL_ROUTE"):
                if eid not in selected_edges and eid not in new_edges:
                    new_edges.add(eid)
                    edge_reasons[eid] = f"expand:redflag:{rt.lower()}:required_safety_rule"
                    if tgt not in selected_nodes and tgt not in new_nodes:
                        new_nodes.add(tgt)
                        node_reasons[tgt] = f"expand:redflag:route:{rt}:required_safety_rule"

    # ===== 路径C：Symptom → TRIGGERS_SUSPECT → SuspicionRule =====
    sym_nodes = {nid for nid in (selected_nodes | new_nodes)
                 if node_map_full.get(nid, {}).get("node_type") == "Symptom"}
    for sym in sym_nodes:
        for (tgt, eid, edge) in out_edges.get(sym, []):
            rt = edge["relation_type"].strip()
            if rt == "TRIGGERS_SUSPECT":
                if eid not in selected_edges and eid not in new_edges:
                    new_edges.add(eid)
                    edge_reasons[eid] = "expand:redflag:triggers_suspect"
                    if tgt not in selected_nodes and tgt not in new_nodes:
                        new_nodes.add(tgt)
                        node_reasons[tgt] = "expand:redflag:suspicion_rule"

    # 更新
    selected_nodes |= new_nodes
    selected_edges |= new_edges

    rfe_final = sum(1 for nid in selected_nodes
                    if node_map_full.get(nid, {}).get("node_type") == "RedFlagEvidence")
    rfe_rejected_count = len(rejected_rfe_ids)

    return new_nodes, new_edges, rfe_final, rfe_rejected_count, rejected_rfe_ids[:20]


def expand_store_service_chain(selected_nodes, selected_edges, node_reasons, edge_reasons,
                                out_edges, in_edges, edge_map, node_map_full, hub_services):
    """
    门店服务链：
    实际图拓扑：DD → ALLOWS_SERVICE → Service（直连）
    阻断：公共枢纽服务（连接≥100 DD）
    白名单过滤：服务名含推拿/按摩/拉伸/松解/热敷/红外等
    Service → USES_TECHNIQUE → Technique（1跳）
    """
    new_nodes = set()
    new_edges = set()

    dd_nodes = {nid for nid in selected_nodes
                if node_map_full.get(nid, {}).get("node_type") == "DiseaseDirection"}

    for dd in dd_nodes:
        for (tgt, eid, edge) in out_edges.get(dd, []):
            rt = edge["relation_type"].strip()
            if rt != "ALLOWS_SERVICE":
                continue

            # 阻断公共枢纽
            if tgt in hub_services:
                continue

            tgt_node = node_map_full.get(tgt, {})
            tgt_cname = tgt_node.get("canonical_name", "")
            tgt_dname = tgt_node.get("display_name", "")
            tgt_raw = tgt_node.get("raw_text", "")

            # 危险技术检查
            if is_dangerous_technique(tgt_cname, tgt_dname, tgt_raw):
                continue

            # 服务白名单
            if not kw_in_text(tgt_cname, BACK_SERVICE_WHITELIST_KW) and \
               not kw_in_text(tgt_dname, BACK_SERVICE_WHITELIST_KW):
                continue

            if eid not in selected_edges and eid not in new_edges:
                new_edges.add(eid)
                edge_reasons[eid] = "expand:service:allows_service"
                if tgt not in selected_nodes and tgt not in new_nodes:
                    new_nodes.add(tgt)
                    node_reasons[tgt] = "expand:service:service_target"

    # USES_TECHNIQUE
    for svc in list(new_nodes) + [n for n in selected_nodes
                                   if node_map_full.get(n, {}).get("node_type") == "Service"]:
        for (tgt, eid, edge) in out_edges.get(svc, []):
            rt = edge["relation_type"].strip()
            if rt == "USES_TECHNIQUE":
                if eid not in selected_edges and eid not in new_edges:
                    new_edges.add(eid)
                    edge_reasons[eid] = "expand:service:uses_technique"
                    if tgt not in selected_nodes and tgt not in new_nodes:
                        new_nodes.add(tgt)
                        node_reasons[tgt] = "expand:service:technique_target"

    return new_nodes, new_edges


def expand_muscle_chain(selected_nodes, selected_edges, node_reasons, edge_reasons,
                         out_edges, in_edges, edge_map, node_map_full):
    """肌肉—手法链：Symptom/DD → MAY_INVOLVE → AnatomicalStructure/Muscle"""
    new_nodes = set()
    new_edges = set()

    # 从已选 Symptom/DD 出发：MAY_INVOLVE → Muscle/AnatomicalStructure
    for nid in list(selected_nodes):
        nt = node_map_full.get(nid, {}).get("node_type", "")
        for (tgt, eid, edge) in out_edges.get(nid, []):
            rt = edge["relation_type"].strip()
            if rt == "MAY_INVOLVE":
                tgt_nt = node_map_full.get(tgt, {}).get("node_type", "")
                if tgt_nt in ("Muscle", "AnatomicalStructure"):
                    if eid not in selected_edges and eid not in new_edges:
                        new_edges.add(eid)
                        edge_reasons[eid] = "expand:muscle:may_involve"
                        if tgt not in selected_nodes and tgt not in new_nodes:
                            new_nodes.add(tgt)
                            node_reasons[tgt] = f"expand:muscle:may_involve_target:{tgt_nt}"

    return new_nodes, new_edges


def expand_contraindication_chain(selected_nodes, selected_edges, node_reasons, edge_reasons,
                                   out_edges, in_edges, edge_map, node_map_full):
    """禁忌链：Contraindication 相关路径"""
    new_nodes = set()
    new_edges = set()

    # 查找已选的 Contraindication
    contraindications = {nid for nid in selected_nodes
                         if node_map_full.get(nid, {}).get("node_type") == "Contraindication"}

    for ci in contraindications:
        for (tgt, eid, edge) in out_edges.get(ci, []):
            rt = edge["relation_type"].strip()
            if eid not in selected_edges and eid not in new_edges:
                new_edges.add(eid)
                edge_reasons[eid] = f"expand:contraindication:{rt.lower()}"
                if tgt not in selected_nodes and tgt not in new_nodes:
                    new_nodes.add(tgt)
                    node_reasons[tgt] = f"expand:contraindication:target:{rt}"

    return new_nodes, new_edges


# ============================================================
# Phase 4: 收集来源、别名
# ============================================================

def collect_sources_and_aliases(final_nodes, final_edges, node_map_full,
                                  aliases_data, sources_data):
    """延迟收集：仅保留被最终引用记录"""
    final_node_ids = {n["node_id"].strip() for n in final_nodes}
    final_edge_ids = {e["edge_id"].strip() for e in final_edges}

    # 收集 source_record_ids
    ref_src_ids = set()

    for n in final_nodes:
        for f in ["source_record_id_primary", "source_record_ids"]:
            val = (n.get(f, "") or "").strip()
            if val:
                for sid in val.split(";"):
                    sid = sid.strip()
                    if sid:
                        ref_src_ids.add(sid)

    for e in final_edges:
        val = (e.get("source_record_id", "") or "").strip()
        if val:
            for sid in val.split(";"):
                sid = sid.strip()
                if sid:
                    ref_src_ids.add(sid)

    # 别名：仅归一到最终 DD/Symptom/AnatomicalStructure
    keep_types = {"DiseaseDirection", "Symptom", "AnatomicalStructure"}
    sub_aliases = []
    for a in aliases_data:
        tgt = a["target_entity_id"].strip()
        tgt_node = node_map_full.get(tgt, {})
        if tgt_node.get("node_type") in keep_types and tgt in final_node_ids:
            sub_aliases.append(a)
            # 收集来源
            val = (a.get("source_record_id", "") or "").strip()
            if val:
                ref_src_ids.add(val)

    sub_sources = [s for s in sources_data if s["source_record_id"].strip() in ref_src_ids]

    return sub_aliases, sub_sources


# ============================================================
# 报告生成
# ============================================================

def generate_report(phase_stats, final_nodes, final_edges, sub_aliases, sub_sources,
                     node_reasons, edge_reasons, node_map_full, hub_services,
                     dd_approved, dd_rejected, dangerous_ids):
    """生成详细抽取报告"""

    # 统计
    node_type_count = Counter()
    review_node_count = Counter()
    for n in final_nodes:
        node_type_count[n.get("node_type", "")] += 1
        review_node_count[n.get("review_status", "")] += 1

    edge_type_count = Counter()
    edge_certainty_count = Counter()
    edge_review_count = Counter()
    for e in final_edges:
        edge_type_count[e.get("relation_type", "")] += 1
        edge_certainty_count[e.get("certainty", "")] += 1
        edge_review_count[e.get("review_status", "")] += 1

    final_node_ids = {n["node_id"] for n in final_nodes}

    # 核心节点类型单独统计
    focus_types = ["Symptom", "AnatomicalStructure", "Technique", "Service",
                   "Contraindication", "DiseaseDirection", "RedFlagEvidence",
                   "SuspicionRule", "TriageRule", "StoreRoute", "MedicalRoute"]
    focus_node_stats = {ft: node_type_count.get(ft, 0) for ft in focus_types}

    # 核心关系类型单独统计
    focus_rels = ["MAY_INVOLVE", "USES_TECHNIQUE", "TARGETS_STRUCTURE",
                  "BLOCKS_SERVICE", "CONTRAINDICATES", "ALLOWS_SERVICE",
                  "INDICATES_RED_FLAG", "LEADS_TO_STORE_ROUTE", "LEADS_TO_MEDICAL_ROUTE"]
    focus_rel_stats = {fr: edge_type_count.get(fr, 0) for fr in focus_rels}

    # 计算度数，找枢纽
    degree = Counter()
    for e in final_edges:
        degree[e["source_node_id"]] += 1
        degree[e["target_node_id"]] += 1
    top_hubs = [(nid, deg, node_map_full.get(nid, {}).get("node_type", "?"),
                 node_map_full.get(nid, {}).get("canonical_name", "")[:60])
                for nid, deg in degree.most_common(20)]

    # included_reason 分布
    reason_dist = Counter(node_reasons.values())
    edge_reason_dist = Counter(edge_reasons.values())

    # JSON 报告
    report = {
        "version": "core_v0.2",
        "phase_stats": phase_stats,
        "total_nodes": len(final_nodes),
        "total_edges": len(final_edges),
        "total_aliases": len(sub_aliases),
        "total_sources": len(sub_sources),
        "node_types": dict(node_type_count),
        "focus_node_types": focus_node_stats,
        "relation_types": dict(edge_type_count),
        "focus_relation_types": focus_rel_stats,
        "certainty_distribution": dict(edge_certainty_count),
        "review_status_nodes": dict(review_node_count),
        "review_status_edges": dict(edge_review_count),
        "need_review_nodes": review_node_count.get("NEED_REVIEW", 0),
        "need_review_edges": edge_review_count.get("NEED_REVIEW", 0),
        "ready_nodes": review_node_count.get("READY", 0),
        "ready_edges": edge_review_count.get("READY", 0),
        "dangerous_techniques_excluded": len(dangerous_ids),
        "dangerous_technique_ids": list(dangerous_ids),
        "dd_approved_count": len(dd_approved),
        "dd_rejected_count": len(dd_rejected),
        "dd_rejected_samples": [{"id": d[0], "name": d[1], "ckey": d[2], "br": d[3]}
                                for d in dd_rejected[:20]],
        "hub_services_blocked": list(hub_services),
        "top_hubs": [{"id": h[0], "degree": h[1], "type": h[2], "name": h[3]} for h in top_hubs],
        "included_reason_distribution": dict(reason_dist),
        "edge_included_reason_distribution": dict(edge_reason_dist),
    }

    json_path = os.path.join(REPORTS_DIR, "core_v0.2_extraction_report.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # Markdown 报告
    md = []
    md.append("# 腰臀腿核心子图抽取报告 v0.2\n")
    md.append("## 1. 抽取概览\n")
    for phase, stats in phase_stats.items():
        md.append(f"- **{phase}**: 新增节点 {stats.get('new_nodes',0)} / 边 {stats.get('new_edges',0)} "
                  f"/ 累计节点 {stats.get('total_nodes',0)} / 累计边 {stats.get('total_edges',0)}")
    md.append("")
    md.append(f"### 最终结果\n")
    md.append(f"- **节点**: {len(final_nodes)}")
    md.append(f"- **关系**: {len(final_edges)}")
    md.append(f"- **别名**: {len(sub_aliases)}")
    md.append(f"- **来源**: {len(sub_sources)}")
    md.append("")

    md.append("## 2. 节点类型分布\n")
    md.append("| node_type | 数量 |")
    md.append("|-----------|------|")
    for nt, cnt in sorted(node_type_count.items(), key=lambda x: -x[1]):
        md.append(f"| {nt} | {cnt} |")
    md.append("")

    md.append("## 3. 关系类型分布\n")
    md.append("| relation_type | 数量 |")
    md.append("|---------------|------|")
    for rt, cnt in sorted(edge_type_count.items(), key=lambda x: -x[1]):
        md.append(f"| {rt} | {cnt} |")
    md.append("")

    md.append("## 4. 关键节点类型单独统计\n")
    md.append("| node_type | 数量 |")
    md.append("|-----------|------|")
    for nt, cnt in sorted(focus_node_stats.items(), key=lambda x: -x[1]):
        md.append(f"| {nt} | {cnt} |")
    md.append("")

    md.append("## 5. 关键关系类型单独统计\n")
    md.append("| relation_type | 数量 |")
    md.append("|---------------|------|")
    for rt, cnt in sorted(focus_rel_stats.items(), key=lambda x: -x[1]):
        md.append(f"| {rt} | {cnt} |")
    md.append("")

    md.append("## 6. Review Status\n")
    md.append(f"- NE需要复核（节点）: {review_node_count.get('NEED_REVIEW', 0)}")
    md.append(f"- 就绪（节点）: {review_node_count.get('READY', 0)}")
    md.append(f"- NE需要复核（边）: {edge_review_count.get('NEED_REVIEW', 0)}")
    md.append(f"- 就绪（边）: {edge_review_count.get('READY', 0)}")
    md.append("")

    md.append("## 7. Certainty Distribution\n")
    md.append("| certainty | 数量 |")
    md.append("|-----------|------|")
    for c, cnt in sorted(edge_certainty_count.items(), key=lambda x: -x[1]):
        md.append(f"| {c} | {cnt} |")
    md.append("")

    md.append("## 8. DiseaseDirection 过滤\n")
    md.append(f"- **通过**: {len(dd_approved)}")
    md.append(f"- **拒绝**: {len(dd_rejected)}")
    if dd_rejected:
        md.append("\n拒绝样本：\n")
        md.append("| ID | Name | canonical_key | body_region |")
        md.append("|----|------|---------------|-------------|")
        for d in dd_rejected[:15]:
            md.append(f"| {d[0]} | {d[1]} | {d[2]} | {d[3]} |")
    md.append("")

    md.append("## 9. 公共枢纽节点\n")
    md.append("| ID | 类型 | 度数 | 名称 |")
    md.append("|----|------|------|------|")
    for h in top_hubs[:15]:
        md.append(f"| {h[0]} | {h[2]} | {h[1]} | {h[3]} |")
    md.append("")

    md.append("## 10. 阻断的公共枢纽服务\n")
    for sid in hub_services:
        node = node_map_full.get(sid, {})
        md.append(f"- {sid}: {node.get('canonical_name', '?')}")
    md.append("")

    md.append("## 11. 危险技术排除\n")
    md.append(f"- **排除数量**: {len(dangerous_ids)}")
    for did in dangerous_ids:
        node = node_map_full.get(did, {})
        md.append(f"- {did}: {node.get('canonical_name', '?')}")
    md.append("")

    md.append("## 12. included_reason 分布\n")
    md.append("### 节点\n")
    md.append("| reason | count |")
    md.append("|--------|-------|")
    for r, cnt in reason_dist.most_common():
        md.append(f"| {r} | {cnt} |")
    md.append("")
    md.append("### 边\n")
    md.append("| reason | count |")
    md.append("|--------|-------|")
    for r, cnt in edge_reason_dist.most_common():
        md.append(f"| {r} | {cnt} |")
    md.append("")

    md_path = os.path.join(REPORTS_DIR, "core_v0.2_extraction_report.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    return report


# ============================================================
# 主流程
# ============================================================

def main():
    print("=" * 60)
    print("腰臀腿核心子图抽取 v0.2")
    print("=" * 60)

    # 加载数据
    print("\n[加载] 读取原始数据...")
    nodes_data = load_csv(os.path.join(SOURCE_DIR, "06_nodes_节点表.csv"))
    edges_data = load_csv(os.path.join(SOURCE_DIR, "07_edges_关系表.csv"))
    aliases_data = load_csv(os.path.join(SOURCE_DIR, "08_aliases_同义词表.csv"))
    sources_data = load_csv(os.path.join(SOURCE_DIR, "09_source_records_来源追溯表.csv"))
    print(f"  节点: {len(nodes_data)}, 边: {len(edges_data)}, 别名: {len(aliases_data)}, 来源: {len(sources_data)}")

    node_map_full = {n["node_id"].strip(): n for n in nodes_data}

    # 构建邻接表
    print("\n[准备] 构建白名单邻接表...")
    out_edges, in_edges, edge_map_full = build_adjacency(edges_data)
    edges_by_src = defaultdict(list)  # src -> [(tgt, rel_type)]
    edges_by_tgt = defaultdict(list)  # tgt -> [(src, rel_type)]
    for e in edges_data:
        rt = e["relation_type"].strip()
        if rt in ALLOWED_RELATIONS:
            edges_by_src[e["source_node_id"]].append((e["target_node_id"], rt))
            edges_by_tgt[e["target_node_id"]].append((e["source_node_id"], rt))

    allowed_edge_count = len(edge_map_full)
    print(f"  白名单边: {allowed_edge_count}/{len(edges_data)}")

    # 识别公共枢纽
    print("\n[准备] 识别公共枢纽服务...")
    hub_services = identify_hub_services(edges_data)
    print(f"  公共枢纽服务（连接≥100 DD）: {len(hub_services)}")
    for sid in hub_services:
        node = node_map_full.get(sid, {})
        print(f"    {sid}: {node.get('canonical_name', '?')[:50]}")

    # 索引追踪
    node_reasons = {}  # node_id -> included_reason
    edge_reasons = {}  # edge_id -> included_reason

    phase_stats = {}

    # ======== Phase 1: 种子节点 ========
    print("\n[Phase 1] 结构化字段种子节点发现...")
    seeds = find_seed_nodes(nodes_data)
    for nid, reason in seeds.items():
        node_reasons[nid] = reason
    print(f"  种子节点: {len(seeds)}")
    seed_type_count = Counter()
    for nid in seeds:
        seed_type_count[node_map_full.get(nid, {}).get("node_type", "?")] += 1
    for nt, cnt in seed_type_count.most_common():
        print(f"    {nt}: {cnt}")

    # ======== Phase 2: DiseaseDirection 过滤 ========
    print("\n[Phase 2] DiseaseDirection 严格过滤...")
    dd_approved, dd_rejected = filter_disease_directions(
        nodes_data, seeds, node_map_full, edges_by_src, edges_by_tgt
    )

    # 更新 seeds
    selected_nodes = set(dd_approved.keys())
    dd_rejected_set = {d[0] for d in dd_rejected}
    for nid in dd_rejected_set:
        node_reasons.pop(nid, None)

    selected_edges = set()

    dd_count = sum(1 for nid in selected_nodes
                   if node_map_full.get(nid, {}).get("node_type") == "DiseaseDirection")
    print(f"  DD 通过: {dd_count}, 拒绝: {len(dd_rejected)}")

    phase_stats["1_seed"] = {
        "new_nodes": len(selected_nodes),
        "new_edges": 0,
        "total_nodes": len(selected_nodes),
        "total_edges": 0,
    }

    # ======== Phase 3: 医学关系扩展（1跳） ========
    print("\n[Phase 3] 医学关系扩展（1跳）...")
    new_n3, new_e3 = expand_medical_1hop(
        selected_nodes, selected_edges, node_reasons, edge_reasons,
        out_edges, in_edges, edge_map_full, node_map_full
    )
    selected_nodes |= new_n3
    selected_edges |= new_e3
    print(f"  新增节点: {len(new_n3)}, 新增边: {len(new_e3)}")
    phase_stats["3_medical_1hop"] = {
        "new_nodes": len(new_n3),
        "new_edges": len(new_e3),
        "total_nodes": len(selected_nodes),
        "total_edges": len(selected_edges),
    }

    # ======== Phase 4: 红旗链扩展 ========
    print("\n[Phase 4] 红旗链规则驱动扩展...")
    new_n4, new_e4, rfe_count, rfe_rejected, rfe_rejected_samples = expand_redflag_chain(
        selected_nodes, selected_edges, node_reasons, edge_reasons,
        out_edges, in_edges, edge_map_full, node_map_full
    )
    selected_nodes |= new_n4
    selected_edges |= new_e4
    print(f"  新增节点: {len(new_n4)}, 新增边: {len(new_e4)}")
    print(f"  RFE 安全场景通过: {rfe_count}, 安全场景拒绝: {rfe_rejected}")
    if rfe_rejected_samples:
        print(f"  拒绝样本: {rfe_rejected_samples[:5]}")
    phase_stats["4_redflag_chain"] = {
        "new_nodes": len(new_n4),
        "new_edges": len(new_e4),
        "total_nodes": len(selected_nodes),
        "total_edges": len(selected_edges),
        "red_flag_evidence_passed": rfe_count,
        "red_flag_evidence_rejected": rfe_rejected,
    }

    # ======== Phase 5: 门店服务链 ========
    print("\n[Phase 5] 门店服务链...")
    new_n5, new_e5 = expand_store_service_chain(
        selected_nodes, selected_edges, node_reasons, edge_reasons,
        out_edges, in_edges, edge_map_full, node_map_full, hub_services
    )
    selected_nodes |= new_n5
    selected_edges |= new_e5
    print(f"  新增节点: {len(new_n5)}, 新增边: {len(new_e5)}")
    as_count = sum(1 for eid in selected_edges
                   if edge_map_full.get(eid, {}).get("relation_type") == "ALLOWS_SERVICE")
    print(f"  ALLOWS_SERVICE 累计: {as_count}")
    phase_stats["5_store_service"] = {
        "new_nodes": len(new_n5),
        "new_edges": len(new_e5),
        "total_nodes": len(selected_nodes),
        "total_edges": len(selected_edges),
        "allows_service_count": as_count,
    }

    # ======== Phase 6: 肌肉链 ========
    print("\n[Phase 6] 肌肉-解剖链...")
    new_n6, new_e6 = expand_muscle_chain(
        selected_nodes, selected_edges, node_reasons, edge_reasons,
        out_edges, in_edges, edge_map_full, node_map_full
    )
    selected_nodes |= new_n6
    selected_edges |= new_e6
    print(f"  新增节点: {len(new_n6)}, 新增边: {len(new_e6)}")
    phase_stats["6_muscle_chain"] = {
        "new_nodes": len(new_n6),
        "new_edges": len(new_e6),
        "total_nodes": len(selected_nodes),
        "total_edges": len(selected_edges),
    }

    # ======== Phase 7: 禁忌链 ========
    print("\n[Phase 7] 禁忌链...")
    new_n7, new_e7 = expand_contraindication_chain(
        selected_nodes, selected_edges, node_reasons, edge_reasons,
        out_edges, in_edges, edge_map_full, node_map_full
    )
    selected_nodes |= new_n7
    selected_edges |= new_e7
    print(f"  新增节点: {len(new_n7)}, 新增边: {len(new_e7)}")
    phase_stats["7_contraindication"] = {
        "new_nodes": len(new_n7),
        "new_edges": len(new_e7),
        "total_nodes": len(selected_nodes),
        "total_edges": len(selected_edges),
    }

    # ======== Phase 8: 危险技术 / 安全检查 ========
    print("\n[Phase 8] 安全约束...")
    dangerous_ids = set()
    edges_to_remove = set()

    # 检查 ALLOWS_SERVICE 连接危险技术
    for eid in list(selected_edges):
        edge = edge_map_full.get(eid, {})
        if edge.get("relation_type") == "ALLOWS_SERVICE":
            tgt = edge["target_node_id"]
            tgt_node = node_map_full.get(tgt, {})
            if is_dangerous_technique(
                tgt_node.get("canonical_name", ""),
                tgt_node.get("description", ""),
                tgt_node.get("raw_text", "")
            ):
                dangerous_ids.add(tgt)
                edges_to_remove.add(eid)

    selected_edges -= edges_to_remove
    print(f"  危险技术排除: {len(dangerous_ids)}")
    print(f"  移除 ALLOWS_SERVICE 边: {len(edges_to_remove)}")
    for did in dangerous_ids:
        node = node_map_full.get(did, {})
        print(f"    {did}: {node.get('canonical_name', '?')}")

    phase_stats["8_safety"] = {
        "dangerous_techniques_excluded": len(dangerous_ids),
        "edges_removed": len(edges_to_remove),
        "total_nodes": len(selected_nodes),
        "total_edges": len(selected_edges),
    }

    # 移除孤立节点（无边的节点）
    nodes_with_edges = set()
    for eid in selected_edges:
        edge = edge_map_full.get(eid, {})
        nodes_with_edges.add(edge.get("source_node_id", ""))
        nodes_with_edges.add(edge.get("target_node_id", ""))
    # 种子节点即使无边也保留
    isolated_removed = selected_nodes - nodes_with_edges - set(seeds.keys())
    print(f"  移除孤立节点（非种子无连接）: {len(isolated_removed)}")
    selected_nodes -= isolated_removed

    # ======== Phase 9: 收集源记录和别名 ========
    print("\n[Phase 9] 来源和别名...")
    final_nodes = [n for n in nodes_data if n["node_id"].strip() in selected_nodes]
    final_edges = [e for e in edges_data if e["edge_id"].strip() in selected_edges]

    # 为最终节点和边添加 included_reason
    for n in final_nodes:
        nid = n["node_id"].strip()
        if nid in node_reasons:
            n["included_reason"] = node_reasons[nid]
        else:
            n["included_reason"] = "unknown"

    for e in final_edges:
        eid = e["edge_id"].strip()
        if eid in edge_reasons:
            e["included_reason"] = edge_reasons[eid]
        else:
            e["included_reason"] = "unknown"

    sub_aliases, sub_sources = collect_sources_and_aliases(
        final_nodes, final_edges, node_map_full, aliases_data, sources_data
    )
    print(f"  别名: {len(sub_aliases)}, 来源: {len(sub_sources)}")

    phase_stats["9_export"] = {
        "total_nodes": len(final_nodes),
        "total_edges": len(final_edges),
        "aliases": len(sub_aliases),
        "sources": len(sub_sources),
    }

    # ======== 导出 ========
    print("\n[导出] 写入数据文件...")

    node_fields = list(nodes_data[0].keys()) + ["included_reason"]
    edge_fields = list(edges_data[0].keys()) + ["included_reason"]
    alias_fields = list(aliases_data[0].keys())
    source_fields = list(sources_data[0].keys())

    # Ensure included_reason is in final output
    for n in final_nodes:
        if "included_reason" not in n:
            n["included_reason"] = node_reasons.get(n["node_id"].strip(), "unknown")
    for e in final_edges:
        if "included_reason" not in e:
            e["included_reason"] = edge_reasons.get(e["edge_id"].strip(), "unknown")

    save_csv(os.path.join(DATA_DIR, "low_back_nodes.csv"), final_nodes, node_fields)
    save_csv(os.path.join(DATA_DIR, "low_back_edges.csv"), final_edges, edge_fields)
    save_csv(os.path.join(DATA_DIR, "low_back_aliases.csv"), sub_aliases, alias_fields)
    save_csv(os.path.join(DATA_DIR, "low_back_sources.csv"), sub_sources, source_fields)

    print(f"  {DATA_DIR}/low_back_nodes.csv: {len(final_nodes)} 行")
    print(f"  {DATA_DIR}/low_back_edges.csv: {len(final_edges)} 行")
    print(f"  {DATA_DIR}/low_back_aliases.csv: {len(sub_aliases)} 行")
    print(f"  {DATA_DIR}/low_back_sources.csv: {len(sub_sources)} 行")

    # ======== 报告 ========
    print("\n[报告] 生成抽取报告...")
    report = generate_report(
        phase_stats, final_nodes, final_edges, sub_aliases, sub_sources,
        node_reasons, edge_reasons, node_map_full, hub_services,
        dd_approved, dd_rejected, dangerous_ids
    )

    # 摘要
    print("\n" + "=" * 60)
    print("v0.2 抽取结果摘要")
    print("=" * 60)
    print(f"节点: {len(final_nodes)}")
    print(f"关系: {len(final_edges)}")
    print(f"别名: {len(sub_aliases)}")
    print(f"来源: {len(sub_sources)}")
    print(f"DiseaseDirection: {report['focus_node_types'].get('DiseaseDirection', 0)}")
    print(f"RedFlagEvidence: {report['focus_node_types'].get('RedFlagEvidence', 0)}")
    print(f"ALLOWS_SERVICE: {report['focus_relation_types'].get('ALLOWS_SERVICE', 0)}")
    print(f"NE需要复核（节点）: {report['need_review_nodes']}")
    print(f"就绪（节点）: {report['ready_nodes']}")
    print(f"NE需要复核（边）: {report['need_review_edges']}")
    print(f"就绪（边）: {report['ready_edges']}")
    print(f"危险技术排除: {report['dangerous_techniques_excluded']}")
    print(f"公共枢纽服务阻断: {len(hub_services)}")
    print(f"来源表缺失关系: BLOCKS_SERVICE=0, TARGETS_STRUCTURE=0, CONTRAINDICATES=0")

    return report


if __name__ == "__main__":
    main()
