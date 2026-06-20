# 语义事实改造 最终发布 字段契约

版本: semantic-facts-v1-rc1

## NormalizedInput 字段 (Planner→Executor)

| 字段 | 类型 | 来源 | 说明 |
|------|------|------|------|
| positive_terms | list[str] | classify_terms() | 用户明确描述的正向症状词 |
| negative_terms | list[str] | classify_terms() | 用户明确否定的词(含碎片过滤) |
| ambiguous_terms | list[str] | classify_terms() | 模糊词 |
| facts | dict | 前端checkboxes | 结构化安全事实 |
| red_flag_severity | str | _determine_severity() | P0/P1/P2/pending/"" |

## AgentAssistResponse 字段 (API→前端)

| 字段 | 类型 | 说明 | 何时为空/默认值 |
|------|------|------|-----------------|
| red_flag_severity | str | P0/P1/P2/pending/"" | ""=无风险 |
| service_permission | str | blocked/limited/allow | P0→blocked, P1→limited |
| referral_timing | str | immediate/within_24h/"" | P0→immediate, P1→within_24h |
| allow_image | bool | P0/pending→False | True=可加载 |
| stop_current_service | bool | 服务中动态升级 | 当前False(保留) |
| need_retriage | bool | 需重新分诊 | 当前False(保留) |

## 各层级字段权限

### Planner 层: LLM/确定性
- 输入: text, facts
- 输出: NormalizedInput (含 severity)
- LLM 不决定 P0/P1/P2 (severity由确定性规则计算)
- LLM 只抽取语义事实

### Executor 层: Agent执行器
- 输入: NormalizedInput
- 输出: 图谱检索结果
- 不变

### Engine 层: KnowledgeEngine
- 输入: text, facts, trace
- 输出: merged retrieval
- 不变

### Safety 层: SafetyValidator
- 输入: retrieval output
- 输出: validated + warnings
- 不变

### Builder 层: ResponseBuilder
- 输入: NormalizedInput, retrieval, severity
- 输出: CustomerCard, TechnicianCard, route_summary
- P0/pending: 不出服务/图片
- P1: limited服务
- technician_card: ≤3 review/structures, ≤1 image

### 前端层: index.html
- 顾客卡不含 P0/P1/P2/red_flag/service_permission/node_id
- 审计Tab 展示 已确认/已排除/仍需确认/追问原因/服务状态
