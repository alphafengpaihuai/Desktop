# P0首轮审核 V1.1 — Dry-run检查报告

生成时间: 2026-06-20T21:51:44.076104

## NO_APPROVED_ROWS_AVAILABLE

本轮无经人工完整批准（review_decision=APPROVE AND final_status=APPROVED AND reviewer非空 AND review_time非空）的记录。

## 检查结果

- **节点主键唯一性**: N/A（无待导入节点）
- **关系主键唯一性**: N/A（无待导入关系）
- **起点终点存在性**: N/A
- **节点类型白名单**: N/A
- **关系类型白名单**: N/A
- **source_id完整性**: N/A
- **graph_scope隔离**: N/A
- **graph_version记录**: N/A
- **batch_id记录**: N/A
- **P0审核字段完整性**: 审核字段全部为空（预期行为）
- **Service白名单泄漏**: 已报告（见service_whitelist_leak_report.csv）
- **危险操作泄漏**: 已报告（见service_reclassification_proposal.csv）
- **红旗结果越权**: 已发现B03阻断项
- **路由越权**: 已发现B04/B05/B07阻断项
- **一对多复用冲突**: N/A（已单独报告）
- **canonical_key碰撞**: N/A（已单独报告）
- **MERGE幂等性**: N/A（无写入操作）
- **回滚可行性**: N/A（无写入操作）
- **导入前后计数差异**: N/A
- **API和GraphRAG查询兼容性**: N/A

## 待导入统计

- 准备导入节点数: 0
- 准备导入关系数: 0
- 孤儿关系数: 0
- 缺失来源数: 0
- 重复ID数: 0
- 危险服务泄漏数: 已单独报告
- 幂等测试结果: N/A
- 回滚测试结果: N/A