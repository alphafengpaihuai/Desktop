"""固定 Cypher 查询模板 — 禁止字符串拼接关系类型和标签

v0.3: graph_scope 强制限定；graph_version 仅作为属性返回以供审计
"""

# 1. 通过 AliasTerm 别名匹配实体
T_ALIAS_MATCH = """
MATCH (a:AliasTerm {graph_scope: $graph_scope})
WHERE toLower(a.canonical_name) IN $aliases
   OR toLower(a.display_name) IN $aliases
RETURN a {.node_id, .node_type, .display_name, .canonical_name, .review_status,
          .source_record_id_primary, .source_record_ids, .included_reason} AS node
LIMIT $limit
"""

# 2. display_name 精确或规范化匹配
T_DISPLAY_NAME_MATCH = """
MATCH (n:YikangSandbox {graph_scope: $graph_scope})
WHERE n.node_type IN $node_types
  AND toLower(n.display_name) IN $terms
RETURN n {.node_id, .node_type, .display_name, .canonical_name, .review_status,
          .source_record_id_primary, .source_record_ids, .included_reason} AS node
LIMIT $limit
"""

# 3. 症状关联 BodyRegion
T_SYMPTOM_BODYREGION = """
MATCH (s:Symptom {graph_scope: $graph_scope})-[r:LOCATED_AT]->(b:BodyRegion {graph_scope: $graph_scope})
WHERE s.node_id IN $symptom_ids
RETURN s {.*} AS symptom, b {.*} AS body_region, r {.certainty, .review_status, .source_record_id} AS relation
LIMIT $limit
"""

# 4. 症状 / 疾病关联 AnatomicalStructure（MAY_INVOLVE）
T_ENTITY_STRUCTURE = """
MATCH (e:YikangSandbox {graph_scope: $graph_scope})-[r:MAY_INVOLVE]->(a:AnatomicalStructure {graph_scope: $graph_scope})
WHERE e.node_id IN $entity_ids
RETURN e {.node_id, .node_type, .display_name} AS entity,
       a {.node_id, .node_type, .display_name, .canonical_name, .review_status} AS structure,
       r {.certainty, .review_status, .source_record_id} AS relation
LIMIT $limit
"""

# 5. 症状/疾病关联 Muscle
T_ENTITY_MUSCLE = """
MATCH (e:YikangSandbox {graph_scope: $graph_scope})-[r:MAY_INVOLVE]->(m:Muscle {graph_scope: $graph_scope})
WHERE e.node_id IN $entity_ids
RETURN e {.node_id, .node_type, .display_name} AS entity,
       m {.*} AS muscle,
       r {.certainty, .review_status, .source_record_id} AS relation
LIMIT $limit
"""

# 6. 症状关联 SuspicionRule
T_SYMPTOM_QUESTION = """
MATCH (s:Symptom {graph_scope: $graph_scope})-[r:TRIGGERS_SUSPECT]->(su:SuspicionRule {graph_scope: $graph_scope})
WHERE s.node_id IN $symptom_ids
RETURN s {.node_id, .display_name} AS symptom,
       su {.*} AS suspicion_rule,
       r {.certainty, .review_status, .source_record_id} AS relation
LIMIT $limit
"""

# 7. SuspicionRule 扩展关联
T_SUSPICION_EXPAND = """
MATCH (su:SuspicionRule {graph_scope: $graph_scope})-[r]->(t:YikangSandbox {graph_scope: $graph_scope})
WHERE su.node_id IN $suspicion_ids
  AND type(r) IN ['APPLIES_TO', 'EVALUATES', 'TARGETS_FIELD']
RETURN su {.node_id, .display_name} AS suspicion,
       t {.*} AS target,
       r {.certainty, .review_status} AS relation,
       type(r) AS relation_type
LIMIT $limit
"""

# 8. AssessmentField 查询
T_ASSESSMENT_BY_FIELD = """
MATCH (af:AssessmentField {graph_scope: $graph_scope})
WHERE toLower(af.display_name) IN $field_names
   OR toLower(af.canonical_name) IN $field_names
RETURN af {.*} AS field
LIMIT $limit
"""

# 9. TriageRule 查询
T_TRIAGE_RULE = """
MATCH (tr:TriageRule {graph_scope: $graph_scope})
WHERE toLower(tr.canonical_name) CONTAINS toLower($keyword)
   OR toLower(tr.display_name) CONTAINS toLower($keyword)
RETURN tr {.*} AS rule
LIMIT $limit
"""

# 10. TriageRule → INDICATES_RED_FLAG → RedFlagEvidence
T_TRIAGE_REDFLAG = """
MATCH (tr:TriageRule {graph_scope: $graph_scope})-[r1:INDICATES_RED_FLAG]->(rfe:RedFlagEvidence {graph_scope: $graph_scope})
MATCH (tr)-[r2:EVALUATES]->(af:AssessmentField {graph_scope: $graph_scope})
WHERE tr.node_id IN $triage_ids
RETURN tr {.*} AS triage_rule,
       rfe {.*} AS redflag,
       af {.*} AS assessment_field,
       r1 {.certainty, .review_status, .source_record_id} AS indicates,
       r2 {.certainty, .review_status, .source_record_id} AS evaluates
LIMIT $limit
"""

# 11. RedFlagEvidence → StoreRoute / MedicalRoute
T_REDFLAG_ROUTE = """
MATCH (rfe:RedFlagEvidence {graph_scope: $graph_scope})-[r]->(tgt:YikangSandbox {graph_scope: $graph_scope})
WHERE rfe.node_id IN $rfe_ids
  AND type(r) IN ['LEADS_TO_STORE_ROUTE', 'LEADS_TO_MEDICAL_ROUTE']
RETURN rfe {.node_id, .display_name} AS rfe,
       tgt {.*} AS route,
       r {.certainty, .review_status} AS relation,
       type(r) AS relation_type
LIMIT $limit
"""

# 12. ALLOWS_SERVICE
T_SERVICE_ALLOWS = """
MATCH (e:YikangSandbox {graph_scope: $graph_scope})-[r:ALLOWS_SERVICE]->(s:Service {graph_scope: $graph_scope})
WHERE e.node_id IN $entity_ids
RETURN s {.*} AS service, r {.certainty, .review_status, .source_record_id} AS relation
LIMIT $limit
"""

# StoreRoute 连出的 ALLOWS_SERVICE
T_STORE_SERVICE = """
MATCH (st:StoreRoute {graph_scope: $graph_scope})-[r:ALLOWS_SERVICE]->(s:Service {graph_scope: $graph_scope})
WHERE st.node_id IN $store_ids
RETURN s {.*} AS service, r {.certainty, .review_status, .source_record_id} AS relation
LIMIT $limit
"""

# 13. Service → USES_TECHNIQUE
T_SERVICE_USES_TECHNIQUE = """
MATCH (s:Service {graph_scope: $graph_scope})-[r:USES_TECHNIQUE]->(t:Technique {graph_scope: $graph_scope})
WHERE s.node_id IN $service_ids
RETURN s {.node_id, .display_name} AS service,
       t {.*} AS technique,
       r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 14. AliasTerm → NORMALIZES_TO → DiseaseDirection
T_DISEASE_NORMALIZED = """
MATCH (a:AliasTerm {graph_scope: $graph_scope})-[r:NORMALIZES_TO]->(dd:DiseaseDirection {graph_scope: $graph_scope})
WHERE a.node_id IN $alias_ids
RETURN dd {.*} AS disease, a {.display_name, .canonical_name} AS alias,
       r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 15. DiseaseDirection → PRESENTS_WITH → Symptom
T_DISEASE_SYMPTOM = """
MATCH (dd:DiseaseDirection {graph_scope: $graph_scope})-[r:PRESENTS_WITH]->(s:Symptom {graph_scope: $graph_scope})
WHERE dd.node_id IN $disease_ids
RETURN s {.*} AS symptom, r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 16. DiseaseDirection → HAS_PROGNOSIS → Prognosis
T_DISEASE_PROGNOSIS = """
MATCH (dd:DiseaseDirection {graph_scope: $graph_scope})-[r:HAS_PROGNOSIS]->(p:Prognosis {graph_scope: $graph_scope})
WHERE dd.node_id IN $disease_ids
RETURN p {.*} AS prognosis, r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 17. BINDS_IMAGE
T_IMAGE = """
MATCH (e:YikangSandbox {graph_scope: $graph_scope})-[r:BINDS_IMAGE]->(img:ImageAsset {graph_scope: $graph_scope})
WHERE e.node_id IN $entity_ids
RETURN img {.*} AS image, r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 18. 来源追溯（批量）
T_SOURCES = """
MATCH (s:YikangSandbox {graph_scope: $graph_scope})
WHERE s.node_id IN $source_ids
RETURN s {.node_id, .source_record_id_primary, .source_record_ids} AS record
LIMIT $limit
"""

# 19. FollowupRule → UPGRADES_TO (V0.3 新增)
T_FOLLOWUP = """
MATCH (f:FollowupRule {graph_scope: $graph_scope})-[r:UPGRADES_TO]->(t:YikangSandbox {graph_scope: $graph_scope})
RETURN f {.*} AS followup,
       t {.*} AS target,
       r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 20. HAS_RED_FLAG_EVIDENCE（医学参考，不入最终路由）
T_MEDICAL_REDFLAG_REF = """
MATCH (dd:DiseaseDirection {graph_scope: $graph_scope})-[r:HAS_RED_FLAG_EVIDENCE]->(rfe:RedFlagEvidence {graph_scope: $graph_scope})
WHERE dd.node_id IN $disease_ids
RETURN dd {.node_id, .display_name} AS disease,
       rfe {.*} AS redflag,
       r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 21. 按节点类型和名称模糊匹配
T_NODE_TYPE_SEARCH = """
MATCH (n:YikangSandbox {graph_scope: $graph_scope})
WHERE n.node_type IN $node_types
  AND (toLower(n.canonical_name) CONTAINS toLower($keyword)
       OR toLower(n.display_name) CONTAINS toLower($keyword))
RETURN n {.*} AS node
ORDER BY n.review_status = 'READY' DESC,
         CASE n.review_status WHEN 'READY' THEN 0 ELSE 1 END
LIMIT $limit
"""

# ── 扩展模板 ────────────────────────────────────────────────────────────

# 22. FollowupRule / REQUIRES_FOLLOWUP
T_REQUIRES_FOLLOWUP = """
MATCH (e:YikangSandbox {graph_scope: $graph_scope})-[r:REQUIRES_FOLLOWUP]->(f:FollowupRule {graph_scope: $graph_scope})
RETURN e {.node_id, .node_type, .display_name} AS source,
       f {.*} AS followup,
       r {.certainty, .review_status} AS relation
LIMIT $limit
"""

# 23. APPLIES_TO 召回规则
T_APPLIES_TO = """
MATCH (r:YikangSandbox {graph_scope: $graph_scope})-[a:APPLIES_TO]->(t:YikangSandbox {graph_scope: $graph_scope})
RETURN r {.*} AS rule,
       t {.*} AS target,
       a {.certainty, .review_status} AS applies_to
LIMIT $limit
"""

# 所有模板列表
ALL_TEMPLATES = [
    T_ALIAS_MATCH, T_DISPLAY_NAME_MATCH, T_SYMPTOM_BODYREGION,
    T_ENTITY_STRUCTURE, T_ENTITY_MUSCLE, T_SYMPTOM_QUESTION,
    T_SUSPICION_EXPAND, T_ASSESSMENT_BY_FIELD, T_TRIAGE_RULE,
    T_TRIAGE_REDFLAG, T_REDFLAG_ROUTE, T_SERVICE_ALLOWS,
    T_STORE_SERVICE, T_SERVICE_USES_TECHNIQUE, T_DISEASE_NORMALIZED,
    T_DISEASE_SYMPTOM, T_DISEASE_PROGNOSIS, T_IMAGE, T_SOURCES,
    T_FOLLOWUP, T_MEDICAL_REDFLAG_REF, T_NODE_TYPE_SEARCH,
    T_REQUIRES_FOLLOWUP, T_APPLIES_TO,
]

# ── Agent 兼容模板（原有模块引用） ──────────────────────────────────────────

T_CHECK_FOLLOWUP_NODE = """
MATCH (f:FollowupRule {graph_scope: $graph_scope})
RETURN count(f) AS c
"""

T_CHECK_UPGRADES_TO = """
MATCH ()-[r:UPGRADES_TO]->()
RETURN count(r) AS c
"""

T_KNOWLEDGE_SEARCH = """
MATCH (n:YikangSandbox {graph_scope: $graph_scope})
WHERE toLower(n.canonical_name) CONTAINS toLower($keyword)
   OR toLower(n.display_name) CONTAINS toLower($keyword)
RETURN n {.node_id, .node_type, .display_name, .canonical_name,
          .review_status, .source_record_id_primary, .included_reason} AS node
ORDER BY CASE n.review_status WHEN 'READY' THEN 0 ELSE 1 END
LIMIT $limit
"""

T_SUSPICION_BY_KEYWORD = """
MATCH (s:SuspicionRule {graph_scope: $graph_scope})
WHERE toLower(s.canonical_name) CONTAINS toLower($keyword)
   OR toLower(s.display_name) CONTAINS toLower($keyword)
RETURN s {.*} AS rule
LIMIT $limit
"""

T_TRIAGE_BY_KEYWORD = """
MATCH (t:TriageRule {graph_scope: $graph_scope})
WHERE toLower(t.canonical_name) CONTAINS toLower($keyword)
   OR toLower(t.display_name) CONTAINS toLower($keyword)
RETURN t {.*} AS rule
LIMIT $limit
"""

T_KNOWLEDGE_ENTITY_CONTEXT = """
MATCH (e:YikangSandbox {graph_scope: $graph_scope})
WHERE e.node_id IN $entity_ids
OPTIONAL MATCH (e)-[r1:MAY_INVOLVE|LOCATED_AT]->(t1:YikangSandbox {graph_scope: $graph_scope})
OPTIONAL MATCH (e)<-[r2:MAY_INVOLVE|PRESENTS_WITH]-(t2:YikangSandbox {graph_scope: $graph_scope})
RETURN e {.node_id, .node_type, .display_name, .review_status} AS entity,
       collect(DISTINCT t1 {.node_id, .node_type, .display_name, .review_status}) AS targets,
       collect(DISTINCT t2 {.node_id, .node_type, .display_name, .review_status}) AS sources
LIMIT $limit
"""

T_IMAGE_BY_BODY_REGION = """
MATCH (img:ImageAsset {graph_scope: $graph_scope})
WHERE toLower(img.body_region) CONTAINS toLower($body_region)
   OR img.body_region IN $body_regions
RETURN img {.*} AS image
LIMIT $limit
"""

T_IMAGE_BY_NODE_IDS = """
MATCH (e:YikangSandbox {graph_scope: $graph_scope})-[r:BINDS_IMAGE]->(img:ImageAsset {graph_scope: $graph_scope})
WHERE e.node_id IN $node_ids
RETURN img {.*} AS image,
       e {.node_id, .node_type, .display_name} AS source_entity,
       r {.certainty, .review_status} AS relation
LIMIT $limit
"""

T_CHECK_IMAGE_ASSET = """
MATCH (img:ImageAsset {graph_scope: $graph_scope})
RETURN count(img) AS c
"""
