# -*- coding: utf-8 -*-
r"""★S14 · K11(角色 admin / s7adm)—— ★工單逐字:「★登入 → 看得到什麼、能做什麼,★逐項記錄」。

★★這個角色與前三個★不一樣的地方(★先寫下來,★免得下一棒把它讀成「漏驗」):
  ★editor / manager / viewer ★三個角色 Jim 都逐條列了【他不該看到什麼】
  ⇒ 那三個角色的第三件事(★該擋的有沒有擋)★有明文可以量。
  ★★admin ★Jim 一條都沒列 ⇒ ★★本段★不自己發明「admin 該擋什麼」
  (★工單逐字:「不加 Jim 沒說的東西:不補防呆、不加紅向、不推情境」)。
  ⇒ ★★做法:★把他【看得到什麼／按得動什麼】★逐項量出來記下來,
    ★而【該擋的】只驗★有明文的那一條 —— ★裁定 5(★已通過的版本不能刪)。
    ★★那一條之所以能拿來驗 admin:★它擋的是【版本的狀態】,★不是角色
    ⇒ ★換成 admin 也該擋;★而這正是「admin 什麼都能做」這句話會漏掉的地方。

★★程式碼實查(★先查再量,★不用猜的):
  `_require_manager()`        L151 `role not in ('admin','manager')`     ⇒ admin ✅
  `_require_ie_editor()`      L158 `role not in ('admin','data_entry')`  ⇒ admin ✅
  `_require_model_assigned()` L215 `if u['role'] != 'data_entry': 放行`  ⇒ ★admin 不受分派限制
  ⇒ ★★預期 admin 幾乎每一支都通得過。★★那不是缺陷,★是既有設計 ——
    ★而「預期會過」正是【要真的量一次】的理由(★恆綠的三種形狀之一是「反正都會過」)。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el
from s14_k9 import _reviews


def act28(br, rec):
    r"""★角色 admin(s7adm)· K11:①看得到什麼 ②按得動什麼 ③該擋的有沒有擋。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, mid2, mid3 = A1.run_act1(br)
    MID, M3 = int(mid), int(mid3)
    SEG, ZONE = 'cutting', '裁斷機'
    M1KEY = 'GD-M1'

    def vis(p, sel):
        return p.evaluate(
            "s => {const e = document.querySelector(s);"
            " return !!(e && e.offsetParent !== null);}", sel)

    def open_edit(p, m=None):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, m or MID, SEG),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def type_row(p, nm, cph):
        z = S3.read_zone(p, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        sq = nr[-1]['seq'] if nr else None
        S3.type_cell(p, ZONE, sq, 'lay', 4)
        S3.type_cell(p, ZONE, sq, 'qty', 2)
        S3.type_cell(p, ZONE, sq, 'cph', cph)
        S3.type_cell(p, ZONE, sq, 'il', 1)
        S3.type_cell(p, ZONE, sq, 'ap', 10)
        # ★★裁斷機這一區【沒有工序名 `pn`】(★C-648 的 D6 先驗實得:表頭是
        #   部件/材料/層數/片數/標準刀數/連刀/寬放率…,`pn` 在【針車主流】才有)
        #   ⇒ ★這裡打的是【部件 `part`】。★打 `pn` 的話 `type_cell` 回
        #     「畫面上沒有這一格」★而列仍然會建起來 ⇒ ★列數 +1 是綠的、
        #     ★而「我打的那幾個字」★根本沒進去(★第一次跑實得:庫裡逐列 ['', ''])。
        S3.type_cell(p, ZONE, sq, 'part', nm)

    def n_rows(m=None):
        return E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                     (m or MID,))[0][0]

    # ══ 前置 ★editor 先真打一道(★admin 那一頁要有東西才量得到「他改得動什麼」)══
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    open_edit(pe)
    type_row(pe, 'K11editor甲', 300)
    R._save(pe)
    pe.wait_for_timeout(1200)
    N_BASE = n_rows()                                   # ★★D4 基準(要 > 0)

    # ══ ★★① 看得到什麼(★真畫面,★逐項記) ═══════════════════════════════════
    ca = br.new_context(viewport={'width': 1900, 'height': 1000})
    pa = ca.new_page()
    E.login(pa, 'admin')
    pa.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pa.wait_for_timeout(1500)
    list_btns = pa.evaluate(
        """() => Array.from(document.querySelectorAll('button, input#q'))
             .filter(e => e.offsetParent !== null)
             .map(e => e.id || (e.innerText || '').trim()).filter(Boolean)""")
    n_model = pa.evaluate("() => document.querySelectorAll('tr.mrow').length")
    n_mine = pa.evaluate(
        "() => Array.from(document.querySelectorAll('.tag-mine'))"
        " .filter(e => e.offsetParent !== null).length")
    pa.locator('tr.mrow[data-key="%s"]' % M1KEY).first.click(button='right')
    pa.wait_for_selector('#ctx', state='visible', timeout=5000)
    ctx_items = pa.evaluate(
        """() => Array.from(document.querySelectorAll('#ctx > div'))
             .filter(e => e.offsetParent !== null).map(d => d.id || d.className)""")
    _shot_el(pa, '#ctx', 'S14_K11-1a_admin在總表的右鍵選單')
    pa.keyboard.press('Escape')
    _shot_el(pa, 'body', 'S14_K11-1b_admin看到的IE總表')

    open_edit(pa)
    ed_inputs = A1.visible_writable(pa)
    BTNS = ('#btn-save', '#btn-save-as', '#stage-sel', '#btn-del-stage',
            '#btn-submit-review', '#btn-withdraw-review',
            '#btn-approve-stage', '#btn-unlock-stage')
    seen = {b: vis(pa, b) for b in BTNS}
    n_import = pa.evaluate(
        """() => Array.from(document.querySelectorAll('button'))
             .filter(b => b.offsetParent !== null
                       && (b.innerText || '').indexOf('匯入') >= 0).length""")
    _shot_el(pa, 'div.top', 'S14_K11-1c_admin在編輯頁的表頭_每一顆鈕')

    # ══ ★★② 按得動什麼(★真畫面 + ★真落地) ═════════════════════════════════
    #   ★★先量【存檔】再讓 editor 送審:★送審之後那個 Model 進【待審凍結】,
    #     ★那時候量到的「存不進去」是★凍結,★不是 admin 的權限 —— ★兩件事不能混在一起量。
    type_row(pa, 'K11admin甲', 250)
    st_save = None
    try:
        with pa.expect_response(lambda r: '/ie_rows' in r.url, timeout=25000) as rs:
            pa.locator('#btn-save').first.click()
        st_save = rs.value.status
    except Exception as ex:
        st_save = 'ERR:' + str(ex)[:120]
    pa.wait_for_timeout(1500)
    N_AFTER = n_rows()
    db_names = [r[0] for r in E.qdb(
        "SELECT COALESCE(part_name,'') FROM model_ie_process "
        'WHERE model_id=? ORDER BY id', (MID,))]
    _shot_el(pa, 'table.zt[data-zone="%s"]' % ZONE, 'S14_K11-2a_admin真打真存後表上兩道')
    # ★★判準要包含【我打的那幾個字真的進去了】——★只驗列數 +1 的話,
    #   ★「列建起來了但一格都沒填」也是綠的(★第一次跑實得就是這個形狀)。
    ok_save = (st_save == 200 and N_BASE > 0 and N_AFTER == N_BASE + 1
               and 'K11admin甲' in db_names and 'K11editor甲' in db_names)

    # ★editor 送審一筆 ⇒ ★admin 那一頁才有東西可以審(★真畫面按鈕,不直打 API)
    open_edit(pe)
    st_sub = None
    try:
        with pe.expect_response(lambda r: '/review/submit' in r.url, timeout=20000) as ri:
            pe.locator('#btn-submit-review').first.click()
            try:
                pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pe.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_sub = ri.value.status
    except Exception as ex:
        st_sub = 'ERR:' + str(ex)[:120]
    pe.wait_for_timeout(1500)
    rid = E.qdb("SELECT id FROM ie_review WHERE status='pending' ORDER BY id DESC LIMIT 1")
    RID = rid[0][0] if rid else None

    _reviews(pa)
    rev_main = vis(pa, '#main')
    rev_denied = vis(pa, '#denied')
    n_card = pa.evaluate("() => document.querySelectorAll('#panel-queue .qcard').length")
    rev_btn = pa.evaluate(
        """() => Array.from(document.querySelectorAll('#panel-queue .qcard button'))
             .filter(b => b.offsetParent !== null).map(b => (b.innerText || '').trim())""")
    _shot_el(pa, '#panel-queue', 'S14_K11-1d_admin看得到的待審佇列')
    st_ap = None
    try:
        with pa.expect_response(lambda r: '/approve' in r.url, timeout=20000) as ri:
            pa.locator('#panel-queue .qcard button:has-text("確認通過")').first.click()
            try:
                pa.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pa.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_ap = ri.value.status
    except Exception as ex:
        st_ap = 'ERR:' + str(ex)[:120]
    pa.wait_for_timeout(2000)
    db_ap = E.qdb('SELECT status FROM ie_review WHERE id=?', (RID,))
    n_appr_tbl = E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?',
                       (MID,))[0][0]
    _reviews(pa)
    pa.locator('#tab-hist').click()
    pa.wait_for_timeout(900)
    _shot_el(pa, '#panel-hist', 'S14_K11-2b_admin按完確認通過的審核明細')
    ok_approve = (st_ap == 200 and db_ap and db_ap[0][0] == 'approved' and n_appr_tbl == 1)

    # ══ ★★③ 該擋的有沒有擋 ═════════════════════════════════════════════════
    #   ★有明文的只有【裁定 5:已通過的版本不能刪】——★它擋的是【版本狀態】不是角色
    #   ⇒ ★換成 admin 也該擋。★★其餘各支★據實記【他做得到】,★不判它對錯。
    SID = E.qdb('SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id LIMIT 1',
                (MID,))[0][0]
    fp0 = A1.ie_fingerprint(MID)
    st_del, body_del = E.api_as('admin', 'DELETE',
                                '/api/model/%d/ie_stages/%d' % (MID, SID))
    stage_still = bool(E.qdb('SELECT 1 FROM model_ie_stage WHERE id=?', (SID,)))
    rows_still = n_rows()
    fp1 = A1.ie_fingerprint(MID)
    ok_rule5 = (st_del == 409 and stage_still and fp0 == fp1)

    # ★★據實記(★不判對錯):admin 逐支做得到什麼
    n3_before = n_rows(M3)
    st_m3, _ = E.api_as('admin', 'PUT', '/api/model/%d/ie_row' % M3,
                        {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                         'part_name': 'K11admin未分派', 'normal_time': 9})
    n3_after = n_rows(M3)
    st_unlock, _ = E.api_as('admin', 'DELETE', '/api/model/%d/lock' % MID)
    n_appr2 = E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?',
                    (MID,))[0][0]
    uid = E.qdb('SELECT id FROM sys_users WHERE username=?', (E.USERS['editor'],))[0][0]
    st_assign, _ = E.api_as('admin', 'POST', '/api/model/%d/assign' % M3,
                            {'user_id': uid})
    n_asg = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
    ca.close()
    ce.close()

    ok_k11 = bool(ok_save and ok_approve and ok_rule5
                  and n_model >= 3 and ed_inputs > 0
                  and rev_main and not rev_denied and n_card >= 1)

    rec.add('角色admin', 'K11', '過' if ok_k11 else '不過',
            '★工單逐字「admin 登入 → 看得到什麼、能做什麼,★逐項記錄」;'
            '★★Jim ★沒有★逐條列 admin【不該看到】什麼(editor/manager/viewer 三個角色都有列)'
            '⇒ ★本段★不自己發明「admin 該擋什麼」(★不加 Jim 沒說的東西),'
            '★只驗★有明文的那一條:★裁定 5(已通過的版本不能刪 —— ★它擋的是【版本狀態】'
            '不是角色 ⇒ ★換成 admin 也該擋);'
            '★★程式碼實查:`_require_manager` L151 admin ✅／`_require_ie_editor` L158 admin ✅／'
            '`_require_model_assigned` L215「不是 data_entry 就放行」⇒ ★admin 不受分派限制;'
            '★★①看得到什麼:總表 Model **%d** 列、看得見的固定鈕 %s、`.tag-mine` **%d** 個、'
            '★右鍵選單項 %s;編輯頁 ★可改節點 **%d** 個、逐顆鈕 %s、匯入鈕 **%d** 顆;'
            '審核頁 `#main` %s／`#denied` %s／待審卡 **%d** 張／卡上的鈕 %s;'
            '★★②按得動什麼(★真畫面 + 真落地):★真打一道 → 真按存檔 ⇒ HTTP %s、'
            '`model_ie_process` **%d → %d**(★D4 基準 %d,不是 0)、庫裡逐列 %s;'
            '★真按「確認通過」⇒ HTTP %s、`ie_review` status=%s、'
            '`model_ie_stage_approved` **%d** 列;'
            '★★③該擋的有沒有擋:★裁定 5 那一條 ⇒ admin 直呼 `DELETE ie_stages/%d` = **%s**'
            '(要 409)、★那一版仍在 %s、★IE 逐格指紋 %s;'
            '★★其餘據實記(★不判對錯,★Jim 沒說):未分派的 GD-M3 `PUT ie_row` = %s'
            '(該 Model 列數 %d → %d)、`DELETE lock`(解鎖)= %s(approved 表 %d → %d)、'
            '`POST assign` = %s(`ie_assignments` 現有 %d 列)'
            % (n_model, list_btns, n_mine, ctx_items, ed_inputs, seen, n_import,
               rev_main, rev_denied, n_card, rev_btn,
               st_save, N_BASE, N_AFTER, N_BASE, db_names,
               st_ap, db_ap and db_ap[0][0], n_appr_tbl,
               SID, st_del, stage_still,
               '逐位元相同' if fp0 == fp1 else '★變了',
               st_m3, n3_before, n3_after, st_unlock, n_appr_tbl, n_appr2,
               st_assign, n_asg))

    out = ['```']
    out.append('★★K11 = 角色 admin(s7adm)· ★工單逐字「看得到什麼、能做什麼,逐項記錄」')
    out.append('')
    out.append('★★先寫清楚這個角色與前三個哪裡不一樣(★免得被讀成「漏驗」):')
    out.append('   ★editor／manager／viewer ★三個角色 Jim 都逐條列了【不該看到什麼】')
    out.append('   ★★admin ★一條都沒列 ⇒ ★本段★不自己發明「admin 該擋什麼」')
    out.append('     (★工單逐字:「不加 Jim 沒說的東西」)')
    out.append('   ⇒ ★該擋的只驗【有明文】的那一條:★裁定 5(已通過的版本不能刪)——')
    out.append('     ★★它擋的是【版本的狀態】★不是角色 ⇒ ★換成 admin 也該擋;')
    out.append('     ★而這正是「admin 什麼都能做」這句話★會漏掉的地方。')
    out.append('   ★程式碼實查:`_require_manager` L151 admin ✅／`_require_ie_editor` L158 admin ✅／')
    out.append('     `_require_model_assigned` L215「不是 data_entry 就放行」⇒ ★admin 不受分派限制')
    out.append('')
    out.append('★★① 看得到什麼')
    out.append('   IE 總表:Model %d 列、`.tag-mine` %d 個' % (n_model, n_mine))
    out.append('      看得見的固定鈕 %s' % list_btns)
    out.append('      ★右鍵選單項 %s' % ctx_items)
    out.append('   編輯頁:★可改節點 %d 個;匯入鈕 %d 顆' % (ed_inputs, n_import))
    for b in BTNS:
        out.append('      %-22s %s' % (b, seen[b]))
    out.append('   審核頁:`#main` %s／`#denied` %s／待審卡 %d 張／卡上的鈕 %s'
               % (rev_main, rev_denied, n_card, rev_btn))
    out.append('')
    out.append('★★② 按得動什麼(★真畫面 + ★真落地,★不是「有那顆鈕」)')
    out.append('   ★真打一道 → ★真按存檔 ⇒ HTTP %s;`model_ie_process` %d → %d'
               '(★D4 基準 %d,不是 0)' % (st_save, N_BASE, N_AFTER, N_BASE))
    out.append('      ★庫裡逐列【部件欄】%s(★兩道:editor 打的那一道 + admin 打的那一道)'
               % db_names)
    out.append('      ★★判準含【我打的那幾個字真的進去了】——★只驗列數 +1 的話,'
               '「列建起來了但一格都沒填」也是綠的(★第一次跑實得 ['', '']:'
               '裁斷機這一區沒有工序名 `pn`,★打錯格子 ⇒ 列仍然會建起來)')
    out.append('      ★★量存檔【在送審之前】:送審之後那個 Model 進待審凍結,'
               '那時候量到的「存不進去」是凍結、不是權限 —— ★兩件事不能混在一起量')
    out.append('   ★真按「確認通過」⇒ HTTP %s、`ie_review` status=%s、'
               '`model_ie_stage_approved` %d 列' % (st_ap, db_ap and db_ap[0][0], n_appr_tbl))
    out.append('')
    out.append('★★③ 該擋的有沒有擋')
    out.append('   ★★有明文的那一條(裁定 5):admin 直呼 `DELETE /ie_stages/%d` ⇒ **%s**(要 409)'
               % (SID, st_del))
    out.append('      ★那一版仍在 %s;★IE 逐格指紋 %s ⇒ ★擋下來之後【真的沒改到】'
               % (stage_still, '逐位元相同' if fp0 == fp1 else '★變了'))
    out.append('      ★錯誤原文「%s」' % str((body_del or {}).get('error', ''))[:70])
    out.append('   ★★其餘★據實記(★Jim 沒說 admin 該不該被擋 ⇒ ★只記實得,★不判對錯):')
    out.append('      未分派的 GD-M3 `PUT ie_row` = %s(該 Model 列數 %d → %d)'
               % (st_m3, n3_before, n3_after))
    out.append('      `DELETE /lock`(解鎖)= %s(`model_ie_stage_approved` %d → %d)'
               % (st_unlock, n_appr_tbl, n_appr2))
    out.append('      `POST /assign`(分派)= %s(`ie_assignments` 現有 %d 列)'
               % (st_assign, n_asg))
    out.append('   ⇒ ★★這三支通得過【不是缺陷】,是既有設計(上面那三行實查);'
               '★而「預期會過」正是要真的量一次的理由(★恆綠的形狀之一是「反正都會過」)')
    out.append('```')
    R.write_result('★角色 admin · K11(看得到什麼／按得動什麼／該擋的有沒有擋)', out)
    return 0 if ok_k11 else 1
