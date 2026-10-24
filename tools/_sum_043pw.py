# -*- coding: utf-8 -*-
"""一次性:把 043 第四項命中清單依資料夾彙總(只讀路徑,不讀字串)。"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
F = r'D:\smartpn-datacenter\DC\5_產出\043_往來\043第四項_密碼字串命中清單_20261024.jsonl'
c, n = collections.Counter(), collections.Counter()
for ln in open(F, encoding='utf-8'):
    d = json.loads(ln)
    parts = d['path'].split('\\')
    if parts[1] == 'smartpn-mp-model-wt':
        k = '程式樹\\' + (parts[2] if len(parts) > 3 else '(根目錄)')
    else:
        k = '\\'.join(parts[3:5]) if len(parts) > 5 else '\\'.join(parts[3:4])
    c[k] += 1
    n[k] += d['n']
for k, v in c.most_common(20):
    print('| `%s` | %d | %d |' % (k, v, n[k]))
print('合計', sum(c.values()), sum(n.values()))
