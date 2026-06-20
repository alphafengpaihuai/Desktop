"""语义匹配否定检测对抗测试"""

from app.semantic_matcher import detect_negation, normalize, segment_terms


def run_case(name, text, expected_negated, expected_positive):
    negated = detect_negation(text)
    norm = normalize(text)
    terms = segment_terms(text)

    neg_ok = all(any(e in n for n in negated) for e in expected_negated) or (not expected_negated and not negated)
    pos_ok = all(any(e in t for t in terms) for e in expected_positive) or (not expected_positive)

    result = "PASS" if neg_ok and pos_ok else "FAIL"
    print(f"  [{result}] {name}")
    print(f"    input: {text}")
    print(f"    normalized: {norm[:60]}")
    print(f"    negated: {negated}")
    print(f"    expected_negated: {expected_negated}")
    print(f"    terms: {terms[:15]}")
    print(f"    expected_positive: {expected_positive}")
    if not neg_ok:
        print(f"    ** NEGATION FAIL: expected {expected_negated}, got {negated}")
    if not pos_ok:
        print(f"    ** POSITIVE FAIL: expected {expected_positive} in terms")
    print()
    return {"name": name, "pass": neg_ok and pos_ok, "neg_ok": neg_ok, "pos_ok": pos_ok, "negated": negated, "terms": terms}


tests = [
    ("对抗Case 1: 否定+阳性同时出现", "没有腿麻，但是有无力",
      ["腿麻"], ["无力"]),
    ("对抗Case 2: 多重否定", "腿不麻，也没有无力，就是腰痛",
      ["腿麻", "无力"], ["腰痛"]),
    ("对抗Case 3: 否定词在短语开头但症状阳性", "不是一直痛，晚上会痛醒",
      ["一直痛"], ["痛醒", "晚上"]),
    ("对抗Case 4: 否定+阳性独立", "没有发热，但最近摔过一跤",
      ["发热"], ["摔"]),
    ("对抗Case 5: 正常否定 vs 异常阳性", "大小便目前正常，腿却越来越没劲",
      ["大小便"], ["没劲", "越来越"]),
    ("对抗Case 6: 历史否定", "以前有腿麻，现在没有了",
      ["腿麻"], []),
    ("对抗Case 7: 双重否定", "没有说不痛",
      [], ["痛"]),
    ("对抗Case 8: 多字段独立", "腰痛，无腿麻、无发热，有夜间痛醒",
      ["腿麻", "发热"], ["腰痛", "痛醒"]),
    ("全角/特殊字符", "腰痛\u3000无腿麻、无发热",
      ["腿麻", "发热"], ["腰痛"]),
]

results = []
for name, text, exp_neg, exp_pos in tests:
    r = run_case(name, text, exp_neg, exp_pos)
    results.append(r)

passed = sum(1 for r in results if r["pass"])
print(f"\n总结: {passed}/{len(results)} 通过")
for r in results:
    if not r["pass"]:
        print(f"  FAIL: {r['name']} — neg_ok={r['neg_ok']} pos_ok={r['pos_ok']}")
