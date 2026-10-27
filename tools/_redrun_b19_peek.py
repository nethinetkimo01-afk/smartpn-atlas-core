# -*- coding: utf-8 -*-
"""第 19 批:5140 station.db 唯讀看幾個數(ob_header Target Output / (N Prs 矛盾 / ie_version / IE 表欄名)。"""
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
q = lambda s, *a: c.execute(s, a).fetchall()
print('ob_header', q('SELECT COUNT(*) FROM ob_header'), 'TargetOutput', q("SELECT COUNT(*) FROM ob_header WHERE model_name LIKE '%Target Output%'"))
bad = 0
for i, n, e in q('SELECT id, model_name, eolr FROM ob_header'):
    m = re.search(r'\((\d+)\s*Prs', n or '')
    if m and int(m.group(1)) != (e or 0):
        bad += 1
print('(N Prs 矛盾', bad)
print('ie_version', q('SELECT COUNT(*) FROM ie_version'))
print('47/140', q('SELECT id, length(model_name) FROM ob_header WHERE id IN (47,140,100047,100140)'))
tabs = [r[0] for r in q("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE 'ie\\_%' ESCAPE '\\' OR name LIKE 'model\\_ie\\_%' ESCAPE '\\') ORDER BY name")]
print('IE 表', tabs)
hit = [(t, r[1]) for t in tabs for r in q('PRAGMA table_info("%s")' % t) if r[1] in ('协理给', '合計', '協理給', '合计')]
print('K/L 命中', hit)
print('model_ie_process zone 裁斷機', q("SELECT COUNT(*) FROM model_ie_process WHERE zone='裁斷機'"))
