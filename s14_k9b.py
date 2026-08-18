# -*- coding: utf-8 -*-
r"""★S14 · ★裁定 2「★反審核後可指派給【★任何】editor」的 ★★【換人】那一半。

★★為什麼要單獨一段(★不是重跑 K-8):
  ★C-641 的 K-8 已經量過【★再指派得動】—— ★但它指派回的是 ★同一個 editor(s7ed),
  ★而那時 SESSION 就★據實記了:「★本庫只有 s7ed 一個 editor 帳號 ⇒
  ★『任何 editor』那一半只驗到【再指派得動】,★換人那一半要等有第二個 editor 才量得到」。
  ★★「指派回同一個人」與「可以指派給★任何人」★是兩件事,★而它們★在庫裡長得一樣
    (`ie_assignments` 都是 +1 或就地更新)⇒ ★只有【★換人】才分得出來。

★★本段動的是【種子】:★多建一個 editor 帳號 `s7ed2` ——
  ★工單逐字「★種子只准建帳號;鞋型/Model/ART/工序全部走真畫面」⇒ ★這一行★正是那條規則允許的。

★★判準只落在【★裁定 2 逐字說的那件事】上:「反審核後★可指派給【★任何】editor」
  ⇒ ★① 派得過去(manager 右鍵 → 再指派 → ★真打【另一個】editor 的帳號 → 200)
  ⇒ ★② ★★那個人★真的拿得到編輯權:★畫面 `.tag-mine` ≥ 1 且可改節點 > 0、
        ★API `PUT ie_row` 200、★★資料層 DB 的值★真的變了(★不是只回 200)
  ★★D4 基準(★不先量就是恆綠):★換人【★之前】s7ed2 是【拿不到】的 ——
     ★可改節點 **0**、★`PUT ie_row` **403**、★DB 沒動 ⇒ ★換人後那個 200 才證明得了東西。

★★【★不列入判準、★但要量並據實記】的一項:★原來那個 editor(s7ed)★換人後還拿不拿得到?
  ★★裁定 2 ★沒有說「前一個要被拔掉」⇒ ★不自己補這條規則(工單逐字:不加 Jim 沒說的東西)。
  ★實查:`database.py::set_ie_assignment` 是 `INSERT OR IGNORE`
    ⇒ ★★分派是【★疊加】的,★不是【換掉】的 ⇒ ★「換人」在本系統的語意 = 【★多一個人拿得到】。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el

EDITABLE_JS = ("() => Array.from(document.querySelectorAll('table.zt tbody input'))"
               ".filter(x => !x.disabled && !x.readOnly).length")


def _editable(p):
    return p.evaluate(EDITABLE_JS)


def act31(br, rec):
    r"""★裁定 2 的【換人】那一半。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)      # ★manager 真畫面:建 Model → 掛 ART → 分派給 s7ed
    MID = int(mid)
    M1 = 'GD-M1'
    SEG, ZONE = 'cutting', '裁斷機'

    def open_edit(p):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone], #st-loadfail', timeout=15000)

    # ══ 前置 ★editor(s7ed) 真打一道(★D4:★表是空的話,兩個 editor 的可改節點都會是 0
    #    ⇒ ★那時候「換人成功」與「兩個都不能改」分不出來)══════════════════════
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    open_edit(pe)
    z = S3.read_zone(pe, ZONE)
    nr = [r for r in (z['rows'] if z else []) if r['isnew']]
    sq = nr[-1]['seq'] if nr else None
    for cls, val in (('lay', 4), ('qty', 2), ('cph', 300), ('il', 1), ('ap', 10)):
        S3.type_cell(pe, ZONE, sq, cls, val)
    S3.type_cell(pe, ZONE, sq, 'pn', '裁定2甲')
    R._save(pe)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    N_ROWS = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (MID,))[0][0]

    # ══ ★★D4 基準:★換人【之前】兩個 editor 各是什麼樣子(★基準不先印 = 恆綠)═══
    ed1_before = _editable(pe)
    c2 = br.new_context(viewport={'width': 1900, 'height': 1000})
    p2 = c2.new_page()
    E.login(p2, 'editor2')
    p2.goto(E.BASE + '/ie-list', wait_until='networkidle')
    p2.wait_for_timeout(1200)
    ed2_mine_before = p2.locator('tr.mrow[data-key="%s"] .tag-mine' % M1).count()
    open_edit(p2)
    ed2_before = _editable(p2)
    _shot_el(p2, 'table.zt[data-zone="%s"]' % ZONE, 'S14_C658_0_換人前_editor2看到的表')
    # ★★實查後改過的一條(★D6 同族:★SQL 寫錯的話量到的是【0 列】而不是【查不到】——
    #   ★那會被讀成「沒有人被分派」)。★`ie_assignments` 的鍵是 (header_id, user_id),
    #   ★★不是 (model_id, assigned_to);★Model → header 要經 `ob_articles` 回推
    #   (`database.py::_model_header_ids` 逐字)。
    ASG_SQL = ('SELECT DISTINCT u.username FROM ie_assignments a '
               'JOIN sys_users u ON a.user_id=u.id '
               'WHERE a.header_id IN (SELECT DISTINCT header_id FROM ob_articles '
               '                      WHERE model_id=? AND header_id IS NOT NULL)')
    asg_before = sorted(r[0] for r in E.qdb(ASG_SQL, (MID,)))
    n_asg_before = len(asg_before)
    # ★★D4 基準的另一半:★換人【之前】新 editor 打同一支就該被擋 ——
    #   ★不先量的話,★換人後那個 200【證明不了是換人帶來的】(★他可能本來就打得進去)。
    ap_base = E.qdb('SELECT allowance_pct FROM model_ie_process WHERE model_id=? ORDER BY id',
                    (MID,))
    st_put2_base, _bb = E.api_as('editor2', 'PUT', '/api/model/%d/ie_row' % MID,
                                 {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                                  'allowance_pct': 22})
    ap_base2 = E.qdb('SELECT allowance_pct FROM model_ie_process WHERE model_id=? ORDER BY id',
                     (MID,))

    # ══ ★前置:★送審 → 通過 → ★反審核(★裁定 2 說的是【★反審核【後】】)═════════
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')

    def reviews():
        pm.goto(E.BASE + '/ie/reviews', wait_until='networkidle')
        pm.wait_for_timeout(900)

    st_sub = None
    try:
        open_edit(pe)
        with pe.expect_response(lambda r: '/review/submit' in r.url, timeout=20000) as ri:
            pe.locator('#btn-submit-review').first.click()
            try:
                pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pe.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_sub = ri.value.status
    except Exception as ex:
        st_sub = '★沒發出:%s' % str(ex)[:110]
    pe.wait_for_timeout(1000)
    _rid = E.qdb("SELECT id FROM ie_review WHERE status='pending' ORDER BY id DESC LIMIT 1")
    rid = _rid[0][0] if _rid else None

    st_ap = None
    try:
        reviews()
        with pm.expect_response(lambda r: '/approve' in r.url, timeout=15000) as ri:
            pm.locator('#panel-queue .qcard button:has-text("確認通過")').first.click()
            try:
                pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pm.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_ap = ri.value.status
    except Exception as ex:
        st_ap = '★沒發出:%s' % str(ex)[:110]
    pm.wait_for_timeout(1500)

    st_un = None
    try:
        reviews()
        pm.locator('#tab-hist').click()
        pm.wait_for_timeout(800)
        with pm.expect_response(lambda r: '/unapprove' in r.url, timeout=15000) as ri:
            pm.locator('#btn-unapprove-%s' % rid).first.click()
            try:
                pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pm.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_un = ri.value.status
    except Exception as ex:
        st_un = '★沒發出:%s' % str(ex)[:110]
    pm.wait_for_timeout(1500)
    n_unappr = E.qdb("SELECT COUNT(*) FROM ie_review WHERE status='unapproved'")[0][0]

    # ══ ★★換人:★manager 真右鍵 → 再指派 → ★真打【★另一個】editor 的帳號 ═══════
    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pm.wait_for_timeout(1200)
    reasg_err, ctx_items = '', []
    try:
        A1.row_of_model(pm, M1).first.click(button='right')
        pm.wait_for_selector('#ctx', state='visible', timeout=5000)
        ctx_items = pm.evaluate(
            """() => Array.from(document.querySelectorAll('#ctx [id]'))
                 .filter(x => x.offsetParent !== null)
                 .map(x => ((x.innerText || '').trim() || x.id))""")
        pm.locator('#ctx-assign').click()
        pm.wait_for_timeout(400)
        _shot_el(pm, '#atlas-dlg', 'S14_C658_1_再指派輸入框_要打的是另一個editor')
        A1.dlg_prompt(pm, E.USERS['editor2'])      # ★★換人:打的是 s7ed2,★不是 s7ed
    except Exception as ex:
        reasg_err = str(ex)[:150]
    pm.wait_for_timeout(1500)
    assignees = sorted(r[0] for r in E.qdb(ASG_SQL, (MID,)))
    n_asg_after = len(assignees)

    # ══ ③【★該擋的】★原來那個 editor(s7ed)★失去編輯權 ════════════════════════
    pe.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pe.wait_for_timeout(1200)
    ed1_mine_after = pe.locator('tr.mrow[data-key="%s"] .tag-mine' % M1).count()
    open_edit(pe)
    ed1_after = _editable(pe)
    # ★★據實命名:★裁定 2 ★沒說「前一個要被拔掉」⇒ ★這一張★量到什麼就叫什麼。
    #   ★★上一次跑它叫 `…_原editor改不動` —— ★那是【★拍之前就先寫好結論】的檔名,
    #   ★而★實得正好相反(★仍改得動、`PUT ie_row` 200、DB 真的被改)
    #   ⇒ ★★檔名與實得打架時,★下一棒信的是檔名 ⇒ ★會被帶錯。★∴ 改名重跑。
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_C658_2_換人後_原editor還在不在')
    ap0 = E.qdb('SELECT allowance_pct FROM model_ie_process WHERE model_id=? ORDER BY id',
                (MID,))
    st_put1, _b1 = E.api_as('editor', 'PUT', '/api/model/%d/ie_row' % MID,
                            {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                             'allowance_pct': 33})
    ap1 = E.qdb('SELECT allowance_pct FROM model_ie_process WHERE model_id=? ORDER BY id',
                (MID,))

    # ══ ★★對照組:★新的那個 editor(s7ed2)★★改得動 ════════════════════════════
    p2.goto(E.BASE + '/ie-list', wait_until='networkidle')
    p2.wait_for_timeout(1200)
    ed2_mine_after = p2.locator('tr.mrow[data-key="%s"] .tag-mine' % M1).count()
    ed2_mine_attr = p2.locator('tr.mrow[data-key="%s"]' % M1).first.get_attribute('data-mine')
    open_edit(p2)
    ed2_after = _editable(p2)
    _shot_el(p2, 'table.zt[data-zone="%s"]' % ZONE, 'S14_C658_3_換人後_新editor改得動')
    st_put2, _b2 = E.api_as('editor2', 'PUT', '/api/model/%d/ie_row' % MID,
                            {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                             'allowance_pct': 44})
    ap2 = E.qdb('SELECT allowance_pct FROM model_ie_process WHERE model_id=? ORDER BY id',
                (MID,))

    # ══ ★★判準只落在【裁定 2 逐字說的那件事】上 ═══════════════════════════════
    #   ★裁定 2 逐字:「★反審核後★可指派給【★任何】editor」——
    #     ★它說的是【★派得過去、★而且那個人真的拿得到編輯權】。
    #   ★★它★沒有★說「★原來那個 editor 要失去編輯權」⇒ ★★那一項★不列入判準
    #     (★工單逐字「不加 Jim 沒說的東西」)—— ★★但★量、★★據實記(見下方 rec)。
    #   ★★實查(★寫下來讓它可被推翻):`database.py::set_ie_assignment` 是
    #     `INSERT OR IGNORE` ⇒ ★分派是【★疊加】的,★不是【換掉】的
    #     ⇒ ★「換人」在這個系統裡的實際語意 = 【★多一個人拿得到】,★不是【前一個被拔掉】。
    ok = bool(
        not reasg_err
        and st_un == 200 and n_unappr >= 1                      # ★裁定 2 的前提:反審核過了
        and N_ROWS > 0 and ed1_before > 0                       # ★D4 基準不為 0
        # ★★基準的另一半:★換人【前】新 editor 是【拿不到】的(畫面 0 / API 403 / DB 沒動)
        and ed2_before == 0 and st_put2_base == 403 and ap_base2 == ap_base
        and E.USERS['editor2'] in assignees                     # ★★真的派給了【另一個】editor
        # ★★而且【他真的拿得到】—— 畫面、API、資料層三層都翻過來
        and ed2_mine_after >= 1 and ed2_mine_attr == '1'
        and ed2_after > 0 and st_put2 == 200 and ap2 != ap1)

    rec.add('裁定2', 'R2-1 反審核後可指派給【任何】editor(★換人那一半)', '過' if ok else '不過',
            '★★C-641 K-8 只驗到【再指派得動】(★指派回同一個 s7ed);'
            '★本段補的是【★換人】—— ★種子多建一個 editor `s7ed2`(★種子只准建帳號);'
            '★前提:送審 %s → 確認通過 %s → ★★反審核 %s、`ie_review` unapproved %d 筆;'
            '★★D4 基準(★換人前):表上 %d 列、s7ed 可改節點 **%d**(> 0)、'
            's7ed2 可改節點 **%d**(= 0)、s7ed2 端 `.tag-mine` %d;'
            '★①② manager 真右鍵 → `ctx-assign` → ★真打 **%s**(★另一個 editor)→ 確定'
            '(例外:%s;右鍵可見項 %s)⇒ `ie_assignments` %d → %d 列、'
            '★★assignee = %s(★★清單裡有【另一個】editor);'
            '★★D4 基準的另一半(★換人【前】):s7ed2 `PUT ie_row` → **%s**(要 403)、'
            '★DB allowance_pct %s(★沒被改)⇒ ★換人後那個 200 才證明得了東西;'
            '★★★據實記(★裁定 2 ★沒說這一項 ⇒ ★量、★不列入判準):★原 editor s7ed 換人後'
            '`.tag-mine` 1 → **%d**、可改節點 %d → **%d**、`PUT ie_row` → **%s**、'
            'DB allowance_pct %s ——★★實查 `set_ie_assignment` 是 `INSERT OR IGNORE`'
            '⇒ ★分派是【疊加】不是【換掉】,★∴「換人」在本系統的語意 = 【多一個人拿得到】;'
            '★要不要把前一個拔掉 ⇒ ★★Jim 沒裁定,★據實記給下一棒,★不自己補規則;'
            '★★對照組(D2 另一半)新 editor s7ed2:`.tag-mine` %d → **%d**(data-mine=%s)、'
            '可改節點 %d → **%d**、`PUT ie_row` → **%s**、★DB %s → %s(★★真的改了)'
            ' ⇒ ★不是「兩個都改不動」= 指派功能壞掉的那種綠'
            % (st_sub, st_ap, st_un, n_unappr,
               N_ROWS, ed1_before, ed2_before, ed2_mine_before,
               E.USERS['editor2'], reasg_err or '無', ctx_items,
               n_asg_before, n_asg_after, assignees,
               st_put2_base,
               '★沒被改' if ap_base2 == ap_base else '★★被改了 %s' % (ap_base2,),
               ed1_mine_after, ed1_before, ed1_after, st_put1,
               '★沒被改(與基準相同)' if ap1 == ap0 else '★★被改了 %s' % (ap1,),
               ed2_mine_before, ed2_mine_after, ed2_mine_attr,
               ed2_before, ed2_after, st_put2, ap1, ap2),
            '' if ok else '系統錯',
            'S14_C658_{0,1,2,3}_*.png')
    print('★裁定2 換人:assignee=%s / s7ed %d→%d PUT %s / s7ed2 %d→%d PUT %s ⇒ %s'
          % (assignees, ed1_before, ed1_after, st_put1,
             ed2_before, ed2_after, st_put2, '過' if ok else '不過'))
    print('★前提:送審 %s / 通過 %s / 反審核 %s / unapproved %d'
          % (st_sub, st_ap, st_un, n_unappr))
    print('★DB allowance_pct 基準 %s → 被擋後 %s → 對照組後 %s' % (ap0, ap1, ap2))
    print('★.tag-mine:s7ed 1→%d / s7ed2 %d→%d' % (ed1_mine_after, ed2_mine_before, ed2_mine_after))
    ce.close()
    c2.close()
    cm.close()
    return 0 if ok else 1
