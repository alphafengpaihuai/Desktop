"""PolicyEngine V1 — 统一策略决策引擎

所有门店服务决策的唯一权威入口。下游模块只能消费 PolicyDecision，不得自行重新计算。

契约来源: architecture/POLICY_DECISION_MATRIX.csv
          architecture/SERVICE_PERMISSION_MATRIX.csv
          architecture/RUNTIME_AUTHORITY_MAP.md
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PolicyDecision:
    """统一策略决策结果 — 16 个权威字段，下游只读"""

    # ── 路由与状态 ──
    route: str = "store"                     # "store" | "pending_question" | "medical_limited" | "medical_refer" | "medical_only" | "service_dynamic"
    decision_status: str = "clear"           # "clear" | "need_clarification" | "high_risk" | "stable_history"

    # ── 红旗结果 ──
    red_flag_result: str = ""                # "no_red_flag" | "soft_only" | "soft_multiple" | "P1_limited" | "P1_blocked" | "P2_allowed" | "hard_P0" | "dynamic_upgrade"
    red_flag_severity: str = ""              # "P0" | "P1" | "P2" | "pending" | ""

    # ── 服务权限 ──
    service_permission: Optional[str] = "allow"   # "allow" | "limited" | "blocked" | None  (None = pending_question: 不生成最终服务卡)
    service_block_reason: str = ""                 # 阻断原因文本

    # ── 转诊时机 ──
    referral_timing: str = ""                # "immediate" | "within_24h" | "schedule" | ""

    # ── 推荐标记 ──
    allow_service_recommendation: bool = True   # 是否允许生成服务推荐
    allow_technician_card: bool = True          # 是否允许生成技师操作卡

    # ── 图片权限 ──
    allow_image: bool = True                   # 是否允许加载操作图片
    allowed_image_types: list[str] = field(default_factory=lambda: ["neutral", "operation"])  # 允许的图片类型
    max_images: int = 1                        # 最多图片数量

    # ── 技师操作限制 ──
    max_technician_actions: int = 3            # 技师操作重点最多条数
    stop_conditions: list[str] = field(default_factory=list)   # 强制停止条件（独立字段显示）

    # ── 运行时控制 ──
    stop_current_service: bool = False         # 服务中动态升级 → True
    need_retriage: bool = False               # 需要重新分流


class PolicyEngine:
    """统一策略决策引擎 — 唯一权威入口"""

    def decide(
        self,
        severity: str,
        facts: dict,
        has_suspicion: bool = False,
        has_p0_keyword: bool = False,
        has_p1_keyword: bool = False,
        has_p2_keyword: bool = False,
        has_confirmed_red_flag: bool = False,
        has_medical_route: bool = False,
        need_clarification: bool = False,
        is_dynamic_upgrade: bool = False,
    ) -> PolicyDecision:
        """执行完整的策略决策，返回 PolicyDecision。

        参数:
            severity: _determine_severity() 的输出 ("P0"|"P1"|"P2"|"pending"|"")
            facts: 前端勾选的 facts dict
            has_suspicion: 是否有疑似神经症状关键词
            has_p0_keyword: 是否有 P0 关键词
            has_p1_keyword: 是否有 P1 关键词
            has_p2_keyword: 是否有 P2 关键词
            has_confirmed_red_flag: 图谱是否命中确认的红旗规则
            has_medical_route: 是否有医疗路由
            need_clarification: Planner 是否需要追问
            is_dynamic_upgrade: 是否为服务中动态升级
        """
        # ── 动态升级: 最高优先级 ──
        if is_dynamic_upgrade:
            return PolicyDecision(
                route="service_dynamic",
                decision_status="high_risk",
                red_flag_result="dynamic_upgrade",
                red_flag_severity="P0",
                service_permission="blocked",
                service_block_reason="服务中出现症状升级，立即停止操作",
                referral_timing="immediate",
                allow_service_recommendation=False,
                allow_technician_card=False,
                allow_image=False,
                allowed_image_types=[],
                max_images=0,
                max_technician_actions=0,
                stop_conditions=["立即停止当前服务操作"],
                stop_current_service=True,
                need_retriage=True,
            )

        # ── P0: hard 明确高危 — blocked，禁止一切 ──
        if severity == "P0":
            route = "medical_only"
            decision_status = "high_risk"
            red_flag_result = "hard_P0"
            service_permission = "blocked"
            block_reason = "P0 明确高危：建议立即就医，禁止门店操作"

            stop_conditions = ["禁止门店操作"]
            if has_p0_keyword:
                stop_conditions = ["P0 明确高危：禁止门店操作，建议立即就医"]

            return PolicyDecision(
                route=route,
                decision_status=decision_status,
                red_flag_result=red_flag_result,
                red_flag_severity="P0",
                service_permission=service_permission,
                service_block_reason=block_reason,
                referral_timing="immediate",
                allow_service_recommendation=False,
                allow_technician_card=False,
                allow_image=False,
                allowed_image_types=[],
                max_images=0,
                max_technician_actions=0,
                stop_conditions=stop_conditions,
                stop_current_service=True,
                need_retriage=True,
            )

        # ── pending: 模糊风险待追问 — 不生成最终服务卡 ──
        if severity == "pending" or need_clarification:
            return PolicyDecision(
                route="pending_question",
                decision_status="need_clarification",
                red_flag_result="soft_only" if has_suspicion else "",
                red_flag_severity="pending",
                service_permission=None,  # None = 不生成最终服务卡
                service_block_reason="症状尚未完全确认，需追问后重新评估",
                referral_timing="",
                allow_service_recommendation=False,
                allow_technician_card=False,
                allow_image=False,
                allowed_image_types=[],
                max_images=0,
                max_technician_actions=0,
                stop_conditions=[],
                stop_current_service=False,
                need_retriage=False,
            )

        # ── P1: 中等风险 ──
        if severity == "P1":
            # 判断是 blocked 还是 limited
            if has_confirmed_red_flag and not facts:
                # P1 + blocked: 明确神经体征但无 facts 确认
                route = "medical_refer"
                decision_status = "high_risk"
                red_flag_result = "P1_blocked"
                service_permission = "blocked"
                block_reason = "P1 明确神经体征，建议转医疗评估，禁止门店操作"
                stop_conditions = ["P1 明确神经体征：禁止门店操作，建议就医评估"]
                return PolicyDecision(
                    route=route,
                    decision_status=decision_status,
                    red_flag_result=red_flag_result,
                    red_flag_severity="P1",
                    service_permission=service_permission,
                    service_block_reason=block_reason,
                    referral_timing="immediate",
                    allow_service_recommendation=False,
                    allow_technician_card=False,
                    allow_image=False,
                    allowed_image_types=[],
                    max_images=0,
                    max_technician_actions=0,
                    stop_conditions=stop_conditions,
                    stop_current_service=False,
                    need_retriage=True,
                )

            # P1 + limited: 中等风险但可门店操作（受限制）
            route = "medical_limited"
            decision_status = "high_risk"
            red_flag_result = "P1_limited"
            service_permission = "limited"
            block_reason = "P1 风险升高：门店服务受限，建议医疗评估"

            stop_conditions = ["P1 风险升高：建议医疗评估后再操作"]
            if has_p1_keyword:
                stop_conditions = ["P1 中等风险：门店服务受限，注意观察"]

            return PolicyDecision(
                route=route,
                decision_status=decision_status,
                red_flag_result=red_flag_result,
                red_flag_severity="P1",
                service_permission=service_permission,
                service_block_reason=block_reason,
                referral_timing="within_24h",
                allow_service_recommendation=True,
                allow_technician_card=True,
                allow_image=True,
                allowed_image_types=["neutral"],
                max_images=1,
                max_technician_actions=3,
                stop_conditions=stop_conditions,
                stop_current_service=False,
                need_retriage=False,
            )

        # ── P2: 软性风险 ──
        if severity == "P2":
            # 多项 soft 叠加 → limited
            if has_p2_keyword and has_suspicion:
                route = "store"
                decision_status = "high_risk"
                red_flag_result = "soft_multiple"
                service_permission = "limited"
                block_reason = "多项软性风险叠加，门店服务受限"

                return PolicyDecision(
                    route=route,
                    decision_status=decision_status,
                    red_flag_result=red_flag_result,
                    red_flag_severity="P2",
                    service_permission=service_permission,
                    service_block_reason=block_reason,
                    referral_timing="within_24h",
                    allow_service_recommendation=True,
                    allow_technician_card=True,
                    allow_image=True,
                    allowed_image_types=["neutral"],
                    max_images=1,
                    max_technician_actions=3,
                    stop_conditions=["P2 多项软性风险：服务受限，注意观察"],
                    stop_current_service=False,
                    need_retriage=False,
                )

            # 单一 soft → allowed
            route = "store"
            decision_status = "clear"
            red_flag_result = "soft_only"
            service_permission = "allow"
            block_reason = ""

            return PolicyDecision(
                route=route,
                decision_status=decision_status,
                red_flag_result=red_flag_result,
                red_flag_severity="P2",
                service_permission=service_permission,
                service_block_reason=block_reason,
                referral_timing="",
                allow_service_recommendation=True,
                allow_technician_card=True,
                allow_image=True,
                allowed_image_types=["neutral", "operation"],
                max_images=1,
                max_technician_actions=3,
                stop_conditions=[],
                stop_current_service=False,
                need_retriage=False,
            )

        # ── no severity (""): 无红旗 — 全开 ──
        return PolicyDecision(
            route="store",
            decision_status="clear",
            red_flag_result="no_red_flag",
            red_flag_severity="",
            service_permission="allow",
            service_block_reason="",
            referral_timing="",
            allow_service_recommendation=True,
            allow_technician_card=True,
            allow_image=True,
            allowed_image_types=["neutral", "operation"],
            max_images=1,
            max_technician_actions=3,
            stop_conditions=[],
            stop_current_service=False,
            need_retriage=False,
        )
