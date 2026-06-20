"""可审计决策路径图 reasoning_graph 单元测试（10条）"""
import pytest
from app.agent.schemas import (
    ReasoningGraph, ReasoningNode, ReasoningEdge,
    NormalizedInput, ClarificationResult,
    TechnicianCard, CustomerCard,
)
from app.agent.graph_builder import build_reasoning_graph, _MAX_NODES


# ─── 工厂函数 ────────────────────────────────────────────────────────────────

def _base_kwargs(**overrides):
    """返回可直接传给 build_reasoning_graph 的最小合法参数集"""
    defaults = dict(
        text="腰痛测试",
        normalized=NormalizedInput(positive_terms=["腰痛"], negative_terms=[]),
        query_plan=[],
        tool_calls=[],
        validated={},
        technician_card=TechnicianCard(),
        customer_card=CustomerCard(),
        clarification=ClarificationResult(needed=False),
        store_routes=[],
        medical_routes=[],
        allowed_services=[],
        sources=[],
        warnings=[],
        followup_data_gap=None,
        facts={},
    )
    defaults.update(overrides)
    return defaults


# ─── Test 1: 返回类型是 ReasoningGraph ────────────────────────────────────────

def test_returns_reasoning_graph_schema():
    g = build_reasoning_graph(**_base_kwargs())
    assert isinstance(g, ReasoningGraph)


# ─── Test 2: 至少有 UserInput 节点 ─────────────────────────────────────────

def test_always_has_user_input_node():
    g = build_reasoning_graph(**_base_kwargs(text="腰酸腿痛"))
    types = [n.type for n in g.nodes]
    assert "UserInput" in types


# ─── Test 3: UserInput 标签截断到 ≤41 字符（40+…） ──────────────────────────

def test_user_input_label_truncated():
    long = "这是一段超过四十个汉字的腰腿描述文本，用于测试节点标签截断逻辑是否正确工作"
    g = build_reasoning_graph(**_base_kwargs(text=long))
    inp = next(n for n in g.nodes if n.type == "UserInput")
    assert len(inp.label) <= 41  # 40 chars + "…"


# ─── Test 4: 节点数量不超过 60 ───────────────────────────────────────────────

def test_node_count_limit():
    """注入全部类别数据（理论最大 ~62 节点），确保截断到 ≤60，truncated=True"""
    # GraphBuilder 对每类节点有 per-category 上限：
    #   症状×6, 体区×4, 结构×6, 疾病方向×4,
    #   追问规则×4, 分流规则×4, 红旗×3,
    #   门店路由×4, 医疗路由×3, 服务×6, 来源×3 + 1 DataGap + 1 问题
    # 加上 8 正向词 + 4 否定词 + 1 UserInput = ~62 > 60 → 触发截断
    validated = {
        "symptoms": [{"display_name": f"症状{i}", "certainty": "candidate",
                      "review_status": "NEED_REVIEW", "source_record_id_primary": ""}
                     for i in range(10)],
        "body_regions": [{"display_name": f"体区{i}", "review_status": "READY"}
                         for i in range(8)],
        "possible_structures": [{"display_name": f"结构{i}", "certainty": "candidate",
                                  "review_status": "NEED_REVIEW", "source_record_id_primary": ""}
                                 for i in range(10)],
        "disease_directions": [{"display_name": f"方向{i}", "certainty": "candidate",
                                 "review_status": "NEED_REVIEW"} for i in range(8)],
        "suspicion_rules": [{"display_name": f"追问规则{i}", "review_status": "NEED_REVIEW",
                              "node_id": f"sr-{i}", "included_reason": ""} for i in range(8)],
        "triage_rules": [{"display_name": f"分流规则{i}", "review_status": "READY",
                           "node_id": f"tr-{i}"} for i in range(8)],
        "confirmed_red_flag_rules": [{"display_name": f"红旗规则{i}", "node_id": f"rf-{i}"}
                                     for i in range(6)],
    }
    g = build_reasoning_graph(**_base_kwargs(
        normalized=NormalizedInput(
            positive_terms=[f"词{i}" for i in range(10)],
            negative_terms=[f"否定{i}" for i in range(6)],
        ),
        validated=validated,
        store_routes=[f"路由{i}" for i in range(8)],
        medical_routes=[f"医路由{i}" for i in range(6)],
        allowed_services=[f"服务{i}" for i in range(10)],
        sources=[f"来源{i}" for i in range(6)],
        followup_data_gap={"status": "data_gap", "message": "缺口", "fabricated": False},
        clarification=ClarificationResult(needed=True, question="请问有无大小便异常？"),
    ))
    assert g.node_count <= _MAX_NODES, f"节点数 {g.node_count} 超过限制 {_MAX_NODES}"
    assert len(g.nodes) <= _MAX_NODES
    assert g.truncated is True, "应触发截断但 truncated=False"


# ─── Test 5: 截断时边的端点都在节点集合内 ────────────────────────────────────

def test_edges_only_reference_existing_nodes_after_truncation():
    """截断后，所有边的 source/target 都必须存在于保留节点中"""
    validated = {
        "symptoms": [{"display_name": f"症状{i}", "certainty": "candidate",
                      "review_status": "NEED_REVIEW", "source_record_id_primary": ""}
                     for i in range(20)],
        "possible_structures": [{"display_name": f"结构{i}", "certainty": "candidate",
                                  "review_status": "NEED_REVIEW", "source_record_id_primary": ""}
                                 for i in range(20)],
    }
    g = build_reasoning_graph(**_base_kwargs(
        normalized=NormalizedInput(positive_terms=[f"词{i}" for i in range(10)]),
        validated=validated,
        store_routes=[f"路由{i}" for i in range(10)],
    ))
    node_ids = {n.id for n in g.nodes}
    for e in g.edges:
        assert e.source in node_ids, f"孤立边 source={e.source}"
        assert e.target in node_ids, f"孤立边 target={e.target}"


# ─── Test 6: candidate 证据强度标记正确 ─────────────────────────────────────

def test_candidate_certainty_propagated():
    """候选结构节点的 certainty 应为 candidate"""
    validated = {
        "possible_structures": [{"display_name": "腰大肌", "certainty": "candidate",
                                  "review_status": "NEED_REVIEW", "source_record_id_primary": ""}],
    }
    g = build_reasoning_graph(**_base_kwargs(validated=validated))
    anatomy = [n for n in g.nodes if n.type == "AnatomicalStructure"]
    assert len(anatomy) >= 1
    assert anatomy[0].certainty == "candidate"


# ─── Test 7: NEED_REVIEW 状态标记正确 ────────────────────────────────────────

def test_need_review_status_propagated():
    """NEED_REVIEW 节点的 review_status 应正确传递"""
    validated = {
        "symptoms": [{"display_name": "坐骨神经痛", "certainty": "supported",
                      "review_status": "NEED_REVIEW", "source_record_id_primary": ""}],
    }
    g = build_reasoning_graph(**_base_kwargs(validated=validated))
    sym = [n for n in g.nodes if n.type == "Symptom"]
    assert len(sym) >= 1
    assert sym[0].review_status == "NEED_REVIEW"


# ─── Test 8: 红旗规则命中时 review_status=NEED_REVIEW ──────────────────────

def test_red_flag_node_always_need_review():
    """RedFlagEvidence 节点在 graph_builder 中强制设为 NEED_REVIEW"""
    validated = {
        "confirmed_red_flag_rules": [{"display_name": "进行性无力规则", "node_id": "rf-001"}],
    }
    g = build_reasoning_graph(**_base_kwargs(
        facts={"progressive_weakness": True},
        validated=validated,
    ))
    red_flags = [n for n in g.nodes if n.type == "RedFlagEvidence"]
    assert len(red_flags) >= 1
    assert red_flags[0].review_status == "NEED_REVIEW"
    assert red_flags[0].certainty == "supported"


# ─── Test 9: DataGap 节点在 followup_data_gap 时生成 ─────────────────────────

def test_data_gap_node_generated():
    """有 followup_data_gap 时图中应有 DataGap 节点"""
    g = build_reasoning_graph(**_base_kwargs(
        followup_data_gap={"status": "data_gap", "message": "v0.2 不含复盘规则", "fabricated": False},
    ))
    gaps = [n for n in g.nodes if n.type == "DataGap"]
    assert len(gaps) >= 1
    assert gaps[0].active is False  # DataGap 节点标记为非激活


# ─── Test 10: stage_summary 与 node_count 一致 ────────────────────────────────

def test_stage_summary_counts_match():
    """stage_summary 中的 node_count 之和应等于 g.node_count"""
    validated = {
        "symptoms": [{"display_name": "腰部肌肉痉挛", "certainty": "supported",
                      "review_status": "READY", "source_record_id_primary": ""}],
        "possible_structures": [{"display_name": "竖脊肌", "certainty": "candidate",
                                  "review_status": "NEED_REVIEW", "source_record_id_primary": ""}],
    }
    g = build_reasoning_graph(**_base_kwargs(
        normalized=NormalizedInput(positive_terms=["腰痛", "肌肉紧"], negative_terms=[]),
        validated=validated,
        store_routes=["腰背护理"],
        allowed_services=["推拿"],
    ))
    total_from_summary = sum(v["node_count"] for v in g.stage_summary.values())
    assert total_from_summary == g.node_count
