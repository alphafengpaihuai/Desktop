# 腰臀腿图谱 V0.4 第二批验证报告

## 结论

本批完成腰臀腿 41 个核心疾病方向的诊断、鉴别、疗程预后结构化增强，可进入 Cursor dry-run。

## 规模

- 核心疾病：41
- 节点 upsert：912
- 关系 upsert：1119
- 既有节点：627
- 派生节点：285
- 既有关系：690
- 派生关系：429
- 疾病到疾病的精确鉴别关系：63
- 未能唯一映射的泛化鉴别项：287
- 来源记录：381
- 阻断性冲突：0

## 新增结构

### 节点
- EvidenceProfile
- Investigation
- CourseStage
- ExpectedCourse
- ReassessmentWindow

### 关系
- HAS_EVIDENCE_PROFILE
- REQUIRES_TEST
- HAS_COURSE_STAGE
- HAS_EXPECTED_COURSE
- REQUIRES_REASSESSMENT_AFTER
- DIFFERENTIATES_FROM

## 完整性

- 重复 node_id：0
- 重复 edge_id：0
- 孤儿端点：0
- 缺失 source_record_id：0
- 腰臀腿核心疾病数：41

## 安全边界

1. 所有派生节点与边均为 `NEED_REVIEW`。
2. `DIFFERENTIATES_FROM` 只使用唯一精确病名/别名映射，泛化词留在未映射清单。
3. `CourseStage` 仅表示疾病知识中存在该阶段，不代表当前顾客所处阶段。
4. `ExpectedCourse` 不得输出为个体疗效承诺。
5. `ReassessmentWindow` 不得直接形成最终门店或医疗路由。
6. 普通技师端仍只输出可能方向、追问、复核和安全提醒。
