# Runtime Authority Recheck — Question Config V1.2

## 权威边界

| 职责 | 负责模块 | 说明 |
|------|----------|------|
| 事实归一 | `canonical_fact_registry` | 唯一事实定义与别名解析 |
| candidate_risk_signal 生成 | `/safety-screen` endpoint | HARD_FACT_KEYS + ONSET_CONFIRM_KEYS 匹配 |
| route 决定 | `PolicyEngine.decide()` | 唯一路由决策者 |
| service_permission 决定 | `PolicyEngine.decide()` | `_policy_to_contract(engine.decide())` |
| referral_timing 决定 | `PolicyEngine.decide()` | contract 中 referral_timing |
| stop_current_service 决定 | `PolicyEngine.decide()` | contract 中 stop_current_service |
| need_retriage 决定 | `PolicyEngine.decide()` | contract 中 need_retriage |
| allow_technician_card 决定 | `PolicyEngine.decide()` | contract 中 allow_technician_card |
| allow_image 决定 | `PolicyEngine.decide()` | contract 中 allow_image |

## HARD_FACT_KEYS / ONSET_CONFIRM_KEYS 角色

**仅用于**:
- 规范化: 将原始 fact_key 分类为 hard/onset
- 候选风险标记: 标记哪些事实需要进一步处理
- 追问需求判断: onset 需二次确认

**不得用于**:
- 直接形成最终 route
- 直接形成 service_permission
- 替代 PolicyEngine.decide()

## 与 canonical_fact_registry 的关系

- `HARD_FACT_KEYS` = 生产运行时硬编码集合
- `canonical_fact_registry` = 候选 V1.2 完整注册表
- V1.3 计划: 从 registry 动态加载 hard/onset 分类
