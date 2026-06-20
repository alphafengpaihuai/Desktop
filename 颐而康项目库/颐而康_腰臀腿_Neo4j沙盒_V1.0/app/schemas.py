"""Pydantic 模型定义"""

from typing import Optional, Union

from pydantic import BaseModel, Field, field_validator


# ---- 请求模型 ----
class MatchRequest(BaseModel):
    text: str = Field(..., description="用户输入文本")
    role: str = Field(default="technician", description="角色: technician / customer")


class RetrieveRequest(BaseModel):
    text: str = Field(..., description="用户输入文本")
    role: str = Field(default="technician")
    include_candidate_relations: bool = Field(default=True)
    max_results_per_type: int = Field(default=20)


class CaseEvaluateRequest(BaseModel):
    text: str = Field(..., description="用户输入文本")
    facts: dict = Field(default_factory=dict)
    role: str = Field(default="technician")


# ---- 响应元素 ----
class TraceStep(BaseModel):
    step: str
    detail: str
    count: int = 0


class MatchResult(BaseModel):
    matched_expressions: list[str] = Field(default_factory=list)
    matched_symptoms: list[str] = Field(default_factory=list)
    matched_body_regions: list[str] = Field(default_factory=list)
    matched_disease_directions: list[str] = Field(default_factory=list)
    negated_terms: list[str] = Field(default_factory=list)
    unmatched_terms: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


def _normalize_src_ids(v: Union[str, list, None]) -> list:
    if v is None:
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        return [x.strip() for x in v.split(";") if x.strip()]
    return []


class EntityRef(BaseModel):
    model_config = {"extra": "allow", "coerce_numbers_to_str": True}
    node_id: str = ""
    node_type: str = ""
    display_name: str = ""
    canonical_name: str = ""
    certainty: str = ""
    review_status: str = ""
    source_record_ids: list[str] = Field(default_factory=list)
    included_reason: str = ""
    ambiguous: bool = False
    need_disambiguation: bool = False

    @field_validator("source_record_ids", mode="before")
    @classmethod
    def coerce_source_ids(cls, v):
        return _normalize_src_ids(v)

    @field_validator("certainty", "review_status", "node_type", mode="before")
    @classmethod
    def coerce_none_to_str(cls, v):
        if v is None:
            return ""
        if isinstance(v, list):
            return [x for x in v if x not in ("Entity", "YikangSandbox", "")][0] if any(
                x not in ("Entity", "YikangSandbox", "") for x in v) else ""
        return str(v) if v else ""


class EdgeRef(BaseModel):
    edge_id: str = ""
    relation_type: str = ""
    source_node_id: str = ""
    target_node_id: str = ""
    certainty: str = ""
    review_status: str = ""
    source_record_id: str = ""


class RetrievalOutput(BaseModel):
    normalized_input: dict = Field(default_factory=dict)
    symptoms: list[EntityRef] = Field(default_factory=list)
    body_regions: list[EntityRef] = Field(default_factory=list)
    questions: list[EntityRef] = Field(default_factory=list)
    assessment_fields: list[EntityRef] = Field(default_factory=list)
    suspicion_rules: list[EntityRef] = Field(default_factory=list)
    confirmed_red_flag_rules: list[EntityRef] = Field(default_factory=list)
    red_flag_evidence: list[EntityRef] = Field(default_factory=list)
    store_routes: list[EntityRef] = Field(default_factory=list)
    medical_routes: list[EntityRef] = Field(default_factory=list)
    possible_structures: list[EntityRef] = Field(default_factory=list)
    disease_directions: list[EntityRef] = Field(default_factory=list)
    differential_points: list[EntityRef] = Field(default_factory=list)
    prognosis: list[EntityRef] = Field(default_factory=list)
    allowed_services: list[EntityRef] = Field(default_factory=list)
    blocked_services: list[EntityRef] = Field(default_factory=list)
    images: list[EntityRef] = Field(default_factory=list)
    sources: list[EntityRef] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    neo4j_connected: bool
    graph_scope: str
    graph_version: str          # 主版本（向后兼容）
    graph_versions: list[str] = []  # 当前激活的全部图谱版本
    node_count: int
    edge_count: int
