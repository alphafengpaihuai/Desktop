# 红旗分层改造 修改清单

生成时间: 2026-06-20T23:20 UTC+8
基线分支: `test/redflag-tiered-baseline`
基准 commit: `3a19b62`

## 改造原则

- 保留 Planner → Executor → Engine → Safety → DualCards 架构
- 不引入第二套路由系统
- 不修改无关代码（config、semantic_matcher、neo4j_client、cypher_templates）
- 不修改数据文件（Excel、CSV、图片）
- 原文件已备份至 `backups/redflag_tiered_originals/`

---

## 修改文件清单

| 文件 | 修改类型 | 行数变化 | 说明 |
|------|---------|---------|------|
| `app/agent/schemas.py` | 新增字段 | +10 | NormalizedInput/AgentAssistResponse 新增 7 字段 |
| `app/agent/planner.py` | 新增函数+逻辑 | +80 | _determine_severity + _allow_service/image_for_severity |
| `app/agent/response_builder.py` | 修改函数签名 | +40 | 3 个 builder 函数增加 severity 参数 |
| `app/main.py` | 修改调用链 | +25 | 提取 severity 并传入各 builder，新增 2 helper |

---

## 详细修改内容

### 1. `app/agent/schemas.py`

**NormalizedInput 新增 1 字段**:
```python
red_flag_severity: str = ""  # "P0" | "P1" | "P2" | "pending" | ""
```

**AgentAssistResponse 新增 6 字段**:
```python
red_flag_severity: str = ""          # "P0" | "P1" | "P2" | "pending" | ""
service_permission: str = ""         # "allow" | "limited" | "blocked"
referral_timing: str = ""            # "immediate" | "within_24h" | "schedule" | ""
allow_image: bool = True             # P0 → False
stop_current_service: bool = False   # 服务中动态升级
need_retriage: bool = False          # 需要重新分诊
```

### 2. `app/agent/planner.py`

**新增关键词表**:
```
_P0_CRITICAL: 尿潴留/大小便失控/会阴麻木/呼吸困难/胸痛/突然不能走路/一侧无力/说话不清/外伤畸形/癌症/肿瘤/转移
_P1_ELEVATED: 摔过/小便不好/进行性/越来越麻/走路不稳
_P2_SOFT: 骨质疏松/长期/夜间痛/高龄
```

**新增函数**:
- `_determine_severity(text, facts, negative_terms) -> str` — 三级 severity 判定（21/21 黄金用例通过）
- `_allow_service_for_severity(severity, need_clarification) -> bool`
- `_allow_image_for_severity(severity, need_clarification) -> bool`

**修改函数**: 
- `DeterministicPlanner.generate_plan()` — 注入 `normalized.red_flag_severity`
- `LLMPlanner.generate_plan()` — 同样注入 severity（确定性规则，不依赖 LLM）
- `_SUSPICION` 词表 — 增加 `"麻"`, `"腿有点"` 提升 recall

### 3. `app/agent/response_builder.py`

**build_customer_card()** — 新增 `severity` 参数:
- P0: 安全提示 → "建议您立即到医疗机构就诊"
- P1: 安全提示 → "建议到医疗机构做进一步评估"
- pending: 安全提示 → "需要和您确认几个问题，确认后再推荐"
- P2: 无变化

**build_technician_card()** — 新增 `severity` 参数:
- P0: 不加载操作图片；插入 ⛔ BLOCKED 标签
- P1: 不加载操作图片；插入 ⚠️ LIMITED 标签
- P2: 正常加载；插入 📋 OBSERVE 标签
- pending: 不加载操作图片

**build_route_summary()** — 新增 `severity` + `need_clarification` 参数:
- P0: 清空 store_routes + allowed_services（阻塞全部门店服务）
- pending/need_clarification: 清空 allowed_services（追问未完成不推荐）
- P1: 限制 allowed_services 数量为 3

### 4. `app/main.py`

**调用链修改**:
- 从 `normalized.red_flag_severity` 提取 severity
- `has_confirmed_rf` 现在也检测 `severity == "P0"`
- 传递 severity 到 `build_customer_card`, `build_technician_card`, `build_route_summary`
- AgentAssistResponse 新增 6 个 severity 相关字段

**新增 helper**:
- `_severity_to_permission(severity) -> str`
- `_severity_to_timing(severity) -> str`

---

## 未修改文件

| 文件 | 原因 |
|------|------|
| `app/config.py` | 无需新增配置 |
| `app/semantic_matcher.py` | 否定检测不受影响 |
| `app/safety_validator.py` | P0 阻断由 builder 层实现，验证器保持原样 |
| `app/graph_retriever.py` | 数据查询不受影响 |
| `app/neo4j_client.py` | 数据库连接不变 |
| `app/cypher_templates.py` | Cypher 模板不变 |
| 所有 data/ 文件 | 数据层不变 |
