# -*- coding: utf-8 -*-
r"""★S14 · K8(角色 editor / s7ed)· ★第五段前半 —— E-12 [存檔] / E-13 [另存新檔]命名 /
E-14 版本下拉切換。

★★這一段最容易做成【恆綠】的地方(D4):
  ★另存新檔 = ★把當前版【整組複製】一份 ⇒ ★剛另存完的兩版★內容一模一樣。
  ★那時候「切版」切過去看到的東西跟切之前★逐格相同 —— ★而畫面看起來完全正常。
  ⇒ ★★那樣量到的「切版成功」★證明不了切版有效(★它連「根本沒切」都分不出來)。
  ★∴ E-14 ★先在新版上把一格改掉,★讓兩版【真的不一樣】,★再來回切 ——
    ★判準是【切到哪一版,畫面就顯示那一版的值】,★不是「切了沒報錯」。

★★E-13 的判準是【★名字是我打的那幾個字】,★不是「有新增一版」:
  規格 8-2 逐字「★另存新檔時 editor ★自己命名,★不是系統流水號」
  ⇒ ★只驗版本數 +1 的話,★後端改成流水號命名一樣是綠的。

★★對照組(D2 後半,★這一半常被漏掉):
  ★E-12 ⇒ manager 同一頁 `#btn-save` ★看不到(J-11:manager 不改工序數字)
  ★E-14 ⇒ manager 同一頁 `#stage-sel` ★看不到(★裁定 1:版本下拉不出現在 manager 畫面)
  ★沒有對照組的話,「全部都看不到」也會過 —— ★而那代表頁面壞了,不是權限對了。

★`<option>` 在 Playwright 眼中★不算「可見」⇒ ★不得用 `wait_for_selector` 等它
  (★C-639 實得:白等 15 秒)。★要用 `wait_for_function` ★數 option 數。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el


def act25(br, rec):
    r"""★角色 editor(s7ed)· ★第五段前半:E-12 / E-13 / E-14。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)
    MID = int(mid)
    SEG, ZONE = 'stitching', '針車主流'
    NAME = 'K8我命名的第二版'

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    cm = br.new_context(viewport={'width': 1680, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')

    def open_edit(p):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def newseq(p):
        z = S3.read_zone(p, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def vis(p, sel):
        """★看得到 = `offsetParent !== null`(★C-323:❌ 的定義是【看不到】)。"""
        return p.evaluate(
            "s => {const e = document.querySelector(s);"
            " return !!(e && e.offsetParent !== null);}", sel)

    def n_opt(p):
        return p.evaluate(
            "() => {const s = document.getElementById('stage-sel');"
            " return s ? s.options.length : 0;}")

    def db_stages():
        return [(int(r[0]), r[1]) for r in E.qdb(
            'SELECT id, stage_name FROM model_ie_stage WHERE model_id=? ORDER BY id',
            (MID,))]

    def db_rows(sid=None):
        if sid is None:
            return E.qdb('SELECT stage_id, process_name, normal_time '
                         'FROM model_ie_process WHERE model_id=? ORDER BY id', (MID,))
        return E.qdb('SELECT process_name, normal_time FROM model_ie_process '
                     'WHERE model_id=? AND stage_id=? ORDER BY id', (MID, sid))

    def scr_nt(p, pn):
        """★畫面上工序名 = pn 那一列的 `nt` 格顯示什麼(★使用者看到的那一份)。"""
        return p.evaluate(
            """z => {const out = [];
              document.querySelectorAll('table.zt[data-zone="'+z+'"] tbody tr[data-seq]')
                .forEach(tr => {const a = tr.querySelector(':is(input,select).pn'),
                                      b = tr.querySelector(':is(input,select).nt');
                  if (a && a.value) out.push([a.value, b ? b.value : null]);});
              return out;}""", ZONE)

    def type_new(p, nm, nt):
        r"""★在【最後那一列空白新列】真打一道。

        ★★不存檔就接著打第二道 ⇒ ★`newseq()` 拿到的還是【同一列】⇒ ★第二道把第一道
          ★蓋掉(★實得:第一次跑量到 `model_ie_process` 0 → **1**,★而兩道都真的打過了)。
        ⇒ ★★空白新列是【存檔後重載才會再長一列】的 —— ★∴ 一道一存。
        """
        sq = newseq(p)
        S3.type_cell(p, ZONE, sq, 'pn', nm)
        S3.type_cell(p, ZONE, sq, 'nt', nt)
        S3.type_cell(p, ZONE, sq, 'ap', 10)

    # ══ 前置 ★真畫面先打【一道】並存起來 ═══════════════════════════════════════
    #   ★★這一道是 E-12 的【D4 基準】:★基準 N0 = 0 的話,「0 → 1」與「這張表本來就空的」
    #     ★分不出來;★∴ 先讓庫裡真的有一道,★E-12 量的才是【這一次存檔】造成的差。
    open_edit(pe)
    S0 = len(db_stages())
    NB = len(db_rows())
    type_new(pe, 'K8五段甲', 30)
    R._save(pe)
    pe.wait_for_timeout(1200)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    N0 = len(db_rows())                             # ★★D4 基準(★要 > 0)
    type_new(pe, 'K8五段乙', 45)                     # ★E-12 要量的就是這一道存不存得進去

    # ══ E-12 ★[存檔] ═════════════════════════════════════════════════════════
    save_ed = vis(pe, '#btn-save')
    open_edit(pm)
    save_mgr = vis(pm, '#btn-save')                 # ★★對照組
    # ★★D5:manager 這一頁在 E-12 與 E-14 兩處是【逐位元相同】的一張圖
    #   ⇒ ★拍兩張的話,★第二張證明不了第一張證不了的事 ⇒ ★只拍一張,★兩處共用。
    _shot_el(pm, 'div.top', 'S14_E-12a_對照組_manager那一頁_存檔鈕與版本下拉都看不到')
    _shot_el(pe, 'div.top', 'S14_E-12b_editor看得到存檔鈕')
    st_save = {}
    try:
        with pe.expect_response(lambda r: '/ie_rows' in r.url, timeout=25000) as rs:
            pe.locator('#btn-save').first.click()
        st_save = {'status': rs.value.status}
    except Exception as ex:
        st_save = {'status': None, 'err': str(ex)[:140]}
    pe.wait_for_timeout(1200)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    N1 = len(db_rows())
    db_after_save = db_rows()
    scr_after_save = scr_nt(pe, None)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-12c_存檔後重載兩道還在')
    ok_e12 = (save_ed and not save_mgr and st_save.get('status') == 200
              and N0 > 0 and N1 == N0 + 1
              and sorted([(r[1], r[2]) for r in db_after_save]) ==
                  sorted([('K8五段甲', 30.0), ('K8五段乙', 45.0)]))

    # ══ E-13 ★[另存新檔] ★命名 ═══════════════════════════════════════════════
    sa_ed = vis(pe, '#btn-save-as')
    sa_mgr = vis(pm, '#btn-save-as')                # ★★對照組
    dlg_shown, st_sa = False, {}
    try:
        pe.locator('#btn-save-as').first.click()
        pe.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
        dlg_shown = True
        _shot_el(pe, '#atlas-dlg', 'S14_E-13a_另存新檔對話框_自己打名字')
        inp = pe.locator('#atlas-dlg-input')
        inp.click()
        pe.keyboard.press('Control+A')
        pe.keyboard.type(NAME, delay=15)            # ★逐字元真打(★不用 fill)
        with pe.expect_response(lambda r: '/ie_stages' in r.url
                                and r.request.method == 'POST', timeout=25000) as rr:
            pe.locator('#atlas-dlg-ok').click()
        st_sa = {'status': rr.value.status, 'body': rr.value.text()[:200]}
    except Exception as ex:
        st_sa = {'status': None, 'err': str(ex)[:140]}
    pe.wait_for_timeout(1500)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    stg = db_stages()
    S1 = len(stg)
    V1 = stg[0][0] if stg else None                 # ★舊那一版
    V2 = stg[-1][0] if stg else None                # ★新那一版
    name_hit = bool(stg) and stg[-1][1] == NAME     # ★★名字是【我打的那幾個字】
    rows_v1 = db_rows(V1)
    rows_v2 = db_rows(V2)
    _shot_el(pe, 'div.top', 'S14_E-13b_另存後下拉多了我命名的那一版')
    ok_e13 = (sa_ed and not sa_mgr and dlg_shown and st_sa.get('status') == 200
              and S1 == S0 + 1 and name_hit
              and len(rows_v1) == N1 and len(rows_v2) == N1 and N1 > 0)

    # ══ E-14 ★版本下拉切換 ═══════════════════════════════════════════════════
    # ★① 看得到(★option 不算「可見」⇒ ★數 option 數,★不用 wait_for_selector)
    try:
        pe.wait_for_function("() => {const s = document.getElementById('stage-sel');"
                             " return s && s.options.length >= 2;}", timeout=10000)
    except Exception:
        pass
    sel_ed, n_opt_ed = vis(pe, '#stage-sel'), n_opt(pe)
    open_edit(pm)
    sel_mgr, n_opt_mgr = vis(pm, '#stage-sel'), n_opt(pm)   # ★★對照組(裁定 1)
    # ★★「★看得見的★可改節點」★才是判準 —— ★藏起來的節點【還在 DOM 裡】,
    #   ★數 DOM 節點會把「藏好了」誤報成「沒藏」(★C-627 狀態欄逐字寫死的量法)。
    nvis_mgr = pm.evaluate(
        "() => Array.from(document.querySelectorAll('#stage-sel'))"
        " .filter(x => x.offsetParent !== null).length")
    # ★★D5:manager 這一頁與 E-12a 那一張★逐位元相同 ⇒ ★不重複拍,★共用 E-12a。

    # ★② ★★先讓兩版【真的不一樣】—— ★不做這一步,切版是恆綠的
    cur = pe.evaluate("() => document.getElementById('stage-sel').value")
    on_v2 = str(cur) == str(V2)
    sq2 = None
    for r in S3.read_zone(pe, ZONE)['rows']:
        if not r['isnew']:
            sq2 = r['seq']
            break
    S3.type_cell(pe, ZONE, sq2, 'nt', 77)
    R._save(pe)
    pe.wait_for_timeout(1200)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    nt_v1_db = sorted([r[1] for r in db_rows(V1)])
    nt_v2_db = sorted([r[1] for r in db_rows(V2)])
    diff_ok = nt_v1_db != nt_v2_db                  # ★★D4:兩版基準真的不同才量得到切版
    scr_on_v2 = scr_nt(pe, None)
    # ★★整頁截(★不是只截表格):★要同時看得到【下拉停在哪一版】與【表格是哪一版的值】——
    #   ★只截表格的話,「切到 V1」與「存檔後留在 V2」會拍出同一張(★第一次跑實得)。
    E.shot(pe, 'S14_E-14b_停在新版_下拉V2_表格77')

    # ★③ ★真用下拉切回【舊那一版】⇒ ★回應帶的 stage_id 就是我選的那一版
    def switch_to(sid):
        try:
            with pe.expect_response(lambda r: ('/api/model/%d/ie?' % MID) in r.url,
                                    timeout=25000) as rp:
                pe.locator('#stage-sel').select_option(str(sid))
            import json as _j
            return _j.loads(rp.value.text()).get('stage_id')
        except Exception as ex:
            return 'ERR:' + str(ex)[:100]

    sid_back = switch_to(V1)
    pe.wait_for_timeout(1200)
    scr_on_v1 = scr_nt(pe, None)
    E.shot(pe, 'S14_E-14c_切到舊版_下拉V1_表格30')
    sid_fwd = switch_to(V2)
    pe.wait_for_timeout(1200)
    scr_back_v2 = scr_nt(pe, None)
    # ★★這一步★不拍(★D5 逐字:「一張截圖要能證明【別的截圖證不了的事】,否則不要拍」)——
    #   ★切回 V2 之後的畫面★本來就該與 E-14b 逐位元相同,★那正是「切回去 = 同一版」的意思;
    #   ★再拍一張只會讓同輪 sha256 相同 +2,★而它★證明不了 E-14b 證不了的事。
    #   ★這一步的證據是【回應帶的 stage_id + 畫面逐格值】,★兩者都在下面的實得欄裡。
    cm.close()
    ce.close()

    def has(scr, v):
        return any(str(x[1]) == str(v) for x in (scr or []))

    ok_e14 = (sel_ed and n_opt_ed >= 2 and not sel_mgr and nvis_mgr == 0
              and diff_ok
              and str(sid_back) == str(V1) and str(sid_fwd) == str(V2)
              and has(scr_on_v1, 30) and not has(scr_on_v1, 77)
              and has(scr_back_v2, 77))

    rec.add('角色editor', 'E-12', '過' if ok_e12 else '不過',
            '★K8 逐字「[存檔]」·★① 看得到:editor `#btn-save` %s;'
            '★★對照組(J-11:manager 不改工序數字;C-323「❌ = 看不到」)⇒ '
            'manager 同一頁 %s(要 False);'
            '★② 按得動:★先存好一道當【D4 基準】(★基準 0 的話,「0 → 1」與'
            '「這張表本來就空的」★分不出來)⇒ 基準 %d 列(★要 > 0)→ 再真打一道 →'
            ' 真按存檔 ⇒ `POST /ie_rows` HTTP %s;'
            '★③ 落地:`model_ie_process` %d → %d(要 %d);'
            '★重載後 DB 逐列 %s;畫面逐列 %s'
            % (save_ed, save_mgr, N0, st_save.get('status'), N0, N1, N0 + 1,
               [(r[1], r[2]) for r in db_after_save], scr_after_save))

    rec.add('角色editor', 'E-13', '過' if ok_e13 else '不過',
            '★K8 逐字「[另存新檔] ★命名」·★判準是【★名字是我打的那幾個字】,'
            '★不是「有多一版」——規格 8-2 逐字「★editor 自己命名,★不是系統流水號」'
            '(★只驗版本數 +1 的話,後端改流水號一樣是綠的);'
            '★① editor `#btn-save-as` %s;★★對照組 manager %s(要 False);'
            '★② 真按 → 對話框 `#atlas-dlg` 出現 %s → ★逐字元真打「%s」→ 確定 ⇒ '
            '`POST /ie_stages` HTTP %s;'
            '★③ 落地:`model_ie_stage` %d → %d(要 %d);'
            '★★庫裡最後一版的 stage_name = 「%s」⇒ 與我打的字相同 %s;'
            '★複製整組:舊版 %d 列 / 新版 %d 列(★D4 基準 %d 列,★不是 0)'
            % (sa_ed, sa_mgr, dlg_shown, NAME, st_sa.get('status'),
               S0, S1, S0 + 1, (stg[-1][1] if stg else None), name_hit,
               len(rows_v1), len(rows_v2), N1))

    rec.add('角色editor', 'E-14', '過' if ok_e14 else '不過',
            '★K8 逐字「版本下拉切換」·★★這一項最容易做成【恆綠】:另存新檔是【整組複製】'
            '⇒ 剛另存完兩版逐格相同,★那時候「切過去」與「根本沒切」★分不出來 ⇒ '
            '★先在新版把一格改成 77,★讓兩版真的不同,★再來回切;'
            '★① editor `#stage-sel` %s、option %d 個(要 ≥2);'
            '★★對照組(裁定 1:版本下拉★不出現在 manager 畫面)⇒ manager 看得到 %s、'
            '★★【看得見的】`#stage-sel` 節點 %d 個(要 0);'
            '★★(★DOM 裡的 option 仍是 %d 個 —— ★藏起來的節點【還在 DOM 裡】,'
            '★∴ 判準用的是 `offsetParent !== null`、★不是 DOM 節點數:'
            '★這是 ★C-627 狀態欄逐字寫死的量法,★數 DOM 節點會把「藏好了」誤報成「沒藏」);'
            '★(★option 在 Playwright 眼中不算可見 ⇒ ★用 `wait_for_function` 數 option 數,'
            '★不得用 `wait_for_selector` —— C-639 實得白等 15 秒);'
            '★★D4 基準:V1(id=%s)的 nt %s / V2(id=%s)的 nt %s ⇒ 兩版真的不同 %s;'
            '★② 真用下拉切到 V1 ⇒ 回應帶的 stage_id = %s(要 %s)、畫面 %s;'
            '★再切回 V2 ⇒ stage_id = %s(要 %s)、畫面 %s ⇒ '
            '★★切到哪一版就看到那一版的值(★不是「切了沒報錯」)'
            % (sel_ed, n_opt_ed, sel_mgr, nvis_mgr, n_opt_mgr,
               V1, nt_v1_db, V2, nt_v2_db, diff_ok,
               sid_back, V1, scr_on_v1, sid_fwd, V2, scr_back_v2))

    out = ['```']
    out.append('★★K8 = 角色 editor(s7ed)· ★第五段前半(E-12 存檔 / E-13 另存命名 / E-14 切版)')
    out.append('')
    out.append('★E-12 [存檔] = %s' % ('過' if ok_e12 else '★不過'))
    out.append('   ★① editor 存檔鈕 %s;★★對照組 manager 同一頁 %s(要 False)'
               % (save_ed, save_mgr))
    out.append('   ★② 先存一道當 D4 基準(%d 列,★要 > 0)→ 再真打一道 → 真按存檔 ⇒ '
               '`POST /ie_rows` HTTP %s' % (N0, st_save.get('status')))
    out.append('   ★③ `model_ie_process` %d → %d(要 %d);重載後 DB %s'
               % (N0, N1, N0 + 1, [(r[1], r[2]) for r in db_after_save]))
    out.append('')
    out.append('★E-13 [另存新檔] 命名 = %s' % ('過' if ok_e13 else '★不過'))
    out.append('   ★★判準是【名字是我打的那幾個字】,不是「有多一版」(規格 8-2:自己命名,'
               '不是系統流水號)')
    out.append('   ★① editor 另存鈕 %s;★★對照組 manager %s(要 False)' % (sa_ed, sa_mgr))
    out.append('   ★② 對話框出現 %s → 逐字元真打「%s」→ 確定 ⇒ HTTP %s'
               % (dlg_shown, NAME, st_sa.get('status')))
    out.append('   ★③ `model_ie_stage` %d → %d;庫裡最後一版名字 =「%s」⇒ 相同 %s'
               % (S0, S1, (stg[-1][1] if stg else None), name_hit))
    out.append('      ★複製整組:舊版 %d 列 / 新版 %d 列(D4 基準 %d 列,不是 0)'
               % (len(rows_v1), len(rows_v2), N1))
    out.append('')
    out.append('★E-14 版本下拉切換 = %s' % ('過' if ok_e14 else '★不過'))
    out.append('   ★★先讓兩版【真的不一樣】(新版改成 77)—— 不做這一步,切版是恆綠的')
    out.append('   ★① editor 下拉 %s / option %d 個;★★對照組(裁定 1)manager 看得到 %s、'
               '★【看得見的】下拉節點 %d 個(要 0)' % (sel_ed, n_opt_ed, sel_mgr, nvis_mgr))
    out.append('      (★DOM 裡的 option 仍是 %d 個 —— 藏起來的節點還在 DOM 裡;'
               '判準用 `offsetParent !== null`,★C-627 逐字的量法)' % n_opt_mgr)
    out.append('   ★★D4:V1(%s)nt %s / V2(%s)nt %s ⇒ 兩版真的不同 %s'
               % (V1, nt_v1_db, V2, nt_v2_db, diff_ok))
    out.append('   ★② 切到 V1 ⇒ 回應 stage_id=%s、畫面 %s' % (sid_back, scr_on_v1))
    out.append('      再切回 V2 ⇒ 回應 stage_id=%s、畫面 %s' % (sid_fwd, scr_back_v2))
    out.append('      (★這一步★不拍截圖:切回去的畫面本來就該與 E-14b 逐位元相同,'
               '★那正是「切回去 = 同一版」的意思;★再拍只會讓同輪 sha256 相同 +2,'
               '★而它證明不了 E-14b 證不了的事 —— ★D5 逐字)')
    out.append('   (★目前停在 V2 %s)' % on_v2)
    out.append('```')
    R.write_result('★角色 editor 五 · K8 第五段前半(存檔/另存命名/切版)', out)
    return 0 if (ok_e12 and ok_e13 and ok_e14) else 1
