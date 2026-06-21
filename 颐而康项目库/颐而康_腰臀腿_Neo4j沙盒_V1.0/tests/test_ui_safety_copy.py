"""UI V2 安全文案测试 — 验证 PolicyDecision 映射文案的正确性"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _assist(text, facts=None, role="customer"):
    resp = client.post("/agent/assist", json={
        "text": text, "facts": facts or {}, "role": role,
    })
    assert resp.status_code == 200
    return resp.json()


def _visible_text(data):
    """提取顾客端全部可见文本"""
    cc = data.get("customer_card", {})
    ni = data.get("normalized_input", {})
    parts = []
    parts.append(cc.get("safety_message", ""))
    parts.append(" ".join(cc.get("recognized", [])))
    parts.append(" ".join(cc.get("need_to_ask", [])))
    for t in ni.get("positive_terms", []):
        parts.append(str(t))
    for t in ni.get("negative_terms", []):
        parts.append(str(t))
    for t in ni.get("medical_history_terms", []):
        parts.append(str(t))
    cl = data.get("clarification", {})
    if cl.get("question"):
        parts.append(str(cl["question"]))
    return " ".join(parts)


# ═══════════════════════════════════════════════════════════
# CASE-COPY-001: 禁止出现"无风险""完全安全"
# ═══════════════════════════════════════════════════════════

def test_copy001_no_risk_free_text():
    """顾客端任何状态不得出现'无风险''完全安全'"""
    cases = [
        "腰痛",                              # 无风险
        "腰痛，大小便正常，没有会阴麻木",      # 明确否定
        "长期腿麻，走路正常，没有加重",        # 慢性稳定
    ]
    for text in cases:
        data = _assist(text)
        html_text = _visible_text(data)
        forbidden = ["无风险", "完全安全", "没有任何问题", "可以放心操作"]
        for fw in forbidden:
            assert fw not in html_text, \
                f"'{text}' 不应出现 '{fw}': {html_text[:500]}"


# ═══════════════════════════════════════════════════════════
# CASE-COPY-002: 明确排尿异常 → 暂停调理 + 去医院检查
# ═══════════════════════════════════════════════════════════

def test_copy002_clear_urinary_red_flag():
    """明确排尿异常 → P0 blocked + stop_current_service，不得含诊断"""
    # 使用匹配 _P0_CRITICAL 的关键词
    data = _assist("腰痛，大小便失控")
    perm = data.get("service_permission", "")
    severity = data.get("red_flag_severity", "")
    stop = data.get("stop_current_service", False)

    # 应为 hard blocked
    assert severity == "hard", f"排尿失控应 hard, got {severity}"
    assert perm == "blocked", f"排尿失控应 blocked, got {perm}"
    assert stop is True, f"hard 应 stop_current_service=True, got {stop}"

    # 不得包含诊断结论（检查 customer_card）
    html = _visible_text(data)
    diagnosis_terms = ["马尾综合征", "马尾神经受压", "确诊", "诊断结果"]
    for dt in diagnosis_terms:
        assert dt not in html, f"不应出现诊断术语 '{dt}': {html[:300]}"

    # 不得出现后台术语在顾客可见文本中
    assert "高危" not in html, f"不应出现'高危': {html[:300]}"


# ═══════════════════════════════════════════════════════════
# CASE-COPY-003: 模糊排尿 → pending_question + 不直接阻断
# ═══════════════════════════════════════════════════════════

def test_copy003_vague_urinary_is_pending():
    """模糊表达'小便不太好' → pending_question，不直接显示阻断文案"""
    data = _assist("腰痛，小便不太好")
    html = _visible_text(data)
    severity = data.get("red_flag_severity", "")
    perm = data.get("service_permission", "")

    # 应为 pending_question（severity=pending 或 perm=""）
    is_pending = (severity == "pending") or (perm == "" or perm is None)
    assert is_pending, f"模糊排尿应进入 pending_question, got severity={severity}, perm={perm}"

    # 不得直接显示"请暂停调理并尽快去医院"
    assert "请暂停调理并尽快去医院" not in html, \
        f"模糊表达不应直接阻断: {html[:500]}"

    # 应显示继续确认
    has_confirm = ("确认" in html) or ("补充" in html)
    assert has_confirm, f"应显示需要确认的提示: {html[:300]}"


# ═══════════════════════════════════════════════════════════
# CASE-COPY-004: P0 + blocked → 不引导咨询门店技师
# ═══════════════════════════════════════════════════════════

def test_copy004_p0_blocked_no_store_advice():
    """P0 + blocked 不得显示'建议咨询门店技师'及可操作文案"""
    data = _assist("腰痛，大小便失控")
    perm = data.get("service_permission", "")
    severity = data.get("red_flag_severity", "")

    assert perm == "blocked", f"hard 应 blocked, got {perm}"
    assert severity == "hard", f"应 hard, got {severity}"

    # 验证 PolicyDecision 字段
    assert data.get("stop_current_service") is True, "hard should stop current service"
    assert data.get("need_retriage") is True, "hard should need retriage"

    # customer_card safety_message 不应鼓励继续服务
    cc = data.get("customer_card", {})
    safety = cc.get("safety_message", "")
    forbidden = ["可继续服务", "可先试一试", "可以安排", "咨询门店技师"]
    for fw in forbidden:
        assert fw not in safety, \
            f"P0 blocked safety_message 不应出现 '{fw}': {safety}"


# ═══════════════════════════════════════════════════════════
# CASE-COPY-005: P1 + blocked → 不引导咨询门店技师
# ═══════════════════════════════════════════════════════════

def test_copy005_p1_blocked_no_operation_advice():
    """P1 + blocked 不得显示操作建议及咨询门店技师"""
    # P1 blocked 场景: 走路不稳 + 进行性无力，无facts
    data = _assist("腰痛，走路不稳，越来越无力")
    html = _visible_text(data)
    perm = data.get("service_permission", "")
    severity = data.get("red_flag_severity", "")

    # 应为 blocked 或 pending（取决于关键词匹配）
    # 如果 blocked: 验证无操作建议
    if perm == "blocked":
        assert "咨询门店技师" not in html, \
            f"P1 blocked 不应建议咨询门店技师: {html[:500]}"
        assert "可继续服务" not in html
        assert "可先试一试" not in html

    # P1 + limited: 应显示 gentle 限制
    if perm == "limited":
        has_limit = ("轻柔" in html) or ("舒缓" in html) or ("注意" in html)
        assert has_limit, f"P1 limited 应提示 gentle: {html[:300]}"


# ═══════════════════════════════════════════════════════════
# CASE-COPY-006: P2 + allowed → 可显示服务但不得"无风险"
# ═══════════════════════════════════════════════════════════

def test_copy006_p2_allowed_no_risk_free():
    """P2 + allowed 可显示门店服务建议，但不得出现'无风险'"""
    data = _assist("腰痛，晚上睡觉的时候更疼")
    html = _visible_text(data)

    # 不得出现"无风险"
    assert "无风险" not in html, f"P2 allowed 不应出现'无风险': {html[:300]}"

    # 应为 allowed 权限
    perm = data.get("service_permission")
    assert perm in ("allowed", None), f"soft 应 allowed, got {perm}"


# ═══════════════════════════════════════════════════════════
# CASE-COPY-007: 全部状态均不暴露后台术语
# ═══════════════════════════════════════════════════════════

def test_copy007_no_backend_terms_in_customer():
    """客户可见文本不得包含内部术语"""
    data = _assist("腰痛", facts={"bowel_bladder_abnormality": True})
    html = _visible_text(data)
    backend_terms = ["P0", "P1", "P2", "red_flag", "severity",
                     "service_permission", "node_id", "graph_scope",
                     "TriageRule", "RedFlagEvidence"]
    for term in backend_terms:
        assert term not in html, f"客户端不应泄漏 '{term}': {html[:300]}"
