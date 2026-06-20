# Cursor Agent 任务：导入腰臀腿图谱 V0.3 第一批

项目根目录：
`/Users/fangxuan/Desktop/颐而康项目库/颐而康_腰臀腿_Neo4j沙盒_V1.0`

请把本增量包复制到项目：
`data/increments/LB_V03_FOLLOWUP_TEMPORAL_001/`

## 目标

将本批 FollowupRule、UPGRADES_TO、REQUIRES_FOLLOWUP、APPLIES_TO 和复盘口语别名增量写入 Neo4j。

目标：
- graph_scope = low_back_core
- graph_version = v0.3
- batch_id = LB_V03_FOLLOWUP_TEMPORAL_001

## 强制规则

1. 不清空数据库。
2. 不使用无条件 `MATCH (n) DETACH DELETE n`。
3. 节点按 node_id MERGE。
4. 关系按 edge_id MERGE。
5. 对已存在节点只补充本批需要的标签/属性，不覆盖原有 certainty、review_status、source_record_ids。
6. 所有本批新建关系写入 graph_scope、graph_version、batch_id。
7. `APPLIES_TO` 只用于规则召回，不得直接形成 route。
8. `FollowupRule → UPGRADES_TO` 只能由规则引擎在条件命中后使用。
9. 不把 NEED_REVIEW 改为 READY。
10. 不把 supported / experiential 改为 deterministic。
11. aliases 允许 target_type=FollowupRule。
12. 未知 node_type / relation_type 必须中止，禁止静默跳过。
13. 为 APPLIES_TO 加入关系白名单。
14. 导入前执行 dry-run；通过后再正式导入。

## Dry-run 预期

- nodes_upsert = 29
- edges_upsert = 81
- aliases_increment = 12
- sources_increment = 173
- 孤儿端点 = 0
- alias目标缺失 = 0
- source缺失 = 0
- 阻断性冲突 = 0

## 导入后验证

1. FollowupRule 数量应增加，且至少包含 RR001、RR009、RR010、RR011。
2. UPGRADES_TO 至少可查询到：
   - RR001 → store_followup / clinic_review
   - RR009 → store_followup / clinic_review
   - RR011 → store_followup / clinic_review
3. Case 7：
   `连续做了几次没有改善，今天反而更痛`
   应召回 RR001 / RR009 / RR011 中的相关规则。
4. 只召回不等于自动医疗升级；必须等待结构化事实或复盘条件满足。
5. 重新运行全部 GraphRAG、半Agent和安全测试。
6. 输出：
   - reports/v0.3_increment_dry_run.md/json
   - reports/v0.3_increment_import.md/json
   - reports/v0.3_followup_runtime_test.md/json

不要让我手工执行命令。普通工程问题直接修复；涉及删除数据或改变医学规则时暂停。
