# -*- coding: utf-8 -*-
"""Q7 追加（Jim 2026-08-10 裁定）：電腦針車九欄的**多數決**。

輸出 `00_HANDOFF/IE_電腦針車九欄_多數決.csv`：
    欄位名 | 出現份數(N/6) | 哪幾份有 | 該欄公式原文(若真檔上有)

★**出現份數是數出來的，不是目測**：逐份開檔、逐分頁比對表頭列，命中才計數。
★**不靠 `ie_baseline_extract.COLMAP` 判有無** —— 那張表對不到的欄會被靜默丟掉，
  於是「對映沒寫」會長得跟「真檔沒有」一模一樣（F-032：未查 ≠ 沒有）。
  `夾板數量`／`機器數量` 正是 COLMAP 沒有的兩欄。
★**比對中文表頭列**（`header_row()` 找到的英文列之下那一列）：
  英文列上 `c7=Machine time` 與 `c8=Machine  time(Sec/Prs)` **兩欄同名**，
  用英文比對會把「機器時間」與「總共時間」混成同一欄；
  中文列是 `机器时间`／`總共時間`，不歧義。
★命中的是哪一個字樣**照實印出來**，∴ 判準可被逐條複查，不是「程式說有就有」。

公式原文：**另開一次 `data_only=False`** 讀該欄第一筆資料列的儲存格。
  `data_only=True` 拿到的是快取值，不是公式（拿快取值當公式原文就是造假）。

跑法：
    python tools\\ie_q7_cpu_stitch_9cols.py
"""
import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import openpyxl                                                  # noqa: E402
import ie_baseline_cover as C                                    # noqa: E402

OUT = os.path.join(ROOT, '00_HANDOFF', 'IE_電腦針車九欄_多數決.csv')
ZONE = ('stitching', '電腦針車')

# 九欄（Jim 指名的順序）→ 中文表頭上的字樣（簡繁都列；命中哪一個會印出來）。
#   ★字樣清單是**從六份真檔的表頭列實際倒出來的**，不是憑欄名想像的。
NINE = [
    ('雙/每次',   ['雙/1次', '双/1次', '雙/每次', '双/每次']),
    ('換線芯時間', ['換線芯時間', '换线芯时间', '換線芯時间']),
    ('手工時間',   ['手工时间', '手工時間']),
    ('換夾板',     ['换夹板', '換夾板']),
    ('機器時間',   ['机器时间', '機器時間']),
    ('總共時間',   ['總共時間', '总共时间']),
    ('機器效率',   ['機器效率', '机器效率']),
    ('夾板數量',   ['夹板数量', '夾板數量', '夹板數量']),
    ('機器數量',   ['机器數量', '機器數量', '机器数量', '機器数量']),
]


def norm(s):
    """去掉換行與所有空白，全形括號轉半形 —— 表頭裡的換行是排版，不是內容。"""
    return re.sub(r'\s+', '', str(s)).replace('（', '(').replace('）', ')')


def scan_file(path):
    """回 {欄位名: (分頁名, 欄索引0基, 命中字樣, 中文表頭原文)}；沒有該分頁 → (None, {})。"""
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    sheets = [sn for sn in wb.sheetnames if C.zone_of(sn)[0] == ZONE]
    found, first_data = {}, {}
    for sn in sheets:
        ws = wb[sn]
        hrow, cols, lang = C.header_row(ws)
        if hrow is None:
            continue
        # 中文表頭列 ＝ 英文表頭列的下一列（實得：越文列在上、英文列、中文列）
        zh_row = hrow + 1
        rows = list(ws.iter_rows(min_row=zh_row, max_row=zh_row, values_only=True))
        if not rows:
            continue
        zh = rows[0]
        for name, variants in NINE:
            if name in found:
                continue
            for ci, v in enumerate(zh):
                if v is None:
                    continue
                nv = norm(v)
                for pat in variants:
                    if norm(pat) in nv:
                        found[name] = (sn, ci, pat, str(v).replace('\n', '⏎'))
                        first_data[name] = zh_row + 1
                        break
                if name in found:
                    break
    wb.close()
    return (sheets or None), found, first_data


def formulas_and_values(path, found, first_data):
    """一次開檔取齊九欄的**公式原文**與**第一筆資料列的值**。

    ★每欄各開一次 `load_workbook(data_only=False)` 會慢到不可用（實測：單份 3~4MB，
      9 欄 × 兩種讀法 ＝ 十幾次全量解析）。∴ 每份**只開兩次**（公式一次、值一次）。
    """
    # ★不可只看「第一筆資料列」：該列可能是手工工序，機器欄本來就空
    #   （實得：檔6 第一列 `Tách liệu` 的 c3~c9 全空 → 九欄會全部印成 None，
    #   而那會讓「這一欄在檔6 有」看起來像「檔6 沒有值」）。
    #   ∴ 往下掃到**第一個有值的列**；公式同理掃到**第一個真的是公式的儲存格**。
    SCAN = 80
    out = {}
    wbf = openpyxl.load_workbook(path, data_only=False)
    wbv = openpyxl.load_workbook(path, data_only=True)
    try:
        for name, (sn, ci, pat, raw) in found.items():
            r0 = first_data[name]
            wsf, wsv = wbf[sn], wbv[sn]
            val, val_row, fml, fml_row = None, None, '', None
            for r in range(r0, r0 + SCAN):
                v = wsv.cell(row=r, column=ci + 1).value
                if val is None and v is not None and str(v).strip() != '':
                    val, val_row = v, r
                f = wsf.cell(row=r, column=ci + 1).value
                if not fml and isinstance(f, str) and f.startswith('='):
                    fml, fml_row = f, r
                if val is not None and fml:
                    break
            out[name] = (fml, val, fml_row, val_row)
    finally:
        wbf.close()
        wbv.close()
    return out


def main():
    files = sorted(os.listdir(C.SRC))
    per_file, sheets_of = {}, {}
    for i, fn in enumerate(files, 1):
        sheets, found, fd = scan_file(os.path.join(C.SRC, fn))
        sheets_of[i] = sheets
        per_file[i] = (found, fd, fn)
        print('檔%d：電腦針車分頁 %s｜九欄命中 %d' % (
            i, ('無（全部 %d 個分頁都不是）' % len(openpyxl.load_workbook(
                os.path.join(C.SRC, fn), read_only=True).sheetnames))
            if not sheets else '、'.join('「%s」' % s for s in sheets), len(found)))
        for name, _ in NINE:
            if name in found:
                sn, ci, pat, raw = found[name]
                print('    %-6s ← 第%2d欄 命中字樣「%s」 表頭原文「%s」' % (name, ci + 1, pat, raw))

    # 每份只開兩次檔，一次取齊公式與值
    fv = {}
    for i in sorted(per_file):
        found, fd, fn = per_file[i]
        if found:
            fv[i] = formulas_and_values(os.path.join(C.SRC, fn), found, fd)

    rows = []
    print('\n── 多數決（出現份數是數出來的）──────────────────────────')
    for name, _ in NINE:
        who = [i for i in per_file if name in per_file[i][0]]
        formula = ''
        for i in who:
            found, fd, fn = per_file[i]
            rec = fv.get(i, {}).get(name)
            if rec and rec[0]:
                formula = '檔%d %s!第%d列: %s' % (i, found[name][0], rec[2], rec[0])
                break
        n = len(who)
        disp = '、'.join('檔%d' % i for i in who) or '（無）'
        # ★處置只照 Jim 的裁定分三檔，本檔不自行判斷 2~5/6 該不該補。
        rule = ('6/6→補齊(含公式)' if n == 6 else
                '1/6→不補，字典標【已廢棄，但不刪】' if n == 1 else
                '0/6→六份都沒有' if n == 0 else
                '2~5/6→★不自行判定，列入待裁交 Jim')
        rows.append([name, '%d/6' % n, disp, formula, rule])
        print('  %-6s %s  %-18s %s' % (name, '%d/6' % n, disp, rule))

    with io.open(OUT, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['欄位名', '出現份數(N/6)', '哪幾份有', '該欄公式原文(若真檔上有)', '處置(Jim 裁定)'])
        w.writerows(rows)
    print('\n✅ 產出 %s（%d 列）' % (OUT, len(rows)))

    print('\n── 待裁清單：2~5/6 的欄，附各份的值（第一筆資料列）──────────')
    for name, cnt, who, formula, rule in rows:
        if not rule.startswith('2~5'):
            continue
        print('  【%s】%s：%s' % (name, cnt, who))
        for i in sorted(per_file):
            if name not in per_file[i][0]:
                print('      檔%d：（該欄不存在）' % i if sheets_of[i]
                      else '      檔%d：（整個電腦針車分頁不存在）' % i)
                continue
            rec = fv.get(i, {}).get(name)
            print('      檔%d：%s（第%s列，往下掃到第一個有值的列）%s'
                  % (i, rec[1], rec[3],
                     '｜公式 %s' % rec[0] if rec and rec[0] else '｜該欄無公式（真檔存的是值）'))


if __name__ == '__main__':
    main()
