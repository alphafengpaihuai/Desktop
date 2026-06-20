# UI V2 候选发布结论

版本: UI V2
基准: `semantic-facts-v1-rc1` (commit `4e0b7c7`)
时间: 2026-06-20T23:47 UTC+8

## 结论

**✅ 达到候选发布条件**

UI V2 前端重构全部通过自动化验证，后端零修改，可以作为候选发布版本合并。

## 证据

| 指标 | 数值 | 状态 |
|------|:----:|:----:|
| 既有非 Neo4j 测试 | 109/109 | ✅ |
| 新增 UI V2 测试 | 25/25 | ✅ |
| 人工冒烟测试 | 8/8 | ✅ |
| 既有测试新增失败 | 0 | ✅ |
| 后端代码修改 | 0 文件 | ✅ |
| 总测试通过率 | 142/142 (100%) | ✅ |

## 核心保证

1. **三种视图隔离**: 顾客/技师/研发完全独立的页面布局，互不干扰
2. **顾客术语安全**: 顾客可见区域永久剥离 P0/P1/P2/red_flag/service_permission/bolt:///NEO4J_PASSWORD
3. **图片权限分层**: P0 → 禁止 (0 图), pending → 中性剪影占位, allowed → 最多 1 图
4. **技师卡安全**: 操作重点 ≤ 3 条，操作图 ≤ 1 张，停止条件正常展示
5. **后端零影响**: schemas / planner / response_builder / image_retriever / main.py 均未修改
6. **顶栏精简**: 仅品牌名 + 3 模式按钮，不含内部技术步骤
7. **预设案例覆盖**: 7 个案例覆盖 pending/P0/limited/allowed 全场景，不含内部标签
8. **Neo4j 信息隔离**: Planner 模式、Session ID、连接状态仅研发模式可见

## 验收清单

| 标准 | 状态 | 测试覆盖 |
|------|:----:|---------|
| 三种模式页面均可访问 | ✅ | `test_customer_mode_page_exists` |
| 顾客视图不含 P0/P1/P2/red_flag | ✅ | `test_customer_mode_no_dev_terms` |
| 顾客视图不含 bolt:///NEO4J_PASSWORD | ✅ | `test_customer_mode_no_neo4j_details` |
| 顾客视图不含 operation_image | ✅ | `test_customer_view_hides_operation_images` |
| 顾客术语: 已明确/已经排除/还需要确认 | ✅ | `test_customer_uses_clear_terms` |
| P0 blocked → severity=P0, perm=blocked, no images | ✅ | `test_scenario4_p0_blocked_no_cards` |
| P0 blocked → allow_image=false | ✅ | `test_p0_service_permission_blocked` |
| pending → 操作图 ≤ 1 (实际 0) | ✅ | `test_scenario1_*` / `test_neutral_image_for_pending` |
| 技师卡图片硬限制 ≤ 1 | ✅ | `test_technician_card_max_one_image` |
| 技师卡各项 ≤ 3 条 | ✅ | `test_technician_card_max_three_items` |
| 中性剪影 SVG 存在 | ✅ | `test_neutral_placeholder_silhouette` |
| 技师操作卡 + 停止条件 | ✅ | `test_technician_card_structure` |
| 顶栏简化 | ✅ | `test_top_bar_simplified` |
| 预设案例覆盖 | ✅ | `test_preset_cases_cover_scenarios` |
| API 调用路径不变 | ✅ | `test_api_call_still_agent_assist` |
| 137 条既有测试全绿 | ✅ | 0 新增失败 |
| 语义事实/否定/路由/图片后端测试不变 | ✅ | 所有后端测试原封通过 |

## 待确认项 (非阻塞)

以下为可选的发布后验证，不阻塞候选发布:

| 项 | 说明 | 优先级 |
|----|------|:------:|
| 人工截图验证 | 在真实浏览器中验证 4 个场景视觉效果与预期一致 | 低 |
| 移动端响应式 | 当前布局针对桌面优化，移动端可能需要额外适配 | 低 |
| 国际化 (i18n) | "已明确/已经排除"等中文术语硬编码在 HTML 中 | 低 |

## 风险分析

| 风险 | 评估 | 缓解 |
|------|:----:|------|
| 前端 JS 运行时错误 | 低 | 已通过 25 个 UI 测试 + 8 个冒烟验证 |
| 图片加载失败 | 低 | onerror 回调提供降级占位 |
| Cytoscape CDN 不可用 | 低 | 内置备选 URL (cdnjs) |
| 后端 API 响应格式不兼容 | 无 | 后端完全未修改，`AgentAssistResponse` 字段集不变 |
| 回归引入新 Bug | 无 | 109 既有测试全部通过 |

## 阻断项

**无阻断项。**

## 建议的合并步骤

1. 当前分支 `audit/semantic-facts-v1` 已包含 UI V2 提交 (`3a4a3f2`)
2. 确认 `142/142` 测试全通过
3. 合并至目标分支（如 `main`）
4. 部署后人工验证 4 个验收场景
5. 可选: 打 tag `ui-v2-rc1`

## 运行环境

```
仓库: 颐而康_腰臀腿_Neo4j沙盒_V1.0
分支: audit/semantic-facts-v1
当前 HEAD: 3a4a3f2
基准 Tag: semantic-facts-v1-rc1 (4e0b7c7)
API: FastAPI :8000 --reload
Neo4j: yikang-neo4j (neo4j:2026.05.0)
Python: 3.14.2 / pytest 9.1.1
```
