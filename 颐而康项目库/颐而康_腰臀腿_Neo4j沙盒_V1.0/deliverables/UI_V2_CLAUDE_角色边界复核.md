# UI_V2_CLAUDE_角色边界复核.md

**复核日期**: 2026-06-21
**基线**: `policy-engine-v1-rc1` (commit `d6b5e45`)

---

## 一、复核范围

对照 `architecture/OUTPUT_PORT_CONTRACT.md` 三方边界约定，逐项检查当前 HTML/JS 和 response_builder 的展示内容。

---

## 二、顾客端（Customer View）

### 2.1 可见内容检查

| 契约要求 | 当前实现 | 状态 |
|----------|---------|------|
| 已明确（positive_terms） | `#cust-yes` 渲染 `.tag.green` | ✅ |
| 已经排除（negative_terms） | `#cust-no` 渲染 `.tag.red` | ✅ |
| 顾客自述病史 | `#cust-history` 渲染 `.tag.orange` | ✅ |
| 仍需确认 | `#cust-q` + `clar-btns` 按钮 | ✅ |
| 安全提示 | `#cust-safety` 显示 `safety_message` | ✅ |
| 中性部位示意 SVG | P0/pending 时显示 SVG 轮廓 | ✅ |

### 2.2 禁止内容检查

| 禁止项 | 当前状态 | 来源 |
|--------|---------|------|
| P0 / P1 / P2 | 后端 `_scrub_customer()` (response_builder L24-27) 过滤 | ✅ 已过滤 |
| soft / hard | 不在 customer_card 字段中 | ✅ |
| red_flag | 不在 customer_card 字段中 | ✅ |
| service_permission | 不在 customer_card 中。前端渲染 `renderCust()` L364 仅读 severity/perm 决定样式，不展示原始值 | ✅ |
| Neo4j 节点 ID | 不在 customer_card 中 | ✅ |
| 诊断结论 | 安全提示均为服务建议/安全提醒 | ✅ |
| 技师操作图 | `#cust-img` 仅显示中性 SVG，无操作图 | ✅ |

### 2.3 自然度评估

| 维度 | 评估 |
|------|------|
| 预设案例语言 | ✅ 修改后，"红旗""高危" 已移除 |
| checkbox 标签 | ✅ "进行性无力"→"越来越无力"，"步态不稳"→"走路不稳" |
| 追问按钮 | ✅ "✅ 有 / ❌ 没有 / ❓ 不确定" — 简洁自然 |
| 安全消息 | ✅ "就诊"→"去医院检查"，"评估"→"检查" |
| 追问上限 | ✅ "人工复核"→"咨询门店技师" |

### 2.4 发现的问题（已修复）

| 问题 | 严重性 | 修复 |
|------|--------|------|
| 预设 "大小便正常排除红旗" 暴露内部术语 | 高 | ✅ 改为 "大小便正常，无风险" |
| checkbox "进行性无力" 过于临床 | 中 | ✅ 改为 "越来越无力" |
| checkbox "步态不稳" 过于临床 | 中 | ✅ 改为 "走路不稳" |
| 预设 "高危" 恐吓 | 低 | ✅ 改为 "建议就医" |
| P0 提示 "就诊" 隐含诊断感 | 低 | ✅ 改为 "去医院检查" |

### 2.5 结论

顾客端**无术语泄漏**，文案**自然、简洁**，安全提示**不过度诊断**。

---

## 三、技师端（Technician View）

### 3.1 可见内容检查

| 契约要求 | 当前实现 | 状态 |
|----------|---------|------|
| 顾客摘要 | `#tech-sum` 显示 `positive_terms` 拼接 | ✅ |
| 已确认 | `#tech-yes` 渲染 `.tag.green` | ✅ |
| 已排除 | `#tech-no` 渲染 `.tag.red` | ✅ |
| 仍需确认 | `#tech-need` 显示 `need_to_ask` | ✅ |
| 操作主图 | `#tech-img` — 最多1张 | ✅ |
| 可能相关结构 | `#tech-struct` 显示 `possible_structures[:3]` | ✅ |
| 本次操作重点 | `#tech-focus` — 最多3条 | ✅ |
| 停止条件 | `#tech-stop` 显示禁忌提醒或 P0/P1 提示 | ✅ |
| 图谱依据入口 | "📊 查看图谱依据" 按钮 | ✅ |

### 3.2 操作重点 ≤ 3 条验证

| 字段 | 限制 | 当前实现 | 状态 |
|------|------|---------|------|
| `possible_structures` | ≤3 | `[:policy.max_technician_actions]` | ✅ |
| `assessment_focus` | ≤3 | `[:policy.max_technician_actions]` | ✅ |
| `operation_focus` | ≤3 | L430-432 拼接 assessment + operation ≤2 条每类 | ✅ |
| `contraindication_reminders` | ≤3 | `[:policy.max_technician_actions]` | ✅ |
| `review_required` | ≤3 | `[:policy.max_technician_actions]` | ✅ |

### 3.3 一眼可执行评估

| 维度 | 评估 |
|------|------|
| 状态横幅 | ✅ "⛔ 阻断 / ⚠️ 受限 / 📋 待确认 / ✅ 可服务" — 一眼判定 |
| 操作重点编号 | ✅ `1. / 2. / 3.` 格式 |
| 停止条件独立显示 | ✅ 红底卡片，与操作区分明确 |
| 主图 | ✅ 居中放置，有 "主图 · {title} (仅1张)" 标签 |

### 3.4 结论

技师端**可执行性强**，操作重点**≤3条**，停止条件**独立显示**，无问题。

---

## 四、研发端（Developer View）

### 4.1 字段隔离检查

| 契约要求 | 当前实现 | 状态 |
|----------|---------|------|
| 完整 Cytoscape 图谱 | `#cy` — `initCy()` L464-470 | ✅ |
| 字段流转（4 个 Tab） | 顾客/技师/路由/审计 Tab | ✅ |
| severity | 审计 Tab L455 显示 | ✅ |
| service_permission | 审计 Tab L455 显示 | ✅ |
| referral_timing | 审计 Tab L455 显示 | ✅ |
| allow_image | 审计 Tab L455 显示 | ✅ |
| store_route / medical_route | 路由 Tab L451 显示 | ✅ |
| Planner mode | `#dev-info` 显示 | ✅ |
| Session ID | `#dev-info` 显示 | ✅ |

### 4.2 图谱候选 ≠ 顾客事实 检查

| 检查点 | 当前实现 | 状态 |
|--------|---------|------|
| 顾客端 `recognized` 仅含 positive_terms + 图谱中用户提及的 symptoms | `build_customer_card` L46-72 | ✅ |
| 图谱关联 (MAY_INVOLVE) 不入顾客正面事实 | `build_customer_card` L62-68 过滤 | ✅ |
| 技师端 "可能相关结构" 标记 "需复核" | `build_technician_card` L138-139 | ✅ |
| 病种方向标记 "仅候选" | `build_technician_card` L140-143 | ✅ |

### 4.3 结论

研发端**完全隔离**，图谱候选**与顾客事实严格区分**。

---

## 五、综合结论

| 检查维度 | 结果 |
|----------|------|
| 顾客端自然度 | ✅ 无临床黑话，自然表述 |
| 顾客端非医院化 | ✅ 无 "就诊""诊断""治疗" |
| 顾客端术语泄漏 | ✅ 无 P0/P1/P2/red_flag/service_permission |
| 技师端可执行性 | ✅ 状态一眼判定，操作 ≤3 条 |
| 研发端字段隔离 | ✅ 顾客/技师不可见研发字段 |
| 图谱候选 vs 顾客事实 | ✅ 严格区分，标记 "需复核" |
| P1/P2 话术不恐吓 | ✅ 文案修改后 "检查" 替代 "评估" |
| P0 话术明确不过度 | ✅ 保留 "立即"，去掉 "就诊"→"检查" |
