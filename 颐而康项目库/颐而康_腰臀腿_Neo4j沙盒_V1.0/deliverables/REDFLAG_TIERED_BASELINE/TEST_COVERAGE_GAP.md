# 测试覆盖率缺口分析
生成时间: 2026-06-20T14:41:27.060178+00:00
## 现有测试 (14 files, 95-118 passed)
## 新规则覆盖缺口
| 领域 | 现有覆盖 | 缺口 |
|------|----------|------|
| 否定表达 | test_semantic_matcher | 未测否定对路由的影响 |
| 模糊红旗 | test_agent_planner | 未测服务/图片拦截 |
| 动态追问 | ✗ | 无测试 |
| P0/P1/P2分层 | ✗ | 当前无severity字段 |
| service_permission | ✗ | 当前无此字段 |
| 图片权限 | ✗ | 无allow_image检查 |
| 服务中升级 | ✗ | 无stop_current_service |
## 建议新增测试文件 (按优先级)
1. test_redflag_severity.py (HIGH, 部分纯函数, 部分需Neo4j)
2. test_image_permission.py (HIGH, 纯函数, 需Excel fixture)
3. test_negation_routing.py (HIGH, 纯函数)
4. test_ambiguous_redflag.py (HIGH, 纯函数)
5. test_service_permission.py (MEDIUM, 部分需Neo4j)
6. test_clarification_tracking.py (MEDIUM, 纯函数)
7. test_dynamic_upgrade.py (MEDIUM, 需Neo4j)
