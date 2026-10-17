# -*- coding: utf-8 -*-
r"""M-2 · IE 總表(登入第一眼)—— 逐條量 Jim 11:1x / 11:4x 的五條判準。

Jim 逐字(M-2):
  我的|鞋名|Model|ART|EOLR|cutting|stitching|Assembly
  Model 每個佔已存在的版本數列,缺版不補空列
  三欄 = 實際人數加總,不得減移出
  只顯示審核通過版本的數字;沒有審核版本的 -> 三欄空白
  雙擊 model 那一格進編輯,不設編輯按鈕

本支【只量不改】:先把五條各自的實得寫下來,再決定要不要動碼。
"""
import json
import os
import sys

import sim7_env as E
import s3_verify as S3

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

EOLR = 120
SEG, ZONE = 'cutting', '裁斷機'
FILL = {'mat_cat': 'PU', 'part_name': '鞋面A', 'process_name': '工序A',
        'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300,
        'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 7}

READ_TABLE = r"""() => {
  const t = document.querySelector('table');
  if (!t) return {err:'no table'};
  const cols = Array.from(t.querySelectorAll('thead th'))
                    .map(th => ({col: th.dataset.col||'', text:(th.innerText||'').trim()}));
  const rows = Array.from(t.querySelectorAll('tbody tr')).map(tr => ({
    cls: tr.className,
    model: tr.dataset.model || '',
    eolrAttr: tr.dataset.eolr || '',
    cells: Array.from(tr.children).map(td => ({
      cls: (td.className||''), span: td.rowSpan||1,
      text: (td.innerText||''), raw: td.textContent
    }))
  }));
  return {cols: cols, rows: rows};
}"""

SCAN_EDIT_BTN = r"""() => Array.from(document.querySelectorAll('button,a,[role=button]'))
  .filter(e => e.offsetParent !== null)
  .map(e => (e.innerText||'').trim())
  .filter(t => t && /編輯|编辑|Edit/i.test(t))"""


def mp_cells(row):
    """那一列的 cutting / stitching / assembly 三格(class 含 mp)。"""
    return [c for c in row['cells'] if 'mp' in c['cls'].split()]


def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號\n' + log[-800:])
        return 2
    print('隔離庫種子:%s' % kv)
    srv = E.start_server()
    rep = {}
    try:
        if not E.wait_health():
            print('server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _2, _3 = A1.run_act1(br)
                print('真畫面建好 Model:%s' % mid)

                c = br.new_context(viewport={'width': 1900, 'height': 1080})
                pg = c.new_page()
                E.login(pg, 'editor')

                # ── 0 · 登入第一眼就是哪一頁 ────────────────────────────
                rep['0_登入後網址'] = pg.url
                pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                pg.wait_for_timeout(1200)
                E.shot(pg, 'M2_0_總表_未填未審')
                rep['1_欄序_未填未審'] = pg.evaluate(READ_TABLE)['cols']
                t0 = pg.evaluate(READ_TABLE)
                rep['2_未審時三欄'] = [
                    {'model': r['model'], 'eolr': r['eolrAttr'],
                     'mp': [c['text'] for c in mp_cells(r)]}
                    for r in t0['rows'] if r['model']]

                # ── 1 · 真畫面填一列實際人數並存檔 ──────────────────────
                pg.goto('%s/ie-edit?model_id=%s&eolr=%d&segment=%s' % (E.BASE, mid, EOLR, SEG),
                        wait_until='networkidle')
                pg.wait_for_timeout(900)
                z0 = S3.read_zone(pg, ZONE)
                newrow = [r for r in z0['rows'] if r['isnew']]
                seq = newrow[-1]['seq'] if newrow else None
                bad = []
                for k, v in FILL.items():
                    ok, why = S3.type_cell(pg, ZONE, seq, S3.SRC_CLASS.get(k, 's-' + k), v)
                    if not ok:
                        bad.append((k, why))
                rep['3_打不進去的格'] = bad
                pg.locator('#btn-save').click()
                pg.wait_for_timeout(2200)
                rep['3_存檔訊息'] = pg.locator('#msg').inner_text().strip()[:200]
                E.shot(pg, 'M2_1_編輯頁_已填實際人數7')

                # ── 2 · 回總表:此時仍【沒有審核通過版本】 ───────────────
                pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                pg.wait_for_timeout(1400)
                E.shot(pg, 'M2_2_總表_已填但未審')
                t1 = pg.evaluate(READ_TABLE)
                rep['4_已填未審時三欄'] = [
                    {'model': r['model'], 'eolr': r['eolrAttr'],
                     'mp': [c['text'] for c in mp_cells(r)]}
                    for r in t1['rows'] if r['model']]
                rep['4_該列列數'] = len([r for r in t1['rows'] if r['model'] == str(mid)])

                # ── 3 · DB 對照:這個 Model 真的存在幾個版本 ─────────────
                rep['5_DB_已存在版本'] = [list(r) for r in E.qdb(
                    'SELECT DISTINCT a.eolr FROM model_ie_row_actual a '
                    'JOIN model_ie_process p ON p.id=a.row_id '
                    'WHERE p.model_id=? ORDER BY a.eolr', (mid,))]
                rep['5_DB_該Model的IE列數'] = [list(r) for r in E.qdb(
                    'SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (mid,))]
                rep['5_DB_實際人數逐列'] = [list(r) for r in E.qdb(
                    'SELECT a.eolr, p.segment, p.zone, a.row_id, a.actual_operators '
                    'FROM model_ie_row_actual a JOIN model_ie_process p ON p.id=a.row_id '
                    'WHERE p.model_id=? ORDER BY a.eolr, a.row_id', (mid,))]
                rep['5_DB_通過版'] = [list(r) for r in E.qdb(
                    'SELECT model_id, eolr, stage_id FROM model_ie_stage_approved '
                    'WHERE model_id=?', (mid,))]

                # ── 4 · 雙擊 model 那一格進編輯 / 雙擊鞋名格不進 ────────
                rep['6_可見的編輯按鈕'] = pg.evaluate(SCAN_EDIT_BTN)
                before = pg.url
                pg.locator('tr[data-model="%s"] td.mk' % mid).first.dblclick()
                pg.wait_for_timeout(1500)
                rep['7_雙擊model格_網址'] = pg.url
                rep['7_有沒有進編輯'] = ('/ie-edit' in pg.url)
                E.shot(pg, 'M2_3_雙擊model格_進編輯')
                pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                pg.wait_for_timeout(1200)
                pg.locator('tr[data-model="%s"] td.shoe' % mid).first.dblclick()
                pg.wait_for_timeout(1200)
                rep['8_雙擊鞋名格_網址'] = pg.url
                rep['8_鞋名格有沒有誤進'] = ('/ie-edit' in pg.url)
                E.shot(pg, 'M2_4_雙擊鞋名格_不進編輯')

                # ── 5 · 送審 → 通過 → 回總表看三欄有沒有出現【實際人數加總】 ──
                #   (走真 API,不是種資料進庫;送審/審核的畫面本身是 M-3 的事)
                st, r1 = E.api_as('editor', 'POST',
                                  '/api/model/%s/review/submit' % mid, {})
                rep['9_送審'] = [st, str(r1)[:200]]
                st, q = E.api_as('manager', 'GET', '/api/ie/review/queue')
                rep['9_待審佇列'] = [st, [(x.get('id'), x.get('status')) for x in (q or {}).get('reviews', [])]]
                rid = ((q or {}).get('reviews') or [{}])[0].get('id')
                st, r2 = E.api_as('manager', 'POST', '/api/ie/review/%s/approve' % rid)
                rep['9_通過'] = [st, str(r2)[:200]]
                rep['9_DB_通過版'] = [list(r) for r in E.qdb(
                    'SELECT model_id, eolr, stage_id FROM model_ie_stage_approved')]

                pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                pg.wait_for_timeout(1500)
                E.shot(pg, 'M2_5_總表_通過後三欄出現數字')
                t2 = pg.evaluate(READ_TABLE)
                rep['10_通過後三欄'] = [
                    {'model': r['model'], 'eolr': r['eolrAttr'],
                     'mp': [c['text'] for c in mp_cells(r)]}
                    for r in t2['rows'] if r['model']]
                rep['10_欄名'] = [c['text'] for c in t2['cols']]
                rep['10_該Model列數'] = len([r for r in t2['rows'] if r['model'] == str(mid)])
            finally:
                br.close()
    finally:
        E.stop_server(srv)
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '_m2_verify_out.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print('落檔:%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
