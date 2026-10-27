# -*- coding: utf-8 -*-
"""第 5 批唯讀找出處(二):C999 備份那一份、_c901 整庫錨的鍵與時間戳、5140 唯讀複本 row_actual。只印。
用法:python tools/pending_225_b05_peek2.py
"""
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
T = os.path.join(DC, '3_過程', '工具')


def walk(d, pre='', depth=0):
    if not isinstance(d, dict) or depth > 2:
        return
    for k, v in d.items():
        if k in ('A面_資料表',):
            print(pre + k, '(%d 張)' % len(v))
            continue
        s = json.dumps(v, ensure_ascii=False, default=str)
        print(pre + k, '::', s[:220])
        if isinstance(v, dict) and len(s) > 220:
            walk(v, pre + '  ', depth + 1)


bk = json.load(io.open(os.path.join(T, '_c1009_bk_C999_第10項_對照表_實得.json'), encoding='utf-8'))
print('== bk 判準')
for x in bk.get('判準', []):
    print(x.get('號'), x.get('過'), json.dumps(x.get('實得'), ensure_ascii=False)[:300])
print('== bk 其他鍵')
for k in bk:
    if k != '判準':
        print(k, json.dumps(bk[k], ensure_ascii=False, default=str)[:600])
for p in ('_c901_db_開場.json', '_c901_db_收工.json', '_c901_db_收工後.json', '_c901_db_紅向.json'):
    print('==', p)
    walk(json.load(io.open(os.path.join(T, p), encoding='utf-8')))
print('== _c901_dbanchor.py 前 40 行')
print(''.join(io.open(os.path.join(T, '_c901_dbanchor.py'), encoding='utf-8').readlines()[:40]))
c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
print('row_actual 全表', c.execute('SELECT COUNT(*) FROM model_ie_row_actual').fetchone(),
      'eolr 分佈', c.execute('SELECT eolr, COUNT(*) FROM model_ie_row_actual GROUP BY eolr').fetchall())
print('process snapshot 相關表', [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'model_ie%'")])
c.close()
