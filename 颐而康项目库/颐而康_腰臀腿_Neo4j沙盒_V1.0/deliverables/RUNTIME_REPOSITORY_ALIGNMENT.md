# 运行仓库对齐报告

生成时间: 2026-06-20T23:09 UTC+8

## 一、当前运行状态

| 项 | 值 |
|----|-----|
| 运行仓库 | `颐而康_腰臀腿_Neo4j沙盒_V1.0` |
| 当前分支 | `audit/semantic-facts-v1` |
| API 服务 | FastAPI `--reload` 8000 端口 |
| 进程 PID | 94671 (Python uvicorn) |
| Neo4j 容器 | `yikang-neo4j` (neo4j:2026.05.0) |
| 节点总数 | 1844 |
| 知识库格式 | CSV (data/) + Neo4j 图 |
| 图片目录 | `data/anatomy_images/runtime/` |
| Claude 分支 | `feature/semantic-facts-v1` (尚未创建 on this repo) |

## 二、仓库关系

```
颐而康_腰臀腿_Neo4j沙盒_V1.0  ← Cursor 审计仓库 (audit/semantic-facts-v1)
  ├─ 运行 FastAPI :8000
  ├─ 连接 Neo4j localhost:7687
  ├─ Claude 计划创建 feature/semantic-facts-v1 在此仓库
  └─ 当前被 Cursor audit 分支 audit/semantic-facts-v1 检查

颐而康运行库  ← 独立的 Streamlit + Excel KB 仓库
  └─ 当前未运行，与 Neo4j 沙盒无代码共享
```

## 三、截图对应的仓库

确认：浏览器访问 `http://127.0.0.1:8000/demo` 对应 `颐而康_腰臀腿_Neo4j沙盒_V1.0` 的 `/demo` 页面。

Claude 计划在此仓库创建 `feature/semantic-facts-v1` 分支进行语义改造。

## 四、结论

运行仓库与 Claude 目标仓库 **是同一个**。Cursor 审计分支 `audit/semantic-facts-v1` 用于独立审计，不会污染 Claude 的计划分支。

**不阻止合并**。审计和补丁在 audit 分支进行，可作为 Claude 功能分支的独立参考。
