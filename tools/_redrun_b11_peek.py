# -*- coding: utf-8 -*-
"""第 11 批探路(只讀):seed 庫 / 5140 線上複本的幾個數,與 b19 Excel 重算檔 STF / 成型UV 的逐列 EOLR。不寫任何庫。"""
import io
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ST = json.load(io.open(r'D:\smartpn-station\沙盒\redrun\b09\seed_base\b13_state.json', encoding='utf-8'))
LIVE = r'D:\smartpn-station\station.db'


def ro(p):
    c = sqlite3.connect('file:%s?mode=ro' % p.replace('\\', '/'), uri=True)
    c.row_factory = sqlite3.Row
    return c


for nm, p in (('seed', ST['seed_db']), ('live', LIVE)):
    c = ro(p)
    Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]   # noqa: E731
    print('==', nm)
    print('model 數', Q('SELECT COUNT(*) FROM model'), 'model_key 分布前 3', Q("SELECT model_key, COUNT(*) FROM model GROUP BY model_key ORDER BY 2 DESC LIMIT 3"))
    print('ob_articles 數', Q('SELECT COUNT(*) FROM ob_articles'), 'model_id NULL', Q('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NULL'),
          '指不到', Q('SELECT COUNT(*) FROM ob_articles a WHERE a.model_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM model m WHERE m.id=a.model_id)'))
    print('model 欄', [r[1] for r in Q('PRAGMA table_info(model)')])
    print('ob_articles 欄含 mp', [r[1] for r in Q('PRAGMA table_info(ob_articles)') if 'mp' in r[1].lower()])
    print('model 索引', Q("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='model'"))
    print('eolr 分布', Q('SELECT eolr, COUNT(*) FROM model_ie_process GROUP BY eolr'), 'row_eolr 分布', Q('SELECT row_eolr, COUNT(*) FROM model_ie_process GROUP BY row_eolr'))
    print('每顆 Model 版本數分布(非 scratch)', Q("SELECT n, COUNT(*) FROM (SELECT model_id, COUNT(*) n FROM model_ie_stage WHERE stage_name NOT LIKE '~scratch~%' GROUP BY model_id) GROUP BY n"))
    print('process 分區列數', Q('SELECT segment, zone, COUNT(*) FROM model_ie_process GROUP BY segment, zone ORDER BY segment, zone'))
    if nm == 'seed':
        for mid, sid in (ST['std'], ST['nm']):
            print('model', mid, 'stage', sid, Q('SELECT segment, zone, COUNT(*), SUM(row_eolr IS NOT NULL), SUM(interlock_cut IS NOT NULL AND interlock_cut<>1) FROM model_ie_process WHERE model_id=? AND stage_id=? GROUP BY segment, zone', mid, sid))
            print('  版本', Q('SELECT id, stage_name FROM model_ie_stage WHERE model_id=?', mid), 'key', Q('SELECT model_key FROM model WHERE id=?', mid))
    c.close()
for e in (60, 120):
    xl = json.load(io.open(r'D:\smartpn-datacenter\DC\9_待刪\032_recheck\b19_xlcalc_%d.json' % e, encoding='utf-8'))
    print('xlcalc', e, list(xl.keys())[:8])
    for sh, cells in xl.items():
        if not isinstance(cells, list):
            continue
        hdr = {}
        for c in cells:
            if str(c.get('v')).strip() == 'EOLR':
                hdr[int(c['c'])] = int(c['r'])
        vals = {}
        for col, r0 in hdr.items():
            vals[col] = sorted({str(c['v']) for c in cells if int(c['c']) == col and int(c['r']) > r0})[:10]
        print('  ', sh, 'EOLR 欄(列號)', hdr, '值', vals)
