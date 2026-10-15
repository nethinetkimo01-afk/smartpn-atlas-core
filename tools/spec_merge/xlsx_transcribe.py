# -*- coding: utf-8 -*-
"""xlsx 逐頁逐格逐字稿(唯讀,不改原檔;不改寫、不濃縮、不解釋)。
用法:python xlsx_transcribe.py <來源.xlsx> <輸出.md>
每頁:頁名 / 合併格範圍 / 逐列逐欄「格 | 內容(公式照公式原文)| 格式」。
格式只記與預設不同的:填色、字型粗體/斜體/顏色、數字格式、水平/垂直對齊、換行。輸出檔已存在就停手。"""
import hashlib
import os
import sys
import time

import openpyxl

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def color(c):
    if c is None:
        return None
    if c.type == 'rgb' and c.rgb and c.rgb not in ('00000000',):
        return 'rgb ' + str(c.rgb)
    if c.type == 'theme':
        return 'theme %s%s' % (c.theme, (' tint %.2f' % c.tint) if c.tint else '')
    if c.type == 'indexed' and c.indexed not in (64,):
        return 'indexed %s' % c.indexed
    return None


def fmt(c):
    f = []
    if c.fill is not None and c.fill.fill_type:
        col = color(c.fill.fgColor)
        f.append('填色 %s%s' % (c.fill.fill_type, (' ' + col) if col else ''))
    if c.font is not None:
        if c.font.b:
            f.append('粗體')
        if c.font.i:
            f.append('斜體')
        fc = color(c.font.color)
        if fc and fc != 'theme 1':
            f.append('字色 ' + fc)
    if c.number_format and c.number_format != 'General':
        f.append('數字格式 ' + c.number_format)
    if c.alignment is not None:
        if c.alignment.horizontal:
            f.append('水平 ' + c.alignment.horizontal)
        if c.alignment.vertical:
            f.append('垂直 ' + c.alignment.vertical)
        if c.alignment.wrap_text:
            f.append('換行')
    return ';'.join(f)


def esc(s):
    return s.replace('|', '\\|').replace('\r', '').replace('\n', ' ⏎ ')


def main():
    src, outp = sys.argv[1:3]
    if os.path.exists(outp):
        raise SystemExit('★%s 已存在 —— 不得原地覆寫,停手。' % outp)
    h0 = hashlib.sha256(open(src, 'rb').read()).hexdigest()
    wb = openpyxl.load_workbook(src, data_only=False)
    o = ['# %s · 逐頁逐格逐字稿(%s)' % (os.path.basename(src), time.strftime('%Y-%m-%d %H:%M')), '',
         '> 唯讀抄錄,原檔未改(sha256 %s)。內容逐字;公式欄照公式原文;換行以 ⏎ 表示;表格內的 `|` 以 `\\|` 表示。' % h0,
         '> 格式欄只記與預設不同的項目(填色 / 粗體 / 斜體 / 字色 / 數字格式 / 對齊 / 換行)。工具 `tools/spec_merge/xlsx_transcribe.py`。', '']
    stat = []
    for ws in wb.worksheets:
        n = nrow = nf = 0
        rows = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value in (None, ''):
                    continue
                v = str(c.value)
                is_f = isinstance(c.value, str) and v.startswith('=')
                nf += is_f
                rows.setdefault(c.row, []).append((c.coordinate, v, is_f, fmt(c)))
                n += 1
        merged = sorted((str(r) for r in ws.merged_cells.ranges), key=lambda s: (len(s), s))
        o += ['## 頁:%s' % ws.title, '',
              '- 範圍:%s(max_row %d、max_column %d);非空格 %d;其中公式 %d;有內容的列 %d' % (ws.dimensions, ws.max_row, ws.max_column, n, nf, len(rows)),
              '- 合併格(%d):%s' % (len(merged), '、'.join(merged) if merged else '(無)'), '']
        for r in sorted(rows):
            o.append('### 第 %d 列' % r)
            o.append('')
            o.append('| 格 | 內容 | 公式? | 格式 |')
            o.append('|---|---|---|---|')
            for (coord, v, is_f, f) in rows[r]:
                o.append('| %s | %s | %s | %s |' % (coord, esc(v), '公式' if is_f else '', esc(f)))
            o.append('')
        stat.append((ws.title, len(rows), n, nf, len(merged)))
    h1 = hashlib.sha256(open(src, 'rb').read()).hexdigest()
    o += ['## 總計', '', '| 頁 | 有內容的列 | 非空格 | 公式格 | 合併格 |', '|---|---|---|---|---|']
    o += ['| %s | %d | %d | %d | %d |' % s for s in stat]
    o += ['', '- 共 %d 頁、%d 列、%d 格;抄錄前後原檔 sha256 相同 = %s' % (len(stat), sum(s[1] for s in stat), sum(s[2] for s in stat), h0 == h1), '']
    open(outp, 'x', encoding='utf-8', newline='\n').write('\n'.join(o))
    print('OUT', outp, os.path.getsize(outp))
    for s in stat:
        print(s)
    print('原檔未變', h0 == h1)


if __name__ == '__main__':
    main()
