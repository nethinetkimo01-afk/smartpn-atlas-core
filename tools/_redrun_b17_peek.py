# -*- coding: utf-8 -*-
"""第 17 批開場:印「查 · 已實作退回」第 4 批 seg12 / seg13、第 5 批 seg03 / seg10 最後一筆的各子項結果(只讀)。"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = r'D:\smartpn-datacenter\DC\5_產出\032_往來\查已實作退回'
for b, segs in ((4, (12, 13)), (5, (3, 10))):
    last = {}
    for ln in io.open(OUT + r'\第%02d批_結果.jsonl' % b, encoding='utf-8'):
        if ln.strip():
            r = json.loads(ln)
            last[r.get('seg')] = r
    for s in segs:
        r = last.get(s)
        print('=' * 10, 'b%02d seg%02d' % (b, s), r and r.get('id'), r and r.get('判定'), r and r.get('at'))
        if not r:
            continue
        for k in ('子項', 'subs', '各子項'):
            if k in r:
                for x in r[k]:
                    print('   ', str(x)[:260])
        print('   keys', list(r.keys()))
