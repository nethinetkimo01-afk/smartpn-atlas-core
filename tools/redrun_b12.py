# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 12 批(第 111~120 條;SPEC §2-3 ~ §5-5)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py;跑法:tools\\redrun_b12_infra.py。
這 10 條在「查 · 已實作退回」都沒有現成量表 ⇒ 照各條驗收方式欄逐字寫量表 tools\\redrun_b12_probe.py(docs / api / ui),
驗收欄每一個子項怎麼量,寫在各判定函式 j1NN() 的 docstring。
probe 一律在 HEAD 樹複本(基線)與破壞過的樹複本 / 規格檔複本 / 沙盒庫上重新量,經 tools\\redrun_pfunc2.py 另起行程。
基線那一子項本身不過 ⇒ 那一道照判法第 2 步記 跑不了(基線本身不過),不再造破壞。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b12.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import redrun_b09 as B09                # noqa: E402
import redrun_b10 as B10                # noqa: E402
from redrun_b12_infra import docs12, api12, ui12, kv, uimut   # noqa: E402

DB = 'flask_backend/database.py'
ED = 'ie_model_edit.html'
LS = 'ie_list.html'
CD = 'ie_cell_detail.html'
edit_f, dao_need, frun = B09.edit_f, B09.dao_need, B09.frun
pf = B10.pf


def items(subs):
    """同 redrun_b10.items,但 got 一律轉字串(R.dao 要切片;第 9 批第 1 趟、第 12 批第 1 段第一趟實得 KeyError: slice)。"""
    return [(k, v[0], v[1] if isinstance(v[1], str) else json.dumps(v[1], ensure_ascii=False, default=str)) for k, v in subs.items()]
SC6 = ('ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印')
OD = '其它直工'
TG = re.compile('生產目標|生产目标')
THEAD_END = "  h+='</tr></thead><tbody>';"


def close(a, b, tol=1e-6):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def tz(U, seg):
    return {t['zone']: t for t in (((U.get('編輯頁各段(std)') or {}).get(seg) or {}).get('tables') or [])}


def need_base(name, how, base, idx):
    """基線那一子項本身不是 過 ⇒ 不造破壞,直接記 跑不了(判法第 2 步)。回 None = 基線過,要造。"""
    v, why = R.judge(base, base, idx)
    if v == R.CANT:
        d = R.cant(name, how, why)
        d['基線實得'] = [(base[0][i][2][:400] if base[0] and i < len(base[0]) else base[1]) for i in idx]
        return d
    return None


def th_add(zone, text):
    return edit_f((ED, THEAD_END, "  if(z.zone==='%s') h+='<th>%s</th>';   // redrun:%s 加回【%s】欄\n" % (zone, text, zone, text) + THEAD_END))


# ───────────── 111 · SPEC §2-3 結構 C ─────────────
def j111(U, A):
    """驗收(照抄原文)C-1288 四點。
    ① 結構 C 六區(ATOM / EMMA / Laser / YINGHUI / 移印 / 轉印)真畫面表頭都有【正常時間】與【寬放率%】;
    ② 六區第 8 欄標準時間(input.st-out)灰底鎖死(td.mp-cell、disabled / readonly)、可輸入的格 = 0(量到的格 > 0);
    ③ ATOM 第 1 列 切割 30 / 層 4 / 片 2 / 寬放 12(seed 樣本本來就是這一組,先比輸入)⇒ API 正常時間 15、標時 16.8(差 ≤ 1e-6);
    ④ 裁斷頁籤六區表頭【生產目標】命中 0。"""
    Z = tz(U, 'cutting')
    six = [Z.get(z) for z in SC6]
    ok1 = all(t and any('正常時間' in h for h in t['ths']) and any('寬放率' in h for h in t['ths']) for t in six)
    stn = sum(t['st_n'] for t in six if t)
    ste = sum(t['st_en'] for t in six if t)
    stg = sum(t['st_gray'] for t in six if t)
    a = A['111 ③ ATOM 第 1 列']
    inp = [a.get(k) for k in ('machine_cut_time', 'layers_per_cut', 'qty_per_pair', 'allowance_pct')]
    hit = {z: [h for h in (Z.get(z) or {}).get('ths') or [] if TG.search(h)] for z in SC6}
    return items({
        '① 結構 C 六區有【正常時間】與【寬放率%】兩欄': [pf(ok1), {z: [(t or {}).get('ths')] for z, t in zip(SC6, six)}],
        '② 標準時間灰底鎖死、點擊不可輸入': [pf(stn > 0 and ste == 0 and stg == stn), '六區標準時間格 %d、可輸入 %d、灰底鎖死 %d' % (stn, ste, stg)],
        '③ ATOM 30/4/2/12 ⇒ 正常 15、標時 16.8': [pf(inp == [30.0, 4.0, 2.0, 12.0] and close(a.get('normal_time_calc'), 15) and close(a.get('standard_time_calc'), 16.8)),
                                             '輸入 %s;正常 %s、標時 %s' % (inp, a.get('normal_time_calc'), a.get('standard_time_calc'))],
        '④ 【生產目標】命中 0': [pf(all(Z.get(z) for z in SC6) and not any(hit.values())), '六區命中 %s' % hit]})


STD_AP = "        ap = f('allowance_pct')\n        return nt * (1.0 + (DEFAULT_ALLOWANCE_PCT if ap is None else ap) / 100.0)\n"
SCOLS = "    return [k for k in cols\n            if not (str(k).startswith('post_') or str(k).startswith('post::'))]"
DERIN = "         'readonly disabled tabindex=\"-1\" title=\"'+esc(tip||AtlasI18n.t('tip.derived'))+'\" '+"


def seg111():
    U0, A0 = ui12('base')[2], api12('base')[2]
    base = frun(j111, U0, A0)
    out = []
    _, made, U = ui12('noap', edit_f((DB, SCOLS, SCOLS[:-1] + "\n            and not (zone == 'ATOM' and k == 'allowance_pct')]   # redrun:ATOM 拿掉寬放率%")))
    t = tz(U, 'cutting').get('ATOM') or {}
    out.append(dao_need('① 拿掉結構 C 任一區(ATOM)的【寬放率%】欄 ⇒ 必紅', 'HEAD 樹複本 database.py screen_cols() 在 ATOM 濾掉 allowance_pct(畫面欄清單少那一欄);沙盒站 + 真瀏覽器跑 probe ui 原樣(API 那一份用基線)',
                        base, frun(j111, U, A0), [0], made, (bool(t) and not any('寬放率' in h for h in t.get('ths') or []), str(t.get('ths'))[:300])))
    _, made, U = ui12('sten', edit_f((ED, DERIN, DERIN.replace("         'readonly disabled tabindex=\"-1\" ", "         (cls==='st-out'?'':'readonly disabled tabindex=\"-1\" ')+'"))))
    Z = tz(U, 'cutting')
    ste = sum((Z.get(z) or {}).get('st_en', 0) for z in SC6)
    out.append(dao_need('② 把第 8 欄標準時間改回可輸入 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html derInput() 對 st-out(標準時間)不加 readonly / disabled;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j111, U, A0), [1], made, (ste > 0, '六區標準時間可輸入 %d 格' % ste)))
    _, made, A = api12('noap3', edit_f((DB, STD_AP, "        if z0 == 'ATOM':\n            return nt   # redrun:ATOM 標時不套寬放(= 正常時間)\n" + STD_AP)))
    a = A.get('111 ③ ATOM 第 1 列') or {}
    out.append(dao_need('③ 標時改回不套寬放(= 正常時間)⇒ ATOM 那組標時得 15 不是 16.8 ⇒ 必紅', 'HEAD 樹複本 database.py row_std() ATOM 標時直接回正常時間;沙盒站跑 probe api 原樣',
                        base, frun(j111, U0, A), [2], made, (close(a.get('standard_time_calc'), 15), str(a))))
    _, made, A = api12('nolay', edit_f((DB, "        return mct / lay * qty\n", "        return mct * qty   # redrun:正常時間不除層數\n")))
    a = A.get('111 ③ ATOM 第 1 列') or {}
    out.append(dao_need('③ 正常時間公式改錯(不除層數)⇒ 不是 15 ⇒ 必紅', 'HEAD 樹複本 database.py row_normal_time() ATOM 那一式拿掉 ÷ 層數;沙盒站跑 probe api 原樣',
                        base, frun(j111, U0, A), [2], made, (a.get('normal_time_calc') is not None and not close(a.get('normal_time_calc'), 15), str(a))))
    _, made, U = ui12('tgt', th_add('ATOM', '生產目標(雙/H)'))
    hit = [h for h in (tz(U, 'cutting').get('ATOM') or {}).get('ths') or [] if TG.search(h)]
    out.append(dao_need('④ 加回【生產目標】欄 ⇒ 命中 ≠ 0 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 分區表表頭在 ATOM 多畫一格「生產目標(雙/H)」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j111, U, A0), [3], made, (bool(hit), str(hit))))
    return out, '基線 = probe ui / api(seed 基線那一顆庫 + HEAD 樹複本沙盒站,C879 標準樣本;ATOM 第 1 列本來就是 30 / 4 / 2 / 12)'


# ───────────── 112 · SPEC §2-4 結構 D 電腦針車 ─────────────
def s4_expect(D):
    S = D.get('112 ⑥ 黃金數據 1-2-1 表(欄名: [舊鏈期望, 重算期望])') or {}
    return {'正常時間': (S.get('正常時間') or [None, None]), '標準時間': (S.get('標準時間') or [None, None])}


def j112(U, A, D, use_old=False):
    """驗收(照抄原文)C-1288 六點。量的是 API(沙盒站 seed 庫 C879 電腦針車兩列)+ 真畫面 + 13_GOLDEN_DATASET。
    ① 第 2 列改成 手工 100 > 換線芯 4 + 換夾板 8 + 機器 76 ⇒ 正常時間 = 「否則」那一半 (4+100+8)−76 = 36,且 ≠ 前一半 88−100;
    ② 第 1 列 手工 60 < 88 ⇒ 正常時間 = 前一半 88−60 = 28,且 ≠「否則」那一半 (4+60+8)−76;兩組都量(①② 各一組);
    ③ 第 1 列 4 / 60 / 8 / 76 / 寬放 10 ⇒ 正常 28、標時 30.8(差 ≤ 1e-6);
    ④ 換線芯:API 填 5.5、另開 session 重整後讀回 5.5、庫裡 5.5;真畫面電腦針車換線芯格(input.s-bobbin_change_time)> 0 格、全部可輸入、不是灰底;
    ⑤ 電腦針車表頭【生產目標】命中 0;
    ⑥ S4(換線芯 1.6 手工 25 換夾板 8 機器 38 寬放 10)系統算出的 正常 / 標時 = 13_GOLDEN_DATASET 1-2-1【重算期望】那一欄(差 ≤ 1e-6),
       且重算期望 ≠ 舊鏈期望(黃金數據真的重算過)。use_old=True = 紅向 ⑥:改拿【舊鏈期望】判。"""
    E = A['112 電腦針車']
    r1, r2, s4 = E['第 1 列(手工 < 換線芯+換夾板+機器)'], E['第 2 列(手工 > 換線芯+換夾板+機器)'], E['第 2 列 S4']
    def halves(r):
        b, m, c, k = (r.get(x) for x in ('bobbin_change_time', 'manual_time', 'clamp_change_time', 'machine_time'))
        if None in (b, m, c, k):
            return None, None, [b, m, c, k]
        return (b + c + k) - m, (b + m + c) - k, [b, m, c, k]
    f2, e2, i2 = halves(r2)
    f1, e1, i1 = halves(r1)
    t = tz(U, 'stitching').get('電腦針車') or {}
    ex = s4_expect(D)
    k = 0 if use_old else 1
    en, es = ex['正常時間'][k], ex['標準時間'][k]
    return items({
        '① 手工 > 換線芯+換夾板+機器 ⇒ 走「否則」那一半': [pf(i2 == [4.0, 100.0, 8.0, 76.0] and close(r2.get('normal_time_calc'), e2) and not close(r2.get('normal_time_calc'), f2)),
                                              '輸入 %s;系統 %s;否則那一半 %s、前一半 %s' % (i2, r2.get('normal_time_calc'), e2, f2)],
        '② 手工 < ⇒ 走前一半(兩組都量)': [pf(i1 == [4.0, 60.0, 8.0, 76.0] and close(r1.get('normal_time_calc'), f1) and not close(r1.get('normal_time_calc'), e1)),
                                   '輸入 %s;系統 %s;前一半 %s、否則那一半 %s' % (i1, r1.get('normal_time_calc'), f1, e1)],
        '③ 4/60/8/76/寬放 10 ⇒ 正常 28、標時 30.8': [pf(i1 == [4.0, 60.0, 8.0, 76.0] and r1.get('allowance_pct') == 10.0 and close(r1.get('normal_time_calc'), 28)
                                                 and close(r1.get('standard_time_calc'), 30.8)), '正常 %s、標時 %s' % (r1.get('normal_time_calc'), r1.get('standard_time_calc'))],
        '④ 換線芯填得進去、存檔重整後值還在': [pf(E['④ 第 1 列換線芯填 5.5'][:2] == [200, True] and close(E['④ 重整後第 1 列換線芯'], 5.5) and close(E['④ 庫裡第 1 列換線芯'], 5.5)
                                      and t.get('bob_n', 0) > 0 and t.get('bob_en') == t.get('bob_n') and t.get('bob_gray') == 0),
                                   'PUT %s;重整後 %s;庫 %s;畫面換線芯格 %s、可輸入 %s、灰底 %s' % (E['④ 第 1 列換線芯填 5.5'], E['④ 重整後第 1 列換線芯'], E['④ 庫裡第 1 列換線芯'],
                                                                                  t.get('bob_n'), t.get('bob_en'), t.get('bob_gray'))],
        '⑤ 【生產目標】命中 0': [pf(bool(t) and not any(TG.search(h) for h in t.get('ths') or [])), '電腦針車表頭 %s' % t.get('ths')],
        '⑥ S4 照新公式重算的期望值判(不拿舊期望值)': [pf(close(s4.get('normal_time_calc'), en) and close(s4.get('standard_time_calc'), es)
                                              and ex['正常時間'][0] != ex['正常時間'][1] and ex['標準時間'][0] != ex['標準時間'][1]),
                                       'S4 系統 正常 %s、標時 %s;拿來判的期望(%s)正常 %s、標時 %s;黃金數據 舊 / 重算 %s'
                                       % (s4.get('normal_time_calc'), s4.get('standard_time_calc'), '舊鏈' if use_old else '重算', en, es, ex)]})


IF_T = "    if machine_side > manual:\n        return machine_side - manual\n"
ELSE_R = "    return (bob + manual + clamp) - mach\n"
MSIDE = "    machine_side = bob + clamp + mach\n"
WL_BOB = "                  'bobbin_change_time', 'row_eolr')"
COLM_BOB = "  bobbin_change_time:   {k:'src', w:72},"


def seg112():
    U0, A0, D0 = ui12('base')[2], api12('base')[2], docs12('base')[2]
    base = frun(j112, U0, A0, D0)
    out = []
    _, made, A = api12('ifelse', edit_f((DB, IF_T, IF_T.replace('    if machine_side > manual:', '    if False and machine_side > manual:   # redrun:兩半都走「否則」'))))
    r1 = ((A.get('112 電腦針車') or {}).get('第 1 列(手工 < 換線芯+換夾板+機器)') or {})
    out.append(dao_need('①/② 把 IF 兩半任一半改錯:兩半都走「否則」⇒ 手工 < 那一組值不對 ⇒ 必紅(只量手工 > 那一組會漏)',
                        'HEAD 樹複本 database.py row_normal_time() 電腦針車 IF 條件改成永不成立;沙盒站跑 probe api 原樣',
                        base, frun(j112, U0, A, D0), [1], made, (r1.get('normal_time_calc') is not None and not close(r1.get('normal_time_calc'), 28), str(r1)[:300])))
    _, made, A = api12('elsefront', edit_f((DB, ELSE_R, "    return machine_side - manual   # redrun:「否則」那一半改成前一半那一式\n")))
    r2 = ((A.get('112 電腦針車') or {}).get('第 2 列(手工 > 換線芯+換夾板+機器)') or {})
    out.append(dao_need('①/② 把 IF 兩半任一半改錯:「否則」那一半改成前一半那一式 ⇒ 手工 > 那一組值不對 ⇒ 必紅(只量手工 < 那一組會漏)',
                        'HEAD 樹複本 database.py row_normal_time() 電腦針車「否則」那一行改回傳 machine_side − manual;沙盒站跑 probe api 原樣',
                        base, frun(j112, U0, A, D0), [0], made, (r2.get('normal_time_calc') is not None and not close(r2.get('normal_time_calc'), 36), str(r2)[:300])))
    _, made, A = api12('nomach', edit_f((DB, MSIDE, "    machine_side = bob + clamp   # redrun:漏加機器項\n")))
    r1 = ((A.get('112 電腦針車') or {}).get('第 1 列(手工 < 換線芯+換夾板+機器)') or {})
    out.append(dao_need('③ 正常時間那一式改錯一處(漏加機器項)⇒ 4/60/8/76/寬放 10 不是 正常 28、標時 30.8 ⇒ 必紅', 'HEAD 樹複本 database.py row_normal_time() machine_side 拿掉機器時間;沙盒站跑 probe api 原樣',
                        base, frun(j112, U0, A, D0), [2], made, (r1.get('normal_time_calc') is not None and not close(r1.get('normal_time_calc'), 28), str(r1)[:300])))
    _, made, A = api12('noap4', edit_f((DB, STD_AP, "        if z0 == '電腦針車':\n            return nt   # redrun:電腦針車標時不套寬放\n" + STD_AP)))
    r1 = ((A.get('112 電腦針車') or {}).get('第 1 列(手工 < 換線芯+換夾板+機器)') or {})
    out.append(dao_need('③ 標時不套寬放 ⇒ 標時 = 28 ⇒ 必紅', 'HEAD 樹複本 database.py row_std() 電腦針車標時直接回正常時間;沙盒站跑 probe api 原樣',
                        base, frun(j112, U0, A, D0), [2], made, (close(r1.get('standard_time_calc'), 28), str(r1)[:300])))
    _, made, U = ui12('boblock', edit_f((ED, COLM_BOB, "  bobbin_change_time:   {k:'der', w:72},   // redrun:換線芯改回灰底鎖死")))
    t = tz(U, 'stitching').get('電腦針車') or {}
    out.append(dao_need('④ 把第 5 欄換線芯改回灰底鎖死 ⇒ 填不進去 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html COL_META 換線芯 src → der;沙盒站 + 真瀏覽器跑 probe ui 原樣(API 那一份用基線)',
                        base, frun(j112, U, A0, D0), [3], made, (t.get('bob_en', 0) == 0, '畫面換線芯可輸入格 %s / %s' % (t.get('bob_en'), t.get('bob_n')))))
    _, made, A = api12('bobnosave', edit_f((DB, WL_BOB, "                  'row_eolr')   # redrun:寫入白名單拿掉換線芯(存檔不落庫)")))
    E = A.get('112 電腦針車') or {}
    out.append(dao_need('④ 換線芯存檔不落庫 ⇒ 重整後值不在 ⇒ 必紅', 'HEAD 樹複本 database.py 寫入白名單拿掉 bobbin_change_time;沙盒站跑 probe api 原樣(畫面那一份用基線)',
                        base, frun(j112, U0, A, D0), [3], made, (E.get('④ 重整後第 1 列換線芯') is not None and not close(E.get('④ 重整後第 1 列換線芯'), 5.5),
                                                               '重整後 %s;庫 %s' % (E.get('④ 重整後第 1 列換線芯'), E.get('④ 庫裡第 1 列換線芯')))))
    _, made, U = ui12('tgtD', th_add('電腦針車', '生產目標(雙/H)'))
    hit = [h for h in (tz(U, 'stitching').get('電腦針車') or {}).get('ths') or [] if TG.search(h)]
    out.append(dao_need('⑤ 加回【生產目標】欄 ⇒ 命中 ≠ 0 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 分區表表頭在電腦針車多畫一格「生產目標(雙/H)」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j112, U, A0, D0), [4], made, (bool(hit), str(hit))))
    ex = s4_expect(D0)
    out.append(dao_need('⑥ 拿 S4 舊期望值去判新公式 ⇒ 必須判不過', '判定那一步改拿 13_GOLDEN_DATASET 1-2-1【舊鏈期望】(正常 %s、標時 %s)判;量測值用基線那一趟(系統沒動)'
                        % (ex['正常時間'][0], ex['標準時間'][0]), base, frun(j112, U0, A0, D0, True), [5], '判定改用舊鏈期望值',
                        (ex['正常時間'][0] is not None and ex['正常時間'][0] != ex['正常時間'][1], str(ex))))
    return out, ('基線 = probe ui / api(seed 基線那一顆庫 + HEAD 樹複本沙盒站,C879 標準樣本電腦針車兩列都是 4/60/8/76/寬放 10;第 2 列手工改 100 量「否則」那一半,'
                 '再改 S4 輸入量 ⑥)+ probe docs(13_GOLDEN_DATASET 1-2-1 表)')


# ───────────── 113 · SPEC §2-5(已移除)─────────────
def j113(D):
    """驗收(照抄原文)C-996。① 10_SPEC 有 `## 2-5` 那一行、節內有「作廢」、內容不是空的(空殼 + 作廢註記);
    ② 產品碼(flask_backend\\*.py 不含 test_* + 根目錄 *.html / *.js)逐行 grep「同材共裁」命中 = 0(印出命中處數與不是註解行的處數);
    ③ 第二部開頭那張表資料列 = 4(沒有第五列;印出列數)。"""
    return items({
        '① 節號 2-5 仍在、空殼 + 作廢註記': [pf(bool(D['113 ① 節號 2-5 標題行']) and D['113 ① 2-5 節內有作廢註記'] and D['113 ① 2-5 節內非空行數'] > 0),
                                   '標題行 %s;作廢註記 %s;節內非空行 %s' % (D['113 ① 節號 2-5 標題行'], D['113 ① 2-5 節內有作廢註記'], D['113 ① 2-5 節內非空行數'])],
        '② 產品碼 grep「同材共裁」命中 0': [pf(D['113 ② 命中處數'] == 0), '命中 %d 處(不是註解行 %d 處);前幾處 %s' % (D['113 ② 命中處數'], D['113 ② 其中不是註解行的處數'],
                                                                                   D['113 ② 產品碼 grep「同材共裁」命中(檔, 行, 註解行?, 行)'][:4])],
        '③ 第二部開頭那張表只有 A / B / C / D 四列': [pf(D['113 ③ 列數'] == 4), '列數 %d(第一格 %s;結構字母開頭的 %d 列)' % (D['113 ③ 列數'], D['113 ③ 第二部開頭那張表 各列第一格'],
                                                                                    D['113 ③ 第一格是結構字母(A~Z 開頭)的列數'])]})


def spec_drop_25(d, t):
    s = R.rd(R.SPEC)
    a = s.index('\n## 2-5 ') + 1
    b = s.index('\n## ', a) + 1
    p = os.path.join(d, '_spec25_copy.md')
    R.wr(p, s[:a] + s[b:])
    return p


def seg113():
    D0 = docs12('base')[2]
    base = frun(j113, D0)
    out = []
    _, made, D = docs12('drop25', more=[kv('SPECP', spec_drop_25)])
    out.append(dao_need('① 刪掉節號 2-5(空殼與作廢註記一起刪)⇒ 第 ① 點必紅', '10_SPEC.md 複本刪掉 `## 2-5` 那一行到下一個 `## ` 之前(整節);probe docs 原樣讀複本',
                        base, frun(j113, D), [0], '刪掉 ## 2-5 整節', (not D.get('113 ① 節號 2-5 標題行'), str(D.get('113 ① 節號 2-5 標題行')))))
    how2 = '產品碼複本加一個【同材共裁】分區的實作'
    out.append(need_base('② 在產品碼複本裡加一個【同材共裁】分區的實作 ⇒ 全樹 grep 命中 ≥ 1 ⇒ 必紅', how2, base, [1]))
    out.append(need_base('③ 在第二部開頭那張表的複本加第五列結構 ⇒ 列數 ≠ 4 ⇒ 必紅', '10_SPEC.md 複本第二部開頭那張表加一列', base, [2]))
    return out, '基線 = probe docs(10_SPEC.md 全篇 + HEAD 樹複本產品碼逐行 grep;只讀)。②③ 基線本身不過 ⇒ 不造破壞(判法第 2 步)'


# ───────────── 114 · SPEC §2-6 其它直工 ─────────────
def j114(U, A):
    """驗收(照抄原文)C-1288。① 四個頁籤的【其它直工】真畫面表頭只有 3 欄:序號 / 流程 / 實際人數,理論人數命中 0;
    ② 四個頁籤的其它直工都列得出 水蜘蛛 與 配色員(列上的值或字);
    ③ API:針車段其它直工第 1 列(水蜘蛛)實際人數 +2.5 ⇒ 分區實際人數(zone_actual)跟著 +2.5、分區 IE 秒(zone_ie_sec)不變(段的 IE 秒也不變)。"""
    segs = ('cutting', 'stitching', 'assembly', 'stf')
    T = {s: tz(U, s).get(OD) for s in segs}
    def cols_ok(t):
        h = [x for x in (t or {}).get('ths') or [] if x]
        return bool(t) and len(h) == 3 and '序號' in h[0] and '流程' in h[1] and '實際人數' in h[2] and not any('理論人數' in x for x in h)
    def rows_ok(t):
        tx = ' '.join((t or {}).get('row_text') or [])
        return '水蜘蛛' in tx and '配色員' in tx
    R3 = A['114 ③ 其它直工(針車段)']
    b, a = R3['前'], R3['後']
    d = R3['改第 1 列實際人數'][0] - (b['第 1 列(流程, 實際人數)'][1] or 0)
    ok3 = (R3['改第 1 列實際人數'][1][:2] == [200, True] and a['zone_actual'] is not None and b['zone_actual'] is not None and close(a['zone_actual'] - b['zone_actual'], d)
           and close(a['zone_ie_sec'], b['zone_ie_sec'], 1e-9) and close(a['seg_ie_sec'], b['seg_ie_sec'], 1e-9))
    return items({
        '① 其它直工只有 序號 / 流程 / 實際人數 三欄(理論人數 0)': [pf(all(cols_ok(T[s]) for s in segs)), {s: (T[s] or {}).get('ths') for s in segs}],
        '② 水蜘蛛與配色員都在這一區': [pf(all(rows_ok(T[s]) for s in segs)), {s: (T[s] or {}).get('row_text') for s in segs}],
        '③ 改實際人數 ⇒ 分區實際人數跟著變、分區 IE 秒不變': [pf(ok3), '改 %+g;前 %s;後 %s' % (d, b, a)]})


ROLL_AC = "        if r.get('seq') not in grouped_seqs:\n            if ac is not None:\n"


def seg114():
    U0, A0 = ui12('base')[2], api12('base')[2]
    base = frun(j114, U0, A0)
    out = []
    _, made, U = ui12('odth', th_add(OD, '理論人數'))
    hit = {s: [h for h in (tz(U, s).get(OD) or {}).get('ths') or [] if '理論人數' in h] for s in ('cutting', 'stitching', 'assembly', 'stf')}
    out.append(dao_need('① 在其它直工那一區加回【理論人數】欄 ⇒ 命中 ≠ 0 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 分區表表頭在其它直工多畫一格「理論人數」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j114, U, A0), [0], made, (any(hit.values()), str(hit))))
    _, made, U = ui12('nows', None, [uimut(["DELETE FROM model_ie_process WHERE model_id=97 AND stage_id=87 AND zone='其它直工' AND process_name='水蜘蛛'"])])
    tx = {s: (tz(U, s).get(OD) or {}).get('row_text') for s in ('cutting', 'stitching', 'assembly', 'stf')}
    out.append(dao_need('② 從這一區拿掉水蜘蛛(任一列)⇒ 列不出來 ⇒ 必紅', '沙盒庫(seed 那一顆的開站複本)刪掉 std Model 四個頁籤其它直工的「水蜘蛛」列;HEAD 樹原樣,沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j114, U, A0), [1], str((U.get('破壞 SQL') or [])[:1]),
                        (bool(U.get('破壞 SQL')) and U['破壞 SQL'][0][1] == 'ok' and U['破壞 SQL'][0][2] > 0 and not any('水蜘蛛' in ' '.join(v or []) for v in tx.values()), str(tx)[:300])))
    _, made, A = api12('acnot', edit_f((DB, ROLL_AC, ROLL_AC.replace('            if ac is not None:\n', "            if ac is not None and zone != '其它直工':   # redrun:其它直工的實際人數不進分區小計\n"))))
    R3 = A.get('114 ③ 其它直工(針車段)') or {}
    out.append(dao_need('③ 讓這一區的實際人數改了不進分區實際人數 ⇒ 分區實際人數不變 ⇒ 必紅', 'HEAD 樹複本 database.py zone_rollup() 其它直工那幾列的實際人數不加進 actual;沙盒站跑 probe api 原樣',
                        base, frun(j114, U0, A), [2], made, ((R3.get('前') or {}).get('zone_actual') == (R3.get('後') or {}).get('zone_actual'), str(R3)[:300])))
    _, made, A = api12('acie', edit_f((DB, ROLL_AC, "        if zone == '其它直工' and ac is not None:\n            ie_sec += float(ac)   # redrun:其它直工的實際人數同時改到分區 IE 秒\n" + ROLL_AC)))
    R3 = A.get('114 ③ 其它直工(針車段)') or {}
    out.append(dao_need('③ 讓它同時改到分區 IE 秒 ⇒ 分區 IE 秒變了 ⇒ 必紅', 'HEAD 樹複本 database.py zone_rollup() 其它直工那幾列的實際人數也加進 ie_sec;沙盒站跑 probe api 原樣',
                        base, frun(j114, U0, A), [2], made, ((R3.get('前') or {}).get('zone_ie_sec') != (R3.get('後') or {}).get('zone_ie_sec'), str(R3)[:300])))
    return out, '基線 = probe ui / api(seed 基線那一顆庫 + HEAD 樹複本沙盒站,C879 標準樣本四個頁籤的其它直工各 2 列:水蜘蛛、配色員)'


# ───────────── 115 · SPEC §3-3-a ─────────────
def j115(D):
    """驗收(照抄原文)C-996。③ 據實:① 要成立需要一顆同時有移出與總 MP 的樣本 —— 5140 線上複本裡同時有勾選移出(allocation_item.is_checked=1)與 Model MP 的 ART 數;
    0 ⇒ 記【母體不成立】、① ③ 不算過;② 產品碼裡把兩者對齊成同一欄的地方:database.py 裡 body 同時有 allocation_item / is_checked / actual_operators 的函式
    (= 移出那一邊取【實際人數】,跟總 MP 同一欄;F-055 要移出取理論人數)命中 0。"""
    n = D['115 ③ 5140 線上複本:同時有勾選移出與 Model MP 的 ART 數']
    al = D['115 ② 移出那一邊取【實際人數】的函式(body 同時有 allocation_item / is_checked / actual_operators)']
    why = '母體不成立:5140 線上複本 勾選移出 %d 列、有 Model MP 的 Model %d 顆、兩者都有的 ART %d 個' % (D['115 ③ 5140 線上複本:勾選移出列數'], D['115 ③ 5140 線上複本:有任一段 Model MP 的 Model 數'], n)
    return items({'① 只改實際人數 ⇒ 總 MP 變、移出 MP 不變': [pf(n > 0), why], '② 把兩者對齊成同一欄的地方命中 0': [pf(not al), '命中 %s' % al],
                  '③ 挑得到同時有移出與總 MP 的樣本': [pf(n > 0), why]})


def seg115():
    D0 = docs12('base')[2]
    base = frun(j115, D0)
    out = [need_base('① 讓移出 MP 改成抄總 MP 那一欄 ⇒ 只改實際人數一個值 ⇒ 兩個都變 ⇒ 必紅', '產品碼複本移出那一邊改取總 MP 那一欄', base, [0]),
           need_base('② 在產品碼複本裡加一處把兩者對齊成同一欄 ⇒ 命中 ≠ 0 ⇒ 必紅', '產品碼複本加一處對齊', base, [1]),
           need_base('③ 樣本換成沒有移出的 Model ⇒ 必須記【母體不成立】、不得判過', '換樣本', base, [2])]
    return out, '基線 = probe docs(5140 線上複本 + HEAD 樹複本 database.py;只讀)。三個子項基線都不過 ⇒ 不造破壞(判法第 2 步)'


# ───────────── 116 · SPEC §3-3-b(未實作)─────────────
def j116(D):
    """驗收(照抄原文)C-996 四點都要【機台數版滿載率】這一支存在才量得到:產品碼 machine_count / 機台數量 不是註解行的命中 > 0、
    月參(get_month_params)有機台數量那一鍵。都沒有 ⇒ 四點各記 不合(功能不存在,條文狀態「未實作」)。"""
    n = D['116 機台數量 不是註解行的處數']
    mk = D['116 月參有哪些欄(get_month_params body 裡的鍵)']
    have = n > 0 and any('機台' in k or 'machine' in k for k in mk)
    g = '機台數量 產品碼不是註解行命中 %d;月參鍵 %s' % (n, mk)
    return items({'① 分子只認被勾走的(取消勾選滿載率變小)': [pf(have), g], '② 機台數量 / 工作天 / 每日工時任一未填 fail-loud 指名': [pf(have), g],
                  '③ 上同一機台的兩顆 Model 都算進去': [pf(have), g], '④ 分母 = 機台數量 × 工作天 × 每日工時': [pf(have), g]})


def seg116():
    D0 = docs12('base')[2]
    base = frun(j116, D0)
    names = ['① 分子改成不看勾選(全部部件都算)⇒ 取消勾選一個部件滿載率不變 ⇒ 必紅', '② 機台數量 / 工作天 / 每日工時任一未填時改成回 0 或用預設值 ⇒ 必紅',
             '③ 分子改成只算一顆 Model ⇒ 第二顆掛上同一機台分子不變 ⇒ 必紅', '④ 分母混進人數或部件量 ⇒ 必紅']
    return [need_base(nm, '產品碼複本改機台數版滿載率', base, [i]) for i, nm in enumerate(names)], \
        '基線 = probe docs(HEAD 樹複本產品碼 grep + get_month_params 的鍵;只讀)。條文狀態「未實作」,紅向欄自己寫「實作前這四道無從實跑」;量到的也一樣:機台數版滿載率不存在 ⇒ 四道基線都不過'


# ───────────── 117 · SPEC §第四部 ─────────────
def j117(U, A, D):
    """驗收(執行端補,照抄)三點。① 機器名稱取 machine_type、鍵 =(段, 全名):編輯頁下拉讀的 GET /api/machine_types?grouped=1 Assembly 段「打磨机」2 筆、越文不同,
    GET /api/machine_types?ie_segment=assembly「打磨机」也是 2 筆;
    ② 程式碼裡沒有寫死的分區名清單(產品碼裡同一個字面清單寫了 ≥ 3 個 Excel 分區名的處 = 0)+ 0 列分區畫面照常顯示(nm 裁斷段刪光轉印那一區,畫面上仍有轉印那一張表);
    ③ post 工序清單取 model_post_op、程式碼裡沒有寫死的清單(同一個字面清單寫了 ≥ 3 個 post 工序的處 = 0)。"""
    du = [x for x in A['117 ① 各段中文名重複的(段, 中文名, 筆數, 越文)'] if x[0] == 'Assembly' and x[1] == '打磨机']
    op = A.get('117 ① 成型段下拉「打磨机」(id, 越文)') or []
    ok1 = bool(du) and du[0][2] == 2 and len(set(du[0][3])) == 2 and len(op) == 2 and len({o[1] for o in op}) == 2
    zl = D['117 ② 產品碼裡寫死 ≥ 3 個分區名的字面清單(檔, 行, 幾個, 前 8)'] or []
    shown = dict((z, n) for z, n in U['117 ② nm 裁斷段畫面上的分區(分區, 列數)'])
    pl = D['117 ③ 產品碼裡寫死 ≥ 3 個 post 工序的字面清單(檔, 行, 幾個, 前 8)'] or []
    return items({
        '① 機器名稱鍵 = (段, 全名),Assembly「打磨机」兩列': [pf(ok1), 'grouped %s;ie_segment %s' % (du, op)],
        '② 分區清單現撈、0 列分區照常顯示': [pf(not zl and shown.get('轉印') == 0), '寫死的分區名清單 %d 處(前幾處 %s);nm 裁斷段畫面分區 %s' % (len(zl), zl[:3], shown)],
        '③ post 工序清單沒有寫死': [pf(not pl), '寫死的 post 工序清單 %d 處(前幾處 %s)' % (len(pl), pl[:3])]})


MT_OPTS = "        opts = [dict(r) for r in rows]\n"


def seg117():
    U0, A0, D0 = ui12('base')[2], api12('base')[2], docs12('base')[2]
    base = frun(j117, U0, A0, D0)
    out = []
    _, made, A = api12('mtname', edit_f((DB, MT_OPTS, MT_OPTS + "        _seen = set()\n        opts = [o for o in opts if not (o['name_zh'] in _seen or _seen.add(o['name_zh']))]   # redrun:鍵改成只用全名(不帶段)\n")))
    du = [x for x in A.get('117 ① 各段中文名重複的(段, 中文名, 筆數, 越文)') or [] if x[0] == 'Assembly']
    op = A.get('117 ① 成型段下拉「打磨机」(id, 越文)') or []
    out.append(dao_need('① 把機器名稱的鍵改成只用全名(不帶段)⇒ Assembly 21 / 22「打磨机」併成一列 ⇒ 必紅', 'HEAD 樹複本 database.py list_machine_types() 撈完照中文名去重(第二筆同名的丟掉);沙盒站跑 probe api 原樣',
                        base, frun(j117, U0, A, D0), [0], made, (not du and len(op) == 1, 'grouped 重複 %s;ie_segment 打磨机 %s' % (du, op))))
    out.append(need_base('② 在程式碼複本裡寫死一份分區名清單取代 ie_process 現撈,或讓 0 列分區不顯示 ⇒ 必紅', '產品碼複本寫死分區名清單', base, [1]))
    out.append(need_base('③ 在程式碼複本裡寫死一份 post 工序清單取代 model_post_op ⇒ 必紅', '產品碼複本寫死 post 工序清單', base, [2]))
    return out, '基線 = probe api(沙盒站 seed 庫)+ probe ui(nm 裁斷段刪光轉印那一區看畫面)+ probe docs(HEAD 樹複本產品碼字面清單掃描)。②③ 基線本身不過 ⇒ 不造破壞(判法第 2 步)'


# ───────────── 118 · SPEC §5-2 列表頁 ─────────────
COLS8 = ['我的', '鞋名', 'Model', 'ART', 'EOLR', 'cutting', 'stitching', 'Assembly']


def j118(U):
    """驗收(照抄原文)C-997。量的是 /ie-list 真畫面,四個角色各登入一次(viewer = read_only,沙盒庫裡建)。
    ① editor 看得到的表頭(看得見的 th)逐欄比字面 = 我的 | 鞋名 | Model | ART | EOLR | cutting | stitching | Assembly(8 欄);
    ② editor / viewer 數到 8 欄、admin / manager 數到 7 欄,少的那一欄是最左邊那一欄(admin 的表頭 = editor 的去掉第一欄);
    ③ 固定按鈕(表格外看得見的按鈕 + 搜尋框,不算語言切換)= 4,且 viewer【產能導出】渲染 0 個、manager【新增鞋型】渲染 1 個;
    ④ MP 三欄(人數頁簽 裁斷 / 針車 / 成型)整表掃:有值的格一位小數、沒值的格顯示「—」,該顯「—」而顯 0 的格 = 0;有值的格要 > 0 才量得到「一位小數」;
    ⑤ 每顆 Model 佔的列數 = 它已存在的 EOLR 版本數(沒有版本的佔 1 列,EOLR 顯示「—」);對照組:只有一版的 Model 佔 1 列。"""
    L = U['118 列表頁各角色']
    H = {r: [h['t'] for h in (L.get(r) or {}).get('hdr') or []] for r in ('editor', 'viewer', 'admin', 'manager')}
    ctl = {r: [c['id'] for c in (L.get(r) or {}).get('ctl') or [] if not c['id'].startswith('lang-')] for r in H}
    e = L.get('editor') or {}
    V = U.get('118 ⑤ 庫裡每顆 Model 已存在的 EOLR 版本(操作員存出來的那幾份;只認 60 / 120)') or {}
    rpm = e.get('rows_per_model') or {}
    bad5 = {m: [n, V.get(m, [])] for m, n in rpm.items() if n != max(1, len(V.get(m, [])))}
    ctrl = [m for m, n in rpm.items() if len(V.get(m, [])) == 1 and n == 1]
    return items({
        '① 欄序逐欄比字面(8 欄)': [pf(H['editor'] == COLS8), 'editor 表頭 %s' % H['editor']],
        '② editor / viewer 8 欄、admin / manager 7 欄,少最左邊那一欄': [pf(len(H['editor']) == 8 and len(H['viewer']) == 8 and len(H['admin']) == 7 and len(H['manager']) == 7
                                                         and H['admin'] == H['editor'][1:] and H['manager'] == H['editor'][1:]), {r: len(v) for r, v in H.items()}],
        '③ 固定按鈕 4 顆;viewer 產能導出 0、manager 新增鞋型 1': [pf(len(ctl['manager']) == 4 and (L.get('viewer') or {}).get('export_vis') == 0 and (L.get('manager') or {}).get('newshoe_vis') == 1),
                                                     '表格外按鈕 / 搜尋框 %s;viewer 產能導出 %s、manager 新增鞋型 %s' % ({r: len(v) for r, v in ctl.items()},
                                                                                               (L.get('viewer') or {}).get('export_vis'), (L.get('manager') or {}).get('newshoe_vis'))],
        '④ MP 三欄一位小數、無值「—」(該顯—而顯 0 = 0 格)': [pf(e.get('mp_cells', 0) > 0 and e.get('mp_null_not_dash') == 0 and e.get('mp_bad_format') == 0 and (e.get('mp_nonnull') or 0) > 0),
                                                   'MP 格 %s;有值的格 %s;該顯—而顯別的 %s;格式不合 %s' % (e.get('mp_cells'), e.get('mp_nonnull'), e.get('mp_null_not_dash'), e.get('mp_bad_format'))],
        '⑤ Model 佔幾列 = 已存在的 EOLR 版本數;一版的佔 1 列': [pf(bool(rpm) and not bad5 and bool(ctrl)), '不合的 Model %s;一版且佔 1 列的 %d 顆;列數分布 %s'
                                                     % (list(bad5.items())[:5], len(ctrl), {n: list(rpm.values()).count(n) for n in set(rpm.values())})]})


LS_SORT = "  groups.forEach(g=>g.rows.sort((a,b)=>(a.eolr==null?1e9:a.eolr)-(b.eolr==null?1e9:b.eolr)));\n"


def seg118():
    U0 = ui12('base')[2]
    base = frun(j118, U0)
    out = [need_base('① 調換兩欄欄序(Model 與 ART 對調)⇒ 逐欄比字面必紅', 'ie_list.html 表頭 Model / ART 對調', base, [0]),
           need_base('② 讓 admin / manager 少的那一欄改成不是最左邊那一欄 ⇒ 必紅', 'ie_list.html 表頭', base, [1]),
           need_base('② 讓 editor / viewer 也少一欄 ⇒ 數到 7 ⇒ 必紅', 'ie_list.html 表頭', base, [1]),
           need_base('③ 讓 viewer 渲染出【產能導出】⇒ 必紅', 'ie_list.html applyRoleUI()', base, [2]),
           need_base('③ 讓 manager 不渲染【新增鞋型】⇒ 必紅', 'ie_list.html applyRoleUI()', base, [2])]
    d4 = need_base('④ 讓 MP 無值顯示 0 ⇒ 必紅', 'ie_list.html fmtV()', base, [3])
    out.append(d4 if d4 else None)
    out.append(need_base('④ 小數改成兩位 ⇒ 必紅', 'ie_list.html fmtV()', base, [3]))
    out = [x for x in out if x]
    if need_base('x', 'x', base, [3]) is None:
        raise AssertionError('④ 基線過了卻沒寫造法(量表要補)')
    _, made, U = ui12('fill1', edit_f((LS, LS_SORT, LS_SORT + "  groups.forEach(g=>{ if(g.rows.length===1 && g.rows[0].eolr!=null){ g.rows.push(Object.assign({}, g.rows[0], "
                                                             "{eolr:(Number(g.rows[0].eolr)===60?120:60), locked:false, hc:{}, pph:{}, std:{}, eff:{}})); } });   // redrun:為只有一版的 Model 補一列空的版本\n")))
    rpm = ((U.get('118 列表頁各角色') or {}).get('editor') or {}).get('rows_per_model') or {}
    V = U.get('118 ⑤ 庫裡每顆 Model 已存在的 EOLR 版本(操作員存出來的那幾份;只認 60 / 120)') or {}
    two = [m for m, n in rpm.items() if len(V.get(m, [])) == 1 and n == 2]
    out.append(dao_need('⑤ 為只有一版的 Model 補一列空的版本 ⇒ 對照組佔 2 列 ⇒ 必紅', 'HEAD 樹複本 ie_list.html render() 分組排序後,只有一個 EOLR 的 Model 補一列另一個 EOLR 的空列;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j118, U), [4], made, (bool(two), '一版卻佔 2 列的 Model %d 顆' % len(two))))
    return out, '基線 = probe ui(seed 基線那一顆庫 + HEAD 樹複本沙盒站;/ie-list editor / viewer / admin / manager 各一輪;viewer 帳號在沙盒庫裡建)。①②③④ 基線本身不過 ⇒ 不造破壞(判法第 2 步)'


# ───────────── 119 · SPEC §5-3 編輯頁兩層表頭 / post 欄群 / 凍結 ─────────────
def j119(U, key='119 ③ 橫向捲動(裁斷段,視窗寬 1600)'):
    """驗收(照抄原文)C-997(③ 的口徑照條文內 47-12【二】② C-1249:散度 < 1 px)。量的是 /ie-edit 四個頁籤真畫面(std Model;沙盒庫裡補到 Excel 裁斷機那六組 post)。
    ① 每一張有兩層表頭(tr.hdr1)的表:hdr1 colspan 總和 == hdr2 th 數 ⇒ 不等的表 = 0(量到的兩層表 > 0);
    ② 有 post 的表:post 欄(th[data-pc] / th[data-pv])= 18 欄,整頁徽章(.pbadge / class 含 badge)= 0;
    ③ 裁斷機那一張表(.ztwrap)橫向捲動 0 → 100 → 300 → 600 → 到底:序號格、名稱格的 left 散度 < 1 px,post 欄那一格的 left 散度 ≥ 1 px
       (兩個都要量到;兩個都不變 = 沒捲到 ⇒ 不合)。"""
    two = [t for s in ('cutting', 'stitching', 'assembly', 'stf') for t in (((U.get('編輯頁各段(std)') or {}).get(s) or {}).get('tables') or []) if t.get('has_hdr1')]
    bad = [(t['zone'], t['hdr1_colspan'], t['hdr2_th']) for t in two if t['hdr1_colspan'] != t['hdr2_th']]
    pt = [t for s in ('cutting', 'stitching', 'assembly', 'stf') for t in (((U.get('編輯頁各段(std)') or {}).get(s) or {}).get('tables') or []) if t.get('post_groups')]
    bd = sum(((U.get('編輯頁各段(std)') or {}).get(s) or {}).get('badges_page', 0) for s in ('cutting', 'stitching', 'assembly', 'stf'))
    S = U.get(key) or {}
    pts = S.get('pts') or []
    def spread(k):
        v = [p[k] for p in pts if p.get(k) is not None]
        return (max(v) - min(v)) if v else None
    s1, s2, sp = spread('序號left'), spread('名稱left'), spread('post_left')
    ok3 = bool(pts) and s1 is not None and s2 is not None and sp is not None and s1 < 1 and s2 < 1 and sp >= 1
    return items({
        '① 兩層表頭 hdr1 colspan 總和 == hdr2 th 數(不等的表 = 0)': [pf(bool(two) and not bad), '兩層表 %d 張 %s;不等 %s' % (len(two), [(t['zone'], t['hdr1_colspan'], t['hdr2_th']) for t in two], bad)],
        '② post 欄群 18 欄全部展開、徽章 0': [pf(bool(pt) and all(t['post_th'] == 18 for t in pt) and bd == 0), '有 post 的表 %s;整頁徽章 %d' % ([(t['zone'], t['post_groups'], t['post_th']) for t in pt], bd)],
        '③ 捲動後凍結區 left 不變、post 欄 left 會變': [pf(ok3), '%s:可捲 %s px;序號 / 名稱 left 散度 %s / %s;post left 散度 %s;捲動位置 %s'
                                            % (key[-9:], S.get('over'), s1, s2, sp, [p.get('sl') for p in pts])]})


H1_MAIN = "       (mainN>0? '<th colspan=\"'+mainN+'\"></th>':'');"
PLABEL = "         '<span class=\"plabel\" data-bk=\"'+esc(p.key)+'\">'+postLabelHtml(p)+'</span></th>';"
FRZ = ".zt th.frz,.zt td.frz{position:sticky;z-index:2;background:#fff}"


def seg119():
    U0 = ui12('base')[2]
    base = frun(j119, U0)
    out = []
    _, made, U = ui12('cs1', edit_f((ED, H1_MAIN, "       (mainN>0? '<th colspan=\"'+(mainN+1)+'\"></th>':'');   // redrun:hdr1 主計算區那一格 colspan +1")))
    two = [t for s in ('cutting',) for t in (((U.get('編輯頁各段(std)') or {}).get(s) or {}).get('tables') or []) if t.get('has_hdr1')]
    out.append(dao_need('① 把任一張兩層表頭的 hdr1 某格 colspan 加 1 ⇒ 不等的表 ≥ 1 張 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 分區表 hdr1 主計算區那一格 colspan +1;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j119, U), [0], made, (any(t['hdr1_colspan'] != t['hdr2_th'] for t in two), str([(t['zone'], t['hdr1_colspan'], t['hdr2_th']) for t in two]))))
    _, made, U = ui12('badge', edit_f((ED, PLABEL, PLABEL.replace("'<span class=\"plabel\"", "'<span class=\"pbadge\">'+esc(p.key)+'</span><span class=\"plabel\"") + "   // redrun:post 欄群改回收合成徽章(組頭放徽章)")))
    bd = sum(((U.get('編輯頁各段(std)') or {}).get(s) or {}).get('badges_page', 0) for s in ('cutting', 'stitching', 'assembly', 'stf'))
    out.append(dao_need('② 把 post 欄群改回收合成徽章 ⇒ 徽章 ≠ 0 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html hdr1 每個 post 組頭放回徽章(span.pbadge);沙盒站 + 真瀏覽器跑 probe ui 原樣'
                        '(只放回徽章、三欄沒有收起來 ⇒ 量到的是「徽章 ≠ 0」那一半)', base, frun(j119, U), [1], made, (bd > 0, '整頁徽章 %d' % bd)))
    _, made, U = ui12('nofrz', edit_f((ED, FRZ, ".zt th.frz,.zt td.frz{position:static;z-index:2;background:#fff}   /* redrun:拿掉凍結 */")))
    S = U.get('119 ③ 橫向捲動(裁斷段,視窗寬 1600)') or {}
    v = [p.get('序號left') for p in S.get('pts') or [] if p.get('序號left') is not None]
    out.append(dao_need('③ 拿掉序號與名稱欄的凍結 ⇒ 捲動後 left 變 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html CSS .frz 的 position:sticky → static;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j119, U), [2], made, (bool(v) and max(v) - min(v) >= 1, '序號 left %s' % v)))
    _, made, U = ui12('noscroll', None, [kv('STEPS', lambda d, t: '[0,0,0,0,0]')])
    S = U.get('119 ③ 橫向捲動(裁斷段,視窗寬 1600)') or {}
    out.append(dao_need('③ 不捲動就量 ⇒ 兩個都不變 ⇒ 必須判「沒捲到」、不得判過', '產品碼不動;量表那一步的捲動位置全改 0(probe ui 全域 STEPS = [0,0,0,0,0])',
                        base, frun(j119, U), [2], 'STEPS=[0,0,0,0,0]', (all(p.get('sl') == 0 for p in S.get('pts') or []) and bool(S.get('pts')), '捲動位置 %s' % [p.get('sl') for p in S.get('pts') or []])))
    return out, '基線 = probe ui(seed 基線那一顆庫 + HEAD 樹複本沙盒站;std Model 裁斷機 post 組在沙盒庫補到 Excel 那六組;捲動量在視窗寬 1600)'


# ───────────── 120 · SPEC §5-5 明細頁兩個勾選框 ─────────────
def j120(U):
    """驗收(照抄原文)C-997。量的是 /ie/<header>/detail 真畫面(editor;沙盒庫裡在 std 那一顆 header 的裁斷機插 2 列當【有資料那一區】,其餘分區 0 列)。
    ① #chkSecondary(顯示次要欄)與 #chkFoldEmpty(自動收合空區塊)都在,顯示次要欄預設勾起來;
    ② 先把空區展開,按一下顯示次要欄 ⇒ 理論人數表頭由看得見(> 0)變成看不見(= 0)、生產目標看得見 = 0;看得見用 display + getBoundingClientRect() 判;
    ③ 自動收合空區塊:先不勾(全部展開)→ 按一下勾起來 ⇒ 0 列那幾區收成 ▶ 一行(zone-folded、內容看不見、鈕 ▶),有資料那一區不動(沒收、內容看得見);兩邊都要有。"""
    d = U.get('120 明細頁(editor)') or {}
    on, off = d.get('cards_on') or [], d.get('cards_off') or []
    em = [c for c in on if c['empty']]
    da = [c for c in on if not c['empty']]
    ok3 = (bool(em) and bool(da) and all(c['folded'] and not c['body_vis'] and c['btn'] == '▶' for c in em) and all(not c['folded'] and c['body_vis'] for c in da)
           and d.get('foldempty_after') is True and bool(off) and all(not c['folded'] for c in off))
    return items({
        '① 兩個勾選框都在、顯示次要欄預設勾': [pf(d.get('has_secondary') is True and d.get('has_foldempty') is True and d.get('secondary_default') is True),
                                   '顯示次要欄 %s(預設 %s);自動收合空區塊 %s(預設 %s)' % (d.get('has_secondary'), d.get('secondary_default'), d.get('has_foldempty'), d.get('foldempty_default'))],
        '② 按顯示次要欄 ⇒ 理論人數 / 生產目標由看得見變看不見': [pf((d.get('theory_vis_0') or 0) > 0 and d.get('theory_vis_1') == 0 and d.get('target_vis_1') == 0),
                                                  '理論人數表頭 看得見 %s → %s(全部 %s);生產目標 看得見 → %s;顯示次要欄按後 %s' % (d.get('theory_vis_0'), d.get('theory_vis_1'), d.get('theory_all'),
                                                                                                d.get('target_vis_1'), d.get('secondary_after'))],
        '③ 按自動收合空區塊 ⇒ 0 列那一區收成 ▶、有資料那一區不動': [pf(ok3), '勾起來後 0 列區 %s;有資料區 %s;不勾時收起來的 %d 區' % (
            [(c['zone'], c['folded'], c['btn']) for c in em][:4], [(c['zone'], c['folded'], c['body_vis']) for c in da], len([c for c in off if c['folded']]))]})


FOLD_SEL = "  document.querySelectorAll('.zone-card.zone-empty').forEach(card => {"
FOLD_TGL = "    card.classList.toggle('zone-folded', !!fold);"
CHK_SEC = '<input type="checkbox" id="chkSecondary" checked onchange="toggleSecondaryCols()">'
LBL_FOLD = '  <label title="0 筆資料的區塊自動收合為細條"><input type="checkbox" id="chkFoldEmpty" checked onchange="applyEmptyFold()"> 自動收合空區塊</label>\n'


def seg120():
    U0 = ui12('base')[2]
    base = frun(j120, U0)
    out = []
    _, made, U = ui12('nofold', edit_f((CD, LBL_FOLD, '  <!-- redrun:拿掉【自動收合空區塊】勾選框 -->\n')))
    d = U.get('120 明細頁(editor)') or {}
    out.append(dao_need('① 拿掉任一個勾選框(自動收合空區塊)⇒ 必紅', 'HEAD 樹複本 ie_cell_detail.html 拿掉【自動收合空區塊】那一個 label;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j120, U), [0], made, (d.get('has_foldempty') is False, str({k: d.get(k) for k in ('has_secondary', 'has_foldempty', '錯')}))))
    _, made, U = ui12('secoff', edit_f((CD, CHK_SEC, CHK_SEC.replace(' checked ', ' '))))
    d = U.get('120 明細頁(editor)') or {}
    out.append(dao_need('① 把【顯示次要欄】預設改成不勾 ⇒ 必紅', 'HEAD 樹複本 ie_cell_detail.html chkSecondary 拿掉 checked;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j120, U), [0], made, (d.get('secondary_default') is False, '顯示次要欄預設 %s' % d.get('secondary_default'))))
    out.append(need_base('② 讓【顯示次要欄】按下後理論人數 / 生產目標仍看得見 ⇒ 必紅', 'ie_cell_detail.html toggleSecondaryCols()', base, [1]))
    out.append(need_base('② 判法改用 offsetParent ⇒ position:fixed 元件整批假報 ⇒ 必須被抓到', '量表判法改用 offsetParent', base, [1]))
    _, made, U = ui12('foldall', edit_f((CD, FOLD_SEL, "  document.querySelectorAll('.zone-card').forEach(card => {   // redrun:有資料那一區也收")))
    on = (U.get('120 明細頁(editor)') or {}).get('cards_on') or []
    out.append(dao_need('③ 讓【自動收合空區塊】把有資料那一區也收起來 ⇒ 對照組必紅', 'HEAD 樹複本 ie_cell_detail.html applyEmptyFold() 選取器改成全部 .zone-card;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j120, U), [2], made, (any(c['folded'] for c in on if not c['empty']), str([(c['zone'], c['empty'], c['folded']) for c in on][:4]))))
    _, made, U = ui12('foldnone', edit_f((CD, FOLD_TGL, "    card.classList.toggle('zone-folded', false);   // redrun:0 列那一區也不收")))
    on = (U.get('120 明細頁(editor)') or {}).get('cards_on') or []
    out.append(dao_need('③ 讓它不收 0 列那一區 ⇒ 必紅', 'HEAD 樹複本 ie_cell_detail.html applyEmptyFold() 一律不收;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j120, U), [2], made, (bool(on) and not any(c['folded'] for c in on if c['empty']), str([(c['zone'], c['empty'], c['folded']) for c in on][:4]))))
    return out, '基線 = probe ui(seed 基線那一顆庫 + HEAD 樹複本沙盒站;明細頁 header = std 那一顆 ART 的 header,沙盒庫在裁斷機插 2 列 ie_process 當有資料那一區)。② 基線本身不過 ⇒ 不造破壞(判法第 2 步)'


SEGS = {1: (seg111, True), 2: (seg112, True), 3: (seg113, False), 4: (seg114, True), 5: (seg115, False),
        6: (seg116, False), 7: (seg117, True), 8: (seg118, True), 9: (seg119, True), 10: (seg120, True)}

if __name__ == '__main__':
    sys.exit(R.main(12, SEGS, sys.argv[1:]))
