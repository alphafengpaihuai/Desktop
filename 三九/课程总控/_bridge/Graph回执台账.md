守一 Graph 回执台账
（权威副本：本文件；Library 页面为镜像；判定以回执 JSON 与 git 提交为准）

■ 2026-12-04 · SY-ISSUE-20261204-03（条件边核验）
问题：Graph 是否已结构化保存方剂原载加减条件边
结果：rt_conditional_action 566 条（如「胸胁痞满甚者，加香附、瓜蒌」），来源 542 条 shouyi_current_reference + 22 条 r31t36_conditional_addon
关键：auto_apply 全为 0 —— 存了，但不自动执行，需消费方显式查询
边界：只回答「有没有存」，这些条件边的医学正确性未审
证据：回执/GRAPH_COND_EDGE_20261204_03.json

■ 2026-12-04 · 剂量回退（药典）
缺剂量行 8384；药典目录可覆盖 6628（79%，但只有上限无下限）
剩余 1756 行 / 382 味无药典条目；别名归一仅救回 41 味
根因：药典目录 177 味 vs 全库 832 味（21%）
需要的补件：catalog 增补至 832 味 + 每条补 adult_lower_g
证据：回执/PHARMACOPEIA_FALLBACK_20261204.csv / .json

■ 2026-12-04 · GRAPH-GAP-SCAN（全库扫描）
Graph b432adfe9280…（zhuye，与 22:32 冻结一致）
病种 576 ｜ 方证路径 3081 ｜ 药材行 29529
剂量未核 28970 / 29529（98%），其中 8384 行连剂量值都没有
病种几乎不缺：575/576 有病种都有路径（仅「成人斯蒂尔病」缺）
组成状态：BASE_VERIFIED_VARIANT_OR_PROVENANCE_PENDING 1917；SOURCE_REVIEW_PENDING 633
重复方：106 组（同病种同名方 2–3 份）
待答问题：见 回执/GRAPH_GAP_SCAN_20261204.json 的 requested_from_data_owner

■ 2026-12-04 · SY-ISSUE-20261204-02
路径存在但来源待核：F00323（吞咽困难→痰气交阻→启膈散）/ F01870（贲门失弛缓→痰气交阻→启膈散）
audit：composition_status=BASE_VERIFIED_VARIANT_OR_PROVENANCE_PENDING；flags=POTENTIAL_HIDDEN_MODIFICATION_OR_ALIAS；source_ids=R113_INTERNAL_00213
结论：不得据此放行，也不得据此永久排除；须逐条核组成与剂量来源后另行裁决
证据：回执/GRAPH_PATH_20261204_02.json（含 zhuye 交叉核验，结论一致）

■ 2026-12-04 · SY-ISSUE-20261204-01
Graph 8500448cf9a0c148b99462a8b5cba4ff901e17c3bf624600acb52c2904ccfdfa
首个失败点：graph_key_probe；kind=NONE_REPRODUCED
待核键：吞咽困难 / 贲门失弛缓 / 胃食管反流 / 食管炎 → 全部命中（D0101 / D0582 / D0506 / D0622）
结论：上游所报「M2 缺病种键」在当前 Graph 的 disease 目录中未复现；M1/M2 工作簿与病种路由是另一份产物，本回执不覆盖
证据：Library libfile_6e708088d2a08191b94abd20a64cd7f3；git 分支 harness/receipts-20261204
