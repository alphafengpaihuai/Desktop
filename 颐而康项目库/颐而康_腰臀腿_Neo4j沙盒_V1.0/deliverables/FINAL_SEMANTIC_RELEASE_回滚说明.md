# 语义事实改造 最终发布 回滚说明

版本: semantic-facts-v1-rc1

## 回滚方法

### Git 回滚 (推荐)

```bash
cd 颐而康_腰臀腿_Neo4j沙盒_V1.0
git checkout 3a19b62 -- app/agent/planner.py app/agent/response_builder.py app/agent/schemas.py app/main.py app/static/index.html
```

3a19b62 = redflag-tiered-baseline 冻结 commit

### 文件级回滚

原始备份: `backups/redflag_tiered_originals/`

```bash
cp backups/redflag_tiered_originals/planner.py app/agent/planner.py
cp backups/redflag_tiered_originals/response_builder.py app/agent/response_builder.py
cp backups/redflag_tiered_originals/schemas.py app/agent/schemas.py
cp backups/redflag_tiered_originals/main.py app/main.py
```

### 回滚验证

```bash
.venv/bin/python -m pytest tests/ --ignore=tests/test_demo_cases.py --ignore=tests/test_graph_retriever.py --ignore=tests/test_agent_assist_api.py --ignore=tests/test_health.py -q
# 应 95/95 通过 (回退到 redflag-tiered 基线)
```

## 不影响范围

- Neo4j 数据库: 不变
- 图片文件: 不变
- CSV/Excel 数据: 不变
- .env 配置: 不变
- Git 其他分支: 不变
