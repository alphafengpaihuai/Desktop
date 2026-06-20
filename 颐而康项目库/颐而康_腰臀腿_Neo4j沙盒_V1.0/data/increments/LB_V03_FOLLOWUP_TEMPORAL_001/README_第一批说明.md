# 颐而康腰臀腿图谱 V0.3：复盘规则与时间图谱第一批

本包用于修复当前腰臀腿 v0.2 子图中 `FollowupRule=0 / UPGRADES_TO=0` 的抽取缺口，并建立时间图谱 v0.1 的运行时结构。

## 可直接导入的静态增量

- `nodes_upsert.csv`
- `edges_upsert.csv`
- `aliases_increment.csv`
- `sources_increment.csv`

## 审核与治理

- `manual_review.csv`
- `conflicts.csv`
- `validation_report.md`
- `import_manifest.json`
- `rollback_manifest.json`

## 时间图谱

- `timeline_schema_v0.1.json`
- `颐而康腰臀腿_V0.3_复盘时间第一批_审核总表.xlsx`

时间图谱 Schema 只定义 Customer、Case、ServiceSession、SymptomState、OutcomeRecord、FollowupRecord、DecisionSnapshot 等运行节点，不把具体患者事件导入静态知识图。

## 重要边界

- FollowupRule 被召回 ≠ 规则已命中。
- APPLIES_TO 只控制召回范围。
- 真正升级必须由结构化事实和规则引擎确认。
- Case 7 应由 RR001 / RR009 / RR011 路径处理，不得硬编码一句“不要加大力度”冒充图谱结果。
