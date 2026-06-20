# 红旗分层改造 回滚说明

生成时间: 2026-06-20T23:20 UTC+8

## 回滚方法一览

| 回滚级别 | 操作 | 耗时 |
|----------|------|------|
| 文件级回滚 | 从 backups/ 复制单个文件 | <10s |
| 全量回滚 | 从 `backups/redflag_tiered_originals/` 恢复全部 6 个文件 | <30s |
| Git 回滚 | `git checkout 3a19b62 <file>` | <10s |
| 基线回滚 | `git checkout 3a19b62 -- .` 恢复到改造前 commit | <30s |

## 文件级回滚

原始文件备份位置:

```
backups/redflag_tiered_originals/
├── schemas.py
├── planner.py
├── response_builder.py
├── main.py
├── safety_validator.py
└── graph_retriever.py
```

### 恢复单个文件

```bash
cd /Users/fangxuan/Desktop/颐而康项目库/颐而康_腰臀腿_Neo4j沙盒_V1.0
cp backups/redflag_tiered_originals/main.py app/main.py
```

### 恢复全部文件（全量回滚）

```bash
cd /Users/fangxuan/Desktop/颐而康项目库/颐而康_腰臀腿_Neo4j沙盒_V1.0
for f in app/agent/schemas.py app/agent/planner.py app/agent/response_builder.py app/main.py app/safety_validator.py app/graph_retriever.py; do
    cp "backups/redflag_tiered_originals/$(basename $f)" "$f"
done
```

### Git 回滚

```bash
# 回滚全部到基线 commit
git checkout 3a19b62 -- .

# 或回滚单个文件
git checkout 3a19b62 -- app/main.py
```

## 回滚后验证

```bash
# 1. 语法检查
.venv/bin/python -m py_compile app/agent/schemas.py app/agent/planner.py app/agent/response_builder.py app/main.py

# 2. 运行非 Neo4j 测试
.venv/bin/python -m pytest tests/ -v --tb=short -k "not neo4j and not agent_assist_api and not demo_cases and not graph_retriever and not health"

# 3. 确认 severity 字段不复存在
.venv/bin/python -c "
from app.agent.schemas import NormalizedInput, AgentAssistResponse
n = NormalizedInput()
assert not hasattr(n, 'red_flag_severity') or n.red_flag_severity == ''
print('OK: severity fields removed')
"
```

## 不影响的范围

回滚不会影响:

| 维度 | 说明 |
|------|------|
| 数据库 | Neo4j 图数据完全不变 |
| 配置 | .env 未修改 |
| 静态资源 | images/ 未修改 |
| Git 历史 | 未提交，回滚不产生 commit |
| 其他分支 | 只在 test/redflag-tiered-baseline 分支 |

## 风险矩阵

| 风险 | 概率 | 影响 | 缓解 |
|------|------|------|------|
| 回滚后忘记重启 | 低 | 服务仍用新代码 | 自动 --reload 检测 | 
| 备份文件被误删 | 低 | 无法文件级回滚 | Git 3a19b62 commit 作为备份 |
| 回滚不完整 | 低 | 部分文件仍为新代码 | 验证步骤 2-3 可检测 |
