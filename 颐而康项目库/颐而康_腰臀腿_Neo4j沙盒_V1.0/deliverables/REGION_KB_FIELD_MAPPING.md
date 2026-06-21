# Knowledge Base Field Mapping — 问诊配置与按摩注意事项字段映射

## 1. 问诊配置字段映射

### 1.1 `safety_screen_questions.json` → 前端渲染

| JSON 字段 | 前端使用位置 | 渲染函数 | 是否需改代码 |
|-----------|-------------|----------|-------------|
| `regions.{key}.priority_questions[]` | 中列 `cust-step2-content` | `startSafetyScreen()` → `safety-questions` div | 否（已完成） |
| `regions.{key}.background_questions[]` | （待挂接） | 暂不在 UI 单独渲染 | 需新增 detail 阶段渲染 |
| `regions.{key}.common_inquiry[]` | （待挂接） | 暂不在 UI 单独渲染 | 需新增 detail 阶段渲染 |
| `question_id` | question card `id` + DOM 引用 | `safetyQuestionMap[qid]` | 否 |
| `display_text` | `.q-text` 内容 | 直接 innerHTML | 否 |
| `fact_key` | POST `/safety-screen` body | `safetyAnswers[qid]` + fact_key 映射 | 否 |
| `risk_level` | `.q-num` 标签（⚠重要 / 需确认） | 条件渲染 | 否 |
| `policy_input_key` | 后端 PolicyEngine 输入 | `/safety-screen` endpoint → `policy_input_key` | 否（仅腰臀腿的 6 个 key 有后端处理，其余传递到 `policy_decision`） |
| `needs_onset_confirmation` | onset 确认标记 | `onset_confirmation_needed[]` 列表 | 否 |
| `confirm_on_yes` | 二次确认弹窗 | `setSafetyAnswer()` → `confirm-overlay` | 否 |
| `enabled` | 是否渲染问题 | `filter(q => q.enabled)` | 否 |

### 1.2 后端 `/safety-screen` fact_key 识别

| fact_key | 在 HARD_FACT_KEYS? | 在 ONSET_CONFIRM_KEYS? | 触发 PolicyEngine? |
|----------|-------------------|----------------------|-------------------|
| `major_trauma` | YES | NO | YES → P0 |
| `bowel_bladder_abnormality` | YES | NO | YES → P0 |
| `perineal_numbness` | YES | NO | YES → P0 |
| `fever` | YES | NO | YES → P1（通过 has_p1_fact）|
| `cancer_history` | YES | NO | YES → P1（通过 has_p1_fact）|
| `progressive_weakness` | NO | YES | NO → 仅标记 onset_confirmation_needed |
| `gait_instability` | NO | YES | NO → 仅标记 onset_confirmation_needed |
| `chest_pain` | **NO (gap)** | NO | **NO — 仅透传** |
| `breathing_difficulty` | **NO (gap)** | NO | **NO — 仅透传** |
| `severe_headache` | **NO (gap)** | NO | **NO — 仅透传** |
| `speech_facial` | **NO (gap)** | NO | **NO — 仅透传** |
| `vertigo` | **NO (gap)** | NO | **NO — 仅透传** |
| `vision_change` | **NO (gap)** | NO | **NO — 仅透传** |
| `cannot_bear_weight` | **NO (gap)** | NO | **NO — 仅透传** |
| 其他 body-region 专用 key | NO | NO | **NO — 仅透传** |

---

## 2. 按摩手法注意事项字段映射

### 2.1 现有字段 → 前端挂接

| 后端字段 | 来源 | 前端渲染位置 | 当前状态 |
|----------|------|-------------|---------|
| `tc.contraindication_reminders` | `response_builder.py` 行 169 — 全局 DANGEROUS_TECHNIQUES | 技师端中列 `tech-cautions` | 已挂接，但内容为全局危险手法列表（`禁止使用：针刺` 等），非解剖部位级 |
| `tc.review_required` | `response_builder.py` 行 172-193 — 图谱 NEED_REVIEW + severity 分层 | 技师端中列 `tech-cautions` | 已挂接，内容为 `⛔ P0明确高危` / `⚠️ P1风险升高` 等策略提示 |
| `tc.stop_conditions` | `PolicyDecision.stop_conditions` | 技师端右列 `tech-stop` | 已挂接，内容为 `P0明确高危:禁止门店操作` 等固定文本 |

### 2.2 PATCH 新增字段 → 挂接方案

**数据来源**：`backup_before_6_primary_images/LINK_触发点肌骨联动.csv`（79 条触发点记录，含 30 个独立触发点）。

字段映射：

| LINK CSV 列 | 映射到 JSON 字段 | 说明 |
|-------------|-----------------|------|
| `trigger_point_id` | `source_trigger_point` | 触发点 ID，可追溯来源 |
| `muscle_zh` | `caution_title` | 肌肉中文名作为注意事项标题 |
| `触发点禁忌/慎用` | `caution_text` | 直接使用的禁忌文本 |
| `V8.5推拿相关肌肉/筋膜/神经` | `applicable_structure` | 相关解剖结构 |
| `V8.5重点松解路径` | `technique_pathway` | 推荐松解手法路径 |
| `body_region` | `source_body_region` | 原始 body_region 值（如"颈肩/上肢"） |

body_region 映射规则（22 个细粒度值 → 5 个粗粒度 key）：

| PATCH 字段 | 类型 | 说明 | 挂接目标 |
|-----------|------|------|---------|
| `caution_title` | `string` | 注意事项标题 | 技师端 `tech-cautions` 卡片 `.caution-title` |
| `caution_text` | `string` | 注意事项内容 | 技师端 `tech-cautions` 卡片 `.caution-item` |
| `applicable_structure` | `string` | 适用解剖结构 | 技师端 `tech-struct` 关联 |
| `severity_level` | `string` | P0/P1/P2 区分显示 | `service_permission` 联动：blocked 时显示禁忌；limited 时显示注意事项 |
| `blocked_when` | `string` | 阻断条件（自然语言） | 与 `PolicyDecision` 联动，当条件满足时不显示操作性建议 |
| `stop_condition_link` | `string` | 关联停止条件 ID | 指向 `tc.stop_conditions` 对应项 |
| `technician_visible` | `bool` | 是否对技师可见 | 均为 true |
| `customer_visible` | `bool` | 是否对顾客可见 | 均为 false |

### 2.3 渲染优先级规则

```
1. service_permission === "blocked" → 仅显示"暂不建议操作/请先确认"，不显示动作建议
2. service_permission === null (pending) → 同 blocked
3. service_permission === "limited" → 显示 PATCH 中 severity_level=P1/P2 的 caution，禁用 P0 级强禁忌动作提示
4. service_permission === "allowed" → 显示所有 caution 作为参考提醒
5. stop_current_service === true → 仅显示 stop_conditions，隐藏所有操作性内容
```

---

## 3. 字段来源审计链路

```
用户点击人体选区 → selectedRegion (前端全局变量)
  → startSafetyScreen() 读取 safety_screen_questions.json.regions[selectedRegion]
  → 渲染 priority_questions + background_questions
  → submitSafetyScreen() POST /safety-screen
  → 后端 HARD_FACT_KEYS / ONSET_CONFIRM_KEYS 分类
  → 返回 SafetyScreenResponse (safety_screen_status)
  → 若 blocked → _runFullAnalyze() → /agent/assist
      → PolicyEngine.decide(severity, facts) → PolicyDecision
      → build_technician_card(normalized, retrieval, facts, policy) → TechnicianCard
      → AgentAssistResponse(technician_card=...) → 前端 renderTech()
      → 前端 renderTechCautions(d): tc.contraindication_reminders + tc.review_required
                                 + 新增: PATCH massage_cautions[selectedRegion]
```

---

## 4. 禁止修改清单

| 模块 | 禁止原因 |
|------|---------|
| `knowledge_base/policy_engine.py` | PolicyEngine 冻结，决策矩阵不可改 |
| `app/agent/planner.py` `_P0_CRITICAL` / `_P1_ELEVATED` / `_P2_SOFT` | 红旗关键词列表属于 PolicyEngine 范围 |
| `app/agent/schemas.py` `TechnicianCard` 结构 | 字段结构经多次 RC 稳定，禁止增删字段 |
| `app/config.py` `DANGEROUS_TECHNIQUES` | 全局危险手法列表，非本任务范围 |

## 5. 允许的补表范围

| 补表项 | 方式 | 影响 |
|--------|------|------|
| 新增 `app/static/config/massage_cautions.json` | 纯前端配置 JSON，不涉及后端逻辑 | 仅影响技师端 `renderTechCautions()` 渲染 |
| 扩展 `HARD_FACT_KEYS` 集合 | 在 `app/main.py` 添加新 key | 仅影响 `/safety-screen` 的 blocked 判定，不修改 PolicyEngine 矩阵 |
| 前端按 `selectedRegion` 过滤 `trigger_point_images` | 在 `renderTech()` 增加 region 过滤 | 仅影响技师端图片显示顺序 |
