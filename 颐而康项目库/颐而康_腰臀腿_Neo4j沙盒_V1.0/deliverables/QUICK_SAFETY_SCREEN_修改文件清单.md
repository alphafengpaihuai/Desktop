# Quick Safety Screen 修改文件清单

## 新增文件

| 文件 | 说明 |
|------|------|
| `app/static/config/safety_screen_questions.json` | 安全筛查问题配置（5区域 + 腰臀腿6首屏+3背景） |
| `tests/test_quick_safety_screen_config.py` | 配置加载测试 |
| `tests/test_quick_safety_screen_answers.py` | 答案语义测试（yes/no/uncertain） |
| `tests/test_quick_safety_screen_policy_binding.py` | PolicyEngine 绑定测试 |
| `tests/test_quick_safety_screen_state_machine.py` | 状态机测试 |
| `tests/test_quick_safety_screen_prefill.py` | 自由文本预填测试 |
| `tests/test_quick_safety_screen_customer_ui.py` | 顾客端 UI 测试 |

## 修改文件

| 文件 | 变更内容 |
|------|----------|
| `app/main.py` | + SafetyScreenRequest/SafetyScreenResponse 导入、+ POST /safety-screen 端点（无LLM） |
| `app/agent/schemas.py` | + SafetyScreenRequest、+ SafetyScreenResponse 模型 |
| `app/static/index.html` | 顾客端重构（状态机 + 部位选择 + 安全筛查 + 步骤指示器）、技师端安全筛查结果区域、CSS 新增样式 |
| `tests/test_negation_clar_fix.py` | 按钮断言更新为 safety-ans-btn |
| `tests/test_ui_v2_modes.py` | 术语断言更新为"安全确认"、"cust-next" |

## 未修改文件（保持不变）

- PolicyEngine (`knowledge_base/policy_engine.py`) — 未修改
- Neo4j 图检索 (`app/graph_retriever.py`, `app/neo4j_client.py`) — 未修改
- 语义事实抽取 (`app/semantic_matcher.py`) — 未修改
- 红旗规则 — 未修改
- 服务白名单 — 未修改
- 开发者视图 — 保留原有逻辑
- /agent/assist 端点 — 保留原有逻辑
