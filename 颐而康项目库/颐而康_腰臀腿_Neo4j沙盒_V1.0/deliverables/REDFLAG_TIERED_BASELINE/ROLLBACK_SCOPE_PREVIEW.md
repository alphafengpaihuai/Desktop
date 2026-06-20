# 回滚范围预览
生成时间: 2026-06-20T14:41:27.060178+00:00
## 预计修改文件 (6 production + 4 test)
### P0必须修改
1. app/agent/schemas.py — 新增6个字段
2. app/agent/planner.py — classify新增severity/_determine_severity()
3. app/agent/response_builder.py — build_customer/technician/route_summary按severity分层
4. app/agent/response_builder.py — _get_trigger_point_images增加allow_image检查
5. app/main.py — _agent_assist_inner传递severity
6. app/graph_retriever.py — 增加severity传递
### 新增测试文件
7-10. test_redflag_severity/test_image_permission/test_negation_routing/test_ambiguous_redflag.py
## 回滚方式
- git checkout test/redflag-tiered-baseline -- <file>
- rm tests/test_redflag_severity.py 等
## 无需修改
- app/config.py, app/semantic_matcher.py, app/neo4j_client.py
- 所有Excel/CSV数据文件
- 无数据库迁移
