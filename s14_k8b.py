# -*- coding: utf-8 -*-
r"""★S14 · K8(角色 editor / s7ed)· ★第二段 —— E-6 工序旁【×】與【插入】/ E-7 機台下拉 /
    E-8 實際人數改值。

★為什麼另開一支(★不接在 `s14_k8.py` 後面):★那一支的前置停在【裁斷機】,
  ★而本段要的兩欄(機台下拉 `s-machine_type`、工序名 `pn`)★裁斷機那一區沒有
  —— ★C-648 的 D6 先驗已經把「哪一區有哪幾格」量出來過 ⇒ ★本段在【真的有那幾欄】
  的分區(★針車主流)量,★不是換個地方湊綠。
★真畫面(D1):真按鈕、真打字;★API 不拿來造資料。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el


def act22(br, rec):
    r"""★角色 editor(s7ed)· ★第二段:E-6 / E-7 / E-8。"""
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

    def wait_rows(n):
        pe.wait_for_function(
            "a => {const t = document.querySelector('table.zt[data-zone=\"'+a.z+'\"]');"
            " return t && Array.from(t.querySelectorAll('tbody tr[data-seq]'))"
            ".filter(r => !r.hasAttribute('data-newrow')).length === a.n;}",
            arg={'z': ZONE, 'n': n}, timeout=15000)

    # ══ 前置(★不計分):★editor 真打四道 —— ★D4 要的基準 N 在這裡做出來 ═════════
    open_edit()
    for nt, nm in ((30, 'K8二甲'), (45, 'K8二乙'), (60, 'K8二丙'), (75, 'K8二丁')):
        sq = newseq()
        S3.type_cell(pe, ZONE, sq, 'pn', nm)
        S3.type_cell(pe, ZONE, sq, 'nt', nt)
        S3.type_cell(pe, ZONE, sq, 'ap', 10)
        R._save(pe)
        pe.reload(wait_until='networkidle')
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    N0 = len(real_seqs())
    n_db0 = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (MID,))[0][0]

    # ══ E-6 ★工序旁【×】與【插入】═════════════════════════════════════════════
    #   ★逐字(`ie_model_edit.html` L945):「插」＝在★這一列下方插入、「×」＝刪這一道,
    #     ★兩顆都住在序號欄裡;★★常駐空白新增列【不給這兩顆鈕】——
    #     「在不存在的道下方插入」按得下去卻做不到事,★比沒有鈕更糟。
    #   ⇒ ★★那一句話本身就是【對照組】:★真列上要有、★空白新增列上要沒有。
    btn = pe.evaluate(
        """(z) => {const t = document.querySelector('table.zt[data-zone="'+z+'"]');
          const all = Array.from(t.querySelectorAll('tbody tr[data-seq]'));
          const cnt = rs => rs.map(r => ({ins: r.querySelectorAll('button.btn-ins').length,
                                          del: r.querySelectorAll('button.btn-del').length}));
          return {real: cnt(all.filter(r => !r.hasAttribute('data-newrow'))),
                  newrow: cnt(all.filter(r => r.hasAttribute('data-newrow')))};}""", ZONE)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-6a_每一列序號欄的插與x')
    s_first = real_seqs()[0]
    pe.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] button.btn-ins'
               % (ZONE, s_first)).first.click()
    wait_rows(N0 + 1)
    N1 = len(real_seqs())
    n_db1 = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (MID,))[0][0]
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-6b_按插入之後多一列')
    pe.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] button.btn-del'
               % (ZONE, s_first + 1)).first.click()
    wait_rows(N0)
    N2 = len(real_seqs())
    n_db2 = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (MID,))[0][0]
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-6c_按x之後回到原本列數')
    ok_e6 = (N0 > 1 and N1 == N0 + 1 and N2 == N0
             and n_db1 == n_db0 + 1 and n_db2 == n_db0
             and bool(btn['real'])
             and all(x['ins'] == 1 and x['del'] == 1 for x in btn['real'])
             and all(x['ins'] == 0 and x['del'] == 0 for x in btn['newrow']))
    rec.add('角色editor', 'E-6', '過' if ok_e6 else ('不過' if N0 > 1 else '未取得證據'),
            '★K8 逐字「工序旁 × 與插入」·★① 看得到:真列逐列(插,×)= %s;'
            '★★對照組(`ie_model_edit.html` L945 逐字「常駐空白新增列★不給這兩顆鈕」):'
            '空白新增列 = %s(要 0/0);★② 按得動:★真按【插】列數 %d → %d、'
            '★真按【×】%d → %d;★③ 落地:`model_ie_process` %d → %d → %d;'
            '★★D4 基準 N = %d(★必須 > 1)'
            % (btn['real'], btn['newrow'], N0, N1, N1, N2,
               n_db0, n_db1, n_db2, N0))

    # ══ E-7 ★機台下拉 ═════════════════════════════════════════════════════════
    #   ★這一欄是 `<input class="s-machine_type" list="mtlist">` + `<datalist id="mtlist">`
    #     —— ★★選項★不是寫死的,是 `/api/machine_types?ie_segment=<段>` 撈回來的
    #     (`ie_model_edit.html` L829 逐字記過:不帶段參數會回全部 63 列)。
    #   ★★D4:★先印【選項有幾個】—— ★0 個的話「選得到」是恆綠(什麼都選不到也不會紅)。
    #   ★★C-741(2026-08-21):★這一欄已經是真的 `<select>` ⇒ ★`<datalist id="mtlist">`
    #     ★不再輸出,★選項改從 `<select>` 自己的 `<option>` 讀;★空值那一個不算機種。
    dl = pe.evaluate(
        """() => {const inp = document.querySelector('table.zt :is(input,select).s-machine_type');
          const list = inp ? inp.getAttribute('list') : null;
          const d = (inp && inp.tagName === 'SELECT') ? inp
                  : (list ? document.getElementById(list) : null);
          const os = d ? Array.from(d.querySelectorAll('option')).filter(o => o.value !== '')
                       : [];
          return {has_input: !!inp, list: list || '',
                  tag: inp ? inp.tagName : '',
                  n_opts: os.length, opts: os.slice(0, 5).map(o => o.value)};}""")
    sq_m = real_seqs()[0]
    pick = (dl['opts'] or [''])[0]
    ok_type, err_type = S3.type_cell(pe, ZONE, sq_m, 's-machine_type', pick)
    R._save(pe)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    scr_m = pe.evaluate(
        "a => {const tr = document.querySelector('table.zt[data-zone=\"'+a.z+'\"]"
        " tbody tr[data-seq=\"'+a.s+'\"]');"
        " const i = tr && tr.querySelector(':is(input,select).s-machine_type');"
        " return i ? i.value : null;}", {'z': ZONE, 's': sq_m})
    db_m = E.qdb("SELECT COALESCE(machine_type,''), COALESCE(equipment_type,'')"
                 ' FROM model_ie_process WHERE model_id=? AND seq=?', (MID, sq_m))
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-7_機台下拉選完之後')
    # ★★C-741:「有下拉」的判準從 `list=='mtlist'` 改成【tag 是 SELECT】——★變嚴不是放寬。
    ok_e7 = (dl['has_input'] and dl['tag'] == 'SELECT' and dl['n_opts'] > 0
             and ok_type and bool(pick) and scr_m == pick
             and bool(db_m) and pick in tuple(db_m[0]))
    rec.add('角色editor', 'E-7', '過' if ok_e7 else ('不過' if dl['n_opts'] else '未取得證據'),
            '★K8 逐字「機台下拉」·★① 看得到:那一格存在 %s、tag=%s(★C-741 起要 SELECT)、'
            '`list=%s`、★★下拉選項 %d 個(★D4:★必須 > 0,★否則「選得到」是恆綠)、前五個 %s;'
            '★② 按得動:真選入「%s」(選不進去:%s);'
            '★③ 落地:畫面回讀「%s」、DB (machine_type, equipment_type) = %s'
            % (dl['has_input'], dl['tag'], dl['list'], dl['n_opts'], dl['opts'], pick,
               err_type or '無', scr_m, db_m))

    # ══ E-8 ★實際人數改值 ═════════════════════════════════════════════════════
    #   ★★C-620:★實際人數★預設 ＝ 理論人數(`data-auto="1"`)⇒ ★★D4 的基準要先印:
    #     ★沒印的話「改成 X 之後是 X」在【本來就是 X】的情況下★也是綠的。
    #   ★★落地要查 `model_ie_row_actual(row_id, eolr)`(C-511:實際人數跟著版本走),
    #     ★不是查 `model_ie_process.actual_operators`。
    JS_AC = ("a => {const tr = document.querySelector('table.zt[data-zone=\"'+a.z+'\"]"
             " tbody tr[data-seq=\"'+a.s+'\"]'); const i = tr && tr.querySelector(':is(input,select).ac');"
             " return i ? {val: i.value, auto: i.getAttribute('data-auto')} : null;}")
    SQL_AC = ('SELECT a.actual_operators FROM model_ie_row_actual a'
              ' JOIN model_ie_process p ON p.id = a.row_id'
              ' WHERE p.model_id=? AND p.seq=? AND a.eolr=120')
    before = pe.evaluate(JS_AC, {'z': ZONE, 's': sq_m})
    db_ac0 = E.qdb(SQL_AC, (MID, sq_m))
    NEWAC = 7
    ok_ac, err_ac = S3.type_cell(pe, ZONE, sq_m, 'ac', NEWAC)
    R._save(pe)
    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    after = pe.evaluate(JS_AC, {'z': ZONE, 's': sq_m})
    db_ac1 = E.qdb(SQL_AC, (MID, sq_m))
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-8_實際人數改成7之後')
    base_ok = bool(before) and str(before['val']) != str(NEWAC)
    ok_e8 = bool(base_ok and ok_ac and after
                 and str(after['val']) not in ('', 'None')
                 and float(after['val']) == float(NEWAC)
                 and db_ac1 and float(db_ac1[0][0]) == float(NEWAC))
    rec.add('角色editor', 'E-8', '過' if ok_e8 else ('不過' if base_ok else '未取得證據'),
            '★K8 逐字「實際人數改值」·★★D4 基準:改之前畫面 %s(★C-620:預設 = 理論人數,'
            '`data-auto`=%s)、DB `model_ie_row_actual` %s ⇒ ★基準 ≠ 目標值 %s = %s;'
            '★② 按得動:真打 %s(打不進去:%s);★③ 落地:改之後畫面 %s、'
            '★`model_ie_row_actual(row_id, eolr=120)` %s'
            '(★C-511:實際人數跟著版本走 ⇒ ★不是查 `model_ie_process.actual_operators`)'
            % (before and before['val'], before and before['auto'], db_ac0, NEWAC,
               base_ok, NEWAC, err_ac or '無', after and after['val'], db_ac1))

    ce.close()
    out = ['```']
    out.append('★★K8 = 角色 editor(s7ed)· ★第二段(E-6 / E-7 / E-8)')
    out.append('★★分區用【針車主流】:★E-7 那一欄裁斷機沒有(C-648 的 D6 先驗已量過)')
    out.append('')
    out.append('★E-6 工序旁【×】與【插入】= %s' % ('過' if ok_e6 else '★不過'))
    out.append('   ★真列逐列(插,×)%s' % (btn['real'],))
    out.append('   ★★對照組:空白新增列 %s(要 0/0;L945 逐字「不給這兩顆鈕」)'
               % (btn['newrow'],))
    out.append('   ★列數 %d →(插)%d →(×)%d;DB %d → %d → %d;★D4 基準 N=%d(要 > 1)'
               % (N0, N1, N2, n_db0, n_db1, n_db2, N0))
    out.append('')
    out.append('★E-7 機台下拉 = %s' % ('過' if ok_e7 else '★不過'))
    out.append('   ★input 存在 %s、`list=%s`、★下拉選項 %d 個(D4 要 > 0)、前五個 %s'
               % (dl['has_input'], dl['list'], dl['n_opts'], dl['opts']))
    out.append('   ★真打「%s」⇒ 畫面回讀「%s」;DB (machine_type, equipment_type) = %s'
               % (pick, scr_m, db_m))
    out.append('')
    out.append('★E-8 實際人數改值 = %s' % ('過' if ok_e8 else '★不過'))
    out.append('   ★★D4 基準:改之前畫面 %s(`data-auto`=%s)、DB %s'
               % (before and before['val'], before and before['auto'], db_ac0))
    out.append('   ★真打 %s ⇒ 畫面 %s、★`model_ie_row_actual(row_id, eolr=120)` %s'
               % (NEWAC, after and after['val'], db_ac1))
    out.append('```')
    R.write_result('★角色 editor 二 · K8 第二段(工序旁 × 與插入／機台下拉／實際人數改值)', out)
    return 0 if (ok_e6 and ok_e7 and ok_e8) else 1
