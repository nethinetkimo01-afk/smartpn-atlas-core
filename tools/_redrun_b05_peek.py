# -*- coding: utf-8 -*-
"""唯讀:第 5 批紅向工具要用的錨點現查(5140 庫唯讀:model / ob_articles 的唯一約束;C833 / C834 落檔結構)。用法:python tools\\_redrun_b05_peek.py"""
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
LIVE = r'D:\smartpn-station\station.db'
c = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
for t in ('model', 'ob_articles', 'ie_assignments'):
    print(t, c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0][:600])
    for r in c.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name=?", (t,)):
        print('  idx', r)
c.close()
DC = r'D:\smartpn-datacenter\DC'
E = json.load(io.open(os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C833_實得_20260823.json'), encoding='utf-8'))
print('C833 keys', list(E))
print('lock keys', list(E['lock']), list(E['lock']['off_b0']))
print('screen keys', list(E['screen']), 'cells', list(E['screen']['cells'])[:30])
print('cell sample', json.dumps(E['screen']['cells']['off_b0_zh'], ensure_ascii=False)[:600])
print('cancel', json.dumps(E['screen']['cells']['cancel_zh'], ensure_ascii=False)[:400])
print('fn_src head', E['screen']['fn_src'][:120])
E4 = json.load(io.open(os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C834_實得_20260823.json'), encoding='utf-8'))
print('C834 keys', list(E4), list(E4['cells'])[:20])
k = [x for x in E4['cells'] if not x.startswith('FAIL')][0]
print(k, json.dumps(E4['cells'][k], ensure_ascii=False)[:500])
print('FAIL', json.dumps(E4['cells']['FAIL_s7ed_zh'], ensure_ascii=False)[:500])
E2 = json.load(io.open(os.path.join(DC, '3_過程', '封存', '落檔_202608', 'C832_實得_20260823.json'), encoding='utf-8'))
print('C832 lock_cells', {k: (v.get('error_key'), v.get('has_notice')) for k, v in E2['lock_cells'].items()})
