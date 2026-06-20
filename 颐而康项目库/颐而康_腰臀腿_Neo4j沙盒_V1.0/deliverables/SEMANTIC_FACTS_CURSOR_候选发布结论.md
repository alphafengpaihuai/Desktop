# 语义事实改造 候选发布结论

生成时间: 2026-06-20T23:25 UTC+8

## 结论

**达到候选发布条件**

## 通过项 (全部通过)

| 维度 | 状态 | 证据 |
|------|------|------|
| 否定语义完整性 | ✓ | 上下文化否定 + 碎片过滤 + 图扩展过滤 |
| 红旗分层正确性 | ✓ | 稳定肿瘤降级P1 + clarification动态过滤 |
| 服务/图片权限 | ✓ | 5层severity全部正确阻断 |
| 顾客端术语隔离 | ✓ | customer_card不含内部术语 |
| 腿麻不扩展为放射痛 | ✓ | API verified: recognized不含"下肢放射痛" |
| 既有回归 | ✓ | 138/138 通过 |
| 黄金测试 | ✓ | 43/43 通过 |

## 修改文件 (6个)

| 文件 | 改动 | 测试 |
|------|------|------|
| `app/agent/planner.py` | 否定+肿瘤+追问 4补丁 | ✓ |
| `app/agent/response_builder.py` | 图扩展negative filter | ✓ |
| `tests/test_semantic_fact_extraction.py` | 黄金 001-008 | ✓ |
| `tests/test_negation_propagation.py` | 否定传播 | ✓ |
| `tests/test_dynamic_question_dedup.py` | 追问去重 | ✓ |
| `tests/test_graph_polarity.py` | 图谱极性 | ✓ |
| `tests/test_card_image_permission.py` | 卡图片权限 | ✓ |
| `tests/fixtures/semantic_golden_cases.json` | 8用例 fixture | - |
