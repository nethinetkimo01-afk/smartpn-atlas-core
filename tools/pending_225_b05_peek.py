# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 5 批:唯讀找出處(落檔結構、5140 唯讀複本幾個數)。只印,不寫任何檔。
用法:python tools/pending_225_b05_peek.py
"""
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
H = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
T = os.path.join(DC, '3_過程', '工具')


def show(p, n=1800):
    d = json.load(io.open(p, encoding='utf-8'))
    print('==', os.path.basename(p))
    print(json.dumps(d, ensure_ascii=False, default=str)[:n])
    print()


for p in (os.path.join(H, 'C999_第10項_對照表_實得.json'), os.path.join(H, 'C1010_item10_18格落差_實得.json'),
          os.path.join(H, 'C969_那6筆eolr190_實得.json')):
    show(p, 3500)
for p in ('_c901_db_開場.json', '_c901_db_收工.json', '_c901_db_收工後.json'):
    show(os.path.join(T, p), 900)
c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
for sql in ("SELECT COUNT(*) FROM model_ie_post_value", "SELECT COUNT(*) FROM model WHERE model_key='C879-STD'",
            "SELECT model_key FROM model WHERE model_key LIKE 'GD-M%'", "SELECT COUNT(*) FROM model_ie_process",
            "SELECT COUNT(*) FROM model_ie_post_actual WHERE post_op_id IS NULL"):
    try:
        print(sql, '=>', c.execute(sql).fetchall())
    except Exception as e:
        print(sql, '=>', e)
c.close()
