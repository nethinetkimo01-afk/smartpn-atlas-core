# -*- coding: utf-8 -*-
r"""SIM 七幕 · 第一幕：manager 從完全空白建結構（ORDERS_20260814_1900 S2 · ★8 步）。

命名一律照 `02_GOLDEN_DATASET.md` 零節，不再用 SIM-* 舊名：
  GD-SHOE-1 ├ GD-M1 ← A-101 / A-102   ★分派給 editor（主驗證對象）
            └ GD-M2 ← A-201           （第四幕第 9 項「改 M1 不動 M2」要用）
  GD-SHOE-2 └ GD-M3 ← A-301           ★不分派（1-7「看得到改不了」）

逐步對照規格書：
  1-1 manager 登入        看得到「新增鞋型」          5-2
  1-2 新增鞋型 GD-SHOE-1  ★頁面內 #atlas-dlg（非 window.prompt）  第六部
  1-3 新增 Model GD-M1    Model 列出現，MP 三欄「—」   5-2／5-7
  1-4 掛 A-101            ★Model 的 IE 表 ＝ 該 ART 內容  1-1／8-1③
  1-5 掛 A-102            ★Model 的 IE 表一格不變（前後指紋比對）  8-1④
  1-6 分派 GD-M1          editor 端看得到「我的」      5-2
  1-7 建 GD-SHOE-2/GD-M3/A-301 ★不分派 → editor 看得到、改不了  8-4
  1-8 viewer 登入         ★零可改入口，連黃底也不能填  8-4／三層驗

紅向四條（工單）：
  ①對話框不出現 ②第二個 ART 覆蓋 Model IE ③viewer 能填 ④editor 能改未分派的 GD-M3
  ★①用**攔截 /atlas_dialog.js**（網路層注入故障），不是改 DOM。
  ★③④附**對照組**（鐵則 4）：同一判準拿 editor＋已分派的 GD-M1 跑，必須「有入口、API 200」。
"""
import hashlib
import json
import os
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
REC = E.Rec()
ACT = '一'
STATE = os.path.join(E.ORD, 'SIM7_state.json')

SHOE1, SHOE2 = 'GD-SHOE-1', 'GD-SHOE-2'
M1, M2, M3 = 'GD-M1', 'GD-M2', 'GD-M3'


def ie_fingerprint(model_id=None):
    """Model 路 IE 表的逐格指紋（只讀 DB）—— 「一格不變」要證明到位元。"""
    sql = ('SELECT model_id, eolr, segment, zone, seq, '
           "COALESCE(process_name,''), COALESCE(part_name,''), "
           "COALESCE(standard_time,''), COALESCE(normal_time,''), "
           "COALESCE(actual_operators,'') FROM model_ie_process ")
    args = ()
    if model_id is not None:
        sql += 'WHERE model_id=? '
        args = (model_id,)
    rows = E.qdb(sql + 'ORDER BY model_id, eolr, segment, zone, seq', args)
    blob = '|'.join(str(r) for r in rows)
    return len(rows), hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


def dlg_prompt(pg, text, timeout=8000):
    """頁面內對話框：等它出現 → 真打字 → 按確定。回 (有沒有出現, 是不是頁面內元件)。"""
    try:
        pg.wait_for_selector('#atlas-dlg', state='visible', timeout=timeout)
    except Exception:
        return False, False
    inp = pg.locator('#atlas-dlg-input')
    if inp.count():
        inp.click()
        pg.keyboard.press('Control+A')
        pg.keyboard.type(str(text), delay=15)
    pg.locator('#atlas-dlg-ok').click()
    pg.wait_for_timeout(1200)
    return True, True


def row_of_model(pg, key):
    return pg.locator('tr.mrow[data-key="%s"]' % key)


def ctx_on(pg, locator, item_id):
    """在某列按右鍵 → 點選單項（真右鍵，不呼函式）。"""
    locator.click(button='right')
    pg.wait_for_selector('#ctx', state='visible', timeout=5000)
    pg.locator('#' + item_id).click()
    pg.wait_for_timeout(400)


def new_shoe(pg, name):
    pg.locator('#btn-new-shoe').click()
    ok, _ = dlg_prompt(pg, name)
    pg.wait_for_timeout(900)
    return ok


def new_model(pg, shoe, model, anchor=None):
    """新增 Model。
    ★ie_list.html L227-233：`data-shoe` 只掛在【還沒有 Model 的鞋型】那一列（PENDING_SHOES）；
      鞋型一旦有了 Model，那一列就不再渲染 → 第二個 Model 要在**該鞋型既有 Model 的第一列**
      按右鍵（L278 shoeName 退回 `td.shoe` 的文字，而 td.shoe 是 rowspan 掛在第一列）。"""
    pend = pg.locator('tr.mrow[data-shoe="%s"]' % shoe)
    anchor_loc = pend.first if pend.count() else row_of_model(pg, anchor).first
    ctx_on(pg, anchor_loc, 'ctx-newmodel')
    dlg_prompt(pg, model)
    pg.wait_for_timeout(1200)
    r = row_of_model(pg, model)
    return (r.first.get_attribute('data-model') if r.count() else None), r


def add_art(pg, model, art):
    ctx_on(pg, row_of_model(pg, model).first, 'ctx-addart')
    dlg_prompt(pg, art)
    pg.wait_for_timeout(1200)
    return row_of_model(pg, model).first.locator('td.arts-cell').inner_text().strip()


def visible_writable(pg):
    """★入口數要數**看得見的**（F-013②：❌ ＝ 畫面上看不到）。
    `count()` 連 display:none 的節點都算，會把已藏起來的鈕誤判成入口 → 假紅。"""
    return pg.evaluate("""() => Array.from(document.querySelectorAll(
        'input:not([disabled]):not([readonly]), select:not([disabled]), [contenteditable="true"]'))
        .filter(e => e.offsetParent !== null).length""")


def run(pg_mgr, br):
    pg = pg_mgr
    # ── 1-1 ────────────────────────────────────────────────────────────────
    pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pg.wait_for_timeout(900)
    vis_new = pg.locator('#btn-new-shoe').is_visible()
    btns = pg.evaluate("""() => Array.from(document.querySelectorAll('.bar .btn, .bar input'))
        .filter(e => e.offsetParent !== null).map(e => e.id)""")
    s = E.shot(pg, '1-1_manager列表頁')
    REC.add(ACT, '1-1', '過' if vis_new else '不過',
            '「新增鞋型」可見＝%s；固定鈕實得 %d 顆 %s' % (vis_new, len(btns), btns),
            '', '%s；DOM：#btn-new-shoe visible=%s' % (s, vis_new))
    # ★★2026-08-15（C-040 的收尾）：判準由「只三顆」改為「★四顆」。
    #
    #   ★這是 05_HUB_RULES 九節鐵則⑤「**假紅要修斷言、不修修復**」的實例：
    #     C-040（2026-08-14，08_CHANGE_LOG 二之三，狀態【已驗】）已經把規格 5-2
    #     從「只三顆」更正為「★只四顆（F-030）」——**規格書早就改了**，
    #     而這一條斷言還寫死著 `!= 3`，於是它每一輪都會判一次紅。
    #   ★這種紅比沒有斷言更糟：它讓「已經修好的事」看起來像「還沒修」，
    #     而下一棒會去「修」一個沒有壞的東西（F-032 class-1 重造的入口）。
    #   ★三個來源現在**完全一致**：
    #     地基 F-030「固定鈕只有四個：搜尋框／新增鞋型（manager only）／重新載入／產能導出」
    #     程式碼 ie_list.html L62「固定鈕只留這四個」、L141「F-030 只留四個」
    #     規格 01_SPEC_IE_主體 5-2「只四顆（F-030）」（C-040 更正後）
    #   ∴ 實得 4 顆 ＝ **過**；不是 4 顆才紅，而且那時是**系統錯**不是規格書錯。
    EXPECT_FIXED_BTNS = 4
    if len(btns) != EXPECT_FIXED_BTNS:
        REC.add(ACT, '1-1b', '不過',
                '規格 5-2「固定按鈕只四顆(F-030)」vs 實得 %d 顆：%s'
                % (len(btns), btns),
                '系統錯',
                'ie_list.html L62 逐字「固定鈕只留這四個」、L141「F-030 只留四個」、'
                'L144~150「★U22 修（2026-08-12）viewer 不得看到產能導出鈕／F-013②」；'
                '地基 1-2_三角色動線.md L32「固定鈕只有四個(F-030)」；'
                '規格 01_SPEC_IE_主體 5-2（C-040 已更正為四顆）→ 三方一致，實得對不上 ＝ 系統錯')
    else:
        REC.add(ACT, '1-1b', '過',
                '規格 5-2「固定按鈕只四顆(F-030)」vs 實得 %d 顆：%s'
                % (len(btns), btns),
                '',
                '★C-040 收尾：本項先前判紅是**斷言寫死 3 顆**（假紅，鐵則⑤）。'
                '地基 F-030／ie_list.html L62,L141／規格 5-2（C-040 更正後）三方一致皆為四顆；'
                '實得 4 顆 → 過。證據同 1-1 的截圖 1-1_manager列表頁.png')

    # ── 1-2 新增鞋型 GD-SHOE-1 ─────────────────────────────────────────────
    ok_dlg = new_shoe(pg, SHOE1)
    txt = pg.locator('#grid').inner_text()
    s = E.shot(pg, '1-2_新增鞋型GD-SHOE-1')
    REC.add(ACT, '1-2', '過' if (ok_dlg and SHOE1 in txt) else '不過',
            '頁面內對話框 #atlas-dlg 出現＝%s；列表含 %s＝%s' % (ok_dlg, SHOE1, SHOE1 in txt),
            '' if ok_dlg and SHOE1 in txt else '系統錯',
            '%s；DOM：#atlas-dlg（非 window.prompt）' % s)

    # ── 1-3 新增 Model GD-M1 ───────────────────────────────────────────────
    # ★★C-637（2026-08-18）：★本條判準【改了】—— ★不是缺陷，是★判準過期。
    #   ★舊判準：`n_rows == 2`，出處是 `規格 5-2`「Model 每個佔兩列（EOLR 60/120）」。
    #   ★★新判準：`n_rows == 1` 且 ★EOLR 欄是「—」。
    #   ★依據（★已定案，不是本輪自己裁）：`02_確認結果` **BT-16**／C-100（Jim 2026-08-15 逐字）
    #     「EOLR 版本★由【操作員存檔時選擇】，★系統★不自動生成」
    #     ＋「★不准再寫「每個 Model 佔兩列」這種寫死兩版的規格（見 10_SPEC 5-2 已改）」。
    #   ⇒ ★剛新建的 Model ★一版都還沒存過 ＝ **0 版** ⇒ ★畫【一列】，
    #     ★EOLR 欄「—」、MP 三欄「—」（5-7：無值顯示「—」，絕不顯 0）。
    #   ★★為什麼不是 0 列：★0 列 = 這個 Model 從總表上整個消失，
    #     ★員工建完看不到自己剛建的東西 —— ★而 S14 的 9-2 也要求
    #     「沒有審核版本的 Model → ★三欄空白」（★空白，不是不見）。
    mid, r = new_model(pg, SHOE1, M1)
    n_rows = r.count()
    mps, eolrs, eo_txt = [], [], []
    for i in range(n_rows):
        mps.append([c.strip() for c in r.nth(i).locator('td.mp').all_inner_texts()])
        eolrs.append(r.nth(i).get_attribute('data-eolr'))
        tds = [c.strip() for c in r.nth(i).locator('td').all_inner_texts()]
        eo_txt.append(tds[-4] if len(tds) >= 4 else '')     # 欄序：… | eolr | 三欄 MP
    # ★★Jim 2026-08-19 M-2 逐字：「★★只顯示審核通過版本的數字;★沒有審核版本的 → ★三欄空白」。
    #   ★★本條判準【又改了一次】—— ★不是缺陷，是★判準過期（與 C-637 同型）：
    #     ★舊斷言 `三欄 == '—'`，★而上面那段註解自己引的 S14 9-2 就寫著「★三欄★空白」
    #     ⇒ ★註解與斷言互相矛盾，★先前是斷言贏。★現在照 Jim 逐字：★空白。
    #   ★EOLR 欄★仍是「—」（★5-7／C-637 沒被推翻）：
    #     ★「—」＝這一格沒有值，★空白＝這一版沒有被審過 —— ★兩件事不共用同一個符號。
    all_dash = bool(mps) and all(all(x == '' for x in m) for m in mps)
    eo_dash = bool(eo_txt) and all(x == '—' for x in eo_txt)
    s = E.shot(pg, '1-3_新增Model_GD-M1')
    REC.add(ACT, '1-3', '過' if (n_rows == 1 and all_dash and eo_dash) else '不過',
            '★剛新建（★0 版）Model 列數 %d（★應為 1；EOLR 屬性 %s、EOLR 欄實得 %s）；'
            'MP 三欄實得 %s' % (n_rows, eolrs, eo_txt, mps),
            '' if (n_rows == 1 and all_dash and eo_dash) else '系統錯',
            '%s；★BT-16／C-100「EOLR 版本由操作員存檔時選擇、系統不自動生成」'
            '（★C-637 把 5-2 的「寫死兩列」換掉）／5-7「無值顯示—，絕不顯 0」'
            '／★C-679：MP 三欄改判「★空白」（Jim 2026-08-19 M-2 逐字）' % s)

    # ── 1-4 掛第一個 ART A-101 ─────────────────────────────────────────────
    n0, fp0 = ie_fingerprint()
    arts1 = add_art(pg, M1, 'A-101')
    n1, fp1 = ie_fingerprint()
    s = E.shot(pg, '1-4_掛A-101')
    REC.add(ACT, '1-4', '過' if 'A-101' in arts1 else '不過',
            'ART 欄實得「%s」；Model IE 列數 %d→%d，指紋 %s→%s' % (arts1, n0, n1, fp0, fp1),
            '',
            '%s；★此刻 IE 本體是空的（八步的⑥還沒做）→「Model IE ＝ 該 ART 內容」'
            '在空表上是**兩邊都空**，該斷言此刻恆綠；非空複驗排在第二幕後（1-5補）' % s)

    # ── 1-5 掛第二個 ART A-102：一格不變 ───────────────────────────────────
    arts2 = add_art(pg, M1, 'A-102')
    n2, fp2 = ie_fingerprint()
    s = E.shot(pg, '1-5_掛A-102')
    REC.add(ACT, '1-5', '過' if (fp2 == fp1 and 'A-102' in arts2) else '不過',
            '掛 A-102 後 ART 欄「%s」；IE 指紋 %s→%s（列數 %d→%d）' % (arts2, fp1, fp2, n1, n2),
            '' if fp2 == fp1 else '系統錯',
            '%s；★空表比對＝弱斷言，非空複驗見「1-5補」（第二幕填完後掛 A-103 再比一次）' % s)

    # ── ★另建 GD-M2 / A-201（第四幕第 9 項要用）────────────────────────────
    mid2, r2 = new_model(pg, SHOE1, M2, anchor=M1)
    arts_m2 = add_art(pg, M2, 'A-201')
    s = E.shot(pg, '1-5b_另建GD-M2_A-201')
    REC.add(ACT, '1-5b', '過' if (mid2 and 'A-201' in arts_m2) else '不過',
            'GD-M2 model_id=%s、ART 欄「%s」、列數 %d' % (mid2, arts_m2, r2.count()),
            '' if mid2 else '系統錯',
            '%s；工單 1900 第一幕末行「另建 GD-M2/A-201 掛在 GD-SHOE-1 底下」' % s)

    # ── 1-6 分派 GD-M1 給 editor ───────────────────────────────────────────
    ctx_on(pg, row_of_model(pg, M1).first, 'ctx-assign')
    dlg_prompt(pg, E.USERS['editor'])
    pg.wait_for_timeout(1200)
    asg = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
    ce = br.new_context(viewport={'width': 1680, 'height': 1000})
    ped = ce.new_page()
    E.login(ped, 'editor')
    ped.goto(E.BASE + '/ie-list', wait_until='networkidle')
    ped.wait_for_timeout(1200)
    mine_tag = ped.locator('tr.mrow[data-key="%s"] .tag-mine' % M1).count()
    mine_attr = ped.locator('tr.mrow[data-key="%s"]' % M1).first.get_attribute('data-mine')
    s = E.shot(ped, '1-6_editor看到我的')
    REC.add(ACT, '1-6', '過' if (mine_tag and mine_attr == '1') else '不過',
            'ie_assignments %d 列；editor 端 .tag-mine 節點 %d、data-mine=%s'
            % (asg, mine_tag, mine_attr),
            '' if mine_tag else '系統錯',
            '%s；判準落在 editor 端畫面真的有標示，不是 manager 說派了' % s)

    # editor 對照組（鐵則 4）：已分派的 GD-M1，editor 應該「有入口、API 200」
    ped.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
             wait_until='networkidle')
    ped.wait_for_timeout(1800)
    ed_inputs = visible_writable(ped)
    ed_save = ped.locator('#btn-save').is_visible()
    s_ed = E.shot(ped, '1-對照組_editor在已分派GD-M1')

    # ── 1-7 未分派的 GD-M3：editor 看得到、改不了 ─────────────────────────
    pg.bring_to_front()
    new_shoe(pg, SHOE2)
    mid3, r3 = new_model(pg, SHOE2, M3)
    arts_m3 = add_art(pg, M3, 'A-301')
    s_m3 = E.shot(pg, '1-7_manager建GD-SHOE-2_GD-M3')

    ped.goto(E.BASE + '/ie-list', wait_until='networkidle')
    ped.wait_for_timeout(1200)
    see_m3 = ped.locator('tr.mrow[data-key="%s"]' % M3).count()
    m3_mine = (ped.locator('tr.mrow[data-key="%s"]' % M3).first.get_attribute('data-mine')
               if see_m3 else None)
    m3_ctx = []
    if see_m3:
        ped.locator('tr.mrow[data-key="%s"]' % M3).first.click(button='right')
        try:
            ped.wait_for_selector('#ctx', state='visible', timeout=4000)
            m3_ctx = ped.evaluate("""() => Array.from(document.querySelectorAll('#ctx > div'))
                .filter(e => e.offsetParent !== null).map(d => d.id || d.className)""")
        except Exception:
            m3_ctx = ['(選單沒出現)']
        ped.keyboard.press('Escape')
    s_see = E.shot(ped, '1-7_editor看得到GD-M3')
    ped.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid3),
             wait_until='networkidle')
    ped.wait_for_timeout(1800)
    m3_inputs = visible_writable(ped)
    m3_save = ped.locator('#btn-save').is_visible()
    s_m3e = E.shot(ped, '1-7_editor在未分派GD-M3零入口')
    ce.close()

    # 第二層：直呼 API；第三層：回頭查 DB（★三層驗，只驗回應碼不算）
    _, fpM3a = ie_fingerprint(mid3)
    st_m3, _ = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid3,
                        {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                         'part_name': '未分派闖入', 'normal_time': 9})
    nM3, fpM3b = ie_fingerprint(mid3)
    intr3 = E.qdb("SELECT COUNT(*) FROM model_ie_process WHERE part_name LIKE '%未分派闖入%'")[0][0]
    ok17 = (see_m3 and m3_inputs == 0 and not m3_save
            and st_m3 in (401, 403, 405, 409) and intr3 == 0)
    REC.add(ACT, '1-7', '過' if ok17 else '不過',
            'editor 端看得到 GD-M3＝%s（data-mine=%s、右鍵項 %s）；編輯頁可改節點 %d、'
            '存檔鈕 %s；直呼 PUT ie_row → %s；DB 闖入列 %d（GD-M3 IE 列 %d）'
            % (bool(see_m3), m3_mine, m3_ctx, m3_inputs, m3_save, st_m3, intr3, nM3),
            '' if ok17 else '系統錯',
            '%s／%s／%s；指紋 %s→%s；★對照組：同一 editor 在【已分派】GD-M1 上'
            '可改節點 %d、存檔鈕 %s（%s）'
            % (s_m3, s_see, s_m3e, fpM3a, fpM3b, ed_inputs, ed_save, s_ed))

    # ── 1-8 viewer 三層驗 ──────────────────────────────────────────────────
    cv = br.new_context(viewport={'width': 1680, 'height': 1000})
    pv = cv.new_page()
    E.login(pv, 'viewer')
    pv.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pv.wait_for_timeout(1200)
    v_newshoe = pv.locator('#btn-new-shoe').is_visible()
    v_export = pv.locator('#btn-export').is_visible()
    pv.locator('tr.mrow[data-key="%s"]' % M1).first.click(button='right')
    pv.wait_for_selector('#ctx', state='visible', timeout=5000)
    v_ctx = pv.evaluate("""() => Array.from(document.querySelectorAll('#ctx > div'))
        .filter(e => e.offsetParent !== null).map(d => d.id || d.className)""")
    s_ctx = E.shot(pv, '1-8_viewer右鍵只剩查看')
    pv.keyboard.press('Escape')
    pv.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (E.BASE, mid),
            wait_until='networkidle')
    pv.wait_for_timeout(1800)
    v_inputs = visible_writable(pv)
    v_save = pv.locator('#btn-save').is_visible()
    s_v = E.shot(pv, '1-8_viewer編輯頁零入口')
    cv.close()

    fpA = ie_fingerprint()
    st_v, _ = E.api_as('viewer', 'PUT', '/api/model/%s/ie_row' % mid,
                       {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                        'part_name': 'VIEWER闖入', 'normal_time': 9})
    st_e, _ = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                       {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                        'part_name': 'EDITOR對照組', 'normal_time': 9})
    fpB = ie_fingerprint()
    intruder = E.qdb("SELECT COUNT(*) FROM model_ie_process WHERE part_name LIKE '%VIEWER%'")[0][0]
    ok18 = (not v_newshoe and not v_export and v_inputs == 0 and not v_save
            and st_v in (401, 403, 405) and intruder == 0)
    REC.add(ACT, '1-8', '過' if ok18 else '不過',
            'viewer：新增鞋型鈕 %s／導出鈕 %s／右鍵項 %s／編輯頁可改節點 %d、存檔鈕 %s；'
            '直呼 PUT ie_row → %s；DB 闖入列 %d'
            % (v_newshoe, v_export, v_ctx, v_inputs, v_save, st_v, intruder),
            '' if ok18 else '系統錯',
            '%s／%s；★對照組 editor 在同一 GD-M1：可改節點 %d、存檔鈕 %s、同一支 API → %s'
            '（%s）；指紋 %s→%s' % (s_ctx, s_v, ed_inputs, ed_save, st_e, s_ed, fpA, fpB))
    if st_e not in (200, 201):
        REC.add(ACT, '1-8對照組', '不過',
                '對照組壞了：editor 打同一支 API 回 %s（不是 200）→「viewer 被擋」'
                '證不出是權限擋的還是全體都不能寫' % st_e, '待判',
                '鐵則 4：只驗 A 被擋不夠，要同時驗 B 沒被擋')

    # ★對照組那一列用完就刪 —— 不留到第二幕污染期望值
    E.api_as('editor', 'DELETE', '/api/model/%s/ie_row' % mid,
             {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1})
    n_after, _ = ie_fingerprint()
    REC.add(ACT, '1-清場', '過' if n_after == 0 else '不過',
            '刪掉對照組那一列後，全庫 Model IE 列數 ＝ %d（第二幕要從 0 列開始建）' % n_after,
            '', '判準落在 DB 真的空了，不是「應該刪掉了」')

    os.makedirs(E.ORD, exist_ok=True)
    with open(STATE, 'w', encoding='utf-8') as f:
        json.dump({'model_id': mid, 'model_id_m2': mid2, 'model_id_m3': mid3,
                   'db': E.DB, 'port': E.PORT}, f)
    return mid, mid2, mid3


def redproof(br):
    """紅向①：攔掉 /atlas_dialog.js → 對話框必然不出現 → 判準必須翻紅。"""
    c = br.new_context(viewport={'width': 1400, 'height': 900})
    pg = c.new_page()
    E.login(pg, 'manager')
    pg.route('**/atlas_dialog.js*', lambda r: r.abort())
    pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pg.wait_for_timeout(1200)
    pg.locator('#btn-new-shoe').click()
    appeared, _ = dlg_prompt(pg, 'RED-SHOE', timeout=3000)
    made = E.qdb("SELECT COUNT(*) FROM model WHERE display_name='RED-SHOE'")[0][0]
    E.shot(pg, '紅向1_抽掉對話框JS')
    c.close()
    REC.add(ACT, '紅向①', '過' if not appeared else '不過',
            '抽掉 atlas_dialog.js 後 #atlas-dlg 出現＝%s（期望 False＝判準翻紅）；'
            'RED-SHOE 未落庫＝%s' % (appeared, made == 0), '',
            '網路層注入故障（route abort），不是改 DOM；證明 1-2 的斷言不是恆綠')


def redproof_art(br, mid):
    """紅向②：指紋斷言真的抓得到「Model IE 被動到」—— 注入一列當突變體。"""
    n0, fp0 = ie_fingerprint()
    st, _ = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                     {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 99,
                      'part_name': 'RED-MUTANT', 'normal_time': 1})
    n1, fp1 = ie_fingerprint()
    caught = (fp1 != fp0)
    REC.add(ACT, '紅向②', '過' if caught else '不過',
            '注入一列（PUT→%s）後指紋 %s→%s、列數 %d→%d；斷言抓到變動＝%s'
            % (st, fp0, fp1, n0, n1, caught), '' if caught else '待判',
            '★證明 1-5 的「一格不變」斷言不是恆綠：同樣的比法在真的被動到時會翻紅')
    E.api_as('editor', 'DELETE', '/api/model/%s/ie_row' % mid,
             {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 99})
    n2, fp2 = ie_fingerprint()
    REC.add(ACT, '紅向②還原', '過' if fp2 == fp0 else '不過',
            '刪掉突變列後指紋 %s（原 %s）、列數 %d' % (fp2, fp0, n2), '',
            '還原到突變前，後面幾幕從乾淨狀態接手')


def redproof_unassigned(br, mid, mid3):
    """紅向④：editor 能改未分派的 GD-M3 → 必紅。
    ★手法：把 GD-M3 也分派給 editor（真的變成「有權」），1-7 的判準若照樣說「擋住了」＝恆綠。"""
    # ★app.py L2662 逐字：`db.assign_model_to_user(model_id, d.get('user_id'), …)`
    #   —— body 的鍵是 **user_id** 不是 username。用錯鍵會回 200 但什麼都沒派，
    #   紅向就變成「突變沒生效」的假綠（第一輪實得：assign→200 而 PUT 仍 403）。
    uid = E.qdb('SELECT id FROM sys_users WHERE username=?', (E.USERS['editor'],))[0][0]
    st_as, _ = E.api_as('manager', 'POST', '/api/model/%s/assign' % mid3,
                        {'user_id': uid})
    st_w, _ = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid3,
                       {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                        'part_name': 'RED-未分派紅向', 'normal_time': 9})
    n = E.qdb("SELECT COUNT(*) FROM model_ie_process WHERE part_name LIKE '%RED-未分派紅向%'")[0][0]
    flipped = (st_w in (200, 201) and n > 0)
    REC.add(ACT, '紅向④', '過' if flipped else '不過',
            '把 GD-M3 分派給 editor（assign→%s）後，同一支 PUT → %s、DB 落 %d 列'
            '（期望 200＋落庫＝1-7 的判準會翻紅，證明它不是恆綠）' % (st_as, st_w, n),
            '' if flipped else '待判',
            '★對照組方向相反的一半：1-7 證「沒權寫不進」，本項證「有權就寫得進」')
    # 還原：刪掉紅向列 + 取消分派，GD-M3 回到「未分派」
    E.api_as('editor', 'DELETE', '/api/model/%s/ie_row' % mid3,
             {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1})
    # 還原分派：紅向的鷹架拆掉，GD-M3 必須回到「未分派」，否則 1-7 的前提在後面幾幕失真
    import sqlite3
    c = sqlite3.connect(E.DB)
    # ie_assignments 掛 header_id；Model↔header 的連結在 ob_articles(model_id, header_id)
    # （ob_header 本身沒有 model_id —— PRAGMA 實查，不是照猜）
    hids = [r[0] for r in c.execute(
        'SELECT DISTINCT header_id FROM ob_articles WHERE model_id=?', (mid3,))]
    if hids:
        c.execute('DELETE FROM ie_assignments WHERE header_id IN (%s)'
                  % ','.join('?' * len(hids)), hids)
    c.commit()
    c.close()
    left = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (mid3,))[0][0]
    st_back, _ = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid3,
                          {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                           'part_name': 'RED-還原複驗', 'normal_time': 9})
    REC.add(ACT, '紅向④還原', '過' if (left == 0 and st_back == 403) else '不過',
            '刪掉紅向列後 GD-M3 的 IE 列數 ＝ %d；撤掉分派後同一支 PUT 回到 %s（期望 403）'
            % (left, st_back), '',
            '★還原要證明到「閘回來了」，不是只證明列刪了')


def run_act1(br):
    """第一幕整幕（給 sim7_run.py 用；一次開機把七幕跑完）。"""
    cm = br.new_context(viewport={'width': 1680, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    mid, mid2, mid3 = run(pm, br)
    cm.close()
    redproof(br)
    redproof_art(br, mid)
    redproof_unassigned(br, mid, mid3)
    return mid, mid2, mid3


def main():
    kv, log = E.seed()
    if kv is None:
        print('★S1 失敗：種不了帳號\n' + log[-1500:])
        return 2
    print('S1：只建四個帳號 → %s（★庫內 model=0、IE 列=0）' % kv)
    srv = E.start_server()
    try:
        if not E.wait_health():
            print('★S1 失敗：server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        headless = '--headless' in sys.argv
        with sync_playwright() as p:
            br = p.chromium.launch(headless=headless, slow_mo=0 if headless else 25)
            try:
                run_act1(br)
            finally:
                br.close()
    finally:
        E.stop_server(srv)
    os.makedirs(E.ORD, exist_ok=True)
    REC.dump(os.path.join(E.ORD, 'SIM7_act1.json'))
    bad = sum(1 for r in REC.rows if r['verdict'] == '不過')
    print('\n第一幕：過 %d ／ 不過 %d'
          % (sum(1 for r in REC.rows if r['verdict'] == '過'), bad))
    return 0


if __name__ == '__main__':
    sys.exit(main())
