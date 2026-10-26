# -*- coding: utf-8 -*-
"""第 15 批:印清單(id / 行號 / 已實作退回借查)+ 每條 v3 的驗收方式欄與紅向欄全文。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向'
V3 = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC_合併版_草稿_v3.md'
d = json.load(io.open(os.path.join(OUT, '第15批_清單.json'), encoding='utf-8'))
print({k: v for k, v in d.items() if k != 'items'})
lines = io.open(V3, encoding='utf-8').read().split('\n')
for it in d['items']:
    print('=' * 100)
    print({k: v for k, v in it.items()})
    if len(sys.argv) > 1:
        a = it['line'] - 1
        b = it['red_line'] + 1
        for i in range(a, min(b + 1, len(lines))):
            print('%5d| %s' % (i + 1, lines[i][:3000]))
