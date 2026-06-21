"""FastAPI 应用入口 - GraphRAG 查询接口 + 半Agent演示"""

import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.config import GRAPH_SCOPE, GRAPH_VERSION, GRAPH_VERSIONS
from app.graph_retriever import retrieve_for_text
from app.neo4j_client import health_check
from app.safety_validator import validate_retrieval_output
from app.schemas import (
    CaseEvaluateRequest,
    HealthResponse,
    MatchRequest,
    MatchResult,
    RetrievalOutput,
    RetrieveRequest,
    TraceStep,
)
from app.semantic_matcher import detect_negation, normalize, segment_terms
from app.trace_builder import TraceBuilder

# ── Agent 模块 ──────────────────────────────────────────────────────────
from app.agent.schemas import (
    AgentAssistRequest, AgentAssistResponse,
    KnowledgeAskRequest, KnowledgeAskResponse,
    ImageRetrieveRequest, ImageRetrieveResponse,
    ClarificationResult,
    SafetyScreenRequest, SafetyScreenResponse,
)
from app.agent.planner import get_planner
from app.agent.executor import AgentExecutor
from app.agent.stop_policy import StopPolicy
from app.agent.response_builder import (
    build_customer_card,
    build_technician_card,
    build_route_summary,
)
from app.agent.knowledge import KnowledgeEngine
from app.agent.image_retriever import retrieve_images, get_all_images
from app.agent.graph_builder import build_reasoning_graph
from knowledge_base.policy_engine import PolicyEngine, PolicyDecision

# ── 时间图谱 ─────────────────────────────────────────────────────────────
from app.timeline.schemas import (
    SessionCreate, ObservationCreate, InterventionCreate,
    OutcomeCreate, DecisionSnapshotCreate, CompareRequest,
    TimelineResponse, CompareResponse,
)
from app.timeline import store as tl_store

_STATIC_DIR = Path(__file__).parent / "static"
_knowledge_engine = KnowledgeEngine()


def _download_static_assets():
    """在 FastAPI 启动时自动下载 Cytoscape.js（Mac 本机 uvicorn 可访问外网）"""
    import urllib.request as _ur
    assets = {
        "cytoscape.min.js": "https://cdnjs.cloudflare.com/ajax/libs/cytoscape/3.28.1/cytoscape.min.js",
    }
    _STATIC_DIR.mkdir(parents=True, exist_ok=True)
    for filename, url in assets.items():
        dest = _STATIC_DIR / filename
        if dest.exists() and dest.stat().st_size > 100_000:
            continue  # 已存在且大小合理则跳过
        try:
            req = _ur.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "identity"})
            with _ur.urlopen(req, timeout=20) as r:
                data = r.read()
            if len(data) > 50_000:
                dest.write_bytes(data)
        except Exception:
            pass  # 失败时 HTML 会 fallback 到 CDN


@asynccontextmanager
async def lifespan(app: FastAPI):
    _download_static_assets()
    yield


app = FastAPI(
    title="颐而康腰臀腿 GraphRAG 查询层",
    version="v0.2",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# ── 静态资源服务 ─────────────────────────────────────────────────────────────
from fastapi.staticfiles import StaticFiles as _StaticFiles
try:
    app.mount("/static", _StaticFiles(directory=str(_STATIC_DIR)), name="static")
except Exception:
    pass  # 静态目录不存在时不阻断启动

# ── 图片资产静态服务 ──────────────────────────────────────────────────────────
_IMAGE_RUNTIME_DIR = _STATIC_DIR.parent.parent / "data" / "anatomy_images" / "runtime"
try:
    if _IMAGE_RUNTIME_DIR.exists():
        app.mount("/static/images", _StaticFiles(directory=str(_IMAGE_RUNTIME_DIR)), name="static_images")
except Exception:
    pass  # 静态目录不存在时不阻断启动


@app.get("/setup/download-assets", include_in_schema=False)
async def download_assets():
    """一次性资源下载端点（仅限开发环境使用）"""
    import urllib.request as _ur
    results = {}
    assets = {
        "cytoscape.min.js": "https://cdnjs.cloudflare.com/ajax/libs/cytoscape/3.28.1/cytoscape.min.js",
    }
    _STATIC_DIR.mkdir(parents=True, exist_ok=True)
    for filename, url in assets.items():
        dest = _STATIC_DIR / filename
        if dest.exists():
            results[filename] = f"already_exists ({dest.stat().st_size} bytes)"
            continue
        try:
            req = _ur.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "identity"})
            with _ur.urlopen(req, timeout=30) as r:
                data = r.read()
            dest.write_bytes(data)
            results[filename] = f"downloaded ({len(data)} bytes)"
        except Exception as exc:
            results[filename] = f"ERROR: {exc}"
    return {"status": "done", "results": results}


@app.get("/health", response_model=HealthResponse)
async def health():
    hc = health_check()
    return HealthResponse(
        status="ok" if hc["connected"] else "error",
        neo4j_connected=hc["connected"],
        graph_scope=GRAPH_SCOPE,
        graph_version=GRAPH_VERSION,
        graph_versions=GRAPH_VERSIONS,
        node_count=hc["node_count"],
        edge_count=hc["edge_count"],
    )


@app.post("/graph/match", response_model=MatchResult)
async def graph_match(req: MatchRequest):
    trace = TraceBuilder()
    trace.add("input", f"text={req.text[:50]}, role={req.role}")

    normalized = normalize(req.text)
    terms = segment_terms(req.text)
    negated = detect_negation(req.text)

    trace.add("normalize", f"normalized={normalized}")
    trace.add("segment", f"terms_count={len(terms)}")
    trace.add("negation", f"negated={negated}")

    # 简单分类：不含医疗匹配，仅语义标注
    matched_expressions = [t for t in terms if len(t) >= 2]
    matched_symptoms = []
    matched_body_regions = []
    matched_disease_directions = []

    return MatchResult(
        matched_expressions=matched_expressions[:20],
        matched_symptoms=matched_symptoms,
        matched_body_regions=matched_body_regions,
        matched_disease_directions=matched_disease_directions,
        negated_terms=negated,
        unmatched_terms=[],
        trace=trace.to_list(),
    )


@app.post("/graph/retrieve", response_model=RetrievalOutput)
async def graph_retrieve(req: RetrieveRequest):
    trace = TraceBuilder()
    trace.add("input", f"text={req.text[:50]}, role={req.role}")

    result = retrieve_for_text(
        text=req.text,
        include_candidate=req.include_candidate_relations,
        max_results=req.max_results_per_type,
        trace=trace,
    )

    normalized_input = {
        "text": normalize(req.text),
        "negated": detect_negation(req.text),
    }

    # 安全验证
    validated, warnings = validate_retrieval_output(result)

    return RetrievalOutput(
        normalized_input=normalized_input,
        symptoms=[dict(s) for s in validated.get("symptoms", [])],
        body_regions=[dict(b) for b in validated.get("body_regions", [])],
        questions=[dict(q) for q in validated.get("questions", [])],
        assessment_fields=[dict(a) for a in validated.get("assessment_fields", [])],
        suspicion_rules=[dict(s) for s in validated.get("suspicion_rules", [])],
        confirmed_red_flag_rules=[dict(c) for c in validated.get("confirmed_red_flag_rules", [])],
        red_flag_evidence=[dict(r) for r in validated.get("red_flag_evidence", [])],
        store_routes=[dict(r) for r in validated.get("store_routes", [])],
        medical_routes=[dict(r) for r in validated.get("medical_routes", [])],
        possible_structures=[dict(ps) for ps in validated.get("possible_structures", [])],
        disease_directions=[dict(dd) for dd in validated.get("disease_directions", [])],
        differential_points=[],
        prognosis=[dict(p) for p in validated.get("prognosis", [])],
        allowed_services=[dict(s) for s in validated.get("allowed_services", [])],
        blocked_services=[dict(b) for b in validated.get("blocked_services", [])],
        images=[dict(i) for i in validated.get("images", [])],
        sources=[],
        warnings=warnings or [],
        trace=trace.to_list(),
    )


@app.post("/graph/case-evaluate", response_model=RetrievalOutput)
async def case_evaluate(req: CaseEvaluateRequest):
    trace = TraceBuilder()
    trace.add("case_input", f"text={req.text[:50]}, facts={req.facts}")

    result = retrieve_for_text(
        text=req.text,
        facts=req.facts,
        trace=trace,
    )

    normalized_input = {
        "text": normalize(req.text),
        "negated": detect_negation(req.text),
        "facts": req.facts,
    }

    validated, warnings = validate_retrieval_output(result)

    return RetrievalOutput(
        normalized_input=normalized_input,
        symptoms=[dict(s) for s in validated.get("symptoms", [])],
        body_regions=[dict(b) for b in validated.get("body_regions", [])],
        questions=[dict(q) for q in validated.get("questions", [])],
        assessment_fields=[dict(a) for a in validated.get("assessment_fields", [])],
        suspicion_rules=[dict(s) for s in validated.get("suspicion_rules", [])],
        confirmed_red_flag_rules=[dict(c) for c in validated.get("confirmed_red_flag_rules", [])],
        red_flag_evidence=[dict(r) for r in validated.get("red_flag_evidence", [])],
        store_routes=[dict(r) for r in validated.get("store_routes", [])],
        medical_routes=[dict(r) for r in validated.get("medical_routes", [])],
        possible_structures=[dict(ps) for ps in validated.get("possible_structures", [])],
        disease_directions=[dict(dd) for dd in validated.get("disease_directions", [])],
        differential_points=[],
        prognosis=[dict(p) for p in validated.get("prognosis", [])],
        allowed_services=[dict(s) for s in validated.get("allowed_services", [])],
        blocked_services=[dict(b) for b in validated.get("blocked_services", [])],
        images=[dict(i) for i in validated.get("images", [])],
        sources=[],
        warnings=warnings or [],
        trace=trace.to_list(),
    )


@app.get("/demo", response_class=HTMLResponse)
async def demo_page():
    """半Agent演示页面"""
    index_path = _STATIC_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>演示页面未找到</h1><p>请确认 app/static/index.html 存在</p>",
                        status_code=404)


@app.post("/agent/assist", response_model=AgentAssistResponse)
async def agent_assist(req: AgentAssistRequest):
    """半Agent 主接口：自然语言 → QueryPlan → 图谱召回 → 安全规则 → 双端结果卡"""
    import traceback as _tb
    try:
        return await _agent_assist_inner(req)
    except HTTPException:
        raise
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}\n{_tb.format_exc()[-800:]}"
        raise HTTPException(status_code=500, detail=detail)


async def _agent_assist_inner(req: AgentAssistRequest):
    session_id = str(uuid.uuid4())[:8]
    trace = TraceBuilder()
    trace.add("session", f"id={session_id}, role={req.role}")

    # ── 1. Planner ────────────────────────────────────────────────────────
    planner, planner_mode = get_planner()
    plan, normalized = planner.generate_plan(req.text, req.facts or {})
    trace.add("planner", f"mode={planner_mode}, steps={len(plan.steps)}, "
              f"need_clarification={plan.need_clarification}")

    # ── 2. StopPolicy ─────────────────────────────────────────────────────
    stop = StopPolicy()
    should_stop, stop_reason = stop.should_stop(plan)
    plan = stop.enforce_limits(plan)

    # ── 3. Agent 工具执行 ─────────────────────────────────────────────────
    executor = AgentExecutor(trace)
    tool_calls = []
    agent_results: dict = {
        "symptoms": [], "body_regions": [], "structures": [],
        "suspicion_rules": [], "disease_directions": [], "images": [],
    }
    followup_data_gap = None

    for step in plan.steps:
        result, record = executor.execute(step)
        tool_calls.append(record)
        stop.record_call()

        # 合并 agent 结果
        if record.status == "data_gap":
            followup_data_gap = {
                "status": result.get("status"),
                "message": result.get("message"),
                "fabricated": result.get("fabricated", False),
            }
        for key in ("structures", "body_regions"):
            if key in result:
                agent_results[key].extend(result[key])
        for key in ("suspicion_rules", "disease_directions", "images"):
            if key in result:
                agent_results[key].extend(result[key])
        if "nodes" in result:
            # MATCH_ALIASES / MATCH_EXACT_ENTITIES 返回 nodes
            agent_results["symptoms"].extend(result["nodes"])

    # ── 4. 引擎规则层：retrieve_for_text（含 TriageRule / 路由 / 服务）────
    engine_result = retrieve_for_text(
        text=req.text,
        facts=req.facts or {},
        trace=trace,
    )

    # 合并 agent + engine 结果
    merged = {**engine_result}
    merged["possible_structures"] = (
        engine_result.get("possible_structures", []) + agent_results.get("structures", [])
    )
    merged["suspicion_rules"] = (
        engine_result.get("suspicion_rules", []) + agent_results.get("suspicion_rules", [])
    )
    # 去重
    for key in ("possible_structures", "suspicion_rules", "disease_directions"):
        seen, unique = set(), []
        for item in merged.get(key, []):
            nid = item.get("node_id", "")
            if nid and nid not in seen:
                seen.add(nid)
                unique.append(item)
            elif not nid:
                unique.append(item)
        merged[key] = unique

    # ── 5. 安全验证 ───────────────────────────────────────────────────────
    validated, engine_warnings = validate_retrieval_output(merged)

    # ── 6. PolicyEngine 统一决策（取代旧 _severity_to_permission / _severity_to_timing）──
    severity = getattr(normalized, "red_flag_severity", "")
    has_confirmed_rf = len(validated.get("confirmed_red_flag_rules", [])) > 0 or severity == "P0"
    has_medical = len(validated.get("medical_routes", [])) > 0
    has_suspicion = _has_policy_suspicion(normalized)
    has_p0 = any(kw in req.text for kw in ["尿潴留", "大小便失控", "会阴麻木", "呼吸困难", "胸痛", "肿瘤", "癌症"])
    has_p1 = any(kw in req.text for kw in ["走路不稳", "步态不稳", "进行性", "越来越", "摔过"])
    has_p2 = any(kw in req.text for kw in ["夜间痛", "高龄", "骨质疏松", "稳定"])

    engine = PolicyEngine()
    policy = engine.decide(
        severity=severity,
        facts=req.facts or {},
        has_suspicion=has_suspicion,
        has_p0_keyword=has_p0,
        has_p1_keyword=has_p1,
        has_p2_keyword=has_p2,
        has_confirmed_red_flag=has_confirmed_rf,
        has_medical_route=has_medical,
        need_clarification=plan.need_clarification,
    )

    # ── 路由和服务汇总（从 PolicyDecision + 图谱数据）──
    store_routes, medical_routes, allowed_services, route_warnings = build_route_summary(
        validated, req.facts or {}, engine_warnings,
        policy=policy,
    )
    all_warnings = list(set(route_warnings))

    # ── 7. 构建双端结果卡（只消费 PolicyDecision）──
    customer_card = build_customer_card(
        normalized=normalized,
        retrieval=validated,
        need_clarification=plan.need_clarification,
        clarification_target=plan.clarification_target,
        has_medical_route=has_medical or len(medical_routes) > 0,
        has_confirmed_red_flag=has_confirmed_rf,
        policy=policy,
    )
    technician_card = build_technician_card(
        normalized=normalized,
        retrieval=validated,
        has_confirmed_red_flag=has_confirmed_rf,
        facts=req.facts or {},
        policy=policy,
    )

    # ── 8. 来源追溯 ────────────────────────────────────────────────────────
    sources = []
    for item in validated.get("possible_structures", [])[:3]:
        srid = item.get("source_record_id_primary") or item.get("source_record_ids", "")
        if srid:
            sources.append(str(srid) if not isinstance(srid, list) else "; ".join(srid))

    # ── 9. 业务友好 Trace ─────────────────────────────────────────────────
    friendly_trace = _build_friendly_trace(
        normalized=normalized,
        plan=plan,
        tool_calls=tool_calls,
        validated=validated,
        followup_data_gap=followup_data_gap,
        has_confirmed_rf=has_confirmed_rf,
        all_warnings=all_warnings,
        show_trace=req.show_trace,
    )

    # ── 10. 构建可审计决策路径图 ─────────────────────────────────────────
    reasoning_graph = build_reasoning_graph(
        text=req.text,
        normalized=normalized,
        query_plan=plan.steps,
        tool_calls=tool_calls,
        validated=validated,
        technician_card=technician_card,
        customer_card=customer_card,
        clarification=ClarificationResult(
            needed=plan.need_clarification,
            field=plan.clarification_target,
            question=_clarification_question(plan.clarification_target),
        ),
        store_routes=store_routes,
        medical_routes=medical_routes,
        allowed_services=allowed_services,
        sources=sources,
        warnings=all_warnings,
        followup_data_gap=followup_data_gap,
        facts=req.facts or {},
    )

    # ── 应用契约转换 ──
    contract = _policy_to_contract(policy)

    return AgentAssistResponse(
        session_id=session_id,
        planner_mode=planner_mode,
        normalized_input=normalized,
        query_plan=plan.steps,
        tool_calls=tool_calls,
        clarification={
            "needed": plan.need_clarification,
            "field": plan.clarification_target,
            "question": _clarification_question(plan.clarification_target),
        },
        customer_card=customer_card,
        technician_card=technician_card,
        store_route=store_routes,
        medical_route=medical_routes,
        allowed_services=allowed_services,
        warnings=all_warnings,
        sources=sources,
        trace=friendly_trace,
        followup_data_gap=followup_data_gap,
        reasoning_graph=reasoning_graph,
        # ── 契约标准化字段 (from _policy_to_contract) ──
        route=contract["route"],
        decision_status=contract["decision_status"],
        red_flag_severity=contract["red_flag_severity"],
        service_permission=contract["service_permission"],
        referral_timing=contract["referral_timing"],
        allow_technician_card=contract["allow_technician_card"],
        allow_image=contract["allow_image"],
        stop_current_service=contract["stop_current_service"],
        need_retriage=contract["need_retriage"],
    )


def _has_policy_suspicion(normalized) -> bool:
    """检查是否有疑似神经症状"""
    suspicion_keywords = {"麻", "无力", "不稳", "没劲", "腿软", "力弱", "麻木", "放射", "触电"}
    for pos in normalized.positive_terms:
        if pos in suspicion_keywords:
            return True
    for pos in normalized.positive_terms:
        for kw in suspicion_keywords:
            if kw in pos:
                return True
    return False


def _policy_to_contract(policy) -> dict:
    """将 PolicyDecision (旧字段) 转换为 UI 契约标准值。
    
    Contract:
        red_flag_severity: "hard" | "soft" | "none"
        route:             "P0" | "P1" | "P2" | "pending_question"
        decision_status:   "pending" | "final"
        service_permission: None | "allowed" | "limited" | "blocked"
        referral_timing:   "none" | "after_service" | "before_next_service" | "immediate"
    """
    sev = policy.red_flag_severity

    # red_flag_severity
    if sev == "P0":
        new_rfs = "hard"
    elif sev in ("P1", "P2"):
        new_rfs = "soft"
    else:
        new_rfs = "none"

    # route
    if sev == "P0":
        route = "P0"
    elif sev == "P1":
        route = "P1"
    elif sev == "P2":
        route = "P2"
    elif sev == "pending":
        route = "pending_question"
    else:
        route = "P2"  # 无 severity → 最低风险路由

    # decision_status
    if policy.decision_status in ("need_clarification",):
        ds = "pending"
    else:
        ds = "final"

    # service_permission
    sp = policy.service_permission
    if sp == "allow":
        sp_new = "allowed"
    elif sp in (None, ""):
        sp_new = None
    else:
        sp_new = sp  # "blocked" | "limited"

    # referral_timing
    rt = policy.referral_timing
    if rt == "immediate":
        rt_new = "immediate"
    elif rt == "within_24h":
        rt_new = "before_next_service"
    elif rt == "schedule":
        rt_new = "after_service"
    else:
        rt_new = "none"

    return {
        "red_flag_severity": new_rfs,
        "route": route,
        "decision_status": ds,
        "service_permission": sp_new,
        "referral_timing": rt_new,
        "allow_technician_card": policy.allow_technician_card,
        "allow_image": policy.allow_image,
        "stop_current_service": policy.stop_current_service,
        "need_retriage": policy.need_retriage,
    }


def _clarification_question(target: str | None) -> str | None:
    if not target:
        return None
    mapping = {
        "神经症状确认（麻/无力/不稳）": "请问您有没有下肢无力、走路不稳的情况？",
        "存在需要关注的症状，请通过安全信息勾选确认": "请通过右侧安全信息勾选确认相关症状",
        "无法识别症状，请描述具体不适部位和感受": "请描述您的具体不适部位和感受",
    }
    return mapping.get(target, f"请确认：{target}")


def _build_friendly_trace(
    normalized, plan, tool_calls, validated,
    followup_data_gap, has_confirmed_rf, all_warnings, show_trace: bool
) -> list[dict]:
    """生成业务友好的逐步执行轨迹"""
    if not show_trace:
        return []

    trace = []

    # ① 理解输入
    pos = "、".join(normalized.positive_terms[:5]) or "（未识别到明确症状词）"
    neg = "、".join(normalized.negative_terms[:5]) or "（无否定）"
    amb = "、".join(normalized.ambiguous_terms[:3])
    detail = f"识别：{pos}\n否定：{neg}"
    if amb:
        detail += f"\n模糊：{amb}"
    trace.append({
        "step": "input_understanding",
        "label": "① 理解输入",
        "detail": detail,
        "level": "info",
    })

    # ② 选择工具
    tool_names = [t.query_id for t in plan.steps]
    tool_display = {
        "MATCH_ALIASES": "同义词归一",
        "GET_SYMPTOM_CONTEXT": "症状上下文查询",
        "GET_SUSPICION_QUESTIONS": "红旗追问查询",
        "GET_DISEASE_EVIDENCE": "病种证据查询",
        "GET_FOLLOWUP_RULES": "复盘规则查询",
        "GET_IMAGES": "图文资产查询",
        "MATCH_EXACT_ENTITIES": "精确实体匹配",
    }
    engine_tools = ["TriageRule 分流规则（规则引擎）", "路由规则（规则引擎）", "服务权限（规则引擎）"]
    selected = [tool_display.get(t, t) for t in tool_names] + engine_tools
    trace.append({
        "step": "tool_selection",
        "label": "② 选择工具",
        "detail": "\n".join(selected),
        "level": "info",
        "technical": [
            {"query_id": tc.query_id, "elapsed_ms": tc.elapsed_ms,
             "result_count": tc.result_count, "status": tc.status}
            for tc in tool_calls
        ],
    })

    # ③ 图谱召回
    sym_count = len(validated.get("symptoms", []))
    struct_count = len(validated.get("possible_structures", []))
    susp_count = len(validated.get("suspicion_rules", []))
    dd_count = len(validated.get("disease_directions", []))
    recall_detail = (
        f"症状实体：{sym_count} 个\n"
        f"可能相关结构：{struct_count} 个（需复核）\n"
        f"追问规则：{susp_count} 条\n"
        f"病种方向：{dd_count} 个（仅候选）"
    )
    if followup_data_gap:
        recall_detail += f"\n⚠️ 复盘规则：{followup_data_gap['message']}"
    trace.append({
        "step": "graph_retrieval",
        "label": "③ 图谱召回",
        "detail": recall_detail,
        "level": "warning" if followup_data_gap else "info",
    })

    # ④ 安全校验
    rf_count = len(validated.get("confirmed_red_flag_rules", []))
    blocked = len(validated.get("blocked_services", []))
    safety_lines = []
    if rf_count > 0:
        safety_lines.append(f"✓ 命中分流规则 {rf_count} 条")
    else:
        safety_lines.append("✓ 未命中确定性红旗规则")
    if struct_count > 0:
        safety_lines.append('✓ 候选结构已标记[需复核]')
    if blocked > 0:
        safety_lines.append(f"✓ 已过滤危险技术 {blocked} 个")
    else:
        safety_lines.append("✓ 危险技术过滤完成（0 个泄漏）")
    safety_lines.append("✓ 顾客端已清除后台术语")
    trace.append({
        "step": "safety_check",
        "label": "④ 安全校验",
        "detail": "\n".join(safety_lines),
        "level": "success" if not has_confirmed_rf else "warning",
    })

    return trace


# ════════════════════════════════════════════════════════════════════════
# 技师百科追问
# ════════════════════════════════════════════════════════════════════════

@app.post("/agent/knowledge-ask", response_model=KnowledgeAskResponse)
async def knowledge_ask(req: KnowledgeAskRequest):
    """技师百科追问：只查知识图谱，禁止修改路由/服务权限。
    case_fact_update 类型返回 replan_required=True 提示调用方重新调用 /agent/assist。
    """
    import traceback as _tb
    try:
        return _knowledge_engine.ask(req)
    except HTTPException:
        raise
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}\n{_tb.format_exc()[-600:]}"
        raise HTTPException(status_code=500, detail=detail)


# ════════════════════════════════════════════════════════════════════════
# 图像资产
# ════════════════════════════════════════════════════════════════════════

@app.get("/graph/images", response_model=ImageRetrieveResponse)
async def graph_images_all():
    """返回全部可用 ImageAsset，或 data_gap 状态（图谱无图片时）。图片不作诊断依据。"""
    try:
        return get_all_images()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/graph/image-retrieve", response_model=ImageRetrieveResponse)
async def graph_image_retrieve(req: ImageRetrieveRequest):
    """按 node_ids / body_regions 检索图像资产。图片不作诊断依据。"""
    try:
        return retrieve_images(req)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ════════════════════════════════════════════════════════════════════════
# 快速安全筛查（不含 LLM，直接调用 PolicyEngine）
# ════════════════════════════════════════════════════════════════════════

HARD_FACT_KEYS = {
    "major_trauma", "bowel_bladder_abnormality", "progressive_weakness",
    "gait_instability", "perineal_numbness", "fever",
    "cancer_history",
}

@app.post("/safety-screen", response_model=SafetyScreenResponse)
async def safety_screen(req: SafetyScreenRequest):
    """快速安全筛查：结构化答案 → PolicyEngine 决策（不调用 LLM）"""
    try:
        pos_facts = []
        neg_facts = []
        unc_facts = []
        has_hard_yes = False
        hard_confirmed = []
        facts_dict = {}

        for a in req.answers:
            qid = a.get("question_id", "")
            fk = a.get("fact_key", "")
            code = a.get("answer_code", "")
            if code == "yes":
                pos_facts.append(fk)
                facts_dict[fk] = True
                if fk in HARD_FACT_KEYS:
                    has_hard_yes = True
                    hard_confirmed.append(qid)
            elif code == "no":
                neg_facts.append(fk)
                facts_dict[fk] = False
            elif code == "uncertain":
                unc_facts.append(fk)

        # 构建 severity 关键词（仅从阳性事实中判断）
        has_p0 = any(
            fk in pos_facts
            for fk in ("bowel_bladder_abnormality", "major_trauma", "perineal_numbness", "cancer_history")
        )
        has_p1 = any(
            fk in pos_facts
            for fk in ("progressive_weakness", "gait_instability", "fever", "weight_loss")
        )
        has_p2 = any(
            fk in pos_facts
            for fk in ("night_pain",)
        )
        has_suspicion = has_p0 or has_p1

        # 确定 severity 级别
        if has_p0:
            severity = "P0"
        elif has_p1:
            severity = "P1"
        elif has_p2:
            severity = "P2"
        elif unc_facts:
            severity = "pending"
        else:
            severity = ""

        need_clarification = len(unc_facts) > 0

        engine = PolicyEngine()
        policy = engine.decide(
            severity=severity,
            facts=facts_dict,
            has_suspicion=has_suspicion,
            has_p0_keyword=has_p0,
            has_p1_keyword=has_p1,
            has_p2_keyword=has_p2,
            has_confirmed_red_flag=has_hard_yes,
            has_medical_route=has_p0,
            need_clarification=need_clarification,
        )

        contract = _policy_to_contract(policy)

        # 安全文案
        safety_msg = ""
        perm_val = contract["service_permission"]
        if contract["stop_current_service"]:
            safety_msg = "请暂停调理并尽快去医院检查。"
        elif perm_val == "blocked":
            safety_msg = "本次暂不建议操作，建议先进一步确认后再安排服务。"
        elif perm_val == "limited":
            safety_msg = "本次仅建议轻柔舒缓，并注意过程中出现的不适变化。"
        elif perm_val is None:
            safety_msg = "还需要补充确认，暂不生成最终操作建议。"
        else:
            safety_msg = "可为您安排相应的放松服务"

        safety_complete = perm_val is not None and perm_val != "blocked" and contract["decision_status"] == "final"

        return SafetyScreenResponse(
            route=contract["route"],
            decision_status=contract["decision_status"],
            red_flag_severity=contract["red_flag_severity"],
            service_permission=contract["service_permission"],
            referral_timing=contract["referral_timing"],
            allow_image=contract["allow_image"],
            stop_current_service=contract["stop_current_service"],
            need_retriage=contract["need_retriage"],
            positive_facts=pos_facts,
            negative_facts=neg_facts,
            uncertain_facts=unc_facts,
            safety_message=safety_msg,
            safety_complete=safety_complete,
            hard_confirm_triggered=hard_confirmed,
        )
    except Exception as exc:
        import traceback
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


# ════════════════════════════════════════════════════════════════════════
# 时间图谱 v0.1（SQLite append-only，与 Neo4j 医学图分层存储）
# ════════════════════════════════════════════════════════════════════════

@app.post("/timeline/session")
async def timeline_session(req: SessionCreate):
    """创建病例会话（含疼痛评分）"""
    try:
        rec_id = tl_store.insert_session(req.model_dump())
        return {"id": rec_id, "status": "created", "record_type": "session"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/timeline/observation")
async def timeline_observation(req: ObservationCreate):
    """记录症状/功能状态观察（append-only，supersedes_id 标注替代旧记录）"""
    try:
        rec_id = tl_store.insert_observation(req.model_dump())
        return {"id": rec_id, "status": "created", "record_type": "observation",
                "replan_required": bool(req.facts_update)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/timeline/intervention")
async def timeline_intervention(req: InterventionCreate):
    """记录干预操作"""
    try:
        rec_id = tl_store.insert_intervention(req.model_dump())
        return {"id": rec_id, "status": "created", "record_type": "intervention"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/timeline/outcome")
async def timeline_outcome(req: OutcomeCreate):
    """记录结局（好转/不变/加重/新症状）"""
    try:
        rec_id = tl_store.insert_outcome(req.model_dump())
        return {"id": rec_id, "status": "created", "record_type": "outcome"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/timeline/decision-snapshot")
async def timeline_decision(req: DecisionSnapshotCreate):
    """保存规则判断快照（不可修改历史）"""
    try:
        rec_id = tl_store.insert_decision_snapshot(req.model_dump())
        return {"id": rec_id, "status": "created", "record_type": "decision"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/timeline/{case_id}")
async def timeline_get(case_id: str):
    """获取指定 case 的完整时间线（含历史/被替代记录）"""
    try:
        return tl_store.get_timeline(case_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/timeline/compare")
async def timeline_compare(req: CompareRequest):
    """比较多次会话：疼痛轨迹、新症状、路由变化"""
    try:
        return tl_store.compare_sessions(req.case_id, req.session_ids)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
