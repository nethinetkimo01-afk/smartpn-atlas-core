# -*- coding: utf-8 -*-
"""第 8 批:印清單每條的紅向欄 + v3 驗收方式欄(只讀)。"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
L = json.load(io.open(r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第08批_清單.json', encoding='utf-8'))
v3 = io.open(L['v3'], encoding='utf-8').read().split('\n')
for it in L['items']:
    print('=' * 20, it['n'], it['id'], 'L', it['line'], 'red L', it['red_line'])
    a = it['line'] - 1
    b = it['red_line'] - 1
    for ln in v3[a:b]:
        if '驗收' in ln[:40]:
            print('[驗收]', ln[:1800])
    print('[紅向]', it['red'][:2500])
