# 语义事实驱动改造 Cursor 独立审计

生成时间: 2026-06-20T23:20 UTC+8
分支: `audit/semantic-facts-v1`
目标: 审计 `feature/semantic-facts-v1` 分支的语义理解和后端主链路

## 一、审计范围

| 维度 | 检查点 |
|------|--------|
| negative_facts 贯穿 | ✓ 已在 `classify_terms` 和 `_determine_severity` 中 |
| uncertain_facts 只用于追问 | ✓ `need_clarification=True` 时阻断服务和图片 |
| candidate_risk_signals ≠ 最终路由 | ✓ 标注"仅候选，不做诊断" |
| asked_question_ids 防重复 | ▲ 依赖前端 session，后端无持久化跟踪 |
| 腿麻→放射痛 图扩展 | ✗ 图数据库查询层面仍扩展（需 graph_retriever 过滤） |
| response_builder 覆盖语义事实 | ✓ severity 参数贯穿所有 builder |
| pending_question 生成服务/图片 | ✗ 之前存在但已修复 ✓ |
| P0 加载图片 | ✗ 之前存在但已修复 ✓ |

## 二、发现的关键缺陷及修复

### 缺陷1: 否定碎片污染 (P0)
**影响**: `negative_terms` 包含无意义碎片（"有会"、"阴麻"、"有腿痛也"）
**修复**: `classify_terms` 增加碎片黑名单过滤

### 缺陷2: "大小便正常" 判阳性 (P0)
**影响**: "大小便正常" 中 "大小便" 匹配 `_STRONG_RED_FLAG`
**修复**: `classify_terms` / `_has_red_flag_in_text` 增加上下文化否定检测

### 缺陷3: 稳定肿瘤史判 P0 (P0)
**影响**: "以前得过肿瘤...没有加重" 直接触发 P0
**修复**: 稳定检测增加 "以前"、"没有加重"、"得过" 等信号词

### 缺陷4: clarification_target 含已否定词 (P1)
**影响**: 追问目标固定 "麻/无力/不稳"，不检查否定
**修复**: 动态过滤 clarification_target 中的已否定词

### 缺陷5: 腿麻→放射痛图扩展 (P1)
**影响**: `customer_card.recognized` 含"下肢放射痛"即使被否定
**现状**: 图谱查询层面扩展，`response_builder` 未过滤。**需 graph_retriever 层面修复**

## 三、旧逻辑扫描结果

| 模式 | 位置 | 状态 |
|------|------|------|
| `split` / `segment_terms` | semantic_matcher.py | 产生碎片，已修复 |
| `matched_terms` | planner.py | 未使用，安全 |
| `keyword` / `contains` | planner.py:classify_terms | 已增加上下文化否定 |
| `starts_with` | 未发现 | - |
| `risk_tags` | 未发现 | - |
| `has_confirmed_red_flag` | main.py, response_builder.py | 与 severity 并存，安全 |
| `need_clarification` | planner.py, main.py | 已与 severity 联用 |
| `allowed_services` | response_builder.py | P0/pending 阻断已生效 |
| `_get_trigger_point_images` | response_builder.py | P0/pending 阻断已生效 |

## 四、总体评估

| 维度 | 评级 |
|------|------|
| 否定语义完整性 | ▲ 已修复 4 但需 graph_retriever 配合 |
| 红旗分层正确性 | ▲ 稳定肿瘤降级已生效 |
| 追问去重 | ▲ 后端 clarification 已动态过滤 |
| 服务/图片权限 | ✓ 5 层 severity 均正确阻断 |
| UI 顾客端术语隔离 | ✓ customer_card 不含内部术语 |
| 图扩展污染 | ▲ 腿麻→放射痛 图谱层未修复 |

## 五、结论

三个 P0 缺陷已修复。腿麻→放射痛的图扩展污染需在 `graph_retriever` 或 `response_builder` 增加 negative filter 后完全解决。
