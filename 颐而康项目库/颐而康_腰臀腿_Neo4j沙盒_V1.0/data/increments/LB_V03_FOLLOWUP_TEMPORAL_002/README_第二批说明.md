# 颐而康腰臀腿图谱 V0.4：诊断鉴别疗程预后第二批

本包面向当前腰臀腿 41 个核心 DiseaseDirection，补齐并结构化：

- 诊断标准
- 鉴别诊断
- 疾病间精确鉴别关系
- 检查/评估要求
- 病程阶段
- 预期病程
- 复评与转诊阈值
- 疾病级来源与证据档案

## 重要文件

- `nodes_upsert.csv`
- `edges_upsert.csv`
- `sources_increment.csv`
- `diagnosis_coverage.csv`
- `structured_evidence_nodes.csv`
- `differential_disease_mapping.csv`
- `unmapped_differentials.csv`
- `coverage_gaps.csv`
- `manual_review.csv`
- `conflicts.csv`
- `ontology_increment_v0.4.json`
- `import_manifest.json`
- `rollback_manifest.json`
- `CURSOR_IMPORT_PROMPT.md`
- `颐而康腰臀腿_V0.4_诊断鉴别疗程预后_审核总表.xlsx`

## 边界

- 本批不新增门店服务权限。
- 本批不直接生成红旗结果或最终路由。
- 疾病方向仍为候选参考，不向顾客输出确诊。
- 复评阈值需要 FollowupRule/TriageRule 再确认。
