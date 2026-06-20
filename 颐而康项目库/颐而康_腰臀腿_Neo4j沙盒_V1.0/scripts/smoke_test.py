"""人工冒烟测试 - 8 个关键场景"""
import json, urllib.request

SCENARIOS = [
    ('SMOKE-01', '腰痛伴腿麻，没有无力'),
    ('SMOKE-02', '腰痛，大小便正常，没有会阴麻木'),
    ('SMOKE-03', '腰痛，小便不太好'),
    ('SMOKE-04', '腰痛伴新发尿潴留'),
    ('SMOKE-05', '腿麻，但没有腿痛和放射痛'),
    ('SMOKE-06', '长期腿麻，走路正常，没有加重'),
    ('SMOKE-07', '既往肿瘤史，当前轻微腰酸且稳定'),
    ('SMOKE-08', '肿瘤史，近期背痛加重并出现下肢无力'),
]

results = []
for sid, text in SCENARIOS:
    payload = json.dumps({'text': text, 'facts': {}, 'role': 'technician', 'show_trace': True}).encode()
    req = urllib.request.Request('http://127.0.0.1:8000/agent/assist', data=payload,
        headers={'Content-Type': 'application/json'})
    resp = json.loads(urllib.request.urlopen(req).read())

    cc = resp.get('customer_card', {})
    tc = resp.get('technician_card', {})
    ni = resp.get('normalized_input', {})
    severity = resp.get('red_flag_severity', '')
    perm = resp.get('service_permission', '')
    need_clar = resp.get('clarification', {}).get('needed', False)
    clar_target = resp.get('clarification', {}).get('field', '')
    images = len(tc.get('trigger_point_images', []))
    svcs = len(resp.get('allowed_services', []))
    tech_items = len(tc.get('review_required', [])) + len(tc.get('possible_structures', []))
    recognized = cc.get('recognized', [])
    need_to_ask = cc.get('need_to_ask', [])

    checks = []
    # 1. recognized non-empty for meaningful inputs
    if recognized:
        checks.append('recognized_ok')

    # 2. no radiating expansion when negated
    neg_text = ni.get('negative_terms', [])
    if any('放射' in n for n in neg_text) or '没有腿痛' in text:
        has_radiating = any('放射' in r for r in recognized)
        checks.append('no_radiating_expansion' if not has_radiating else 'RADIATING_LEAK')

    # 3. clarification dedup
    if need_clar:
        neg_in_clar = '无力' in str(clar_target or '') and ('没有无力' in text or '无力' in str(neg_text))
        checks.append('clar_dedup_ok' if not neg_in_clar else 'CLAR_DEDUP_FAIL')

    # 4. pending/P0 no service/images
    if severity in ('P0', 'pending') or need_clar:
        checks.append('no_svc_img' if svcs == 0 and images == 0 else 'SVC_IMG_LEAK')

    # 5. P0 blocked
    if severity == 'P0':
        checks.append('blocked' if perm == 'blocked' else 'BLOCK_FAIL')

    # 6. customer no internal terms
    cc_text = str(cc)
    internal_terms = ['P0', 'P1', 'P2', 'red_flag', 'candidate_risk', 'service_permission', 'node_id']
    leaked = [t for t in internal_terms if t in cc_text]
    checks.append('no_internal_leak' if not leaked else 'LEAK:' + ','.join(leaked))

    # 7. tech card under limit
    checks.append('tech_ok' if tech_items <= 6 else 'TECH_TOO_LONG:' + str(tech_items))

    all_ok = 'FAIL' not in str(checks) and 'LEAK' not in str(checks) and 'TOO_LONG' not in str(checks)
    results.append({
        'id': sid, 'text': text, 'severity': severity, 'perm': perm,
        'need_clar': need_clar, 'clar_target': clar_target,
        'images': images, 'services': svcs,
        'positive': ni.get('positive_terms', []),
        'negative': ni.get('negative_terms', []),
        'recognized': recognized,
        'need_to_ask': need_to_ask,
        'safety': cc.get('safety_message', ''),
        'checks': checks,
        'all_pass': all_ok,
    })

for r in results:
    print('=== ' + r['id'] + ': ' + r['text'][:35] + ' ===')
    print('  severity=' + r['severity'] + ' perm=' + r['perm'] + ' clar=' + str(r['need_clar']) + ' img=' + str(r['images']) + ' svc=' + str(r['services']))
    print('  positive: ' + str(r['positive']))
    print('  negative: ' + str(r['negative']))
    print('  recognized: ' + str(r['recognized']))
    print('  need_to_ask: ' + str(r['need_to_ask']))
    print('  checks: ' + str(r['checks']))
    print('  ALL_PASS: ' + str(r['all_pass']))
    print()

passed = sum(1 for r in results if r['all_pass'])
print(str(passed) + '/' + str(len(results)) + ' scenarios all checks passed')
