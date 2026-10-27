# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 13 批:只讀檢視 5140 線上複本(mode=ro)的匯入相關表形狀。不寫任何檔。"""
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
LIVE = r'D:\smartpn-station\station.db'
cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
q = lambda s, *a: cx.execute(s, a).fetchall()
for t in ('model', 'ob_header', 'ob_articles', 'ie_process', 'model_ie_process', 'ie_assignments', 'model_assignments'):
    try:
        cols = [r[1] for r in q('PRAGMA table_info(%s)' % t)]
        n = q('SELECT COUNT(*) FROM %s' % t)[0][0]
        print(t, n, cols)
    except Exception as e:
        print(t, 'ERR', e)
print('model created_by', q("SELECT created_by, COUNT(*), SUM(TRIM(COALESCE(model_key,''))=''), SUM(TRIM(COALESCE(model_key,''))<>'') FROM model GROUP BY created_by"))
print('tables with assign', [r[0] for r in q("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%assign%'")])
print('model_ie_process by created_by-model', q("SELECT COUNT(*) FROM model_ie_process mp JOIN model m ON m.id=mp.model_id WHERE m.created_by='migration'"))
print('nonempty key sample count', q("SELECT COUNT(*) FROM model WHERE TRIM(COALESCE(model_key,''))<>''"))
