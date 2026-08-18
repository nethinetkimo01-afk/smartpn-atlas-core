# -*- coding: utf-8 -*-
r"""★S14 · K10 補修 —— ★`#btn-submit-review` 對 `read_only`(viewer)★藏起來。

★來源(★不是推的情境):C-656 的【四個角色對照表】★當場比出來的第一個真缺陷 ——
  ★實得 `#btn-submit-review` = editor True／manager False／★★viewer **True**／admin True。
★判準出處:K10 逐字「viewer ★只能看」;★F-013②/C-323「★❌ = ★看不到,★不是點了被擋」。
★後端那一半 C-656 已量完(viewer 直呼 `POST /review/submit` = 403、`ie_review` 1→1)
  ⇒ ★★本段缺的只有【★畫面那一半】。

★★本段三層(D2)+ 對照組:
  ①【畫面層】viewer 那一顆【★看得見的節點數 = 0】
  ★對照組  editor / admin 那一顆★仍然 True(★不然就是把功能弄壞了,★不是修好了)
           manager 仍然 False(★J-11／閘 3,★本來就該是 False)
  ②【API 層】viewer 直呼 `POST /api/model/<mid>/review/submit` ⇒ ★403
  ③【資料層】★回頭查 `ie_review` ★沒多一筆
"""
import s14_run as R          # noqa: F401  (★由 s14_run 的 ACTS 呼叫,這裡不反向依賴)
import sim7_env as E
from s14_roles import _shot_el

ROLES = ('editor', 'manager', 'viewer', 'admin')
# ★★期望值(★寫在這裡讓它可被推翻):送審 = 閘 3 `_require_editor` 的角色集 {admin, data_entry}
WANT = {'editor': True, 'manager': False, 'viewer': False, 'admin': True}


def _probe(br, MID, SEG, rec, tag):
    r"""★同一組探針量四個角色的同一顆鈕(★純讀,★不改任何東西)。"""
    got, diag = {}, {}
    for role in ROLES:
        ctx = br.new_context(viewport={'width': 1900, 'height': 1000})
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
        E.login(pg, role)
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
                wait_until='networkidle')
        # ★★等【狀態落定的可觀察訊號】,★不用固定 sleep(D5):
        #   ★這一頁載完的訊號 = 表格畫出來 或 載入失敗框出現 —— ★兩種都算落定。
        try:
            pg.wait_for_selector('table.zt[data-zone], #st-loadfail', timeout=15000)
        except Exception:
            pass
        got[role] = pg.evaluate(
            "() => {const e = document.querySelector('#btn-submit-review');"
            " return !!(e && e.offsetParent !== null);}")
        diag[role] = {
            # ★這幾個是【診斷】用的,★不是判準 —— ★判準只有上面那個【看得見的節點數】。
            'READONLY': pg.evaluate("() => (typeof READONLY!=='undefined')? READONLY : 'undef'"),
            'ROLE_READY': pg.evaluate(
                "() => (typeof ROLE_READY!=='undefined')? ROLE_READY : 'undef'"),
            'display': pg.evaluate(
                "() => {const e=document.querySelector('#btn-submit-review');"
                " return e? (e.style.display===''? '(空字串=顯示)' : e.style.display) : '(無此元素)';}"),
            'loadfail': pg.evaluate("() => !!document.querySelector('#st-loadfail')"),
            'pageerror': errs[:3],
        }
        _shot_el(pg, '.top', 'S14_K10_%s_%s_工具列' % (tag, role))
        ctx.close()
    return got, diag


def act30(br, rec):
    r"""★K10 補修的出口驗證(★修後量一次;★修前的實得在 C-656 對照表裡)。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)
    MID = int(mid)
    SEG = 'cutting'

    # ★★TAG:★修前那一趟跑 `SIM7_K10TAG=before`(★重現缺陷 = D4 的基準,★基準不能已經是想要的值);
    #   ★修後那一趟跑預設 `after`。★兩趟的截圖檔名不同 ⇒ ★不會就地蓋掉基準那一張。
    import os as _os
    TAG = _os.environ.get('SIM7_K10TAG', 'after')
    got, diag = _probe(br, MID, SEG, rec, TAG)

    # ══ ②【API 層】+ ③【資料層】★viewer 直呼送審 ════════════════════════════
    nrev0 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]
    st_v, body_v = E.api_as('viewer', 'POST',
                            '/api/model/%d/review/submit' % MID, {})
    nrev1 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]
    # ★對照組(★這一半常被漏掉,D2):★editor 打同一支★不該被擋 —— ★不然「全部都擋」也會過。
    st_e, _be = E.api_as('editor', 'POST',
                         '/api/model/%d/review/submit' % MID, {})
    nrev2 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]

    ui_ok = all(got[r] == WANT[r] for r in ROLES)
    api_ok = (st_v == 403 and nrev1 == nrev0)
    ctrl_ok = (st_e in (200, 201) and nrev2 == nrev1 + 1)   # ★對照組:editor 送得出去
    ok = bool(ui_ok and api_ok and ctrl_ok)

    rec.add('K10補修', 'V-19 viewer 看不到送審鈕', '過' if ok else '不過',
            '★①畫面層 `#btn-submit-review` 看得見的節點數:'
            + '／'.join('%s %s' % (r, got[r]) for r in ROLES)
            + '(★期望 editor True／manager False／viewer **False**／admin True;'
              '★★viewer 那一格★修前 = **True** ⇒ ★修後翻成 False 才算修到)'
            + ';★診斷欄(★非判準):'
            + '／'.join('%s READONLY=%s ROLE_READY=%s display=%s loadfail=%s'
                        % (r, diag[r]['READONLY'], diag[r]['ROLE_READY'],
                           diag[r]['display'], diag[r]['loadfail']) for r in ROLES)
            + ';★②API 層 viewer `POST /api/model/%d/review/submit` ⇒ **%d**' % (MID, st_v)
            + '(回文 %s)' % str(body_v)[:90]
            + ';★③資料層 `ie_review` %d → %d(★沒多一筆)' % (nrev0, nrev1)
            + ';★★對照組(D2 的另一半)editor 打同一支 ⇒ **%d**、`ie_review` %d → %d'
              % (st_e, nrev1, nrev2)
            + '(★editor 送得出去 ⇒ ★不是「全部都被擋」= 系統壞掉的那種綠)',
            '' if ok else '系統錯',
            'S14_K10_%s_{editor,manager,viewer,admin}_工具列.png' % TAG)
    print('★K10 補修:%s ⇒ %s' % (got, '過' if ok else '不過'))
    print('★診斷:%s' % diag)
    print('★API %d / DB %d→%d;對照組 editor %d / %d→%d'
          % (st_v, nrev0, nrev1, st_e, nrev1, nrev2))
    return 0 if ok else 1
