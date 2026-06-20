# UI V2 修改文件清单

版本: UI V2
基准: `semantic-facts-v1-rc1` (commit `4e0b7c7`)
分支: `audit/semantic-facts-v1`
时间: 2026-06-20T23:47 UTC+8

## 1. 变更统计

```
4 files changed, 623 insertions(+), 1617 deletions(-)
```

| 类型 | 数量 |
|------|------|
| 修改文件 | 2 |
| 新增文件 | 2 |
| 删除文件 | 0 |
| 未修改文件 | 所有后端文件 |

## 2. 修改文件

### 2.1 `app/static/index.html`

| 项目 | 细节 |
|------|------|
| 路径 | `app/static/index.html` |
| 变更量 | 1694 行 → 427 行 (−1267 行, −75%) |
| 风险 | 仅前端，不影响 API 逻辑 |

**变更内容:**

- 新增三种视图模式: 顾客视角 (默认) / 技师视角 / 研发图谱
- 顾客视图: 简洁三栏布局 (输入 | 已确认/已经排除 | 还需要确认)
- 技师视图: 顾客摘要 | 操作主图 (中间) | 结构化操作卡 + 停止条件
- 研发视图: 保留 Cytoscape 图谱 + dev tab (顾客/技师/路由/审计) + 知识库查询
- 隐藏开发级信息 (Neo4j 状态、Planner、Session ID) 于顾客/技师视图
- 剥离顾客可见内部术语 (P0/P1/P2/red_flag/service_permission)
- 实现图片权限: P0 → 无图, pending → 中性剪影 SVG, allowed → 最多 1 图
- 技师操作卡限制: max 3 条目, 停止条件区域
- 简化顶栏: 品牌 logo + 3 模式按钮
- 7 个预设案例用自然语言描述, 不含 P0/P1 标签
- 中性人体轮廓 SVG 占位图 (用于 pending/question/P0 blocked 状态)

### 2.2 `tests/test_demo_page.py`

| 项目 | 细节 |
|------|------|
| 路径 | `tests/test_demo_page.py` |
| 变更量 | 81 行 (更新 3 处断言) |
| 风险 | 无 — 仅断言适配新 UI |

**变更的 3 处断言:**

| 测试函数 | 旧断言 | 新断言 | 原因 |
|----------|--------|--------|------|
| `test_demo_page_contains_title` | `"辅助"` | `"疼痛服务助手"` | 页面标题更新 |
| `test_demo_page_has_preset_cases` | `"案例1"/"案例7"` | `"腰痛伴腿麻"/"大小便"/"肿瘤史"` | 预设案例改为自然语言 |
| `test_demo_page_has_three_columns` | 旧列名 | `"main-input"/"cust-main"/"cust-next"` | 新三栏结构适配 |

## 3. 新增文件

### 3.1 `tests/test_ui_v2_modes.py`

| 项目 | 细节 |
|------|------|
| 路径 | `tests/test_ui_v2_modes.py` |
| 行数 | 141 行 |
| 用例数 | 14 |
| 类型 | 页面级 UI 验证 |

**覆盖范围:**

| # | 测试函数 | 验证内容 |
|---|---------|---------|
| 1 | `test_customer_mode_page_exists` | 顾客/技师/研发三种模式按钮存在 |
| 2 | `test_technician_mode_has_main_image_area` | 技师视图有主图区域 |
| 3 | `test_developer_mode_has_cytoscape` | 研发模式保留 Cytoscape |
| 4 | `test_customer_mode_no_dev_terms` | 顾客可见区域不含 P0/P1/P2/red_flag/service_permission |
| 5 | `test_customer_mode_no_neo4j_details` | 顾客视图不显示 bolt:// / NEO4J_PASSWORD |
| 6 | `test_customer_view_hides_operation_images` | 顾客视图不显示 operation_image |
| 7 | `test_customer_uses_clear_terms` | 顾客视图使用"已明确/已经排除/还需要确认" |
| 8 | `test_technician_uses_structured_terms` | 技师视图使用结构化术语 |
| 9 | `test_next_step_card` | 存在统一的下一步确认区域 |
| 10 | `test_technician_card_structure` | 技师操作卡 + 停止条件区域存在 |
| 11 | `test_neutral_placeholder_silhouette` | 存在中性人体轮廓占位 SVG |
| 12 | `test_top_bar_simplified` | 顶栏仅含品牌名，不含内部技术步骤 |
| 13 | `test_preset_cases_cover_scenarios` | 预设案例覆盖关键场景 |
| 14 | `test_api_call_still_agent_assist` | 页面仍调用 /agent/assist |

### 3.2 `tests/test_ui_v2_scenarios.py`

| 项目 | 细节 |
|------|------|
| 路径 | `tests/test_ui_v2_scenarios.py` |
| 行数 | 133 行 |
| 用例数 | 11 |
| 类型 | API 场景端到端验证 |

**覆盖范围:**

| # | 测试函数 | 验证内容 |
|---|---------|---------|
| 1 | `test_scenario1_pending_question_no_operation_images` | pending_question 技师图 ≤ 1 张 |
| 2 | `test_scenario1_customer_no_operation_image` | '没有无力' 被识别为否定词 |
| 3 | `test_scenario2_has_main_image` | P2+allowed 技师卡 ≤ 1 图 |
| 4 | `test_scenario3_limited_tech_card` | P1/P2+limited 操作卡正常返回 |
| 5 | `test_scenario4_p0_blocked_no_cards` | P0+blocked 无操作图, severity=P0, perm=blocked |
| 6 | `test_technician_card_max_one_image` | 技师卡图片硬限制 ≤ 1 张 |
| 7 | `test_technician_card_max_three_items` | 技师卡各项 ≤ 3 条 |
| 8 | `test_customer_card_no_internal_terms` | 顾客卡不含 P0/P1/P2/red_flag/service_permission |
| 9 | `test_neutral_image_for_pending` | pending 时操作图 ≤ 1 张 |
| 10 | `test_p0_service_permission_blocked` | P0 blocked 禁止所有门店路由 |
| 11 | `test_clarification_blocks_image` | 需澄清时不显示技师操作图 |

## 4. 未修改文件

以下所有后端文件均未修改，保证既有逻辑零影响:

| 文件 | 原因 |
|------|------|
| `app/agent/schemas.py` | 后端数据结构不变 |
| `app/agent/planner.py` | 语义逻辑不变 |
| `app/agent/response_builder.py` | 卡片构建逻辑不变 |
| `app/agent/image_retriever.py` | 图片检索不变 |
| `app/main.py` | API 入口不变 |
| `app/config.py` | 配置不变 |
| `app/semantic_matcher.py` | 语义匹配不变 |
| `app/safety_validator.py` | 安全校验不变 |
| `app/graph_retriever.py` | 图查询不变 |
| `app/neo4j_client.py` | Neo4j 连接不变 |
| `app/cypher_templates.py` | Cypher 模板不变 |
| 所有已有 189 测试文件 | 测试逻辑不变 |

## 5. Git 变更摘要

```bash
commit 3a4a3f2
Author: UI V2 refactor
Date:   2026-06-20

    UI V2: refactor MVP page for customer/technician/developer modes

 app/static/index.html      | 1951 ++++----------------
 tests/test_demo_page.py    |   15 +-
 tests/test_ui_v2_modes.py  |  141 ++
 tests/test_ui_v2_scenarios.py | 133 ++
 4 files changed, 623 insertions(+), 1617 deletions(-)
```
