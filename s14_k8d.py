# -*- coding: utf-8 -*-
r"""★S14 · K8(角色 editor / s7ed)· ★第四段 —— E-11 分區匯入。

★★這一段★一半的工是【先把來源做出來】,★不是量:
  ★`run_act1` 的第一幕「1-清場」會把 GD-M2／GD-M3 的 IE 列★清成 0
  ⇒ ★不先做來源的話,匯入的挑選清單★是空的
  ⇒ ★★那時候量到的「匯入不進來」★證明不了任何事(★與 D4「基準不為 0」、
     D6「量測工具自己壞掉」同一型:★綠或紅都不是被測物的錯)。
★做法★全部走真畫面(★不種資料):manager ★真右鍵把 GD-M2 分派給 editor →
  editor 進 GD-M2 的【★同一個分區】真打幾道 → 存檔 → ★記下 M(★D4 基準,要 > 0)。
★★裁定 4 ★已作廢(Jim 2026-08-18:★匯入不會有多筆來源)⇒ ★★不驗「多來源」那一段。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el


def act24(br, rec):
    r"""★角色 editor(s7ed)· ★第四段:E-11 分區匯入。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, mid2, _m3 = A1.run_act1(br)
    MID, SRC = int(mid), int(mid2)
    SEG, ZONE = 'stitching', '針車主流'

    cm = br.new_context(viewport={'width': 1680, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')

    def open_edit(p, m):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, m, SEG),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def newseq(p):
        z = S3.read_zone(p, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def n_rows(m):
        return E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                     (m,))[0][0]

    def type_rows(p, m, items):
        open_edit(p, m)
        for nt, nm in items:
            sq = newseq(p)
            S3.type_cell(p, ZONE, sq, 'pn', nm)
            S3.type_cell(p, ZONE, sq, 'nt', nt)
            S3.type_cell(p, ZONE, sq, 'ap', 10)
            R._save(p)
            p.reload(wait_until='networkidle')
            p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    # ══ 前置① ★把【來源】做出來(★真畫面;★不計分,★但沒有它整段不成立)══════════
    asg_err = ''
    try:
        pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
        pm.wait_for_selector('tr.mrow', timeout=15000)
        A1.row_of_model(pm, 'GD-M2').first.click(button='right')
        pm.wait_for_selector('#ctx', state='visible', timeout=5000)
        pm.locator('#ctx-assign').click()
        pm.wait_for_timeout(400)
        A1.dlg_prompt(pm, E.USERS['editor'])
        pm.wait_for_timeout(1500)
    except Exception as ex:
        asg_err = str(ex)[:150]
    type_rows(pe, SRC, ((30, 'K8源甲'), (45, 'K8源乙'), (60, 'K8源丙')))
    M = n_rows(SRC)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-11a_來源Model的同分區三道')

    # ══ 前置② ★目標這一邊先有一道(★讓 N 不是 0,★看得出 N → N+M)═══════════════
    type_rows(pe, MID, ((90, 'K8標的甲'),))
    N0 = n_rows(MID)

    # ══ E-11 ★① 看得到:匯入鈕 + ★對照組 ═════════════════════════════════════
    n_imp_ed = pe.evaluate(
        "() => Array.from(document.querySelectorAll('button.btn-import'))"
        " .filter(x => x.offsetParent !== null).length")
    open_edit(pm, MID)
    n_imp_mgr = pm.evaluate(
        "() => Array.from(document.querySelectorAll('button.btn-import'))"
        " .filter(x => x.offsetParent !== null).length")
    _shot_el(pm, 'table.zt[data-zone="%s"] tr.zone-h' % ZONE,
             'S14_E-11b_對照組_manager那一頁沒有匯入鈕')
    open_edit(pe, MID)
    _shot_el(pe, 'table.zt[data-zone="%s"] tr.zone-h' % ZONE,
             'S14_E-11c_editor那一頁看得到匯入鈕')

    # ══ E-11 ★② 按得動 + ★③ 該擋的 ═══════════════════════════════════════════
    pe.locator('table.zt[data-zone="%s"] button.btn-import' % ZONE).first.click()
    pe.wait_for_selector('#imp-ok', state='visible', timeout=10000)
    # ── ★★③ 沒選來源就按確定 ⇒ 對話框★不關 + `#imp-err`(L1905 逐字:
    #      「關掉等於把他打的字丟掉」)
    pe.locator('#imp-ok').first.click()
    pe.wait_for_timeout(500)
    blocked = pe.evaluate(
        """() => {const d = document.getElementById('imp-ok');
          const e = document.getElementById('imp-err');
          return {still_open: !!(d && d.offsetParent !== null),
                  err_txt: e ? (e.innerText||'').trim() : null,
                  err_shown: !!(e && e.offsetParent !== null)};}""")
    n_after_block = n_rows(MID)
    _shot_el(pe, '#imp-pick' if pe.locator('#imp-pick').count() else '#imp-ok',
             'S14_E-11d_沒選來源按確定被擋下')
    # ── ★真打查詢 → 真按【尋找】→ ★真點來源那一列 ────────────────────────────
    pe.locator('#imp-q').first.click()
    pe.keyboard.type('GD', delay=15)
    pe.locator('#imp-find').first.click()
    try:
        pe.wait_for_selector('#imp-tbl tbody tr', timeout=10000)
    except Exception:
        pass
    srcs = pe.evaluate(
        """() => Array.from(document.querySelectorAll('#imp-tbl tbody tr[data-imp-src]'))
             .map(t => ({id: +t.getAttribute('data-imp-src'),
                         n: t.getAttribute('data-imp-n'),
                         shoe: (t.querySelector('.imp-shoe')||{}).innerText,
                         model: (t.querySelector('.imp-model')||{}).innerText,
                         art: (t.querySelector('.imp-art')||{}).innerText}))""")
    _shot_el(pe, '#imp-list', 'S14_E-11e_匯入來源清單')
    st_imp = {}
    try:
        pe.locator('#imp-tbl tr[data-imp-src="%s"]' % SRC).first.click()
        with pe.expect_response(lambda r: '/ie_import_zone' in r.url, timeout=25000) as ri:
            pe.locator('#imp-ok').first.click()
        st_imp = {'status': ri.value.status, 'body': ri.value.text()[:160]}
    except Exception as ex:
        st_imp = {'status': None, 'body': str(ex)[:160]}
    pe.wait_for_timeout(1800)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    N1 = n_rows(MID)
    scr_pn = pe.evaluate(
        "z => Array.from(document.querySelectorAll('table.zt[data-zone=\"'+z+'\"]"
        " tbody :is(input,select).pn')).map(x => x.value).filter(v => v)", ZONE)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-11f_匯入之後標的多了三道')
    cm.close()
    ce.close()

    src_hit = [x for x in (srcs or []) if x['id'] == SRC]
    ok_e11 = (not asg_err and M > 0 and N0 > 0
              and n_imp_ed >= 1 and n_imp_mgr == 0
              and blocked['still_open'] and blocked['err_shown'] and blocked['err_txt']
              and n_after_block == N0
              and bool(src_hit) and st_imp.get('status') == 200 and N1 == N0 + M
              and all(n in scr_pn for n in ('K8源甲', 'K8源乙', 'K8源丙')))
    rec.add('角色editor', 'E-11', '過' if ok_e11 else ('不過' if M > 0 else '未取得證據'),
            '★K8 逐字「分區匯入」·★★前置(★這一半沒做的話整段證明不了任何事):'
            '第一幕「1-清場」把 GD-M2 的 IE 列清成 0 ⇒ ★先用真畫面把來源做出來 ——'
            'manager 真右鍵 `ctx-assign` 把 GD-M2 分派給 editor(例外:%s)→'
            ' editor 在【同一個分區】真打三道 ⇒ ★★來源列數 M = %d(★D4:必須 > 0);'
            '★標的先有 N = %d 列(★不是 0 ⇒ 看得出 N → N+M);'
            '★① 看得到:editor 端匯入鈕 %d 個(要 ≥1);'
            '★★對照組(`ie_model_edit.html` L1241 逐字:★鎖定/待審/唯讀/未分派 → ★不畫;'
            'C-323「★❌ 的定義是【看不到】,不是點了被擋」)⇒ manager 同一頁 %d 個(要 0);'
            '★★③ 該擋的:★沒選來源就按確定 ⇒ 對話框★還在 %s、錯誤字「%s」顯示 %s、'
            '標的列數仍是 %d;'
            '★② 按得動:真打「GD」→ 真按【尋找】⇒ 來源清單 %s ⇒ 命中目標來源 %s;'
            '真點那一列 → 確定 ⇒ HTTP %s;'
            '★③ 落地:`model_ie_process` %d → %d(要 %d);畫面工序名 %s;'
            '★★裁定 4 ★已作廢(匯入不會有多筆來源)⇒ ★本段★不驗「多來源」'
            % (asg_err or '無', M, N0, n_imp_ed, n_imp_mgr,
               blocked['still_open'], blocked['err_txt'], blocked['err_shown'],
               n_after_block, srcs, bool(src_hit), st_imp.get('status'),
               N0, N1, N0 + M, scr_pn))

    out = ['```']
    out.append('★★K8 = 角色 editor(s7ed)· ★第四段(E-11 分區匯入)')
    out.append('')
    out.append('★★前置(★這一半沒做的話整段證明不了任何事):')
    out.append('   ★第一幕「1-清場」把 GD-M2 的 IE 列清成 0 ⇒ 匯入清單會是空的')
    out.append('   ⇒ ★先用真畫面把來源做出來:manager 真右鍵 `ctx-assign` 分派 GD-M2 給 editor'
               '(例外:%s)→ editor 在同一分區真打三道' % (asg_err or '無'))
    out.append('   ★★來源列數 M = %d(D4 要 > 0);標的先有 N = %d 列(不是 0)' % (M, N0))
    out.append('')
    out.append('★E-11 分區匯入 = %s' % ('過' if ok_e11 else '★不過'))
    out.append('   ★① editor 端匯入鈕 %d 個(要 ≥1);★★對照組 manager 同一頁 %d 個(要 0)'
               % (n_imp_ed, n_imp_mgr))
    out.append('      (L1241 逐字:鎖定/待審/唯讀/未分派 → 不畫;C-323「❌ 的定義是看不到」)')
    out.append('   ★★③ 沒選來源按確定 ⇒ 對話框還在 %s、錯誤字「%s」、標的列數仍是 %d'
               % (blocked['still_open'], blocked['err_txt'], n_after_block))
    out.append('   ★② 真打「GD」→ 真按【尋找】⇒ 來源清單 %s' % (srcs,))
    out.append('      真點目標來源(model_id=%s)→ 確定 ⇒ HTTP %s'
               % (SRC, st_imp.get('status')))
    out.append('   ★③ `model_ie_process` %d → %d(要 %d);畫面工序名 %s'
               % (N0, N1, N0 + M, scr_pn))
    out.append('   ★★裁定 4 已作廢(匯入不會有多筆來源)⇒ 本段不驗「多來源」')
    out.append('```')
    R.write_result('★角色 editor 四 · K8 第四段(分區匯入)', out)
    return 0 if ok_e11 else 1
