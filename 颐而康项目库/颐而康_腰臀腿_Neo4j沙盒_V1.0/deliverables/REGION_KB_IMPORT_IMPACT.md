# Knowledge Base Import Impact Analysis — 问诊配置与按摩手法注意事项补表

## 版本
- 基线：`ui-layout-refactor-v1.0` (commit `17011d8`)
- PATCH 版本：`region-kb-patch-v1.0`

## 补表方案总览

### PATCH 1: 按摩手法注意事项配置（新建文件）
- **文件**：`app/static/config/massage_cautions.json`（新建）
- **内容**：MASSAGE_CAUTION_PATCH.csv 中的 21 条注意事项记录
- **格式**：JSON，按 `region_key` 分组，每组包含 `cautions[]` 数组

### PATCH 2: 后端 HARD_FACT_KEYS 扩展
- **文件**：`app/main.py`（修改 1 行）
- **变更**：`HARD_FACT_KEYS` 集合添加 8 个新 key

### PATCH 3: 前端 `common_inquiry` 渲染（可选）
- **文件**：`app/static/index.html`（修改）
- **变更**：在 detail 收集阶段渲染 `common_inquiry` 问题

---

## 影响面分析

### PATCH 1: massage_cautions.json

| 维度 | 说明 |
|------|------|
| **影响模块** | 前端 `renderTechCautions()` 函数 |
| **向后兼容** | 完全向后兼容 — 新文件不存在时前端 fallback 到现有逻辑 |
| **数据来源** | 各部位 | 腰臀腿 5 条, 颈肩臂 4 条, 胸背 4 条, 膝踝足 4 条, 头颈 4 条 = 21 条 |
| **运行时依赖** | 依赖 `selectedRegion` (前端全局变量, 已有) |
| **PolicyEngine 影响** | 零 — 纯前端渲染数据 |
| **测试影响** | 需新增 `test_massage_caution_config` 测试 JSON 可解析且含 5 个 region_key |
| **Neo4j 影响** | 零 — 不涉及图谱查询 |
| **回滚方案** | 删除 JSON 文件即可，前端自动 fallback |

### PATCH 2: HARD_FACT_KEYS 扩展

| 维度 | 说明 |
|------|------|
| **影响模块** | `app/main.py` `/safety-screen` 端点 |
| **新增 key** | `chest_pain`, `breathing_difficulty`, `severe_headache`, `speech_facial`, `vertigo`, `vision_change`, `cannot_bear_weight`, `dizziness_balance` |
| **行为变化** | 这些 fact_key 的 yes 回答 → 触发 `hard_confirmed` → 进入 PolicyEngine → 可能 P0 blocked |
| **PolicyEngine 矩阵** | 不改 — 仅传 severity 和 facts，矩阵自身逻辑不变 |
| **向后兼容** | 兼容 — 仅在新增 fact_key 出现时触发新行为；原有 fact_key 行为不变 |
| **风险** | 这些新 key 对应的红旗词（如"胸痛"）已在 `_P0_CRITICAL` 中，但当前仅通过 free_text 匹配触发。补 HARD_FACT_KEYS 后可通过结构化答案直接触发，增加准确性 |
| **测试影响** | 需新增 2-3 条测试：胸痛 yes → blocked, 眩晕 yes → blocked, 无法负重 yes → blocked |
| **回滚方案** | 删除新增 key 即可，无其他代码污染 |

### PATCH 3: common_inquiry 渲染（可选）

| 维度 | 说明 |
|------|------|
| **影响模块** | 前端 `startSafetyScreen()` 或新增 `startDetailInput()` |
| **行为变化** | 安全筛查 cleared 后在 detail 阶段显示部位对应的 `common_inquiry` 问题 |
| **复杂程度** | 需引入新 workflow 状态 `DETAIL_INPUT` |
| **优先级** | 低 — 当前安全筛查链路完整，common_inquiry 属于增强 |

---

## 导入执行顺序

```
Step 1: 新建 app/static/config/massage_cautions.json（PATCH 1）
Step 2: 修改 app/main.py 扩展 HARD_FACT_KEYS（PATCH 2）
Step 3: 修改 app/static/index.html renderTechCautions() 消费新 JSON（PATCH 1 前端挂接）
Step 4: (可选) 前端 common_inquiry 渲染（PATCH 3）
Step 5: 运行全量回归测试
Step 6: 提交、打 tag
```

---

## 风险评估

| 风险项 | 等级 | 说明 | 缓解措施 |
|--------|------|------|---------|
| 新 massage caution 内容质量 | 低 | 数据来源于 `LINK_触发点肌骨联动.csv`（79条触发点记录），经过去重、5部位映射后提取 21 条 | 完全可追溯到原始 CSV 行号（TMLxxxx），后续审核直接对照原表 |
| PATCH 2 新增 HARD_FACT_KEYS 过度拦截 | 低 | 可能导致更多 cases 进入 blocked | 只在 yes 回答时触发，且需要二次确认弹窗 |
| 前端 JavaScript 解析新 JSON 失败 | 低 | JSON 语法错误或字段不匹配 | 编译时校验 JSON 格式，前端 try-catch 包装 |
| 与现有 Neo4j 图谱内容冲突 | 无 | 不涉及图谱 | — |
| 与 PolicyEngine 矩阵冲突 | 无 | 不修改决策矩阵 | — |

---

## 最终结论

### 1. 哪些内容已存在，只需挂接
- 安全筛查问诊配置（`safety_screen_questions.json`）— **已完成挂接**
- TechnicianCard 7 字段 — **已完成挂接**
- PolicyDecision 16 字段 — **已完成挂接**
- 77 张触发点图片 body_region 映射 — **已挂接至图片匹配逻辑，需按 selectedRegion 过滤展示**

### 2. 哪些内容必须补表
- **解剖部位按摩手法注意事项**（PATCH 1：新建 `massage_cautions.json`）— **本轮必须完成**
- **新增 fact_key 后端识别**（PATCH 2：扩展 `HARD_FACT_KEYS`）— **建议本轮完成**（不补则胸背/头颈/膝踝足的安全筛查埋 key 但不触发阻断）

### 3. 哪些内容暂时不要动
- PolicyEngine 决策矩阵 — 本轮禁止
- `_P0_CRITICAL` / `_P1_ELEVATED` 关键词列表 — 属于 PolicyEngine 范围
- Neo4j 医学图谱内容 — 仅 `low_back_core` 范围有数据，其他 4 部位图数据不存在
- `DANGEROUS_TECHNIQUES` 全局列表 — 非部位级且与 PolicyEngine 耦合
- TechnicianCard 结构 — 字段已稳定
- `common_inquiry` 渲染 — 属增强功能，可后续迭代
