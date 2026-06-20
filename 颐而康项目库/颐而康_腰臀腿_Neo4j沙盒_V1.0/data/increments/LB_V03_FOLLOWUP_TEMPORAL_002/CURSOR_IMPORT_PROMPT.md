# Cursor Agent：导入腰臀腿图谱 V0.4 第二批

项目根目录：
`/Users/fangxuan/Desktop/颐而康项目库/颐而康_腰臀腿_Neo4j沙盒_V1.0`

将本包复制到：
`data/increments/LB_V04_DIAG_EVIDENCE_002/`

## 目标

以 MERGE_UPSERT 方式导入本批诊断、鉴别、病程、预后与证据结构。

- graph_scope = low_back_core
- graph_version = v0.4
- batch_id = LB_V04_DIAG_EVIDENCE_002

## 新节点类型白名单

- EvidenceProfile
- Investigation
- CourseStage
- ExpectedCourse
- ReassessmentWindow

## 新关系类型白名单

- HAS_EVIDENCE_PROFILE
- REQUIRES_TEST
- HAS_COURSE_STAGE
- HAS_EXPECTED_COURSE
- REQUIRES_REASSESSMENT_AFTER
- DIFFERENTIATES_FROM

## 强制边界

1. 不清空数据库。
2. 节点按 node_id MERGE，关系按 edge_id MERGE。
3. 对已存在节点不得覆盖 certainty、review_status、source_record_ids。
4. 所有新派生节点和边保持 NEED_REVIEW。
5. DIFFERENTIATES_FROM 不得直接输出为确诊。
6. CourseStage 不得代表当前顾客阶段，除非时间事实明确。
7. ExpectedCourse 不得生成疗效承诺。
8. ReassessmentWindow 不能直接形成 StoreRoute / MedicalRoute。
9. 最终路由仍由 TriageRule / FollowupRule / RouteDecisionRule 产生。
10. 普通技师端只允许显示：
   - 可能相关疾病方向
   - 诊断/鉴别参考
   - 需要追问
   - 复评窗口
   - 先复核
11. 顾客端不得显示诊断结果、确诊或后台枚举。
12. 未知类型必须终止，禁止静默跳过。

## Dry-run 预期

- core_diseases = 41
- nodes_upsert = 912
- edges_upsert = 1119
- derived_nodes = 285
- mapped DIFFERENTIATES_FROM = 63
- orphan endpoints = 0
- missing sources = 0
- blocking conflicts = 0

## 导入后新增查询工具

固定 Cypher 模板：

- GET_DIAGNOSTIC_CRITERIA
- GET_DIFFERENTIAL_DISEASES
- GET_INVESTIGATIONS
- GET_COURSE_STAGES
- GET_EXPECTED_COURSE
- GET_REASSESSMENT_WINDOWS
- GET_EVIDENCE_PROFILE

Agent 只能调用只读查询工具。不得自由生成 Cypher。

## 回归测试

1. “腰痛伴腿麻”应能返回：
   - 候选疾病方向
   - 诊断标准参考
   - 鉴别疾病
   - 需要的检查/评估
   - 预期病程和复评阈值
2. 顾客端不出现确诊措辞。
3. 技师端显示 NEED_REVIEW/需复核。
4. ExpectedCourse 不输出为个体疗效保证。
5. DIFFERENTIATES_FROM 不直接触发医疗路由。
6. 重新运行全部 GraphRAG、半Agent和安全测试。

输出：

- reports/v0.4_increment_dry_run.md/json
- reports/v0.4_increment_import.md/json
- reports/v0.4_diagnosis_runtime_test.md/json

不要让我手工执行命令。普通工程问题直接修复；涉及删除数据、修改医学规则或批量升级审核状态时暂停。
