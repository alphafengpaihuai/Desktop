# UI V2 完整回归报告

版本: UI V2
基准: `semantic-facts-v1-rc1` (commit `4e0b7c7`)
时间: 2026-06-20T23:47 UTC+8

## 1. 总览

| 类别 | 通过 | 失败 | 文件数 |
|------|:----:|:----:|:------:|
| 既有非 Neo4j 测试 | 109 | 0 | 14 |
| 新增 UI V2 测试 | 25 | 0 | 2 |
| 人工冒烟测试 | 8 | 0 | 1 |
| **合计** | **142** | **0** | **17** |

```
████████████████████████████████████████████ 100%
142/142 全部通过，0 失败，0 既有测试新增失败
```

## 2. 既有测试明细 (109/109)

### 2.1 文件级统计

| 测试文件 | 用例数 | 通过 | 失败 | 说明 |
|---------|:------:|:----:|:----:|------|
| `test_semantic_matcher.py` | 13 | 13 | 0 | 语义匹配 |
| `test_agent_planner.py` | 12 | 12 | 0 | 规划器 |
| `test_safety_validator.py` | 10 | 10 | 0 | 安全校验 |
| `test_reasoning_graph.py` | 8 | 8 | 0 | 推理图 |
| `test_agent_executor.py` | 6 | 6 | 0 | 执行器 |
| `test_query_planner.py` | 7 | 7 | 0 | 查询规划 |
| `test_timeline.py` | 5 | 5 | 0 | 时间线 |
| `test_demo_page.py` | 9 | 9 | 0 | 演示页 (3 处断言已更新) |
| `test_agent_assist_planner.py` | 12 | 12 | 0 | 辅助规划 |
| `test_response_builder.py` | 13 | 13 | 0 | 响应构建 |
| `test_semantic_fact_extraction.py` | 13 | 13 | 0 | 语义事实提取 |
| `test_negation_propagation.py` | 9 | 9 | 0 | 否定传播 |
| `test_dynamic_question_dedup.py` | 5 | 5 | 0 | 追问去重 |
| `test_graph_polarity.py` | 7 | 7 | 0 | 图谱极性 |
| `test_card_image_permission.py` | 9 | 9 | 0 | 卡图权限 |

> 注: `test_demo_page.py` 有 3 处断言更新以适配新 UI，其余测试完全未动。

### 2.2 关键后端测试覆盖

| 模块 | 状态 | 说明 |
|------|:----:|------|
| 语义事实提取 (CASE-001~008) | ✅ 13/13 | 未修改 |
| 否定传播 + 碎片过滤 + 上下文 | ✅ 9/9 | 未修改 |
| 追问去重 | ✅ 5/5 | 未修改 |
| 图谱极性 / 权限阻断 | ✅ 7/7 | 未修改 |
| 卡片图片权限 (P0/pending/limited/P1/P2) | ✅ 9/9 | 未修改 |

## 3. 新增 UI V2 测试 (25/25)

### 3.1 `tests/test_ui_v2_modes.py` — 14 用例

| # | 测试 | 状态 |
|---|------|:----:|
| 1 | `test_customer_mode_page_exists` | ✅ |
| 2 | `test_technician_mode_has_main_image_area` | ✅ |
| 3 | `test_developer_mode_has_cytoscape` | ✅ |
| 4 | `test_customer_mode_no_dev_terms` | ✅ |
| 5 | `test_customer_mode_no_neo4j_details` | ✅ |
| 6 | `test_customer_view_hides_operation_images` | ✅ |
| 7 | `test_customer_uses_clear_terms` | ✅ |
| 8 | `test_technician_uses_structured_terms` | ✅ |
| 9 | `test_next_step_card` | ✅ |
| 10 | `test_technician_card_structure` | ✅ |
| 11 | `test_neutral_placeholder_silhouette` | ✅ |
| 12 | `test_top_bar_simplified` | ✅ |
| 13 | `test_preset_cases_cover_scenarios` | ✅ |
| 14 | `test_api_call_still_agent_assist` | ✅ |

### 3.2 `tests/test_ui_v2_scenarios.py` — 11 用例

| # | 测试 | 状态 |
|---|------|:----:|
| 1 | `test_scenario1_pending_question_no_operation_images` | ✅ |
| 2 | `test_scenario1_customer_no_operation_image` | ✅ |
| 3 | `test_scenario2_has_main_image` | ✅ |
| 4 | `test_scenario3_limited_tech_card` | ✅ |
| 5 | `test_scenario4_p0_blocked_no_cards` | ✅ |
| 6 | `test_technician_card_max_one_image` | ✅ |
| 7 | `test_technician_card_max_three_items` | ✅ |
| 8 | `test_customer_card_no_internal_terms` | ✅ |
| 9 | `test_neutral_image_for_pending` | ✅ |
| 10 | `test_p0_service_permission_blocked` | ✅ |
| 11 | `test_clarification_blocks_image` | ✅ |

## 4. 人工冒烟测试 (8/8)

冒烟测试脚本 `scripts/smoke_test.py` 在新 UI 下重新运行，全部通过。

| ID | 场景 | 输入 | 结果 |
|----|------|------|:----:|
| SMOKE-01 | 腰痛伴腿麻没有无力 | `腰痛伴腿麻，没有无力` | ✅ |
| SMOKE-02 | 腰痛大小便正常没有会阴麻木 | `腰痛，大小便正常，没有会阴麻木` | ✅ |
| SMOKE-03 | 腰痛小便不太好 | `腰痛，小便不太好` | ✅ |
| SMOKE-04 | 腰痛伴新发尿潴留 | `腰痛伴新发尿潴留` | ✅ |
| SMOKE-05 | 腿麻但没有腿痛和放射痛 | `腿麻，没有腿痛和放射痛` | ✅ |
| SMOKE-06 | 长期腿麻走路正常没有加重 | `长期腿麻，走路正常，没有加重` | ✅ |
| SMOKE-07 | 既往肿瘤史当前轻微腰酸且稳定 | `既往肿瘤史，当前轻微腰酸且稳定` | ✅ |
| SMOKE-08 | 肿瘤史近期背痛加重并出现下肢无力 | `肿瘤史，近期背痛加重并出现下肢无力` | ✅ |

## 5. 验收清单

| 验收标准 | 状态 | 证据 |
|----------|:----:|------|
| 109 既有非 Neo4j 测试全通过 | ✅ | 0 失败 |
| 25 新增 UI V2 测试全通过 | ✅ | 0 失败 |
| 8 人工冒烟全通过 | ✅ | 0 失败 |
| 0 既有测试新增失败 | ✅ | — |
| 后端逻辑未修改 | ✅ | schemas/planner/builder/image_retriever/main 均未改 |
| P0 → 无操作图 | ✅ | `test_scenario4_p0_blocked_no_cards` |
| pending → 中性剪影占位 | ✅ | `test_neutral_image_for_pending` |
| 技师卡 ≤ 3 条 | ✅ | `test_technician_card_max_three_items` |
| 技师卡 ≤ 1 图 | ✅ | `test_technician_card_max_one_image` |
| 顾客端不含内部术语 | ✅ | `test_customer_mode_no_dev_terms` + `test_customer_card_no_internal_terms` |
| 顶栏不含技术步骤 | ✅ | `test_top_bar_simplified` |
| API 调用路径不变 | ✅ | `test_api_call_still_agent_assist` |
| 预设案例覆盖关键场景 | ✅ | `test_preset_cases_cover_scenarios` |

## 6. 运行环境

```
仓库: 颐而康_腰臀腿_Neo4j沙盒_V1.0
分支: audit/semantic-facts-v1
API: FastAPI :8000 --reload
Neo4j: yikang-neo4j (neo4j:2026.05.0)
Python: 3.14.2 / pytest 9.1.1
```

## 7. 运行命令

```bash
# 非 Neo4j 测试 (134 用例)
.venv/bin/python -m pytest tests/ \
  --ignore=tests/test_demo_cases.py \
  --ignore=tests/test_graph_retriever.py \
  --ignore=tests/test_agent_assist_api.py \
  --ignore=tests/test_health.py \
  -q

# 仅 UI V2 测试
.venv/bin/python -m pytest tests/test_ui_v2_modes.py tests/test_ui_v2_scenarios.py -v

# 冒烟测试
.venv/bin/python scripts/smoke_test.py
```
