# -*- coding: utf-8 -*-
"""列表頁驗收(規格書修正單_20261012_Model欄匯空值 條 4、條 6-1/2/4;⑫IE總表 r5、r6、r7、r19):
  1 Model 欄全空的庫:Model 欄每一格顯示「—」(不是空白、不是鞋名)
  2 鞋名正確(= display_name),不等於 Model 欄
  3 一列 = 鞋名(Model)+ EOLR:畫面列數 = 庫裡每個 Model 的 EOLR 版本數(沒有版本的 1 列)合計;不是一個 ART 一列
  4 該列的 ART 逗號分隔:每個 Model 畫面上的 ART 集合 = 庫裡該 Model 底下全部 ART
  5 鞋名跨列合併(rowspan)= 該 Model 的列數
用法: python tools\\verify_list_rows.py [--db <庫,預設 5140 庫的複本>]  (測試跑在隔離複本上,不碰 5140)"""
import argparse
import collections
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _live_guard import isolated_site, LIVE_DB  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--db', default=LIVE_DB)
a = ap.parse_args()
RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


import re
norm = lambda x: re.sub(r'\s+', ' ', x or '').strip()      # 畫面 innerText 會收合連續空白;兩邊都收合再比
base = isolated_site(a.db)
# 期望值:直接從庫算(不走畫面那條路)——複本庫就是畫面讀的庫
iso_db = None
c = sqlite3.connect('file:' + a.db.replace(chr(92), '/') + '?mode=ro', uri=True)
c.row_factory = sqlite3.Row
models = {r['id']: r for r in c.execute('select id, model_key, display_name from model')}
arts = collections.defaultdict(set)
eol = collections.defaultdict(set)
for r in c.execute('select a.model_id, a.art, h.eolr from ob_articles a join ob_header h on h.id=a.header_id where a.model_id is not null'):
    arts[r['model_id']].add(r['art'].strip().upper())
    eol[r['model_id']].add(r['eolr'])
c.close()
# EOLR 版本 = 系統自己的定義(BT-16:操作員存出來的版本;`model_eolr_versions`),沒有版本的 Model 仍畫 1 列
os.environ['ATLAS_DB'] = a.db
os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, os.path.join(HERE, '..', 'flask_backend'))
import database as _d  # noqa: E402
_cn = _d.get_conn()
_ver = _d.model_eolr_versions(_cn)
_cn.close()
exp_rows = {mid: max(1, len(_ver.get(mid, ()))) for mid in models if arts.get(mid) or _ver.get(mid)}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_context(viewport={'width': 1700, 'height': 1000}).new_page()
    pg.goto(base + '/login', wait_until='domcontentloaded')
    pg.locator('#username').fill('manager'); pg.locator('#password').fill('sim2026')
    pg.click('button[type=submit]'); pg.wait_for_timeout(1500)
    pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(2500)
    data = pg.evaluate("""() => {
      const out = {}; const mks = [];
      document.querySelectorAll('#grid tr.mrow[data-model]').forEach(tr => {
        const m = tr.dataset.model;
        const o = out[m] || (out[m] = {rows: 0, shoe: null, arts: null, rs: null});
        o.rows++;
        const sh = tr.querySelector('td.shoe'); if (sh) { o.shoe = sh.innerText.trim(); o.rs = sh.getAttribute('rowspan'); }
        const ar = tr.querySelector('td.arts-cell'); if (ar) o.arts = ar.innerText.trim();
        const mk = tr.querySelector('td.mk'); if (mk) mks.push(mk.innerText.trim());
      });
      return {out: out, mks: mks};
    }""")
    br.close()
out = data['out']
bad_mk = [x for x in data['mks'] if x != '—']
ck('1 Model 欄:%d 個 Model 欄的格子全部顯示「—」(沒有空白、沒有鞋名)' % len(data['mks']), data['mks'] and not bad_mk, bad_mk[:3])
ck('2 鞋名顯示 = 庫裡 display_name、且不等於 Model 欄', all(norm(out.get(str(m), {}).get('shoe')) == norm(models[m]['display_name']) for m in exp_rows if str(m) in out) and all(models[m]['display_name'] != '—' for m in exp_rows),
   [(m, out.get(str(m), {}).get('shoe'), models[m]['display_name']) for m in exp_rows if norm(out.get(str(m), {}).get('shoe')) != norm(models[m]['display_name'])][:3])
miss = [m for m in exp_rows if str(m) not in out]
ck('3a 每個有資料的 Model 都在畫面上(%d 個)' % len(exp_rows), not miss, miss[:5])
badrows = {m: (out[str(m)]['rows'], exp_rows[m]) for m in exp_rows if str(m) in out and out[str(m)]['rows'] != exp_rows[m]}
ck('3 一列 = 鞋名 + EOLR:畫面列數 = 每個 Model 的 EOLR 版本數(合計 %d 列)' % sum(exp_rows.values()), not badrows and sum(v['rows'] for v in out.values()) == sum(exp_rows.values()), (list(badrows.items())[:3], sum(v['rows'] for v in out.values()), sum(exp_rows.values())))
bad_arts = []
for m in exp_rows:
    if str(m) not in out:
        continue
    got = {norm(x).upper() for x in (out[str(m)]['arts'] or '').split(',') if x.strip()}
    if got != {norm(x) for x in arts.get(m, set())}:
        bad_arts.append((m, sorted(got)[:3], sorted(arts.get(m, set()))[:3]))
ck('4 ART 逗號分隔:每個 Model 畫面上的 ART 集合 = 庫裡該 Model 全部 ART(缺漏/多出 0)', not bad_arts, bad_arts[:3])
bad_rs = [(m, out[str(m)]['rs'], exp_rows[m]) for m in exp_rows if str(m) in out and exp_rows[m] > 1 and str(out[str(m)]['rs']) != str(exp_rows[m])]
ck('5 鞋名 rowspan = 該 Model 的列數(多 EOLR 的 Model 才有 rowspan)', not bad_rs, bad_rs[:3])
print('=' * 50)
print('列表頁一列=鞋名+EOLR:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
