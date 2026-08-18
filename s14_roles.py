# -*- coding: utf-8 -*-
r"""★S14 · ★四個角色各走一遍(工單 K8,Jim 2026-08-18 逐字)——★這一支放【角色】那幾段。

★每個角色三件:① 看得到什麼 ② 按得動什麼 ③ ★該擋的有沒有擋
   (★節點數 0 + API 403/405/409 + ★回頭查 DB 沒改)
★每一步截圖;★同輪 sha256 相同 = 0(D5:★一張截圖要能證明別的截圖證不了的事)。
★真畫面(D1):真點、真打;★API 只用在【驗閘】那一層(D2 ②),★不拿來造資料。
"""
import json
import os

import sim7_env as E


def _fp_ie(mid):
    """★該 Model 的 IE 資料指紋(★「回頭查 DB 沒改」的那一層)。"""
    rows = E.qdb(
        "SELECT p.id, p.seq, COALESCE(p.process_name,''), COALESCE(p.normal_time,''),"
        " COALESCE(a.actual_operators,'') FROM model_ie_process p "
        "LEFT JOIN model_ie_row_actual a ON a.row_id = p.id "
        "WHERE p.model_id=? ORDER BY p.id", (mid,))
    return json.dumps(rows, ensure_ascii=False)


def _shot_el(pg, sel, name):
    """★元素截圖(D5):★整頁截圖在同一頁的兩步之間會逐位元相同 ⇒ 對那兩步不構成證據。"""
    path = os.path.join(E.SHOT, '%s.png' % name)
    try:
        pg.locator(sel).first.screenshot(path=path)
        return path
    except Exception:
        return E.shot(pg, name)


def _pn_vals(pg):
    """畫面上這一段看得到的工序名(★使用者看到的那一份)。"""
    return pg.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input.pn'))"
        ".map(x => x.value).filter(v => v)")


def act17(br, rec):
    """★viewer(s7view)逐項記錄:★只能看、★不得帶出資料、★只看得到鎖定版。"""
    import s14_run as R
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _mid2, _mid3 = A1.run_act1(br)
    MID = int(mid)
    ZS, ZONE = 'stitching', '針車主流'

    def open_edit(p, m=None, seg=None):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s'
               % (E.BASE, m or MID, seg or ZS), wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def newseq(p):
        z = S3.read_zone(p, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def type_row(p, nt, nm):
        sq = newseq(p)
        S3.type_cell(p, ZONE, sq, 'nt', nt)
        S3.type_cell(p, ZONE, sq, 'ap', 10)
        S3.type_cell(p, ZONE, sq, 'pn', nm)
        R._save(p)
        p.reload(wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    # ══ 前置(★不計分,★全部真畫面)══════════════════════════════════════════
    #   ★順序很重要:★① editor 打 3 道 → ★② ★先另存一版【草稿版】並在裡面多打一道
    #   → ★③ 切回初版送審 → ★④ manager 通過並鎖定【初版】。
    #   ★★為什麼草稿版要在【鎖定之前】做:★實得(本輪,真畫面)——
    #     鎖定之後才按「另存新檔」，★新版本【建得出來】但★格子仍然是唯讀(可改 0 格)，
    #     ⇒ 那時候打的字進不去、★而且不報錯。★那是另一件事,★記在出口證據裡,
    #     ★★不在這一段順手改(工單:不加 Jim 沒說的東西);★這一段要的是【基準】。
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    open_edit(pe)
    for nt, nm in ((30, '唯讀甲'), (45, '唯讀乙'), (60, '唯讀丙')):
        type_row(pe, nt, nm)
    # ★★對照組要在【editor 真的還能編】的時點取(★送審之後他自己也會變唯讀)——
    #   ★取錯時點的話對照組會是 0，★而「兩邊都是 0」證明不了權限有分開。
    ed_editable = pe.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input'))"
        ".filter(x => !x.disabled && !x.readOnly).length")
    ed_save = pe.evaluate("() => {const b = document.getElementById('btn-save');"
                          " return !!(b && b.offsetParent !== null);}")
    locked_vals = _pn_vals(pe)

    # ── ★把【基準】做出來(D4):★另外一版【草稿版】,★裡面有一道別的工序 ──────────
    #   ★沒有這一版,「只看得到鎖定版」是★恆綠(只有一版時看到的一定是它)。
    draft_name = '草稿丁'
    n_stage_before = E.qdb('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?',
                           (MID,))[0][0]
    draft_vals, saveas_note = [], ''
    try:
        pe.locator('#btn-save-as').first.click()
        pe.wait_for_selector('#atlas-dlg-ok', timeout=5000)
        pe.locator('#atlas-dlg input').first.click()
        pe.keyboard.type('草稿版', delay=5)
        pe.locator('#atlas-dlg-ok').first.click()
        # ★等【版本真的多了一版】的可觀察訊號(★不用固定 sleep,D5)
        #   ★`<option>` 在 Playwright 眼中不算「可見」⇒ 不能用 wait_for_selector(實得:白等 15 秒)
        pe.wait_for_function(
            "() => document.querySelectorAll('#stage-sel option').length >= 2",
            timeout=15000)
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
        sq = newseq(pe)
        S3.type_cell(pe, ZONE, sq, 'nt', 90)
        S3.type_cell(pe, ZONE, sq, 'ap', 10)
        S3.type_cell(pe, ZONE, sq, 'pn', draft_name)
        R._save(pe)
        pe.wait_for_function(
            "n => Array.from(document.querySelectorAll('table.zt tbody input.pn'))"
            ".map(x => x.value).indexOf(n) >= 0", arg=draft_name, timeout=10000)
        draft_vals = _pn_vals(pe)
        _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_V-0a_editor的草稿版多一道')
    except Exception as ex:
        saveas_note = str(ex)[:150]
    n_stage_after = E.qdb('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?',
                          (MID,))[0][0]
    ed_stage_opts = pe.evaluate(
        "() => Array.from(document.querySelectorAll('#stage-sel option'))"
        ".map(o => (o.textContent||'').trim())")
    ed_stage_vis = pe.evaluate("() => {const s = document.getElementById('stage-sel');"
                               " return !!(s && s.offsetParent !== null);}")

    # ── ★切回【初版】再送審(★真的用版本下拉切,★不是改網址) ──────────────────
    _first = pe.evaluate(
        "() => Array.from(document.querySelectorAll('#stage-sel option'))"
        ".filter(o => (o.textContent||'').indexOf('初版') >= 0).map(o => o.value)")
    if _first:
        pe.locator('#stage-sel').first.select_option(_first[0])
        pe.wait_for_timeout(1200)
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    submit_vals = _pn_vals(pe)
    pe.locator('#btn-submit-review').first.click()
    try:
        pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
        pe.locator('#atlas-dlg-ok').first.click()
    except Exception:
        pass
    pe.wait_for_timeout(1500)

    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    open_edit(pm)
    for bid in ('#btn-approve-stage', '#btn-lock'):
        try:
            pm.wait_for_selector(bid, timeout=8000)
            pm.locator(bid).first.click()
            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
            pm.locator('#atlas-dlg-ok').first.click()
            pm.wait_for_timeout(1200)
        except Exception:
            pass
    n_appr = E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?',
                   (MID,))[0][0]
    # ★對照組②:manager 在【列表頁】看得到導出鈕嗎(★不是在編輯頁量 —— 那一頁本來就沒有)
    pm.goto('%s/ie-list' % E.BASE, wait_until='networkidle')
    pm.wait_for_selector('tr.mrow', timeout=15000)
    mgr_export = pm.evaluate("() => Array.from(document.querySelectorAll('#btn-export'))"
                             " .filter(x => x.offsetParent !== null).length")
    cm.close()
    ce.close()

    # ══ viewer 上場 ═══════════════════════════════════════════════════════════
    cv = br.new_context(viewport={'width': 1900, 'height': 1000})
    pv = cv.new_page()
    E.login(pv, 'viewer')
    pv.goto('%s/ie-list' % E.BASE, wait_until='networkidle')
    pv.wait_for_selector('tr.mrow', timeout=15000)

    # ── V-1 ★看得到什麼 ─────────────────────────────────────────────────────
    seen = pv.evaluate(
        "() => ({cols: Array.from(document.querySelectorAll('#grid thead th'))"
        " .map(x => (x.innerText||'').trim()),"
        " models: document.querySelectorAll('tr.mrow').length,"
        " btns: Array.from(document.querySelectorAll('button'))"
        "  .filter(b => b.offsetParent !== null).map(b => b.id).filter(x => x),"
        " mine: document.querySelectorAll('.tag-mine').length})")
    E.shot(pv, 'S14_V-1_viewer的IE總表')
    ok_v1 = seen['models'] > 0 and len(seen['cols']) > 0
    rec.add('角色viewer', 'V-1', '過' if ok_v1 else '不過',
            '★看得到:Model 列 %d 列、欄 %s;★看得見的按鈕 %s;「我的」標記 %d 個'
            % (seen['models'], seen['cols'], seen['btns'], seen['mine']))

    # ── V-2 ★按得動什麼(★右鍵選單逐項) ───────────────────────────────────────
    pv.locator('tr.mrow').first.click(button='right')
    try:
        pv.wait_for_selector('#ctx', state='visible', timeout=5000)
    except Exception:
        pass
    ctx = pv.evaluate("() => Array.from(document.querySelectorAll('#ctx > div'))"
                      ".filter(e => e.offsetParent !== null).map(d => d.id || d.className)")
    _shot_el(pv, '#ctx', 'S14_V-2_viewer的右鍵選單')
    pv.keyboard.press('Escape')
    ok_v2 = (sorted(ctx) == ['ctx-view'])
    rec.add('角色viewer', 'V-2', '過' if ok_v2 else '不過',
            '★viewer 的右鍵選單項 = %s(★工單:只能看 ⇒ 只該有檢視)' % (sorted(ctx),))

    # ── V-3 ★不得帶出資料(★三層 + 對照組) ────────────────────────────────────
    n_export = pv.evaluate("() => Array.from(document.querySelectorAll('#btn-export'))"
                           " .filter(x => x.offsetParent !== null).length")
    fp_pre = _fp_ie(MID)
    st_exp, _b = E.api_as('viewer', 'GET', '/api/ie/export/capacity')
    fp_post = _fp_ie(MID)
    _shot_el(pv, '#grid', 'S14_V-3_viewer列表沒有導出鈕')
    ok_v3 = (n_export == 0 and st_exp in (403, 405, 409) and fp_pre == fp_post
             and mgr_export >= 1)
    rec.add('角色viewer', 'V-3', '過' if ok_v3 else '不過',
            '★① 畫面:viewer 端【導出】鈕看得見的節點數 = %d(要 0);'
            '★對照組:manager 在同一頁 = %d(要 ≥1 ⇒ 不是「大家都沒有」);'
            '★② API:viewer 直打 GET /api/ie/export/capacity → %s(要 403/405/409);'
            '★③ 資料層:IE 指紋前後相同 = %s'
            % (n_export, mgr_export, st_exp, fp_pre == fp_post))

    # ── V-4 ★只看得到鎖定版(★同一輪裡真的存在一版【沒鎖定的草稿】當基準) ────────
    open_edit(pv)
    v_vals = _pn_vals(pv)
    v_stage_opts = pv.evaluate(
        "() => Array.from(document.querySelectorAll('#stage-sel option'))"
        ".map(o => (o.textContent||'').trim())")
    _shot_el(pv, 'table.zt[data-zone="%s"]' % ZONE, 'S14_V-4_viewer看到的是鎖定版')
    # ★★【鎖定版是哪一版】要從 DB 問,★不能假設是 editor 一開始那一版:
    #   ★實得(本輪):editor 送審的是【初版】,★而 manager 的畫面預設停在【最新那一版】
    #   ⇒ ★他按通過的是【草稿版】。★那是 K9(manager 只看到送審的那一版)那一段的事,
    #   ★★這一段【照 DB 上真的鎖定的那一版】比,★不自己假設(否則量到的是我的假設,不是系統)。
    lk = E.qdb('SELECT stage_id FROM model_ie_stage_approved WHERE model_id=? AND eolr=?',
               (MID, 120))
    lk_sid = lk[0][0] if lk else None
    other = E.qdb('SELECT id, stage_name FROM model_ie_stage WHERE model_id=? AND id<>? '
                  'ORDER BY id', (MID, lk_sid or -1))
    other_sid = other[0][0] if other else None

    def _names(sid):
        return [r[0] for r in E.qdb(
            "SELECT COALESCE(process_name,'') FROM model_ie_process "
            'WHERE model_id=? AND stage_id=? AND segment=? AND zone=? ORDER BY seq',
            (MID, sid, ZS, ZONE)) if r[0]]

    lk_names = _names(lk_sid) if lk_sid else []
    other_names = _names(other_sid) if other_sid else []
    # ★★API 層(D2 ②):★繞過畫面【指名要那個沒鎖定的版本】—— ★viewer 要被擋、★editor 不該被擋
    _path = ('/api/model/%s/ie?eolr=120&segment=%s&stage_id=%s' % (MID, ZS, other_sid))
    st_v_other, _jv = E.api_as('viewer', 'GET', _path) if other_sid else (None, None)
    st_e_other, _je = E.api_as('editor', 'GET', _path) if other_sid else (None, None)
    # ★基準(D4):★同一輪真的有【兩版而且內容不一樣】,★否則「只看得到鎖定版」是恆綠
    base_ok = (lk_sid is not None and other_sid is not None
               and lk_names and other_names and lk_names != other_names)
    ok_v4 = (base_ok and v_vals == lk_names and len(v_stage_opts) == 1
             and st_v_other in (403, 405, 409) and st_e_other == 200
             and n_appr >= 1)
    rec.add('角色viewer', 'V-4', '過' if ok_v4 else ('不過' if base_ok else '未取得證據'),
            '★基準:版本 %d → %d;★鎖定版 stage_id=%s 的工序 %s;'
            '★另一版 stage_id=%s 的工序 %s ⇒ 兩版不一樣 = %s;'
            '★① 畫面:viewer 看到 %s ⇒ ★= 鎖定版 = %s;'
            '★版本下拉選項:viewer %s(要 1 個)/ 對照組 editor %s;'
            '★② API:viewer 指名【沒鎖定的那一版】→ %s(要 403/405/409);'
            '★對照組 editor 同一支 → %s(要 200 ⇒ 不是「大家都被擋」);'
            '★③ 通過版筆數 %d(★基準不是 0)'
            % (n_stage_before, n_stage_after, lk_sid, lk_names,
               other_sid, other_names, lk_names != other_names,
               v_vals, v_vals == lk_names,
               v_stage_opts, ed_stage_opts,
               st_v_other, st_e_other, n_appr))

    # ── V-5 ★改不動(★三層 + 對照組) ─────────────────────────────────────────
    v_editable = pv.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input'))"
        ".filter(x => !x.disabled && !x.readOnly).length")
    v_save = pv.evaluate("() => {const b = document.getElementById('btn-save');"
                         " return !!(b && b.offsetParent !== null);}")
    fp2_pre = _fp_ie(MID)
    st_put, _b2 = E.api_as('viewer', 'PUT', '/api/model/%s/ie_row' % MID,
                           {'eolr': 120, 'segment': ZS, 'zone': ZONE, 'seq': 1,
                            'normal_time': 99})
    fp2_post = _fp_ie(MID)
    _shot_el(pv, '.top', 'S14_V-5_viewer的工具列沒有存檔')
    ok_v5 = (v_editable == 0 and not v_save and st_put in (403, 405, 409)
             and fp2_pre == fp2_post and ed_editable > 0)
    rec.add('角色viewer', 'V-5', '過' if ok_v5 else '不過',
            '★① 畫面:viewer 可改的輸入格 = %d(要 0)、存檔鈕看得見 = %s(要 False);'
            '★對照組(editor 在他還能編的時點)= %d 格、存檔鈕 %s;'
            '★② API:viewer 直打 PUT ie_row → %s(要 403/405/409);'
            '★③ 資料層:指紋前後相同 = %s'
            % (v_editable, v_save, ed_editable, ed_save, st_put, fp2_pre == fp2_post))
    cv.close()

    if saveas_note:
        out.append('★另存新檔／打草稿那一步的例外:%s' % saveas_note)
    out.append('★送審之前畫面上那一版的工序 = %s(★送審的就是這一版)'
               % (submit_vals,))
    okall = ok_v1 and ok_v2 and ok_v3 and ok_v4 and ok_v5
    out.append('### ★viewer(s7view)· 三件:① 看得到什麼 ② 按得動什麼 ③ 該擋的有沒有擋')
    out.append('```')
    out.append('★① 看得到什麼')
    out.append('   總表 Model %d 列;欄 %s' % (seen['models'], seen['cols']))
    out.append('   ★看得見的按鈕 %s;「我的」標記 %d 個' % (seen['btns'], seen['mine']))
    out.append('   編輯頁:看到的工序 %s' % (v_vals,))
    out.append('★② 按得動什麼')
    out.append('   右鍵選單項 = %s(★只能看 ⇒ 只有檢視)' % (sorted(ctx),))
    out.append('   編輯頁:可改的輸入格 %d、存檔鈕看得見 %s' % (v_editable, v_save))
    out.append('★③ ★該擋的有沒有擋(★三層都驗,★而且都有對照組)')
    out.append('   ★不得帶出資料:畫面 %d 顆(對照組 manager %d 顆)/ API %s / DB 指紋相同 %s'
               % (n_export, mgr_export, st_exp, fp_pre == fp_post))
    out.append('   ★只看得到鎖定版(★基準:兩版而且內容不一樣,版本數 %d → %d):'
               % (n_stage_before, n_stage_after))
    out.append('      ★鎖定版 stage_id=%s 的工序 %s;★另一版 stage_id=%s 的工序 %s'
               % (lk_sid, lk_names, other_sid, other_names))
    out.append('      viewer 看到 %s ⇒ ★= 鎖定版 = %s' % (v_vals, v_vals == lk_names))
    out.append('      版本下拉選項:viewer %s(要只有鎖定版那一個)/ editor %s'
               % (v_stage_opts, ed_stage_opts))
    out.append('      ★API 層:viewer 指名【沒鎖定的那一版】(stage_id=%s)→ %s;'
               '★對照組 editor → %s' % (other_sid, st_v_other, st_e_other))
    out.append('   ★改不動:可改格 %d(對照組 editor %d)/ PUT ie_row %s / DB 指紋相同 %s'
               % (v_editable, ed_editable, st_put, fp2_pre == fp2_post))
    out.append('★★viewer 判定 = %s' % ('過' if okall else '★未全過(見上面逐步)'))
    out.append('```')
    R.write_result('★角色 viewer · 只能看／不得帶出／只看得到鎖定版', out)
    return 0 if okall else 1
