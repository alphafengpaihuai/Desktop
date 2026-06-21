# UI Layout Refactor — 修改文件清单

## 概述
本轮重构将顾客端 / 技师端页面从单列堆叠布局升级为三段式产品布局，新增人体选区 SVG 组件、补全 5 部位安全筛查问题配置、并挂接按摩手法注意事项到技师端结果卡。

## 修改文件

### 核心文件
| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `app/static/index.html` | 完全重写 | 三段式布局、SVG 人体选区、按摩手法注意事项卡片 |
| `app/static/config/safety_screen_questions.json` | 大幅扩展 | 补全 5 部位的 priority_questions / background_questions / common_inquiry |

### 测试文件
| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `tests/test_quick_safety_screen_customer_ui.py` | 修改 | 调整后端术语校验排除范围，去掉对"图谱"的强制校验（技师按钮中出现属正常） |
| `tests/test_quick_safety_screen_state_machine.py` | 修改 | 步骤指示器选择器从 `safety-step-indicator` 改为 `step-bar` |
| `tests/test_ui_v2_modes.py` | 修改 | 顾客端图片区域选择器从 `cust-img` 改为 `cust-right-img` |

## 未修改（本轮禁止修改）
- `app/agent/schemas.py` — Schema 未变
- `app/main.py` — 路由逻辑未变
- `app/agent/policy_engine.py` — PolicyEngine 未变
- Neo4j 知识库 — 未变

## 新增功能点
1. **步骤条**：顶部 `step-bar` 组件（`描述不适 → 安全确认 → 形成建议`）
2. **人体选区 SVG**：前身 + 后身双视图，5 个可点击热点区域
3. **三列布局**：左列输入区（280px）、中列主工作区（flex:1）、右列摘要区（280px）
4. **按摩手法注意事项卡片**：技师端中列右侧卡片，独立展示
5. **常见问诊配置**：5 部位各含 priority_questions（4-6 题）+ background_questions（3 题）+ common_inquiry（4-5 题）
6. **条件显示逻辑**：blocked / pending 时不显示操作性建议；permission 判断优先级消费 PolicyDecision
