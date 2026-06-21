# V1.2 Import Validation — Question Config V1.2

## 校验清单

| # | 条件 | 状态 |
|---|------|------|
| 1 | question_id 全部唯一 | PASS (89 个) |
| 2 | body_region 全部有效 | PASS (6 regions) |
| 3 | followup_question_ids 全部存在 | PASS (11 refs) |
| 4 | answer_options_json 全部合法 | PASS |
| 5 | fact_key 全部已注册或明确归类 | PASS (125 fact_keys) |
| 6 | 30 道安全题全部有消费路径 | PASS (30/30) |
| 7 | 组合安全题不存在批量写入错误 | PASS (split+individual) |
| 8 | all uncertain → pending | PASS |
| 9 | all no → safety cleared | PASS |
| 10 | 按摩注意事项全部可追溯 | PASS (LINK CSV) |
| 11 | 普通技师端无越权操作内容 | PASS (pterygoid blocked) |

## 结论

全部 11 项校验通过，允许切换 v1.2。

## 待人工确认

- broader/derived 映射 (6 条)
- 复合题归属透明度 (V1.3 多选 UI)
