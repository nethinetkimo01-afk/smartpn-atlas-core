# -*- coding: utf-8 -*-
r"""★S14 · K8(角色 editor / s7ed)· ★第六段(★這個角色的最後一段)——
★E-16 送審 / ★E-17 ★看得到駁回原因【★原文】/ ★E-18 ★不該看到:manager 的審核鈕、反審核。

★★E-17 的判準是【★manager 打進去的那幾個字,★editor 端逐字元相同】,
  ★★不是「有一條駁回橫幅」:★橫幅寫「已被駁回」四個字也會讓「有橫幅」這條判準變綠,
  ★而員工要的是【★要我改什麼】—— `ie_model_edit.html` L522 逐字:
  「只看到『被駁回』三個字,員工不知道要改什麼」。
★★而且要有【★駁回之前的基準】(D4):★駁回之前那條橫幅★必須是看不到的 ——
  ★不先量它的話,「駁回後看得到」連【它本來就一直在那裡】都分不出來。

★★E-18 的三層(D2):①畫面 `#main` 看不到 + ★三種鈕【看得見的節點數 = 0】;
  ②API `approve` / `reject` / `unapprove` 直呼 ⇒ ★403;
  ③★資料層 ★擋下之後回頭查:★那一筆的 `status` ★一個字都沒變。
  ★★對照組(★這一半常被漏掉):★同一輪要驗【manager 沒被擋】——
    ★否則「三支都 403」也會過,★而那代表審核功能壞了,不是權限對了。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el
from s14_k9 import _reviews


def act27(br, rec):
    r"""★角色 editor(s7ed)· ★第六段:E-16 / E-17 / E-18。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)
    MID = int(mid)
    SEG, ZONE = 'cutting', '裁斷機'
    # ★★原因字串刻意【長、且帶標點與數字】:★短字串(例如「不行」)就算前端截斷了
    #   ★也看不出來 —— ★逐字元相同這條判準要有東西可以量。
    REASON = '第 2 列的標準刀數 250 與圖面不符,請對照裁斷圖重填;另外寬放率要用 10%,不是 12%'

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')

    def open_edit(p):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def vis(p, sel):
        """★看得到 = `offsetParent !== null`(★C-323:❌ 的定義是【看不到】)。"""
        return p.evaluate(
            "s => {const e = document.querySelector(s);"
            " return !!(e && e.offsetParent !== null);}", sel)

    def txt(p, sel):
        return p.evaluate(
            "s => {const e = document.querySelector(s);"
            " return e ? (e.innerText || '').trim() : null;}", sel)

    def type_row(p, nm, cph):
        z = S3.read_zone(p, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        sq = nr[-1]['seq'] if nr else None
        S3.type_cell(p, ZONE, sq, 'lay', 4)
        S3.type_cell(p, ZONE, sq, 'qty', 2)
        S3.type_cell(p, ZONE, sq, 'cph', cph)
        S3.type_cell(p, ZONE, sq, 'il', 1)
        S3.type_cell(p, ZONE, sq, 'ap', 10)
        S3.type_cell(p, ZONE, sq, 'pn', nm)
        R._save(p)
        p.wait_for_timeout(1000)
        p.reload(wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def n_review():
        return E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]

    def submit():
        st = None
        try:
            with pe.expect_response(lambda r: '/review/submit' in r.url,
                                    timeout=20000) as ri:
                pe.locator('#btn-submit-review').first.click()
                try:
                    pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                    pe.locator('#atlas-dlg-ok').first.click()
                except Exception:
                    pass
            st = ri.value.status
        except Exception as ex:
            st = 'ERR:' + str(ex)[:120]
        pe.wait_for_timeout(1500)
        rid = E.qdb("SELECT id FROM ie_review WHERE status='pending' "
                    'ORDER BY id DESC LIMIT 1')
        return st, (rid[0][0] if rid else None)

    # ══ 前置 ★真打兩道(★D4:★沒有內容的表送審,「送出去的是哪一版」量不到)═══════
    open_edit(pe)
    type_row(pe, 'K8G甲', 300)
    type_row(pe, 'K8G乙', 250)
    N_ROWS = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (MID,))[0][0]
    STAGE = pe.evaluate("() => {const s = document.getElementById('stage-sel');"
                        " return s ? s.value : null;}")

    # ══ E-16 ★送審 ═══════════════════════════════════════════════════════════
    sub_ed = vis(pe, '#btn-submit-review')
    wd_before = vis(pe, '#btn-withdraw-review')
    pend_before = vis(pe, '#pendingbar')
    rej_before = vis(pe, '#rejectbar')          # ★★D4 基準:駁回橫幅【現在看不到】
    _shot_el(pe, 'div.top', 'S14_K8-6a_editor送審前_送審鈕看得到')
    open_edit(pm)
    sub_mgr = vis(pm, '#btn-submit-review')     # ★★對照組(閘 3:manager ❌)
    _shot_el(pm, 'div.top', 'S14_K8-6b_對照組_manager同一頁沒有送審鈕')

    R0 = n_review()                             # ★★D4 基準
    st_sub, rid1 = submit()
    R1 = n_review()
    sub_after = vis(pe, '#btn-submit-review')
    wd_after = vis(pe, '#btn-withdraw-review')
    pend_after = vis(pe, '#pendingbar')
    pend_txt = txt(pe, '#pendingbar')
    _shot_el(pe, 'div.top', 'S14_K8-6c_editor送審後_兩顆鈕互換_待審橫幅出現')
    db_sub = E.qdb('SELECT status, COALESCE(submitted_by,\'\'), '
                   'COALESCE(model_stage_id,-1) FROM ie_review WHERE id=?', (rid1,))
    ok_e16 = bool(sub_ed and not sub_mgr and not wd_before and not pend_before
                  and st_sub == 200 and R1 == R0 + 1
                  and not sub_after and wd_after and pend_after
                  and db_sub and db_sub[0][0] == 'pending'
                  # ★C-1065:`8-4-7b` ⑤ —— 綁回種子,不再寫死帳號字面
                  and db_sub[0][1] == E.USERS['editor']
                  and str(db_sub[0][2]) == str(STAGE))

    # ══ E-17 ★看得到駁回原因【原文】═════════════════════════════════════════
    _reviews(pm)
    st_rej = None
    try:
        pm.locator('#panel-queue .qcard button:has-text("駁回")').first.click()
        pm.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
        pm.locator('#atlas-dlg-input').first.click()
        pm.keyboard.type(REASON, delay=6)       # ★逐字元真打(★不用 fill)
        _shot_el(pm, '#atlas-dlg', 'S14_K8-6d_manager逐字打的駁回原因')
        with pm.expect_response(lambda r: '/reject' in r.url, timeout=20000) as ri:
            pm.locator('#atlas-dlg-ok').first.click()
        st_rej = ri.value.status
    except Exception as ex:
        st_rej = 'ERR:' + str(ex)[:120]
    pm.wait_for_timeout(1500)
    db_rej = E.qdb('SELECT status, COALESCE(reject_reason,\'\') '
                   'FROM ie_review WHERE id=?', (rid1,))
    db_reason_same = bool(db_rej) and db_rej[0][1] == REASON

    open_edit(pe)                               # ★editor 重新進頁(★真畫面)
    rej_after = vis(pe, '#rejectbar')
    bar_txt = txt(pe, '#rejectbar') or ''
    # ★★判準:★manager 打進去的那幾個字,★editor 端★逐字元相同(★不是「有橫幅」)
    reason_shown = (REASON in bar_txt)
    _shot_el(pe, '#rejectbar', 'S14_K8-6e_editor端看到的駁回原因原文')
    ok_e17 = bool(st_rej == 200 and db_rej and db_rej[0][0] == 'rejected'
                  and db_reason_same
                  and not rej_before and rej_after and reason_shown)

    # ══ E-18 ★不該看到:manager 的審核鈕、反審核(★三層 + 對照組)════════════════
    #   ★先再送一次審 ⇒ ★有一筆【真的可以審】的 pending:
    #     ★拿一筆已經 rejected 的去打 approve,★後端本來就會擋(狀態不對)——
    #     ★那樣量到的 403 分不出是【角色被擋】還是【狀態不對】。
    st_sub2, rid2 = submit()

    def n_btn(p, kw):
        return p.evaluate(
            """(kw) => Array.from(document.querySelectorAll('button'))
                 .filter(b => b.offsetParent !== null
                           && (b.innerText || '').indexOf(kw) >= 0).length""", kw)

    pe.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
    pe.wait_for_timeout(1200)
    ed_main = vis(pe, '#main')
    ed_denied = vis(pe, '#denied')
    ed_btn = {k: n_btn(pe, k) for k in ('確認通過', '駁回', '反審核')}
    _shot_el(pe, 'body', 'S14_K8-6f_editor打開審核頁_看到的是拒絕進入')
    _reviews(pm)
    mgr_main = vis(pm, '#main')
    mgr_btn = {k: n_btn(pm, k) for k in ('確認通過', '駁回')}
    _shot_el(pm, '#panel-queue', 'S14_K8-6g_對照組_manager的待審佇列有那兩顆鈕')

    st_before = E.qdb('SELECT status FROM ie_review WHERE id=?', (rid2,))[0][0]
    ed_ap = E.api_as('editor', 'POST', '/api/ie/review/%s/approve' % rid2)[0]
    ed_rj = E.api_as('editor', 'POST', '/api/ie/review/%s/reject' % rid2,
                     {'reason': 'editor 不該做得到這件事'})[0]
    ed_un = E.api_as('editor', 'POST', '/api/ie/review/%s/unapprove' % rid2)[0]
    st_after = E.qdb('SELECT status, COALESCE(reject_reason,\'\') '
                     'FROM ie_review WHERE id=?', (rid2,))[0]
    db_untouched = (st_after[0] == st_before and st_after[1] == '')
    # ★★對照組:★同一支端點,★manager ★不被擋(★否則「三支都 403」代表功能壞了)
    mg_ap = E.api_as('manager', 'POST', '/api/ie/review/%s/approve' % rid2)[0]
    st_ap = E.qdb('SELECT status FROM ie_review WHERE id=?', (rid2,))[0][0]
    mg_un = E.api_as('manager', 'POST', '/api/ie/review/%s/unapprove' % rid2)[0]
    n_unappr = E.qdb("SELECT COUNT(*) FROM ie_review WHERE status='unapproved'")[0][0]
    ok_e18 = bool(not ed_main and ed_denied
                  and sum(ed_btn.values()) == 0
                  and mgr_main and mgr_btn['確認通過'] >= 1 and mgr_btn['駁回'] >= 1
                  and ed_ap == 403 and ed_rj == 403 and ed_un == 403
                  and db_untouched
                  and mg_ap == 200 and st_ap == 'approved' and mg_un == 200
                  and n_unappr >= 1)

    cm.close()
    ce.close()

    rec.add('角色editor', 'E-16', '過' if ok_e16 else '不過',
            '★K8 逐字「送審」·①看得到:editor `#btn-submit-review` %s;'
            '★★對照組(04 部閘 3:manager ❌;F-013②「❌ = 畫面上看不到」)⇒ manager 同一頁 %s;'
            '②按得動:真按 → `POST /review/submit` HTTP %s;'
            '★★兩顆鈕【互換】(03 部 C1):送審前 送審鈕 %s／撤回鈕 %s、'
            '送審後 送審鈕 %s／撤回鈕 %s;待審橫幅 %s → %s、原文「%s」;'
            '③資料層:`ie_review` %d → %d(★D4 基準 %d)、status=%s、submitted_by=%s、'
            '★★`model_stage_id`=%s(★要與下拉框停著的那一版 %s 相同 —— C-643:'
            '★不帶 stage_id 的話後端退回「有效版本」,★審核記錄會指到【另一版】而畫面看不出來);'
            '★這一版有 %d 列工序(★D4:空表送審的話「送的是哪一版」量不到)'
            % (sub_ed, sub_mgr, st_sub, sub_ed, wd_before, sub_after, wd_after,
               pend_before, pend_after, pend_txt, R0, R1, R0,
               db_sub and db_sub[0][0], db_sub and db_sub[0][1],
               db_sub and db_sub[0][2], STAGE, N_ROWS))

    rec.add('角色editor', 'E-17', '過' if ok_e17 else '不過',
            '★K8 逐字「★看得到駁回原因【★原文】」·★★判準是【manager 打進去的那幾個字,'
            'editor 端★逐字元相同】,★★不是「有一條駁回橫幅」——'
            '橫幅只寫「已被駁回」也會讓「有橫幅」變綠,★而員工要的是【要我改什麼】'
            '(`ie_model_edit.html` L522 逐字:「只看到『被駁回』三個字,員工不知道要改什麼」);'
            '★★D4 基準:★駁回【之前】editor 端 `#rejectbar` 看得到 = %s(要 False ——'
            '★不先量的話,「駁回後看得到」連【它本來就一直在那裡】都分不出來);'
            '②manager 真按駁回 → ★逐字元真打 %d 個字 → 確定 ⇒ HTTP %s;'
            '③資料層 `ie_review.reject_reason` 與我打的字★逐字元相同 %s、status=%s;'
            '①editor 重進編輯頁 ⇒ `#rejectbar` 看得到 %s、'
            '★★橫幅原文★包含那 %d 個字 %s;★橫幅實得「%s」'
            % (rej_before, len(REASON), st_rej, db_reason_same,
               db_rej and db_rej[0][0], rej_after, len(REASON), reason_shown,
               bar_txt[:160]))

    rec.add('角色editor', 'E-18', '過' if ok_e18 else '不過',
            '★K8 逐字「★他【不該看到】的:manager 的審核鈕、反審核」·★D2 三層 + 對照組;'
            '★★先再送一次審拿到一筆【真的可以審】的 pending(id=%s,HTTP %s)——'
            '★拿已經 rejected 的那一筆去打 approve,★後端本來就會擋(狀態不對)'
            '⇒ ★那樣量到的 403 分不出是【角色被擋】還是【狀態不對】;'
            '★①畫面層:editor 打開 `/ie/reviews` ⇒ `#main` 看得到 %s(要 False)、'
            '`#denied` %s(要 True)、★【看得見的】鈕 確認通過 %d／駁回 %d／反審核 %d(都要 0);'
            '★★對照組:manager 同一頁 `#main` %s、確認通過 %d 顆／駁回 %d 顆(要 ≥1);'
            '★②API 層:editor 直呼 approve→**%s** / reject→**%s** / unapprove→**%s**(都要 403);'
            '★③資料層(★只驗回應碼不算):那一筆 status %s → %s、reject_reason 仍是空的 ⇒ 沒被改 %s;'
            '★★對照組(★同一支端點,manager 不被擋 —— 否則「三支都 403」代表審核功能壞了):'
            'manager approve → %s、DB status=%s;manager unapprove → %s、'
            '`ie_review` 的 unapproved 列 %d 筆'
            % (rid2, st_sub2, ed_main, ed_denied, ed_btn['確認通過'], ed_btn['駁回'],
               ed_btn['反審核'], mgr_main, mgr_btn['確認通過'], mgr_btn['駁回'],
               ed_ap, ed_rj, ed_un, st_before, st_after[0], db_untouched,
               mg_ap, st_ap, mg_un, n_unappr))

    out = ['```']
    out.append('★★K8 = 角色 editor(s7ed)· ★第六段(★這個角色的最後一段)')
    out.append('')
    out.append('★E-16 送審 = %s' % ('過' if ok_e16 else '★不過'))
    out.append('   ①editor 送審鈕 %s;★★對照組 manager 同一頁 %s(要 False)' % (sub_ed, sub_mgr))
    out.append('   ②真按 ⇒ HTTP %s;★★兩顆鈕互換(03 部 C1):'
               '送審鈕 %s → %s、撤回鈕 %s → %s;待審橫幅 %s → %s'
               % (st_sub, sub_ed, sub_after, wd_before, wd_after,
                  pend_before, pend_after))
    out.append('   ③`ie_review` %d → %d;status=%s、submitted_by=%s' %
               (R0, R1, db_sub and db_sub[0][0], db_sub and db_sub[0][1]))
    out.append('      ★★`model_stage_id`=%s = 下拉框停著的那一版 %s(★C-643:不帶 stage_id '
               '⇒ 記到【另一版】而畫面看不出來)' % (db_sub and db_sub[0][2], STAGE))
    out.append('')
    out.append('★E-17 ★看得到駁回原因【原文】= %s' % ('過' if ok_e17 else '★不過'))
    out.append('   ★★判準是【逐字元相同】,★不是「有一條橫幅」—— 橫幅寫「已被駁回」'
               '也會讓「有橫幅」變綠,而員工要的是【要我改什麼】')
    out.append('   ★★D4 基準:駁回【之前】`#rejectbar` 看得到 = %s(要 False)' % rej_before)
    out.append('   ②manager 真按駁回 → ★逐字元真打 %d 個字 → HTTP %s' % (len(REASON), st_rej))
    out.append('   ③DB `reject_reason` 與我打的字逐字元相同 %s' % db_reason_same)
    out.append('   ①editor 重進編輯頁 ⇒ 橫幅看得到 %s、★橫幅原文包含那 %d 個字 %s'
               % (rej_after, len(REASON), reason_shown))
    out.append('      ★實得原文:%s' % (bar_txt[:200]))
    out.append('')
    out.append('★E-18 ★不該看到 manager 的審核鈕／反審核 = %s' % ('過' if ok_e18 else '★不過'))
    out.append('   ★★先再送一次審拿一筆【真的可以審】的 pending —— 拿已 rejected 的去打,'
               '後端本來就會擋(狀態不對)⇒ 量到的 403 分不出是角色還是狀態')
    out.append('   ★①editor 的 `/ie/reviews`:`#main` %s(要 False)、`#denied` %s(要 True)、'
               '★看得見的鈕 確認通過 %d／駁回 %d／反審核 %d(都要 0)'
               % (ed_main, ed_denied, ed_btn['確認通過'], ed_btn['駁回'], ed_btn['反審核']))
    out.append('      ★★對照組:manager 同一頁 `#main` %s、確認通過 %d 顆／駁回 %d 顆'
               % (mgr_main, mgr_btn['確認通過'], mgr_btn['駁回']))
    out.append('   ★②API:editor approve→%s / reject→%s / unapprove→%s(都要 403)'
               % (ed_ap, ed_rj, ed_un))
    out.append('   ★③資料層:那一筆 status %s → %s、reject_reason 仍空 ⇒ 沒被改 %s'
               % (st_before, st_after[0], db_untouched))
    out.append('      ★★對照組(同一支端點 manager 不被擋):approve→%s(DB %s)、'
               'unapprove→%s、unapproved 列 %d 筆' % (mg_ap, st_ap, mg_un, n_unappr))
    out.append('```')
    R.write_result('★角色 editor 六 · K8 第六段(送審／駁回原因原文／不該看到審核鈕與反審核)',
                   out)
    return 0 if (ok_e16 and ok_e17 and ok_e18) else 1
