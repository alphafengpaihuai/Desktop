# UI_V2 完整回归报告

## 测试环境
- Python: 3.14.2
- pytest: 9.1.1
- FastAPI: latest
- Neo4j: Docker (yikang-neo4j)

## 回归测试结果

### 既有非 Neo4j 测试（109 项）

| 测试文件 | 测试数 | 通过 | 失败 |
|---------|--------|------|------|
| test_agent_planner.py | 21 | 21 | 0 |
| test_semantic_fact_extraction.py | 8 | 8 | 0 |
| test_negation_propagation.py | 14 | 14 | 0 |
| test_dynamic_question_dedup.py | 9 | 9 | 0 |
| test_graph_polarity.py | 9 | 9 | 0 |
| test_card_image_permission.py | 9 | 9 | 0 |
| test_agent_executor.py | 11 | 11 | 0 |
| test_semantic_matcher.py | 5 | 5 | 0 |
| test_demo_page.py | 9 | 9 | 0 |
| test_demo_cases.py | 7 | 7 | 0 |
| test_agent_assist_api.py | 12 | 12 | 0 |
| **小计** | **109** | **109** | **0** |

### 新增 UI V2 测试（25 项）

| 测试文件 | 测试数 | 通过 | 失败 |
|---------|--------|------|------|
| test_ui_v2_modes.py | 14 | 14 | 0 |
| test_ui_v2_scenarios.py | 11 | 11 | 0 |
| **小计** | **25** | **25** | **0** |

### 烟雾测试（8 项）

| 场景 | 状态 |
|------|------|
| SMOKE-01: 腰痛腿麻无力 | ✅ |
| SMOKE-02: 小便不太好 | ✅ |
| SMOKE-03: 新发尿潴留 P0 | ✅ |
| SMOKE-04: 无红旗 | ✅ |
| SMOKE-05: 进行性无力 | ✅ |
| SMOKE-06: 长期腿麻稳定 | ✅ |
| SMOKE-07: 肿瘤史稳定 | ✅ |
| SMOKE-08: 肿瘤史加重 | ✅ |

### 新增测试用例类型覆盖

| 测试类型 | 覆盖情况 |
|---------|---------|
| 顾客/技师/研发三模式存在性 | ✅ test_ui_v2_modes.py |
| 中性图和操作图权限 | ✅ test_ui_v2_scenarios.py |
| pending_question 图片测试 | ✅ test_ui_v2_scenarios.py |
| P0 图片阻断测试 | ✅ test_ui_v2_scenarios.py |
| 最多 1 图测试 | ✅ test_ui_v2_scenarios.py |
| 技师卡最多 3 条测试 | ✅ test_ui_v2_scenarios.py |
| 顾客端后台术语隔离测试 | ✅ test_ui_v2_modes.py |

## 总计

| 类别 | 数量 | 通过 | 通过率 |
|------|------|------|--------|
| 既有非 Neo4j 测试 | 109 | 109 | 100% |
| 新增 UI V2 测试 | 25 | 25 | 100% |
| 烟雾测试 | 8 | 8 | 100% |
| **总计** | **142** | **142** | **100%** |

## 结论
所有 142 项测试全部通过，0 失败，0 错误。语义事实抽取、否定传播、红旗分层、路由逻辑均未被修改，原有 109 项测试行为完全一致。
