# SY-RT005 诊断输出契约 · 返修回执（第 2 轮）

## 〇、首轮为什么不能验收（已逐条认领）

| # | 缺陷 | 实情 |
|---|---|---|
| 1 | 契约只写进 `stage_a.main` | **属实**。真实链路是 `process_case.execute → case_spec.planning`，我那处是死代码 |
| 2 | `diagnosis_inputs` 不允许 `[]`；原文绑定未做 | 属实 |
| 3 | 医学关键词门（"变应性"）+ `UNKNOWN_MARKERS` 语义门 | 属实，会误拒条件候选 |
| 4 | Stage C 未消费校对账本；补充问诊只显示卡片 | 属实 |
| 5 | 推送记账错误 | 属实：课程库 `codex/sy-r4-resp55` 不是授权备份 |
| 6 | 未走既有 readiness/API0 真实 worker 出新收据 | 属实 |

## 一、返修内容

### 1. 契约接进真实路径
`case_spec.planning`（`full_clinical` 时）在 `AB_PLAN_SCHEMA` 之后追加 `DIAGNOSIS_CONTRACT`；`review_semantic_plan` 之后调用
`validate_diagnosis_contract(plan, visit["query"] + canonical(context))`。compact 恢复路径同样带契约文本。

**证据**：`stage_a_messages.api0.json` 为 API0 真实 worker 实际发送的 Stage A 消息（3 条），含 `diagnosis_inputs` 契约与 schema。

### 2. 允许空病名 + 原文逐字绑定
- `diagnosis_inputs` 必须显式给出，**允许 `[]`**（无自带病名病例）；
- 非空项：`name_raw` 非空且**逐字命中**原文/既往历史；`fact_ids` **非空**、存在，且被引用事实的 `text` 逐字命中原文。

### 3. 删除医学关键词门
- 删掉"变应性不在事实文字就抛错"；
- 删掉 `UNKNOWN_MARKERS` 语义判断（未知事实作反对不再被程序拒绝）；
- 程序只做**结构 / 引用 / 原文**核对；仍保留"声明已确立必须有支持事实"（无证不升级，属结构约束）。
- 契约文本里也不再出现"变应性"示例（API0 消息已核：`含变应性 False`）。

### 4. Stage C 消费校对账本 + 补充问诊真提交
- `process_case` 的 Stage C payload 新增 `diagnosis_ledger`（病名原文+来源、各诊断支持/反对/待核首次事实ID）与 `diagnosis_ledger_note`；
  **payload 保持合法 JSON**（首版我把说明拼在 JSON 外，被既有测试抓出，已改）。
- 前端：`refinement_options` 由"插入文本"改为**勾选即确认**，走既有"确认补充 → 追加「问诊补充：用户确认…」 → 重发"链路；未勾选不提交，不造 0/阴性。

### 5. 推送实况（更正）
| 项 | 值 |
|---|---|
| 唯一授权备份 | `https://github.com/alphafengpaihuai/shouyi-research-backup.git` |
| 授权分支 | `codex/sy-r4-resp55` = **`7f25649234e072c4b161a6b09ac38f7a9e07f244`** |
| 该远端 HEAD | `400fb539a0eab3fa9f434c32145fb72f2aaa9b08` |
| 我上轮误建 | `https://github.com/alphafengpaihuai/Desktop.git` 的 `codex/sy-r4-resp55` = `61b30427b614519c2dba94cddb28981f8068ecc5` |
| 处置 | **未删除、未改写**，保留为证据；本轮起未再向任何 `codex/*` 推送 |

### 6. 收据流程
按既有 `bridge → worker --api0-fake-executor` 真实装配出新收据，**未放宽 SHA**。
readiness 仍报 `API0_RECEIPT_MODULE_SHA_MISMATCH:stage_a` 与 `CODE_SHA_MISMATCH`（因本轮改动），**未刷新基线**。

## 二、测试（命令 / 退出码 / 日志）

| 命令 | 结果 |
|---|---|
| `venv python test_diagnosis_contract.py` | **13/13 PASS，exit=0**（`test_contract.rework.log`） |
| `pytest tests/{test_r9_convergence_and_fixes,test_resp55,test_choice_json_punctuation}.py` | **62 passed + 10 subtests，exit=0**（`pytest.rework.log`） |
| `node test_diagnosis_text.mjs` | 6/6 PASS，exit=0 |
| `tsc -p tsconfig.json --noEmit` | exit=0 |
| API0 真实 worker 装配（9136/9137） | `state=COMPLETED, api0_fake_executor=true` |

**复用测试抓到的回归**：我把说明文字拼进 Stage C payload，`test_resp55` 两条因 `JSONDecodeError` 失败 → 改为 payload 内字段后 62 passed。

新增正负例：无病名（`[]` 通过）、条件候选（变应性 differential 通过）、明确未知作反对（通过）、name_raw 改写（拒）、事实文本非原文（拒）、fact_ids 空（拒）、已确立无支持（拒）。

## 三、前后 SHA / 实际加载路径

| 项 | 值 |
|---|---|
| R9 | `f9eb1e4` → 第1轮 `2253595` → **第2轮 `00596933e538afd544d5b93eb0c87b5699ebb6e7`** |
| UI | `a9f5f6a` → **第2轮 `fb3197c4e2aa0358c83f2b0ec88b1900adc2740b`** |
| graph | `b432adfe928051af6f65820099cc350827d7674c0f76b7f332883b2267ed2994`（未改） |
| LIVE_RELEASE | `.../real_bridge/LIVE_RELEASE.json`（`R20261205-zhuye`） |
| 源码 SHA | `stage_a 4bc9753f…`、`case_spec 098a7c82…`、`process_case bddcd16a…`、`worker 48630a04…` |

差分：`r9.rework.patch`、`candidate-ui.rework.patch`、`r9.stage_a.patch`、`candidate-ui.before.patch`、`candidate-ui.before.sha.txt`。

## 四、剩余缺口

1. 真实临床模型实测（按裁决由 Codex 安排）；
2. 浏览器渲染未验（9222 未监听）；
3. compact 恢复路径只加了契约文本，未单独加原文绑定用例；
4. readiness 基线未重签。
