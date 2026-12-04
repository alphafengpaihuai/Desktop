# 守一 · 疾病前置叙述抽取与三类关系核证工单 V2.0

工单号：SY-DZ-PREFIX-NARRATIVE-02
版本：V2.0（替代 V1.0 的 SY-DZ-H-DISEASE-BOUNDARY-01）
执行方：翩翩（云端，长期运行）
验收方：Harness（本地）
范围：首批 3 病 → 10 病 → 100 病 → 600 病，分批交付，不一次放完

---

## 0. 这一版要改什么

V1.0 抽的是"证型—方剂"结构，漏掉了书里**最前面那一段**：

> "梅尼埃病主要牵涉到哪些脏腑，主要考虑哪些脏腑病变……"

人读书时先读这段上下文，再读后面的方案。这段决定"我们该从哪几个方向想问题"，是**疾病级先验**，不是某个证型。

V2.0 把这段单独抽出来，作为独立产物 `disease_prefix`，与证型方案并列，不混在一起。

## 1. 边界（先看，违反即退）

1. **不改 Graph / Workflow / CURRENT**，只交候选。
2. **不写病例原文、患者身份、处方签发内容**。
3. **不补造**：原文没有的脏腑、病性、阶段，一律不写。
4. **不把教材有说成 Graph 有**：必须按第 4 节自查。
5. 允许交"未解决"——标注比编造值钱。

## 2. 抽取对象：疾病前置叙述（disease_prefix）

### 2.1 什么算前置叙述

在"辨证论治/分证论治"之前的**总论段**，典型内容：

- 本病**主要涉及哪些脏腑**（病位）
- 主要**病理因素**（痰、湿、瘀、寒、热、风、虚…）
- 常见**复合病机**（如"痰瘀互结""肝阳上亢兼肝肾阴虚"）
- **阶段演变**（早期/中期/后期，或发作期/缓解期）
- **鉴别边界**（本病与哪些病最容易混）
- **预后与转归**（可逆/不可逆，是否需转诊）

### 2.2 输出字段（每题一个 JSON 对象）

| 字段 | 必填 | 说明 |
|---|---|---|
| `disease.western_name` | 是 | 西医病名（锚点，优先） |
| `disease.tcm_name` | 否 | 中医病名；没有就 null，不许硬套 |
| `disease.graph_disease_id` | 是 | 你在 Graph 里查到的 ID；查不到写 `NOT_FOUND` |
| `prefix.source_ref` | 是 | 来源编号（见 2.4） |
| `prefix.section` | 是 | 章节/页码/小节标题，精确到能回查 |
| `prefix.quote` | 是 | **原文引用**（≤200 字），不许改写 |
| `prefix.organ_systems` | 是 | 病位脏腑，数组；原文没写就 `[]` |
| `prefix.pathogenic_factors` | 是 | 病性因素，数组 |
| `prefix.composite_patterns` | 否 | 复合病机，数组 |
| `prefix.stages` | 否 | 阶段演变，数组（对象：stage/phrase/quote） |
| `prefix.differentials` | 否 | 鉴别边界，数组 |
| `prefix.prognosis` | 否 | 预后转归，字符串 |
| `prefix.evidence_grade` | 是 | 见 2.3 |
| `prefix.scope_limit` | 是 | 适用人群/病期/排除项（一句话） |
| `prefix.counter_or_exclusion` | 否 | 反例或"本书未提"的说明 |

### 2.3 证据分级（必须选一个，不许含糊）

- `A_CONSENSUS`：正式发布的专家共识/指南
- `B_TEXTBOOK`：规划教材（注明版次）
- `C_LITERATURE_DISTRIBUTION`：文献证素分布研究（有样本量，不等于结论）
- `D_SINGLE_STUDY`：单项研究/个案
- `E_UNRESOLVED`：只拿到摘要、拿不到全文

### 2.4 来源编号规则

`S01, S02…` 每题独立编号，源表放 `sources[]`，每条含：书名/期刊、版次、年份、章节、页码、URL/DOI、取得程度（`FULL_TEXT` / `ABSTRACT_ONLY` / `SECONDARY_CITATION`）。

## 3. 三类关系（都要，但不许互相替代）

| 关系 | 抽什么 | 字段 |
|---|---|---|
| **D→Z** | 疾病 → 该病常见的病机范围（来自第 2 节前置叙述） | `dz_prior[]` |
| **Z→H** | 病机 → 方剂/药组/加减 | `zh_refs[]` |
| **H→结局** | 方药 → 人群/阶段/剂型剂量 → 测了什么指标 → 结果 | `h_outcome[]` |

**H→结局必须写清三件事**：人群（是否本病的特定亚型）、干预（方剂身份是否确定）、结果（是否达统计显著；不显著也要写）。

## 4. 上游自查（硬要求，不满足整包退回）

每条候选必须包含：

```json
"graph_existing_ids": {
  "checked": true,
  "graph_sha256": "<你查的那份图的 sha>",
  "disease_id": "D0322",
  "matched_path_ids": ["F00323"],
  "matched_formula_names": ["桑菊饮加减"],
  "status": "FOUND" | "NOT_FOUND"
}
```

- **查过就写 ID，查不到写 `NOT_FOUND`**。
- 空着、或写 `null`，等于没做 → 整包退回。
- 查的图版本必须写 sha，方便核对是不是同一份。

## 5. 四态归因（每条缺口必须归到一类）

| 状态 | 含义 | 处置 |
|---|---|---|
| `MISSING_IN_GRAPH` | 教材有、Graph 查无 | 交翩翩候选 |
| `IN_GRAPH_NOT_RECALLED` | Graph 有、检索召回不到 | 交 Harness 查召回链路 |
| `RECALLED_NOT_CONSUMED` | 召回有、模型没用 | 交 Harness 查消费链路 |
| `PRESENT_OK` | 三层都有 | 不用管 |

**不许把四态混成一句"缺数据"。**

## 6. 命名与去重（V1.0 踩过的坑）

1. 方剂名去掉"加减/加味/或/合方"再比对；比对结果要同时保留原名与归一名。
2. **非方剂条目不得进 `zh_refs`**（如"桃仁、赤芍等为原文备选例"是药味备注；"痰浊、水饮分列药物选项"是类别）。
3. 同一病种内同一方多次出现 → 合并并记录 `duplicate_of`。

## 7. 批次与节奏

| 批次 | 病数 | 交付 | 验收 |
|---|---|---|---|
| B1 | 3（梅尼埃、慢性心衰、肝硬化腹水） | 已交，待按 V2.0 补 `disease_prefix` 与 `graph_existing_ids` | Harness 核 |
| B2 | 10 | 每晚一病一台账 | Harness 抽样 3 病全核 |
| B3 | 100 | 每 10 病一个小包 + 总 MANIFEST | Harness 抽 10% |
| B4 | 600 | 同上，按月交付 | 同 B3 |

**没有通过 B2 的模板校准，不进入 B3。**

## 8. 交付物

```
SY_DZ_PREFIX_<batch>_<date>.zip
├─ MANIFEST.sha256            # 每个文件一行
├─ INDEX.json                 # 病种清单、来源清单、计数
├─ DISEASE_<KEY>.json         # 每病一文件，含 1/2/3/4/5 全部字段
├─ GAPS_AND_DISPUTES.json     # 四态归因 + 争议条目 + 待全文线索
└─ README.md                  # 本批做法、未解决项、下批建议
```

## 9. Harness 验收（会真的跑）

1. `MANIFEST.sha256` 全量校验；
2. 每病 `graph_existing_ids.checked == true` 且带 graph sha；
3. `prefix.quote` 必须是原文，抽查 3 条回原文比对；
4. 四态归因齐全，没有"缺数据"这种糊话；
5. 非方剂条目不进 `zh_refs`；
6. 命名归一后重复率统计（>30% 说明上一批没自查）。

## 10. 禁止

- 禁止把"教材提到"写成"Graph 已具备"；
- 禁止把单项研究写成"证实有效"；
- 禁止用模型补全原文没有的脏腑/病机；
- 禁止一次交完全部 600 病而不分批。
