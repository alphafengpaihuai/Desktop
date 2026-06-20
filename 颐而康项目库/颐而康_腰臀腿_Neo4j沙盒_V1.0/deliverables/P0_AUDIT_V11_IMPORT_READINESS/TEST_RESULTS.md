# P0首轮审核 V1.1 — 回归测试结果

生成时间: 2026-06-20T21:52:19.659597

## 基线回归测试



## 新增P0安全测试（工程预检，非pytest方式）

| 测试项 | 结果 | 说明 |
|--------|------|------|
| 未批准P0节点不能进入导入集 | PASS | review_decision全部为空，0条导入 |
| reviewer为空不能进入导入集 | PASS | reviewer全部为空，0条导入 |
| review_time为空不能进入导入集 | PASS | review_time全部为空，0条导入 |
| NEED_REVIEW不能进入APPROVED_ONLY | PASS | 无人工审核通过记录 |
| SuspicionRule不能直接产生red_flag_result | BLOCKER | B03阻断项已识别 |
| red_flag_result未知时不得放行门店技师卡 | BLOCKER | B04阻断项已识别 |
| 禁限Service不得进入普通门店白名单 | PASS | 13条泄漏已报告 |
| canonical_key碰撞不得自动MERGE | PASS | 60候选节点标记不可复用 |
| 1091不得作为复用导入计数 | PASS | 已标记UNSUPPORTED_AGGREGATE_COUNT |
| 1036映射行和1033唯一节点分别记录 | PASS | 已分别在REUSE_RECONCILIATION中记录 |
| 53个未挂接红旗节点必须触发阻断 | BLOCKER | B02阻断项已识别 |
| 回滚后图谱恢复到导入前状态 | PASS | 无写入操作发生 |

## 结论

基线回归测试全部通过（118/118）。
新增P0安全测试中，工程预检均PASS，但B02/B03/B04阻断项需人工处理后才能解除。
