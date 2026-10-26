# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」那一列:已跑 N / 545、還剩幾步 = ceil((545 - N) / 10)。改前改後逐字印出。用法:python tools\\_redrun_q3.py <已跑條數> <最後一批號>"""
import math
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
Q = r'D:\smartpn-datacenter\DC\00_任務順序.md'
n, b = int(sys.argv[1]), int(sys.argv[2])
lines = open(Q, encoding='utf-8').read().split('\n')
hit = 0
for i, ln in enumerate(lines):
    c = ln.split(' | ')
    if len(c) == 6 and c[1] == '**跑 · M1 紅向**':
        old = ln
        c[2] = re.sub(r'已跑 \d+ / 545 條', '已跑 %d / 545 條' % n, c[2])
        c[2] = re.sub(r'第 1~\d+ 批結果', '第 1~%d 批結果' % b, c[2])
        c[3] = '%d(每批 10 條)' % math.ceil((545 - n) / 10)
        lines[i] = ' | '.join(c)
        hit += 1
        print('改前:' + old)
        print('改後:' + lines[i])
assert hit == 1, '找到 %d 列' % hit
open(Q, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
