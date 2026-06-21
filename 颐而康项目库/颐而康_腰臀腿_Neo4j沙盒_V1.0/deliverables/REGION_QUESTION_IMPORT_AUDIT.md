# Region Question Import Audit — 常见部位问诊配置导入审计报告

## 审计日期
2026-06-21

## 源文件
`颐而康常见部位问诊配置初稿_V0.1.xlsx`（8 sheets，90 题 + 6 通用背景 = 合计 96 行配置）

## 审计结论

### 完整性检查：全部通过 ✅
| 检查项 | 结果 |
|--------|------|
| question_id 唯一性 | ✅ 90 个 question_id 全部唯一 |
| body_region 有效性 | ✅ 所有 body_region 均存在于 REGION_MASTER（5+1 个）|
| followup_question_ids 完整性 | ✅ 11 个 followup 引用（LB-F01/LB-F02/LB-F03/LB-F04/NS-F01/NS-F02/NS-F03/KA-F01/KA-F02/KA-F03）全部存在 |
| answer_options 一致性 | ✅ 所有 yes_no_uncertain 型问题使用标准三态答案 |

### 关键冲突：fact_key 映射缺口 ⚠️

**Excel 初稿使用 125 个 fact_key，但只有 8 个与现有生产配置重叠。**

| 类别 | 数量 | 说明 |
|------|------|------|
| 两者共有 | 8 个 | `major_trauma`, `bowel_bladder_abnormality`, `fever`, `gait_instability`, `progressive_weakness`, `cancer_history`, `chest_pain`, `breathing_difficulty` |
| 生产配置独有 | 47 个 | 如 `perineal_numbness`, `night_pain`, `weight_loss`, `back_trauma` 等 |
| Excel 初稿独有 | 117 个 | 如 `saddle_sensory_change`, `sudden_severe_headache`, `hot_red_joint` 等 |

**核心问题**：Excel 初稿中的 safety 层问题使用了新的 fact_key（如 `LB-S03` 使用 `saddle_sensory_change`），但后端 `HARD_FACT_KEYS` 只认识旧 key（`perineal_numbness`）。在不做 fact_key 映射的情况下，这些新问题的 yes 回答**不会触发 PolicyEngine 阻断**。

### 安全题 risk_class 标记审计

30 道安全题中：

| 题号 | risk_class | 是否有 HARD_FACT_KEYS 映射 | 阻断能力 |
|------|-----------|---------------------------|---------|
| LB-S01 | hard | ✅ (major_trauma) | 可触发 P0 |
| LB-S02 | hard | ✅ (bowel_bladder_abnormality) | 可触发 P0 |
| LB-S03 | hard | ❌ (saddle_sensory_change 未映射) | 不触发 |
| LB-S04 | soft | ⚠️ (progressive_weakness 仅 onset_confirm) | 仅标记待确认 |
| LB-S05 | soft | ⚠️ (gait_instability 仅 onset_confirm) | 仅标记待确认 |
| LB-S06 | soft | ✅ (fever 在 HARD_FACT_KEYS) | 可触发 |
| NS-S01 | hard | ❌ | 不触发 |
| NS-S02 | soft | ❌ | 不触发 |
| NS-S03 | soft | ❌ | 不触发 |
| NS-S04 | soft | ⚠️ (gait_instability) | 仅标记 |
| NS-S05 | hard | ❌ | 不触发 |
| NS-S06 | hard | ❌ | 不触发 |
| CB-S01 | hard | ❌ (chest_pressure/chest_tightness 非 chest_pain) | 不触发 |
| CB-S02 | hard | ❌ | 不触发 |
| CB-S03 | hard | ❌ | 不触发 |
| CB-S04 | hard | ❌ | 不触发 |
| CB-S05 | soft | ❌ | 不触发 |
| CB-S06 | soft | ✅ (fever) | 可触发 |
| KA-S01 | hard | ❌ | 不触发 |
| KA-S02 | hard | ❌ | 不触发 |
| KA-S03 | hard | ✅ (fever) | 可触发 |
| KA-S04 | hard | ❌ | 不触发 |
| KA-S05 | hard | ❌ | 不触发 |
| KA-S06 | soft | ❌ | 不触发 |
| HN-S01~S06 | hard | ❌ | 均不触发 |

**结论**：30 道安全题中仅 **4 道**能通过现有 HARD_FACT_KEYS 触发 PolicyEngine 阻断，其余 26 道需 fact_key 映射或 HARD_FACT_KEYS 扩展。

### 区域命名冲突

Excel `REGION_MASTER` 使用 `chest_back` body_region 但 `region_display_name` 为"胸背部"。当前生产配置也使用 `chest_back` → 无冲突。

### 禁止修改事项确认

- ✅ PolicyEngine 决策矩阵 — 未修改
- ✅ 红旗规则 — 未修改
- ✅ Neo4j 医学内容 — 未修改
- ✅ 服务白名单 — 未修改
- ✅ 核心 route / severity / permission 契约 — 未修改
