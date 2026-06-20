# 运行仓库对齐报告

生成时间: 2026-06-20T22:50 UTC+8

## 结论：三套独立系统

经全盘扫描确认，存在 **两套独立系统** + **一套知识包**，Claude 审计的 Prompt 与 Cursor 修改的 Neo4j 沙盒分属不同仓库。

### 仓库1: 颐而康运行库（全量生产系统）
- **路径**: `/Users/fangxuan/Desktop/颐而康项目库/颐而康运行库/`
- **入口**: `pain_agent/app_v2.py`（Streamlit，非 FastAPI）
- **架构**: Session Engine + LLM + Excel KB（v9.2.2P / V1.5）+ 完整 Prompt 体系
- **Prompt 位置**: `prompts/v92/`（5个文件）+ `pain_agent/prompts/`（4个文件）
- **知识库**: Excel-based（`颐而康AI知识库_V9.2.2P_PLUS_PATCH2_RUNTIME_MINIMAL.xlsx` 等）
- **红旗模块**: 有完整的 `red_flag_evaluator.py`、`red_flag_policy.py`、`redflag_suspect.py`
- **运行状态**: 未在本机运行（Streamlit 8501 端口无进程）
- **Git**: 2 次提交（PATCH2 RUNTIME_MINIMIZE + PATCH3 DIAG）
- **Claude 当前审核对象**: ✔ 是本仓库的 Prompt

### 仓库2: 颐而康_腰臀腿_Neo4j沙盒_V1.0（GraphRAG MVP）
- **路径**: `/Users/fangxuan/Desktop/颐而康项目库/颐而康_腰臀腿_Neo4j沙盒_V1.0/`
- **入口**: `app/main.py`（FastAPI，端口 8000）
- **架构**: Planner → Executor → Engine → Safety → DualCards（确定性/可选LLM）
- **知识库**: Neo4j 图数据库（1844 节点 / 1879 关系）+ CSV manifest
- **运行状态**: ✔ 当前 FastAPI 在 8000 端口运行
- **Git**: 1 次提交（redflag-tiered-baseline 分支）
- **Cursor 当前工作仓库**: ✔ 是本仓库

### 知识包: 颐而康疼痛知识图谱试点包_V1.1
- **路径**: `/Users/fangxuan/Desktop/颐而康项目库/颐而康疼痛知识图谱试点包_V1.1/`
- **内容**: 候选图谱 CSV + P0 审核 Excel（非运行时加载）

### 其他目录
- `颐而康腰臀腿图谱_V0.3_复盘时间第一批/` — 增量导入包（已纳入 Neo4j）
- `颐而康腰臀腿图谱_V0.4_诊断鉴别疗程预后第二批.zip` — 增量导入包（已纳入 Neo4j）
- `pain_agent_demo_v0_1/` — 独立 demo 项目（未在运行）

---

## 三者真实关系

```
颐而康运行库（全量生产）
  ├─ 有完整 Prompt（V9.2.2P + red_flag 模块）
  ├─ 使用 Streamlit + Excel KB
  ├─ Claude 在审计此仓库的 Prompt
  └─ 不与 Neo4j 沙盒共享代码

颐而康_腰臀腿_Neo4j沙盒_V1.0（GraphRAG MVP）
  ├─ 运行在 FastAPI 8000 端口
  ├─ 使用 Neo4j 图数据库
  ├─ Cursor 在此仓库工作
  └─ 不与运行库共享代码

→ 两个独立的代码体系，共享同一个知识域（颐而康疼痛），但实现完全不同
```

---

## 当前运行确认

| 项目 | 结果 |
|------|------|
| FastAPI 8000 端口 | ✔ 运行中（PID 4246, 94671） |
| Streamlit 8501 端口 | 无进程 |
| 运行代码来源 | `颐而康_腰臀腿_Neo4j沙盒_V1.0/app/main.py` |
| Neo4j 连接 | `bolt://localhost:7687` |
| 当前分支 | `test/redflag-tiered-baseline` |

---

## 修改决策

**修改目标仓库**: `颐而康_腰臀腿_Neo4j沙盒_V1.0`（Neo4j GraphRAG MVP）

**不修改**: `颐而康运行库`（pain_agent、Prompt 体系、Excel 知识库）

**改造策略**: 按照 Neo4j 沙盒的实际架构（Planner → Executor → Engine → Safety → DualCards），
在确定性 Planner 中新增 severity 判断，在 response_builder 中增加分层路由和图片权限，
不引入运行库的完整 Prompt 体系或第二套路由系统。

### 可直接修改的文件（6 个）
1. `app/agent/schemas.py` — 新增 6 个字段
2. `app/agent/planner.py` — 新增 `_determine_severity()` 函数
3. `app/agent/response_builder.py` — 分层 customer/technician/route/images
4. `app/main.py` — 传递 severity 到卡构建器
5. `app/graph_retriever.py` — 增加 severity 传递
6. `app/safety_validator.py` — 增加 severity 验证

### 不得修改的文件
- `颐而康运行库/` 下任何文件（非当前仓库）
- `app/config.py`（配置不变）
- `app/semantic_matcher.py`（否定检测不变）
- `app/neo4j_client.py` / `app/cypher_templates.py`（数据层不变）
- 所有 Excel / CSV 数据文件
- 所有 prompts/ 目录（沙盒无此目录）
