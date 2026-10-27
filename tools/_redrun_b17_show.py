# -*- coding: utf-8 -*-
"""第 17 批:逐條印 v3 的【狀態】【驗收方式】【紅向】三欄(到【條文逐字】為止),只讀。
用法:python tools\\_redrun_b17_show.py [條序 ...]"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
LST = r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第17批_清單.json'
d = json.load(io.open(LST, encoding='utf-8'))
L = io.open(d['v3'], encoding='utf-8').read().split('\n')
want = set(int(x) for x in sys.argv[1:])
for r in d['items']:
    if want and r['n'] not in want:
        continue
    i = r['line'] - 1
    print('=' * 20, r['n'], r['id'], 'v3 L%d' % r['line'])
    j = i + 1
    while j < len(L) and not L[j].startswith('- **條文逐字**') and not L[j].startswith('## 條號'):
        if not L[j].startswith('- **出自**') and not L[j].startswith('- **類型**'):
            print('%d: %s' % (j + 1, L[j]))
        j += 1
