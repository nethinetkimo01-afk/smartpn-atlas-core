# -*- coding: utf-8 -*-
"""第 8 批寫工具前查錨點(只讀):43-A 表列、49-10 驗收 ④、32-5 條三、_c1260 舊兩張、第 3 趟檔名。"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
SP = io.open(os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md'), encoding='utf-8').read()


def sec(h, n):
    i = SP.index(h)
    return SP[i:SP.index(n, i + len(h))]


b = sec('### ★★43-A ', '### ★★43-2 ')
for ln in b.splitlines():
    if re.match(r'\|\s*\d+\s*\|', ln):
        print('43A|', ln[:200])
s = sec('### 49-10 ', '### 49-11 ')
print('49-10 len', len(s))
for ln in s.splitlines():
    if '④' in ln:
        print('4910④|', ln[:300])
s = sec('## 32-5 ', '## 32-6 ')
print('32-5 條三:', [ln[:120] for ln in s.splitlines() if '1e-9' in ln and re.match(r'\s*(★?\s*)?三[ :、]', ln)])
s = sec('### 49-11 ', '### 49-12 ')
for k in ['**7 → 10**', '**11.5**', '**127**', '**94**', '**80**', '**720**', '**L62~L67**']:
    print('49-11', k, s.count(k))
R = json.load(io.open(os.path.join(DC, '3_過程', '工具', '_c1260_reshot_out.json'), encoding='utf-8'))
print('keys', list(R))
print('old_shots', R['old_shots'])
print('reason', R['reason'][:100])
print('shots_all', [(x['screen'], x['sh'], x['ch']) for x in R['shots_all']])
SH = os.path.join(DC, '3_過程', '劇本證據')
for d in ('shots_20261003_C1260_reshot_第1趟', 'shots_20261003_C1260_reshot_第3趟'):
    print(d, sorted(os.listdir(os.path.join(SH, d))))
