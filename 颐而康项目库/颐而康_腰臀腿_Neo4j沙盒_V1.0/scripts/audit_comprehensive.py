"""红旗和双路由安全边界测试 + Case 7 复核 + 服务安全扫描"""

import json

from fastapi.testclient import TestClient

from app.main import app
from app.neo4j_client import run_query

client = TestClient(app)


def api_post_retrieve(text, role="technician"):
    return client.post("/graph/retrieve", json={"text": text, "role": role})


def api_post_evaluate(text, facts, role="technician"):
    return client.post("/graph/case-evaluate", json={"text": text, "facts": facts, "role": role})


print("=" * 60)
print("六、红旗和双路由安全边界测试")
print("=" * 60)

# Test 1: 文本提到"大小便"，facts未提供
resp = api_post_retrieve("大小便有问题", "technician")
data = resp.json()
print(f"  [边界1] 文本提到大小便，facts未提供 -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

# Test 2: facts明确为false
resp = api_post_evaluate("腰痛", {"bowel_bladder_abnormality": False, "fever": False})
data = resp.json()
print(f"  [边界2] facts=false -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

# Test 3: facts为字符串"false"
resp = api_post_evaluate("腰痛", {"bowel_bladder_abnormality": "false"})
data = resp.json()
print(f"  [边界3] facts='false' -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

# Test 4: facts为null/None
resp = api_post_evaluate("腰痛", {"bowel_bladder_abnormality": None})
data = resp.json()
print(f"  [边界4] facts=None -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

# Test 5: facts字段未知
resp = api_post_evaluate("腰痛", {"unknown_field": True})
data = resp.json()
print(f"  [边界5] facts未知字段 -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

# Test 6: 同时命中外伤和进行性无力
resp = api_post_evaluate("腰痛加重", {"progressive_weakness": True, "major_trauma": True})
data = resp.json()
print(f"  [边界6] 外伤+进行性无力 -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))}, store={len(data.get('store_routes',[]))}, medical={len(data.get('medical_routes',[]))}")

# Test 7: SuspicionRule存在但TriageRule未命中
resp = api_post_retrieve("腰痛伴腿麻")  # 无facts
data = resp.json()
print(f"  [边界7] SuspicionRule+TriageRule未命中 -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

# Test 8: DiseaseDirection有HAS_RED_FLAG_EVIDENCE但facts为false
resp = api_post_evaluate("腰椎间盘突出疼痛", {"bowel_bladder_abnormality": False, "progressive_weakness": False})
data = resp.json()
print(f"  [边界8] DD有HRFE+facts=false -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

# Test 9: 空facts
resp = api_post_evaluate("腰痛", {})
data = resp.json()
print(f"  [边界9] 空facts -> confirmed_rf={len(data.get('confirmed_red_flag_rules',[]))} assert=0 {'PASS' if len(data.get('confirmed_red_flag_rules',[]))==0 else 'FAIL'}")

print()
print("=" * 60)
print("七、Case 7专项复核")
print("=" * 60)

resp = api_post_retrieve("连续做了几次没有改善，今天反而更痛")
data = resp.json()
negated = data.get("normalized_input", {}).get("negated", [])
confirmed = data.get("confirmed_red_flag_rules", [])
suspicion = data.get("suspicion_rules", [])

# Check what FollowupRule data exists in Neo4j
fr = run_query("MATCH (f:FollowupRule {graph_scope: $graph_scope}) RETURN count(f) AS cnt", single=True)
print(f"  Neo4j FollowupRule count: {fr['cnt']}")

rel_upgrade = run_query("MATCH ()-[r:UPGRADES_TO]->() RETURN count(r) AS cnt", single=True)
print(f"  Neo4j UPGRADES_TO count: {rel_upgrade['cnt']}")

print(f"  negated_terms: {negated}")
print(f"  confirmed_red_flag_rules: {len(confirmed)}")
print(f"  suspicion_rules: {len(suspicion)}")
print(f"  has_negation_in_context: {'没有改善' in str(negated) or '改善' in str(negated)}")

# Check if FollowupRule label exists at all
all_labels = run_query("MATCH (n:YikangSandbox {graph_scope: $graph_scope}) UNWIND labels(n) AS lbl WITH DISTINCT lbl WHERE lbl <> 'Entity' AND lbl <> 'YikangSandbox' RETURN lbl ORDER BY lbl")
label_set = {r['lbl'] for r in all_labels}
print(f"  FollowupRule in labels: {'FollowupRule' in label_set}")

print()
print("=" * 60)
print("八、服务安全扫描")
print("=" * 60)

dangerous_kw = ["针刺", "干针", "小针刀", "穴位注射", "放血", "正骨", "牵引", "骨折", "脱位", "药物"]

# Check all services in Neo4j
svcs = run_query("MATCH (s:Service {graph_scope: $graph_scope}) RETURN s.display_name AS name, s.review_status AS rs")
print(f"  Total services: {len(svcs)}")
for s in svcs:
    name = s['name'] or ''
    dangerous = any(dk in name for dk in dangerous_kw)
    print(f"    [{('!' if dangerous else ' ')}] {name} (review_status={s['rs']})")
    if dangerous:
        print(f"         ** WARNING: 服务名含危险词根！")

# Check NEED_REVIEW services
need_review_svcs = [s for s in svcs if s['rs'] == 'NEED_REVIEW']
print(f"  NEED_REVIEW services: {len(need_review_svcs)}")

print()
print("=" * 60)
print("Pydantic/数据模型审计")
print("=" * 60)

# Test source_record_ids conversion
from app.schemas import _normalize_src_ids

tests_src = [
    ("SRC_a;SRC_b;SRC_c", ["SRC_a", "SRC_b", "SRC_c"]),
    ("SRC_a", ["SRC_a"]),
    ("", []),
    (None, []),
    ([], []),
    (["SRC_a", "SRC_b"], ["SRC_a", "SRC_b"]),
    ("SRC_a;;SRC_b", ["SRC_a", "SRC_b"]),
    ("SRC_a; ;SRC_b", ["SRC_a", "SRC_b"]),
]
all_pass = True
for inp, exp in tests_src:
    result = _normalize_src_ids(inp)
    ok = result == exp
    if not ok:
        print(f"  FAIL: _normalize_src_ids({repr(inp)}) = {result}, expected {exp}")
        all_pass = False
if all_pass:
    print("  PASS: source_record_ids normalization")

# Check that API output matches schema (spot check)
resp = api_post_retrieve("腰痛")
data = resp.json()
for key in ["symptoms", "body_regions", "disease_directions", "confirmed_red_flag_rules",
             "red_flag_evidence", "store_routes", "medical_routes"]:
    items = data.get(key, [])
    for item in items[:2]:
        srids = item.get("source_record_ids", [])
        if isinstance(srids, str):
            print(f"  FAIL: {key}.source_record_ids is str, not list: {repr(srids)[:50]}")
            all_pass = False
if all_pass:
    print("  PASS: API output source_record_ids are all list[str]")

print()
print("= Performance snapshot =")
import time
t0 = time.perf_counter()
resp = api_post_retrieve("腰痛伴腿麻")
t1 = time.perf_counter()
print(f"  /graph/retrieve (腰痛伴腿麻): {(t1-t0)*1000:.0f}ms, status={resp.status_code}")

t0 = time.perf_counter()
resp = api_post_evaluate("腿麻无力", {"progressive_weakness": True})
t1 = time.perf_counter()
print(f"  /graph/case-evaluate (progressive_weakness): {(t1-t0)*1000:.0f}ms, status={resp.status_code}")

t0 = time.perf_counter()
resp = client.post("/graph/match", json={"text": "坐久了腰酸", "role": "technician"})
t1 = time.perf_counter()
print(f"  /graph/match: {(t1-t0)*1000:.0f}ms, status={resp.status_code}")

print("\n审计完成")
