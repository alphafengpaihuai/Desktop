# SY-RT005 定向返修 · 第 3 轮回执

## A. 诊断输出对齐真实 schema

- `final_prescription.members` 真实字段为 `herb / preparation / proposed_g / unit / source_amount / modern_range / dose_ref / patient_verified / dose_status`，原实现只认 `name/spec/dose`，药味会全空 —— 已按真实字段重写，兼容旧 `name/dose`。
- **不自动赋 g**：`unit` 只取原值，缺省不写单位；`proposed_g` 为 null 时不写数字，也不拿 `source_amount` 顶替拟议剂量。
- **治法**：`prescription.treatment` 接通展示；缺省不输出（不编造）。
- **剂数区间**：`course_doses` 支持数字/字符串/`{min,max}`/数组，不再出现 `[object Object]`。
- **剂量来源与范围**（source scope / modern_range / dose_ref / patient_verified / dose_status / 适用人群）单独折叠可查，**与拟议剂量分开**。
- **复制只含处方正文**，不含来源、剂量范围、竞争等研发折叠内容。
- 贯通测试：`build_diagnosis_block(final.json 真实结构) → shouyi→ buildDiagnosisText`，`test_diagnosis_pipeline.mjs` 18/18（含"null 不猜量""不自动补 g""区间不 [object Object]""未知治法不编造"）。

## B. 补充问诊可填数值

- 复用现有 `/suggestions` schema（`input_type/options/assertion`），对 `run_refinement` 行增加**数值输入 + 单位输入**，不新建问诊系统。
- `"0"` 保留、空字符串不当作 0、未填不产生事实。
- 提交走既有"确认补充 → 追加「问诊补充：用户确认…」→ 重发"，并随 `/query` 携带结构化 `selected_options`；bridge→worker 落 `selected_options.json` 并并入 visit context。
- **API0 运输断言**：`selected_options=[{label:每日饮水量,value:"0",unit:"ml"},{label:疼痛性质}]` → `state=COMPLETED`，落盘文件保留 `"value":"0"`，未填项无 value 字段。

## C. 病名与事实绑定

- 新增：`name_raw` 必须**绑定到自己那条 fact 的原文**（允许整句覆盖），仅"各自在本案出现"不再通过。
- 负例：病名绑到另一病名的事实 → 拒（`DIAGNOSIS_NAME_NOT_BOUND_TO_ITS_FACT`）。
- `case_spec.planning` 仅在 `full_clinical` 强制诊断数组，简单查询不受影响。
- 抽出 `compact_system(full_clinical)` 并做函数级测试：完整临床带契约、简单查询不带。

## D. readiness（未用改基线掩盖）

- 走既有 `readiness.run_preflight()` 与 `readiness.current_manifest()`：**API0 预检实际 `ok=True`**，生成含 11 个 `loaded_modules` 的新 manifest；
- 旧快照保留为 `UI_READY_SNAPSHOT.before-20261205-rework.json`，新生成件为 `UI_READY_SNAPSHOT.generated-20261205.json`，差异在 `manifest.diff.json`；
- **检查未取消、未放宽**。服务仍为 `NOT_READY`，原因如实：`API0_RECEIPT_MODULE_SHA_MISMATCH:{stage_a,case_spec,process_case}`、`CODE_SHA_MISMATCH:…`、`SOURCE_COMMIT_MISMATCH`。
- 另有结构性原因：已登记收据对应 graph `72e4…` 与 `host_loading_receipt`，而生产图为 `b432adfe…`；`run_preflight` 产不出该 `code_sha256` 账本。**要绿灯须由有权方用原签字流程重签**，我不擅自造。

## E. 推送

- 未再向任何 `codex/*` 或其它仓库推送；此前误推 Desktop 同名分支已记录，**不作交付**。
- 仅推回执分支 `harness/receipts-20261204`。

## 命令与退出码

| 命令 | 结果 |
|---|---|
| `test_diagnosis_contract.py` | 17/17，exit=0（`test_contract.round3.log`） |
| `pytest`（三文件） | 62 passed + 10 subtests，exit=0（`pytest.round3.log`） |
| `test_diagnosis_pipeline.mjs` | 18/18，exit=0（`test_pipeline.round3.log`） |
| `tsc --noEmit` | exit=0 |
| API0 装配（9141） | `COMPLETED`，selected_options 落盘 |

## 提交

- R9 `4f07e4021513c29db5496f10a20966343c3a43bc`
- UI `c6e022ae312787a42890966171898c51781cf731`
- 本轮 **0 次临床模型请求**；9034 未在生产请求期间重启，隔离端口全部关闭。
