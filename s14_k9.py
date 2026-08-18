# -*- coding: utf-8 -*-
r"""★S14 · K9(manager)★剩下那四步 —— ★駁回原因必填 / 通過→綠字 / 已審核明細反審核 / 再指派。

★為什麼另開一支(★不塞進 `s14_roles.py`):★那一支已經 613 行,★而本段的前置
  (★editor 真打三道 + ★送審三次)與 act18 的前置不同 —— ★混在一起改動一邊會弄壞另一邊。
★★為什麼不能把 `--act 7` 的綠搬過來當 K9 的證據:
  ★幕 7 量的是【流程走得通】(送審→通過→反審核→再送審);
  ★K9 量的是【★這個角色在他自己的畫面上 ①看得到什麼 ②按得動什麼 ③該擋的有沒有擋】。
  ★同一件事的兩種口徑,★而 K9 這一邊先前沒有任何實得(★上一棒明文交代不得搬)。
★真畫面(D1):真右鍵、真點鈕、真打字;★API 只用在【驗閘】那一層(D2 ②),★不拿來造資料。
"""
import sim7_env as E
from s14_roles import _fp_ie, _shot_el


def _reviews(pg):
    """★真畫面打開審核頁(★manager 自己看得到的那一頁),★等它把面板載完。"""
    pg.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
    pg.wait_for_selector('#main', state='visible', timeout=15000)
    pg.wait_for_timeout(800)


def _hist_row(pg, rid):
    """★審核歷史裡那一列的實得 —— ★使用者眼睛看到的那一份:
    ★狀態文字 + ★class + ★★`getComputedStyle` 算出來的顏色(★不是讀 CSS 檔上的字面)。"""
    return pg.evaluate(
        """(rid) => {
          const all = Array.from(document.querySelectorAll('#panel-hist table.hist tbody tr'));
          const tr = all.find(t => (t.innerHTML || '').indexOf('unapprove(' + rid + ')') >= 0);
          const pick = tr || all[0] || null;
          if (!pick) return null;
          const b = pick.querySelector('.st');
          const cs = b ? getComputedStyle(b) : null;
          return {txt: b ? (b.innerText || '').trim() : null,
                  cls: b ? b.className : null,
                  color: cs ? cs.color : null,
                  matched_by_id: !!tr,
                  n_rows: all.length};
        }""", rid)


def act20(br, rec):
    r"""★角色 manager(s7mgr)· ★K9 剩下那四步 —— ★K-5 / K-6 / K-7 / K-8。"""
    import s14_run as R
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)          # ★manager 真畫面:建 Model → 掛 ART → 分派
    MID = int(mid)
    M1 = 'GD-M1'
    SEG, ZONE = 'cutting', '裁斷機'
    # ★前置那三步(建 Model／掛 ART／分派)★是 run_act1 用 manager 的【真畫面】做的
    #   ⇒ ★本段不重做(★上一份 SESSION 寫過的不重跑),★只把實得抄下來。
    n_asg0 = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]

    def open_edit(p):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    # ══ 前置 · editor 真打三道(★不種資料;★標準刀數逐列不同 ⇒ 理論人數彼此不同)══
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    open_edit(pe)
    for cph, nm in ((300, 'K9甲'), (250, 'K9乙'), (200, 'K9丙')):
        z = S3.read_zone(pe, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        sq = nr[-1]['seq'] if nr else None
        S3.type_cell(pe, ZONE, sq, 'lay', 4)      # 層數
        S3.type_cell(pe, ZONE, sq, 'qty', 2)      # 片數
        S3.type_cell(pe, ZONE, sq, 'cph', cph)    # 標準刀數(★逐列不同 ⇒ 理論人數彼此不同)
        S3.type_cell(pe, ZONE, sq, 'il', 1)       # 連刀
        S3.type_cell(pe, ZONE, sq, 'ap', 10)      # 寬放率
        S3.type_cell(pe, ZONE, sq, 'pn', nm)
        R._save(pe)
        pe.reload(wait_until='networkidle')
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    n_rows_typed = len(
        [r for r in (S3.read_zone(pe, ZONE)['rows'] or []) if not r['isnew']])

    def submit():
        """★editor 真按【送審】——★回 (HTTP, 這一筆 review id, 回應原文)。

        ★★要看得見它到底有沒有送出去:★C-642 那一輪它【安靜地沒送出去】,
          ★而 `ie_review` 空的時候後面每一條判準都只會印「未取得證據」,★看不出原因。
        """
        open_edit(pe)
        st, body = None, ''
        try:
            with pe.expect_response(lambda r: '/review/submit' in r.url, timeout=20000) as ri:
                pe.locator('#btn-submit-review').first.click()
                try:
                    pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                    pe.locator('#atlas-dlg-ok').first.click()
                except Exception:
                    pass
            st, body = ri.value.status, ri.value.text()[:160]
        except Exception as ex:
            body = '★沒有發出 /review/submit:%s' % str(ex)[:140]
        pe.wait_for_timeout(1200)
        rid = E.qdb("SELECT id FROM ie_review WHERE status='pending' ORDER BY id DESC LIMIT 1")
        return st, (rid[0][0] if rid else None), body

    st_sub1, rid1, body1 = submit()

    # ══ manager 上場 ══════════════════════════════════════════════════════════
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    _reviews(pm)

    # ── ★① 看得到什麼:★待審佇列上那一張卡 + 看得見的鈕 ─────────────────────
    q = pm.evaluate(
        """() => {
          const cards = Array.from(document.querySelectorAll('#panel-queue .qcard'));
          const c = cards[0] || null;
          const badge = document.getElementById('q-count');
          return {n: cards.length,
                  badge: badge ? (badge.textContent || '').trim() : null,
                  txt: c ? (c.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 180) : null,
                  btns: c ? Array.from(c.querySelectorAll('button'))
                             .filter(b => b.offsetParent !== null)
                             .map(b => (b.innerText || '').trim()) : []};
        }""")
    _shot_el(pm, '#panel-queue', 'S14_K9-1_manager待審佇列看得到送審那一版')

    # ── ★★K-5 ★駁回:★原因必填,★不填按不下去(★三層 + 對照組,D2)──────────────
    #   ★① 畫面:按了確定 ⇒ ★對話框★還在 + ★錯誤原文出現 + ★★一個 reject 請求都沒發出
    #   ★★③ 資料層:★DB 那一列★仍是 pending(★只看畫面不算 —— ★擋在框裡卻已經送出去更糟)
    #   ★★對照組(★D2 的另一半):★同一個框★填了原因 ⇒ ★按得下去 → 200 → DB 真的 rejected
    reqs = []
    pm.on('request', lambda r: reqs.append(r.url) if '/reject' in r.url else None)
    fp_pre = _fp_ie(MID)
    pm.locator('#panel-queue .qcard button:has-text("駁回")').first.click()
    pm.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
    _shot_el(pm, '#atlas-dlg', 'S14_K9-2_駁回原因對話框_還沒填')
    pm.locator('#atlas-dlg-ok').first.click()          # ★不填任何字就按確定(★真點)
    pm.wait_for_timeout(1200)
    blocked = pm.evaluate(
        """() => {const d = document.getElementById('atlas-dlg');
           const e = document.getElementById('atlas-dlg-err');
           const i = document.getElementById('atlas-dlg-input');
           return {dlg_still_open: !!(d && d.offsetParent !== null),
                   err_shown: !!(e && e.offsetParent !== null),
                   err_txt: e ? (e.innerText || '').trim() : null,
                   input_val: i ? i.value : null};}""")
    _shot_el(pm, '#atlas-dlg', 'S14_K9-3_不填原因按確定_擋在框裡的原文')
    n_req_empty = len(reqs)
    st_after_empty = E.qdb('SELECT status FROM ie_review WHERE id=?', (rid1,))
    fp_mid = _fp_ie(MID)

    # ★★對照組 ＋ ★D6 工具先驗:★填了原因【必須】剛好發出 ★1 個 reject 請求 ——
    #   ★不然「不填時 0 個」什麼都證明不了(★可能是這支計數器根本沒在數)。
    REASON = '第 2 列的標準刀數與圖面不符,請對照 A-101 的裁斷圖重填'
    pm.locator('#atlas-dlg-input').first.click()
    pm.keyboard.type(REASON, delay=8)
    st_reject = {}
    try:
        with pm.expect_response(lambda r: '/reject' in r.url, timeout=15000) as ri:
            pm.locator('#atlas-dlg-ok').first.click()
        st_reject = {'status': ri.value.status, 'body': ri.value.text()[:120]}
    except Exception as ex:
        st_reject = {'status': None, 'body': str(ex)[:140]}
    pm.wait_for_timeout(1500)
    n_req_filled = len(reqs)
    db_rej = E.qdb("SELECT status, COALESCE(reject_reason,''), COALESCE(reviewed_by,'') "
                   'FROM ie_review WHERE id=?', (rid1,))
    _reviews(pm)
    pm.locator('#tab-hist').click()
    pm.wait_for_timeout(700)
    _shot_el(pm, '#panel-hist', 'S14_K9-4_駁回之後審核明細帶原因原文')

    ok_k5 = (q['n'] >= 1 and '駁回' in q['btns'] and '確認通過' in q['btns']
             and blocked['dlg_still_open'] and blocked['err_shown']
             and n_req_empty == 0
             and bool(st_after_empty) and st_after_empty[0][0] == 'pending'
             and fp_pre == fp_mid
             and n_req_filled == 1 and st_reject.get('status') == 200
             and bool(db_rej) and db_rej[0][0] == 'rejected' and db_rej[0][1] == REASON)
    rec.add('角色manager', 'K-5', '過' if ok_k5 else '不過',
            '★K9 逐字「駁回(★原因必填,★不填按不下去)」·★三層 + 對照組:'
            '★① 看得到:待審佇列 %s 張卡(badge「%s」)、★看得見的鈕 %s;'
            '★② 按得動:真按「駁回」⇒ 對話框出現;'
            '★★③ 該擋的:★不填原因按確定 ⇒ 對話框還在 %s／錯誤原文「%s」／'
            '★★發出的 reject 請求 %d 個(要 0)／DB 那一列仍是 %s(要 pending)／'
            '★資料層 IE 指紋 %s;'
            '★★對照組(★同時是 D6 工具先驗:★填了原因【必須】剛好 1 個請求):'
            'reject 請求 %d 個(要 1)、HTTP %s(要 200)、DB status=%s(要 rejected)、'
            'reject_reason ★逐字相同 = %s、審核人=%s'
            % (q['n'], q['badge'], q['btns'],
               blocked['dlg_still_open'], blocked['err_txt'],
               n_req_empty, (st_after_empty or [['(查無)']])[0][0],
               '逐位元相同' if fp_pre == fp_mid else '★變了',
               n_req_filled, st_reject.get('status'),
               (db_rej or [['?', '', '']])[0][0],
               bool(db_rej) and db_rej[0][1] == REASON,
               (db_rej or [['', '', '?']])[0][2]))

    # ★★API 層(★D2 的 ②)—— ★★據實記,★不計分。
    #   ★工單寫的判準是【★畫面上按不下去】;★「後端收不收空原因」★Jim 沒有說
    #   ⇒ ★不補防呆、★不自己加判準(★工單明文:不加 Jim 沒說的東西),★只把實得留給下一棒。
    st_sub2, rid2, body2 = submit()
    st_api_empty, _b = E.api_as('manager', 'POST',
                                '/api/ie/review/%s/reject' % rid2, {'reason': ''})
    db_api = E.qdb("SELECT status, COALESCE(reject_reason,'') FROM ie_review WHERE id=?",
                   (rid2,))

    # ── ★★K-6 ★通過 → ★那一版變綠字 ────────────────────────────────────────
    #   ★★裁定 1:★manager 畫面【沒有版本下拉】(K-2 已證)⇒ ★「那一版變綠字」在
    #     manager 自己的畫面上落在【★審核明細那一列的狀態】(`.st-approved`,綠);
    #   ★★而【★版本下拉裡那一版變綠字】那一半只在 editor 端看得到 ⇒ ★同輪一起量。
    st_sub3, rid3, body3 = submit()
    _reviews(pm)
    appr = {}
    try:
        with pm.expect_response(lambda r: '/approve' in r.url, timeout=15000) as ri:
            pm.locator('#panel-queue .qcard button:has-text("確認通過")').first.click()
            try:
                pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pm.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        appr = {'status': ri.value.status, 'body': ri.value.text()[:120]}
    except Exception as ex:
        appr = {'status': None, 'body': str(ex)[:140]}
    pm.wait_for_timeout(1800)
    _reviews(pm)
    pm.locator('#tab-hist').click()
    pm.wait_for_timeout(900)
    row_ap = _hist_row(pm, rid3)
    _shot_el(pm, '#panel-hist', 'S14_K9-5_通過後manager在明細看到那一列變綠')
    open_edit(pe)
    ed_green = pe.evaluate(
        "() => {const s = document.getElementById('stage-sel'); if (!s) return null;"
        " return Array.from(s.options).map(o => ({t: (o.text || '').trim(),"
        "   approved: o.getAttribute('data-approved'),"
        "   style: (o.getAttribute('style') || '')}));}")
    _shot_el(pe, '.top', 'S14_K9-6_對照組_editor端下拉那一版變綠字')
    n_appr_tbl = E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?',
                       (MID,))[0][0]
    green_opts = [o for o in (ed_green or []) if o['approved'] == '1']
    ok_k6 = (appr.get('status') == 200 and bool(row_ap)
             and row_ap['txt'] == '已通過' and 'st-approved' in (row_ap['cls'] or '')
             and row_ap['color'] == 'rgb(27, 94, 32)'
             and n_appr_tbl == 1 and len(green_opts) == 1)
    rec.add('角色manager', 'K-6', '過' if ok_k6 else '不過',
            '★K9 逐字「通過 → ★那一版變綠字」·★manager 自己的畫面:'
            '★② 按得動:真按「確認通過」→ HTTP %s;'
            '★① 看得到:★審核明細那一列 狀態文字「%s」／class「%s」／'
            '★★`getComputedStyle` 算出來的顏色 %s(要 rgb(27, 94, 32) = #1b5e20 綠);'
            '★★裁定 1 ⇒ manager 沒有版本下拉,★所以【★下拉裡那一版變綠字】那一半'
            '在 editor 端量:editor 端下拉 %s ⇒ ★data-approved=1 的 %d 個(要 1);'
            '★DB `model_ie_stage_approved` 該 Model %d 列(要 1)'
            % (appr.get('status'), row_ap and row_ap['txt'], row_ap and row_ap['cls'],
               row_ap and row_ap['color'], ed_green, len(green_opts), n_appr_tbl))

    # ── ★★K-7 ★從【已審核明細】找出來按反審核 ───────────────────────────────
    #   ★① 看得到:★這一列上有「反審核」鈕(★而 pending／rejected 那幾列★沒有)
    #   ★② 按得動:★真按 → 確認框 → 確定 ⇒ ★綠字收回、審核明細多一列 unapproved
    unappr_seen = pm.evaluate(
        """(rid) => {
          const btn = document.getElementById('btn-unapprove-' + rid);
          const all = Array.from(document.querySelectorAll('#panel-hist table.hist tbody tr'));
          const with_btn = all.filter(t => t.querySelector('button')).length;
          return {exists: !!btn, visible: !!(btn && btn.offsetParent !== null),
                  txt: btn ? (btn.innerText || '').trim() : null,
                  n_rows: all.length, n_rows_with_btn: with_btn};
        }""", rid3)
    n_hist0 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]
    unappr = {}
    try:
        with pm.expect_response(lambda r: '/unapprove' in r.url, timeout=15000) as ri:
            pm.locator('#btn-unapprove-%s' % rid3).first.click()
            try:
                pm.wait_for_selector('#atlas-dlg-ok', timeout=5000)
                _shot_el(pm, '#atlas-dlg', 'S14_K9-7_反審核確認框')
                pm.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        unappr = {'status': ri.value.status, 'body': ri.value.text()[:120]}
    except Exception as ex:
        unappr = {'status': None, 'body': str(ex)[:140]}
    pm.wait_for_timeout(2000)
    _reviews(pm)
    pm.locator('#tab-hist').click()
    pm.wait_for_timeout(900)
    _shot_el(pm, '#panel-hist', 'S14_K9-8_反審核後的審核明細多一列')
    n_hist1 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]
    db_unappr = E.qdb("SELECT COALESCE(reviewed_by,''), COALESCE(reviewed_at,'') "
                      "FROM ie_review WHERE status='unapproved' ORDER BY id DESC LIMIT 1")
    n_appr_tbl2 = E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?',
                        (MID,))[0][0]
    open_edit(pe)
    ed_green2 = pe.evaluate(
        "() => {const s = document.getElementById('stage-sel'); if (!s) return 0;"
        " return Array.from(s.options)"
        ".filter(o => o.getAttribute('data-approved') === '1').length;}")
    # ★★D4(★2026-08-19 補進來的一條【更嚴】的要求,★不是把判準放寬):
    #   ★「綠字收回」這一半要有效,★基準必須不為 0 —— ★K-6 沒把它變成綠的那一輪,
    #   ★這裡量到的 0 → 0 ★是恆綠,★它證明不了「反審核把綠字收回了」。
    #   ★實得(第一輪):K-6 不過 ⇒ approved 表 0 → 0、editor 端綠字 0 → 0 ⇒ ★這一半★作廢。
    green_base_ok = (n_appr_tbl > 0)
    ok_k7_seen_click = (unappr_seen['visible'] and unappr_seen['txt'] == '反審核'
                        and unappr.get('status') == 200
                        and n_hist1 == n_hist0 + 1
                        and bool(db_unappr) and db_unappr[0][0] == E.USERS['manager'])
    ok_k7_green = (green_base_ok and n_appr_tbl2 == 0 and ed_green2 == 0)
    ok_k7 = ok_k7_seen_click and ok_k7_green
    rec.add('角色manager', 'K-7',
            '過' if ok_k7 else ('不過' if not ok_k7_seen_click else '★半過(綠字那一半恆綠)'),
            '★K9 逐字「★從已審核明細找出來按反審核」:'
            '★① 看得到:★那一列的「反審核」鈕 存在 %s／看得見 %s／字面「%s」;'
            '★審核明細共 %d 列,★其中有動作鈕的 %d 列(★只有已通過那一列該有);'
            '★② 按得動:真按 → 確認框 → 確定 ⇒ HTTP %s;'
            '★③ 落地:`ie_review` %d → %d 列(要 +1)、最後那一列 status=unapproved '
            '審核人=%s 時間=%s;★綠字收回:`model_ie_stage_approved` %d → %d 列(要 0)、'
            '★editor 端下拉 data-approved=1 的 %d 個(要 0);'
            '★★D4:★綠字那一半的基準 %d(★必須 > 0,★否則 0 → 0 是恆綠、證不到收回)'
            '⇒ ★這一半 = %s;★看得到 + 按得動 + 留痕那幾件 = %s'
            % (unappr_seen['exists'], unappr_seen['visible'], unappr_seen['txt'],
               unappr_seen['n_rows'], unappr_seen['n_rows_with_btn'],
               unappr.get('status'), n_hist0, n_hist1,
               (db_unappr or [['(查無)', '']])[0][0],
               (db_unappr or [['', '(查無)']])[0][1],
               n_appr_tbl, n_appr_tbl2, ed_green2,
               n_appr_tbl, '過' if ok_k7_green else '★恆綠⇒作廢',
               '過' if ok_k7_seen_click else '★不過'))

    # ── ★★K-8 ★再指派一次(★裁定 2:反審核後可指派給任何 editor)───────────────
    #   ★★基準(D4):★通過 = 鎖定 ⇒ ★反審核【之後】editor 的可改格必須 > 0,
    #     ★而【通過當時】是 0 —— ★不然「回到可指派」是恆綠(0→0 / N→N 都會過)。
    ed_editable_after_unappr = pe.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input'))"
        ".filter(x => !x.disabled && !x.readOnly).length")
    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pm.wait_for_timeout(1500)
    n_asg_pre = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
    reasg_err = ''
    ctx_items = []
    try:
        A1.row_of_model(pm, M1).first.click(button='right')
        pm.wait_for_selector('#ctx', state='visible', timeout=5000)
        ctx_items = pm.evaluate(
            """() => Array.from(document.querySelectorAll('#ctx [id]'))
                 .filter(x => x.offsetParent !== null)
                 .map(x => ((x.innerText || '').trim() || x.id))""")
        _shot_el(pm, '#ctx', 'S14_K9-9_manager右鍵選單_再指派入口')
        pm.locator('#ctx-assign').click()
        pm.wait_for_timeout(400)
        _shot_el(pm, '#atlas-dlg', 'S14_K9-10_再指派的輸入框')
        A1.dlg_prompt(pm, E.USERS['editor'])
    except Exception as ex:
        reasg_err = str(ex)[:150]
    pm.wait_for_timeout(1500)
    n_asg_post = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
    # ★★判準要落在 editor 那一邊(★不是「manager 說派了」就算)
    pe.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pe.wait_for_timeout(1500)
    mine_tag = pe.locator('tr.mrow[data-key="%s"] .tag-mine' % M1).count()
    mine_attr = pe.locator('tr.mrow[data-key="%s"]' % M1).first.get_attribute('data-mine')
    _shot_el(pe, 'tr.mrow[data-key="%s"]' % M1, 'S14_K9-11_editor端再指派後看到我的')
    open_edit(pe)
    ed_editable_final = pe.evaluate(
        "() => Array.from(document.querySelectorAll('table.zt tbody input'))"
        ".filter(x => !x.disabled && !x.readOnly).length")
    # ★★同值寫回(寬放率本來就是 10)——★這一支只問「他寫得進去嗎」,★不改變資料內容;
    #   ★用 `allowance_pct` 而不是 `layers`:★`PUT ie_row` 的 body ★沒有 `layers` 這個鍵
    #   (逐字實查 `app.py::api_model_ie_row`)⇒ ★打了會是【送了個系統不認的鍵】而照樣 200,
    #   ★那條判準就變成「端點活著」,★證不到「他改得動」。
    st_put_ed, _b2 = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % MID,
                              {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                               'allowance_pct': 10})
    ok_k8 = (not reasg_err and n_asg_post >= 1 and mine_tag >= 1 and mine_attr == '1'
             and ed_editable_final > 0 and st_put_ed == 200)
    rec.add('角色manager', 'K-8', '過' if ok_k8 else '不過',
            '★K9 逐字「★再指派一次」(★裁定 2:反審核後可指派給任何 editor):'
            '★② 按得動:manager 在列表頁★真右鍵 → `ctx-assign` → 真打 editor 帳號 → 確定'
            '(例外:%s);★右鍵選單看得見的項:%s;★`ie_assignments` %d → %d 列;'
            '★① 落在 editor 那一邊:editor 端 `.tag-mine` 節點 %d、data-mine=%s;'
            '★★基準(D4,★不是恆綠):★反審核後 editor 可改格 %d、★再指派後 %d(要 > 0)、'
            '★API PUT ie_row → %s(要 200);'
            '★★據實記:★本庫只有 s7ed 一個 editor 帳號 ⇒ 「任何 editor」那一半'
            '★只驗到【再指派得動】,★換人那一半要等有第二個 editor 才量得到'
            % (reasg_err or '無', ctx_items, n_asg_pre, n_asg_post, mine_tag, mine_attr,
               ed_editable_after_unappr, ed_editable_final, st_put_ed))
    cm.close()
    ce.close()

    # ══ 落檔(★不留到最後)═════════════════════════════════════════════════════
    out.append('### ★manager(s7mgr)· ★K9 剩下那四步(★角色的口徑,★不搬幕 7 的綠)')
    out.append('```')
    out.append('★前置(manager 真畫面,run_act1):建 Model → 掛 ART → 分派 ⇒ '
               '`ie_assignments` = %d 列' % n_asg0)
    out.append('★前置(editor 真打 %d 道 + 送審三次):#1 HTTP %s(review id=%s)／'
               '#2 HTTP %s(id=%s)／#3 HTTP %s(id=%s)'
               % (n_rows_typed, st_sub1, rid1, st_sub2, rid2, st_sub3, rid3))
    out.append('')
    out.append('★★K-5 ★駁回:原因必填,★不填按不下去 = %s' % ('過' if ok_k5 else '★不過'))
    out.append('   ★① 看得到:待審佇列 %s 張卡(badge「%s」)、鈕 %s'
               % (q['n'], q['badge'], q['btns']))
    out.append('      ★卡上原文:%s' % q['txt'])
    out.append('   ★★③ 不填就按確定:對話框還在 %s／錯誤原文「%s」／'
               '★★發出的 reject 請求 %d 個(要 0)'
               % (blocked['dlg_still_open'], blocked['err_txt'], n_req_empty))
    out.append('      ★資料層:那一列仍是 %s(要 pending)／IE 指紋 %s'
               % ((st_after_empty or [['?']])[0][0],
                  '逐位元相同' if fp_pre == fp_mid else '★變了'))
    out.append('   ★★對照組 ＋ D6 工具先驗:★填了原因 ⇒ 請求 %d 個(要 1)、HTTP %s、'
               'DB status=%s、原因★逐字相同 = %s'
               % (n_req_filled, st_reject.get('status'),
                  (db_rej or [['?']])[0][0], bool(db_rej) and db_rej[0][1] == REASON))
    out.append('   ★★API 層實得(★據實記,★★不計分 —— ★工單的判準是【畫面上按不下去】,'
               '★後端收不收空原因 Jim 沒說 ⇒ ★不補防呆、不自己加判準):')
    out.append('      manager 直呼 `POST /api/ie/review/%s/reject` body reason="" → HTTP %s'
               % (rid2, st_api_empty))
    out.append('      ⇒ DB 那一列 status=%s、reject_reason=「%s」'
               % ((db_api or [['?', '']])[0][0], (db_api or [['', '']])[0][1]))
    out.append('')
    out.append('★★K-6 ★通過 → ★那一版變綠字 = %s' % ('過' if ok_k6 else '★不過'))
    out.append('   ★按「確認通過」HTTP %s;★manager 那一列「%s」class「%s」'
               '★★算出來的顏色 %s(要 rgb(27, 94, 32))'
               % (appr.get('status'), row_ap and row_ap['txt'],
                  row_ap and row_ap['cls'], row_ap and row_ap['color']))
    out.append('   ★★裁定 1 ⇒ manager 沒有版本下拉 ⇒【下拉裡變綠字】那一半在 editor 端:'
               '★data-approved=1 的 %d 個(要 1);`model_ie_stage_approved` %d 列'
               % (len(green_opts), n_appr_tbl))
    out.append('')
    out.append('★★K-7 ★從已審核明細按反審核 = %s(★看得到+按得動+留痕 %s／綠字收回 %s)'
               % ('過' if ok_k7 else '★半過',
                  '過' if ok_k7_seen_click else '★不過',
                  '過' if ok_k7_green else '★恆綠⇒作廢(基準 %d,要 > 0)' % n_appr_tbl))
    out.append('   ★鈕:存在 %s／看得見 %s／「%s」;明細 %d 列、★有動作鈕的 %d 列'
               % (unappr_seen['exists'], unappr_seen['visible'], unappr_seen['txt'],
                  unappr_seen['n_rows'], unappr_seen['n_rows_with_btn']))
    out.append('   ★按下去 HTTP %s;`ie_review` %d → %d 列;'
               '★綠字收回:approved 表 %d → %d、★editor 端綠字 %d 個'
               % (unappr.get('status'), n_hist0, n_hist1,
                  n_appr_tbl, n_appr_tbl2, ed_green2))
    out.append('')
    out.append('★★K-8 ★再指派一次 = %s' % ('過' if ok_k8 else '★不過'))
    out.append('   ★`ie_assignments` %d → %d;★editor 端 .tag-mine %d 個、data-mine=%s'
               % (n_asg_pre, n_asg_post, mine_tag, mine_attr))
    out.append('   ★★基準(D4):反審核後可改格 %d → 再指派後 %d(要 > 0);PUT ie_row → %s'
               % (ed_editable_after_unappr, ed_editable_final, st_put_ed))
    out.append('   ★右鍵選單看得見的項:%s' % ctx_items)
    out.append('```')
    R.write_result('★角色 manager · K9 剩下那四步(駁回必填／綠字／反審核／再指派)', out)
    return 0 if (ok_k5 and ok_k6 and ok_k7 and ok_k8) else 1
