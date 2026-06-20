# 腰臀腿图谱 V0.3 第一批验证报告

## 结论

本批可进入 Cursor dry-run。未发现阻断性冲突。

## 本批范围

- 抽取并回填 FollowupRule：15 个
- UPGRADES_TO / REQUIRES_FOLLOWUP 等原有关系：24 条
- 新增受控 APPLIES_TO：57 条
- 复盘口语别名：12 条
- 自包含来源记录：173 条
- 时间图谱 v0.1：仅提供 Schema，不写入患者事件

## 完整性

- node_id 重复：0
- edge_id 重复：0
- alias_id 重复：0
- 孤儿端点：0
- alias 目标缺失：0
- source_record_id 缺失：0
- 阻断性冲突：0

## 关系分布

```json
{
  "REQUIRES_FOLLOWUP": 4,
  "UPGRADES_TO": 20,
  "APPLIES_TO": 57
}
```

## 安全说明

1. `APPLIES_TO` 仅用于将复盘规则召回到腰臀腿试点，不等于规则命中。
2. `FollowupRule → UPGRADES_TO` 必须在时间事实/复盘条件满足后，由规则引擎触发。
3. 本批没有新增疾病诊断、危险技术允许或门店越权服务。
4. READY / NEED_REVIEW、deterministic / supported / experiential 原值均保留。
5. 患者时间图必须使用独立 `customer_timeline` scope，采用 append-only。
