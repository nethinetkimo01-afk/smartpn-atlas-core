"""第 20 批:印「查 · 已實作退回」那幾段(b07 seg 2/3/4/7/8、b06 seg13)每個子項的結果(最後一筆)。只讀。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = r'D:\smartpn-datacenter\DC\5_產出\032_往來\查已實作退回'
for b, segs in (('第06批_結果.jsonl', (13,)), ('第07批_結果.jsonl', (2, 3, 4, 7, 8))):
    last = {}
    for ln in io.open(os.path.join(D, b), encoding='utf-8'):
        if ln.strip():
            r = json.loads(ln)
            last[r.get('seg')] = r
    for s in segs:
        r = last.get(s)
        print('=' * 10, b, s, r.get('id'), r.get('verdict', r.get('判定')), r.get('head'), r.get('at'))
        for k, v in r.items():
            if k in ('subs', '子項'):
                for x in v:
                    x = list(x.values()) if isinstance(x, dict) else x
                    print('   ', str(x[0])[:90], '|', x[1], '|', str(x[2])[:int(sys.argv[1]) if len(sys.argv) > 1 else 200])
        print('   keys', list(r.keys()))
