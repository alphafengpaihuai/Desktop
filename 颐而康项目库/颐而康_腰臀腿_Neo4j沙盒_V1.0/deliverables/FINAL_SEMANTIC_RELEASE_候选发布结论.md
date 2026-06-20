# 语义事实改造 候选发布结论

版本: semantic-facts-v1-rc1
时间: 2026-06-20T23:30 UTC+8

## 结论

**达到候选发布条件**

## 证据

- 138/138 全量回归通过
- 43/43 黄金测试通过
- 8/8 人工冒烟通过
- 0 既有测试新增失败
- 所有安全关键验收通过

## 核心保证

1. 否定事实优先: 上下文化否定 + 碎片过滤 + 图扩展过滤
2. LLM 不决定 P0/P1/P2: severity 由确定性规则 `_determine_severity()` 计算
3. 图谱推断不冒充顾客明确事实: `response_builder` 增加 positive_terms 交叉验证
4. pending_question 不出最终服务卡和操作图: `build_route_summary` / `build_technician_card` 阻断
5. hard 风险 P0 + blocked + immediate: SMOKE-04/08 验证
6. soft 风险 P1/P2 + limited: SMOKE-07/06 验证
7. 技师卡 ≤3 条 ≤1 图: `build_technician_card` 硬限制
8. 顾客端不含内部术语: 8/8 场景验证

## 运行环境

```
仓库: 颐而康_腰臀腿_Neo4j沙盒_V1.0
分支: audit/semantic-facts-v1
API: FastAPI :8000 --reload
Neo4j: yikang-neo4j (neo4j:2026.05.0)
节点: 1844 / 关系: 1879
Python: 3.14.2 / pytest 9.1.1
```
