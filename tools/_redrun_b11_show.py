# -*- coding: utf-8 -*-
"""印第 11 批清單每條的條文 / 驗收欄 / 紅向欄(只讀)。"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, __file__.rsplit('\\', 1)[0])
from sample_031_impl import V3  # noqa: E402

L = io.open(r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第11批_清單.json', encoding='utf-8')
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
