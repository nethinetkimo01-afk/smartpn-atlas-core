# -*- coding: utf-8 -*-
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2】7-1「標時 0 → 生産目標 —」中涉及生産目標的部分(歷史腳本,不再當回歸判準;不刪檔、斷言未改)
r"""SIM 七幕 · 第七幕：邊界與異常（ORDERS_20260814_1900 S2，★8 項）。

判準＝`01_SPEC_IE_主體.md` 9-4（C-035 併入後的 7-1~7-8）。
★每一項驗完還原；★每個「擋下」都驗到 DB（只驗回應碼不算）。
"""
import hashlib
import sys

import sim7_env as E
from sim7_act2 import close, num, open_seg, read_row, save, type_into
from sim7_act4 import clear_cell, seq_of

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ACT = '七'


def db_fp(mid):
    rows = E.qdb("SELECT eolr, segment, zone, seq, COALESCE(part_name,''), "
                 "COALESCE(standard_time,''), COALESCE(normal_time,''), "
                 "COALESCE(allowance_pct,''), COALESCE(actual_operators,'') "
                 'FROM model_ie_process WHERE model_id=? ORDER BY eolr, segment, zone, seq',
                 (mid,))
    return len(rows), hashlib.sha256(
        '|'.join(str(r) for r in rows).encode('utf-8')).hexdigest()[:16]


def page(br, role, mid, seg='cutting'):
    c = br.new_context(viewport={'width': 1900, 'height': 1050})
    pg = c.new_page()
    E.login(pg, role)
    open_seg(pg, mid, seg)
    return c, pg


def msg_of(pg):
    return pg.evaluate("""() => {
        const m=document.getElementById('msg');
        const b=document.getElementById('badnote');
        return {msg: m? (m.textContent||'').trim().slice(0,220):null,
                bad: b && b.offsetParent!==null ? (b.textContent||'').trim().slice(0,220):null,
                marked: document.querySelectorAll(':is(input,select).bad').length}; }""")


def run(br, mid, REC, mid2=None, mid3=None):
    c, pg = page(br, 'editor', mid)
    try:
        s = seq_of(pg, '裁斷機', 'D1')
        r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)

        # ── 7-1 標時填 0 → 生產目標「—」,不除以 0、不填 0 ──────────────
        # ★裁斷機的標時是公式欄(灰底),0 要從源頭欄造:片數填 0 → 標時 0
        b = read_row(pg, '裁斷機', s) or {}
        type_into(pg, r, 'qty', 0)
        pg.wait_for_timeout(400)
        a = read_row(pg, '裁斷機', s) or {}
        st0, tg0 = a.get('st-out'), a.get('tg-out')
        ok71 = (num(st0) in (0, None)) and str(tg0).strip() in ('—', '', '-')
        REC.add(ACT, '7-1 標時0→生產目標—', '過' if ok71 else '不過',
                '片數填 0 → 標時實得「%s」、生產目標實得「%s」(期望「—」,★不得是 0、'
                '不得是 Infinity/NaN)' % (st0, tg0), '' if ok71 else '系統錯',
                '規格 2-1 #7／5-7「無值顯示—,★絕不顯 0」;★顯 0 會一路加進小計與滿載率,'
                '看起來完全正常')
        type_into(pg, r, 'qty', 12)
        save(pg)

        # ── 7-3 負數 / 文字 / 全形數字 / 超長字串 ──────────────────────────
        cases = [('負數', 'nt', '-5'), ('文字', 'nt', 'abc'),
                 ('全形數字', 'nt', '１２３'), ('超長字串', 'part', 'X' * 300)]
        n0, fp0 = db_fp(mid)
        got = []
        # ★順序不可換:seq 要在**該段的頁籤已經打開之後**才讀得到。
        #   第一輪把 seq_of 寫在 open_seg 之前 → 主流那張表根本不在 DOM 上 → s2=None
        #   → 之後每一格都讀回 None、DB 查詢回 []，整項變成假紅（鐵則 6）。
        open_seg(pg, mid, 'stitching')
        s2 = seq_of(pg, '主流', 'S1')
        r2 = pg.locator('table.zt[data-zone="主流"] tr[data-seq="%s"]' % s2)
        for label, cls, val in cases:
            type_into(pg, r2, cls, val)
            save(pg)
            m = msg_of(pg)
            v = (read_row(pg, '主流', s2) or {}).get(cls)
            got.append('%s→畫面值「%s」/訊息「%s」/紅框 %d 格'
                       % (label, str(v)[:40], (m['msg'] or m['bad'] or '')[:60], m['marked']))
            # 還原
            type_into(pg, r2, 'nt', 25)
            type_into(pg, r2, 'part', '') if cls == 'part' else None
            save(pg)
        n1, fp1 = db_fp(mid)
        st_neg, js_neg = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                                  {'eolr': 120, 'segment': 'stitching', 'zone': '主流',
                                   'seq': s2, 'normal_time': -5})
        # ★同一道在庫裡每個版本各一列 → 只讀第一列會讀到舊版,值當然沒變 = 假綠。
        #   判準改成【全庫有沒有任何一列是負的】,與版本無關。
        neg_rows = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE normal_time<0')[0][0]
        blocked_at_data = (neg_rows == 0)
        ok73 = blocked_at_data and st_neg not in (200, 201)
        REC.add(ACT, '7-3 負數/文字/全形/超長', '過' if ok73 else '不過',
                '畫面層:%s;API 層 PUT normal_time=-5 → HTTP **%s**、回傳 %s;'
                '★回頭查 DB:全庫 normal_time<0 的列 ＝ **%d**(期望 0)'
                % ('；'.join(got), st_neg, str(js_neg)[:160], neg_rows),
                '' if ok73 else '系統錯',
                '規格 9-4 7-3「擋下,錯誤訊息人看得懂,★非堆疊訊息」。'
                '★三種數值錯誤(負數/文字/全形)畫面層**擋得很準**:指名到「第 N 道:欄名」、'
                '附實得值、還給了修法(全形那則叫人切半形),紅框 1 格 —— 這正是規格要的形狀。'
                '★本項若不過,不過在**兩件事**:①超長字串(300 字)畫面回「已儲存」＝沒擋'
                '②API 層回 HTTP 200 而資料其實沒寫進去 —— 資料是安全的,但**回應碼在說謊**,'
                '任何照回應碼判斷的呼叫端都會以為存好了')

        # ── 7-4 兩個 editor 同時改同一列 → base_row_version 樂觀鎖 409 ─────
        st_get, js_get = E.api_as(
            'editor', 'GET', '/api/model/%s/ie?eolr=120&segment=stitching' % mid)

        def find_rv(o, want_zone='主流'):
            """★回應結構是分區→道的巢狀,不是平面 rows —— 遞迴找那一道的 row_version。
            第一輪硬讀 `js['rows']` 拿到 None,兩次 PUT 都不帶版本戳 →
            後到者當然 200(app.py L2901-2903 明寫「不帶＝沿用舊行為」)→ 假紅。"""
            if isinstance(o, dict):
                if o.get('zone') == want_zone and 'row_version' in o:
                    return o.get('row_version')
                if 'row_version' in o and str(o.get('process_name') or
                                              o.get('part_name') or '') == 'S1':
                    return o.get('row_version')
                for v in o.values():
                    r = find_rv(v, want_zone)
                    if r is not None:
                        return r
            elif isinstance(o, list):
                for v in o:
                    r = find_rv(v, want_zone)
                    if r is not None:
                        return r
            return None

        rv = find_rv(js_get)
        stA, jsA = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                            {'eolr': 120, 'segment': 'stitching', 'zone': '主流', 'seq': s2,
                             'normal_time': 31, 'base_row_version': rv})
        stB, jsB = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                            {'eolr': 120, 'segment': 'stitching', 'zone': '主流', 'seq': s2,
                             'normal_time': 32, 'base_row_version': rv})
        # ★讀【有效版本】那一列(stage_id 最大的),不是隨便第一列 —— 第一列可能是舊版
        cur = E.qdb('SELECT normal_time, stage_id FROM model_ie_process WHERE model_id=? '
                    'AND eolr=120 AND zone=? AND seq=? ORDER BY stage_id DESC LIMIT 1',
                    (mid, '主流', s2))
        ok74 = (stA in (200, 201)) and (stB == 409) and cur and close(num(cur[0][0]), 31)
        REC.add(ACT, '7-4 兩editor同改同一列', '過' if ok74 else '不過',
                '取到 base_row_version＝%s;先到者 PUT(31) → **%s**、後到者拿同一個版本戳 '
                'PUT(32) → **%s**(期望 409);★回頭查 DB【有效版本】那一列 normal_time＝%s'
                '(stage_id=%s;期望 31 ＝ 先到者的值,證明後到者沒有覆蓋)'
                % (rv, stA, stB, cur and cur[0][0], cur and cur[0][1]),
                '' if ok74 else '系統錯',
                '規格 9-4 7-4;app.py L2901-2903 逐字「前端讀到這一道時的 row_version…'
                '★不帶＝沿用舊行為(後到者覆蓋)」→ ★所以這一項一定要**帶**版本戳才驗得到')
        type_into(pg, r2, 'nt', 25)
        save(pg)

        # ── 7-5 存檔中途斷線 → 整筆 rollback,fault_at=N → DB 0 列變動 ─────
        n2, fp2 = db_fp(mid)
        st_f, js_f = E.api_as('editor', 'POST', '/api/model/%s/ie_rows' % mid,
                              {'eolr': 120, 'segment': 'stitching',
                               'rows': [{'zone': '主流', 'seq': s2, 'normal_time': 77},
                                        {'zone': '支流', 'seq': 1, 'normal_time': 88},
                                        {'zone': '折边', 'seq': 1, 'normal_time': 99}],
                               'fault_at': 2})
        n3, fp3 = db_fp(mid)
        ok75 = (st_f not in (200, 201)) and fp3 == fp2 and n3 == n2
        REC.add(ACT, '7-5 存檔中途斷線', '過' if ok75 else '不過',
                '整批 3 列 + `fault_at=2` → HTTP **%s**;★回頭查 DB:指紋 %s→%s、列數 %d→%d'
                '(期望**完全不變**)' % (st_f, fp2, fp3, n2, n3),
                '' if ok75 else '系統錯',
                '規格 9-4 7-5「★整筆 rollback,庫內零殘留」;故障注入靠 server 端 '
                '`ATLAS_ALLOW_FAULT_INJECT=1`(app.py L2929-2931,正式現場不設)')

        # ── 7-7 連點兩次存檔 → 只寫一次,DB 不得兩筆 ───────────────────────
        open_seg(pg, mid, 'cutting')
        s3 = seq_of(pg, '裁斷機', 'D1')
        r3 = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s3)
        type_into(pg, r3, 'ac', 6)
        n4, _ = db_fp(mid)
        # ★同一 (model,eolr,zone,seq) 在庫裡本來就可能有多列 —— 那是**不同版本(stage_id)**,
        #   不是重複列(第五幕 5-9 的另存新檔就會多一份)。第一輪拿「該道列數 == 1」當判準,
        #   在有兩個版本之後必然翻紅 → 假紅。改成比【同一版本內、連點前後】的差值。
        dup_before = E.qdb(
            'SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND eolr=120 '
            'AND zone=? AND seq=?', (mid, '裁斷機', s3))[0][0]
        btn = pg.locator('#btn-save')
        btn.click()
        second_err = ''
        try:
            btn.click(timeout=1200)          # ★不等它 disable，立刻再點一次
        except Exception as ex:
            second_err = type(ex).__name__
        pg.wait_for_timeout(2500)
        n5, _ = db_fp(mid)
        dup = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND eolr=120 '
                    'AND zone=? AND seq=?', (mid, '裁斷機', s3))[0][0]
        stages = E.qdb('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=?', (mid,))[0][0]
        ok77 = (n5 == n4) and (dup == dup_before)
        REC.add(ACT, '7-7 連點兩次存檔', '過' if ok77 else '不過',
                '連點兩次(第二次%s);★回頭查 DB:總列數 %d→%d(期望不變)、該道列數 %d→**%d**'
                '(期望不變;★該 Model 現有 %d 個版本,所以同一道本來就有多列)'
                % (('被擋:' + second_err) if second_err else '真的點到了',
                   n4, n5, dup_before, dup, stages),
                '' if ok77 else '系統錯',
                '規格 9-4 7-7;ie_model_edit.html L1483-1486「存檔鈕轉 disabled ＋ 文字改儲存中」'
                '★判準落在 DB 只有一筆,不是「鈕有沒有變灰」')
        clear_cell(pg, r3, 'ac')
        save(pg)

        # ── 7-6 切越文 → 欄位標題/工序名/機種名/對話框/錯誤訊息 全越文 ────
        lang = pg.evaluate("""() => {
            const box=document.getElementById('langbox');
            return box? Array.from(box.querySelectorAll('button,a,span'))
                .map(e=>({id:e.id||'', t:(e.textContent||'').trim()})).filter(x=>x.t):[]; }""")
        switched = False
        for sel in ('#lang-vi', '[data-lang="vi"]', 'text=VI', 'text=vi'):
            try:
                loc = pg.locator(sel)
                if loc.count():
                    loc.first.click(timeout=2500)
                    switched = True
                    break
            except Exception:
                continue
        pg.wait_for_timeout(1500)
        after_lang = pg.evaluate("""() => {
            const ths=Array.from(document.querySelectorAll('table.zt thead th'))
                .map(e=>(e.textContent||'').trim()).filter(x=>x).slice(0,14);
            const btn=(id)=>{const e=document.getElementById(id);return e?(e.textContent||'').trim():null;};
            return {ths: ths, save: btn('btn-save'), back: btn('btn-back'),
                    lang: localStorage.getItem('ie_lang')}; }""")
        # ★規格 5-8 最後一行逐字:「無 vi 值 → **降級顯示 zh 並標示**(如淡色括號),不空白」。
        #   ∴ 帶著 `(zh)` 標記的中文**是規格要求的正確行為**,不是沒翻譯。
        #   第一輪把它們一起算成「還剩幾個漢字」→ 把合規行為判成紅(鐵則 5:假紅修斷言)。
        def has_han(t):
            return any('一' <= ch <= '鿿' for ch in t)
        marked = [t for t in after_lang['ths'] if has_han(t) and '(zh)' in t]
        unmarked = [t for t in after_lang['ths'] if has_han(t) and '(zh)' not in t]
        E.shot(pg, '7-6_切越文')
        ok76 = switched and not unmarked
        REC.add(ACT, '7-6 切越文', '過' if ok76 else '不過',
                '語言列實得 %s;切 VI＝%s、localStorage ie_lang＝%s(★持久化成立);'
                '切換後表頭前 14 個 th＝%s;★**未翻譯且未標示**的有 **%d** 個 %s;'
                '★依規格 5-8 降級標示「(zh)」的有 %d 個 %s(合規);存檔鈕「%s」'
                % (lang, switched, after_lang['lang'], after_lang['ths'],
                   len(unmarked), unmarked, len(marked), marked, after_lang['save']),
                '' if ok76 else '系統錯',
                '規格 5-8「切換 zh/en/vi,持久化 localStorage(ie_lang);涵蓋欄位標題、按鈕、'
                '對話框、錯誤訊息、分區名、工序名、機種名」;★判準是**數還剩幾個漢字**,'
                '不是「看起來像越文」')

        # ── 7-2 必填未填就送審 → 明確擋下並★指名哪一格 ────────────────────
        open_seg(pg, mid, 'cutting')
        row_new = pg.locator('table.zt[data-zone="裁斷機"] tbody tr[data-newrow="1"]').last
        type_into(pg, row_new, 'part', 'D-必填未填')     # ★只填名字,其餘全空
        save(pg)
        st_sub, js_sub = E.api_as('editor', 'POST', '/api/model/%s/review/submit' % mid, {})
        named = ''
        try:
            named = str(js_sub.get('missing') or js_sub.get('error') or js_sub)[:220]
        except Exception:
            named = str(js_sub)[:220]
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(1500)
        m2 = msg_of(pg)
        ok72 = (st_sub not in (200, 201)) and ('D-必填未填' in named or m2['marked'] > 0
                                               or 'missing' in str(js_sub).lower())
        REC.add(ACT, '7-2 必填未填就送審', '過' if ok72 else '不過',
                '建一道只填名字其餘全空 → 送審 POST review/submit → **%s**;回傳內容「%s」;'
                '畫面紅框 %d 格、訊息「%s」' % (st_sub, named, m2['marked'],
                                                 (m2['msg'] or m2['bad'] or '')[:80]),
                '' if ok72 else '系統錯',
                '規格 第七部「必填未填:★指名哪一格,不得只說『有欄位未填』」;'
                'app.py L2672 逐字「★7-2:必填未填會回 incomplete ＋ missing(指名到格)」')

        # ── 7-8 版本在另一 session 被鎖定,而 editor 還開著 → 409;DB 沒變 ──
        n6, fp6 = db_fp(mid)
        st_lock, _ = E.api_as('manager', 'POST', '/api/model/%s/lock' % mid, {'eolr': 120})
        st_w, _ = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                           {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': s3,
                            'normal_time': 123})
        n7, fp7 = db_fp(mid)
        # 畫面層:editor 那一頁是**鎖定之前**就開著的 —— 直接按存檔看會怎樣
        type_into(pg, r3, 'ac', 8)
        save(pg)
        m3 = msg_of(pg)
        n8, fp8 = db_fp(mid)
        E.shot(pg, '7-8_鎖定後舊分頁存檔')
        E.api_as('manager', 'DELETE', '/api/model/%s/lock' % mid, {'eolr': 120})
        ok78 = (st_w in (403, 409)) and fp7 == fp6
        REC.add(ACT, '7-8 另一session鎖定', '過' if ok78 else '不過',
                'manager 鎖定(POST lock → %s)後,editor 直呼 PUT → **%s**(期望 409);'
                '★回頭查 DB:指紋 %s→%s;★另外:鎖定前就開著的舊分頁按存檔 → 訊息「%s」、'
                '指紋 %s→%s' % (st_lock, st_w, fp6, fp7,
                                 (m3['msg'] or m3['bad'] or '')[:90], fp7, fp8),
                '' if ok78 else '系統錯',
                '規格 9-4 7-8;★兩條路都要驗:直打 API 與**已經開著的舊分頁**')
        # ★★2026-08-15：**這一張拿掉**（S3 最終趟去重實得）。
        #   7-8 是第七幕最後一個動作，拍完之後沒有任何操作 ⇒ 這張「收尾」是在
        #   **同一個終態、同一個 context** 拍的，與 `7-8_鎖定後舊分頁存檔.png`
        #   ★**逐位元相同**（sha256 cee3eafd…、同為 198,239 B）。
        #   ⇒ 它不承載任何額外資訊，卻會讓截圖總數看起來多一張 ——
        #     那正是工單 S3 去重要防的「假證據」（上一輪三張 222,849 已不予採認）。
        #   ★判準:**一張截圖要能證明【別的截圖證不了的事】,否則不要拍。**
        #   第七幕八項的判準全部落在 HTTP 狀態碼 + 回頭查 DB 的指紋與列數
        #   （見 `SIM7_rows_*.json` 的實得欄），本來就不靠這一張。
    finally:
        c.close()
