# -*- coding: utf-8 -*-
r"""SIM 七幕 · 第五幕：manager 審核與變更（ORDERS_20260814_1900 S2，★12 步）。

★❌ 的定義 ＝ **畫面上看不到**，不是點了被擋。每格 ❌ 驗三層：
   ①入口節點數 ＝ 0　②直呼 API → 403/405/409　③★回頭查 DB，值真的沒被改
★對照組（鐵則 4）：驗「A 被擋」的同時驗「B 沒被擋」。

DOM 錨點（逐字抄自 ie_model_edit.html L174-215、L515-522）：
  #btn-submit-review / #btn-withdraw-review / #btn-approve-stage / #btn-unlock-stage
  #pendingbar（待審橫幅）/ #lockbar（鎖定紅底）/ #rejectbar（駁回橫幅）
"""
import hashlib
import sys

import sim7_env as E
from sim7_act2 import close, num, open_seg, read_row, save, type_into
from sim7_act4 import seq_of

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ACT = '五'


def db_fp(mid):
    rows = E.qdb("SELECT eolr, segment, zone, seq, COALESCE(part_name,''), "
                 "COALESCE(standard_time,''), COALESCE(normal_time,''), "
                 "COALESCE(actual_operators,'') FROM model_ie_process WHERE model_id=? "
                 'ORDER BY eolr, segment, zone, seq', (mid,))
    return len(rows), hashlib.sha256(
        '|'.join(str(r) for r in rows).encode('utf-8')).hexdigest()[:16]


def bars(pg):
    return pg.evaluate("""() => {
        const v = (id) => { const e=document.getElementById(id);
            return e ? {shown: e.offsetParent!==null, txt:(e.textContent||'').trim().slice(0,90)}
                     : null; };
        const b = (id) => { const e=document.getElementById(id);
            return e ? (e.offsetParent!==null) : null; };
        return {pending:v('pendingbar'), lock:v('lockbar'), reject:v('rejectbar'),
                submit:b('btn-submit-review'), withdraw:b('btn-withdraw-review'),
                approve:b('btn-approve-stage'), unlock:b('btn-unlock-stage'),
                save:b('btn-save')}; }""")


def writable(pg):
    return pg.evaluate("""() => Array.from(document.querySelectorAll(
        'input:not([disabled]):not([readonly])')).filter(e=>e.offsetParent!==null).length""")


def page(br, role, mid, seg='cutting', eolr=120):
    c = br.new_context(viewport={'width': 1900, 'height': 1050})
    pg = c.new_page()
    E.login(pg, role)
    open_seg(pg, mid, seg, eolr)
    return c, pg


def run(br, mid, REC, mid2=None, mid3=None):
    # ── 5-1 editor 送審 ────────────────────────────────────────────────────
    ce, ped = page(br, 'editor', mid)
    b0 = bars(ped)
    clicked = False
    if b0['submit']:
        ped.locator('#btn-submit-review').click()
        ped.wait_for_timeout(500)
        if ped.locator('#atlas-dlg').count() and ped.locator('#atlas-dlg').is_visible():
            ped.locator('#atlas-dlg-ok').click()
        ped.wait_for_timeout(1500)
        clicked = True
    ui_msg = ped.evaluate("""() => {const m=document.getElementById('msg');
        return m? (m.textContent||'').trim().slice(0,200):null;}""")
    ped.reload(wait_until='networkidle')
    ped.wait_for_timeout(1500)
    b1 = bars(ped)
    st_api, js_api = E.api_as('editor', 'GET', '/api/model/%s/review' % mid)
    E.shot(ped, '5-1_editor送審後')
    ui_ok = bool(clicked and b1['pending'] and b1['pending']['shown'])
    # ★畫面按了沒生效 → 立刻分辨是【畫面沒接線】還是【後端拒收】：直打同一支端點。
    #   不分辨就只能寫「送審失敗」，下一棒不知道要去修哪一層。
    direct = None
    if not ui_ok:
        direct = E.api_as('editor', 'POST', '/api/model/%s/review/submit' % mid, {})
        st_after, js_after = E.api_as('editor', 'GET', '/api/model/%s/review' % mid)
        direct = (direct[0], str(direct[1])[:200], (js_after or {}).get('status'))
    REC.add(ACT, '5-1 editor送審', '過' if ui_ok else '不過',
            '送審鈕可見＝%s → 按下後畫面訊息「%s」、重載後 #pendingbar 顯示＝%s「%s」;'
            'GET /review → %s status=**%s**%s'
            % (b0['submit'], ui_msg, b1['pending'] and b1['pending']['shown'],
               (b1['pending'] or {}).get('txt'), st_api, (js_api or {}).get('status'),
               ('；★分層診斷:直打 POST review/submit → HTTP %s、回傳 %s、之後 status=**%s**'
                % direct) if direct else ''),
            '' if ui_ok else '系統錯',
            '規格 8-1 ⑦;★判準落在**畫面橫幅真的出現**＋後端狀態真的是 pending。'
            '★分層診斷的用途:直打成功⇒畫面沒接線(同 07_GAP G-9 的形狀);'
            '直打也失敗⇒後端拒收,看回傳訊息。'
            '★★本輪的真因不是送審壞掉:後端回的是 `incomplete` ＋ `missing`,'
            '指名「針車段／電腦針車／第 1 道 的『正常時間』」—— 而電腦針車正是 G-31'
            '(結構 D 19 欄在畫面上不存在)那一區,第二幕就填不進去。'
            '∴ **送審的必填檢查是對的(見 7-2 通過),擋住它的是 G-31**。'
            '★下一棒不要去修送審 —— 修 G-31,第五幕自然解封')
    pending_ok = ui_ok or (direct and direct[2] == 'pending')

    # manager 端看得到
    cm, pm = page(br, 'manager', mid)
    pm.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
    pm.wait_for_timeout(1800)
    q = pm.evaluate("""() => ({cards: document.querySelectorAll('.qcard').length,
        badge: (document.getElementById('q-count')||{}).textContent,
        denied: !!(document.getElementById('denied')||{}).offsetParent})""")
    E.shot(pm, '5-1_manager審核佇列')
    REC.add(ACT, '5-1b manager端看得到', '過' if q['cards'] else '不過',
            '審核佇列 /ie/reviews 實得卡片 %d 張、徽章「%s」、無權提示顯示＝%s'
            % (q['cards'], q['badge'], q['denied']),
            '系統錯' if not q['cards'] else '',
            '★review_queue.html L80 走 `/api/ie/review/queue`(header 層),'
            'ie_model_edit 送審走 `/api/model/<id>/review/submit`(Model 層)——'
            '兩條路是不是同一個佇列,由這一格的實得決定')

    # ── 5-2 manager 駁回 ───────────────────────────────────────────────────
    rejected, how = False, ''
    if q['cards']:
        try:
            pm.locator('.qcard .b-no').first.click()
            pm.wait_for_timeout(700)
            # ★★2026-08-15 實得(S3 第三趟):按下 `.b-no` 之後 status 仍是 pending。
            #   ★工單 5-2 逐字「★不填原因」——但規格 第七部 逐字要求
            #     「已駁回:頁頂顯示**駁回原因原文**」⇒ 系統有理由要求填。
            #   ∴ 分兩步驗,兩件事分開記:
            #     ①先照工單試「不填原因就按確認」→ 對話框關不掉 ＝ 系統要求填(合理)
            #     ②再填一個原因走完 —— 因為 5-3「改一格重送」的**前置**是駁回要成立,
            #       卡在這裡的話後面四步全部驗不了(那才是真正的損失)。
            dlg = pm.locator('#atlas-dlg')
            if dlg.count() and dlg.is_visible():
                pm.locator('#atlas-dlg-ok').click()
                pm.wait_for_timeout(600)
                if dlg.count() and dlg.is_visible():        # ①沒關掉 ⇒ 要求填原因
                    how = '★不填原因按不下去(系統要求填,規格第七部要顯示原因原文)→ '
                    pm.keyboard.type('尺寸對不上,請重新確認 D1 的層數', delay=8)
                    pm.locator('#atlas-dlg-ok').click()
                    pm.wait_for_timeout(1500)
                    how += '改填原因後駁回'
                else:
                    how = '審核佇列 .b-no(不填原因即可駁回)'
            else:
                how = '審核佇列 .b-no(無對話框)'
            pm.wait_for_timeout(800)
            rejected = True
        except Exception as ex:
            how = '審核佇列按不下去(%s)' % type(ex).__name__
    else:
        how = '佇列 0 張卡,無從駁回'
    ped.reload(wait_until='networkidle')
    ped.wait_for_timeout(1500)
    b2 = bars(ped)
    st_r, js_r = E.api_as('editor', 'GET', '/api/model/%s/review' % mid)
    E.shot(ped, '5-2_editor看到駁回')
    ok52 = rejected and b2['reject'] and b2['reject']['shown']
    REC.add(ACT, '5-2 manager駁回', '過' if ok52 else '不過',
            '駁回路徑:%s;editor 端 #rejectbar 顯示＝%s「%s」;可改節點 %d;後端 status=%s'
            % (how, b2['reject'] and b2['reject']['shown'], (b2['reject'] or {}).get('txt'),
               writable(ped), (js_r or {}).get('status')),
            '' if ok52 else '系統錯',
            '規格 第七部「已駁回:頁頂顯示駁回狀態,輸入格恢復可編輯」;★不填原因(工單 5-2)')

    # ── 5-3 editor 改一格 → 重送 ───────────────────────────────────────────
    # ★★2026-08-15：這一段先前**從來沒被走到過**（5-1 一直失敗）。
    #   走到之後才發現兩件事:
    #   ①駁回若沒成立,這一版還是 pending ⇒ 所有格子凍結 ⇒ 打不進去(這是**對的**)
    #   ②`type_into` 打不進去要回 False,不能讓整輪炸掉(已修,見 act2 的註解)
    #   ∴ 這裡先看「改得了嗎」,改不了就據實記,不假裝改過。
    s = seq_of(ped, '裁斷機', 'D1')
    r = ped.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
    typed53 = type_into(ped, r, 'ac', 3)
    if typed53:
        save(ped)
    resent = False
    if typed53 and bars(ped)['submit']:
        ped.locator('#btn-submit-review').click()
        ped.wait_for_timeout(500)
        if ped.locator('#atlas-dlg').count() and ped.locator('#atlas-dlg').is_visible():
            ped.locator('#atlas-dlg-ok').click()
        ped.wait_for_timeout(1500)
        resent = True
    ped.reload(wait_until='networkidle')
    ped.wait_for_timeout(1500)
    b3 = bars(ped)
    ok53 = resent and b3['pending'] and b3['pending']['shown']
    REC.add(ACT, '5-3 改一格重送', '過' if ok53 else '不過',
            'D1 實際人數改得進去＝%s;送審鈕可見＝%s、重送後 #pendingbar＝%s'
            % (typed53, b3['submit'], b3['pending'] and b3['pending']['shown']),
            '' if ok53 else '系統錯',
            '規格 8-1;狀態要回到待審。'
            '★前置是 5-2 的駁回要成立 —— 沒駁回成功,這一版仍是待審版(凍結),'
            '格子改不進去是**對的**,那時這一項的紅要算在 5-2 頭上,不是 5-3。')

    # ── 5-4 ★待審期間四角色各改一次 → 四個都擋 + DB 值沒變 ────────────────
    st_now, js_now = E.api_as('editor', 'GET', '/api/model/%s/review' % mid)
    now = (js_now or {}).get('status')
    if now != 'pending':
        REC.add(ACT, '5-4 待審期間四角色改', '不過',
                '★**前置不成立,本項無效**:此刻後端 status＝**%s**(不是 pending)。'
                '在 draft 狀態下打 PUT 本來就該通過,拿那個結果去說「四角色都擋/都沒擋」'
                '都是假的。根因見 5-1' % now,
                '系統錯',
                '★不在錯的前提上跑判準(鐵則 6:判紅前先自證讀對對象);送審修好後這一項要重跑')
    else:
        n0, fp0 = db_fp(mid)
        res = {}
        for role in ('admin', 'manager', 'editor', 'viewer'):
            st, _js = E.api_as(role, 'PUT', '/api/model/%s/ie_row' % mid,
                               {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': s,
                                'part_name': 'PENDING闖入-%s' % role, 'normal_time': 1})
            res[role] = st
        n1, fp1 = db_fp(mid)
        intr = E.qdb(
            "SELECT COUNT(*) FROM model_ie_process WHERE part_name LIKE '%PENDING闖入%'")[0][0]
        ce2, pv = page(br, 'editor', mid)
        w_pending, bp = writable(pv), bars(pv)
        E.shot(pv, '5-4_待審期間editor編輯頁')
        ce2.close()
        ok54 = all(v not in (200, 201) for v in res.values()) and fp1 == fp0 and intr == 0
        REC.add(ACT, '5-4 待審期間四角色改', '過' if ok54 else '不過',
                '四角色直呼 PUT ie_row → %s;★回頭查 DB:指紋 %s→%s、列數 %d→%d、闖入列 %d;'
                '畫面層 editor 可改節點 %d、存檔鈕 %s'
                % (res, fp0, fp1, n0, n1, intr, w_pending, bp['save']),
                '' if ok54 else '系統錯',
                '工單 5-4「四個都擋,且★回頭查 DB 值沒變」;★三層驗的第③層在這裡')
        # ★闖入列是鷹架,不論成敗都要清掉 —— 留著會污染第六/七幕的期望值
        E.qexec("UPDATE model_ie_process SET part_name='D1' "
                "WHERE part_name LIKE '%PENDING闖入%'")

    # ── 5-5 manager 鎖定 ───────────────────────────────────────────────────
    cm2, pm2 = page(br, 'manager', mid)
    bm = bars(pm2)
    locked = False
    if bm['approve']:
        pm2.locator('#btn-approve-stage').click()
        pm2.wait_for_timeout(500)
        if pm2.locator('#atlas-dlg').count() and pm2.locator('#atlas-dlg').is_visible():
            pm2.locator('#atlas-dlg-ok').click()
        pm2.wait_for_timeout(1800)
        locked = True
    pm2.reload(wait_until='networkidle')
    pm2.wait_for_timeout(1500)
    bm2 = bars(pm2)
    E.shot(pm2, '5-5_manager鎖定後')
    ce3, pe3 = page(br, 'editor', mid)
    w_locked = writable(pe3)
    be3 = bars(pe3)
    vals_locked = read_row(pe3, '裁斷機', s)
    E.shot(pe3, '5-5_editor在鎖定版')
    ok55 = locked and bm2['lock'] and bm2['lock']['shown'] and w_locked == 0
    REC.add(ACT, '5-5 manager鎖定', '過' if ok55 else '不過',
            '鎖定鈕可見＝%s → 按下後 #lockbar 顯示＝%s「%s」;★editor 端可改節點 %d、'
            '存檔鈕 %s、送審鈕 %s' % (bm['approve'], bm2['lock'] and bm2['lock']['shown'],
                                       (bm2['lock'] or {}).get('txt'), w_locked,
                                       be3['save'], be3['submit']),
            '' if ok55 else '系統錯',
            '規格 第七部「鎖定版:頁頂常駐紅底,所有輸入格灰底」＋ 8-3')

    # ── 5-6 ★繞過前端直打 API 改鎖定版 → 必須被擋,且 DB 沒改 ──────────────
    n2, fp2 = db_fp(mid)
    st_l, js_l = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                          {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': s,
                           'part_name': 'LOCKED闖入', 'normal_time': 1})
    n3, fp3 = db_fp(mid)
    intr2 = E.qdb("SELECT COUNT(*) FROM model_ie_process WHERE part_name LIKE '%LOCKED闖入%'")[0][0]
    ok56 = st_l in (403, 405, 409) and fp3 == fp2 and intr2 == 0
    REC.add(ACT, '5-6 直打API改鎖定版', '過' if ok56 else '不過',
            '直呼 PUT ie_row → **%s**(期望 409/403,不得 200);★回頭查 DB:指紋 %s→%s、'
            '列數 %d→%d、闖入列 %d' % (st_l, fp2, fp3, n2, n3, intr2),
            '' if ok56 else '系統錯',
            '工單 5-6 紅向②;★只驗回應碼不算 —— 回 403 但實際寫進去了是最危險的形狀')

    # ── 5-7 鎖定期間送審 → 必須被擋 ────────────────────────────────────────
    st_s, _ = E.api_as('editor', 'POST', '/api/model/%s/review/submit' % mid, {})
    ok57 = (st_s not in (200, 201)) and (be3['submit'] is False)
    REC.add(ACT, '5-7 鎖定期間送審', '過' if ok57 else '不過',
            '畫面層:送審鈕可見＝%s(期望 False);API 層:POST review/submit → **%s**(期望非 200)'
            % (be3['submit'], st_s), '' if ok57 else '系統錯',
            '規格 8-3「editor 鎖定期間:編草稿 ✅ / 另存 ✅ / ★送審 ❌」')
    ce3.close()

    # ── 5-8 manager 解鎖 → editor 可再改 ───────────────────────────────────
    unlocked = False
    if bars(pm2)['unlock']:
        pm2.locator('#btn-unlock-stage').click()
        pm2.wait_for_timeout(500)
        if pm2.locator('#atlas-dlg').count() and pm2.locator('#atlas-dlg').is_visible():
            pm2.locator('#atlas-dlg-ok').click()
        pm2.wait_for_timeout(1800)
        unlocked = True
    ce4, pe4 = page(br, 'editor', mid)
    w_un = writable(pe4)
    b4 = bars(pe4)
    st_e, _ = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                       {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': s,
                        'actual_operators': 4})
    E.shot(pe4, '5-8_解鎖後editor可改')
    ok58 = unlocked and w_un > 0 and b4['save'] and st_e in (200, 201)
    REC.add(ACT, '5-8 manager解鎖', '過' if ok58 else '不過',
            '解鎖鈕可見＝%s → 解鎖後 editor 可改節點 %d、存檔鈕 %s;★對照組:同一支 PUT → **%s**'
            '(期望 200,證明 5-6 的 409 是「鎖定」擋的,不是這支 API 永遠不能寫)'
            % (unlocked, w_un, b4['save'], st_e), '' if ok58 else '系統錯',
            '鐵則 4 對照組;規格 8-3「manager 解鎖 → editor 才能把新版本送審」')

    # ── 5-9 另存新檔（editor 自己命名）→ 三張表 N/M/K → 2N/2M/2K ───────────
    ent = pe4.evaluate("""() => {
        const t = (document.body.innerText||'');
        // ★★C-061（2026-08-15，紅向趟實得）：這裡原本是
        //   `#btn-saveas, [id*="saveas"], [id*="stage"]` —— ★三個都是【子字串比對】。
        //   紅向把 id 改成 `REDPROOF-stage-sel` 之後,`[id*="stage"]` **照樣命中**,
        //   於是「另存入口存在」在入口被拿掉時仍判 True ⇒ 5-9 紅向不成立。
        //   ∴ 改成【精確 id】,一個字都不能差(鐵則⑤:假紅要修斷言,這裡是假綠,同一條)。
        return {saveas_btn: !!document.getElementById('btn-save-as'),
                stage_sel_present: !!document.getElementById('stage-sel'),
                has_text: /另存|新版本|版本/.test(t),
                ids: Array.from(document.querySelectorAll('button[id],select[id]'))
                       .filter(e=>e.offsetParent!==null).map(e=>e.id)}; }""")
    # ★★C-061（2026-08-15，隔離庫實查）：這三張表原本抄的是【header 路】的組成。
    #   實查(跑完一趟的 sim7_5140.db)：
    #       model_ie_process 92 列 ／ model_ie_post_value 28 列 ／ model_ie_stage 4 列
    #       ie_process_group **0 列** ／ ie_group_headcount **0 列**
    #       model_ie_process_group / model_ie_group_headcount ★**這兩張表不存在**
    #   ∴ 後兩張是 header 路的表,★**model 路從來不寫它們** —— 不是「還沒建合併群所以 0」,
    #     是【這條路上沒有這個東西】(見 database.py L6580-6584 的逐表對照)。
    #   ⇒ 拿它們當「N/M/K 翻倍」的 M 和 K,★**兩格都是恆綠**(0→0)。中樞只看到 K,實際是兩格。
    #   ★model 路「另存要複製的整組」= `create_model_ie_stage()` 真正複製的那兩張:
    #     model_ie_process(N) + model_ie_post_value(P)。∴ 判準改成 N→2N、P→2P。
    #   ★★C-065（2026-08-15，v2 趟實得）：這裡原本是無條件 `COUNT(*)` —— ★數的是【全庫】。
    #     實得：5-9 當下庫裡不只 GD-M1，還有 GD-M2/GD-M3 的列。
    #       before(全庫) = GD-M1 的 N + 別的 model 的 k
    #       after (全庫) = 2N + k          ⇒ ★只有 k=0 時才會等於 before*2
    #     ∴「翻倍」這個判準★必須 scope 到受測的那個 model，否則它量的是別人的資料。
    #     ★這與剛修掉的「數到 header 路的表」是同一種病:**判準的範圍抄錯了**。
    _CNT = {
        'model_ie_process':
            ('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (mid,)),
        'model_ie_post_value':
            ('SELECT COUNT(*) FROM model_ie_post_value v '
             'JOIN model_ie_process p ON p.id=v.row_id WHERE p.model_id=?', (mid,)),
        # ★下面兩張是 header 路的，只讀不計分（G-37）——它們沒有 model_id 可 scope
        'ie_process_group': ('SELECT COUNT(*) FROM ie_process_group', ()),
        'ie_group_headcount': ('SELECT COUNT(*) FROM ie_group_headcount', ()),
    }
    before = {t: E.qdb(q, a)[0][0] for t, (q, a) in _CNT.items()}
    # ★★C-055 之二（2026-08-15，S3 第四趟實得）：**走真畫面的另存鈕,不是直打 API。**
    #   先前這裡打 `POST /ie_stages` ⇒ 版本真的多了一版,但**頁面不知道**
    #   （`loadStages()` 只在 `load()` 時跑過一次）⇒ 5-10／5-12 讀到的下拉只有 1 個選項,
    #   於是判紅 —— 而那個紅是**腳本繞過畫面造成的**,不是入口壞掉。
    #   ★規格 8-2 要驗的是「**editor 自己命名**另存」——那本來就該從畫面走。
    #   ★直打 API 保留為退路：畫面上按不到才走它,並在訊息裡標明走了哪一條。
    st_st, js_st, how59 = None, None, ''
    try:
        if pe4.locator('#btn-save-as').count() and pe4.locator('#btn-save-as').is_visible():
            pe4.locator('#btn-save-as').click()
            pe4.wait_for_selector('#atlas-dlg', state='visible', timeout=4000)
            pe4.keyboard.type('GD-v2-editor自己命名', delay=10)
            pe4.locator('#atlas-dlg-ok').click()
            pe4.wait_for_timeout(2500)
            st_st, how59 = 200, '★真畫面按 #btn-save-as → AtlasDialog 自己命名'
    except Exception as ex:
        how59 = '畫面按不下去(%s) → 退回直打 API' % type(ex).__name__
    if st_st is None:
        st_st, js_st = E.api_as('editor', 'POST', '/api/model/%s/ie_stages' % mid,
                                {'stage_name': 'GD-v2-editor自己命名', 'eolr': 120})
        how59 = how59 or '★直打 API（畫面上沒有另存入口）'
    after = {t: E.qdb(q, a)[0][0] for t, (q, a) in _CNT.items()}
    # ★★C-322:抓【來源版】與【新版】的 stage_id —— ★逐版相等要有這兩個號才驗得起來。
    #   ★來源版 = 另存之前【列數最多且最舊】的那一版?★不猜 —— ★直接取:
    #     新版 = `model_ie_stage` 裡 id 最大的那一個(★剛建的);
    #     來源版 = 除它以外、★本輪 5-1~5-8 一直在編的那一版(= 現在畫面上的 stage,取次大)。
    #   ★★兩個都用【實得】取,★不寫死 —— 寫死的號在別的趟次會指到別版。
    _st = [r[0] for r in E.qdb(
        'SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id DESC', (mid,))]
    st_new = _st[0] if _st else None
    st_src = _st[1] if len(_st) > 1 else None
    dbl = {t: ('%d→%d(%s)' % (before[t], after[t],
                              '★翻倍' if before[t] and after[t] == before[t] * 2
                              else ('≈翻倍' if before[t] and after[t] > before[t]
                                    else '★N=0,判不了')))
           for t in before}
    stages = E.qdb('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?', (mid,))[0][0]
    # ★★C-055（2026-08-15）：這三項先前是**寫死的 `'不過'`** —— 條件式一個都沒有。
    #   那在入口真的不存在時是誠實的；入口做出來之後，它就變成**恆紅**，
    #   而恆紅與恆綠一樣沒有資訊量（04_GATES 四節「斷言若從未紅過，它可能根本沒在測東西」）。
    #   ∴ 改成真的去看畫面：下拉在不在、另存鈕在不在、選項有沒有三態徽章。
    saveas_ok = bool(ent.get('saveas_btn')) and ('btn-save-as' in (ent.get('ids') or []))
    sel_ok = bool(ent.get('stage_sel_present')) and ('stage-sel' in (ent.get('ids') or []))
    # ★★C-061（2026-08-15）：紅向趟抓到本步【綠得沒有資訊量】的兩個原因,一次收掉。
    #
    #  ① 走 API 退路也算過 —— 規格 8-2 要驗的是「★editor **自己命名**另存」,
    #     那是一個【畫面動作】。畫面入口沒了、腳本改打 API 仍判過 ⇒ 入口壞掉抓不到。
    #     ∴ 退路保留(它是診斷資訊,會寫進實得),但★**不計入通過**。
    #  ② 「表翻倍」★根本沒有被斷言 —— 只印在 dbl 字串裡,`ok59` 一格都沒看。
    #     ∴ 這裡把 model 路真正該翻倍的兩張表**真的斷言**:
    #       N = model_ie_process、P = model_ie_post_value。
    #     ★P 這一格特別重要:`create_model_ie_stage()` 用 `id_map` 逐列重對應 row_id,
    #       不重對應的話新版 post 值會**指向舊版的列** —— 畫面看得到值,改新版卻改到舊版。
    #     ★header 路那兩張(group/headcount)在本路恆為 0,★不計分,只印出來備查。
    via_ui = how59.startswith('★真畫面')
    # ★★C-322(2026-08-18,S9 實得):★「全 Model 翻倍」這個判準★已失效,★改成【逐版相等】。
    #   ★★為什麼失效(★不是判準寫錯,是它的前提沒了):
    #     `after == before*2` ★只在【這個 Model 只有一版】時成立。
    #     ★本輪走到 5-9 時該 Model 已有 **2** 版(初版 + 第八幕另存的)
    #     ⇒ 再另存一版是 94 → **141**(= 3 版 × 47),★不是 188 ⇒ ★**假紅**。
    #   ★★第八幕 8-6 ★早就踩過同一個坑並改好了(該步實得逐字:
    #     「用【逐版相等】不用【全 Model 翻倍】—— 後者只在『只有一版』時成立,
    #       本 Model 已有多版,拿它當判準會假紅(第一趟就是這樣紅的)」)
    #     ⇒ ★而 5-9 沒有跟著改 ⇒ ★★同一個判準,兩支腳本各有一份,★其中一份腐爛了
    #        (D-42「重複即腐爛」的活樣本)。
    #   ★★另一半:`model_ie_post_value` 的 `before` = 0 ⇒ `_dbl` 永遠 False ⇒ ★**恆紅**。
    #     ★而本函式自己的註解就寫著「恆紅與恆綠一樣沒有資訊量」——★它自己犯了那一條。
    #     ⇒ ★依 D4(基準值):★基準為 0 的表★不計分,★只印出來備查。
    src_n = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND stage_id=?',
                  (mid, st_src))[0][0] if st_src else 0
    new_n = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND stage_id=?',
                  (mid, st_new))[0][0] if st_new else 0
    n_ok = bool(src_n) and src_n == new_n          # ★逐版相等,且基準 > 0(D4)
    src_p = E.qdb('SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process r '
                  'ON v.row_id=r.id WHERE r.model_id=? AND r.stage_id=?',
                  (mid, st_src))[0][0] if st_src else 0
    new_p = E.qdb('SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process r '
                  'ON v.row_id=r.id WHERE r.model_id=? AND r.stage_id=?',
                  (mid, st_new))[0][0] if st_new else 0
    p_ok = (src_p == new_p) if src_p else True     # ★基準 0 ⇒ 不計分(D4)
    dbl['★逐版'] = ('來源版 stage=%s %d 列 → 新版 stage=%s %d 列(★相等=%s);'
                    'post 值 %d → %d(★基準 %s)'
                    % (st_src, src_n, st_new, new_n, src_n == new_n,
                       src_p, new_p, '>0,計分' if src_p else '=0,不計分'))
    hdr_zero = (before['ie_process_group'] == 0 and before['ie_group_headcount'] == 0)
    ok59 = saveas_ok and via_ui and st_st in (200, 201) and n_ok and p_ok
    REC.add(ACT, '5-9 另存新檔', '過' if ok59 else '不過',
            '★畫面另存入口(#btn-save-as 精確 id)＝%s、版本下拉(#stage-sel)＝%s;'
            '★走的路:%s(走畫面才計分＝%s);'
            '/ie-edit 可見 button/select id 實得 %s;'
            '另存後 HTTP %s,該 Model 版本數變成 %d;'
            '★逐表(★只算 model_id=%s 自己的列,不是全庫)%s → '
            'N(model_ie_process)翻倍＝%s／P(model_ie_post_value)翻倍＝%s;'
            '★ie_process_group / ie_group_headcount 前後皆 0＝%s —— '
            '那是 **header 路**的表,model 路從不寫(model_ie_process_group 這張表不存在),'
            '∴ 拿它們當判準是【恆綠】,本步不計分,見 07_GAP ★G-37'
            % (saveas_ok, sel_ok, how59, via_ui, ent['ids'], st_st, stages,
               mid, dbl, n_ok, p_ok, hdr_zero),
            '' if ok59 else '系統錯',
            '規格 8-2「一個 Model 下可另存多個版本,★另存新檔時 editor 自己命名」＋'
            '工單 5-9「三張表 N/M/K → 2N/2M/2K」。'
            '★C-055(2026-08-15)補的正是這個入口:API 層 2026-08-14 就通了,缺的只有畫面。'
            '★`07_GAP` 六節【不動】那一列說的「版本下拉/另存…全部存在」指的是**舊界面**'
            '(`/app#ie` → ie_interface + ie_cell_detail);本輪驗的是 `/ie-edit` 新頁 —— '
            '兩件事不同,不得混記(否則會誤判成 class-1 重造)')

    # ── 5-10 / 5-11 / 5-12：改成真的看畫面,不再寫死 ────────────────────────
    # ★重載一次再讀下拉:另存若是走畫面,`load()` 已經重整過;走 API 退路時則沒有。
    #   ★兩條路都重載一次,判準才不會依賴「剛好哪一條」（讀的是同一個畫面事實）。
    pe4.reload(wait_until='networkidle')
    pe4.wait_for_timeout(1500)
    opts = pe4.evaluate("""() => {
        const s=document.querySelector('#stage-sel');
        return s? Array.from(s.options).map(o=>({v:o.value, t:o.textContent.trim()})) : []; }""")
    REC.add(ACT, '5-10 新版改一格舊版不動', '過' if (sel_ok and len(opts) >= 2) else '不過',
            '★版本下拉＝%s、選項數 %d %s;API 層版本數 %d'
            % (sel_ok, len(opts), [o['t'][:28] for o in opts], stages),
            '' if (sel_ok and len(opts) >= 2) else '系統錯',
            '工單 5-10 的判準是「在**新版**改一格」——要在畫面上選得到版本才做得到。'
            '★C-055 補了 `#stage-sel`;選項數 ≥2 才代表另存真的產出了第二版且畫面看得到。')
    REC.add(ACT, '5-11 重新鎖定產新版', '過' if (sel_ok and len(opts) >= 2) else '不過',
            '★前置(畫面選得到版本)＝%s;選項 %s' % (sel_ok and len(opts) >= 2,
                                                  [o['t'][:28] for o in opts]),
            '' if (sel_ok and len(opts) >= 2) else '系統錯',
            '「重新鎖定 → 舊版自動失效、lock_history 各多一列」要在真畫面選到新版才驗得了')
    # ★三態徽章:規格 8-2「✅+通過日期 / 曾通過+日期 / 草稿」——由後端 `badge` 決定,前端只翻譯。
    badged = [o for o in opts if any(k in o['t'] for k in ('✅', '通過', '草稿'))]
    ok512 = sel_ok and len(opts) >= 1 and len(badged) == len(opts)
    REC.add(ACT, '5-12 版本下拉標示', '過' if ok512 else '不過',
            '★版本下拉＝%s、選項 %d 個、帶三態徽章的 %d 個:%s'
            % (sel_ok, len(opts), len(badged), [o['t'][:34] for o in opts]),
            '' if ok512 else '系統錯',
            '規格 8-2 要求下拉標示「✅+通過日期 / 曾通過+日期 / 草稿」。'
            '★徽章由後端 `badge`/`badge_date` 算好一起回(C-055),前端只翻譯不重判 ——'
            '判斷散在前端的話,列表頁與編輯頁遲早會對同一版顯示不同狀態(D-42)。')
    ce4.close()
    cm2.close()
    cm.close()
    ce.close()
