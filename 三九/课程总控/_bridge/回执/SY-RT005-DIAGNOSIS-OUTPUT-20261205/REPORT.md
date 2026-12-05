# SY-RT005 诊断输出契约 · 施工回执

**判决遵守**：本轮零真实临床模型请求（`model_calls_this_round = 0`），未触碰 Graph `b432adfe`、Workflow 架构与 CURRENT。

## 一、现场固定（先留存，后改动）

| 仓库 | 分支 | 前 | 后 | 推 |
|---|---|---|---|---|
| R9 candidate_repo | `codex/r9-architecture-convergence` | `f9eb1e4` | `2253595` | 否（origin 为本机共享目录） |
| candidate-ui | `codex/ui-deepseek-reuse-01` | `a9f5f6a` | `57b52eb` | 否（origin 同为共享目录） |

差分文件：
- `candidate-ui.before.patch`（我接手前的未提交增量，26KB，640 行）
- `candidate-ui.before.sha.txt`（14 个改动文件逐文件 SHA）
- `candidate-ui.after.patch`、`r9.stage_a.patch`
- `stage_a.py.before`（原文件副本，用于回退比对）

**没有整文件回退/覆盖**：前端增量先 diff + 逐文件 SHA 留存，再在其上继续修改。

## 二、实际加载路径

| 项 | 路径 | SHA256 |
|---|---|---|
| LIVE_RELEASE | `.../real_bridge/LIVE_RELEASE.json` | release `R20261205-zhuye` |
| graph | `.../zhuye_source_generation_20261204/candidate.sqlite` | `b432adfe928051af…` |
| binding | `.../zhuye_source_generation_20261204/RUNTIME_BINDING.json` | `b69429c32f6a5c6e…` |
| index | `.../zhuye_source_generation_20261204/precomputed_index.json` | `0dd4e2e6df337448…` |
| stage_a.py | `R9/records/SY-R4-WQ2-SIMPLE-01/stage_a.py` | 前 `abf2b49a…` → 后 `79558b25…` |

## 三、改了什么（只修实际缺口）

### R9 · Stage A（同一次主调用内，未增加调用）

1. 新增 `DIAGNOSIS_CONTRACT` 并追加到同一条 plan 消息：
   - `diagnosis_inputs`：病名原文 `name_raw` 照抄不改写；`source` 限 `SELF_REPORT/PRIOR_DOCTOR/EXAM/CURRENT_VISIT/UNKNOWN`；`fact_ids` 指向 `clinical_facts`；
   - 每个 `hypotheses` 增加 `support_fact_ids / oppose_fact_ids / pending_fact_ids`；
   - 明确禁止：给病名加事实里没有的属性（如"变应性"）、把缺失资料当阴性、把未核实资料放进反对证据。
2. `AB_PLAN_SCHEMA` 增补 `diagnosis_inputs` 结构（保持 `additionalProperties` 宽松，不新增顶层必填，避免破坏既有计划）。
3. 新增纯代码校验 `validate_diagnosis_contract(plan)`：
   - 事实 ID 引用完整性（病名输入 + 三类证据）；
   - 病名原文非空、来源枚举合法；
   - `CONFIRMED/CURRENT/ACTIVE` 必须有支持事实；
   - 病名出现"变应性"而事实无此依据 → 拒；
   - 未知/未查事实进入 `oppose_fact_ids` → 拒（缺资料不作阴性）。
4. 真实路径启用该校验；未新增模块、未改 Workflow。

### 前端 · 诊断输出可复制块

- `diagnosisText.ts`：`buildDiagnosisText`（西医病名/中医病名证型/方名/药味**每行四味**/服法/建议剂数）、`provenanceLines`（病名原文+来源）、`competitionLines`（支持/反对/待核 ID + 未选用标注 + 竞争说明）。
- `AssistantMessage`：新增 `DiagnosisPanel`，整段可复制（正文+来源+竞争），来源与竞争以 `<details>` 折叠，不占正文。
- `refinement_options` 进对话流：新增 `useRefinement`，run 自带的选项优先于 `/suggestions` 兜底，以"点一条→填入草稿"方式提交，未填不当作 0/阴性。
- 后端 `_completed_payload` 增加 `diagnosis` 透传（D/Z/处方/诊断输入/假设/refinement/竞争说明）。

## 四、测试与退出码

```
venv python test_diagnosis_contract.py   exit=0  9/9 PASS   → test_contract.log
node /tmp/test_diagnosis_text.mjs        exit=0  6/6 PASS   → test_diagnosis_text.log
tsc -p tsconfig.json --noEmit            exit=0
rspack dev server                        compiled successfully（多次）
```

覆盖的断言：原病名保留、支持/反对/待核 ID 引用、未证属性不升级、缺资料不作阴性、确认诊断必须有支持事实、四味换行、服法/剂数、来源原文、竞争折叠内容。

## 五、API0 及子进程装配验证（隔离端口，不碰 9034）

```
port 9134 --api0-fake-executor  →  state=COMPLETED  api0_fake_executor=true
输出含【API0_FAKE_BOUNDARY_TEST · 非真实医学输出】边界头，药味已四味一行
```

日志：`api0_bridge.log`、`api0_assembly.ndjson`。

## 六、未做与缺口

| # | 缺口 | 原因 / 下一步 |
|---|---|---|
| 1 | 真实临床模型实测 | 按裁决由 Codex 安排限定实测；本轮 0 请求 |
| 2 | 浏览器渲染验证 | 9222 调试端口未监听（Edge 未运行），仅验 tsc + rspack 编译 |
| 3 | 剂量人群范围（儿童折算） | 规则未落代码检查，避免机械折算，待与"不拼条款成患儿执行量"一并设计 |
| 4 | readiness 基线 | 出现 `API0_RECEIPT_MODULE_SHA_MISMATCH:stage_a`、`CODE_SHA_MISMATCH`，因本轮改动所致，**未**刷新基线清单（避免掩盖改动） |
| 5 | 后台未知字段 | 透传已含 `diagnosis_inputs/hypotheses`；`final.json` 未新增独立字段，仍在 raw 记录中保留 |

## 七、边界

仅代码与离线测试；未发真实模型请求；未改 Graph / Workflow / CURRENT / 守护 / 凭证；未恢复小时监听、未做 APK 与四诊模态。
