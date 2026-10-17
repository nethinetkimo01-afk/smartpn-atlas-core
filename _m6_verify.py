# -*- coding: utf-8 -*-
r"""M-6 · 分區匯入。★只量不改(★先量後改;★量完才決定要不要動碼)。

Jim 逐字(任務清單 M-6):
  分區匯入:23 個分區各一顆「匯入」;鞋名/ART/Model 三種找法;
  ★原本的不要動、★從後面插入(★例:2 筆 + 8 筆 = 10 筆);
  來源取【同一分區】【目前頁面 EOLR】;公式欄不複製值;合併群不帶過來;鎖定版不能匯入

★為什麼另開一支(★不搬 C-633 / --act 24 的綠):
  ★C-633 量的是【資料層】(import_model_ie_zone 直呼);
  ★--act 24(s14_k8d)量的是【editor 這個角色按不按得動】,★而且只在【一個分區】上按過一次。
  ★★M-6 逐字裡有四件★兩邊都沒量過:
     ① ★★「23 個分區各一顆」—— ★兩支都只看過一頁(★act24 實得「匯入鈕 5 個」= 針車那一頁)
     ② ★★「鞋名 / ART / Model ★三種找法」—— ★act24 只打過「GD」(★那是鞋名那一種)
     ③ ★★「來源取【目前頁面 EOLR】」—— ★兩支都沒有在來源上放【別的 EOLR】的列
     ④ ★★「來源取【同一分區】」—— ★兩支都沒有在來源上放【別的分區】的列
  ⇒ ★∴ 本支把 M-6 的七條★在同一輪同一組資料上★從頭走一遍。

★★每一條都附【基準】:★基準為 0 的一律當【恆綠】印出來並作廢(骨架二⑤ / D4)。
★真畫面(D1):真點鈕、真打字;★API 只用在【驗閘】那一層(★鎖定版那一條),★不拿來造資料。

用法:python _m6_verify.py [--headless]
"""
import json
import os
import sys

import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

EOLR = 120
OTHER_EOLR = 60
SEG = 'stitching'
ZONE = '針車主流'          # ★標的與來源都用它
OTHER_ZONE = '針車支流'    # ★來源另外放兩道 ⇒ 驗「只取同一分區」
M1, M2 = 'GD-M1', 'GD-M2'
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '_m6_verify_out.json')

# ★★Jim 逐字那個例子:★標的 2 筆 + 來源 8 筆 = 10 筆
TARGET_ROWS = [(90, 'M6標的甲'), (91, 'M6標的乙')]
SRC_ROWS = [(30 + i, 'M6源%d' % (i + 1)) for i in range(8)]
SRC_OTHER_ZONE_ROWS = [(70, 'M6別分區甲'), (71, 'M6別分區乙')]
# ★★不再用「在 60 那一頁多打一道」來驗 EOLR —— ★工序表不分版本(見本輪 D6)
#   ★改成:同一批列在兩個 EOLR 各給一組【實際人數】,★匯入時站在 120 那一頁。
AC_AT_120, AC_AT_60 = 7, 3

# ★每一個分區的「匯入」鈕(★逐分區數,★不是整頁數一個總數)
IMP_PER_ZONE = r"""() => Array.from(document.querySelectorAll('table.zt[data-zone]'))
  .map(t => ({zone: t.getAttribute('data-zone'),
              vis: t.offsetParent !== null,
              n: Array.from(t.querySelectorAll('button.btn-import'))
                   .filter(b => b.offsetParent !== null).length}))"""

SRC_LIST = r"""() => Array.from(document.querySelectorAll('#imp-tbl tbody tr[data-imp-src]'))
  .map(t => ({id: +t.getAttribute('data-imp-src'),
              n: t.getAttribute('data-imp-n'),
              shoe: ((t.querySelector('.imp-shoe')||{}).innerText||'').trim(),
              model: ((t.querySelector('.imp-model')||{}).innerText||'').trim(),
              art: ((t.querySelector('.imp-art')||{}).innerText||'').trim()}))"""


def rows_of(mid, zone):
    """★(seq, 工序名, standard_time) —— ★逐列,★依 seq。

    ★★不用 eolr 過濾:`model_ie_process` 是【結構表】,★實得 eolr 欄恆為 0;
      ★每一版各一組的值在 `model_ie_row_actual`(★本輪 D6 查出來的)。
    """
    return [list(r) for r in E.qdb(
        'SELECT seq, COALESCE(process_name,\'\'), standard_time'
        ' FROM model_ie_process WHERE model_id=? AND segment=? AND zone=?'
        ' ORDER BY seq', (mid, SEG, zone))]


def actual_of(mid, zone, eolr):
    """★(seq, 那一版的實際人數) —— ★走 model_ie_row_actual。"""
    return [list(r) for r in E.qdb(
        'SELECT p.seq, a.actual_operators FROM model_ie_process p'
        ' JOIN model_ie_row_actual a ON a.row_id=p.id'
        ' WHERE p.model_id=? AND p.segment=? AND p.zone=? AND a.eolr=?'
        ' ORDER BY p.seq', (mid, SEG, zone, eolr))]


def fp_rows(mid, zone):
    """★整列逐欄的指紋(★「原本的一格都不動」要比的是【每一欄】,不是只比列數)。"""
    cols = [r[1] for r in E.qdb("SELECT * FROM pragma_table_info('model_ie_process')")]
    sel = ', '.join('COALESCE(CAST(%s AS TEXT),\'~\')' % c for c in cols if c != 'id')
    return [list(r) for r in E.qdb(
        'SELECT seq, %s FROM model_ie_process'
        ' WHERE model_id=? AND segment=? AND zone=? ORDER BY seq' % sel,
        (mid, SEG, zone))]


def n_group(mid):
    return E.qdb('SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=?',
                 (mid,))[0][0]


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
                mid, mid2, _m3 = A1.run_act1(br)
                MID, SRC = int(mid), int(mid2)
                rep['標的model_id'] = MID
                rep['來源model_id'] = SRC
                print('標的 = %s(%s)  來源 = %s(%s)' % (MID, M1, SRC, M2))

                cm = br.new_context(viewport={'width': 1900, 'height': 1000})
                pm = cm.new_page()
                E.login(pm, 'manager')
                ce = br.new_context(viewport={'width': 1900, 'height': 1000})
                pe = ce.new_page()
                E.login(pe, 'editor')

                def open_edit(pg, m, seg=SEG, eolr=EOLR):
                    pg.goto('%s/ie-edit?model_id=%s&eolr=%s&segment=%s'
                            % (E.BASE, m, eolr, seg), wait_until='networkidle')
                    pg.wait_for_selector('table.zt[data-zone]', timeout=20000)
                    pg.wait_for_timeout(500)

                def newseq(pg, zone):
                    z = S3.read_zone(pg, zone)
                    nr = [r for r in (z['rows'] if z else []) if r['isnew']]
                    return nr[-1]['seq'] if nr else None

                def type_rows(pg, m, items, zone=ZONE, eolr=EOLR):
                    bad = []
                    for nt, nm in items:
                        open_edit(pg, m, eolr=eolr)
                        sq = newseq(pg, zone)
                        if sq is None:
                            bad.append((nm, '沒有可填的新列'))
                            continue
                        for cls, val in (('pn', nm), ('nt', nt), ('ap', 10)):
                            ok, why = S3.type_cell(pg, zone, sq, cls, val)
                            if not ok:
                                bad.append((nm, cls, why))
                        pg.locator('#btn-save').click()
                        pg.wait_for_timeout(2000)
                    return bad

                # ══ 前置 · manager 真右鍵把來源 GD-M2 也分派給 editor ══════════
                asg_err = ''
                try:
                    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
                    pm.wait_for_selector('tr.mrow', timeout=15000)
                    A1.row_of_model(pm, M2).first.click(button='right')
                    pm.wait_for_selector('#ctx', state='visible', timeout=5000)
                    pm.locator('#ctx-assign').click()
                    pm.wait_for_timeout(400)
                    A1.dlg_prompt(pm, E.USERS['editor'])
                    pm.wait_for_timeout(1500)
                except Exception as ex:
                    asg_err = str(ex)[:150]
                rep['前置_分派來源'] = asg_err or '無例外'

                bad = []
                bad += type_rows(pe, SRC, SRC_ROWS)                       # 來源 8 道
                bad += type_rows(pe, SRC, SRC_OTHER_ZONE_ROWS, OTHER_ZONE)  # 別分區 2 道
                bad += type_rows(pe, MID, TARGET_ROWS)                     # 標的 2 道
                # ★★同一批來源工序:120 那一版與 60 那一版★各給一組不同的【實際人數】
                for eo, val in ((EOLR, AC_AT_120), (OTHER_EOLR, AC_AT_60)):
                    open_edit(pe, SRC, eolr=eo)
                    for sq in range(1, len(SRC_ROWS) + 1):
                        ok, why = S3.type_cell(pe, ZONE, sq, 'ac', val)
                        if not ok:
                            bad.append(('ac@%s seq%d' % (eo, sq), why))
                    pe.locator('#btn-save').click()
                    pe.wait_for_timeout(2200)
                rep['前置_打不進去的格'] = bad
                src_same = rows_of(SRC, ZONE)
                rep['前置_來源'] = {
                    '同分區': src_same,
                    '★別分區': rows_of(SRC, OTHER_ZONE),
                    '★實際人數@120': actual_of(SRC, ZONE, EOLR),
                    '★實際人數@60': actual_of(SRC, ZONE, OTHER_EOLR)}
                tgt0 = rows_of(MID, ZONE)
                fp0 = fp_rows(MID, ZONE)
                rep['前置_標的'] = tgt0
                dump()

                # ══ 條1 · ★23 個分區各一顆「匯入」 ═════════════════════════════
                per_seg, tot, zeros, multi = {}, 0, [], []
                for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                    open_edit(pe, MID, seg)
                    zs = pe.evaluate(IMP_PER_ZONE)
                    per_seg[seg] = zs
                    for z in zs:
                        tot += z['n']
                        if z['n'] == 0:
                            zeros.append((seg, z['zone']))
                        elif z['n'] > 1:
                            multi.append((seg, z['zone'], z['n']))
                    E.shot(pe, 'M6_1_%s_每個分區一顆匯入' % seg)
                n_zone = sum(len(v) for v in per_seg.values())
                rep['1_逐分區匯入鈕'] = per_seg
                rep['1_分區數'] = n_zone
                rep['1_匯入鈕總數'] = tot
                rep['1_沒有鈕的分區'] = zeros
                rep['1_不只一顆的分區'] = multi
                # ★2026-10-12(中樞 20261012_1045 條 3):分區清單與區數【不得寫死】——一律讀 ie_excel_source.expected_zones()(⑦對照表 + 已核准修正單覆蓋層,每區帶來源標籤)。
                import sys as _sysz
                _sysz.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
                import ie_excel_source as _XZ
                N_ZONES = len(_XZ.expected_zones())
                rep['★條1_每個分區各一顆匯入(區數=%d,讀自來源)' % N_ZONES] = bool(
                    n_zone == N_ZONES and tot == N_ZONES and not zeros and not multi)
                rep['★條1_基準不為0'] = bool(n_zone > 0)
                dump()

                # ══ 條2 · ★鞋名 / ART / Model ★三種找法 ═══════════════════════
                open_edit(pe, MID)

                def find_by(q):
                    pe.locator('table.zt[data-zone="%s"] button.btn-import' % ZONE
                               ).first.click()
                    pe.wait_for_selector('#imp-ok', state='visible', timeout=10000)
                    pe.locator('#imp-q').first.click()
                    pe.keyboard.press('Control+A')
                    pe.keyboard.type(q, delay=15)
                    pe.locator('#imp-find').first.click()
                    try:
                        pe.wait_for_selector('#imp-tbl tbody tr', timeout=8000)
                    except Exception:
                        pass
                    pe.wait_for_timeout(400)
                    lst = pe.evaluate(SRC_LIST)
                    return lst

                # ★★鞋名不在 `ie_header`(★那張表不存在)—— ★實得在 `model.display_name`
                shoe_of_src = E.qdb('SELECT display_name FROM model WHERE id=?', (SRC,))
                shoe = shoe_of_src[0][0] if shoe_of_src else 'GD-SHOE-1'
                art_of_src = E.qdb('SELECT art FROM ob_articles WHERE model_id=?', (SRC,))
                art = art_of_src[0][0] if art_of_src else 'A-201'
                ways = {}
                for label, q in (('鞋名', shoe), ('ART', art), ('Model', M2)):
                    lst = find_by(q)
                    ways[label] = {'打的字': q, '清單': lst,
                                   '命中來源': any(x['id'] == SRC for x in lst)}
                    _shot_el(pe, '#imp-list', 'M6_2_找法_%s' % label)
                    pe.keyboard.press('Escape')
                    pe.wait_for_timeout(300)
                    open_edit(pe, MID)
                rep['2_三種找法'] = ways
                rep['★條2_三種找法都找得到'] = bool(
                    all(v['命中來源'] for v in ways.values()))
                rep['★條2_基準不為0'] = bool(any(ways[k]['清單'] for k in ways))
                dump()

                # ══ 條3/4 · 2 + 8 = 10、原本不動、從後面插、只取同分區同 EOLR ══
                open_edit(pe, MID)
                pe.locator('table.zt[data-zone="%s"] button.btn-import' % ZONE
                           ).first.click()
                pe.wait_for_selector('#imp-ok', state='visible', timeout=10000)
                pe.locator('#imp-q').first.click()
                pe.keyboard.type(M2, delay=15)
                pe.locator('#imp-find').first.click()
                pe.wait_for_selector('#imp-tbl tbody tr', timeout=10000)
                imp = {}
                try:
                    pe.locator('#imp-tbl tr[data-imp-src="%s"]' % SRC).first.click()
                    with pe.expect_response(lambda r: '/ie_import_zone' in r.url,
                                            timeout=25000) as ri:
                        pe.locator('#imp-ok').first.click()
                    imp = {'http': ri.value.status, 'body': ri.value.text()[:260]}
                except Exception as ex:
                    imp = {'http': None, 'body': str(ex)[:200]}
                pe.wait_for_timeout(1800)
                open_edit(pe, MID)
                E.shot(pe, 'M6_3_匯入後標的10筆')
                tgt1 = rows_of(MID, ZONE)
                fp1 = fp_rows(MID, ZONE)
                rep['3_匯入'] = imp
                rep['3_標的'] = {'匯入前': tgt0, '匯入後': tgt1}
                前2列沒動 = (fp1[:len(fp0)] == fp0)
                後面接上 = ([r[1] for r in tgt1[len(tgt0):]]
                            == [n for _t, n in SRC_ROWS])
                遞增 = all(tgt1[i][0] < tgt1[i + 1][0] for i in range(len(tgt1) - 1))
                rep['3_前2列逐欄相同'] = 前2列沒動
                rep['3_後面接的工序名'] = [r[1] for r in tgt1[len(tgt0):]]
                rep['★條3_2加8等於10且原本不動且從後面插'] = bool(
                    imp.get('http') == 200 and len(tgt0) == 2 and len(src_same) == 8
                    and len(tgt1) == 10 and 前2列沒動 and 後面接上 and 遞增)
                rep['★條3_基準不為0'] = bool(len(tgt0) == 2 and len(src_same) == 8)

                帶進來的名 = [r[1] for r in tgt1[len(tgt0):]]
                # ★★來源取【同一分區】:別分區那兩道★不得跟過來
                同分區 = (len(tgt1) == 10
                          and not any(n in 帶進來的名 for _t, n in SRC_OTHER_ZONE_ROWS))
                # ★★來源取【目前頁面 EOLR】:匯進來那幾列的實際人數★必須是 120 那一組
                new_seqs = [r[0] for r in tgt1[len(tgt0):]]
                ac120 = {s: v for s, v in actual_of(MID, ZONE, EOLR) if s in new_seqs}
                ac60 = {s: v for s, v in actual_of(MID, ZONE, OTHER_EOLR)
                        if s in new_seqs}
                src120 = {s: v for s, v in actual_of(SRC, ZONE, EOLR)}
                src60 = {s: v for s, v in actual_of(SRC, ZONE, OTHER_EOLR)}
                對到120 = bool(ac120) and all(v == AC_AT_120 for v in ac120.values())
                沒帶60 = all(v != AC_AT_60 for v in ac120.values())
                rep['4_不該帶進來的'] = {
                    '別分區的名': [n for _t, n in SRC_OTHER_ZONE_ROWS],
                    '實得帶進來的名': 帶進來的名}
                rep['4_EOLR'] = {
                    '來源@120': src120, '來源@60': src60,
                    '★匯進來的@120': ac120, '匯進來的@60': ac60,
                    '要的值(120那一組)': AC_AT_120, '不該出現的值(60那一組)': AC_AT_60}
                rep['★條4_只取同一分區'] = bool(同分區)
                rep['★條4_取的是目前頁面EOLR那一組值'] = bool(對到120 and 沒帶60)
                rep['★條4_基準不為0'] = bool(
                    rows_of(SRC, OTHER_ZONE)
                    and src120 and src60
                    and AC_AT_120 != AC_AT_60
                    and all(v is not None for v in src120.values())
                    and all(v is not None for v in src60.values()))
                dump()

                # ══ 條5 · 公式欄不複製值 ═══════════════════════════════════════
                #   ★★第一版判法(來源有值 → 匯進來是 NULL)★作廢:
                #     `standard_time` 在規格書裡★每一個分區都是【公式】⇒ ★從不落庫
                #     ⇒ ★★「來源有值可以被複製」這個狀態做不出來 ⇒ ★基準 0 ⇒ 恆綠(D4)。
                #   ★改成問【匯入真正逐欄搬了哪些欄】= `_import_cols()`(★匯入自己用的那一份)
                import sys as _sys
                _sys.path.insert(0, os.path.join(
                    os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
                import database as _DB
                import ie_excel_source as _X
                # ★★匯入逐欄搬的欄 = 【真實欄】−【skip 清單】(★與 `_mip_import_copy_cols`
                #   ★同一條規則;★skip 清單直接引用產品碼那一份常數,★不手抄)——
                #   ★欄要從【隔離庫】拿:★直接 `_DB.get_conn()` 連到的不是這個庫,★會回空清單。
                tbl_cols_ordered = [r[1] for r in E.qdb(
                    "SELECT * FROM pragma_table_info('model_ie_process')")]
                _skip = set(_DB.MIP_IMPORT_SKIP_COLS)
                imp_cols = [c for c in tbl_cols_ordered if c not in _skip]
                # ★★欄性★只看【這一輪真的匯入的那個分區】—— ★不得跨分區 union:
                #   ★`normal_time` 在 ATOM 是【公式】、在針車主流是【手填】,
                #   ★union 起來會把它判成「不該搬」而★冤枉系統。
                nat = {}
                for _c in _X.excel_cols(SEG, ZONE):
                    nat.setdefault(_X.excel_col_nature(SEG, ZONE, _c), set()).add(_c)
                formula = sorted(nat.get('公式', set()))
                manual = sorted(nat.get('手填', set()))
                tbl_cols = set(tbl_cols_ordered)
                # ★手填欄裡只挑【真的是 model_ie_process 欄】的來比(★seq 是鍵欄,本來就不搬)
                # ★★`seq` 是鍵欄(由目標自己給);★`actual_operators` 是【每一版各一組】的值
                #   ⇒ ★它★不走欄、走 `model_ie_row_actual`(★skip 清單裡逐字寫著這個理由)
                #   ⇒ ★∴ 它不在逐欄清單裡★是對的,★而【它到底有沒有被帶過來】
                #     ★★由條4 那一半實測(對到120)回答 —— ★兩條合起來才沒有漏洞。
                PER_VER = ('actual_operators',)
                manual_real = [c for c in manual
                               if c in tbl_cols and c not in ('seq',) + PER_VER]
                rep['5_欄性取自哪一區'] = '%s / %s(★不跨分區 union)' % (SEG, ZONE)
                rep['5_不走欄而走每版表的'] = list(PER_VER)
                bad_formula = [c for c in formula if c in imp_cols]
                miss_manual = [c for c in manual_real if c not in imp_cols]
                src_std = [r[2] for r in src_same]
                new_std = [r[2] for r in tgt1[len(tgt0):]]
                rep['5_standard_time實得'] = {
                    '來源那 8 列': src_std, '匯入進來那 8 列': new_std,
                    '★說明': ('standard_time 規格書逐欄實得 = 公式 ⇒ 從不落庫 ⇒ '
                               '★「來源有值可被複製」做不出來 ⇒ 舊判準基準 0,已作廢')}
                rep['5_匯入逐欄搬的欄'] = imp_cols
                rep['5_規格書_公式欄'] = formula
                rep['5_規格書_手填欄(且是真欄)'] = manual_real
                rep['5_公式欄跑進清單的'] = bad_formula
                rep['5_手填欄沒進清單的'] = miss_manual
                rep['★條5_公式欄不複製值'] = bool(
                    imp_cols and formula and not bad_formula and not miss_manual
                    and 對到120)
                rep['★條5_基準不為0'] = bool(imp_cols and formula and manual_real)
                dump()

                # ══ 條6 · 合併群不帶過來 ═══════════════════════════════════════
                #   ★先在【來源】上做一個合併群,★再匯一次到別的分區,★看群有沒有跟過來
                g_src0 = n_group(SRC)
                merge_err = ''
                try:
                    open_edit(pe, SRC)
                    # ★★選擇器逐字對過真的 HTML(★不憑印象):每列那顆「合」= btn-merge-row;
                    #   挑選框 = #merge-pick*;勾選框 = .mpick-ck
                    pe.locator('table.zt[data-zone="%s"] tbody tr[data-seq] '
                               'button.btn-merge-row' % ZONE).first.click()
                    pe.wait_for_selector('#merge-pick', state='visible', timeout=10000)
                    pe.wait_for_timeout(500)
                    boxes = pe.locator('#merge-pick-tbl :is(input,select).mpick-ck')
                    n_box = boxes.count()
                    for i in range(min(2, n_box)):
                        if not boxes.nth(i).is_checked():
                            boxes.nth(i).check()
                    pe.locator('#merge-pick-hc').first.click()
                    pe.keyboard.press('Control+A')
                    pe.keyboard.type('9', delay=15)
                    _shot_el(pe, '#merge-pick', 'M6_5_來源上做一個合併群')
                    pe.locator('#merge-pick-ok').first.click()
                    pe.wait_for_timeout(2000)
                    rep['6_挑選框勾選數'] = n_box
                except Exception as ex:
                    merge_err = str(ex)[:170]
                g_src1 = n_group(SRC)
                g_tgt0 = n_group(MID)
                # ★★匯入的 zone 是【來源與標的共用同一個】(API 只有一個 `zone` 參數)
                #   ⇒ ★要驗「合併群不帶過來」,★就必須匯【★群所在的那個分區】= ZONE。
                #   ★★第一版匯的是 OTHER_ZONE(針車支流)—— ★而群做在針車主流
                #     ⇒ ★★那一次匯入★本來就沒有群可帶 ⇒ ★★條6 等於沒在量(恆綠)⇒ 已改。
                imp2 = {}
                try:
                    open_edit(pe, MID)
                    pe.locator('table.zt[data-zone="%s"] button.btn-import' % ZONE
                               ).first.click()
                    pe.wait_for_selector('#imp-ok', state='visible', timeout=10000)
                    pe.locator('#imp-q').first.click()
                    pe.keyboard.type(M2, delay=15)
                    pe.locator('#imp-find').first.click()
                    pe.wait_for_selector('#imp-tbl tbody tr', timeout=10000)
                    pe.locator('#imp-tbl tr[data-imp-src="%s"]' % SRC).first.click()
                    with pe.expect_response(lambda r: '/ie_import_zone' in r.url,
                                            timeout=25000) as ri:
                        pe.locator('#imp-ok').first.click()
                    imp2 = {'http': ri.value.status, 'body': ri.value.text()[:200]}
                except Exception as ex:
                    imp2 = {'http': None, 'body': str(ex)[:200]}
                pe.wait_for_timeout(1500)
                g_tgt1 = n_group(MID)
                # ★★基準要問的是「★這一次匯的【那個分區】★在來源上真的有群」——
                #   ★不是「來源某處有群」。
                g_src_zone = E.qdb(
                    'SELECT COUNT(*) FROM model_ie_process_group'
                    ' WHERE model_id=? AND segment=? AND zone=?', (SRC, SEG, ZONE))[0][0]
                rep['6_合併群'] = {'來源群數': [g_src0, g_src1], '標的群數': [g_tgt0, g_tgt1],
                                   '★來源在【匯的那個分區】的群數': g_src_zone,
                                   '匯的分區': ZONE,
                                   '合併例外': merge_err or '無', '第二次匯入': imp2}
                rep['★條6_合併群不帶過來'] = bool(
                    g_src_zone > 0 and imp2.get('http') == 200 and g_tgt1 == g_tgt0)
                rep['★條6_基準不為0'] = bool(g_src1 > g_src0 and g_src_zone > 0)
                dump()

                # ══ 條7 · 鎖定版不能匯入(★三層:看不到 / API 擋 / DB 沒改)═══════
                #   ★C-323 逐字:❌ 的定義 = ★【畫面上看不到】,不是點了被擋
                st_sub, st_ap = None, None
                try:
                    open_edit(pe, MID)
                    with pe.expect_response(lambda r: '/review/submit' in r.url,
                                            timeout=20000) as ri:
                        pe.locator('#btn-submit-review').first.click()
                        try:
                            pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                            pe.locator('#atlas-dlg-ok').first.click()
                        except Exception:
                            pass
                    st_sub = ri.value.status
                    pm.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
                    pm.wait_for_selector('#main', state='visible', timeout=15000)
                    pm.wait_for_timeout(800)
                    with pm.expect_response(lambda r: '/approve' in r.url,
                                            timeout=15000) as ri2:
                        pm.locator('#panel-queue .qcard button:has-text("確認通過")'
                                   ).first.click()
                        try:
                            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                            pm.locator('#atlas-dlg-ok').first.click()
                        except Exception:
                            pass
                    st_ap = ri2.value.status
                except Exception as ex:
                    rep['7_鎖定前置例外'] = str(ex)[:170]
                pe.wait_for_timeout(1500)
                open_edit(pe, MID)
                E.shot(pe, 'M6_4_鎖定後那一頁沒有匯入鈕')
                locked_btns = pe.evaluate(IMP_PER_ZONE)
                n_imp_locked = sum(z['n'] for z in locked_btns)
                before = rows_of(MID, ZONE)
                st_api, body_api = E.api_as(
                    'editor', 'POST', '/api/model/%s/ie_import_zone' % MID,
                    {'eolr': EOLR, 'segment': SEG, 'zone': ZONE,
                     'source_model_id': SRC})
                after = rows_of(MID, ZONE)
                rep['7_鎖定'] = {'送審http': st_sub, '通過http': st_ap,
                                 '鎖定後匯入鈕總數': n_imp_locked,
                                 '逐分區': locked_btns,
                                 '直呼API': st_api, 'body': str(body_api)[:200],
                                 'DB前': len(before), 'DB後': len(after)}
                rep['★條7_鎖定版不能匯入'] = bool(
                    st_ap == 200 and n_imp_locked == 0
                    and st_api in (403, 405, 409) and before == after)
                rep['★條7_基準不為0'] = bool(len(before) > 0 and st_ap == 200)
                dump()
            finally:
                br.close()
    finally:
        E.stop_server(srv)

    ks = [k for k in rep if k.startswith('★條') and '基準' not in k]
    ok = [k for k in ks if rep[k]]
    bad2 = [k for k in ks if not rep[k]]
    print('\n===== M-6 逐條 =====')
    for k in sorted(ks):
        print('%s %s' % ('過  ' if rep[k] else '★不過', k))
    for k in sorted([k for k in rep if k.startswith('★條') and '基準' in k]):
        print('%s %s' % ('基準OK' if rep[k] else '★基準=0(恆綠)', k))
    print('過 %d · ★不過 %d' % (len(ok), len(bad2)))
    print('明細:%s' % OUT)
    dump()
    return 0 if not bad2 else 1


if __name__ == '__main__':
    sys.exit(main())
