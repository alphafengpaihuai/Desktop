# 当前运行基线 — 红旗分层规则改造前快照
生成时间: 2026-06-20T14:41:27.060178+00:00
## 代码仓库
- 路径: /Users/fangxuan/Desktop/颐而康项目库/颐而康_腰臀腿_Neo4j沙盒_V1.0
- Git 分支: test/redflag-tiered-baseline
- Git commit: 3a19b6259129ee7820b72cd2ed51f8048a0d23b8
- 状态: 初始提交，包含所有 app/tests/scripts/data 生产代码
## Python 环境
- Python: 3.14 (.venv)
- FastAPI + uvicorn
- neo4j driver (python)
- Pydantic v2+
## 启动入口
- 主模块: app/main.py
- 命令: uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
## 配置
- 环境: .env (NEO4J_URI/USER/PASSWORD/DATABASE)
- 应用: app/config.py (GRAPH_SCOPE=low_back_core, GRAPH_VERSION=v0.2)
## 运行时数据源
- Neo4j 图数据库 (1844节点 / 1879关系)
- 图片 Manifest: data/anatomy_images/image_manifest.csv (audit_status=已可运行)
## 测试
- pytest: 118 passed (Neo4j运行时) / 95 passed (Neo4j未运行时)
