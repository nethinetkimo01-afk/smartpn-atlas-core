# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 14 批:只讀檢視 5140 線上複本(mode=ro)—— 合併群、指派、表結構。不寫任何檔。"""
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
LIVE = r'D:\smartpn-station\station.db'
cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
q = lambda s, *a: cx.execute(s, a).fetchall()
print('group cols', [r[1] for r in q('PRAGMA table_info(model_ie_process_group)')])
print('process cols', [r[1] for r in q('PRAGMA table_info(model_ie_process)')])
print('groups', q('SELECT COUNT(*), COUNT(DISTINCT model_id) FROM model_ie_process_group'))
print('groups by eolr', q('SELECT eolr, COUNT(*) FROM model_ie_process_group GROUP BY eolr'))
print('process eolr', q('SELECT eolr, COUNT(*) FROM model_ie_process GROUP BY eolr'))
print('assign tables', [(r[0], q('SELECT COUNT(*) FROM %s' % r[0])[0][0]) for r in q("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%assign%'")])
hit = []
for g in q('SELECT id, model_id, stage_id, segment, zone, eolr, seqs FROM model_ie_process_group'):
    s = json.loads(g[6])
    if s == [5, 6]:
        nm = [q('SELECT process_name FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? AND seq=?', g[1], g[2], g[3], g[4], x) for x in (2, 3, 4, 5, 6)]
        hit.append((g[0], g[1], g[2], g[3], g[4], g[5], [n[0][0] if n else None for n in nm]))
print('[5,6] groups', len(hit))
for h in hit:
    if any(n and 'phom' in n for n in h[6]):
        print(h)
