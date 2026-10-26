# -*- coding: utf-8 -*-
"""往來 053 第一項:00_任務順序.md「查 · 狀態待查」「跑 · M1 紅向」兩列改「急」與「在等誰」兩格,「還剩幾步」照現有公式(條數 ÷ 每批,無條件進位)重算;
急欄改動帳 append。改前改後逐字印出。主檔不寫日期(preflight 第 5 項)。用法:python tools\\_053_queue.py"""
import math
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
Q = os.path.join(DC, '00_任務順序.md')
LED = os.path.join(DC, '3_過程', '急欄改動帳.md')
JIM = 'Jim 2026-10-26 逐字「給我一次跑完10小時以上,不會停且有10小時產出的結果」;Jim 2026-10-17 逐字「夜間約 10 小時要事先排滿可跑的任務,不得空著」'
ROWS = {
    '**跑 · M1 紅向**': ('2', '執行端(往來 053 第一項解除 032 第一項的暫停)', '%d(每批 10 條)' % math.ceil(545 / 10)),
    '**查 · 狀態待查**': ('3', '執行端(往來 053 第一項解除 032 第一項的暫停)', '%d(每批 15 條;551 條,往來 053 第一項)' % math.ceil(551 / 15)),
}
lines = open(Q, encoding='utf-8').read().split('\n')
led = []
for i, ln in enumerate(lines):
    c = ln.split(' | ')
    if len(c) == 6 and c[1] in ROWS:
        urg, who, steps = ROWS[c[1]]
        old = ln
        assert c[0] == '|  ' or c[0] == '| ', '急欄原本不是空白:%r' % c[0]
        old_urg = c[0][1:].strip() or '空白'
        c[0] = '| ' + urg
        c[3] = steps
        c[5] = who + ' |'
        lines[i] = ' | '.join(c)
        print('改前:' + old)
        print('改後:' + lines[i])
        led.append('| %s | %s | %s → %s | 往來 053 第一項〈改哪兩格〉(乾跑表 053第1項) | %s |'
                   % (time.strftime('%Y-%m-%d %H:%M'), c[1].strip('*'), old_urg, urg, JIM))
assert len(led) == 2, '找到 %d 列' % len(led)
open(Q, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
t = open(LED, encoding='utf-8').read()
open(LED, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + '\n'.join(led) + '\n')
for x in led:
    print('急欄改動帳:' + x)
