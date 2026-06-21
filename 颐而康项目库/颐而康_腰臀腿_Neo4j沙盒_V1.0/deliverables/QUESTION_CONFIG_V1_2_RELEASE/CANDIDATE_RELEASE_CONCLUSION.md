# Candidate Release Conclusion — Question Config V1.2

## 结论

**达到 Question Config V1.2 受控试用发布条件**

## 依据

| 维度 | 状态 |
|------|------|
| 测试覆盖 | 399 passed / 0 failed |
| 组合问题归属 | composite_question_facts 字段文档化 |
| HN-S02/NS-S06 验证 | 4场景 + 拆分回答 全部通过 |
| 运行时权威边界 | route/service_permission 由 PolicyEngine.decide() 决定 |
| Feature Flag | legacy 为默认, v1.2 为候选 (文件级切换) |
| 配置校验 | 11项全部通过 |
| 跨部位冒烟 | 7/7 PASS |
| 回滚验证 | 可回退至 legacy, 无耦合 |
| 技师端权限 | pterygoid 操作路径已禁止 (normal_technician) |

## 未尽事宜 (V1.3 计划)

1. **多选二次确认 UI** (方式A): 组合题 yes → 弹出多选 → 精确写入
2. **HARD_FACT_KEYS 动态加载**: 从 canonical_fact_registry 加载, 避免双重权威
3. **完整 config_checksum 追踪**: developer trace 中所有版本校验

## 约束

- PolicyEngine decision matrix 未修改
- 医学知识未扩充
- 旧配置 `safety_screen_questions.json` 保留为回滚路径
