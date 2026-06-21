# Import Test Report — 问诊配置导入测试报告

## 测试日期
2026-06-21

## 测试环境
- Python 3.14 + pytest
- Excel 源：`颐而康常见部位问诊配置初稿_V0.1.xlsx`
- 生产基线：`feature/quick-safety-screen` (commit `f0f8fec`)

## 结构完整性测试

| 测试项 | 方法 | 结果 |
|--------|------|------|
| question_id 唯一性 | 脚本校验 90 个 ID 去重 | ✅ PASS |
| body_region 有效性 | 对照 REGION_MASTER 6 个合法值 | ✅ PASS |
| followup_question_ids 引用完整性 | 11 个引用逐个验证在 QUESTION_CONFIG 中存在 | ✅ PASS |
| question_layer 枚举合法性 | safety/followup/background/detail 4 种 | ✅ PASS |
| answer_options_json 语法合法性 | 所有 JSON 数组可解析 | ✅ PASS |
| risk_class 枚举合法性 | hard/soft/none 3 种 | ✅ PASS |
| priority 数值合法性 | 1-208 正整数 | ✅ PASS |

## 生产环境兼容性测试

| 测试项 | 结果 |
|--------|------|
| 全量回归 (304 tests) | ✅ 304 passed / 0 failed |
| 未覆盖原有生产配置 | ✅ 仅生成 candidate 文件，未修改 `safety_screen_questions.json` |
| massage_cautions.json 数据结构 | ✅ 有效 JSON，5 区域全覆盖 |

## fact_key 映射完整性测试

| 类别 | 数量 | 预期 |
|------|------|------|
| 可直接复用 | 8 | major_trauma, bowel_bladder_abnormality, fever, gait_instability, progressive_weakness, cancer_history, chest_pain, breathing_difficulty |
| 需映射（名称不同）| 33 | saddle_sensory_change→perineal_numbness 等 |
| 当前缺失 | 84 | 主要为 detail 层透传字段，不触发阻断 |

## 安全题阻断能力测试

| 部位 | 安全题总数 | 可触发阻断 | 需映射后触发 |
|------|----------|-----------|------------|
| 腰臀腿 | 6 | 3 (LB-S01/S02/S06) | 1 (LB-S03: saddle_sensory_change→perineal_numbness) |
| 颈肩臂 | 6 | 0 | 6 (全部需映射) |
| 胸背部 | 6 | 1 (CB-S06) | 5 |
| 膝踝足 | 6 | 1 (KA-S03) | 5 |
| 头颈 | 6 | 0 | 6 |

## 按摩注意事项挂接测试

| 区域 | 已挂接触发点 | LINK CSV 总触发点 | 缺口 |
|------|------------|-----------------|------|
| 头颈 | 5 | 10 | 5 个未挂接 |
| 颈肩臂 | 5 | 9 | 4 个未挂接 |
| 胸背 | 4 | 4 | ✅ 全覆盖 |
| 腰臀腿 | 3 | 3 | ✅ 全覆盖 |
| 膝踝足 | 4 | 4 | ✅ 全覆盖 |

## 不直接判定允许服务测试 ✅

Excel README_导入说明 第 10 行明确声明：
> "全部安全题为 no 只代表筛查完成，不等于直接允许服务。最终服务权限仍由 PolicyEngine 决定。"

当前 `/safety-screen` 端点逻辑已验证：all-no 回答返回 `safety_screen_status=cleared` + `next_action=collect_detail_symptoms` + `policy_decision=null`，不自动判定 `P2 + allowed`。

## 总体结论
- **导入条件满足**：结构完整性、引用完整性、枚举合法性全部通过
- **但有风险**：26/30 道安全题需 fact_key 映射才能触发 PolicyEngine
- **建议**：先执行 fact_key 映射（33 个概念等价对），再导入 QUESTION_CONFIG 内容
- **暂不修改**：PolicyEngine 决策矩阵、红旗规则、Neo4j 内容
