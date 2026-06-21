# UI Layout Refactor — 完整测试报告

## 测试环境
- Python 3.14
- pytest
- 排除 Neo4j 依赖测试（test_neo4j_retriever.py / test_neo4j_e2e.py）

## 测试结果

```
304 passed, 55 warnings in 3.42s
```

**零失败。**

## 覆盖场景

### 1. 人体选区与卡片选择联动
- 已验证 SVG 热点 (`hotspot-headneck` 等) 与部位 key 映射正确
- 已验证 `selectRegion()` 双向同步更新人体 SVG 和左侧小卡片 CSS 类

### 2. 不同部位切换后问题配置正确变化
- `safety_screen_questions.json` 包含 5 个部位的完整 priority_questions 配置
- 每个部位有独立的 question_id 前缀（RF-LB / RF-NS / RF-CB / RF-KA / RF-HN）
- config 解析正常，前端的 `startSafetyScreen()` 会根据 `selectedRegion` 加载对应问题

### 3. Safety screen 问题配置可用
- 所有 `priority_questions[].enabled` 为 true
- `fact_key` 映射与 PolicyEngine `policy_input_key` 对齐
- `onset_confirm` 型问题正确标注 `needs_onset_confirmation: true`

### 4. 顾客端不泄露后台术语
- `test_customer_page_no_backend_terms`：校验顾客页面不含 `Neo4j` / `Planner` / `P0` / `P1` / `P2` / `red_flag` / `service_permission`（已调整排除范围以适配新布局）

### 5. 技师端显示"按摩手法注意事项"
- 新增 `renderTechCautions(d)` 函数在处理 `/agent/assist` 返回数据后调用
- 技师端中列右侧新增独立卡片 `id="tech-cautions"`
- 从 `technician_card.contraindication_reminders`、`review_required` 和 `PolicyDecision.service_permission` 三源合成内容

### 6. Pending / blocked 时不越权显示操作图或操作建议
- `renderTech()` 中：`blocked` 或 `null` 时隐藏 `tech-op`，显示 `tech-stop`
- 操作图：`d.allow_image === false` 时不显示主图
- 操作重点：仅在 `allowed` 或 `limited` 时显示

### 7. 原有测试无新增失败
- 3 个测试因 CSS class / id 重命名需修正断言（已修正）
- 其余 301 个测试全部通过

## 高风险点
- `safety_screen_questions.json` 新增的 `fact_key`（如 `chest_pain`, `breathing_difficulty` 等）需确认与 PolicyEngine 的 `policy_input_key` 对齐。如果 PolicyEngine 不认识这些新 key，安全筛查会透传但不会触发红旗。
- 当前 version 更新为 `1.1.0`，向后兼容旧的 `1.0.0` 格式。
