# -*- coding: utf-8 -*-
r"""M-5 · 反審核。★只量不改(★量完才決定要不要改;★先量後改)。

Jim 逐字(任務清單 M-5):
  反審核:manager 從【已審核明細】找出來 -> 反審核 -> 綠字消失、IE 總表那一列變回空白、
  回到可指派 -> 再指派;
  同版再送審(V1->反審核->又送 V1)-> 記逐格差異:分區 | 第幾列 | 欄位名 | 舊值->新值,
  基準 = 綠字那一版的內容;送 V2 只記通過時間

★為什麼另開一支(★不搬 K9 / act7 的綠):
  ★K9(C-646/C-647)量的是【manager 這個角色 ①看得到 ②按得動 ③該擋的有沒有擋】;
  ★act7 7-11/7-12 量的是【流程走得通】。
  ★★而 M-5 逐字裡有一件★兩邊都沒量過:「★★IE 總表那一列★變回空白」——
    ★它跨兩頁(審核頁按反審核 -> IE 總表那一列),★兩支都只看單頁。
  ★∴ 本支把 M-5 的六條★在同一輪同一組資料上★從頭走一遍(★不是把別人的數字抄過來)。

★★每一條都附【基準】:★基準為 0 的一律當【恆綠】印出來並作廢(骨架二⑤ / D4)。
★真畫面(D1):真點鈕、真打字;★API 只用在驗閘那一層,★不拿來造資料。

用法:python _m5_verify.py [--headless]
"""
import json
import os
import sys

import s3_verify as S3
import sim7_env as E
from s14_roles import _fp_ie, _shot_el

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

EOLR = 120
SEG, ZONE = 'cutting', '裁斷機'
M1 = 'GD-M1'
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '_m5_verify_out.json')

# ★三道:實際人數 3 / 4 / 5、標準刀數逐列不同 ⇒ ★三欄加總 = 12(★不為 0,★不是恆綠)
ROWS = [
    {'mat_cat': 'PU', 'part_name': 'M5甲', 'layers_per_cut': 4, 'qty_per_pair': 2,
     'cut_per_hour': 300, 'interlock_cut': 1, 'allowance_pct': 10, 'actual_operators': 3},
    {'mat_cat': 'PU', 'part_name': 'M5乙', 'layers_per_cut': 5, 'qty_per_pair': 2,
     'cut_per_hour': 250, 'interlock_cut': 1, 'allowance_pct': 10, 'actual_operators': 4},
    {'mat_cat': 'PU', 'part_name': 'M5丙', 'layers_per_cut': 6, 'qty_per_pair': 1,
     'cut_per_hour': 200, 'interlock_cut': 1, 'allowance_pct': 10, 'actual_operators': 5},
]
# ★同版再送審要改的兩格(★只改【實際人數】—— ★它不帶動任何公式欄
#   ⇒ ★差異表該有幾列是【算得出來的】,★不會被衍生欄混進來)
EDITS = [(1, 3, 8), (2, 4, 9)]      # (第幾列 seq, 舊值, 新值)

# ── IE 總表那一列的三欄(★M-2 的口徑:cutting / stitching / assembly)────────
LIST_ROW = r"""(key) => {
  const tr = document.querySelector('tr.mrow[data-key="' + CSS.escape(key) + '"]')
          || Array.from(document.querySelectorAll('tbody tr'))
                  .find(t => (t.innerText || '').indexOf(key) >= 0);
  if (!tr) return {found: false};
  const mp = Array.from(tr.querySelectorAll('td'))
    .filter(td => (td.className || '').split(' ').indexOf('mp') >= 0)
    .map(td => (td.innerText || '').trim());
  return {found: true, mp: mp, all: (tr.innerText || '').replace(/\s+/g, ' ').trim()};
}"""

GREEN = r"""() => {
  const s = document.getElementById('stage-sel');
  if (!s) return {has_sel: false, n_green: 0, opts: []};
  const o = Array.from(s.options).map(x => ({t: (x.text || '').trim(),
      approved: x.getAttribute('data-approved'), style: x.getAttribute('style') || ''}));
  return {has_sel: true, n_green: o.filter(x => x.approved === '1').length, opts: o};
}"""

EDITABLE = ("() => Array.from(document.querySelectorAll('table.zt tbody input'))"
            ".filter(x => !x.disabled && !x.readOnly).length")

# ★審核記錄那一格的【逐格差異】—— ★使用者眼睛看到的那一份
HIST = r"""() => Array.from(document.querySelectorAll('#panel-hist table.hist tbody tr'))
  .map(tr => ({cells: Array.from(tr.querySelectorAll('td'))
                 .map(td => (td.innerText || '').replace(/\s+/g, ' ').trim()),
               html_has_unapprove: (tr.innerHTML || '').indexOf('unapprove(') >= 0}))"""


def _norm(seq, old, new):
    """★(第幾列, 舊值, 新值) 正規化成數 —— ★「3」與「3.0」是同一個數。"""
    return (int(seq), float(old), float(new))


def n_appr(mid):
    return E.qdb('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?',
                 (mid,))[0][0]


def diffs_of(rid):
    return [list(r) for r in E.qdb(
        'SELECT zone, seq, field_label, old_value, new_value FROM ie_review_cell_diff'
        ' WHERE review_id=? ORDER BY seq, field_label', (rid,))]


def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號\n' + log[-800:])
        return 2
    print('隔離庫種子:%s' % kv)
    srv = E.start_server()
    rep = {}

    def dump():
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)

    try:
        if not E.wait_health():
            print('server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _2, _3 = A1.run_act1(br)     # manager 真畫面:建 Model→掛 ART→分派
                MID = int(mid)
                rep['model_id'] = MID
                print('Model = %s' % MID)

                ce = br.new_context(viewport={'width': 1900, 'height': 1000})
                pe = ce.new_page()
                E.login(pe, 'editor')
                edit_url = '%s/ie-edit?model_id=%s&eolr=%s&segment=%s' % (
                    E.BASE, MID, EOLR, SEG)

                def open_edit(p):
                    p.goto(edit_url, wait_until='networkidle')
                    p.wait_for_selector('table.zt[data-zone]', timeout=15000)
                    p.wait_for_timeout(600)

                def list_row(p):
                    p.goto(E.BASE + '/ie-list', wait_until='networkidle')
                    p.wait_for_timeout(1500)
                    return p.evaluate(LIST_ROW, M1)

                def submit():
                    """editor 真按【送審】⇒ (HTTP, review id, 那一刻畫面停的版本)。"""
                    open_edit(pe)
                    sid = pe.evaluate(
                        "() => {const s = document.getElementById('stage-sel');"
                        " return s ? s.value : null;}")
                    st, body = None, ''
                    try:
                        with pe.expect_response(lambda r: '/review/submit' in r.url,
                                                timeout=20000) as ri:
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
                    r = E.qdb("SELECT id FROM ie_review WHERE status='pending'"
                              ' ORDER BY id DESC LIMIT 1')
                    return st, (r[0][0] if r else None), sid, body

                def reviews(p):
                    p.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
                    p.wait_for_selector('#main', state='visible', timeout=15000)
                    p.wait_for_timeout(800)

                def goto_hist(p):
                    reviews(p)
                    p.locator('#tab-hist').click()
                    p.wait_for_timeout(900)

                def approve(p):
                    """manager 在★審核頁★真按【確認通過】(★入口①,★不是編輯頁那顆鎖定)。"""
                    reviews(p)
                    try:
                        with p.expect_response(lambda r: '/approve' in r.url,
                                               timeout=15000) as ri:
                            p.locator('#panel-queue .qcard button:has-text("確認通過")'
                                      ).first.click()
                            try:
                                p.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                                p.locator('#atlas-dlg-ok').first.click()
                            except Exception:
                                pass
                        st = ri.value.status
                    except Exception as ex:
                        st = '★沒有發出 /approve:%s' % str(ex)[:120]
                    p.wait_for_timeout(1800)
                    return st

                # ══ 前置 · editor 逐格真打三道 ══════════════════════════════
                bad = []
                for i, row in enumerate(ROWS):
                    open_edit(pe)
                    z0 = S3.read_zone(pe, ZONE)
                    nr = [r for r in (z0['rows'] if z0 else []) if r['isnew']]
                    if not nr:
                        bad.append((i, '沒有可填的新列'))
                        break
                    seq = nr[-1]['seq']
                    for k, v in row.items():
                        ok, why = S3.type_cell(pe, ZONE, seq,
                                               S3.SRC_CLASS.get(k, 's-' + k), v)
                        if not ok:
                            bad.append((i, k, why))
                    pe.locator('#btn-save').click()
                    pe.wait_for_timeout(2200)
                rep['0_前置_打不進去的格'] = bad
                rep['0_前置_DB實際人數'] = [list(r) for r in E.qdb(
                    'SELECT p.seq, a.actual_operators FROM model_ie_row_actual a'
                    ' JOIN model_ie_process p ON p.id=a.row_id'
                    ' WHERE p.model_id=? AND a.eolr=? ORDER BY p.seq', (MID, EOLR))]
                dump()

                # ══ 基準 · 送審 V1 → manager 通過 → 綠字 / 總表數字 / 鎖住 ══
                st1, rid1, sid1, body1 = submit()
                rep['1_送審V1'] = {'http': st1, 'review_id': rid1, '畫面停的版本': sid1,
                                   'body': body1}
                st_ap1 = approve(pe.context.browser and None) if False else None
                cm = br.new_context(viewport={'width': 1900, 'height': 1000})
                pm = cm.new_page()
                E.login(pm, 'manager')
                st_ap1 = approve(pm)
                rep['1_通過V1_http'] = st_ap1
                goto_hist(pm)
                _shot_el(pm, '#panel-hist', 'M5_1_通過後的已審核明細')
                open_edit(pe)
                g0 = pe.evaluate(GREEN)
                ed0 = pe.evaluate(EDITABLE)
                _shot_el(pe, '.top', 'M5_1b_通過後editor端下拉那一版是綠字')
                lr0 = list_row(pe)
                E.shot(pe, 'M5_1c_通過後IE總表那一列有數字')
                rep['1_基準'] = {'綠字選項數': g0['n_green'], '下拉': g0['opts'],
                                 'approved表列數': n_appr(MID),
                                 'IE總表三欄': lr0.get('mp'), '總表那一列': lr0.get('all'),
                                 'editor可改格': ed0}
                base_green = g0['n_green']
                base_appr = n_appr(MID)
                base_mp = [c for c in (lr0.get('mp') or []) if c.strip()]
                dump()

                # ══ 條 1 · 從【已審核明細】找出來 → 反審核 ═══════════════════
                goto_hist(pm)
                seen = pm.evaluate(
                    """(rid) => {
                      const b = document.getElementById('btn-unapprove-' + rid);
                      const all = Array.from(document.querySelectorAll(
                        '#panel-hist table.hist tbody tr'));
                      return {exists: !!b, visible: !!(b && b.offsetParent !== null),
                              txt: b ? (b.innerText || '').trim() : null,
                              n_rows: all.length,
                              n_with_btn: all.filter(t => t.querySelector('button')).length};
                    }""", rid1)
                rep['2_反審核鈕'] = seen
                n_rev0 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]
                fp_before = _fp_ie(MID)
                un = {}
                try:
                    with pm.expect_response(lambda r: '/unapprove' in r.url,
                                            timeout=15000) as ri:
                        pm.locator('#btn-unapprove-%s' % rid1).first.click()
                        try:
                            pm.wait_for_selector('#atlas-dlg-ok', timeout=5000)
                            _shot_el(pm, '#atlas-dlg', 'M5_2_反審核確認框')
                            pm.locator('#atlas-dlg-ok').first.click()
                        except Exception:
                            pass
                    un = {'http': ri.value.status, 'body': ri.value.text()[:120]}
                except Exception as ex:
                    un = {'http': None, 'body': str(ex)[:140]}
                pm.wait_for_timeout(2000)
                goto_hist(pm)
                _shot_el(pm, '#panel-hist', 'M5_2b_反審核後明細多一列')
                n_rev1 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]
                last = E.qdb("SELECT status, COALESCE(reviewed_by,''),"
                             " COALESCE(reviewed_at,'') FROM ie_review"
                             ' ORDER BY id DESC LIMIT 1')
                rep['2_反審核'] = {'http': un.get('http'), 'ie_review列數': [n_rev0, n_rev1],
                                   '最後一列': [list(r) for r in last]}
                rep['★條1_從已審核明細找出來按得動'] = bool(
                    seen['visible'] and seen['txt'] == '反審核'
                    and un.get('http') == 200 and n_rev1 == n_rev0 + 1
                    and last and last[0][0] == 'unapproved'
                    and last[0][1] == E.USERS['manager'])
                dump()

                # ══ 條 2 · 綠字消失 ═════════════════════════════════════════
                open_edit(pe)
                g1 = pe.evaluate(GREEN)
                _shot_el(pe, '.top', 'M5_3_反審核後下拉綠字沒了')
                rep['3_反審核後'] = {'綠字選項數': g1['n_green'], '下拉': g1['opts'],
                                     'approved表列數': n_appr(MID)}
                rep['3_基準'] = {'綠字': base_green, 'approved表': base_appr}
                rep['★條2_綠字消失'] = bool(base_green > 0 and base_appr > 0
                                            and g1['n_green'] == 0 and n_appr(MID) == 0)
                rep['★條2_基準不為0'] = bool(base_green > 0 and base_appr > 0)

                # ══ 條 3 · ★IE 總表那一列變回空白(★M-5 獨有的那一條)═════════
                lr1 = list_row(pe)
                E.shot(pe, 'M5_4_反審核後IE總表那一列變回空白')
                rep['4_總表三欄'] = {'通過後': lr0.get('mp'), '反審核後': lr1.get('mp')}
                rep['★條3_總表那一列變回空白'] = bool(
                    base_mp and lr1.get('found')
                    and all(not (c or '').strip() for c in (lr1.get('mp') or [])))
                rep['★條3_基準不為0'] = bool(base_mp)
                dump()

                # ══ 條 4 · 回到可指派 → 再指派 ═══════════════════════════════
                open_edit(pe)
                ed1 = pe.evaluate(EDITABLE)
                n_asg0 = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
                reasg_err, ctx = '', []
                try:
                    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
                    pm.wait_for_timeout(1500)
                    A1.row_of_model(pm, M1).first.click(button='right')
                    pm.wait_for_selector('#ctx', state='visible', timeout=5000)
                    ctx = pm.evaluate(
                        """() => Array.from(document.querySelectorAll('#ctx [id]'))
                             .filter(x => x.offsetParent !== null)
                             .map(x => ((x.innerText || '').trim() || x.id))""")
                    _shot_el(pm, '#ctx', 'M5_5_manager右鍵_再指派入口')
                    pm.locator('#ctx-assign').click()
                    pm.wait_for_timeout(400)
                    A1.dlg_prompt(pm, E.USERS['editor'])
                except Exception as ex:
                    reasg_err = str(ex)[:150]
                pm.wait_for_timeout(1500)
                n_asg1 = E.qdb('SELECT COUNT(*) FROM ie_assignments')[0][0]
                pe.goto(E.BASE + '/ie-list', wait_until='networkidle')
                pe.wait_for_timeout(1500)
                mine = pe.locator('tr.mrow[data-key="%s"] .tag-mine' % M1).count()
                mine_attr = pe.locator('tr.mrow[data-key="%s"]' % M1).first.get_attribute(
                    'data-mine')
                open_edit(pe)
                ed2 = pe.evaluate(EDITABLE)
                st_put, _b = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % MID,
                                      {'eolr': EOLR, 'segment': SEG, 'zone': ZONE,
                                       'seq': 1, 'allowance_pct': 10})
                rep['5_可指派'] = {'通過時editor可改格': ed0, '反審核後': ed1, '再指派後': ed2,
                                   'ie_assignments': [n_asg0, n_asg1], '右鍵選單': ctx,
                                   'tag-mine': mine, 'data-mine': mine_attr,
                                   'PUT ie_row': st_put, '例外': reasg_err or '無'}
                rep['★條4_回到可指派並再指派得動'] = bool(
                    not reasg_err and ed0 == 0 and ed1 > 0 and ed2 > 0
                    and n_asg1 >= 1 and mine >= 1 and mine_attr == '1' and st_put == 200)
                rep['★條4_基準不為0'] = bool(ed0 == 0 and ed1 > 0)
                dump()

                # ══ 條 5 · 同版再送審 V1 → 記逐格差異(基準 = 綠字那一版)══════
                open_edit(pe)
                sid_now = pe.evaluate(
                    "() => {const s = document.getElementById('stage-sel');"
                    " return s ? s.value : null;}")
                for seq, _old, new in EDITS:
                    ok, why = S3.type_cell(pe, ZONE, seq, 'ac', new)
                    if not ok:
                        rep.setdefault('6_改格失敗', []).append((seq, why))
                pe.locator('#btn-save').click()
                pe.wait_for_timeout(2200)
                E.shot(pe, 'M5_6_同版改兩格')
                st2, rid2, sid2, body2 = submit()
                rep['6_同版再送審'] = {'http': st2, 'review_id': rid2,
                                       '這次送的版本': sid2, '第一次送的版本': sid1,
                                       '改之前那一刻的版本': sid_now, 'body': body2}
                st_ap2 = approve(pm)
                goto_hist(pm)
                hist = pm.evaluate(HIST)
                _shot_el(pm, '#panel-hist', 'M5_6b_同版再送審通過後的逐格差異')
                d2 = diffs_of(rid2)
                rep['6_通過http'] = st_ap2
                rep['6_逐格差異_DB'] = d2
                rep['6_審核記錄_畫面'] = hist
                # ★★C-703(D6):★舊寫法用【字串】比 —— 期望 "3.0" vs 實得 "3"
                #   ⇒ ★★永遠不相等 ⇒ ★條5 判不過的是【量表】,★不是系統。
                #   ★∴ 兩邊都用 float 正規化再比(★「3」=「3.0」;★「3」≠「7」)。
                want = {_norm(seq, old, new) for seq, old, new in EDITS}
                got = {_norm(r[1], r[3], r[4]) for r in d2}
                # ★舊值必須 = ★綠字那一版(★第一次通過時)的內容 —— ★不是「上一次存檔」
                rep['6_期望(seq,舊,新)'] = sorted(want)
                rep['6_實得(seq,舊,新)'] = sorted(got)
                四欄齊 = bool(d2) and all(
                    (r[0] or '').strip() and str(r[1]).strip()
                    and (r[2] or '').strip() and str(r[3]) != str(r[4]) for r in d2)
                # ★★C-703:★原本只要 `want <= got`(★子集合)⇒ ★多記了不該記的列也會過。
                #   ★M-5 逐字是「★記逐格差異」= ★改幾格記幾列 ⇒ ★改成【相等】。
                rep['6_列數(實得,改過的格數)'] = [len(d2), len(EDITS)]
                rep['★條5_逐格差異四欄齊且舊值=綠字那一版'] = bool(
                    str(sid2) == str(sid1) and st_ap2 == 200 and 四欄齊
                    and want == got and len(d2) == len(EDITS))
                # ★★量表自撞(★證明這一條不是恆綠):★故意把期望的新值改掉一個,
                #   ★★同一支比法必須判【不過】。
                _bad = {_norm(seq, old, float(new) + 1) for seq, old, new in EDITS}
                rep['★條5_自撞(故意寫錯的期望值必須判不過)'] = bool(_bad != got)
                rep['★條5_基準不為0'] = bool(len(d2) > 0)
                rep['★條5_送的是同一版'] = (str(sid2) == str(sid1))
                dump()

                # ══ 條 6 · 送 V2 只記通過時間 ════════════════════════════════
                #   ★通過 = 鎖定(C-019 鎖定 = 停止收新版)⇒ ★先反審核把鎖收回才另存得了
                goto_hist(pm)
                if pm.locator('#panel-hist button:has-text("反審核")').count():
                    pm.locator('#panel-hist button:has-text("反審核")').first.click()
                    try:
                        pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                        pm.locator('#atlas-dlg-ok').first.click()
                    except Exception:
                        pass
                    pm.wait_for_timeout(1800)
                open_edit(pe)
                pe.locator('#btn-save-as').first.click()
                A1.dlg_prompt(pe, 'M5V2')
                pe.wait_for_timeout(2000)
                E.shot(pe, 'M5_7_另存V2')
                stages = [list(r) for r in E.qdb(
                    'SELECT id, stage_name FROM model_ie_stage WHERE model_id=? ORDER BY id',
                    (MID,))]
                st3, rid3, sid3, body3 = submit()
                st_ap3 = approve(pm)
                goto_hist(pm)
                hist2 = pm.evaluate(HIST)
                _shot_el(pm, '#panel-hist', 'M5_7b_V2通過只記通過時間')
                d3 = diffs_of(rid3)
                all_diff = E.qdb('SELECT COUNT(*) FROM ie_review_cell_diff')[0][0]
                v2_row = [h for h in hist2 if any('M5V2' in c for c in h['cells'])]
                rep['7_V2'] = {'版本表': stages, 'V2版本': sid3, 'V1版本': sid1,
                               '送審http': st3, '通過http': st_ap3,
                               'V2逐格差異列數': len(d3), '全庫逐格差異列數': all_diff,
                               'V2那一列(畫面)': v2_row}
                rep['★條6_送V2只記通過時間'] = bool(
                    str(sid3) != str(sid1) and st_ap3 == 200 and len(d3) == 0
                    and all_diff > 0 and bool(v2_row)
                    and any(any(':' in c for c in h['cells']) for h in v2_row))
                rep['★條6_基準不為0'] = bool(all_diff > 0)
                rep['9_資料層指紋_反審核前'] = fp_before[:120]
                dump()
            finally:
                br.close()
    finally:
        E.stop_server(srv)

    ks = [k for k in rep if k.startswith('★條') and '基準' not in k]
    ok = [k for k in ks if rep[k]]
    bad = [k for k in ks if not rep[k]]
    print('\n===== M-5 逐條 =====')
    for k in sorted(ks):
        print('%s %s' % ('過  ' if rep[k] else '★不過', k))
    for k in sorted([k for k in rep if k.startswith('★條') and '基準' in k]):
        print('%s %s' % ('基準OK' if rep[k] else '★基準=0(恆綠)', k))
    print('過 %d · ★不過 %d' % (len(ok), len(bad)))
    print('明細:%s' % OUT)
    dump()
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
