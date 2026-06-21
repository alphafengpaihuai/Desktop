# Knowledge Base Audit — 身体部位问诊配置与按摩手法注意事项

## 审计日期
2026-06-21

## 审计范围
5 身体部位（腰臀腿 / 颈肩臂 / 胸背 / 膝踝足 / 头颈）的：
- 快速安全筛查问题
- 常见补充问诊配置
- 按摩手法注意事项 / 禁忌提醒 / 停止条件

## 审计方法
- 读取 `app/static/config/safety_screen_questions.json` — 前端问诊配置
- 读取 `app/agent/schemas.py` — 后端 TechnicianCard / PolicyDecision / ImageAsset 字段
- 读取 `app/agent/response_builder.py` — TechnicianCard 构建逻辑
- 读取 `knowledge_base/policy_engine.py` — PolicyDecision 16 字段
- 读取 `app/agent/planner.py` — `_determine_severity()` 红旗关键词与 fact_key 映射
- 读取 `app/main.py` — `/safety-screen` 端点 HARD_FACT_KEYS / ONSET_CONFIRM_KEYS
- 读取 `app/config.py` — DANGEROUS_TECHNIQUES 全局列表
- 读取 `TRIGGER_POINT_IMAGE_COVERAGE.csv` — 77 张触发点图片覆盖
- 读取 `exports/YEK_LOW_BACK_AGENT_DEMO_V1.0/current_nodes.csv` — Neo4j 节点导出（1843 行）

## 审计结论摘要

| 类别 | 状态 | 数量 |
|------|------|------|
| 已有可直接使用 | 安全筛查 JSON 配置（5 部位）| 1 文件 |
| 已有但未挂接 | 触发点图片 body_region 映射 | 77 张图片 |
| 缺失需补表 | 解剖部位按摩手法注意事项 | 0 条现有数据 |
| 缺失需补表 | region→structure→caution 知识映射 | 0 条现有数据 |
| 部分缺失 | 背部 fact_key 后端识别 (HARD_FACT_KEYS) | 仅 5 个 key |

---

## Part 1: 已有可直接使用字段

### 1.1 安全筛查问诊配置 (`app/static/config/safety_screen_questions.json`)

**已完整覆盖 5 部位，三层问题：**

| 部位 key | 中文 | priority_questions | background_questions | common_inquiry |
|----------|------|-------------------|---------------------|----------------|
| `low_back_leg` | 腰臀腿 | 6 题 | 3 题 | 5 题 |
| `neck_shoulder_arm` | 颈肩臂 | 5 题 | 3 题 | 4 题 |
| `chest_back` | 胸背 | 5 题 | 3 题 | 4 题 |
| `knee_ankle_foot` | 膝踝足 | 5 题 | 3 题 | 4 题 |
| `head_neck` | 头颈 | 5 题 | 3 题 | 4 题 |

**已使用**：前端 `startSafetyScreen()` + `submitSafetyScreen()` 完整消费。

### 1.2 TechnicianCard 字段 (`app/agent/schemas.py`)

| 字段 | 类型 | 数据来源 | 已使用 |
|------|------|----------|--------|
| `possible_structures` | `list[str]` | 图谱检索 `possible_structures` | 是 |
| `assessment_focus` | `list[str]` | 图谱 `body_regions` + `symptoms` | 是 |
| `operation_focus` | `list[str]` | 图谱 `disease_directions` + `prognosis` | 是 |
| `contraindication_reminders` | `list[str]` | DANGEROUS_TECHNIQUES 全局列表 | 是 |
| `review_required` | `list[str]` | 图谱 NEED_REVIEW + 策略分层 | 是 |
| `stop_conditions` | `list[str]` | PolicyDecision.stop_conditions | 是 |
| `trigger_point_images` | `list[TriggerPointImageInfo]` | 图片 manifest 匹配 | 是 |

**全部 7 个字段已挂接到前端。**

### 1.3 PolicyDecision 字段 (`knowledge_base/policy_engine.py`)

**16 个字段全部已在 `AgentAssistResponse` 和前端使用：**
`route`, `decision_status`, `red_flag_result`, `red_flag_severity`, `service_permission`, `service_block_reason`, `referral_timing`, `allow_service_recommendation`, `allow_technician_card`, `allow_image`, `allowed_image_types`, `max_images`, `max_technician_actions`, `stop_conditions`, `stop_current_service`, `need_retriage`

### 1.4 后端识别的 fact_key（`app/main.py`）

| 类别 | fact_keys | 说明 |
|------|-----------|------|
| HARD_FACT_KEYS | `major_trauma`, `bowel_bladder_abnormality`, `perineal_numbness`, `fever`, `cancer_history` | 5 个 hard key，backend 会触发 PolicyEngine |
| ONSET_CONFIRM_KEYS | `progressive_weakness`, `gait_instability` | 2 个需确认 key |
| **未识别的新 key** | 见下方缺口表 | 13 个新 key 无后端处理 |

---

## Part 2: 已有但未挂接字段

### 2.1 触发点图片 body_region 映射

`TRIGGER_POINT_IMAGE_COVERAGE.csv` 包含 77 个触发点 ID（如 `epicranius`, `scalenes`, `quadratus_lumborum`），每个有 `muscle_zh` 中文名。
`ImageAsset.body_region` 字段存在于 schema，`ImageRetrieveRequest.body_regions` 也支持按部位过滤。

**未挂接内容**：
- 触发点 → body_region 映射关系未结构化到 5 部位的 config
- 前端未按 selectedRegion 过滤展示相关肌肉/结构图片

### 2.2 Neo4j 结构节点（`exports/YEK_LOW_BACK_AGENT_DEMO_V1.0/current_nodes.csv`）

包含 1843 行节点，节点类型包括 `MuscleTriggerPoint`, `Muscle`, `Disease`, `Symptom`, `ServiceRoute` 等。
`graph_scope` 字段值为 `low_back_core`（仅腰臀腿图谱范围）。
**其他 4 个部位的图谱节点数据不存在**。

### 2.3 `assess_focus` / `operation_focus` 的图谱填充

`response_builder.py` 中 `assessment_focus` 和 `operation_focus` 从图谱检索结果动态填充：
- `assessment_focus`: "评估区域：{body_region}" + "主诉症状：{symptom}"
- `operation_focus`: "方向参考：{disease_direction}" + "预后参考：{prognosis}"

**不需要额外配置**，因为数据源来自图谱检索。

---

## Part 3: 缺失需补字段

### 3.1 解剖部位按摩手法注意事项 — 完全缺失

**现有代码中没有任何以下字段**：
- `caution_title` / `caution_text`（解剖部位专用注意事项）
- `anatomical_region_cautions`（解剖区域注意事项列表）
- `applicable_structure`（适用解剖结构）
- `severity_level` / `blocked_when`（注意事项触发条件）
- `stop_condition_link`（停止条件与部位/结构的关联）

**现状**：
- `contraindication_reminders` 仅填充全局 `DANGEROUS_TECHNIQUES`（针刺/干针/小针刀/正骨强扳等），与具体身体部位无关
- `stop_conditions` 仅由 PolicyDecision 的 severity 决定，无部位级停止条件
- 前端 `renderTechCautions()` 已就位，等待数据填充

**需补字段**（见 Part 5 PATCH 方案）。

### 3.2 PolicyEngine 缺口 — 新 fact_key 未识别

安全筛查 config 新增的 fact_key 未被后端 HARD_FACT_KEYS 识别：

| 新 fact_key | 属于部位 | 建议归类 | 风险 |
|-------------|----------|----------|------|
| `chest_pain` | 胸背 | hard | 胸痛需与心脏事件鉴别 |
| `breathing_difficulty` | 胸背 | hard | 呼吸症状可能危重 |
| `severe_headache` | 头颈 | hard | 突然剧烈头痛需排除脑血管事件 |
| `speech_facial` | 头颈 | hard | 言语不清/面部麻木需排除卒中 |
| `vertigo` | 头颈 | hard | 眩晕需排除中枢病变 |
| `vision_change` | 颈肩臂 | hard | 视力变化需排除血管/神经 |
| `cannot_bear_weight` | 膝踝足 | hard | 无法负重需排除骨折 |
| `arm_weakness` | 颈肩臂 | onset_confirm | 手臂无力可能神经源性 |
| `dizziness_balance` | 颈肩臂 | hard | 头晕不稳可能神经源性 |
| `knee_locking` | 膝踝足 | hard | 膝盖卡住可能半月板/游离体 |

**这些 fact_key 目前透传至 `/safety-screen` 但不触发 PolicyEngine 决策。**

---

## 结论

1. **已有可直接使用**：安全筛查 JSON 已完整覆盖 5 部位三层问题；TechnicianCard 7 字段完整；PolicyDecision 16 字段完整
2. **已有但未挂接**：77 张触发点图片的 body_region 映射（通过 `canonical_key` 可间接匹配）；前端未按 selectedRegion 筛选图片；
   **LINK_触发点肌骨联动.csv 已含 79 条触发点按摩禁忌数据（已挂接到 massage_cautions.json v1.1.0）**
3. **缺失需补**：13 个新 fact_key 未被后端 HARD_FACT_KEYS 识别（**已补**：PATCH 2 扩展至 13 个 key）
4. **暂时不要动**：PolicyEngine 决策矩阵（本轮禁止）；Neo4j 医学节点（只有腰臀腿图谱范围，其他 4 部位缺图谱数据）；DANGEROUS_TECHNIQUES 全局列表（非部位级）
