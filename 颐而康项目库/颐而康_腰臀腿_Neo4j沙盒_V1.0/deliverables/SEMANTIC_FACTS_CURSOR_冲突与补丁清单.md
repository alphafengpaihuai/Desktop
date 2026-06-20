# 语义事实 冲突与补丁清单

## 补丁1: 否定碎片过滤

**文件**: `app/agent/planner.py::classify_terms()`
**行**: ~92
**改动**: segment_terms 循环中增加碎片黑名单 `("有会", "有腿", "也", "没", "有加", "有放", "阴麻", "会麻", "太")`
**修复缺陷**: negative_terms 污染
**测试**: `test_negation_fragments_are_not_acceptable` ✓

## 补丁2: 上下文化否定检测

**文件**: `app/agent/planner.py::classify_terms()` + `_has_red_flag_in_text()` + `_has_suspicion_in_text()`
**行**: ~70, ~100, ~107
**改动**: 关键词匹配后检查 "正常/没问题/还好/没事" 等上下文否定词
**修复缺陷**: "大小便正常" 判阳性
**测试**: `test_case002_negative_filters_keywords` ✓, `test_normal_negation_reduces_red_flag` ✓

## 补丁3: 稳定肿瘤信号词扩展

**文件**: `app/agent/planner.py::_determine_severity()`
**行**: ~148
**改动**: 增加 "以前"、"没有加重"、"得过"、"缓解" 等稳定信号
**修复缺陷**: 稳定肿瘤史判 P0
**测试**: `test_case007_stable_tumor_not_p0` ✓, API `severity=P1` ✓

## 补丁4: clarification_target 动态过滤

**文件**: `app/agent/planner.py::DeterministicPlanner.generate_plan()`
**行**: ~160
**改动**: 固定 "麻/无力/不稳" 改为 dynamic filter，排除 neg_set 中的项
**修复缺陷**: 已否定词仍被追问
**测试**: `test_case001_not_ask_about_negated_weakness` ✓, `test_case006_not_ask_about_negated_weakness` ✓

## 已知未解决冲突

### 冲突 A: 腿麻 → 下肢放射痛图扩展

**位置**: `app/graph_retriever.py` 或 `app/agent/response_builder.py`
**表现**: CASE-005 "没有放射痛" 时 `customer_card.recognized` 仍含 "下肢放射痛"
**根因**: Neo4j 查询中 `MATCH (s:Symptom)-[:LEADS_TO*1..2]->(r:Symptom)` 自动扩展邻接症状
**修复建议**: 在 `response_builder._scrub_customer()` 或 `graph_retriever` 中增加 negative filter:
```python
# 在图扩展结果中过滤被否定词
neg_set = set(normalized.negative_terms)
recognized = [s for s in recognized if not any(n in s for n in neg_set)]
```

### 冲突 B: positive_terms 空后无兜底

**位置**: `classify_terms` 和 `generate_plan`
**表现**: CASE-002 "腰痛，大小便正常，没有会阴麻木" → positive=[] → 无追问无服务
**现状**: 可接受 — 用户已明确排除红旗项，仅剩正常症状
**风险**: 极低

## 未修改的文件

| 文件 | 原因 |
|------|------|
| `app/semantic_matcher.py` | 否定检测基础逻辑不变，只在上游使用中增加过滤 |
| `app/neo4j_client.py` | 数据库连接完全不变 |
| `app/cypher_templates.py` | 查询模板不变 |
| `app/config.py` | 配置不变 |
| `app/safety_validator.py` | 安全验证不变 |
| `app/graph_retriever.py` | 图扩展冲突待 Claude 在 feature 分支修复 |
| `data/` 所有文件 | 数据层不变 |
