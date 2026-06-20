# P0首轮审核与复用差异核验 V1.1 — 导入就绪状态汇总

生成时间: 2026-06-20T21:51:44 UTC+8

## 1. 文件核验

- 找到文件数: 23
- P0审核表路径: `/Users/fangxuan/Desktop/颐而康项目库/颐而康疼痛知识图谱试点包_V1.1/颐而康疼痛图谱_P0首轮审核与复用差异核验_V1.1.xlsx`
- P0审核表SHA256: `8bc9b03d4af6db7baa4e586b886b960d37e7a3f310dd5b7704367ef1d2725fb5`
- 交付形式: 标准目录试点包（`颐而康疼痛知识图谱试点包_V1.1/`），非ZIP压缩包
- 重复版本: 无
- 与原始候选CSV一致性: 已验证一致（SHA256已记录于FILE_INVENTORY.json）

## 2. 基线状态

- Neo4j节点数: **1844**（与预期 1844 一致）
- Neo4j关系数: **1879**（与预期 1879 一致）
- graph_scope: `low_back_core`
- graph_versions: `v0.2`, `v0.3`, `v0.4`
- batches: `LB_V03_FOLLOWUP_TEMPORAL_001`, `LB_V04_DIAG_EVIDENCE_002`
- 是否修改正式基线: **否**（本轮无任何Neo4j写入操作）
- pytest结果: **118 passed, 0 failed, 0 skipped**

## 3. P0审核状态

| 状态 | 数量 |
|------|------|
| APPROVE | 0 |
| MODIFY | 0 |
| RECLASSIFY | 0 |
| REJECT | 0 |
| HOLD | 0 |
| **尚未人工审核** | **199** |
| reviewer为空 | 199 |
| review_time为空 | 199 |

全部 P0 核心对象 199 项的 `review_decision`、`reviewer`、`review_time`、`final_status` 均为空，无人已执行人工审核。

## 4. 复用差异结论

| 指标 | 值 | 说明 |
|------|-----|------|
| 1091 原汇总值 | **1091** | 已标记为 UNSUPPORTED_AGGREGATE_COUNT |
| 1036 严格映射行 | **1036** | 09_严格复用映射1036 sheet 实际数据行 |
| 1033 唯一当前节点 | **1033** | 去重后的 matched_node_id 数量 |
| 精确 node_id 交集 | **1033** | 与严格映射一致 |
| 一对多映射 | **0** | 无同一candidate匹配多个当前节点 |
| 未解决映射 | **0** | 所有1036行均有 valid matched_node_id |
| 自动猜测映射 | **False** | 未生成任何自动补全映射 |
| 悬空差值 (1091-1036) | **55** | 无法溯源，已标记为 BLOCKER |

## 5. 阻断项（9项，均未解除）

| ID | 严重度 | 问题 |
|----|--------|------|
| B01 | BLOCKER | 1091复用计数无逐行证据，悬空55条无法溯源 |
| B02 | BLOCKER | 53个疾病红旗证据节点未挂接 HAS_RED_FLAG_EVIDENCE |
| B03 | BLOCKER | RD03 red_flag_result 语义污染（使用了 pending_question） |
| B04 | BLOCKER | RD08 在 suspect/unknown 任意时仍允许生成技师卡 |
| B05 | BLOCKER | RR004 同时 UPGRADES_TO 两个医疗路由无互斥条件 |
| B06 | BLOCKER | Service 混入伪服务（5项）、禁限技术（9项ForbiddenAction + 1项RestrictedService） |
| B07 | MAJOR | permission_review 路由入边为0，不可达 |
| B08 | MAJOR | 宽松 canonical_key 存在一对多碰撞（60候选/299配对） |
| B09 | MAJOR | 原始P0审核表未压缩且无机器处置建议（3183节点，含2984 RedFlagEvidence） |

## 6. Dry-run结果

| 检查项 | 结果 |
|--------|------|
| 准备导入节点数 | **0**（NO_APPROVED_ROWS_AVAILABLE） |
| 准备导入关系数 | **0**（NO_APPROVED_ROWS_AVAILABLE） |
| 孤儿关系数 | 0 |
| 缺失来源数 | 0 |
| 重复ID数 | 0（09_严格复用映射有3条matched_node_id重复，为合法折叠） |
| 07_Service节点处置重复主键 | 25条（survivor_node_id 与 node_id 相同行，预期行为） |
| 危险服务泄漏数 | **13项已独立报告**（含针刺、电针、正骨强扳、强牵引、穴位注射、药物处方等） |
| 幂等测试结果 | N/A（无写入操作，无法执行幂等测试） |
| 回滚测试结果 | **PASS**（无写入操作，基线保持1844/1879） |

## 7. 最终结论

**生产闸门状态: BLOCKED_PENDING_HUMAN_REVIEW**

- `production_import_allowed`: **false**
- `stable_neo4j_modified`: **false**
- 本轮不得生成 `APPROVED_ONLY` 生产导入包
- 需完成全部 199 项 P0 核心对象的人工审核、9 项阻断项的修复后，方可进入生产导入阶段
- 基础数据完整性（1844/1879）、基线稳定性（118 tests passed）、复用映射可追溯性（1036/1033）已核验通过

### 下一步
1. 完成 02_P0核心对象 199 项人工 review_decision / reviewer / review_time / final_status 填写
2. 补完 05_未挂接红旗53 的 HAS_RED_FLAG_EVIDENCE 关系
3. 修复 B03/B04/B05/B07 路由规则缺陷
4. 完成 06_Service归一40组 的商店白名单审批
5. 解除 B01/B08/B09 阻断后重新走生产闸门流程
