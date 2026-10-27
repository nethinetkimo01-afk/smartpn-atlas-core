# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 13 批:只讀檢視 —— 某鞋型本尊 header 的來源列 vs 庫 Model 本體列,印逐格比對的差。不寫任何檔。
用法:python tools/pending_225_b13_peek2.py <鞋型> <header> <eolr>"""
import collections
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
RAW = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009\raw'
LIVE = r'D:\smartpn-station\station.db'
nm, h, e = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
mid = cx.execute("SELECT id FROM model WHERE display_name=?", (nm,)).fetchone()[0]
db = collections.Counter((r[0], (r[2] or '').strip(), None if r[3] is None else round(float(r[3]), 6)) for r in cx.execute(
    "SELECT segment, zone, COALESCE(NULLIF(TRIM(process_name),''), part_name), normal_time FROM model_ie_process WHERE model_id=?", (mid,)))
src = collections.Counter()
for sg in ('cutting', 'stitching', 'assembly', 'stf'):
    p = os.path.join(RAW, 'header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
    if os.path.exists(p):
        for z in json.load(io.open(p, encoding='utf-8'))['zones']:
            if z['zone'] != '_summary':
                for x in z['rows']:
                    src[(sg, (x.get('process_name') or '').strip(), None if x.get('normal_time') in (None, '') else round(float(x['normal_time']), 6))] += 1
print('db', sum(db.values()), 'src', sum(src.values()))
print('只在庫', list((db - src).items())[:6])
print('只在來源', list((src - db).items())[:6])
