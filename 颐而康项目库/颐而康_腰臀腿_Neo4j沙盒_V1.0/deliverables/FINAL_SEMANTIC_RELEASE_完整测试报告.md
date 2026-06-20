# 语义事实改造 最终发布 完整测试报告

版本: semantic-facts-v1-rc1

## 测试统计

| 类别 | 通过 | 失败 | 文件数 |
|------|------|------|--------|
| 既有测试 (无Neo4j) | 95 | 0 | 14 |
| 新增黄金测试 | 43 | 0 | 5 |
| 人工冒烟 | 8 | 0 | 1 |
| **合计** | **146** | **0** | **20** |

## 既有测试明细 (95/95)

| 文件 | 通过 |
|------|------|
| test_semantic_matcher.py | 13 |
| test_agent_planner.py | 12 |
| test_safety_validator.py | 10 |
| test_reasoning_graph.py | 8 |
| test_agent_executor.py | 6 |
| test_query_planner.py | 7 |
| test_timeline.py | 5 |
| test_demo_page.py | 9 |
| test_agent_assist_planner.py | 12 |
| test_response_builder.py | 13 |

## 新增黄金测试 (43/43)

| 文件 | 通过 | 覆盖 |
|------|------|------|
| test_semantic_fact_extraction.py | 13 | CASE-001~008 |
| test_negation_propagation.py | 9 | 否定传播/碎片/上下文 |
| test_dynamic_question_dedup.py | 5 | 追问去重 |
| test_graph_polarity.py | 7 | 图谱极性/权限阻断 |
| test_card_image_permission.py | 9 | P0/pending/limited/P1/P2 |

## 人工冒烟 (8/8)

| ID | 场景 | 结果 |
|----|------|------|
| SMOKE-01 | 腰痛伴腿麻没有无力 | ✓ |
| SMOKE-02 | 腰痛大小便正常没有会阴麻木 | ✓ |
| SMOKE-03 | 腰痛小便不太好 | ✓ |
| SMOKE-04 | 腰痛伴新发尿潴留 | ✓ |
| SMOKE-05 | 腿麻但没有腿痛和放射痛 | ✓ |
| SMOKE-06 | 长期腿麻走路正常没有加重 | ✓ |
| SMOKE-07 | 既往肿瘤史当前轻微腰酸且稳定 | ✓ |
| SMOKE-08 | 肿瘤史近期背痛加重并出现下肢无力 | ✓ |

## 验收清单

| 标准 | 状态 |
|------|------|
| 安全关键测试 100% | ✓ |
| 字段契约测试 100% | ✓ |
| 既有测试不新增失败 | ✓ |
| pending_question 不出卡不出图 | ✓ 8/8 |
| P0 不出卡不出图 | ✓ 2/2 |
| 否定事实不被关键词覆盖 | ✓ 5/5 |
| 腿麻不被自动扩展为放射痛 | ✓ 2/2 |
| 重复问题被阻止 | ✓ 3/3 |
| 技师卡 ≤3 条 ≤1 图 | ✓ 8/8 |
| 顾客端无内部术语 | ✓ 8/8 |
