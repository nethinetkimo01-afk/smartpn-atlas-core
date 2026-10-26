# -*- coding: utf-8 -*-
"""唯讀:某批紅向清單每一條 → 「查 · 已實作退回」第幾批第幾段(找量測程式用)。用法:python tools\\_redrun_map.py <批號>"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
L = json.load(io.open(os.path.join(DC, '5_產出', '031_往來', '跑M1紅向', '第%02d批_清單.json' % int(sys.argv[1])), encoding='utf-8'))
rc = {}
for f in sorted(glob.glob(os.path.join(DC, '5_產出', '032_往來', '查已實作退回', '第*批_結果.jsonl'))):
    for ln in io.open(f, encoding='utf-8'):
        if ln.strip():
            r = json.loads(ln)
            rc[r['id']] = (os.path.basename(f)[:5], r.get('seg'), r.get('n'), r.get('verdict', r.get('判定')))
for it in L['items']:
    print(it['n'], it['id'], rc.get(it['id']))
