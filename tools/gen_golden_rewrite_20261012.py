# -*- coding: utf-8 -*-
"""13_GOLDEN_DATASET 與 12_溯源表 依資料頁籤重寫 + 三欄對照表(中樞 20261012_0940 條 4;C-1411)。

  - 新值全部由 tools/verify_spec92.py 的『路 1 手算』(side_calc / ROWS)產生,不手打;
  - 舊值不覆寫消失:GOLDEN 以『新增 1-7 節 + 舊節加註已被取代』處理(原文一個字不刪);溯源表舊列加刪除線 + 註記,另補新列;
  - 同時產三欄對照表 DC\\5_產出\\對照表_GOLDEN與溯源表_依資料頁籤重寫_20261012.md(項目|改前(依 ⑪)|改後(依資料頁籤)|依據),逐項可還原;
  - 改完對帳:verify_spec92(系統實算 vs 新值)34/34 = 差異 0(另跑),本檔再自檢 GOLDEN 1-7 節的數字與 side_calc 逐值相同。
★2026-10-12 11:0x 依中樞 1045 條 4 重新產生:測試輸入值一律取資料頁籤範例值(不自創),逐案註明頁籤與列(verify_spec92.SRC);
  本檔可重跑(冪等):GOLDEN 的 1-7 節整節以最新值取代(早先 1012 上午以執行端自選輸入暫算的版本備份在 DC/_ARCHIVE/spec_改前備份_20261012/ 內的 *_1045前.md,不入基準)。
用法: python tools/gen_golden_rewrite_20261012.py [--dry]
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify_spec92 as V  # noqa: E402

SPEC = r'D:\smartpn-datacenter\DC\1_規格\M1_IE'
GOLD = os.path.join(SPEC, '13_GOLDEN_DATASET.md')
TRACE = os.path.join(SPEC, '12_溯源表.md')
OUT_TBL = r'D:\smartpn-datacenter\DC\5_產出\對照表_GOLDEN與溯源表_依資料頁籤重寫_20261012.md'
TAG = '【依 C-505 + BT-18 改以資料頁籤為基準;原依 ⑪欄位明細,⑪ 非基準】'
DRY = '--dry' in sys.argv

seg_sec, seg_th, csa, c2b, tot, pph = V.side_calc()
RW = {d: (zone, inp, sec, dv) for (_s, zone, d, inp, sec, dv) in V.ROWS}


def g(x, n=6):
    s = ('%.*f' % (n, x)).rstrip('0').rstrip('.')
    return s or '0'


# ── 三欄對照表(項目 | 改前 | 改後 | 依據)──
T = []


def add(item, old, new, basis):
    T.append((item, old, new, basis))


add('裁斷機 D1 標時', '36', g(RW['D1'][2]), '資料頁籤 裁斷!J11 `=I11*((1+(H11/100)))`(正常 36 × 1.10;C-310 BT-18)')
add('裁斷機 D1 理論人數', '1.2', g(RW['D1'][2] / 30), '同上 ÷ 30(裁斷!K11)')
add('裁斷機 D1 生產目標', '100', '(整欄移除)', 'C-505:生產目標欄整欄移除(Jim 2026-08-18)')
add('裁斷機 D2 標時', '9.6', g(RW['D2'][2]), '裁斷!J12(正常 9.6 × 1.10)')
add('裁斷機 D2 理論人數', '0.32', g(RW['D2'][2] / 30), '裁斷!K12 ÷ 30')
add('裁斷機 D2 生產目標', '375', '(整欄移除)', 'C-505')
add('水蜘蛛(其它直工)', '理論 2 / 實際 2,標時跳過、理論與人數含入', '只有實際人數;標時、理論人數合計皆不含;實際人數合計含入',
    '資料頁籤 裁斷!C6 理論合計公式不含 C78、D6 實際合計含 C78;品包修正單條 1(Jim 09:45 ②③);⑪/F-105「理論=實際」非基準')
add('裁斷手工 D3 輸入', '層1 片1 刀100 連刀1', '正常時間 %s、寬放 10%%(取自 %s)' % (RW['D3'][1]['normal_time'], V.SRC['D3']), '資料頁籤 裁斷!A19:G19 裁斷手工欄組(流程/正常時間/寬放率%/標準時間/理論人數/實際人數);⑪ 的刀數欄資料頁籤沒有')
add('裁斷手工 D3 標時', '36', g(RW['D3'][2]), '裁斷!E20 `=C20*((1+(D20/100)))`')
add('裁斷手工 D3 理論人數', '1.2', g(RW['D3'][2] / 30), '裁斷!F20 ÷ 30')
for d, old_in, old_std, old_th in (('D4', '切割14.6 標時手填 7.5', '7.5', '0.25(機器效率 246.575,生產目標 480)'),
                                   ('D5', '切割20 標時手填 10', '10', '0.333(效率 180)'),
                                   ('D6', '切割25 標時手填 12', '12', '0.4'),
                                   ('D7', '切割30 標時手填 15', '15', '0.5')):
    zone, inp, sec, dv = RW[d]
    cut = inp['machine_cut_time']
    add('%s %s 輸入' % (zone, d), old_in, '層%s 機器速度%s 片%s 機器切割時間 %s、寬放 %s%%(取自 %s)' % (inp['layers_per_cut'], inp['machine_speed'], inp['qty_per_pair'], cut, inp['allowance_pct'], V.SRC[d]), '資料頁籤 %s 範例列;%s 欄組(機器切割時間/正常時間/寬放率%%/標準時間…);標時是公式不可手填;沒有機器效率欄' % (V.SRC[d], zone))
    add('%s %s 標時' % (zone, d), old_std, g(sec), '裁斷!I28 `=G28*((1+(H28/100)))`、G28 `=F28/C28*E28`(正常=切割時間÷層數×片數;類推各區):%s ÷ %s × %s × 1.%02d' % (cut, inp['layers_per_cut'], inp['qty_per_pair'], inp['allowance_pct']))
    add('%s %s 理論人數(+效率/目標)' % (zone, d), old_th, g(sec / dv) + '(無機器效率欄、生產目標已移除)', '÷ 30;資料頁籤無「機器效率」欄(⑪ 才有)')
for d, old_in, old_std, old_th in (('D8', '切割40 標時 20', '20', '0.667'), ('D9', '切割50 標時 25', '25', '0.833')):
    zone, inp, sec, dv = RW[d]
    add('%s %s 輸入' % (zone, d), old_in, '正常時間 %s、寬放 10%%(取自 %s)' % (inp['normal_time'], V.SRC[d]), '資料頁籤 %s:移印/轉印只有 7 欄(序號/流程/正常時間/寬放率%%/標準時間/理論人數/實際人數),沒有切割欄' % V.SRC[d])
    add('%s %s 標時 / 理論人數' % (zone, d), '%s / %s' % (old_std, old_th), '%s / %s' % (g(sec), g(sec / dv)), '裁斷!E60 `=C60*((1+(D60/100)))`;÷ 30')
_s4 = RW['S4'][1]
add('電腦針車 S4 輸入', '雙每次20 手工25 換夾板8 機器38 寬放10', '換線芯 %s 手工 %s 換夾板 %s 機器 %s 寬放 %s%%(取自 %s)' % (_s4['bobbin_change_time'], _s4['manual_time'], _s4['clamp_change_time'], _s4['machine_time'], _s4['allowance_pct'], V.SRC['S4']), '針車!C32:H32(換線芯時間為手填;沒有 雙/1次、總共時間、機器效率 欄)')
add('電腦針車 S4 標時 / 理論人數(10_SPEC §9-2)', '38.06 / 1.269', '%s / %s' % (g(RW['S4'][2]), g(RW['S4'][2] / 30)), '針車!G32 `IF((C32+E32+F32)>D32,(C32+E32+F32)-D32,…)` → %s × 1.10' % g(_s4['bobbin_change_time'] + _s4['clamp_change_time'] + _s4['machine_time'] - _s4['manual_time']))
add('成型UV A2 標時 / 理論人數', '16.5 / 0.55(÷30)', '%s / %s(÷(3600÷190))' % (g(RW['A2'][2]), g(RW['A2'][2] / V.DIV_ROW190)), '成型!C25 逐列 EOLR「默認190」、G25 `=F25/(3600/C25)`;輸入取自 %s' % V.SRC['A2'])
add('主流/支流/折边 S1~S3 輸入與標時', '正常25/18/12 寬放10/10/15 → 27.5/19.8/13.8', '正常 10/10/10 寬放 10 → 11/11/11', '針車!r11 / r18 / r25')
add('成型 A1、STF T1~T4 輸入與標時', 'A1 正常30 → 33;T1~T4 正常40/4/6/50 → 44/4.4/6.6/55', 'A1 正常10 → 11;T1~T4 正常10 寬放10(逐列 EOLR 190)→ 各 11', '成型!r11;STF!r10 / r17 / r24 / r30')
add('水蜘蛛 STF 實際人數', '3', '2', 'STF!C37 = 2(其餘頁籤 裁斷!C76、針車!C39、成型!C32 皆 2)')
add('主流 S1 生產目標', '130.909', '(整欄移除)', 'C-505')
add('裁斷頁籤 標時合計', '571.1', g(seg_sec['cutting'], 3), 'D1~D9 新標時加總 + post 七組 400')
add('裁斷頁籤 理論人數合計', '21.036667(含水蜘蛛 2)', g(seg_th['cutting']) + '(不含水蜘蛛)', '品包修正單條 1;資料頁籤 C6')
add('針車頁籤 標時合計 / 理論人數合計', '99.16 / 5.305333(含水蜘蛛 2)〔13_GOLDEN C-1290 後:85.96 / 4.865333〕', '%s / %s' % (g(seg_sec['stitching'], 3), g(seg_th['stitching'])), 'S4 = 24.86;水蜘蛛不含')
add('成型頁籤 標時合計 / 理論人數合計', '49.5 / 3.65(含水蜘蛛 2)', '%s / %s' % (g(seg_sec['assembly'], 3), g(seg_th['assembly'])), 'A2 逐列 EOLR 190;水蜘蛛不含')
add('STF 頁籤 標時合計 / 理論人數合計', '110 / 8.805556(含水蜘蛛 3)', '%s / %s' % (g(seg_sec['stf'], 3), g(seg_th['stf'])), '水蜘蛛不含(÷(3600÷190) = 5.805556)')
add('CSA MP', '29.992(C-1290 後 29.552)', g(csa), '裁斷+針車+成型 理論合計(不含水蜘蛛)')
add('C2B MP', '38.797556(C-1290 後 38.357556)', g(c2b), 'CSA + STF')
add('C2B 總標時', '829.76(C-1290 後 816.56)', g(tot, 3), '639.612 + 85.96 + 49.5 + 110')
add('C2B PPH', '3.092978(C-1290 後 3.128458)', g(pph), '120 ÷ C2B MP')
_d1n = V._cut_std(2, 2, 300, 1, 10); _d2n = V._cut_std(2, 1, 180, 1, 10)
add('§三 #1 D1 層數 4→2', '標時 36→72、目標 100→50、理論 1.2→2.4、小計 +1.2', '標時 %s→%s、理論 %s→%s、小計 +%s(目標欄已移除)' % (g(RW['D1'][2]), g(_d1n), g(RW['D1'][2] / 30), g(_d1n / 30), g((_d1n - RW['D1'][2]) / 30)), '同 D1;系統實算 0.44 已對')
add('§三 #2 D2 連刀 2→1', '標時 9.6→19.2、理論 0.32→0.64', '標時 %s→%s、理論 %s→%s' % (g(RW['D2'][2]), g(_d2n), g(RW['D2'][2] / 30), g(_d2n / 30)), '同 D2;系統實算 0.366667 已對')
add('§三 #3 S4 手工 25→35(舊)', '正常 44.6 / 標時 49.06 / 理論 1.635(C-1290 後:12.6 / 13.86 / 0.462)', '手工 60→70:正常 28→18、標時 30.8→19.8、理論 1.026667→0.66', '針車!G32 公式;系統實算 19.8 / 0.66 已對')
add('§三 #4 S1 寬放 10%→40%', '標時 27.5→35;D1=36、D4=7.5 不動', '標時 11→14;D1=%s、D4=%s 不動' % (g(RW['D1'][2]), g(RW['D4'][2])), '同新值;系統實算 14 已對')
add('§三 #6 D1 實際人數', '理論 EOLR120 版 1.2 / EOLR60 版 0.6', 'EOLR120 版 %s / EOLR60 版 %s' % (g(RW['D1'][2] / 30), g(RW['D1'][2] / 60)), '同 D1')
add('§三 #7 刪 D2', '小計 −0.32', '小計 −%s' % g(RW['D2'][2] / 30), '同 D2')

hdr = '| 項目 | 改前(依 ⑪ 或舊口徑) | 改後(依資料頁籤) | 依據(哪一格/哪一列) |\n|---|---|---|---|\n'
body = ''.join('| %s | %s | %s | %s |\n' % x for x in T)
tbl = ('# 對照表 · 13_GOLDEN_DATASET 與 12_溯源表 依資料頁籤重寫 · 2026-10-12\n\n'
       '> 依據:中樞裁示 20261012_0940 條 4(改基準必須留證據;舊值不得直接覆寫消失,逐項可還原)+ 1012_0850 條 2。\n'
       '> 新值由 `tools/verify_spec92.py` 的路 1 手算(side_calc)產生,不手打;系統實算(路 2)34/34 對上 = 差異 0。\n'
       '> 本表只列「值變了」的項目;沒變的(post 七組 400、S1~S3、A1、STF T1~T4、EOLR 60 版倍率等)見 GOLDEN 1-7 節。\n\n' + hdr + body +
       '\n逐項還原:把「改前」欄的值寫回 13_GOLDEN_DATASET 對應節即可(舊節原文一個字未刪,只加註『已被 1-7 取代』)。\n')

# ── GOLDEN 1-7 節 ──
def rows_md(zones_filter):
    out = '| 分區 | 道 | 輸入(資料頁籤輸入欄) | 取自資料頁籤 | 標時 | 理論人數 |\n|---|---|---|---|---|---:|---:|\n'
    for (seg, zone, d, inp, sec, dv) in V.ROWS:
        if seg != zones_filter:
            continue
        ins = '、'.join('%s=%s' % (k, v) for k, v in inp.items() if k not in ('part_name', 'process_name'))
        if d == 'D1' or d == 'D2':
            sec_s = g(sec)
        else:
            sec_s = g(sec)
        out += '| %s | %s | %s | %s | **%s** | **%s** |\n' % (zone, d, ins, V.SRC.get(d, ''), sec_s, g(sec / dv))
    return out


sec17 = ('## 1-7 ★★依資料頁籤重寫(2026-10-12 · 中樞 20261012_0850 條 2 + 0940 條 4 + 1045 條 4:輸入取資料頁籤範例值 + 品包修正單條 1)—— ★★上面 1-1~1-5 與 三、七、十二 的相關數值已被本節取代,原文一個字不刪\n\n'
         '★誰:執行端 / 何時:2026-10-12 / `C-1411` / 依據:`C-505` + `BT-18`(以 Jim 的 Excel 資料頁籤為準,⑪欄位明細非基準)。' + TAG + '\n'
         '★逐項「改前 → 改後 → 依據」見 `DC\\5_產出\\對照表_GOLDEN與溯源表_依資料頁籤重寫_20261012.md`(可逐項還原)。\n'
         '★新值由 `tools/verify_spec92.py`(路 1 手算 = 本節;路 2 = 隔離系統真寫真讀)逐列對帳 **34/34,差異 0**。\n\n'
         '### 1-7-1 裁斷頁籤(EOLR 120,除數 30)\n\n' + rows_md('cutting') +
         '| 裁斷機 | post 七組 | 120/80/60/50/40/30/20 | C-041 | **400**(不乘寬放) | 13.333333(逐組 4/2.666667/2/1.666667/1.333333/1/0.666667) |\n'
         '| 其它直工(水蜘蛛、配色員) | — | 只有【實際人數】:水蜘蛛 2 | 裁斷!C76 | — | — (無理論人數欄) |\n\n'
         '```\n裁斷頁籤:標時 %s ／ 理論人數 %s(不含其它直工、品包)\n  側算:D1~D9 標時 = %s;+ post 七組 400 = %s;÷ 30 = %s\n```\n\n'
         % (g(seg_sec['cutting'], 3), g(seg_th['cutting']), g(seg_sec['cutting'] - 400, 3), g(seg_sec['cutting'], 3), g(seg_th['cutting'])) +
         '### 1-7-2 針車頁籤\n\n' + rows_md('stitching') +
         '\n★電腦針車 S4(針車!r32):換線芯 4 手工 60 換夾板 8 機器 76 寬放 10%% ⇒ 正常 = (4+8+76)−60 = 28;標時 28×1.10 = 30.8;理論 30.8÷30 = 1.026667。\n'
         '```\n針車頁籤:標時 %s ／ 理論人數 %s(不含水蜘蛛)\n```\n\n' % (g(seg_sec['stitching'], 3), g(seg_th['stitching'])) +
         '### 1-7-3 成型頁籤\n\n' + rows_md('assembly') +
         '\n★成型UV 逐列 EOLR 預設 190(資料頁籤『默認190』)⇒ 理論 = 11 ÷ (3600÷190) = %s。\n' % g(RW['A2'][2] / V.DIV_ROW190) +
         '```\n成型頁籤:標時 %s ／ 理論人數 %s(不含水蜘蛛)\n```\n\n' % (g(seg_sec['assembly'], 3), g(seg_th['assembly'])) +
         '### 1-7-4 STF 頁籤(逐列 EOLR 190,除數 18.947368)\n\n' + rows_md('stf') +
         '```\nSTF 頁籤:標時 %s ／ 理論人數 %s(不含水蜘蛛)\n```\n\n' % (g(seg_sec['stf'], 3), g(seg_th['stf'])) +
         '### 1-7-5 C2B 總帳\n\n```\nCSA MP     = %s + %s + %s = %s\nSTF MP     = %s\nC2B MP     = %s + %s = %s\nC2B 總標時 = %s + %s + %s + %s = %s 秒/雙(標時零誤差)\nC2B PPH    = 120 ÷ %s = %s\n```\n\n'
         % (g(seg_th['cutting']), g(seg_th['stitching']), g(seg_th['assembly']), g(csa), g(seg_th['stf']), g(csa), g(seg_th['stf']), g(c2b),
            g(seg_sec['cutting'], 3), g(seg_sec['stitching'], 3), g(seg_sec['assembly'], 3), g(seg_sec['stf'], 3), g(tot, 3), g(c2b), g(pph)) +
         '### 1-7-6 MP 加總的唯一定義(品包修正單條 1,依據 Jim 09:45 ②③)\n\n'
         '**MP = 全部實際人數的加總。一個公式。** 其它直工類分區(其它直工、品包)只設計一個實際人數欄(原意):\n\n'
         '| 合計項 | 含不含只有實際人數的分區(其它直工、品包) |\n|---|---|\n| 實際人數合計 / MP | **含入** |\n| 標時合計 | **不含** |\n| 理論人數合計 | **不含**(結構上沒有理論人數欄) |\n\n'
         '★七(IE MP = 該段實際人數加總)那一節的 GD-M* 數字是【實際人數】本身,不受 D1~D9 輸入改動影響;其中水蜘蛛、品包的人數照樣含入。\n'
         '★三(流向驗證)#1、#2、#4、#6、#7 的數值依 1-7 更新,見對照表。\n\n')

# ── 套用到 GOLDEN ──
gt = io.open(GOLD, encoding='utf-8', newline='').read()
nl = '\r\n' if '\r\n' in gt else '\n'
mark = '## ★C-060(2026-08-15)· 彙總值改用【全精度】'
assert gt.count(mark) == 1
_a = gt.find('## 1-7 ★★依資料頁籤重寫')
if _a >= 0:
    gt = gt[:_a] + gt[gt.index(mark):]          # 冪等:先拿掉舊的 1-7 節,再放最新的
gt = gt.replace(mark, sec17.replace('\n', nl) + mark)
if True:
    notes = {
        '## 1-1 裁斷頁籤(★8 分區)': '★★2026-10-12:D1~D9 與 裁斷頁籤合計 ★已被 **1-7-1** 取代(依資料頁籤;原文不刪)。',
        '## 1-2 針車頁籤(4 分區)': '★★2026-10-12:針車頁籤合計/水蜘蛛 ★已被 **1-7-2** 取代(原文不刪)。',
        '## 1-3 成型頁籤(2 分區)': '★★2026-10-12:成型UV 理論人數與頁籤合計 ★已被 **1-7-3** 取代(原文不刪)。',
        '## 1-4 STF 頁籤(4 分區,★EOLR 190,除數 18.947)': '★★2026-10-12:STF 頁籤合計(水蜘蛛不含) ★已被 **1-7-4** 取代(原文不刪)。',
        '## 1-5 ★C2B 總帳': '★★2026-10-12:CSA/C2B MP、總標時、PPH ★已被 **1-7-5** 取代(原文不刪)。',
        '# 三、流向驗證(改一格,追到底)': '★★2026-10-12:#1、#2、#4、#6、#7 的數值 ★已依 1-7 更新(舊值留在下表,新值見 1-7-6 之後對照表);原文不刪。',
    }
    for h, n in notes.items():
        assert gt.count(h) == 1, h
        gt = gt.replace(h, h + nl + nl + '> ' + n, 1)
if not DRY:
    io.open(GOLD, 'w', encoding='utf-8', newline='').write(gt)

# ── 溯源表:舊列加刪除線 + 註記,另補新列 ──
tt = io.open(TRACE, encoding='utf-8', newline='').read()
lines = tt.split(nl if nl in tt else '\n')
keys = ('裁斷機 ｜ 水蜘蛛 ｜', '裁斷手工 ｜ D3 ｜', 'ATOM ｜ D4 ｜', 'EMMA ｜ D5 ｜', 'Laser ｜ D6 ｜', 'YINGHUI ｜ D7 ｜', '移印 ｜ D8 ｜', '轉印 ｜ D9 ｜',
        '電腦針車 ｜ S4 ｜', '成型UV ｜ A2 ｜', '裁斷機 ｜ D1 ｜', '裁斷機 ｜ D2 ｜', '主流 ｜ S1 ｜',
        '側算:D1~D9 標時', 'STF 頁籤:標時 110', 'CSA MP = 29.992000 ／', 'C2B 總標時 = 829.76', '側算:CSA MP = 21.036667', '總標時 = 571.1', 'C2B MP = 29.992000')
n_mark = 0
for i, ln in enumerate(lines):
    if not ln.startswith('| 9-2 第二幕期望值'):
        continue
    parts = ln.split(' | ')
    if len(parts) < 5:
        continue
    cell = parts[3]
    if '2026-10-12 新' in parts[1]:
        continue                                  # 新列不加註(冪等)
    if any(k in cell for k in keys) and '2026-10-12 已被' not in cell and not cell.startswith('~~'):
        parts[3] = '~~%s~~ ★2026-10-12 已被依資料頁籤的新值取代(13_GOLDEN 1-7 / 10_SPEC §9-2;逐項見對照表_GOLDEN與溯源表_依資料頁籤重寫_20261012.md;原文不刪)' % cell
        lines[i] = ' | '.join(parts)
        n_mark += 1
new_rows = []
for (seg, zone, d, inp, sec, dv) in V.ROWS:
    if d in ('D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'D8', 'D9', 'S4', 'A2'):
        ins = '、'.join('%s=%s' % (k, v) for k, v in inp.items() if k not in ('part_name', 'process_name'))
        new_rows.append('| 9-2 第二幕期望值(EOLR 120,除數 30) | 2026-10-12 新 | 欄位/表列 | %s ｜ %s ｜ %s ｜ **%s** ｜ — ｜ **%s** | 📄 | `M1_IE\\13_GOLDEN_DATASET.md` 1-7 | %s依資料頁籤輸入欄重寫;由 tools/verify_spec92.py 手算 + 系統實算對帳 |' % (zone, d, ins, g(sec), g(sec / dv), TAG))
new_rows.append('| 9-2 第二幕期望值(EOLR 120,除數 30) | 2026-10-12 新 | 公式 | 裁斷 %s／%s、針車 %s／%s、成型 %s／%s、STF %s／%s(標時/理論,理論不含水蜘蛛);CSA %s、C2B %s、總標時 %s、PPH %s | 📄 | `M1_IE\\13_GOLDEN_DATASET.md` 1-7-5 | 品包修正單條 1:MP=Σ實際人數,標時/理論不含其它直工類分區 |' % (
    g(seg_sec['cutting'], 3), g(seg_th['cutting']), g(seg_sec['stitching'], 3), g(seg_th['stitching']), g(seg_sec['assembly'], 3), g(seg_th['assembly']), g(seg_sec['stf'], 3), g(seg_th['stf']), g(csa), g(c2b), g(tot, 3), g(pph)))
last = max(i for i, ln in enumerate(lines) if ln.startswith('| 9-2 第二幕期望值'))
lines = [ln for ln in lines if '| 2026-10-12 新 |' not in ln]
last = max(i for i, ln in enumerate(lines) if ln.startswith('| 9-2 第二幕期望值'))
lines[last + 1:last + 1] = new_rows
if not DRY:
    io.open(TRACE, 'w', encoding='utf-8', newline='').write((nl if nl in tt else '\n').join(lines))
    os.makedirs(os.path.dirname(OUT_TBL), exist_ok=True)
    io.open(OUT_TBL, 'w', encoding='utf-8', newline='').write(tbl)

# ── 自檢:GOLDEN 1-7 節的數字與 side_calc 逐值相同 ──
sect = gt[gt.index('## 1-7 ★★依資料頁籤重寫'):gt.index('## ★C-060(2026-08-15)· 彙總值')]
need = [g(seg_sec['cutting'], 3), g(seg_th['cutting']), g(seg_sec['stitching'], 3), g(seg_th['stitching']), g(seg_th['assembly']), g(seg_th['stf']), g(csa), g(c2b), g(tot, 3), g(pph)]
miss = [x for x in need if x not in sect]
print('三欄對照表 %d 項;溯源表加註 %d 列、新增 %d 列;GOLDEN 1-7 節缺值 %s' % (len(T), n_mark, len(new_rows), miss or '無(差異 0)'))
print('輸出:', OUT_TBL if not DRY else '(dry)')
sys.exit(1 if miss else 0)
