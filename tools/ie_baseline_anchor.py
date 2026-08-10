# -*- coding: utf-8 -*-
"""D-2 步驟③：選定那一份的**段合計與 SUM.C2B / SUM_Stock 實得值**（人算好的那些格）。

用途：中樞反推公式鏈的**錨點**。∴ 只抽「真檔上已經算好的數字」，一個都不重算。
★數值原樣輸出（Jim 原文：所有數值一格不改）。文字標籤走與基準同一支代號化。
★列的位置**用標籤定位**，不寫死列號 —— 寫死的列號換一份檔就對到別的東西，
  而且對錯了看不出來（拿到的還是數字）。
"""
import csv
import os
import re
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import ie_baseline_extract as B   # noqa: E402  複用代號化與來源路徑

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '00_HANDOFF', 'IE_對帳基準_彙總錨點.csv')
PICK = 4                    # 步驟①之二選定的那一份（可驗欄對 102、道 358）

SECT_C2B = ['cutting', 'stitching', 'assembly', 'stf']
SECT_STOCK = ['打粗', '水洗', '照射', '貼底']


def txt(v):
    return re.sub(r'\s+', ' ', str(v)).strip() if v is not None else ''


def find_row(rows, needle, col_max=20):
    for r, row in enumerate(rows, 1):
        for v in row[:col_max]:
            if needle.lower() in txt(v).lower():
                return r, row
    return None, None


def nums(row):
    """該列的數值格（保序），附欄索引。"""
    return [(i, v) for i, v in enumerate(row) if isinstance(v, (int, float))]


def main():
    fn = sorted(os.listdir(B.C.SRC))[PICK - 1]
    wb = openpyxl.load_workbook(os.path.join(B.C.SRC, fn), data_only=True, read_only=True)
    mask = B.Masker()
    out = []

    for sheet, sects in (('SUM.C2B', SECT_C2B), ('SUM_Stock', SECT_STOCK)):
        ws = wb[sheet]
        rows = [list(r) for r in ws.iter_rows(min_row=1, max_row=40, max_col=20,
                                              values_only=True)]
        hr, _ = find_row(rows, 'Target Output')
        if hr is None:
            print('★%s 找不到 Target Output 表頭列 —— 不猜，跳過並指名' % sheet)
            continue
        # 表頭之下第一列「有 ≥4 個數值」的就是各段的 人數/PPH 那一列
        data_r = next((r for r in range(hr + 1, len(rows) + 1)
                       if len(nums(rows[r - 1])) >= 4), None)
        sec_r, sec_row = find_row(rows, 'Tổng thời gian')
        if data_r:
            vals = nums(rows[data_r - 1])
            # 每段兩個數值（人數、PPH）；最後一個是 Total PPH
            for k, sect in enumerate(sects):
                if 2 * k + 1 < len(vals):
                    out.append([sheet, '各段', sect, '實際人數', vals[2 * k][1]])
                    out.append([sheet, '各段', sect, 'PPH(雙/人/H)', vals[2 * k + 1][1]])
            if len(vals) > 2 * len(sects):
                out.append([sheet, '各段', '合計', 'Total PPH', vals[2 * len(sects)][1]])
            out.append([sheet, '各段', '—', '目標產能(原文)',
                        mask(txt(next((v for v in rows[data_r - 1]
                                       if isinstance(v, str) and '双' in txt(v)), '')))])
        if sec_r:
            for k, (i, v) in enumerate(nums(sec_row)):
                label = sects[k] if k < len(sects) else '合計'
                out.append([sheet, '段合計', label, '段 IE 秒(Tổng thời gian)', v])
        # 部門對照表（MP / E-PPH / MP / PPH / Diff / Eff）
        dep_r, _ = find_row(rows, 'E-PPH')
        if dep_r:
            for r in range(dep_r + 1, min(dep_r + 10, len(rows) + 1)):
                row = rows[r - 1]
                name = next((txt(v) for v in row[:5]
                             if isinstance(v, str) and re.search(r'[A-Za-z]{3}', txt(v))), '')
                ns = nums(row)
                if not name or len(ns) < 2:
                    continue
                keys = ['MP', 'E-PPH', '實際MP', '實際PPH', 'Diff(E-PPH−PPH)', 'Eff']
                for k, (i, v) in enumerate(ns[:len(keys)]):
                    out.append([sheet, '部門對照', mask(name), keys[k], v])
        # Labor count / MP 註記
        lc_r, lc_row = find_row(rows, 'Labor count')
        if lc_row:
            for v in lc_row:
                s = txt(v)
                if s and ('Labor count' in s or 'MP:' in s):
                    out.append([sheet, '註記', '—', mask(s.split(':')[0].strip()),
                                mask(s.split(':', 1)[1].strip())])
    # ── 公式原文 ＋ 自檢（★中樞反推公式鏈真正要的東西）────────────────────────
    #   `data_only=True` 拿到的是 Excel **上次存檔時算好的快取值**。
    #   快取值與「公式套在同一批快取運算元上」不一定相等 —— 不等就代表這份檔
    #   **改過某一格但沒重算**。不查出來就會把一個對不起來的數字當成錨點去反推。
    wf = openpyxl.load_workbook(os.path.join(B.C.SRC, fn), data_only=False)
    wv = openpyxl.load_workbook(os.path.join(B.C.SRC, fn), data_only=True)
    ref = re.compile(r"(?<![!\w])([A-Z]{1,2}\d{1,4})(?![\w(])")
    for sheet, tot in (('SUM.C2B', 'O17'), ('SUM_Stock', 'O19')):
        fml = wf[sheet][tot].value
        cached = wv[sheet][tot].value
        out.append([sheet, '公式原文', tot, '合計公式', str(fml)])
        if isinstance(fml, str) and fml.startswith('='):
            parts = ref.findall(fml)
            vals, ok = [], True
            for a in parts:
                v = wv[sheet][a].value
                out.append([sheet, '公式原文', tot, '運算元 %s 快取值' % a, v])
                if isinstance(v, (int, float)):
                    vals.append(v)
                else:
                    ok = False
            if ok and isinstance(cached, (int, float)) and vals:
                recomputed = sum(vals)
                out.append([sheet, '自檢', tot, '公式重算(用同批快取運算元)', recomputed])
                out.append([sheet, '自檢', tot, '該格快取值', cached])
                diff = cached - recomputed
                out.append([sheet, '自檢', tot, '差(快取−重算)', diff])
                out.append([sheet, '自檢', tot, '判定',
                            '一致' if abs(diff) < 1e-6 else
                            '★不一致：這份檔改過某格但沒重算，錨點以「該格快取值」為準前請先確認'])
    wf.close()
    wv.close()
    wb.close()

    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['來源分頁', '區塊', '項目', '欄目', '值'])
        w.writerows(out)
    print('✅ 產出 %s（%d 列）' % (os.path.basename(OUT), len(out)))
    for row in out:
        print('   %-10s %-8s %-14s %-24s %s' % tuple(str(x)[:24] for x in row))


if __name__ == '__main__':
    main()
