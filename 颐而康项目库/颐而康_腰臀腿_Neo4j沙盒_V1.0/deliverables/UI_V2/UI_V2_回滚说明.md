# UI V2 回滚说明

版本: UI V2
基准: `semantic-facts-v1-rc1` (commit `4e0b7c7`)
时间: 2026-06-20T23:47 UTC+8

## 1. 回滚原理

UI V2 的变更仅限于前端页面和测试文件，所有后端文件完全未修改。因此回滚只需恢复 `index.html` 和测试文件即可，不涉及任何后端代码、数据库或配置。

## 2. Git 回滚 (推荐)

### 2.1 单文件回滚

```bash
cd 颐而康_腰臀腿_Neo4j沙盒_V1.0

# 回滚前端页面到 semantic-facts-v1-rc1 版本
git checkout 4e0b7c7 -- app/static/index.html

# 回滚演示页测试
git checkout 4e0b7c7 -- tests/test_demo_page.py
```

### 2.2 删除新增测试文件

```bash
cd 颐而康_腰臀腿_Neo4j沙盒_V1.0

# 删除 UI V2 新增的测试文件
rm tests/test_ui_v2_modes.py
rm tests/test_ui_v2_scenarios.py
```

### 2.3 完整回滚 (一键)

```bash
cd 颐而康_腰臀腿_Neo4j沙盒_V1.0

git checkout 4e0b7c7 -- app/static/index.html tests/test_demo_page.py
rm -f tests/test_ui_v2_modes.py tests/test_ui_v2_scenarios.py
```

## 3. 完整分支回滚 (极端情况)

如果 UI V2 和 semantic-facts-v1 都需要完全回退:

```bash
cd 颐而康_腰臀腿_Neo4j沙盒_V1.0

# 回退到 redflag-tiered 基线 (commit 3a19b62)
git checkout 3a19b62 -- app/agent/planner.py app/agent/response_builder.py \
  app/agent/schemas.py app/main.py app/static/index.html tests/test_demo_page.py

# 删除所有 semantic-facts + UI_V2 新增文件
rm -f tests/test_semantic_fact_extraction.py tests/test_negation_propagation.py \
  tests/test_dynamic_question_dedup.py tests/test_graph_polarity.py \
  tests/test_card_image_permission.py tests/test_ui_v2_modes.py \
  tests/test_ui_v2_scenarios.py
```

## 4. 回滚验证

回滚后运行验证命令:

```bash
cd 颐而康_腰臀腿_Neo4j沙盒_V1.0

# 应该回到 semantic-facts-v1-rc1 的 109 通过基线
.venv/bin/python -m pytest tests/ \
  --ignore=tests/test_demo_cases.py \
  --ignore=tests/test_graph_retriever.py \
  --ignore=tests/test_agent_assist_api.py \
  --ignore=tests/test_health.py \
  --ignore=tests/test_ui_v2_modes.py \
  --ignore=tests/test_ui_v2_scenarios.py \
  -q

# 预期: 109 passed
```

## 5. 回滚影响范围

### 5.1 会回滚的内容

| 文件 | 回滚到的版本 |
|------|------------|
| `app/static/index.html` | semantic-facts-v1-rc1 (1694 行) |
| `tests/test_demo_page.py` | semantic-facts-v1-rc1 (原始断言) |
| `tests/test_ui_v2_modes.py` | 删除 |
| `tests/test_ui_v2_scenarios.py` | 删除 |

### 5.2 不受影响的内容

| 类别 | 说明 |
|------|------|
| 后端代码 | `schemas.py`, `planner.py`, `response_builder.py`, `image_retriever.py`, `main.py` 均未修改，无需回滚 |
| Neo4j 数据库 | 数据不变 |
| 图片文件 | 图片文件不变 |
| CSV/Excel 数据 | 数据不变 |
| `.env` 配置 | 配置不变 |
| Git 其他分支 | 不受影响 |
| semantic-facts-v1 后端改造 | 不受影响 (回滚仅影响前端) |

## 6. 快速参考

| 操作 | 命令 |
|------|------|
| 回滚 index.html | `git checkout 4e0b7c7 -- app/static/index.html` |
| 回滚 demo 测试 | `git checkout 4e0b7c7 -- tests/test_demo_page.py` |
| 删除新增测试 | `rm tests/test_ui_v2_modes.py tests/test_ui_v2_scenarios.py` |
| 查看当前状态 | `git diff --stat HEAD` |
| 验证回滚 | `pytest tests/ --ignore=... -q` (预期 109 passed) |

## 7. 回滚决策树

```
需要回滚吗？
├── 仅前端展示问题
│   └── 使用 2.3 一键回滚 (仅 index.html + 测试)
├── UI V2 整体不满意
│   └── 使用 2.3 一键回滚 (仅 index.html + 测试)
├── 后端也出了问题
│   └── 使用 3. 完整分支回滚 (回退到 redflag-tiered 基线)
└── 不需要回滚
    └── 不做任何操作
```
