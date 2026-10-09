# -*- coding: utf-8 -*-
r"""★S14 · K8(角色 editor / s7ed)· ★第三段 —— E-9 按「合」/ E-10 按「解除」。

★分區用【針車主流】(★與第二段同一個理由:★那一區才有 `pn`;
  ★而「合」與「解除」掛在【實際人數格】旁,★兩區都有,★但要有工序名才看得出合的是哪兩道)。
★★這一段的兩個判準各自有一句【規格原文】在管:
   · 「合」：`ie_model_edit.html` L1205 逐字 —— ★「合併選取」只在選了 ≥2 道時才可按,
     ★★後端 `model_save_ie_group()` ★也擋(「合併至少要兩道」)、★前端只是先講清楚,
     ★★「★兩層都要有(15-6:不靠前端擋)」⇒ ★∴ D2 ② 那一層★要直呼 API 驗一次。
   · 「解除」：L1967 逐字 —— ★★解除合併★只刪群與人數,
     ★★各道原 `actual_operators` ★★一字不動(規格 8-9)
     ⇒ ★★這一條要★逐道比對【解除前 vs 解除後】,★不是只看群消失。
★真畫面(D1):真按鈕、真勾、真打字;★API 只用在【驗閘】那一層。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el


def act23(br, rec):
    r"""★角色 editor(s7ed)· ★第三段:E-9 / E-10。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)
    MID = int(mid)
    SEG, ZONE = 'stitching', '針車主流'

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')

    def open_edit():
        pe.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
                wait_until='networkidle')
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def newseq():
        z = S3.read_zone(pe, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def real_seqs():
        return pe.evaluate(
            "z => Array.from(document.querySelectorAll('table.zt[data-zone=\"'+z+'\"]"
            " tbody tr[data-seq]')).filter(t => !t.hasAttribute('data-newrow'))"
            ".map(t => +t.getAttribute('data-seq'))", ZONE)

    def n_group():
        return E.qdb('SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=?',
                     (MID,))[0][0]

    def ac_map():
        """★逐道的實際人數(★C-511:掛在 `model_ie_row_actual(row_id, eolr)`)。"""
        return {r[0]: r[1] for r in E.qdb(
            'SELECT p.seq, a.actual_operators FROM model_ie_process p'
            ' LEFT JOIN model_ie_row_actual a ON a.row_id = p.id AND a.eolr=120'
            ' WHERE p.model_id=? ORDER BY p.seq', (MID,))}

    # ══ 前置(★不計分):★四道,★而且★逐道實際人數不同 ════════════════════════
    #   ★★為什麼要逐道不同:★E-10 的判準是「解除之後【各道原值】一字不動」——
    #     ★四道都一樣(或都是 None)的話,★那一條★比不出東西來(D4 同型)。
    open_edit()
    for nt, nm, ac in ((30, 'K8三甲', 2), (45, 'K8三乙', 3),
                       (60, 'K8三丙', 4), (75, 'K8三丁', 5)):
        sq = newseq()
        S3.type_cell(pe, ZONE, sq, 'pn', nm)
        S3.type_cell(pe, ZONE, sq, 'nt', nt)
        S3.type_cell(pe, ZONE, sq, 'ap', 10)
        S3.type_cell(pe, ZONE, sq, 'ac', ac)
        R._save(pe)
        pe.reload(wait_until='networkidle')
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    SEQS = real_seqs()
    N0 = len(SEQS)
    ac0 = ac_map()
    g0 = n_group()

    # ══ E-9 ★按「合」════════════════════════════════════════════════════════
    n_mbtn = pe.evaluate(
        """(z) => {const t = document.querySelector('table.zt[data-zone="'+z+'"]');
          const all = Array.from(t.querySelectorAll('tbody tr[data-seq]'));
          return {real: all.filter(r => !r.hasAttribute('data-newrow'))
                    .map(r => r.querySelectorAll('button.btn-merge-row').length),
                  newrow: all.filter(r => r.hasAttribute('data-newrow'))
                    .map(r => r.querySelectorAll('button.btn-merge-row').length)};}""", ZONE)
    s_a, s_b = SEQS[0], SEQS[1]
    pe.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] button.btn-merge-row'
               % (ZONE, s_a)).first.click()
    pe.wait_for_selector('#merge-pick', state='visible', timeout=10000)
    pick = pe.evaluate(
        """() => {const rows = Array.from(document.querySelectorAll('#merge-pick-tbl tbody tr'));
          return {n_rows: rows.length,
                  cols: Array.from(document.querySelectorAll('#merge-pick-tbl thead th'))
                    .map(x => (x.innerText||'').trim()),
                  checked: rows.filter(r => r.querySelector(':is(input,select).mpick-ck').checked)
                    .map(r => +r.getAttribute('data-mpick-seq')),
                  names: rows.map(r => (r.querySelector('.mpick-name')||{}).innerText),
                  acts: rows.map(r => ((r.querySelector('.mpick-act')||{}).innerText||'').trim()),
                  has_hc: !!document.getElementById('merge-pick-hc')};}""")
    _shot_el(pe, '#merge-pick', 'S14_E-9a_合的挑選清單')

    # ── ★★③ 該擋的:★只勾一道就按確定 ⇒ ★對話框不關 + 錯誤字 + 群數不變 ──────
    pe.locator('#merge-pick-ok').first.click()
    pe.wait_for_timeout(600)
    blocked = pe.evaluate(
        """() => {const m = document.getElementById('merge-pick');
          const e = document.getElementById('merge-pick-err');
          return {still_open: !!(m && m.offsetParent !== null),
                  err_txt: e ? (e.innerText||'').trim() : null,
                  err_shown: !!(e && e.offsetParent !== null)};}""")
    g_after_block = n_group()
    _shot_el(pe, '#merge-pick', 'S14_E-9b_只勾一道按確定被擋下')
    # ── ★★D2 ②:★同一條規則★後端也要擋(L1205 逐字「兩層都要有」)──────────────
    st_api, body_api = E.api_as('editor', 'POST', '/api/model/%s/ie_group' % MID,
                                {'eolr': 120, 'segment': SEG, 'zone': ZONE,
                                 'seqs': [s_a], 'headcount': 9})
    g_after_api = n_group()

    # ── ★② 按得動:★勾第二道 + 填合計人數 → 確定 ──────────────────────────────
    HC = '9'
    pe.locator('#merge-pick-tbl tr[data-mpick-seq="%s"] :is(input,select).mpick-ck' % s_b).first.check()
    pe.locator('#merge-pick-hc').first.click()
    pe.keyboard.type(HC, delay=10)
    st_merge = {}
    try:
        with pe.expect_response(lambda r: '/ie_group' in r.url, timeout=20000) as ri:
            pe.locator('#merge-pick-ok').first.click()
        st_merge = {'status': ri.value.status, 'body': ri.value.text()[:120]}
    except Exception as ex:
        st_merge = {'status': None, 'body': str(ex)[:140]}
    pe.wait_for_timeout(1500)
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    g1 = n_group()
    grp_scr = pe.evaluate(
        """(z) => {const t = document.querySelector('table.zt[data-zone="'+z+'"]');
          const cell = t.querySelector('td[data-group-cell]');
          const inp = cell ? cell.querySelector(':is(input,select).ghc') : null;
          const un = cell ? cell.querySelector('button.btn-unmerge') : null;
          const rows = Array.from(t.querySelectorAll('tbody tr[data-seq]'))
            .filter(r => !r.hasAttribute('data-newrow'))
            .map(r => +r.getAttribute('data-seq'));
          return {has_cell: !!cell, rowspan: cell ? cell.getAttribute('rowspan') : null,
                  hc: inp ? inp.value : null, unmerge_txt: un ? (un.innerText||'').trim() : null,
                  order: rows};}""", ZONE)
    db_hc = E.qdb('SELECT h.headcount FROM model_ie_group_headcount h'
                  ' JOIN model_ie_process_group g ON g.id = h.group_id'
                  ' WHERE g.model_id=? AND h.eolr=120', (MID,))
    db_seqs = E.qdb('SELECT seqs FROM model_ie_process_group WHERE model_id=?', (MID,))
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-9c_合併之後的合計人數格')
    # ★★裁定 3(Jim 2026-08-18 已定案):★合併後【排在一起】就好,★★不限位置
    #   ⇒ ★只驗兩道相鄰(rowspan 蓋住連續兩列),★★不驗它排在第幾位
    adj = (grp_scr['rowspan'] == '2')
    ok_e9 = (N0 > 1 and g0 == 0
             and all(x == 1 for x in n_mbtn['real'])
             and all(x == 0 for x in n_mbtn['newrow'])
             and pick['n_rows'] == N0 and pick['checked'] == [s_a] and pick['has_hc']
             and blocked['still_open'] and blocked['err_shown'] and blocked['err_txt']
             and g_after_block == 0
             and st_api and st_api >= 400 and g_after_api == 0
             and st_merge.get('status') == 200 and g1 == 1
             and grp_scr['has_cell'] and adj and grp_scr['hc'] == HC
             and db_hc and str(int(float(db_hc[0][0]))) == HC)
    rec.add('角色editor', 'E-9', '過' if ok_e9 else ('不過' if N0 > 1 else '未取得證據'),
            '★K8 逐字「按【合】」·★① 看得到:真列逐列「合」鈕 %s、空白新增列 %s(要 0);'
            '★真按之後跳出挑選清單:列數 %d(= 該分區工序數 %d)、欄 %s、'
            '★★預設勾起 %s(★逐字「被按的那一列預設勾起來」⇒ 要 [%s])、'
            '名稱 %s、目前實際人數 %s、合計人數格 %s;'
            '★★③ 該擋的【兩層】(L1205 逐字「兩層都要有,不靠前端擋」):'
            '★畫面層 只勾一道按確定 ⇒ 對話框★還在 %s、錯誤字「%s」顯示 %s、群數 %d;'
            '★API 層 直呼 POST /ie_group seqs=[%s] → HTTP %s(要 ≥400)、群數 %d;'
            '★② 按得動:勾第二道 + 填合計人數「%s」→ 確定 ⇒ HTTP %s、'
            '`model_ie_process_group` %d → %d、DB seqs %s、DB 合計人數 %s;'
            '★① 畫面:合計人數格 rowspan=%s(★★裁定 3:排在一起就好、★不限位置 ⇒ '
            '只驗相鄰)、格內值「%s」、解除鈕字面「%s」'
            % (n_mbtn['real'], n_mbtn['newrow'], pick['n_rows'], N0, pick['cols'],
               pick['checked'], s_a, pick['names'], pick['acts'], pick['has_hc'],
               blocked['still_open'], blocked['err_txt'], blocked['err_shown'],
               g_after_block, s_a, st_api, g_after_api, HC, st_merge.get('status'),
               g0, g1, db_seqs, db_hc, grp_scr['rowspan'], grp_scr['hc'],
               grp_scr['unmerge_txt']))

    # ══ E-10 ★按「解除」═══════════════════════════════════════════════════════
    ac_before = ac_map()
    un_seen = pe.evaluate(
        """(z) => {const t = document.querySelector('table.zt[data-zone="'+z+'"]');
          const b = t.querySelector('button.btn-unmerge');
          return {exists: !!b, visible: !!(b && b.offsetParent !== null),
                  txt: b ? (b.innerText||'').trim() : null};}""", ZONE)
    st_un = {}
    try:
        with pe.expect_response(lambda r: '/ie_group/' in r.url, timeout=20000) as ri:
            pe.locator('table.zt[data-zone="%s"] button.btn-unmerge' % ZONE).first.click()
            try:
                pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pe.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_un = {'status': ri.value.status, 'body': ri.value.text()[:120]}
    except Exception as ex:
        st_un = {'status': None, 'body': str(ex)[:140]}
    pe.wait_for_timeout(1500)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    g2 = n_group()
    ac_after = ac_map()
    cell_gone = pe.evaluate(
        "z => document.querySelectorAll('table.zt[data-zone=\"'+z+'\"]"
        " td[data-group-cell]').length", ZONE)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-10_解除之後合計人數格消失')
    # ★★規格 8-9:★各道原 `actual_operators` ★一字不動 ⇒ ★逐道比對
    #   ★★D4:★那幾個值★必須不是全 None —— ★全 None 的話「一字不動」是恆綠
    base_ac_ok = any(v is not None for v in ac_before.values())
    ac_same = (ac_before == ac_after)
    ok_e10 = (un_seen['exists'] and un_seen['visible']
              and st_un.get('status') == 200 and g1 == 1 and g2 == 0
              and cell_gone == 0 and base_ac_ok and ac_same)
    rec.add('角色editor', 'E-10', '過' if ok_e10 else ('不過' if base_ac_ok else '未取得證據'),
            '★K8 逐字「按【解除】」·★① 看得到:解除鈕 存在 %s／看得見 %s／字面「%s」;'
            '★② 按得動:真按 → HTTP %s;'
            '★③ 落地:`model_ie_process_group` %d → %d、畫面合計人數格 %d 個(要 0);'
            '★★規格 8-9(L1967 逐字「解除合併只刪群與人數,★各道原 actual_operators 一字不動」):'
            '★逐道比對 解除前 %s → 解除後 %s ⇒ ★逐道相同 = %s;'
            '★★D4:那幾個值不是全 None = %s(★全 None 的話「一字不動」是恆綠)'
            % (un_seen['exists'], un_seen['visible'], un_seen['txt'],
               st_un.get('status'), g1, g2, cell_gone,
               ac_before, ac_after, ac_same, base_ac_ok))

    ce.close()
    out = ['```']
    out.append('★★K8 = 角色 editor(s7ed)· ★第三段(E-9 合 / E-10 解除)')
    out.append('')
    out.append('★E-9 按「合」= %s' % ('過' if ok_e9 else '★不過'))
    out.append('   ★① 真列逐列「合」鈕 %s;空白新增列 %s(要 0)'
               % (n_mbtn['real'], n_mbtn['newrow']))
    out.append('   ★挑選清單:列數 %d(= 該分區工序數 %d)、欄 %s'
               % (pick['n_rows'], N0, pick['cols']))
    out.append('   ★★預設勾起 %s(逐字「被按的那一列預設勾起來」);名稱 %s;目前實際人數 %s'
               % (pick['checked'], pick['names'], pick['acts']))
    out.append('   ★★③ 該擋的【兩層】(L1205 逐字「兩層都要有,不靠前端擋」):')
    out.append('      · 畫面層:只勾一道按確定 ⇒ 對話框還在 %s、錯誤字「%s」、群數 %d'
               % (blocked['still_open'], blocked['err_txt'], g_after_block))
    out.append('      · API 層:直呼 POST /ie_group seqs=[%s] → HTTP %s(要 ≥400)、群數 %d'
               % (s_a, st_api, g_after_api))
    out.append('   ★② 勾第二道 + 合計人數「%s」→ 確定 ⇒ HTTP %s;群 %d → %d;'
               'DB seqs %s;DB 合計人數 %s'
               % (HC, st_merge.get('status'), g0, g1, db_seqs, db_hc))
    out.append('   ★★裁定 3(排在一起就好、不限位置)⇒ 只驗相鄰:合計人數格 rowspan=%s、'
               '格內值「%s」、解除鈕「%s」'
               % (grp_scr['rowspan'], grp_scr['hc'], grp_scr['unmerge_txt']))
    out.append('')
    out.append('★E-10 按「解除」= %s' % ('過' if ok_e10 else '★不過'))
    out.append('   ★① 解除鈕 存在 %s／看得見 %s／「%s」;★② 真按 → HTTP %s'
               % (un_seen['exists'], un_seen['visible'], un_seen['txt'],
                  st_un.get('status')))
    out.append('   ★③ 群 %d → %d;畫面合計人數格 %d 個(要 0)' % (g1, g2, cell_gone))
    out.append('   ★★規格 8-9:逐道比對 %s → %s ⇒ 逐道相同 = %s'
               % (ac_before, ac_after, ac_same))
    out.append('   ★★D4:那幾個值不是全 None = %s(全 None 的話「一字不動」是恆綠)'
               % base_ac_ok)
    out.append('```')
    R.write_result('★角色 editor 三 · K8 第三段(按「合」／按「解除」)', out)
    return 0 if (ok_e9 and ok_e10) else 1
