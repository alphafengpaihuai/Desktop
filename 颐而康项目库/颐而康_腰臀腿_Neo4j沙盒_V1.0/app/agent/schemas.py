"""Agent 层 Pydantic 模型 - 严格输出边界定义"""

from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

# ── 工具白名单 ──────────────────────────────────────────────────────────
AGENT_ALLOWED_TOOL_IDS = {
    "MATCH_EXACT_ENTITIES",
    "MATCH_ALIASES",
    "GET_SYMPTOM_CONTEXT",
    "GET_SUSPICION_QUESTIONS",
    "GET_DISEASE_EVIDENCE",
    "GET_IMAGES",
    "GET_FOLLOWUP_RULES",
}

ENGINE_ONLY_TOOL_IDS = {
    "GET_TRIAGE_RULES",
    "GET_CONFIRMED_ROUTES",
    "GET_ALLOWED_SERVICES",
}

ALL_TOOL_IDS = AGENT_ALLOWED_TOOL_IDS | ENGINE_ONLY_TOOL_IDS

# 禁止在请求 Schema 中出现的原始 Cypher 字段名
_FORBIDDEN_REQUEST_FIELDS = {"cypher", "raw_cypher", "query_text", "statement"}


class QueryStep(BaseModel):
    """Agent 单次工具调用步骤。

    防止原始 Cypher 注入的方式：
      1. extra="forbid" — 禁止 cypher/raw_cypher/query_text/statement 等额外字段
      2. query_id 必须精确匹配已注册工具白名单
      3. executor 根据 query_id 从内部 Tool Registry 取固定模板，params 不影响 Cypher 结构

    注意：query_id 名称本身可以包含 MATCH / CALL 等英文词（如 MATCH_ALIASES），
    不按名称中的英文单词判断是否为原始 Cypher。
    """
    model_config = ConfigDict(extra="forbid")

    query_id: str
    params: dict = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    reason: str = ""

    @field_validator("query_id")
    @classmethod
    def validate_query_id(cls, v: str) -> str:
        """query_id 只能是已注册工具白名单中的精确 ID，任何未注册 ID 均拒绝。"""
        if v not in ALL_TOOL_IDS:
            raise ValueError(f"非法 query_id: {v!r}，不在工具白名单中")
        return v


class QueryPlan(BaseModel):
    """Agent 生成的执行计划"""
    steps: list[QueryStep] = Field(default_factory=list)
    round_index: int = 0
    need_clarification: bool = False
    clarification_target: Optional[str] = None
    stop_reason: str = ""


class NormalizedInput(BaseModel):
    """语义解析后的规范化输入 — 红旗分层改造后新增 severity"""
    positive_terms: list[str] = Field(default_factory=list)
    negative_terms: list[str] = Field(default_factory=list)
    ambiguous_terms: list[str] = Field(default_factory=list)
    medical_history_terms: list[str] = Field(default_factory=list)
    facts: dict = Field(default_factory=dict)
    red_flag_severity: str = ""  # "P0" | "P1" | "P2" | "pending" | ""（确定性 Planner 赋值）


class ClarificationResult(BaseModel):
    needed: bool = False
    field: Optional[str] = None
    question: Optional[str] = None


class CustomerCard(BaseModel):
    """顾客沟通卡 - 不含任何后台术语"""
    recognized: list[str] = Field(default_factory=list)
    need_to_ask: list[str] = Field(default_factory=list)
    safety_message: str = ""


class TriggerPointImageInfo(BaseModel):
    """触发点主图信息（前端展示用）"""
    image_id: str = ""
    trigger_point_id: str = ""
    title: str = ""
    url: str = ""


class TechnicianCard(BaseModel):
    """技师判断参考卡"""
    possible_structures: list[str] = Field(default_factory=list)
    assessment_focus: list[str] = Field(default_factory=list)
    operation_focus: list[str] = Field(default_factory=list)
    contraindication_reminders: list[str] = Field(default_factory=list)
    review_required: list[str] = Field(default_factory=list)
    stop_conditions: list[str] = Field(default_factory=list)  # PolicyEngine V1: 强制停止条件
    trigger_point_images: list[TriggerPointImageInfo] = Field(default_factory=list)


class ToolCallRecord(BaseModel):
    """工具调用记录"""
    query_id: str
    status: str  # "ok" | "data_gap" | "engine_only" | "error"
    result_count: int = 0
    elapsed_ms: int = 0
    fabricated: bool = False
    message: str = ""


class AgentAssistRequest(BaseModel):
    """半Agent 请求模型。extra="forbid" 禁止 cypher / raw_cypher / query_text / statement 等注入字段。"""
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., description="用户输入的自然语言描述")
    facts: dict = Field(default_factory=dict, description="结构化已知事实")
    role: str = Field(default="technician", description="角色: technician / customer")
    show_trace: bool = Field(default=True)


class SafetyScreenRequest(BaseModel):
    """快速安全筛查请求 — 结构化答案"""
    model_config = ConfigDict(extra="forbid")
    body_region: str = Field(default="low_back_leg", description="身体区域")
    free_text: str = Field(default="", description="顾客自由输入（用于预填）")
    answers: list = Field(default_factory=list, description="[{question_id, fact_key, answer_code}]")
    role: str = Field(default="customer")


# ══════════════════════════════════════════════════════════════════════════════
# 技师百科追问 Schemas
# ══════════════════════════════════════════════════════════════════════════════

class InterruptType:
    KNOWLEDGE_QUESTION = "knowledge_question"
    CASE_FACT_UPDATE = "case_fact_update"
    WORKFLOW_COMMAND = "workflow_command"


class KnowledgeSource(BaseModel):
    node_id: str = ""
    display_name: str = ""
    node_type: str = ""
    source_record_id: str = ""
    certainty: str = ""
    review_status: str = ""


class KnowledgeCard(BaseModel):
    entity_name: str = ""
    answer_text: str = ""
    sources: list[KnowledgeSource] = Field(default_factory=list)
    related_images: list[dict] = Field(default_factory=list)
    data_gap: bool = False
    data_gap_message: str = ""
    not_diagnostic: bool = True   # 百科回答不等于诊断


class KnowledgeAskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = ""
    question: str = Field(..., min_length=1)
    current_case_context: dict = Field(default_factory=dict)
    role: str = "technician"


class KnowledgeAskResponse(BaseModel):
    interrupt_type: str = InterruptType.KNOWLEDGE_QUESTION
    resume_token: str = ""
    knowledge_card: Optional[KnowledgeCard] = None
    updated_facts: Optional[dict] = None      # 仅 case_fact_update 时填充
    workflow_action: Optional[str] = None     # 仅 workflow_command 时填充
    replan_required: bool = False             # 仅 case_fact_update 且 facts 变化时 True
    warnings: list[str] = Field(default_factory=list)


# ══════════════════════════════════════════════════════════════════════════════
# 图像资产 Schemas
# ══════════════════════════════════════════════════════════════════════════════

class ImageAsset(BaseModel):
    image_id: str = ""
    title: str = ""
    image_type: str = ""       # anatomy / guide / demo / ai_generated
    file_path: str = ""
    url: str = ""
    body_region: str = ""
    related_node_ids: list[str] = Field(default_factory=list)
    applicable_roles: list[str] = Field(default_factory=list)
    source_type: str = ""
    review_status: str = ""
    version: str = ""
    alt_text: str = ""
    is_ai_generated: bool = False
    not_diagnostic: bool = True   # 图片不得作为诊断依据


class ImageRetrieveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    node_ids: list[str] = Field(default_factory=list)
    body_regions: list[str] = Field(default_factory=list)
    image_types: list[str] = Field(default_factory=list)
    role: str = "technician"


class ImageRetrieveResponse(BaseModel):
    images: list[ImageAsset] = Field(default_factory=list)
    data_gap: bool = False
    data_gap_message: str = ""
    total: int = 0


# ══════════════════════════════════════════════════════════════════════════════
# 可审计决策路径图 Schemas
# ══════════════════════════════════════════════════════════════════════════════

class ReasoningNode(BaseModel):
    """决策路径图中的节点——只来自真实执行结果，不捏造"""
    id: str                          # 节点唯一 ID（如 "input-0", "sym-坐骨神经"）
    type: str                        # 节点类型（见文档 NODE_TYPES 枚举）
    label: str                       # 中文显示名称
    stage: int = 0                   # 所属阶段 1-6（理解/归一/召回/结构/规则/路由）
    status: str = "active"           # "active" | "inactive" | "blocked"
    certainty: str = ""              # "supported" | "candidate" | "experiential" | ""
    review_status: str = ""          # "READY" | "NEED_REVIEW" | ""
    source_record_ids: list[str] = Field(default_factory=list)
    details: dict = Field(default_factory=dict)  # 点击侧边栏展示的额外字段
    active: bool = True


class ReasoningEdge(BaseModel):
    """决策路径图中的边——只来自真实关系"""
    id: str
    source: str
    target: str
    relation_type: str               # "CONTAINS" | "LEADS_TO" | "REQUIRES_CLARIFICATION" 等
    label: str = ""
    certainty: str = ""
    review_status: str = ""
    active: bool = True


class ReasoningGraph(BaseModel):
    """当次请求真实使用到的决策路径图（最多 60 节点）"""
    nodes: list[ReasoningNode] = Field(default_factory=list)
    edges: list[ReasoningEdge] = Field(default_factory=list)
    node_count: int = 0
    edge_count: int = 0
    truncated: bool = False          # 节点超限时 True
    stage_summary: dict = Field(default_factory=dict)  # {stage_id: {label, node_count}}


class AgentAssistResponse(BaseModel):
    session_id: str = ""
    planner_mode: str = "deterministic"
    normalized_input: NormalizedInput = Field(default_factory=NormalizedInput)
    query_plan: list[QueryStep] = Field(default_factory=list)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    clarification: ClarificationResult = Field(default_factory=ClarificationResult)
    customer_card: CustomerCard = Field(default_factory=CustomerCard)
    technician_card: TechnicianCard = Field(default_factory=TechnicianCard)
    store_route: list[str] = Field(default_factory=list)
    medical_route: list[str] = Field(default_factory=list)
    allowed_services: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    trace: list[dict] = Field(default_factory=list)
    followup_data_gap: Optional[dict] = None
    reasoning_graph: Optional[ReasoningGraph] = None
    # ── PolicyDecision contract fields (new naming) ──
    route: str = ""                        # "P0" | "P1" | "P2" | "pending_question"
    decision_status: str = ""              # "pending" | "final"
    red_flag_severity: str = ""            # "hard" | "soft" | "none"
    service_permission: Optional[str] = None   # null | "allowed" | "limited" | "blocked"
    referral_timing: str = ""              # "none" | "after_service" | "before_next_service" | "immediate"
    allow_technician_card: bool = True     # 是否允许生成技师操作卡
    allow_image: bool = True               # P0 → False
    stop_current_service: bool = False     # 服务中动态升级
    need_retriage: bool = False            # 需要重新分诊


class SafetyScreenResponse(BaseModel):
    """快速安全筛查响应 — 仅输出筛查状态，不替代最终 PolicyDecision"""
    # ── 筛查阶段字段 ──
    safety_screen_status: str = "incomplete"     # "incomplete" | "cleared" | "pending" | "blocked"
    workflow_stage: str = "quick_safety_screen"   # "quick_safety_screen" | "detail_collection" | "detail_clarification" | "final_decision"
    next_action: str = "answer_remaining_questions"  # "answer_remaining_questions" | "collect_detail_symptoms" | "clarify_risk" | "stop_and_refer" | "show_final_result"
    # ── 事实汇总 ──
    positive_facts: list[str] = Field(default_factory=list)
    negative_facts: list[str] = Field(default_factory=list)
    uncertain_facts: list[str] = Field(default_factory=list)
    # ── 组合题归属 (V1.2) ──
    composite_question_facts: dict = Field(default_factory=dict)
    # ── 特殊标记 ──
    hard_confirm_triggered: list[str] = Field(default_factory=list)
    onset_confirmation_needed: list[str] = Field(default_factory=list)  # 步态/无力需确认新发进行性
    # ── 仅 blocked/pending 时附带 PolicyDecision（不用于 cleared 场景）──
    policy_decision: Optional[dict] = None
    # ── 安全提示 ──
    safety_message: str = ""
