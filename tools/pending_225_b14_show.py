# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 14 批:只讀 —— 印 BOX 裡某份 b14_<段>.json 的指定鍵(不給鍵 = 全部,每鍵截 1500 字)。
用法:python tools/pending_225_b14_show.py <段檔名> [鍵 ...]"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b14')
d = json.load(io.open(os.path.join(BOX, sys.argv[1]), encoding='utf-8'))
keys = sys.argv[2:] or list(d)
for k in keys:
    v = d
    for part in ([k] if k in d else k.split('/')):
        v = v[part]
    print('##', k, ':', json.dumps(v, ensure_ascii=False)[:1500])
