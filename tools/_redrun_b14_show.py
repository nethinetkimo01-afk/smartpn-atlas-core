# -*- coding: utf-8 -*-
"""印第 14 批結果檔某幾段(每段最後一筆)的各道與基線實得。用法:python tools\\_redrun_b14_show.py <段> [<段> ...]"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
RES = r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第14批_結果.jsonl'
last = {}
for ln in io.open(RES, encoding='utf-8'):
    if ln.strip():
        r = json.loads(ln)
        last[r['seg']] = r
for k in [int(x) for x in sys.argv[1:]]:
    r = last.get(k)
    if not r:
        print('第 %d 段:沒有結果' % k)
        continue
    print('== 第 %d 段 %s ⇒ %s(%s)' % (k, r['id'], r['判定'], r['at']))
    for d in r['道']:
        print('  [%s] %s' % (d['判'], d['道'][:70]))
        print('     理由:%s' % d['理由'][:300])
        for x in d.get('基線實得') or []:
            print('     基線實得:%s' % str(x)[:900])
        for x in d.get('破壞後 指定子項實得') or []:
            print('     破壞後實得:%s' % str(x)[:600])
        if d.get('狀態出現'):
            print('     狀態出現:%s' % d['狀態出現'][:300])
    print('  note:%s' % r['note'][:300])
