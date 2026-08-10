# -*- coding: utf-8 -*-
"""D-2 步驟①：六份真檔的**分區覆蓋度** —— 每份各含哪些 (分頁, 分區) 對、各幾道。

★真資料不進工作區：本檔在 scratchpad，輸出只有「分區名 + 道數」，**不含任何真值**。

判準（機械，不靠人看）
  · 分頁 → 分區：`SHEET2ZONE` 的正規式。**不在表裡的分頁一律列成「未映射」印出來**，
    不靜默丟掉 —— 靜默丟掉會讓覆蓋度看起來比實際高（F-116 的同一個形狀）。
  · 表頭列 ＝ 含英文 `Seq. No`／`Seq.No` 的那一列（六份都有，實得）。
  · 一「道」＝ 表頭之下、`Operations Name`／`部件名稱` 那一欄非空的列。
"""
import os
import re
import sys
from collections import OrderedDict

import openpyxl

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SRC = r'D:\smartpn-secrets\JIM_SOURCE_FILES\IE真檔6份'

# 分頁名 → (段, 分區)。`None` ＝ 彙總頁或已裁定不進系統，**不是漏掉**。
#   出處：F-001（分頁組成）／F-115（分區名以系統寫法為準：贴大底→貼底）／
#         F-119（同分區拆多張分頁 → 合併為一組道）／F-131（同材共裁不進系統）。
SHEET2ZONE = [
    (r'^SUM$|^SUM\.C2B$|^SUM_Stock$|^Chi ti|^%CS$', None),          # 彙總頁
    (r'同材共裁',                       None),                        # F-131：外移單位，不進系統
    (r'^ATOM|自动化',                   ('cutting',   'ATOM')),
    (r'^Cutting',                      ('cutting',   '裁斷機')),
    (r'电脑针车|電腦針車',                ('stitching', '電腦針車')),
    (r'^Sub[ .\-]?Stit?ching',          ('stitching', '支流')),
    (r'^Stit?ching',                    ('stitching', '主流')),
    (r'照射\(成型UV\)|成型UV',           ('assembly',  '成型UV')),
    (r'^Assembly',                      ('assembly',  '成型主區')),
    (r'打粗',                           ('stf',       '打粗')),
    (r'水洗',                           ('stf',       '水洗')),
    (r'^照射',                          ('stf',       '照射')),
    (r'贴大底|貼大底|貼底',               ('stf',       '貼底')),
]
# ★表頭列有**兩種**（實得，不是假設）：
#   · 針車／ATOM／成型／STF：越文列在上、**英文列在下**（`Seq. No`／`Operations Name`）
#   · `Cutting`（裁斷機）：**只有越文列**（`STT`／`Tên phối kiện`），沒有英文列
#     —— 它是 F-001 的橫向欄群表（裁断｜印线/画线｜削皮｜贴补强｜涂边｜热压…），
#        上面還有兩層群組表頭（r7-r9）。
#   ∴ **先找英文列，找不到才退越文列**：英文名才對得上標準格式「來源」欄記的
#     `真檔 <英文名>`，退越文列時要在輸出裡標明（不能讓兩種來源看起來一樣可靠）。
HDR_EN = re.compile(r'^\s*seq\.?\s*no\.?\s*$', re.I)
HDR_VI = re.compile(r'^\s*STT\s*$', re.I)
OPS = re.compile(r'^\s*operations?\s+name\s*$', re.I)
PART = re.compile(r'部件名|Part\s*name|Name of Parts|Tên chi ti|Tên phối ki|Tên thao t', re.I)


def zone_of(sheet):
    for pat, z in SHEET2ZONE:
        if re.search(pat, sheet.strip(), re.I):
            return z, True
    return None, False


def header_row(ws, scan=25, width=60):
    """回 (表頭列號, {欄名: 欄索引}, 語言)；找不到回 (None, {}, None)。

    先掃英文列（`Seq. No`），整張掃完都沒有才退越文列（`STT`）——
    順序不能反：ATOM／針車那些表**兩種列都有**，退越文會拿到對不上標準格式的欄名。
    """
    rows = list(ws.iter_rows(min_row=1, max_row=scan, max_col=width, values_only=True))

    def pick(pat):
        for r, row in enumerate(rows, 1):
            if any(v is not None and pat.match(str(v)) for v in row):
                cols = {}
                for i, v in enumerate(row):
                    if v is not None and str(v).strip():
                        cols.setdefault(re.sub(r'\s+', ' ', str(v)).strip(), i)
                return r, cols
        return None, {}

    r, cols = pick(HDR_EN)
    if r:
        return r, cols, 'en'
    r, cols = pick(HDR_VI)
    return (r, cols, 'vi') if r else (None, {}, None)


def count_ops(ws, hrow, cols):
    """資料列數 ＝ 表頭之下、工序/部件名非空的列。"""
    key = None
    for name, i in cols.items():
        if OPS.match(name) or PART.search(name):
            key = i
            break
    if key is None:
        return None
    n = 0
    for row in ws.iter_rows(min_row=hrow + 1, max_col=key + 1, values_only=True):
        if len(row) > key and row[key] is not None and str(row[key]).strip():
            n += 1
    return n


def main():
    files = sorted(os.listdir(SRC))
    grand = OrderedDict()
    for i, fn in enumerate(files, 1):
        wb = openpyxl.load_workbook(os.path.join(SRC, fn), data_only=True, read_only=True)
        per = OrderedDict()
        langs = {}
        unmapped, noheader = [], []
        for sn in wb.sheetnames:
            z, known = zone_of(sn)
            if not known:
                unmapped.append(sn)
                continue
            if z is None:
                continue
            ws = wb[sn]
            hrow, cols, lang = header_row(ws)
            if hrow is None:
                noheader.append(sn)
                continue
            n = count_ops(ws, hrow, cols)
            if n is None:
                noheader.append(sn + '(無工序名欄)')
                continue
            per[z] = per.get(z, 0) + n          # F-119：同分區多張分頁合併計
            langs.setdefault(z, set()).add(lang)
        print('=' * 74)
        print('檔 %d｜分頁 %d｜**覆蓋分區 %d 個、合計 %d 道**'
              % (i, len(wb.sheetnames), len(per), sum(per.values())))
        for (seg, zone), n in per.items():
            lg = ','.join(sorted(langs.get((seg, zone), ())))
            print('     %-10s %-8s %4d 道   表頭=%s%s'
                  % (seg, zone, n, lg,
                     '  ★越文表頭，欄名對不上標準格式的「真檔<英文名>」' if lg == 'vi' else ''))
        if unmapped:
            print('     ★未映射分頁（不計入覆蓋，指名列出）：%s' % '、'.join(unmapped))
        if noheader:
            print('     ★找不到表頭/工序名欄：%s' % '、'.join(noheader))
        grand[i] = (len(per), sum(per.values()), per)
        wb.close()
    print('=' * 74)
    best = max(grand.items(), key=lambda kv: (kv[1][0], kv[1][1]))
    print('★覆蓋最廣：檔 %d（%d 個分區 / %d 道）' % (best[0], best[1][0], best[1][1]))
    print('  排序（分區數, 道數）：%s'
          % '  '.join('檔%d=(%d,%d)' % (k, v[0], v[1]) for k, v in grand.items()))


if __name__ == '__main__':
    main()
