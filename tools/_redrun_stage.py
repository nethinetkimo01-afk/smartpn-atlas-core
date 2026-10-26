# -*- coding: utf-8 -*-
"""唯讀彙整:跑 · M1 紅向 第 1~N 批(每段取最後一筆)→ 每批條 / 道判定計數 + 不翻紅那幾道逐條列。用法:python tools\\_redrun_stage.py <到第幾批>"""
import collections
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向'
N = int(sys.argv[1])
T1, T2 = collections.Counter(), collections.Counter()
for b in range(1, N + 1):
    last = {}
    for ln in io.open(os.path.join(OUT, '第%02d批_結果.jsonl' % b), encoding='utf-8'):
        if ln.strip():
            r = json.loads(ln)
            last[r['seg']] = r
    c1 = collections.Counter(r['判定'] for r in last.values())
    c2 = collections.Counter(d['判'] for r in last.values() for d in r['道'])
    T1.update(c1)
    T2.update(c2)
    print('| 第 %d 批 | %d | %s | %s |' % (b, len(last), dict(c1), dict(c2)))
    for k in sorted(last):
        r = last[k]
        for d in r['道']:
            if d['判'] == '不翻紅':
                print('NOFLIP\t%d\t%s\t%s\t%s' % (r['n'], r['id'], d['道'][:70], d['理由'][:90]))
print('合計 條 %s;道 %s' % (dict(T1), dict(T2)))
