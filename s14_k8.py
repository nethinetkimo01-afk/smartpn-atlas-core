# -*- coding: utf-8 -*-
r"""★S14 · K8(角色 editor / s7ed)· ★第一段 —— E-1 ~ E-5 + E-0a。

★為什麼另開一支(★不塞進 `s14_roles.py` / `s14_k9.py`):★那兩支各 613 / 450 行,
  ★而 K8 的前置(★editor 自己從列表頁進去)與 K9(manager 先審)不同 ——
  ★混在一起改一邊會弄壞另一邊(★與 C-646 開 `s14_k9.py` 的理由同一個)。
★★不得把幕 2／幕 3 的綠搬過來當 K8 的證據:
  ★幕的口徑是【流程走得通】;★K8 的口徑是【★這個角色在他自己的畫面上
  ① 看得到什麼 ② 按得動什麼 ③ 該擋的有沒有擋】—— ★同一件事的兩種口徑。
★真畫面(D1):★真雙擊、真點分區標題、真打字、真按 Tab;
  ★API 只用在【驗閘】那一層(D2 ②),★不拿來造資料。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _fp_ie, _shot_el


def _n_appr(mid):
    return E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?',
                 (mid,))[0][0]


def act21(br, rec):
    r"""★角色 editor(s7ed)· ★第一段:E-1 / E-2 / E-3 / E-4 / E-5 / E-0a。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, _m3 = A1.run_act1(br)      # ★前置(manager 真畫面:建 Model → 掛 ART → 分派)
    MID = int(mid)
    SEG, ZONE = 'cutting', '裁斷機'

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')

    # ══ E-1 ★① 看得到什麼(★他自己的 IE 總表)════════════════════════════════
    pe.goto('%s/ie-list' % E.BASE, wait_until='networkidle')
    pe.wait_for_selector('tr.mrow', timeout=15000)
    seen = pe.evaluate(
        "() => ({cols: Array.from(document.querySelectorAll('#grid thead th'))"
        "  .map(x => (x.innerText||'').trim()),"
        " models: document.querySelectorAll('tr.mrow').length,"
        " btns: Array.from(document.querySelectorAll('button'))"
        "  .filter(b => b.offsetParent !== null).map(b => b.id).filter(x => x),"
        " mine: document.querySelectorAll('.tag-mine').length,"
        " entry: document.querySelectorAll('td.mk.model-entry').length})")
    E.shot(pe, 'S14_E-1_editor的IE總表')
    ok_e1 = (seen['models'] > 0 and len(seen['cols']) > 0 and seen['mine'] >= 1
             and seen['entry'] >= 1)
    rec.add('角色editor', 'E-1', '過' if ok_e1 else '不過',
            '★K8 逐字「登入 → 看 IE 總表」·★① 看得到什麼:Model %d 列(要 > 0)、'
            '表頭 %s;★看得見的按鈕 %s;★★裁定 7「我的」標示:`.tag-mine` %d 個(要 ≥1);'
            '★可進編輯的入口格 `td.mk.model-entry` %d 個(要 ≥1)'
            % (seen['models'], seen['cols'], seen['btns'], seen['mine'], seen['entry']))

    # ══ E-2 ★② 按得動什麼:★★真雙擊【model 那一格】才進得去 ═════════════════
    #   ★母本鐵則(ie_list.html L247 逐字):「★只能按 model 進入編輯,★鞋名層與
    #     ART 層都不行」⇒ ★這一步的【對照組】就寫在同一條規則裡:
    #     ★雙擊鞋名格／ART 格 ★不得進編輯 —— ★只驗「進得去」是半個判準。
    url0 = pe.url
    pe.locator('tr.mrow td.shoe').first.dblclick()
    pe.wait_for_timeout(900)
    url_shoe = pe.url
    pe.locator('tr.mrow td.arts-cell').first.dblclick()
    pe.wait_for_timeout(900)
    url_art = pe.url
    _shot_el(pe, '#grid', 'S14_E-2a_雙擊鞋名格與ART格不進編輯')
    pe.locator('tr.mrow td.mk').first.dblclick()
    try:
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    except Exception:
        pass
    url_mk = pe.url
    in_edit = '/ie-edit' in url_mk
    n_zone = pe.evaluate("() => document.querySelectorAll('table.zt[data-zone]').length")
    E.shot(pe, 'S14_E-2b_雙擊model格進到編輯頁')
    ok_e2 = (in_edit and n_zone > 0
             and '/ie-edit' not in url_shoe and '/ie-edit' not in url_art)
    rec.add('角色editor', 'E-2', '過' if ok_e2 else '不過',
            '★K8 逐字「雙擊 model 進編輯」·★② 按得動:★真雙擊 `td.mk` ⇒ 網址 %s、'
            '分區表格 %d 個(要 > 0);★★對照組(母本鐵則「只能按 model 進入編輯」):'
            '雙擊鞋名格後網址 %s、雙擊 ART 格後網址 %s ⇒ ★都沒有進編輯頁(★起點 %s)'
            % (url_mk.replace(E.BASE, ''), n_zone, url_shoe.replace(E.BASE, ''),
               url_art.replace(E.BASE, ''), url0.replace(E.BASE, '')))

    # ══ E-3 ★折疊／展開分區(★真點分區標題列)═══════════════════════════════
    def zone_state():
        return pe.evaluate(
            """(z) => {const t = document.querySelector('table.zt[data-zone="'+z+'"]');
              if (!t) return null;
              const tb = t.querySelector('tbody');
              const h = t.querySelector('tr.zone-h');
              return {collapsed: t.getAttribute('data-collapsed'),
                      caret: h ? (h.querySelector('.caret')||{}).textContent : null,
                      vis_rows: Array.from(tb.querySelectorAll('tr'))
                        .filter(r => r.offsetParent !== null).length};}""", ZONE)
    st0 = zone_state()
    pe.locator('table.zt[data-zone="%s"] tr.zone-h' % ZONE).first.click()
    pe.wait_for_function(
        "z => {const t=document.querySelector('table.zt[data-zone=\"'+z+'\"]');"
        " return t && t.getAttribute('data-collapsed') === '1';}", arg=ZONE, timeout=8000)
    st1 = zone_state()
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-3a_分區折疊後')
    pe.locator('table.zt[data-zone="%s"] tr.zone-h' % ZONE).first.click()
    pe.wait_for_function(
        "z => {const t=document.querySelector('table.zt[data-zone=\"'+z+'\"]');"
        " return t && t.getAttribute('data-collapsed') === '0';}", arg=ZONE, timeout=8000)
    st2 = zone_state()
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-3b_分區展開後')
    # ★D4:★基準 = 折疊之前看得見的列數,★必須 > 0(★0 的話 0→0→0 是恆綠)
    ok_e3 = (st0 and st0['vis_rows'] > 0 and st1['vis_rows'] == 0
             and st2['vis_rows'] == st0['vis_rows']
             and st1['collapsed'] == '1' and st2['collapsed'] == '0'
             and st1['caret'] == '▶' and st2['caret'] == '▼')
    rec.add('角色editor', 'E-3', '過' if ok_e3 else ('不過' if (st0 and st0['vis_rows']) else '未取得證據'),
            '★K8 逐字「折疊/展開分區」·★② 按得動:★真點分區標題列(★不是呼叫 `toggleZone()`)'
            ' ⇒ ★看得見的列數 %s → %s → %s;★`data-collapsed` %s → %s → %s;'
            '★caret %s → %s → %s;★★D4 基準 = %s(★必須 > 0,★否則 0→0→0 是恆綠)'
            % (st0 and st0['vis_rows'], st1['vis_rows'], st2['vis_rows'],
               st0 and st0['collapsed'], st1['collapsed'], st2['collapsed'],
               st0 and st0['caret'], st1['caret'], st2['caret'],
               st0 and st0['vis_rows']))

    # ══ E-4 ★逐格填值(★真打字;★③ 落到 DB)═══════════════════════════════════
    def newseq():
        z = S3.read_zone(pe, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    # ★★D6 工具先驗(★本輪自己踩到的):★先把【這一區畫面上真的有哪幾格】讀出來,
    #   ★再決定要打哪幾格 —— ★不憑「別的分區有 `pn`」就假設這一區也有。
    #   ★實得:★★裁斷機★沒有「工序名(`pn`)」那一欄(它的表頭是 部件／材料／層數／
    #     片數/雙／標準刀數/H／連刀／寬放率%…),★`pn` 在【針車主流】那一區才有。
    #   ★★不先驗的話:第一次跑報「打不進去」,★看起來像系統缺陷,★其實是量測寫錯。
    avail = pe.evaluate(
        """(z) => {const t = document.querySelector('table.zt[data-zone="'+z+'"]');
          const tr = t && t.querySelector('tbody tr[data-seq]');
          if (!tr) return [];
          return Array.from(tr.querySelectorAll('input,select'))
            .filter(x => !x.disabled && !x.readOnly).map(x => x.className);}""", ZONE)
    WANT = (('part', None), ('cat', '皮'), ('lay', 4), ('qty', 2),
            ('cph', None), ('il', 1), ('ap', 10))
    n_db0 = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (MID,))[0][0]
    typed, typed_err = [], []
    for cph, nm in ((300, 'K8甲'), (250, 'K8乙')):
        sq = newseq()
        for cls, val in WANT:
            if cls not in avail:
                typed_err.append('%s/%s:★這一區沒有這一欄(D6 已先驗)' % (nm, cls))
                continue
            v = nm if cls == 'part' else (cph if cls == 'cph' else val)
            ok, err = S3.type_cell(pe, ZONE, sq, cls, v)
            if not ok:
                typed_err.append('%s/%s:%s' % (nm, cls, err))
        typed.append(nm)
        R._save(pe)
        pe.reload(wait_until='networkidle')
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    scr = pe.evaluate(
        "z => Array.from(document.querySelectorAll('table.zt[data-zone=\"'+z+'\"]"
        " tbody :is(input,select).part')).map(x => x.value).filter(v => v)", ZONE)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-4_editor逐格填完兩道')
    n_db1 = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (MID,))[0][0]
    db_row = E.qdb(
        "SELECT COALESCE(part_name,''), COALESCE(mat_cat,''), layers_per_cut,"
        ' qty_per_pair, cut_per_hour, interlock_cut, allowance_pct'
        ' FROM model_ie_process WHERE model_id=? ORDER BY id', (MID,))
    ok_e4 = (not typed_err and n_db0 == 0 and n_db1 == len(typed)
             and all(n in scr for n in typed)
             and all(n in [r[0] for r in db_row] for n in typed))
    rec.add('角色editor', 'E-4', '過' if ok_e4 else '不過',
            '★K8 逐字「逐格填值」·★★D6 工具先驗:★這一區畫面上真的可改的格 %s '
            '⇒ ★★裁斷機【沒有工序名 `pn`】(它在針車主流才有)⇒ 改打它真的有的 %s;'
            '★② 按得動:真點真打(逐字元)%d 道 × %d 格,★打不進去的 %s;'
            '★① 看得到:畫面上部件欄 %s;★③ 落地:`model_ie_process` %d → %d 列'
            '(★D4 基準 %d)、DB 逐欄 %s'
            % (avail, [c for c, _ in WANT], len(typed), len(WANT),
               typed_err or '無', scr, n_db0, n_db1, n_db0, db_row))

    # ══ E-5 ★Tab 向右跳 ═══════════════════════════════════════════════════════
    #   ★★判準是【焦點真的往右移一格】—— ★不是「按了沒報錯」。
    #   ★逐步印出 activeElement 的 class 序列(★看得出它跳到哪一格)。
    seq1 = pe.evaluate(
        "z => {const r = document.querySelector('table.zt[data-zone=\"'+z+'\"]"
        " tbody tr[data-seq]'); return r ? r.getAttribute('data-seq') : null;}", ZONE)
    first = pe.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] :is(input,select).lay'
                       % (ZONE, seq1)).first
    S3.bring_into_view(pe, first)
    first.click()
    chain = [pe.evaluate("() => {const a = document.activeElement;"
                         " return a && a.className ? a.className : null;}")]
    for _ in range(4):
        pe.keyboard.press('Tab')
        pe.wait_for_timeout(90)
        chain.append(pe.evaluate("() => {const a = document.activeElement;"
                                 " return a && a.className ? a.className : null;}"))
    same_row = pe.evaluate(
        "() => {const a = document.activeElement, tr = a && a.closest('tr');"
        " return tr ? tr.getAttribute('data-seq') : null;}")
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_E-5_Tab向右跳之後的焦點')
    moved = len([c for c in chain if c]) == len(chain) and len(set(chain)) > 1
    ok_e5 = (moved and chain[0] and 'lay' in chain[0] and same_row == seq1)
    rec.add('角色editor', 'E-5', '過' if ok_e5 else '不過',
            '★K8 逐字「Tab 向右跳」·★② 按得動:★真按 Tab 四次,★焦點 class 逐步 %s'
            '(★起點是 `lay` 那一格);★★仍在同一列 data-seq=%s(起點 %s);'
            '★★判準是【焦點真的移動】而不是「按了沒報錯」⇒ 不同的格子數 %d(要 > 1)'
            % (chain, same_row, seq1, len(set(chain))))

    # ══ E-0a ★③ 該擋的有沒有擋:★【鎖定／解鎖】是 manager 專屬 ═══════════════
    #   ★★三層 + 對照組;★★基準先由【對照組】做出來(D4):
    #     ★manager 先真的鎖一次(approved 0 → 1)—— ★沒有這一步,editor 那一邊
    #     量到的「表沒有變」是 0 → 0,★恆綠、證不到任何事。
    cm = br.new_context(viewport={'width': 1680, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    pm.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
            wait_until='networkidle')
    pm.wait_for_selector('table.zt[data-zone]', timeout=15000)
    mgr_lock_btn = pm.evaluate(
        "() => ['btn-approve-stage','btn-unlock-stage'].map(i => {const b ="
        " document.getElementById(i); return {id: i, vis: !!(b && b.offsetParent !== null)};})")
    _shot_el(pm, '.top', 'S14_E-0a1_對照組_manager看得到鎖定鈕')
    appr0 = _n_appr(MID)
    st_m_lock, _b = E.api_as('manager', 'POST', '/api/model/%s/lock' % MID,
                             {'eolr': 120})
    appr1 = _n_appr(MID)

    pe.reload(wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    ed_lock_btn = pe.evaluate(
        "() => ['btn-approve-stage','btn-unlock-stage'].map(i => {const b ="
        " document.getElementById(i); return {id: i, vis: !!(b && b.offsetParent !== null)};})")
    _shot_el(pe, '.top', 'S14_E-0a2_editor看不到鎖定解鎖鈕')
    fp_pre = _fp_ie(MID)
    st_e_unlock, _b2 = E.api_as('editor', 'DELETE', '/api/model/%s/lock' % MID,
                                {'eolr': 120})
    appr2 = _n_appr(MID)
    fp_post = _fp_ie(MID)
    # ★對照組後半:★同一支 API manager 打得動(★不是「大家都被擋」)
    st_m_unlock, _b3 = E.api_as('manager', 'DELETE', '/api/model/%s/lock' % MID,
                                {'eolr': 120})
    appr3 = _n_appr(MID)
    cm.close()

    n_ed_vis = len([x for x in ed_lock_btn if x['vis']])
    n_mgr_vis = len([x for x in mgr_lock_btn if x['vis']])
    ok_e0a = (n_ed_vis == 0 and n_mgr_vis >= 1
              and st_m_lock == 200 and appr0 == 0 and appr1 == 1
              and st_e_unlock in (403, 405, 409) and appr2 == 1 and fp_pre == fp_post
              and st_m_unlock == 200 and appr3 == 0)
    rec.add('角色editor', 'E-0a', '過' if ok_e0a else ('不過' if appr1 else '未取得證據'),
            '★K8 逐字「他【不該看到】的:…鎖定」·★三層 + 對照組:'
            '★① 畫面:editor 端【設為鎖定版／解鎖】看得見的節點 %d 個(要 0)實得 %s;'
            '★對照組 manager 同一頁 %d 個(要 ≥1)實得 %s;'
            '★② API:editor 直呼 DELETE /api/model/%s/lock → %s(要 403/405/409);'
            '★對照組 manager 同一支 → %s(要 200)⇒ ★不是「大家都被擋」;'
            '★★③ 資料層:★被擋之後 `model_ie_stage_approved` 仍是 %d 列(★★要 1,不是 0'
            ' —— ★基準由對照組先做出來:manager 鎖 → %d → %d)、IE 指紋逐位元相同 = %s;'
            '★對照組收尾 manager 解鎖 → %d 列'
            % (n_ed_vis, ed_lock_btn, n_mgr_vis, mgr_lock_btn, MID,
               st_e_unlock, st_m_lock, appr2, appr0, appr1, fp_pre == fp_post, appr3))

    ce.close()

    out = ['```']
    out.append('★★K8 = 角色 editor(s7ed)· ★第一段(E-1 ~ E-5 + E-0a)')
    out.append('★★口徑:①看得到什麼 ②按得動什麼 ③該擋的有沒有擋'
               '(節點 0 + API 403/405/409 + ★回頭查 DB 沒改)')
    out.append('')
    out.append('★E-1 看 IE 總表 = %s' % ('過' if ok_e1 else '★不過'))
    out.append('   ★Model %d 列;表頭 %s' % (seen['models'], seen['cols']))
    out.append('   ★看得見的按鈕 %s' % (seen['btns'],))
    out.append('   ★裁定 7「我的」:`.tag-mine` %d 個;入口格 `td.mk.model-entry` %d 個'
               % (seen['mine'], seen['entry']))
    out.append('')
    out.append('★E-2 雙擊 model 進編輯 = %s' % ('過' if ok_e2 else '★不過'))
    out.append('   ★真雙擊 `td.mk` ⇒ %s;分區表格 %d 個'
               % (url_mk.replace(E.BASE, ''), n_zone))
    out.append('   ★★對照組(母本鐵則「只能按 model 進入編輯」):雙擊鞋名格 ⇒ %s;'
               '雙擊 ART 格 ⇒ %s(★都沒進編輯頁)'
               % (url_shoe.replace(E.BASE, ''), url_art.replace(E.BASE, '')))
    out.append('')
    out.append('★E-3 折疊/展開分區 = %s' % ('過' if ok_e3 else '★不過'))
    out.append('   ★看得見的列數 %s → %s → %s;`data-collapsed` %s → %s → %s;caret %s → %s → %s'
               % (st0 and st0['vis_rows'], st1['vis_rows'], st2['vis_rows'],
                  st0 and st0['collapsed'], st1['collapsed'], st2['collapsed'],
                  st0 and st0['caret'], st1['caret'], st2['caret']))
    out.append('   ★★D4 基準 %s(★必須 > 0)' % (st0 and st0['vis_rows'],))
    out.append('')
    out.append('★E-4 逐格填值 = %s' % ('過' if ok_e4 else '★不過'))
    out.append('   ★★D6 工具先驗:這一區真的可改的格 %s ⇒ ★裁斷機沒有工序名 `pn`'
               '(它在針車主流才有)⇒ 改打 %s' % (avail, [c for c, _ in WANT]))
    out.append('   ★真點真打 %d 道 × %d 格;打不進去的 %s'
               % (len(typed), len(WANT), typed_err or '無'))
    out.append('   ★畫面部件欄 %s;★DB `model_ie_process` %d → %d 列;DB 逐欄 %s'
               % (scr, n_db0, n_db1, db_row))
    out.append('')
    out.append('★E-5 Tab 向右跳 = %s' % ('過' if ok_e5 else '★不過'))
    out.append('   ★焦點 class 逐步 %s;仍在同一列 data-seq=%s(起點 %s)'
               % (chain, same_row, seq1))
    out.append('')
    out.append('★★E-0a ★不該看到:【鎖定／解鎖】= %s' % ('過' if ok_e0a else '★不過'))
    out.append('   ★① 畫面:editor %d 個(要 0)%s' % (n_ed_vis, ed_lock_btn))
    out.append('      ★對照組 manager %d 個(要 ≥1)%s' % (n_mgr_vis, mgr_lock_btn))
    out.append('   ★② API:editor DELETE /lock → %s(要 403/405/409);'
               '★對照組 manager 同一支 → %s(要 200)' % (st_e_unlock, st_m_unlock))
    out.append('   ★★③ 資料層:被擋之後 approved 表仍是 %d 列(★要 1,不是 0);'
               'IE 指紋逐位元相同 = %s' % (appr2, fp_pre == fp_post))
    out.append('      ★★基準(D4)由對照組先做出來:manager 鎖 → %d → %d;收尾解鎖 → %d'
               % (appr0, appr1, appr3))
    out.append('```')
    R.write_result('★角色 editor · K8 第一段(看總表／雙擊進編輯／折疊展開／逐格填／Tab／不該看到鎖定)',
                   out)
    return 0 if (ok_e1 and ok_e2 and ok_e3 and ok_e4 and ok_e5 and ok_e0a) else 1
