# -*- coding: utf-8 -*-
"""第 12 批:看 seed 庫(唯讀開)裡 std / nm 兩顆 Model 的分區、列數、幾個關鍵欄(只讀,不寫任何東西)。"""
import io
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
S = json.load(io.open(r'D:\smartpn-station\沙盒\redrun\b09\seed_base\b13_state.json', encoding='utf-8'))
c = sqlite3.connect('file:%s?mode=ro' % S['seed_db'].replace('\\', '/'), uri=True)
Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]   # noqa: E731
print('state', S['std'], S['nm'])
for mid, sid in (S['std'], S['nm']):
    print('== model', mid, 'stage', sid)
    print(Q('SELECT segment, zone, COUNT(*) FROM model_ie_process WHERE model_id=? AND stage_id=? GROUP BY segment, zone ORDER BY segment, zone', mid, sid))
cols = [r[1] for r in Q('PRAGMA table_info(model_ie_process)')]
print('cols', cols)
mid, sid = S['std']
for z in ('ATOM', '其它直工', '電腦針車'):
    print(z, Q('SELECT seq, process_name, machine_cut_time, layers_per_cut, qty_per_pair, allowance_pct, actual_operators, bobbin_change_time, manual_time, clamp_change_time, machine_time '
              'FROM model_ie_process WHERE model_id=? AND stage_id=? AND zone=? ORDER BY segment, seq LIMIT 8', mid, sid, z))
print('model cols', [r[1] for r in Q('PRAGMA table_info(model)')])
print('model', Q('SELECT id, model_key, cutting_mp, stitching_mp, assembly_mp, stock_mp FROM model WHERE id IN (?,?)', S['std'][0], S['nm'][0]))
print('tables', [r[0] for r in Q("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE '%move%' OR name LIKE '%out%' OR name LIKE '%alloc%' OR name LIKE '%post%' OR name LIKE '%machine%')")])
print('machine_type', Q('SELECT COUNT(*) FROM machine_type'), [r[1] for r in Q('PRAGMA table_info(machine_type)')])
print('users roles', Q('SELECT role, COUNT(*) FROM sys_users GROUP BY role'))
print('eolr versions per model', Q("SELECT n, COUNT(*) FROM (SELECT model_id, COUNT(DISTINCT eolr) n FROM model_ie_process GROUP BY model_id) GROUP BY n"))
