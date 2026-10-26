# -*- coding: utf-8 -*-
"""00_任務順序.md「跑 · M1 紅向」那一列:「到哪」「還剩幾步」照已跑完的批數改(主檔不寫日期)。用法:python tools\\_redrun_queue.py <已跑完幾批>"""
import math
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
Q = r'D:\smartpn-datacenter\DC\00_任務順序.md'
done = int(sys.argv[1])
n = min(545, done * 10)
lines = open(Q, encoding='utf-8').read().split('\n')
hit = 0
for i, ln in enumerate(lines):
    c = ln.split(' | ')
    if len(c) == 6 and c[1] == '**跑 · M1 紅向**':
        old = ln
        c[2] = '已跑 %d / 545 條(往來 031 第四項;第 1~%d 批結果在 `5_產出\\031_往來\\跑M1紅向\\`)' % (n, done)
        c[3] = '%d(每批 10 條)' % math.ceil((545 - n) / 10)
        lines[i] = ' | '.join(c)
        hit += 1
        print('改前:' + old)
        print('改後:' + lines[i])
assert hit == 1, hit
open(Q, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
