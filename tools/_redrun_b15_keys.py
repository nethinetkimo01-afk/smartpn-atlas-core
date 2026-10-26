# -*- coding: utf-8 -*-
"""第 15 批:看 C955 / C956 落檔的欄位(只讀)。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
H = r'D:\smartpn-datacenter\DC\9_歸檔\歷史實得_C編號'
for n in ('C955_216種分堆.json', 'C956_母體切法_實得.json', 'C956_交叉表_實得.json', 'C954_兩路字面對照.json',
          'C953_白名單掃描_實得_c973.json'):
    d = json.load(io.open(os.path.join(H, n), encoding='utf-8'))
    print('=' * 20, n, list(d.keys()))
    for k, v in d.items():
        if k in ('逐種',):
            print('  ', k, len(v), json.dumps(v[0], ensure_ascii=False)[:300])
        elif k == '堆':
            print('  ', k, {a: b['種數'] for a, b in v.items()})
        elif isinstance(v, (dict, list)):
            print('  ', k, json.dumps(v, ensure_ascii=False)[:700])
        else:
            print('  ', k, v)
print(os.path.isdir(r'D:\smartpn-mp-model-wt\flask_backend\data\auto_backup'),
      len(os.listdir(r'D:\smartpn-mp-model-wt\flask_backend\data\auto_backup')) if os.path.isdir(r'D:\smartpn-mp-model-wt\flask_backend\data\auto_backup') else None)
