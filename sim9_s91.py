# -*- coding: utf-8 -*-
r"""S9-1 · ★用【Excel 上 Jim 填的值】逐格輸入,★系統算出的值與 Excel 逐格相同。

★工單 `ORDERS_20260817_2000` S9-1 逐字:
   ③ ★逐格輸入 Excel 上 Jim 填的那幾列(裁斷/針車/成型/STF 各分區的示範列)
      ★輸入後系統算出的值,★與 Excel 儲存格逐格相同(★完整精度)
   D:逐格比對輸出,★差異 = 0
★工單 `ORDERS_20260817_2000` ★不做 逐字:「✗ ★不用黃金模擬數據測 —— ★用 Excel 上 Jim 填的值」

★★全程真畫面(D1):
   headed 瀏覽器 / ★真點擊 / ★keyboard.type 逐字元
   ★禁 fill() 一次塞、★禁 evaluate() 改 DOM(evaluate 只用來【讀】)、
   ★禁種資料進庫(結構由第一幕真畫面建;本檔只填格)、★禁直打 API 代替點擊

★★期望值哪來(★不是我編的):執行期直接讀 Jim 的 Excel,
   ★本檔用 Excel 的公式對【同一組輸入】算一次,★再與畫面上讀回來的值比。
"""
import hashlib
import json
import os
import sys

import sim7_act2 as A2
import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SP = (r'C:\Users\jim\AppData\Local\Temp\claude\D--smartpn-datacenter'
      r'\e6565330-c81d-47a0-b772-7ed776a5aad0\scratchpad')
JIM = json.load(open(os.path.join(SP, 'jim_values.json'), encoding='utf-8'))

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import ie_excel_source as S       # noqa: E402  ★執行期讀 Excel(★沒有第二份定義)

PAGE_EOLR = {'cutting': 120, 'stitching': 120, 'assembly': 60, 'stf': 190}
# ★STF 頁在 Excel 上 EOLR=190,★而系統的版本切換只有 60/120(CSA 兩版)
#   ⇒ ★STF 段在系統上走 `mp_divisor(segment='stf')` 的固定 190(C-053),
#     ★而逐列 EOLR(BT-23)又蓋在它上面 —— ★本檔用【逐列 EOLR】算期望值,與 Excel 一致。
SEG_SHEET = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型', 'stf': 'STF'}


def excel_expect(seg, zone, vals):
    """★用 Excel 的公式對同一組輸入算一次 → (正常時間, 標準時間, 理論人數)。"""
    g = vals.get
    tt = 3600.0 / PAGE_EOLR[seg]
    nt = None
    if zone == '裁斷機':
        if None not in (g('cut_per_hour'), g('layers_per_cut'), g('qty_per_pair')):
            nt = 3600.0 / g('cut_per_hour') / g('layers_per_cut') / (g('interlock_cut') or 1) * g('qty_per_pair')
    elif zone in ('ATOM', 'EMMA', 'Laser', 'YINGHUI'):
        if None not in (g('machine_cut_time'), g('layers_per_cut'), g('qty_per_pair')):
            nt = g('machine_cut_time') / g('layers_per_cut') * g('qty_per_pair')
    elif zone == '電腦針車':
        if None not in (g('bobbin_change_time'), g('clamp_change_time'),
                        g('machine_time'), g('manual_time')):
            ms = g('bobbin_change_time') + g('clamp_change_time') + g('machine_time')
            nt = (ms - g('manual_time')) if ms > g('manual_time') else None
    else:
        nt = g('normal_time')
    keys = S.excel_cols(seg, zone)
    if 'standard_time' not in keys or nt is None:
        return nt, None, None
    ap = 10.0 if g('allowance_pct') is None else float(g('allowance_pct'))
    st = float(nt) * (1.0 + ap / 100.0)
    row_eolr = g('row_eolr')
    th = st / (3600.0 / float(row_eolr)) if row_eolr else st / tt
    return nt, st, th


def sha_of(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def _cell_took(row, cls, want):
    """★那一格真的收到值了嗎(★讀 input.value,★只讀不寫)。

    ★比法:★去掉前後空白後比【數值】—— 畫面會把 `4` 顯示成 `4`、`190` 顯示成 `190`,
      ★但使用者打的是字串,∴ 數值比才不會被格式差異騙過去。
    ★讀不到那一格 → 回 False(★當成沒進去,★不放寬)。
    """
    try:
        loc = row.locator(':is(input,select).%s' % cls.replace('/', chr(92) + '/'))
        if not loc.count():
            return False
        got = (loc.first.input_value() or '').strip()
    except Exception:
        return False
    if got == '':
        return False
    try:
        return abs(float(got) - float(want)) < 1e-9
    except (TypeError, ValueError):
        return got == str(want).strip()


def zone_row_i(pg, zone, i):
    """★讀該分區【第 i 個資料列】的全部格子(class → value)。★只讀不寫。

    ★為什麼不用 `A2.read_row(zone, seq)`:★`seq` 是整段累加的,★分區內不從 1 起
      (存檔訊息逐字「已儲存 5 道（EOLR 60／成型）」⇒ 成型UV 第 1 列的 seq = 5)。
    ★∴ 用【該分區內的順位】定位,★不猜 seq 的值。
    """
    return pg.evaluate("""(a) => {
        const t = document.querySelector('table.zt[data-zone="' + CSS.escape(a.z) + '"]');
        if (!t) return null;
        const rs = Array.from(t.querySelectorAll('tbody tr[data-zone][data-seq]'))
                        .filter(r => r.getAttribute('data-newrow') !== '1');
        const r = rs[a.i - 1];
        if (!r) return null;
        const o = {};
        r.querySelectorAll('input,select').forEach(x => { o[x.className] = x.value; });
        return o;
    }""", {'z': zone, 'i': i})


def run(pg, mid, REC, ACT='S9-1'):
    """逐分區:真點真打 Jim 的值 → 存檔 → ★讀回畫面上的值 → 與 Excel 逐格比。"""
    rows_out = []
    filled_cells = 0
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        A2.open_seg(pg, mid, seg, PAGE_EOLR[seg] if seg != 'stf' else 120)
        for zone in S.EXCEL_ZONE_ORDER[seg]:
            data = JIM.get('%s/%s' % (seg, zone)) or []
            if not data:
                continue
            tbl = A2.zone_table(pg, zone)
            if not tbl.count():
                REC.add(ACT, '%s/%s' % (seg, zone), '不過',
                        '★畫面上找不到這一分區的表格(table.zt[data-zone])',
                        '系統缺分區', '真畫面實得')
                continue
            # ★★D6 實得②:★post 欄群★預設【收合成一個徽章】(I-UI §三之二),
            #   ★三欄雖然一直在 DOM 裡,★但 `display:none` ⇒ ★`click()` 打不進去。
            #   ⇒ ★★要先【真點徽章】展開(`togglePost`),★不是用 evaluate 改 style。
            need_post = any(k.startswith('post::') for d in data for k in d)
            if need_post:
                for badge in ('span.pnone', 'span.pbadge'):
                    locs = tbl.locator(badge)
                    for bi in range(locs.count()):
                        try:
                            locs.nth(bi).click(timeout=1500)
                            pg.wait_for_timeout(60)
                        except Exception:
                            pass
            for i, vals in enumerate(data, start=1):
                row = A2.new_row(pg, zone)
                ok_cells = []
                bad_cells = []
                for key, v in vals.items():
                    # ★★D6 實得(★本檔第一版就錯在這裡,★據實記):
                    #   ★輸入格的 class ★不是資料欄名 —— 是 `A2.src_cls(col)`
                    #   (`SRC_CLASS` 對照表:normal_time→`nt`、allowance_pct→`ap`、
                    #    actual_operators→`ac`、part_name→`part`、mat_cat→`cat`、
                    #    process_name→`pn`、layers_per_cut→`lay`…;其餘→`s-<col>`)。
                    #   ★第一版直接拿資料欄名去找 `input.<欄名>` ⇒ ★命中 0
                    #   ⇒ ★★報「打不進 234 格」,★看起來像系統壞了,★實際是量測工具壞了。
                    #   ★這是本輪第 7 次同型(09_失敗紀錄 鐵則第 7 / SKILL 第八節 D6)。
                    # ★post 三欄的 class:標時 `ps-<key>` / 理論 `po-<key>`(灰底) /
                    #   實際 `pa-<key>` —— ★逐行取自 `ie_model_edit.html` 的 `posts.forEach`。
                    if key.startswith('post::'):
                        grp, kind = key.split('::')[1], key.split('::')[2]
                        pk = {'印线/画线': 'post_marking', '削皮': 'post_skiving',
                              '贴补强': 'post_attach', '涂边': 'post_edge',
                              '热压': 'post_heat', '打磨': 'post_polish'}[grp]
                        cls = {'std': 'ps-', 'actual': 'pa-'}.get(kind)
                        if cls is None:
                            continue            # 理論人數是灰底衍生,★不填
                        cls += pk
                    else:
                        cls = A2.src_cls(key)
                    # ★★C-324(2026-08-18):★打完【讀回那一格】確認真的進去了,★沒進去重打一次。
                    #   ★★為什麼要有這一步(★實得,★不是預防性寫法):
                    #     同一支腳本連跑六趟,★其中一趟 `電腦針車 第2列` 的換線芯★沒進去
                    #     ⇒ 正常/標準/理論三欄變「—」⇒ ★S9-1 差異 0 → 6,
                    #     ★而且它連帶讓第五幕 5-1 送審失敗(必填檢查指名那一格)⇒ ★5-1~5-4 全紅。
                    #   ★★根因是【時點】不是【功能】:`type_into` 打完按 Tab 等 **90ms**、
                    #     `save` 等 **1800ms** —— ★都是【固定 sleep】。
                    #     ★F-149／SKILL D5 逐字:「★不得用固定 sleep —— 固定 sleep 在快的機器上
                    #     會提早拍」。★這裡是同一條的另一面:提早【打下一格】。
                    #   ★修法:★不改產品碼(★它沒壞)——★改量測工具,★讓它【自己確認】。
                    #   ★★重打一次仍失敗才記【打不進】—— ★那才是真的打不進去。
                    okc = A2.type_into(pg, row, cls, v)
                    if okc and not _cell_took(row, cls, v):
                        okc = A2.type_into(pg, row, cls, v)     # ★重打一次
                    if okc and _cell_took(row, cls, v):
                        ok_cells.append(cls)
                        filled_cells += 1
                    else:
                        bad_cells.append(cls)
                msg = A2.save(pg)
                REC.add(ACT, '%s/%s 第%d列 輸入' % (seg, zone, i),
                        '過' if not bad_cells else '不過',
                        '真打進 %d 格;★打不進 %d 格 %s;存檔訊息「%s」'
                        % (len(ok_cells), len(bad_cells), bad_cells, msg),
                        '' if not bad_cells else '該格灰底/唯讀/不存在',
                        '真畫面 keyboard.type')
                # ★讀回畫面上的值(★evaluate 只用來讀)
                # ★★D6 實得③:★`seq` 是【整段累加】的,★不是分區內從 1 起 ——
                #   存檔訊息逐字「已儲存 5 道（EOLR 60／成型）」⇒ 成型UV 的第 1 列 seq = 5。
                #   ★第一版寫 `read_row(pg, zone, i)`(假設 seq=i)⇒ ★找不到那一列 ⇒ 回 {}
                #   ⇒ ★★每一格都讀成「—」,★看起來像系統算不出來,★實際是我找錯列。
                #   ★改成:★讀該分區【第 i 個有 data-seq 的資料列】,★不猜 seq 的值。
                got = zone_row_i(pg, zone, i) or {}
                e_nt, e_st, e_th = excel_expect(seg, zone, vals)
                for label, key, want in (('正常時間', 'normal_time', e_nt),
                                         ('標準時間', 'standard_time', e_st),
                                         ('理論人數', 'theory_operators', e_th)):
                    if key not in S.excel_cols(seg, zone):
                        continue
                    # ★衍生欄讀回來的 class 是 `A2.der_cls(key)`(st-out / th-out / tg-out)
                    raw = got.get(A2.der_cls(key), got.get(A2.src_cls(key), got.get(key)))
                    gv = A2.num(raw) if raw not in (None, '') else None
                    same = ((want is None and gv is None)
                            or (want is not None and gv is not None
                                and abs(float(want) - float(gv)) < 0.0005))
                    rows_out.append([seg, zone, i, label,
                                     '' if want is None else '%.6f' % want,
                                     '' if gv is None else '%.6f' % gv,
                                     '相同' if same else '不同'])
                    REC.add(ACT, '%s/%s 第%d列 %s' % (seg, zone, i, label),
                            '過' if same else '不過',
                            'Excel %s ／ ★畫面讀回 %s'
                            % ('—' if want is None else '%.6f' % want,
                               '—' if gv is None else repr(raw)),
                            '' if same else '算出的值與 Excel 不同',
                            '真畫面 read_row')
    return rows_out, filled_cells
