# -*- coding: utf-8 -*-
r"""★S14 · K8(角色 editor / s7ed)· ★第五段【後半】—— ★E-15 刪除某個「未通過」的版本。

★★裁定 5(Jim 2026-08-18 逐字):「★未審核通過的可刪;★已通過的、以及通過後又反審核的
  版本,★都不能刪」⇒ ★這一項的判準★不是一句「刪不掉」,★是【★三種版本各驗一次】:
    ① ★未通過那一版   ⇒ ★★該【刪得掉】(★這一半就是 D2 的對照組 ——
                          ★沒有它的話「全部都刪不掉」也會過,★而那代表功能壞了,不是權限對了)
    ② ★已通過那一版   ⇒ ★刪不掉
    ③ ★★通過後又反審核 ⇒ ★★仍然刪不掉
★★③ 是這一項唯一難的地方(★也是最容易漏的):★反審核走 `unlock_model()`,★它把
  `model_ie_stage_approved` 那一列★清掉 ⇒ ★★只看那張表的實作,★這一版會【變成可刪】。
  ⇒ 資料層改用 `model_stage_ever_approved()`:★`model_ie_stage_approved` ★或
    `ie_review` 上那一筆 `status='approved'`(★反審核是 INSERT 一列,★不改原本那一列
    ⇒ ★那一筆就是「曾通過」的帳)。

★★D4 前置(★這一段有一半的工在這裡):★三種版本要★真的做出來 ——
  ★另存 ×3 + ★editor 真按送審 ×2 + ★manager 真按確認通過 ×2 + ★真按反審核 ×1。
  ★★缺一種就標【未取得證據】,★不得標「過」:★③ 沒做出來的話,
    ★整支腳本會全綠 —— ★而它★根本沒驗到那個最容易錯的形狀。

★★D2 三層都要:①畫面(★刪鈕【看不到】,★不是「點了被擋」)②API(★409 / ★manager 403)
  ③★資料層(★擋下之後回頭查:★那一版與它的工序列★一列都沒少)。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el
from s14_k9 import _reviews


def act26(br, rec):
    r"""★角色 editor(s7ed)· ★第五段後半:E-15 刪除某個「未通過」的版本。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)          # ★manager 真畫面:建 Model → 掛 ART → 分派
    MID = int(mid)
    SEG, ZONE = 'cutting', '裁斷機'
    NM3 = 'K8F第三態_通過後又反審核'
    NM2 = 'K8F第二態_已通過'
    NM1 = 'K8F第一態_未通過的草稿'

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')

    def open_edit(p):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def db_stages():
        return [(int(r[0]), r[1]) for r in E.qdb(
            'SELECT id, stage_name FROM model_ie_stage WHERE model_id=? ORDER BY id',
            (MID,))]

    def n_rows(sid):
        return E.qdb('SELECT COUNT(*) FROM model_ie_process '
                     'WHERE model_id=? AND stage_id=?', (MID, sid))[0][0]

    def stage_exists(sid):
        return bool(E.qdb('SELECT 1 FROM model_ie_stage WHERE id=? AND model_id=?',
                          (sid, MID)))

    def vis(p, sel):
        """★看得到 = `offsetParent !== null`(★C-323:❌ 的定義是【看不到】)。"""
        return p.evaluate(
            "s => {const e = document.querySelector(s);"
            " return !!(e && e.offsetParent !== null);}", sel)

    def btn_txt(p, sel):
        return p.evaluate(
            "s => {const e = document.querySelector(s);"
            " return e ? (e.textContent || '').trim() : null;}", sel)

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

    def save_as(nm):
        r"""★真按【另存新檔】→ ★逐字元真打名字 → 確定。★回 (HTTP, 新版 id)。"""
        st = None
        try:
            pe.locator('#btn-save-as').first.click()
            pe.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
            inp = pe.locator('#atlas-dlg-input')
            inp.click()
            pe.keyboard.press('Control+A')
            pe.keyboard.type(nm, delay=12)
            with pe.expect_response(lambda r: '/ie_stages' in r.url
                                    and r.request.method == 'POST', timeout=25000) as rr:
                pe.locator('#atlas-dlg-ok').click()
            st = rr.value.status
        except Exception as ex:
            st = 'ERR:' + str(ex)[:120]
        pe.wait_for_timeout(1500)
        pe.reload(wait_until='networkidle')
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
        got = [s for s in db_stages() if s[1] == nm]
        return st, (got[-1][0] if got else None)

    def submit():
        r"""★editor 真按【送審】(★送的是下拉框停著的那一版,C-643)。回 (HTTP, review id)。"""
        open_edit(pe)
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
        pe.wait_for_timeout(1200)
        rid = E.qdb("SELECT id FROM ie_review WHERE status='pending' "
                    'ORDER BY id DESC LIMIT 1')
        return st, (rid[0][0] if rid else None)

    # ══ 前置① ★真打兩道並存起來(★D4:★基準不能是 0 —— ★空的版本複製出來還是空的,
    #    ★那時候「刪掉一版」與「刪掉一個空殼」分不出來)═══════════════════════════
    open_edit(pe)
    type_row(pe, 'K8F甲', 300)
    type_row(pe, 'K8F乙', 250)
    S0 = len(db_stages())
    V_BASE = db_stages()[0][0]
    N_BASE = n_rows(V_BASE)                       # ★★D4 基準(★要 > 0)

    # ══ 前置② ★★做出【第三態:通過後又反審核】════════════════════════════════
    st_sa3, V3RD = save_as(NM3)
    st_sub_a, rid_a = submit()
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    _reviews(pm)

    def mgr_approve():
        st = None
        try:
            with pm.expect_response(lambda r: '/approve' in r.url, timeout=20000) as ri:
                pm.locator('#panel-queue .qcard button:has-text("確認通過")').first.click()
                try:
                    pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                    pm.locator('#atlas-dlg-ok').first.click()
                except Exception:
                    pass
            st = ri.value.status
        except Exception as ex:
            st = 'ERR:' + str(ex)[:120]
        pm.wait_for_timeout(1800)
        return st

    st_ap_a = mgr_approve()
    # ★★真按【反審核】(★manager 從【已審核的明細】找出來那一列)
    _reviews(pm)
    pm.locator('#tab-hist').click()
    pm.wait_for_timeout(900)
    st_un = None
    try:
        with pm.expect_response(lambda r: '/unapprove' in r.url, timeout=20000) as ri:
            pm.locator('#btn-unapprove-%s' % rid_a).first.click()
            try:
                pm.wait_for_selector('#atlas-dlg-ok', timeout=5000)
                pm.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_un = ri.value.status
    except Exception as ex:
        st_un = 'ERR:' + str(ex)[:120]
    pm.wait_for_timeout(2000)
    # ★★第三態成立的機械判準:★`model_ie_stage_approved` 已經【沒有】它了,
    #   ★而 `ie_review` 上★還留著那一筆 approved(★那就是「曾通過」的帳)。
    st3_now = E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved '
                    'WHERE model_id=? AND stage_id=?', (MID, V3RD))[0][0]
    st3_hist = E.qdb("SELECT COUNT(*) FROM ie_review WHERE model_stage_id=? "
                     "AND status='approved'", (V3RD,))[0][0]
    made_3rd = (V3RD is not None and st3_now == 0 and st3_hist >= 1)

    # ══ 前置③ ★★做出【第二態:已通過】════════════════════════════════════════
    open_edit(pe)
    st_sa2, V2ND = save_as(NM2)
    st_sub_b, rid_b = submit()
    _reviews(pm)
    st_ap_b = mgr_approve()
    st2_now = E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved '
                    'WHERE model_id=? AND stage_id=?', (MID, V2ND))[0][0]
    made_2nd = (V2ND is not None and st2_now >= 1)

    # ══ 前置④ ★★做出【第一態:未通過的草稿】══════════════════════════════════
    open_edit(pe)
    st_sa1, V1ST = save_as(NM1)
    st1_hist = E.qdb('SELECT COUNT(*) FROM ie_review WHERE model_stage_id=?',
                     (V1ST,))[0][0]
    made_1st = (V1ST is not None and st1_hist == 0)
    MADE_ALL = bool(made_1st and made_2nd and made_3rd)

    N1 = n_rows(V1ST) if V1ST else 0
    N2 = n_rows(V2ND) if V2ND else 0
    N3 = n_rows(V3RD) if V3RD else 0

    # ══ ★★量:①畫面層 —— ★停在哪一版,刪鈕看不看得到 ═════════════════════════
    def switch_to(sid):
        try:
            with pe.expect_response(lambda r: ('/api/model/%d/ie?' % MID) in r.url,
                                    timeout=25000):
                pe.locator('#stage-sel').select_option(str(sid))
            pe.wait_for_timeout(1200)
            return pe.evaluate("() => document.getElementById('stage-sel').value")
        except Exception as ex:
            return 'ERR:' + str(ex)[:100]

    open_edit(pe)
    api_cd = E.api_as('editor', 'GET', '/api/model/%d/ie_stages?eolr=120' % MID)[1]
    cd_map = {int(s['id']): s.get('can_delete') for s in (api_cd.get('stages') or [])}

    on1 = switch_to(V1ST)
    vis1 = vis(pe, '#btn-del-stage')
    txt1 = btn_txt(pe, '#btn-del-stage')
    txt_sa = btn_txt(pe, '#btn-save-as')       # ★據實記(★見出口「順手量到的」那一節)
    _shot_el(pe, 'div.top', 'S14_E-15a_停在未通過的草稿_刪鈕看得到')
    on2 = switch_to(V2ND)
    vis2 = vis(pe, '#btn-del-stage')
    _shot_el(pe, 'div.top', 'S14_E-15b_停在已通過那一版_刪鈕不見了')
    on3 = switch_to(V3RD)
    vis3 = vis(pe, '#btn-del-stage')
    _shot_el(pe, 'div.top', 'S14_E-15c_停在通過後又反審核那一版_刪鈕仍然不見')
    # ★★【看得見的】刪鈕節點數 —— ★藏起來的節點還在 DOM 裡(★C-627 逐字的量法)
    nvis3 = pe.evaluate(
        "() => Array.from(document.querySelectorAll('#btn-del-stage'))"
        " .filter(x => x.offsetParent !== null).length")

    # ══ ★★量:②API 層 + ③資料層 —— ★擋下之後回頭查 DB ═══════════════════════
    def try_delete(who, sid):
        s0 = stage_exists(sid)
        r0 = n_rows(sid)
        code, body = E.api_as(who, 'DELETE', '/api/model/%d/ie_stages/%d' % (MID, sid))
        return {'code': code, 'err': str((body or {}).get('error', ''))[:70],
                'was': (s0, r0), 'now': (stage_exists(sid), n_rows(sid))}

    d2 = try_delete('editor', V2ND)          # ★已通過      ⇒ 要 409 + DB 一列沒少
    d3 = try_delete('editor', V3RD)          # ★通過後反審核 ⇒ 要 409 + DB 一列沒少
    dm = try_delete('manager', V1ST)         # ★★對照組(角色):manager ⇒ 要 403
    blocked_ok = bool(d2['code'] == 409 and d2['now'] == d2['was'] and d2['was'][0]
                      and d3['code'] == 409 and d3['now'] == d3['was'] and d3['was'][0]
                      and dm['code'] == 403 and dm['now'] == dm['was'] and dm['was'][0])

    # ══ ★★對照組(★這一項的另一半):★未通過那一版 ★真的刪得掉 ═════════════════
    #   ★★真畫面按鈕刪(D1),★不是直打 API —— ★API 那一層上面已經量過了。
    open_edit(pe)
    switch_to(V1ST)
    S_BEFORE = len(db_stages())

    def opt_txt():
        r"""★下拉框裡【使用者讀得到的那幾行字】。"""
        return pe.evaluate(
            "() => {const s = document.getElementById('stage-sel'); if (!s) return [];"
            " return Array.from(s.options).map(o => (o.text || '').trim());}")

    opts_before = opt_txt()
    st_del = None
    try:
        with pe.expect_response(lambda r: ('/ie_stages/' in r.url)
                                and r.request.method == 'DELETE', timeout=25000) as rd:
            pe.locator('#btn-del-stage').first.click()
        st_del = rd.value.status
    except Exception as ex:
        st_del = 'ERR:' + str(ex)[:120]
    pe.wait_for_timeout(1800)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    S_AFTER = len(db_stages())
    gone = (not stage_exists(V1ST))
    rows_gone = (n_rows(V1ST) == 0)
    names_after = [s[1] for s in db_stages()]
    opts_after = opt_txt()
    # ★★D5:【刪掉之後】這一步★不拍截圖 —— ★第一次跑實得:它與 `E-15b` ★逐位元相同。
    #   ★原因不是手滑:★刪掉之後畫面回到【有效版本】(= 已通過那一版),★而收合的 select
    #   ★只畫得出【選中的那一行】⇒ ★「少了一版」這件事★在圖上根本看不見。
    #   ⇒ ★改用【DOM 實得】:★下拉框裡使用者讀得到的那幾行字,★刪之前 / 刪之後各取一次。
    #   ★D5 逐字:「一張截圖要能證明別的截圖證不了的事,否則不要拍」。
    opt_gone = (any(NM1 in t for t in opts_before)
                and not any(NM1 in t for t in opts_after)
                and len(opts_after) == len(opts_before) - 1)
    del_ok = bool(st_del == 200 and gone and rows_gone and N1 > 0
                  and S_AFTER == S_BEFORE - 1 and NM1 not in names_after
                  and NM2 in names_after and NM3 in names_after and opt_gone)

    cm.close()
    ce.close()

    ok = bool(MADE_ALL and cd_map.get(V1ST) is True and cd_map.get(V2ND) is False
              and cd_map.get(V3RD) is False
              and vis1 and not vis2 and not vis3 and nvis3 == 0
              and blocked_ok and del_ok)

    detail = (
        '★K8 逐字「★刪除某個【未通過】的版本」/ ★裁定 5:「未審核通過的可刪;已通過的、'
        '以及通過後又反審核的版本,都不能刪」·★★三種版本各驗一次(★缺一種不得標過);'
        '★★D4 前置(★真畫面做出三種版本,★不種資料):基準版 %d 列(要 > 0);'
        '①未通過草稿「%s」id=%s(另存 HTTP %s,送審記錄 %d 筆 ⇒ 成立 %s);'
        '②已通過「%s」id=%s(另存 %s → 真按送審 %s → manager 真按確認通過 %s ⇒ '
        '`model_ie_stage_approved` %d 列 ⇒ 成立 %s);'
        '③★通過後又反審核「%s」id=%s(送審 %s → 通過 %s → ★真按反審核 %s ⇒ '
        '★`model_ie_stage_approved` 剩 %d 列【已被清掉】、★`ie_review` 仍有 %d 筆 approved '
        '⇒ 成立 %s ——★★這一態就是「只看 approved 那張表的實作會放它過」的形狀);'
        '★★①畫面層:停在①刪鈕 %s(要 True,★這是對照組)/ 停在②%s / 停在③%s(要 False)、'
        '★【看得見的】刪鈕節點 %d 個(要 0;★DOM 裡那一顆還在 —— C-627 的量法)、'
        '★停在哪一版實得 %s/%s/%s;'
        '★後端算的 can_delete:①%s ②%s ③%s;'
        '★★②API 層 + ③資料層(★擋下之後回頭查 DB):'
        '②editor DELETE ⇒ HTTP %s「%s」、那一版仍在 %s / 工序列 %d→%d;'
        '③editor DELETE ⇒ HTTP %s「%s」、那一版仍在 %s / 工序列 %d→%d;'
        '★★對照組(角色)manager DELETE 未通過那一版 ⇒ HTTP %s、DB 沒動 %s;'
        '★★對照組(功能):★真按刪鈕刪掉①⇒ HTTP %s、版本數 %d→%d、那一版 DB 已不在 %s、'
        '★它的 %d 列工序一起消失 %s、剩下的版本名 %s、'
        '★★畫面那一半用 DOM 實得(★D5:刪完那一張與 E-15b 逐位元相同 ⇒ 不拍):'
        '下拉框的字 %d 行 → %d 行、那一版不見了 %s'
        % (N_BASE,
           NM1, V1ST, st_sa1, st1_hist, made_1st,
           NM2, V2ND, st_sa2, st_sub_b, st_ap_b, st2_now, made_2nd,
           NM3, V3RD, st_sub_a, st_ap_a, st_un, st3_now, st3_hist, made_3rd,
           vis1, vis2, vis3, nvis3, on1, on2, on3,
           cd_map.get(V1ST), cd_map.get(V2ND), cd_map.get(V3RD),
           d2['code'], d2['err'], d2['now'][0], d2['was'][1], d2['now'][1],
           d3['code'], d3['err'], d3['now'][0], d3['was'][1], d3['now'][1],
           dm['code'], dm['now'] == dm['was'],
           st_del, S_BEFORE, S_AFTER, gone, N1, rows_gone, names_after,
           len(opts_before), len(opts_after), opt_gone))
    rec.add('角色editor', 'E-15', ('過' if ok else ('不過' if MADE_ALL else '未取得證據')),
            detail)

    out = ['```']
    out.append('★★K8 = 角色 editor(s7ed)· ★第五段後半(E-15 刪除「未通過」的版本)')
    out.append('')
    out.append('★★D4 前置 —— ★三種版本【真畫面】做出來(★缺一種標【未取得證據】)')
    out.append('   基準版 id=%s,%d 列(★要 > 0:空版本複製出來還是空的,'
               '那時候「刪掉一版」與「刪掉一個空殼」分不出來);版本數起點 %d'
               % (V_BASE, N_BASE, S0))
    out.append('   ①未通過草稿  「%s」id=%s(%d 列)⇒ 成立 %s(送審記錄 %d 筆)'
               % (NM1, V1ST, N1, made_1st, st1_hist))
    out.append('   ②已通過      「%s」id=%s(%d 列)⇒ 成立 %s(送審 %s → 確認通過 %s → '
               'approved 表 %d 列)' % (NM2, V2ND, N2, made_2nd, st_sub_b, st_ap_b, st2_now))
    out.append('   ③★通過後又反審核「%s」id=%s(%d 列)⇒ 成立 %s'
               % (NM3, V3RD, N3, made_3rd))
    out.append('      ★通過 %s → ★真按反審核 %s ⇒ ★`model_ie_stage_approved` 剩 %d 列'
               '(★被清掉了)、★`ie_review` 仍有 %d 筆 approved'
               % (st_ap_a, st_un, st3_now, st3_hist))
    out.append('      ★★這一態就是「只看 approved 那張表的實作會放它過」的形狀 ——'
               '★判準改讀 `model_stage_ever_approved()`(兩個來源)')
    out.append('')
    out.append('★E-15 = %s' % ('過' if ok else ('★不過' if MADE_ALL else '★未取得證據')))
    out.append('   ★★①畫面層(★「❌」= 看不到,★不是點了被擋):')
    out.append('      停在① 刪鈕 %s(★要 True —— ★★這就是對照組:'
               '「全部都刪不掉」也會過,而那代表功能壞了)' % vis1)
    out.append('      停在② %s / 停在③ %s(要 False);★【看得見的】刪鈕節點 %d 個(要 0)'
               % (vis2, vis3, nvis3))
    out.append('      ★後端算的 can_delete:①%s ②%s ③%s(★前端不重判,與 badge 同紀律)'
               % (cd_map.get(V1ST), cd_map.get(V2ND), cd_map.get(V3RD)))
    out.append('   ★★②API 層 + ★③資料層(★只驗回應碼不算:回 409 但實際刪掉了是最危險的形狀):')
    out.append('      ②editor DELETE ⇒ HTTP %s「%s」;★回頭查 DB:那一版仍在 %s、'
               '工序列 %d → %d' % (d2['code'], d2['err'], d2['now'][0],
                                   d2['was'][1], d2['now'][1]))
    out.append('      ③editor DELETE ⇒ HTTP %s「%s」;★回頭查 DB:那一版仍在 %s、'
               '工序列 %d → %d' % (d3['code'], d3['err'], d3['now'][0],
                                   d3['was'][1], d3['now'][1]))
    out.append('      ★★對照組(角色):manager 直打 DELETE ⇒ HTTP %s(要 403)、DB 沒動 %s'
               % (dm['code'], dm['now'] == dm['was']))
    out.append('   ★★對照組(功能):★真按刪鈕(D1,不直打 API)刪掉①')
    out.append('      ⇒ HTTP %s、版本數 %d → %d、那一版 DB 已不在 %s、'
               '★它的 %d 列工序一起消失 %s' % (st_del, S_BEFORE, S_AFTER, gone,
                                              N1, rows_gone))
    out.append('      ★剩下的版本名 %s(★②③ 都還在 = 刪的是我指定的那一版,'
               '不是「刪了一版」)' % names_after)
    out.append('      ★★畫面那一半用【DOM 實得】不用截圖(★D5):下拉框讀得到的字'
               ' %d 行 → %d 行、★「%s」不見了 %s'
               % (len(opts_before), len(opts_after), NM1, opt_gone))
    out.append('      (★★為什麼不拍「刪掉之後」那一張:★第一次跑實得它與 E-15b '
               '★逐位元相同 —— ★刪完畫面回到【有效版本】,★而收合的 select 只畫得出'
               '【選中的那一行】⇒ ★「少了一版」在圖上看不見 ⇒ ★那張圖證明不了這一步)')
    out.append('')
    out.append('★順手量到的(★據實記,★不修 —— ★工單沒寫,★不加 Jim 沒說的東西):')
    out.append('   `#btn-save-as` 的 textContent = %r ⇒ ★★另存新檔那一顆鈕【沒有字】'
               '(`applyStaticText()` 裡沒有它那一行);本輪新加的 `#btn-del-stage` = %r'
               % (txt_sa, txt1))
    out.append('```')
    R.write_result('★角色 editor 五之二 · K8 第五段後半(E-15 刪除未通過的版本)', out)
    return 0 if ok else 1
