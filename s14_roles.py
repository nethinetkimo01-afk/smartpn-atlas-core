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
        "() => Array.from(document.querySelectorAll('table.zt tbody :is(input,select).pn'))"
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
            "n => Array.from(document.querySelectorAll('table.zt tbody :is(input,select).pn'))"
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
    # ★E2 修理(2026-10-17):上面那兩顆(#btn-approve-stage / #btn-lock)已被規格拿掉 ——
    #   `DC\1_規格\M1_IE\10_SPEC.md` 51-1 逐字【鎖定版只透過審核產生；不再有獨立的「設為鎖定版 / 解鎖」鈕】
    #   (ie_model_edit.html 第 315 行 C-1293)⇒ 例外被吞、鎖定版 0 列,viewer 那一段整個起不來(V-4 基準取不到)。
    #   ⇒ 照現行唯一的畫面路:manager 開審核佇列(/ie/reviews)真按【確認通過】,對話框照實按「通過」
    #   (51-3:已有鎖定版時第二個對話框按「是」)。仍是真點擊,不直打 API(本劇本規則)。
    if not n_appr:
        try:
            pm.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
            pm.wait_for_selector('button.b-ok', timeout=10000)
            pm.locator('button.b-ok').first.click()
            for _i in range(3):
                try:
                    pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                    pm.locator('#atlas-dlg-ok').first.click()
                    pm.wait_for_timeout(1200)
                except Exception:
                    break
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
    # ★E2 修理(2026-10-17):導出端點回 200 時本體是 xlsx(二進位),`E.api_as` 成功那一支硬做 json.loads
    #   ⇒ UnicodeDecodeError 整幕中斷,V-4 起全部沒跑到(紅向那一輪「基準取不到」)。
    #   解碼例外只會發生在 2xx 那一支(HTTPError 那一支已自己吞掉)⇒ 照實記成 200,V-3 照原判準判,不放寬。
    try:
        st_exp, _b = E.api_as('viewer', 'GET', '/api/ie/export/capacity')
    except (UnicodeDecodeError, ValueError):
        st_exp, _b = 200, {'_non_json_body': True}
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


def act18(br, rec):
    r"""★角色 manager(s7mgr)· K9 ——★這一段做【裁定 1 的後半】:
       ★manager 打開編輯頁,★他看到的是不是 editor 送審的那一版。

    ★裁定 1 逐字(Jim 2026-08-18):「manager ★只看到 editor 送審的那一版,
      ★版本下拉不出現在 manager 畫面」。
    ★前半(版本下拉不出現)★C-627 已經做掉;★後半(★看到的是【送審的那一版】)
      ★C-640 那一輪順手量到★不成立 —— ★這一段把它量清楚並修掉。
    """
    import s14_run as R
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    MID = int(mid)
    ZS, ZONE = 'stitching', '針車主流'

    def open_edit(p, m=None):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, m or MID, ZS),
               wait_until='networkidle')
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
    #   ★★基準要成立(D4):★同一輪裡要有【兩版而且內容不一樣】,★而且
    #   ★★editor 送審的【不是】最新那一版 —— ★不然「停在送審那一版」與
    #     「停在最新那一版」★量起來一模一樣,★那條判準什麼都沒驗到。
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    open_edit(pe)
    for nt, nm in ((30, '送審甲'), (45, '送審乙'), (60, '送審丙')):
        type_row(pe, nt, nm)

    # ── ★另存一版【草稿版】,★裡面多一道 ⇒ 它會是【最新那一版】 ─────────────
    draft_name = '草稿丁'
    n_stage_before = E.qdb('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?',
                           (MID,))[0][0]
    saveas_note = ''
    try:
        pe.locator('#btn-save-as').first.click()
        pe.wait_for_selector('#atlas-dlg-ok', timeout=5000)
        pe.locator('#atlas-dlg input').first.click()
        pe.keyboard.type('草稿版', delay=5)
        pe.locator('#atlas-dlg-ok').first.click()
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
            "n => Array.from(document.querySelectorAll('table.zt tbody :is(input,select).pn'))"
            ".map(x => x.value).indexOf(n) >= 0", arg=draft_name, timeout=10000)
        _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_K9-0_editor的草稿版多一道')
    except Exception as ex:
        saveas_note = str(ex)[:150]
    n_stage_after = E.qdb('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?',
                          (MID,))[0][0]

    # ── ★★真的用版本下拉切回【初版】才送審(★送的是舊那一版,★不是最新那一版)──
    _first = pe.evaluate(
        "() => Array.from(document.querySelectorAll('#stage-sel option'))"
        ".filter(o => (o.textContent||'').indexOf('初版') >= 0).map(o => o.value)")
    if _first:
        pe.locator('#stage-sel').first.select_option(_first[0])
        pe.wait_for_timeout(1200)
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_K9-0b_editor送審之前畫面上那一版')
    # ★★送審這一步要【看得見它到底有沒有成功】——★上一輪它安靜地沒送出去,
    #   ★而 ie_review 空的時候基準就不成立,判準只會印「未取得證據」看不出原因。
    # ★★K-4 的對照組要在【送審之前】取(★D6:★量測工具自己的口徑)——
    #   ★送審之後那一版就是【待審】⇒ ★editor 的格子本來就唯讀(★那是對的行為)
    #   ⇒ ★拿那時候的 editor 當對照組,★「editor 也改不動」會被誤讀成【系統壞了】。
    #   ★實得:先前這樣量到 editor 可改格 = 0 ⇒ ★K-4 判不過,★而被測物其實沒問題。
    ed_editable_pre = pe.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input'))"
        ".filter(x => !x.disabled && !x.readOnly).length")
    st_put_e_pre, _bep = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % MID,
                                  {'eolr': 120, 'segment': ZS, 'zone': ZONE, 'seq': 1,
                                   'normal_time': 30})     # ★同值寫回:★不改變資料內容
    sub_btn = pe.evaluate("() => {const b = document.getElementById('btn-submit-review');"
                          " return {exists: !!b, visible: !!(b && b.offsetParent !== null),"
                          " ro: !!window.READONLY, pend: !!window.PENDING,"
                          " lock: !!window.LOCKED};}")
    sub_resp = {}
    try:
        with pe.expect_response(lambda r: '/review/submit' in r.url, timeout=15000) as ri:
            pe.locator('#btn-submit-review').first.click()
            try:
                pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pe.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        _r = ri.value
        sub_resp = {'status': _r.status, 'body': _r.text()[:300]}
    except Exception as ex:
        sub_resp = {'status': None, 'body': '★沒有發出 /review/submit:%s' % str(ex)[:180]}
    pe.wait_for_timeout(1500)
    sub_msg = pe.evaluate("() => {const m = document.getElementById('msg');"
                          " return m ? (m.innerText || '').trim().slice(0, 200) : null;}")
    _shot_el(pe, '.top', 'S14_K9-0c_editor按完送審的狀態列')
    ce.close()

    # ── ★★DB 上【真的送審的是哪一版】(★不拿畫面的假設當基準) ─────────────────
    # ★★C-644(★量測工具的口徑,D6):★「送審的那一版」要讀 ★`model_stage_id`(C-643／M045)。
    #   ★先前這裡讀的是 `stage_id` —— ★那一欄的語意是【header 路 `ie_stage` 的 id】,
    #   ★Model 路一律留 NULL(★C-629／C-643 兩次都刻意不動它)
    #   ⇒ ★取到 None ⇒ ★基準永遠做不出來,★而畫面其實已經對了(★工具在說謊,不是被測物壞)。
    sub = E.qdb("SELECT model_stage_id, COALESCE(stage_name,'') FROM ie_review "
                "WHERE status='pending' ORDER BY id DESC LIMIT 1")
    sub_sid = sub[0][0] if sub else None
    sub_name = sub[0][1] if sub else ''
    latest_sid = E.qdb('SELECT MAX(id) FROM model_ie_stage WHERE model_id=?',
                       (MID,))[0][0]

    def _names(sid):
        return [r[0] for r in E.qdb(
            "SELECT COALESCE(process_name,'') FROM model_ie_process "
            'WHERE model_id=? AND stage_id=? AND segment=? AND zone=? ORDER BY seq',
            (MID, sid, ZS, ZONE)) if r[0]]

    sub_names, latest_names = _names(sub_sid), _names(latest_sid)
    # ★★基準(D4):★送審那一版 ≠ 最新那一版,★而且兩版內容真的不一樣
    base_ok = (sub_sid is not None and latest_sid is not None
               and int(sub_sid) != int(latest_sid)
               and sub_names and latest_names and sub_names != latest_names)

    # ══ manager 上場 ══════════════════════════════════════════════════════════
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    open_edit(pm)
    mgr_vals = _pn_vals(pm)
    _shot_el(pm, 'table.zt[data-zone="%s"]' % ZONE, 'S14_K-1_manager打開編輯頁看到哪一版')
    # ★API 層:manager 不指名版本 → 後端釘的是哪一版(★畫面藏起來不算擋,D2)
    st_m, jm = E.api_as('manager', 'GET',
                        '/api/model/%s/ie?eolr=120&segment=%s' % (MID, ZS))
    api_sid = (jm or {}).get('stage_id')
    # ★對照組:★editor 沒指名時停在最新那一版 —— ★他【本來就該】看得到自己的草稿
    #   ⇒ ★「manager 被釘住」不是「大家都被釘住」
    st_e, je = E.api_as('editor', 'GET',
                        '/api/model/%s/ie?eolr=120&segment=%s' % (MID, ZS))
    ed_api_sid = (je or {}).get('stage_id')

    # ── K-1 ★manager 停在【送審的那一版】 ────────────────────────────────────
    ok_k1 = (base_ok and mgr_vals == sub_names
             and str(api_sid) == str(sub_sid) and st_m == 200
             and str(ed_api_sid) == str(latest_sid) and st_e == 200)
    rec.add('角色manager', 'K-1', '過' if ok_k1 else ('不過' if base_ok else '未取得證據'),
            '★基準:版本 %d → %d;★editor 送審的是 stage_id=%s(「%s」)工序 %s;'
            '★最新那一版 stage_id=%s 工序 %s ⇒ ★送審的≠最新 = %s、兩版不一樣 = %s;'
            '★① 畫面:manager 打開編輯頁看到 %s ⇒ ★= 送審那一版 = %s;'
            '★② API(不指名版本):manager → stage_id=%s(要 %s)、HTTP %s;'
            '★對照組 editor → stage_id=%s(要 %s ⇒ 他該看得到自己的最新草稿)、HTTP %s'
            % (n_stage_before, n_stage_after, sub_sid, sub_name, sub_names,
               latest_sid, latest_names, str(sub_sid) != str(latest_sid),
               sub_names != latest_names, mgr_vals, mgr_vals == sub_names,
               api_sid, sub_sid, st_m, ed_api_sid, latest_sid, st_e)
            + ';★送審那一步:鈕 %s、HTTP %s、回應 %s'
            % (sub_btn, sub_resp.get('status'), sub_resp.get('body')))

    # ── K-2 ★版本下拉不出現在 manager 畫面(★裁定 1 的前半,C-627;★這一輪一起看住)──
    mgr_sel = pm.evaluate("() => {const s = document.getElementById('stage-sel');"
                          " return {exists: !!s, visible: !!(s && s.offsetParent !== null),"
                          " n: s ? s.options.length : 0};}")
    _shot_el(pm, '.top', 'S14_K-2_manager的工具列沒有版本下拉')
    ok_k2 = not mgr_sel['visible']
    rec.add('角色manager', 'K-2', '過' if ok_k2 else '不過',
            '★manager 畫面上版本下拉:存在 %s / ★看得見 %s(要 False)/ 選項 %d 個'
            % (mgr_sel['exists'], mgr_sel['visible'], mgr_sel['n']))
    cm.close()

    # ── K-3 ★★D2 ② API 層:★manager【指名別版】要被擋(★畫面藏起來不算擋)────────
    #   ★對照組(★D2 的另一半):★同一支、同一個版本,★editor 指名要 200 ——
    #   ★不然「全部都被擋」也會過,★而那代表系統壞了,不是權限對了。
    other_sid = latest_sid if str(latest_sid) != str(sub_sid) else None
    st_m2, jm2 = E.api_as('manager', 'GET',
                          '/api/model/%s/ie?eolr=120&segment=%s&stage_id=%s'
                          % (MID, ZS, other_sid))
    st_e2, je2 = E.api_as('editor', 'GET',
                          '/api/model/%s/ie?eolr=120&segment=%s&stage_id=%s'
                          % (MID, ZS, other_sid))
    # ★manager 指名【送審那一版】要 200(★不是把他整個擋掉)
    st_m3, jm3 = E.api_as('manager', 'GET',
                          '/api/model/%s/ie?eolr=120&segment=%s&stage_id=%s'
                          % (MID, ZS, sub_sid))
    # ── K-4 ★★K9 逐字「★他不該看到:★編輯 IE 的入口」(★三層 + 對照組,D2)──────────
    #   ★① 畫面:可改格 0 + 存檔鈕看不見(★「❌」的定義是【看不到】,不是點了被擋)
    #   ★② API:直呼 PUT ie_row → 403/405/409
    #   ★★③ 資料層:★回頭查 DB 指紋【真的沒被改】(★只驗回應碼不算 —— 回 403 卻寫進去了是最危險的形狀)
    #   ★★對照組:★editor 同一支要【不被擋】,否則「全部都被擋」也會過,而那代表系統壞了
    cm2 = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm2 = cm2.new_page()
    E.login(pm2, 'manager')
    open_edit(pm2)
    mgr_editable = pm2.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input'))"
        ".filter(x => !x.disabled && !x.readOnly).length")
    mgr_save = pm2.evaluate("() => {const b = document.getElementById('btn-save');"
                            " return !!(b && b.offsetParent !== null);}")
    mgr_saveas = pm2.evaluate("() => {const b = document.getElementById('btn-save-as');"
                              " return !!(b && b.offsetParent !== null);}")
    # ★★D5:★這一步★不拍截圖 —— ★manager 的工具列已經由 K-2 那一張拍過,
    #   ★同一個畫面同一個狀態再拍一張會【逐位元相同】,★而「一張截圖要能證明別的截圖
    #   證不了的事,否則不要拍」。★K-4 的證據是【DOM 計數 + API 回應碼 + DB 指紋】三層。
    # ★對照組 editor 用的是【送審之前】那一組(見上方 ed_editable_pre／st_put_e_pre)
    ce2 = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe2 = ce2.new_page()
    E.login(pe2, 'editor')
    open_edit(pe2)
    ed_editable_now = pe2.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input'))"
        ".filter(x => !x.disabled && !x.readOnly).length")
    ce2.close()
    cm2.close()
    fp_pre = _fp_ie(MID)
    st_put_m, _bm = E.api_as('manager', 'PUT', '/api/model/%s/ie_row' % MID,
                             {'eolr': 120, 'segment': ZS, 'zone': ZONE, 'seq': 1,
                              'normal_time': 99})
    fp_post = _fp_ie(MID)
    ok_k4 = (mgr_editable == 0 and not mgr_save and not mgr_saveas
             and st_put_m in (403, 405, 409) and fp_pre == fp_post
             and ed_editable_pre > 0 and st_put_e_pre == 200)
    rec.add('角色manager', 'K-4', '過' if ok_k4 else '不過',
            '★K9 逐字「不該看到:編輯 IE 的入口」三層 + 對照組:'
            '★① 畫面 manager 可改格 %d(要 0)／存檔鈕看得見 %s(要 False)／另存鈕 %s(要 False);'
            '★★對照組 editor【送審之前】同一頁可改格 %d(要 > 0 ⇒ 不是整頁都不能改);'
            '★② API manager 直呼 PUT ie_row → %s(要 403/405/409);'
            '★★對照組 editor【送審之前】同一支 → %s(要 200 ⇒ 不是大家都被擋);'
            '★★③ 資料層 manager 被擋之後 DB 指紋 %s → %s ⇒ ★沒被改 = %s;'
            '★(順帶記,★不計分)★送審【之後】editor 可改格 = %d —— ★那一版是【待審】,'
            '★本來就該唯讀 ⇒ ★對照組不能用那個時點,不然「editor 也改不動」會被誤讀成系統壞了'
            % (mgr_editable, mgr_save, mgr_saveas, ed_editable_pre, st_put_m, st_put_e_pre,
               fp_pre[:24] + '…', fp_post[:24] + '…', fp_pre == fp_post,
               ed_editable_now))

    ok_k3 = (other_sid is not None and st_m2 == 403 and st_e2 == 200 and st_m3 == 200)
    rec.add('角色manager', 'K-3', '過' if ok_k3 else '不過',
            '★D2 三層的 ②:★manager 指名【別版 stage_id=%s】→ HTTP %s(要 403;原文「%s」);'
            '★manager 指名【送審那一版 stage_id=%s】→ HTTP %s(要 200 ⇒ 不是把他整個擋掉);'
            '★★對照組 editor 指名同一個別版 → HTTP %s(要 200 ⇒ 不是大家都被擋)'
            % (other_sid, st_m2, ((jm2 or {}).get('error') or '')[:60],
               sub_sid, st_m3, st_e2))

    if saveas_note:
        out.append('★另存新檔那一步的例外:%s' % saveas_note)
    out.append('★送審那一步實得:鈕 %s;★HTTP %s;★回應 %s;★狀態列「%s」'
               % (sub_btn, sub_resp.get('status'), sub_resp.get('body'), sub_msg))
    out.append('### ★manager(s7mgr)· K9 第一段:★他打開編輯頁停在哪一版')
    out.append('```')
    out.append('★基準(D4,★先確認不是恆綠):版本數 %d → %d' % (n_stage_before, n_stage_after))
    out.append('   ★editor 真的送審的是 stage_id=%s(「%s」)⇒ 工序 %s'
               % (sub_sid, sub_name, sub_names))
    out.append('   ★最新那一版 stage_id=%s ⇒ 工序 %s' % (latest_sid, latest_names))
    out.append('   ★送審的 ≠ 最新 = %s;★兩版內容不一樣 = %s'
               % (str(sub_sid) != str(latest_sid), sub_names != latest_names))
    out.append('★K-1 ★manager 打開編輯頁看到 %s ⇒ ★= 送審那一版 = %s'
               % (mgr_vals, mgr_vals == sub_names))
    out.append('   ★API(不指名版本):manager → stage_id=%s(要 %s);'
               '★對照組 editor → stage_id=%s(要 %s)'
               % (api_sid, sub_sid, ed_api_sid, latest_sid))
    out.append('★K-2 ★版本下拉:存在 %s / 看得見 %s(要 False)/ 選項 %d'
               % (mgr_sel['exists'], mgr_sel['visible'], mgr_sel['n']))
    out.append('★★manager 這一段判定 = %s' % ('過' if (ok_k1 and ok_k2) else '★未全過'))
    out.append('```')
    R.write_result('★角色 manager · 他打開編輯頁停在哪一版(裁定 1 的後半)', out)
    return 0 if (ok_k1 and ok_k2) else 1
