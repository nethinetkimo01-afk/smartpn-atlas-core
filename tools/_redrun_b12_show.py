# -*- coding: utf-8 -*-
"""印第 12 批清單每條的條文 / 驗收欄 / 紅向欄(只讀);加參數 ui <tag> 印那一趟 ui 落檔的摘要。"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, __file__.rsplit('\\', 1)[0])

if len(sys.argv) >= 3 and sys.argv[1] == 'ui':
    J = json.load(io.open(r'D:\smartpn-station\沙盒\redrun\b12\ui_%s\b12_ui.json' % sys.argv[2], encoding='utf-8'))
    E = J.get('編輯頁各段(std)') or {}
    for seg, v in E.items():
        print('==', seg, '徽章(整頁)', v.get('badges_page'))
        for t in v['tables']:
            print('  %-6s th=%s h1=%s h2=%s post_th=%s pg=%s badges=%s rows=%s st=%s/%s/%s bob=%s/%s/%s' % (
                t['zone'], t['n_th'], t['hdr1_colspan'], t['hdr2_th'], t['post_th'], t['post_groups'], t['badges'], t['rows'],
                t['st_n'], t['st_en'], t['st_gray'], t['bob_n'], t['bob_en'], t['bob_gray']))
            print('       ths', t['ths'])
            if t['zone'] == '其它直工':
                print('       rows', t['row_text'])
    for k, v in J.items():
        if k not in ('編輯頁各段(std)',):
            print(k, ':', json.dumps(v, ensure_ascii=False)[:1500])
    sys.exit(0)

from sample_031_impl import V3  # noqa: E402
L = io.open(r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第12批_清單.json', encoding='utf-8')
d = json.load(L)
items = d['items'] if isinstance(d, dict) and 'items' in d else d
lines = io.open(V3, encoding='utf-8').read().split('\n')
only = set(sys.argv[1:])
for x in items:
    n = x.get('n') or x.get('seq')
    if only and str(n) not in only:
        continue
    print('=' * 30, json.dumps({k: v for k, v in x.items() if k != 'red'}, ensure_ascii=False)[:400])
    s = x['line'] - 1
    e = s + 1
    while e < len(lines) and not lines[e].startswith('## '):
        e += 1
    for i in range(s, e):
        print('%d: %s' % (i + 1, lines[i]))
