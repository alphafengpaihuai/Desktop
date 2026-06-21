# Massage Caution Existing Field Mapping

## MASSAGE_CAUTION_TEMPLATE 字段 → 现有知识库映射

| 模板字段 | 已有数据来源 | 状态 |
|---------|------------|------|
| caution_title | massage_cautions.json > regions.head_neck / massage_cautions.json > regions.neck_shoulder_arm / massage_cautions.json > regions.chest_back / massage_cautions.json > regions.low_back_leg / massage_cautions.json > regions.knee_ankle_foot / LINK_触发点肌骨联动.csv > muscle_zh (79 rows) | 已挂接 |
| caution_text | massage_cautions.json > regions.head_neck / massage_cautions.json > regions.neck_shoulder_arm / massage_cautions.json > regions.chest_back / massage_cautions.json > regions.low_back_leg / massage_cautions.json > regions.knee_ankle_foot / LINK_触发点肌骨联动.csv > 触发点禁忌/慎用 (79 rows) / TechnicianCard.contraindication_reminders (DANGEROUS_TECHNIQUES) | 已挂接 |
| applicable_structure | massage_cautions.json > regions.head_neck / massage_cautions.json > regions.neck_shoulder_arm / massage_cautions.json > regions.chest_back / massage_cautions.json > regions.low_back_leg / massage_cautions.json > regions.knee_ankle_foot / LINK_触发点肌骨联动.csv > V8.5推拿相关肌肉/筋膜/神经 (79 rows) | 已挂接 |
| severity_level | massage_cautions.json > regions.head_neck / massage_cautions.json > regions.neck_shoulder_arm / massage_cautions.json > regions.chest_back / massage_cautions.json > regions.low_back_leg / massage_cautions.json > regions.knee_ankle_foot / PolicyDecision.red_flag_severity (P0/P1/P2) | 已挂接 |
| blocked_when | massage_cautions.json > regions.head_neck / massage_cautions.json > regions.neck_shoulder_arm / massage_cautions.json > regions.chest_back / massage_cautions.json > regions.low_back_leg / massage_cautions.json > regions.knee_ankle_foot | 已挂接 |
| stop_condition_link | LINK_触发点肌骨联动.csv > 触发点禁忌/慎用 (79 rows) / PolicyDecision.stop_conditions | 已挂接 |
| technician_visible | massage_cautions.json > regions.head_neck / massage_cautions.json > regions.neck_shoulder_arm / massage_cautions.json > regions.chest_back / massage_cautions.json > regions.low_back_leg / massage_cautions.json > regions.knee_ankle_foot | 已挂接 |
| customer_visible | massage_cautions.json > regions.head_neck / massage_cautions.json > regions.neck_shoulder_arm / massage_cautions.json > regions.chest_back / massage_cautions.json > regions.low_back_leg / massage_cautions.json > regions.knee_ankle_foot | 已挂接 |

## 数据来源明细

- `massage_cautions.json` v1.1.0: 21 条去重注意事项（从 LINK_触发点肌骨联动.csv 提取）
- `LINK_触发点肌骨联动.csv`: 79 行触发点数据，含 `触发点禁忌/慎用`、`V8.5重点松解路径` 列
- `TechnicianCard.contraindication_reminders`: 全局 DANGEROUS_TECHNIQUES 列表（非部位级）
- `PolicyDecision.stop_conditions`: P0/P1 级停止条件文本（非部位级）
