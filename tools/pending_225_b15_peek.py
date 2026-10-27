# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 15 批:只讀檢視 5140 線上複本(mode=ro)—— 序號異常清單的分區對現況。不寫任何檔。"""
import csv
import io
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
LIVE = r'D:\smartpn-station\station.db'
CSV = r'D:\smartpn-datacenter\DC\5_產出\測試產物\序號異常清單_20261013.csv'
cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
q = lambda s, *a: cx.execute(s, a).fetchall()
print('process cols', [r[1] for r in q('PRAGMA table_info(model_ie_process)')])
print('eolr dist', q('SELECT eolr, COUNT(*) FROM model_ie_process GROUP BY eolr'))
rows = list(csv.DictReader(io.open(CSV, encoding='utf-8-sig')))
print('csv rows', len(rows), rows[0])
same = diff = 0
for r in rows[:75]:
    got = q('SELECT MIN(seq), MAX(seq), COUNT(*) FROM model_ie_process WHERE model_id=? AND segment=? AND zone=?',
            int(r['model_id']), r['段'], r['分區'])[0]
    want = (int(r['最小序號']), int(r['最大序號']), int(r['列數']))
    if tuple(got) == want:
        same += 1
    else:
        diff += 1
        if diff <= 8:
            print('diff', r['model_id'], r['段'], r['分區'], 'csv', want, 'now', got)
print('same', same, 'diff', diff)
