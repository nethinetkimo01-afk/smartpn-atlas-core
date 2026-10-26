# -*- coding: utf-8 -*-
"""第 15 批:唯讀看 5140 station.db 的 model 表 model_key(mode=ro;只印前幾列)+ 10_SPEC 裡「的出口是【命中 = 0】」出現在哪幾行。"""
import io
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
print([r[1] for r in c.execute('pragma table_info(model)')])
print(c.execute('select count(*), sum(model_key is null), sum(model_key = "") from model').fetchone())
for r in c.execute('select id, model_key from model order by id limit 5'):
    print(r)
print('GD-M1 in model_key:', c.execute("select count(*) from model where model_key='GD-M1'").fetchone())
c.close()
s = io.open(r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC.md', encoding='utf-8').read().split('\n')
for i, ln in enumerate(s, 1):
    if '的出口是【命中 = 0】' in ln:
        print(i, ln[:120])
