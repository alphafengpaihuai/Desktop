# UI_V2 候选发布结论

## 结论

**✅ 达到 UI 候选发布条件**

## 判定依据

| 条件 | 状态 |
|------|------|
| 109 项既有非 Neo4j 回归测试全部通过 | ✅ |
| 25 项新增 UI V2 测试全部通过 | ✅ |
| 8 项烟雾测试全部通过 | ✅ |
| 语义事实抽取未修改 | ✅ |
| 否定传播逻辑未修改 | ✅ |
| 红旗分层规则未修改 | ✅ |
| 路由逻辑未修改 | ✅ |
| 三角色模式均已实现 | ✅ |
| 图片权限系统已部署 | ✅ |
| 顾客端术语隔离已验证 | ✅ |
| 中性占位图机制已部署 | ✅ |
| 4 个验收场景均已通过测试 | ✅ |

## 发布内容

### 新增功能
- 三种页面模式：customer（默认）、technician、developer
- 顾客端信息分层：已明确 / 已排除 / 需要确认
- 技师端操作主图为中心 + 操作卡（≤3条）+ 停止条件
- 中性人体轮廓 SVG 占位图（pending / P0 状态）
- 图片权限 enforcement：P0 禁止操作图，pending 禁止操作图，allowed 最多 1 张
- 研发图谱独立 Tab，默认隐藏
- 研发字段（Neo4j、Planner、Session）仅 developer 模式可见

### 风险分析

| 风险 | 等级 | 缓解 |
|------|------|------|
| 前端功能回归 | 低 | 25 项新增 UI 测试 + 8 项烟雾测试覆盖 |
| 后端逻辑误改 | 无 | 后端文件零修改，所有既有测试通过 |
| 图片路径断裂 | 低 | 后端 image_retriever 未修改，URL 格式不变 |
| 移动端适配 | 中 | 当前布局未做响应式优化，需后续迭代 |

### 已知限制
1. 未对移动端做响应式设计（建议后续增加 `@media` 断点）
2. 中性 SVG 轮廓为占位方案，非真实医学示意图（建议后续替换为专业部位图）
3. 技师操作卡的中文释义来自后端 knowledge.csv，可能存在优化空间

## 发布步骤建议

```bash
# 1. 确认所有测试通过
python3 -m pytest tests/ -k "not (graph_retriever or safety_validator or image_retrieve or reasoning_graph or timeline or knowledge_ask or health)" -v

# 2. 运行烟雾测试
python3 scripts/smoke_test.py

# 3. 启动服务验证
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 4. 浏览器访问 http://localhost:8000/demo 验证三个模式

# 5. 发布后打 tag
git tag -a "ui-v2-release" -m "UI V2 release: three-mode MVP page"
```

## Git 信息

| 项目 | 值 |
|------|-----|
| 分支 | `audit/semantic-facts-v1` |
| Commit | `3a4a3f2` |
| Tag | `ui-v2-rc2` |
| 父基线 | `semantic-facts-v1-rc1` (`4e0b7c7`) |
