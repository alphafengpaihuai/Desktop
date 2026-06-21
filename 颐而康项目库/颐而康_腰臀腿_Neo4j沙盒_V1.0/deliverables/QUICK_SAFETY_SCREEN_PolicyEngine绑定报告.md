# Quick Safety Screen PolicyEngine 绑定报告

## 绑定方式

POST /safety-screen 接收结构化答案 → 转换为 facts dict → 调用 PolicyEngine.decide() → 返回 SafetyScreenResponse

## 未修改 PolicyEngine

`knowledge_base/policy_engine.py` 未做任何修改。快速安全筛查完全复用现有 PolicyEngine 决策逻辑。

## 参数映射

| Safety Answer | PolicyEngine Parameter |
|---------------|----------------------|
| yes → positive_facts | facts[fk]=True, has_p0_keyword / has_p1_keyword |
| no → negative_facts | facts[fk]=False |
| uncertain → uncertain_facts | need_clarification=True, severity=pending |

## 决策分支验证

| 场景 | 输入 | route | service_permission |
|------|------|-------|-------------------|
| 全否 | 6题全"没有" | P2 | allowed |
| 排尿异常 yes | RF-LB-002 yes | P0 | blocked |
| 排尿异常 uncertain | RF-LB-002 uncertain | pending_question | null |
| 走路不稳 yes | RF-LB-004 yes | P1 | limited |

## 前端消费

- 前端读取 `SafetyScreenResponse` 中的 route / service_permission / safety_complete
- 前端不自行决定 route
- `normalizeLegacyPolicy` 仅作为旧 API 兼容映射，不参与安全筛查结果判断
