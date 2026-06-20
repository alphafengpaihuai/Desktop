# Bug修复报告：否定碎片 + 追问卡死

**时间**: 2026-06-20
**基线**: `semantic-facts-v1-rc1` (4e0b7c7)
**修复后 commit**: `0f17f52`

---

## 根因分析

### Bug 1: 否定事实碎片词

**现象**: 输入"腰痛伴腿麻，没有无力，有腰椎间盘突出。"，"已排除"区域生成碎片词 `无力有腰、有无力、没有无力、无力有、有无力有、有无`

**根因**: `segment_terms()` 在 `semantic_matcher.py` 中调用 `normalize()` 先删除所有中文标点（`,。；！？`→空格），再对拼接后的字符串做 2-4 字 n-gram。导致"没有无力，有腰椎间盘突出"变成"没有无力 有腰椎间盘突出"，跨句生成碎片 n-gram。

**修复**: 
1. `segment_terms()` 改为先按中文标点分句，再每句内做 n-gram
2. `classify_terms()` 增加否定词去重：跳过"没有XXX"形式、跳过"有XXX"（当XXX已是否定词）、扩大碎片黑名单、按短→长排序优先保留精确词

### Bug 2: 追问控件未渲染

**现象**: 接口返回 `clarification.needed=true`，右侧显示追问文本但无答案按钮，流程卡死

**根因**: `renderCustomerView()` 只把追问文本填入 `<div>`，没有生成可点击的答案按钮，也没有状态机处理回答后的重新分析

**修复**:
1. HTML 增加 `clar-card`（追问卡片）和 `completed-card`（完成卡片）及 `clar-btns` 答案按钮容器
2. `renderCust()` 发现 `needClar` 时渲染 ✅有/❌没有/❓不确定 按钮
3. 新增 `answerClar(answer)` 函数：将答案转为 facts → 重新 POST `/agent/assist` → 渲染新结果
4. 新增 `curState` 状态机: IDLE → ANALYZING → NEED_CLARIFICATION → COMPLETED
5. `doAnalyze()` 保存 `curInputText` 用于回答后重新提交

---

## 调用接口确认

| 项目 | 值 |
|------|-----|
| 接口 | `POST /agent/assist` |
| 请求体 | `{text, facts, role, show_trace}` |
| HTTP状态 | 200 |
| 前端调用 | `doAnalyze()` / `answerClar()` |
| 后端路由 | 未修改 |

---

## 修改文件

| 文件 | 变更 | 说明 |
|------|------|------|
| `app/semantic_matcher.py` | +14 -8 | `segment_terms()` 先分句再 n-gram |
| `app/agent/planner.py` | +35 -3 | `classify_terms()` 否定词去重逻辑 |
| `app/static/index.html` | +38 -3 | 追问答案按钮 + 状态机 + answerClar |
| `tests/test_negation_clar_fix.py` | new | 5 个回归测试 |

---

## 测试结果

| 类别 | 数 | 通过 | 失败 |
|------|---|------|------|
| 既有非 Neo4j 测试 | 134 | 134 | 0 |
| 新增回归测试 | 5 | 5 | 0 |
| 烟雾测试 | 8 | 8 | 0 |
| **总计** | **147** | **147** | **0** |

### 新增测试断言

| 测试 | 内容 |
|------|------|
| `test_negation_no_cross_clause_fragments` | 验证不产生跨句碎片 |
| `test_negation_positive_terms_clean` | 验证正面词正确 |
| `test_clarification_has_answerable_question` | 验证追问文本可回答 |
| `test_ui_page_has_answer_buttons` | 验证页面有答案按钮 |
| `test_pending_severity_not_blocked_service` | 验证 pending 状态返回追问 |

---

## 浏览器验收结果

输入: "腰痛伴腿麻，没有无力，有腰椎间盘突出。"

| 区域 | 验证 | 状态 |
|------|------|------|
| 已明确 | 腿麻、腰痛 | ✅ |
| 已经排除 | **仅"无力"**（无碎片） | ✅ |
| 追问卡片 | "请确认：神经症状确认（麻/不稳）" | ✅ |
| 答案按钮 | ✅有 / ❌没有 / ❓不确定 | ✅ |
| 点击"没有" | 重新调用 API，刷新结果 | ✅ |
| 安全提示 | "需要和您确认几个问题" | ✅ |
| 不展示图谱 | 默认页面无 Cytoscape | ✅ |
| 不展示操作图 | 中性轮廓 SVG | ✅ |

---

## 未修改

- Neo4j 数据库：未修改
- `app/main.py`：未修改
- `app/agent/response_builder.py`：未修改
- `app/agent/image_retriever.py`：未修改
- 红旗分层规则：未修改
- 路由逻辑：未修改

---

## Demo 启动命令

```bash
cd "颐而康_腰臀腿_Neo4j沙盒_V1.0"
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
# 浏览器访问 http://localhost:8000/demo
```
