# 语义事实改造 最终发布 修改文件清单

版本: semantic-facts-v1-rc1
分支: audit/semantic-facts-v1

## 修改文件 (7个)

| 文件 | 改动 | 风险 |
|------|------|------|
| `app/agent/schemas.py` | +7字段: NormalizedInput/AgentAssistResponse | 无 |
| `app/agent/planner.py` | 新增 _determine_severity + 5否定补丁 | 无 |
| `app/agent/response_builder.py` | severity分层 + 图扩展过滤 + 技师卡限3条+1图 | 无 |
| `app/main.py` | severity传递 + _severity_to_permission/_timing | 无 |
| `app/static/index.html` | 新增审计Tab + tag样式 | 无 |
| `tests/fixtures/semantic_golden_cases.json` | 8用例fixture | 无 |
| `scripts/smoke_test.py` | 8场景冒烟脚本 | 无 |

## 新增测试文件 (5个)

| 文件 | 用例数 |
|------|--------|
| `tests/test_semantic_fact_extraction.py` | 13 |
| `tests/test_negation_propagation.py` | 9 |
| `tests/test_dynamic_question_dedup.py` | 5 |
| `tests/test_graph_polarity.py` | 7 |
| `tests/test_card_image_permission.py` | 9 |

## 未修改文件

| 文件 | 原因 |
|------|------|
| `app/config.py` | 与语义无关 |
| `app/semantic_matcher.py` | 否定检测基础不变 |
| `app/safety_validator.py` | 安全检查逻辑不变 |
| `app/graph_retriever.py` | 图查询不变 |
| `app/neo4j_client.py` | 连接不变 |
| `app/cypher_templates.py` | Cypher不变 |
