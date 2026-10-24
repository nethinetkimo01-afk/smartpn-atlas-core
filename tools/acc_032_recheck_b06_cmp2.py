# -*- coding: utf-8 -*-
"""第 6 批重做:列出第 4 段 got 字面不同那一格;印 HTTP 各趟的真庫 sha256 是否不變。"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
RES = os.path.join(r'D:\smartpn-datacenter\DC', '5_產出', '032_往來', '查已實作退回', '第06批_結果.jsonl')
BOX = os.path.join(r'D:\smartpn-datacenter\DC', '9_待刪', '032_recheck')
cut = sys.argv[1]
old, new = {}, {}
for ln in io.open(RES, encoding='utf-8'):
    if ln.strip():
        d = json.loads(ln)
        (new if d['at'] >= cut else old)[d['seg']] = d
for x, y in zip(old[4]['subs'], new[4]['subs']):
    if x['got'] != y['got']:
        print('格:', x['k'])
        print('  上一輪:', str(x['got'])[:600])
        print('  本輪  :', str(y['got'])[:600])


def walk(o, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            if 'sha' in str(k) and ('真庫' in str(k) or '不變' in str(k)):
                yield path + '/' + str(k), v
            yield from walk(v, path + '/' + str(k))


for p in sorted(glob.glob(os.path.join(BOX, 'b06_http_*.json'))):
    d = json.load(io.open(p, encoding='utf-8'))
    print(os.path.basename(p), list(walk(d))[:3])
