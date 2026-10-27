# -*- coding: utf-8 -*-
"""第 19 批:印清單各條 v3 原文(條文起行 → 紅向欄行)。用法:python tools\\_redrun_b19_show.py [n]"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
L = DC + r'\5_產出\031_往來\跑M1紅向\第19批_清單.json'
d = json.load(io.open(L, encoding='utf-8'))
v3 = io.open(d['v3'], encoding='utf-8').read().split('\n')
want = int(sys.argv[1]) if len(sys.argv) > 1 else None
for it in d['items']:
    if want and it['n'] != want:
        continue
    print('=' * 20, it['n'], it['id'], 'L%d' % it['line'], '紅向 L%d' % it['red_line'], 'jim' if it['jim'] else '')
    if want:
        for i in range(it['line'] - 1, it['red_line']):
            print('%d: %s' % (i + 1, v3[i]))
    else:
        print(it['red'][:3000])
