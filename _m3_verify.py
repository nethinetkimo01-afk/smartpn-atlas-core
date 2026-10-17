# -*- coding: utf-8 -*-
r"""M-3 · 送審 → 駁回 → 通過 → 綠字 → IE 總表出現數字。★只量不改。

Jim 逐字(M-3):
  送審完全不擋(只提示不阻止);駁回原因必填(不填按不下去)
  通過 -> 下拉框變綠字,只有一個(60 一個、120 一個)
  manager 可設鎖定版;manager 不能編 IE
  審核記錄四欄:時間/誰/動作/版本名稱(只記通過的版本)
"""
import json
import os
import sys

import sim7_env as E

FILL = {'mat_cat': 'PU', 'part_name': '鞋面A', 'process_name': '工序A',
        'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300,
        'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 7}

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

READ_OPTS = r"""() => {
  const s = document.getElementById('stage-sel');
  if (!s) return {exists:false};
  const cs = getComputedStyle(s);
  return {exists:true, visible: s.offsetParent !== null && cs.display !== 'none',
    selColor: cs.color, selWeight: cs.fontWeight,
    opts: Array.from(s.options).map(o => ({
      v:o.value, text:o.textContent.trim(),
      approvedAttr: o.getAttribute('data-approved') || '',
      color: (o.style && o.style.color) || '',
      weight: (o.style && o.style.fontWeight) || ''}))};
}"""

DLG = r"""() => {
  const m = document.getElementById('atlas-dlg-mask');
  if (!m) return {open:false};
  const e = document.getElementById('atlas-dlg-err');
  return {open:true,
    title:(document.getElementById('atlas-dlg-title')||{}).textContent||'',
    msg:(document.getElementById('atlas-dlg-msg')||{}).textContent||'',
    err:(e&&e.style.display!=='none')?(e.textContent||''):'' };
}"""

EDITABLE = r"""() => {
  const vis = e => e.offsetParent !== null;
  const inputs = Array.from(document.querySelectorAll(
      'input:not([type=hidden]):not([disabled]):not([readonly]),' +
      'select:not([disabled]),textarea:not([disabled]):not([readonly]),' +
      '[contenteditable=true]')).filter(vis);
  return {count: inputs.length,
          ids: inputs.map(e=>e.id||e.name||e.className||e.tagName).slice(0,40)};
}"""

SCAN_TXT = r"""(re) => Array.from(document.querySelectorAll('button,a,[role=button]'))
  .filter(e => e.offsetParent !== null)
  .map(e => (e.innerText||'').trim())
  .filter(t => t && new RegExp(re).test(t))"""


def sel_hist(mid=None):
    """★ie_review 掛的是 header_id(ob_header),★沒有 model_id 這一欄 ——
    ★隔離庫整輪只有這一個 Model,★整表取回即可(header_id 一併帶著看)。"""
    return [list(r) for r in E.qdb(
        "SELECT r.id, r.header_id, r.stage_id, r.model_stage_id, r.stage_name, r.status,"
        " r.submitted_by, r.submitted_at, r.reviewed_by, r.reviewed_at, r.reject_reason"
        " FROM ie_review r ORDER BY r.id")]


def actuals(mid):
    return [list(x) for x in E.qdb(
        'SELECT a.row_id, a.actual_operators FROM model_ie_row_actual a '
        'JOIN model_ie_process p ON p.id=a.row_id WHERE p.model_id=? '
        'ORDER BY a.row_id', (mid,))]


def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號\n' + log[-800:])
        return 2
    print('隔離庫種子:%s' % kv)
    srv = E.start_server()
    rep = {}
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '_m3_verify_out.json')

    def dump():
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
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

                # ══ 條 1 · 送審完全不擋(★一格都沒填就送) ═══════════════
                ce = br.new_context(viewport={'width': 1900, 'height': 1080})
                ed = ce.new_page()
                E.login(ed, 'editor')
                ed.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
                        wait_until='networkidle')
                ed.wait_for_timeout(1500)
                rep['1_送審鈕可見'] = ed.locator('#btn-submit-review').is_visible()
                rep['1_送審鈕字'] = ed.locator('#btn-submit-review').inner_text().strip()
                E.shot(ed, 'M3_1_editor_未填就要送審')
                ed.locator('#btn-submit-review').click()
                ed.wait_for_timeout(1000)
                d = ed.evaluate(DLG)
                rep['1_送審時彈出'] = d
                if d.get('open'):
                    E.shot(ed, 'M3_1b_送審提示框')
                    ed.locator('#atlas-dlg-ok').click()
                    ed.wait_for_timeout(2000)
                rep['1_送審後DB'] = sel_hist(mid)
                rep['1_送審有沒有成功'] = any(x[5] == 'pending' for x in rep['1_送審後DB'])

                # ══ 條 2 · 駁回原因必填(不填按不下去) ═══════════════════
                cm = br.new_context(viewport={'width': 1900, 'height': 1080})
                mg = cm.new_page()
                E.login(mg, 'manager')
                mg.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
                mg.wait_for_timeout(1800)
                rep['2_待審佇列頁'] = mg.url
                E.shot(mg, 'M3_2_manager_待審佇列')
                rjs0 = mg.locator('button', has_text='駁回')
                rep['2_駁回鈕幾顆'] = rjs0.count()
                rep['2_佇列畫面文字'] = mg.evaluate("() => document.body.innerText")[:600]
                if not rjs0.count():
                    rep['★條2量不到'] = '待審佇列沒有【駁回】鈕 ⇒ 條 1 的送審沒有成功'
                    dump()
                    raise SystemExit('條 1 送審沒成功,佇列是空的 —— 見 _m3_verify_out.json')
                rj = rjs0.first
                rep['2_駁回鈕可見'] = rj.is_visible()
                rj.click()
                mg.wait_for_timeout(800)
                rep['2_駁回框'] = mg.evaluate(DLG)
                before = sel_hist(mid)
                mg.locator('#atlas-dlg-ok').click()          # ★不填直接按
                mg.wait_for_timeout(1000)
                rep['2_空白按下去之後'] = mg.evaluate(DLG)
                rep['2_空白按下去_DB有沒有變'] = (sel_hist(mid) != before)
                E.shot(mg, 'M3_2b_駁回原因空白_按不下去')

                # ★★直呼 API 的那一測【往後挪到條 2c】——
                #   ★上一次量的時候它擺在這裡,★空原因 200 把這一筆 pending 吃掉了
                #   ⇒ ★條 2b(editor 看不看得到原文)量到的是【空原因】,★等於沒量到。
                REASON = '裁斷機 第3列 實際人數 少填一格,補上再送'
                mg.reload(wait_until='networkidle')
                mg.wait_for_timeout(1800)
                rjs = mg.locator('button', has_text='駁回')
                rep['2_填原因前_駁回鈕數'] = rjs.count()
                if rjs.count():
                    rjs.first.click()
                    mg.wait_for_timeout(700)
                    mg.locator('#atlas-dlg-input').fill(REASON)
                    mg.locator('#atlas-dlg-ok').click()
                    mg.wait_for_timeout(1800)
                rep['2_填了原因之後DB'] = sel_hist(mid)
                E.shot(mg, 'M3_2c_已駁回')

                # ══ 條 2b · editor 看得到駁回原文 ══════════════════════
                ed.reload(wait_until='networkidle')
                ed.wait_for_timeout(2000)
                body = ed.evaluate("() => document.body.innerText")
                rep['2b_editor畫面有沒有原文'] = (REASON in body)
                rep['2b_editor畫面出現的那一段'] = next(
                    (l.strip() for l in body.splitlines() if REASON[:8] in l), '')
                E.shot(ed, 'M3_2d_editor看到駁回原因原文')

                # ══ 條 2c · ★該擋的有沒有擋:★直呼 API 空原因 ═══════════
                #   自檢 A5:★入口節點數 0 + ★直呼 API 403/405/409 + ★回頭查 DB 沒改
                ed.locator('#btn-submit-review').click()
                ed.wait_for_timeout(900)
                if ed.evaluate(DLG).get('open'):
                    ed.locator('#atlas-dlg-ok').click()
                ed.wait_for_timeout(2000)
                pend = [x for x in sel_hist(mid) if x[5] == 'pending']
                rid = pend[-1][0] if pend else None
                b4 = sel_hist(mid)
                st, r = E.api_as('manager', 'POST',
                                 '/api/ie/review/%s/reject' % rid, {'reason': ''})
                rep['2c_直呼API空原因'] = [st, str(r)[:200]]
                rep['2c_直呼後DB有沒有變'] = (sel_hist(mid) != b4)
                rep['2c_直呼後DB'] = sel_hist(mid)

                # ══ 條 3 · 通過 → 下拉框綠字,60 一個 120 一個 ═══════════
                # ★★走【真流程】:★逐格填值 → 存檔 → 送審 → 通過 → 綠字。
                #   ★上一次量是拿【一格都沒填】那一版去通過(那是條 1 用的),
                #   ★量到綠字 0 個 —— ★那一半是量法造成的,★不是純的實得。
                # ★★先解凍:★條 2c 那一筆★還是 pending(送審 = 這一版凍結,四個角色都不能改)
                #   ⇒ ★不解凍的話下面每一格都是「灰底鎖死」、存檔鈕也不可見(★上一次就卡在這)。
                #   ★這一步是【佈置】不是【判準】,∴ 走 API 帶原因駁回即可
                #   (★真畫面的駁回動線已經在條 2 逐格量過了)。
                _p = [x for x in sel_hist(mid) if x[5] == 'pending']
                if _p:
                    st, r = E.api_as('manager', 'POST',
                                     '/api/ie/review/%s/reject' % _p[-1][0],
                                     {'reason': '解凍用:條 3 要重填'})
                    rep['3_佈置_解凍駁回'] = [st, str(r)[:120]]
                import s3_verify as S3
                for eolr in (60, 120):
                    ed.goto('%s/ie-edit?model_id=%s&eolr=%d&segment=cutting'
                            % (E.BASE, mid, eolr), wait_until='networkidle')
                    ed.wait_for_timeout(1500)
                    z0 = S3.read_zone(ed, '裁斷機')
                    nr = [r for r in z0['rows'] if r['isnew']]
                    seq = nr[-1]['seq'] if nr else None
                    bad = []
                    for k, v in FILL.items():
                        ok, why = S3.type_cell(ed, '裁斷機', seq,
                                               S3.SRC_CLASS.get(k, 's-' + k), v)
                        if not ok:
                            bad.append((k, why))
                    rep['3_填值_EOLR%d_打不進去的格' % eolr] = bad
                    ed.locator('#btn-save').click()
                    ed.wait_for_timeout(2200)
                    rep['3_填值_EOLR%d_存檔訊息' % eolr] = \
                        ed.locator('#msg').inner_text().strip()[:160]
                rep['3_填完DB_實際人數'] = [list(r) for r in E.qdb(
                    'SELECT a.eolr, a.actual_operators FROM model_ie_row_actual a '
                    'JOIN model_ie_process p ON p.id=a.row_id WHERE p.model_id=? '
                    'ORDER BY a.eolr', (mid,))]
                ed.locator('#btn-submit-review').click()
                ed.wait_for_timeout(900)
                if ed.evaluate(DLG).get('open'):
                    ed.locator('#atlas-dlg-ok').click()
                ed.wait_for_timeout(2000)
                mg.reload(wait_until='networkidle')
                mg.wait_for_timeout(1800)
                ap = mg.locator('button', has_text='通過').first
                ap.click()
                mg.wait_for_timeout(800)
                if mg.evaluate(DLG).get('open'):
                    mg.locator('#atlas-dlg-ok').click()
                mg.wait_for_timeout(2000)
                E.shot(mg, 'M3_3_manager_通過')
                rep['3_通過後DB_review'] = sel_hist(mid)
                rep['3_通過後DB_stage_approved'] = [list(r) for r in E.qdb(
                    'SELECT model_id, eolr, stage_id FROM model_ie_stage_approved '
                    'WHERE model_id=?', (mid,))]
                # ★根因探針:`approve_review()` 只有在 `model_stage_id` 有值、
                #   ★且 `ob_articles` 查得到 model_id 的時候才走【Model 路】(才會設通過版)
                rep['3_根因_ob_articles'] = [list(r) for r in E.qdb(
                    'SELECT header_id, art, model_id FROM ob_articles ORDER BY id')]
                rep['3_根因_model_ie_stage'] = [list(r) for r in E.qdb(
                    'SELECT id, model_id, stage_name FROM model_ie_stage ORDER BY id')]
                for eolr in (60, 120):
                    ed.goto('%s/ie-edit?model_id=%s&eolr=%d&segment=cutting'
                            % (E.BASE, mid, eolr), wait_until='networkidle')
                    ed.wait_for_timeout(1800)
                    o = ed.evaluate(READ_OPTS)
                    rep['3_下拉_EOLR%d' % eolr] = o
                    rep['3_綠字幾個_EOLR%d' % eolr] = len(
                        [x for x in o.get('opts', []) if x['approvedAttr'] == '1'])
                    E.shot(ed, 'M3_3b_editor_下拉_EOLR%d' % eolr)

                # ══ 條 4 · manager 可設鎖定版 / manager 不能編 IE ══════
                mg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
                        wait_until='networkidle')
                mg.wait_for_timeout(1800)
                rep['4_manager在ie-edit的下拉'] = mg.evaluate(READ_OPTS)
                rep['4_manager在ie-edit可改節點'] = mg.evaluate(EDITABLE)
                E.shot(mg, 'M3_4_manager_開ie-edit')
                dbb = actuals(mid)
                st, r = E.api_as('manager', 'POST', '/api/model/%s/ie_rows' % mid,
                                 {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機'})
                rep['4_manager直呼新增列'] = [st, str(r)[:200]]
                rows = E.qdb('SELECT p.id FROM model_ie_process p WHERE p.model_id=? LIMIT 1',
                             (mid,))
                rid0 = rows[0][0] if rows else None
                st, r = E.api_as('manager', 'PUT', '/api/model/%s/ie_row' % mid,
                                 {'row_id': rid0, 'actual_operators': 999})
                rep['4_manager直呼改實際人數'] = [st, str(r)[:200]]
                rep['4_DB有沒有被改'] = (actuals(mid) != dbb)
                mg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                mg.wait_for_timeout(1800)
                # ★★鎖定入口在【右鍵選單】(`ctx-lock`,manager 專屬)——
                #   ★上一次只掃常駐按鈕命中 0,★那是量法的盲點,不是缺陷。
                mg.locator('tr[data-model="%s"] td.mk' % mid).first.click(button='right')
                mg.wait_for_timeout(700)
                rep['4_manager右鍵選單'] = mg.evaluate(
                    "() => Array.from(document.querySelectorAll('[id^=ctx-]'))"
                    ".filter(e=>e.offsetParent!==null)"
                    ".map(e=>({id:e.id, text:(e.innerText||'').trim()}))")
                rep['4_manager看得到的鎖定入口'] = [
                    x for x in rep['4_manager右鍵選單'] if x['id'] in ('ctx-lock', 'ctx-unlock')]
                E.shot(mg, 'M3_4c_manager_右鍵選單_鎖定')
                st, r = E.api_as('manager', 'POST', '/api/model/%s/lock' % mid, {'eolr': 120})
                rep['4_manager設鎖定版API'] = [st, str(r)[:250]]
                st, r = E.api_as('manager', 'GET', '/api/model/%s/lock' % mid)
                rep['4_設完再查鎖定版'] = [st, str(r)[:250]]
                E.shot(mg, 'M3_4b_manager_鎖定版')

                # ══ 條 5 · 審核記錄四欄(只記通過的版本) ═════════════════
                mg.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
                mg.wait_for_timeout(1800)
                rep['5_歷史表頭'] = mg.evaluate(
                    "() => Array.from(document.querySelectorAll('table.hist thead th'))"
                    ".map(t=>(t.innerText||'').trim())")
                rep['5_歷史列'] = mg.evaluate(
                    "() => Array.from(document.querySelectorAll('table.hist tbody tr'))"
                    ".map(tr=>Array.from(tr.children).map(td=>(td.innerText||'').trim()))")
                st, h = E.api_as('manager', 'GET', '/api/ie/review/history')
                rep['5_history_API'] = [st, [
                    {k: v for k, v in x.items()
                     if k in ('id', 'status', 'stage_name', 'stage_id', 'reviewed_by',
                              'reviewed_at', 'submitted_by', 'submitted_at', 'reject_reason')}
                    for x in ((h or {}).get('reviews') or [])]]
                E.shot(mg, 'M3_5_審核記錄')

                # ══ 條 6 · IE 總表出現數字 ═════════════════════════════
                ed.goto(E.BASE + '/ie-list', wait_until='networkidle')
                ed.wait_for_timeout(1800)
                rep['6_總表三欄'] = ed.evaluate(
                    "() => Array.from(document.querySelectorAll('tbody tr'))"
                    ".filter(tr=>tr.dataset.model).map(tr=>({model:tr.dataset.model,"
                    "eolr:tr.dataset.eolr,mp:Array.from(tr.children)"
                    ".filter(td=>td.className.split(' ').includes('mp'))"
                    ".map(td=>(td.innerText||'').trim())}))")
                E.shot(ed, 'M3_6_總表_通過後')
                # ══ ★五條逐條判定(★腳本自己算,★不是事後看 JSON 用眼睛判) ══
                v = {}
                v['條1 送審完全不擋(只提示不阻止)'] = (
                    rep['1_送審鈕可見'] is True
                    and rep['1_送審時彈出'].get('open') is True
                    and rep['1_送審時彈出'].get('err') == ''
                    and rep['1_送審有沒有成功'] is True)
                v['條2 駁回原因必填(不填按不下去)'] = (
                    rep['2_空白按下去之後'].get('open') is True
                    and rep['2_空白按下去之後'].get('err') == '請輸入內容'
                    and rep['2_空白按下去_DB有沒有變'] is False
                    and 400 <= rep['2c_直呼API空原因'][0] < 500
                    and rep['2c_直呼後DB有沒有變'] is False)
                v['條2b editor 看得到駁回原文'] = (rep['2b_editor畫面有沒有原文'] is True)
                v['條3 通過→綠字,60 一個 120 一個'] = (
                    rep['3_綠字幾個_EOLR60'] == 1 and rep['3_綠字幾個_EOLR120'] == 1)
                v['條4 manager 不能編 IE(三個數字全 0)'] = (
                    rep['4_manager在ie-edit的下拉']['visible'] is False
                    and rep['4_manager在ie-edit可改節點']['count'] == 0
                    and rep['4_manager直呼新增列'][0] in (403, 405, 409)
                    and rep['4_manager直呼改實際人數'][0] in (403, 405, 409)
                    and rep['4_DB有沒有被改'] is False)
                v['條4b manager 可設鎖定版'] = (
                    len(rep['4_manager看得到的鎖定入口']) > 0
                    and rep['4_manager設鎖定版API'][0] == 200
                    and 'locked' in str(rep['4_設完再查鎖定版'][1]))
                _h = rep['5_歷史表頭']
                v['條5 審核記錄四欄 + 只記通過的版本'] = (
                    all(x in _h for x in ('時間', '誰', '動作', '版本'))
                    and all('已駁回' not in r and '待審' not in r for r in rep['5_歷史列'])
                    and len(rep['5_歷史列']) > 0)
                v['條6 IE 總表出現數字'] = any(
                    x['model'] == str(mid) and x['mp'][0] not in ('', '—')
                    for x in rep['6_總表三欄'])
                rep['★★逐條判定'] = v
                rep['★★不合的條'] = [k for k, ok in v.items() if not ok]
            except Exception as ex:
                # ★中途炸掉也要把【已經量到的】留下來 —— 量到一半的實得也是實得
                rep['★中斷在哪'] = '%s: %s' % (type(ex).__name__, str(ex)[:400])
                dump()
                raise
            finally:
                br.close()
    finally:
        E.stop_server(srv)
    dump()
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print('落檔:%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
