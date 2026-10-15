# -*- coding: utf-8 -*-
"""兩份 xlsx 逐頁逐格 diff(唯讀,不改任何一份;不判哪份是原版)。
用法:python xlsx_diff.py <A.xlsx> <B.xlsx> <輸出.md> [A 標籤] [B 標籤]
比的是儲存格原文(公式照公式字串,data_only=False)與合併格範圍;輸出檔已存在就停手(不得原地覆寫)。"""
import hashlib
import os
import sys
import time

import openpyxl

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def load(p):
    wb = openpyxl.load_workbook(p, data_only=False)       # 非 read_only:才拿得到合併格
    out = {}
    for ws in wb.worksheets:
        cells = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value not in (None, ''):
                    cells[c.coordinate] = str(c.value)
        out[ws.title] = (cells, sorted(str(r) for r in ws.merged_cells.ranges), [ws.title for ws in wb.worksheets])
    return out, [ws.title for ws in wb.worksheets]


def esc(s):
    return s.replace('|', '\\|').replace('\r', '').replace('\n', ' ⏎ ')


def main():
    a, b, outp = sys.argv[1:4]
    la = sys.argv[4] if len(sys.argv) > 4 else 'A'
    lb = sys.argv[5] if len(sys.argv) > 5 else 'B'
    if os.path.exists(outp):
        raise SystemExit('★%s 已存在 —— 不得原地覆寫,停手。' % outp)
    A, oa = load(a)
    B, ob = load(b)
    o = ['# 兩份 xlsx 逐頁逐格 diff(%s)' % time.strftime('%Y-%m-%d %H:%M'), '',
         '> 唯讀比對,不判哪份是原版。比儲存格原文(公式照公式字串)與合併格範圍。工具 `tools/spec_merge/xlsx_diff.py`。', '',
         '- **%s**:`%s`(sha256 %s)' % (la, a, hashlib.sha256(open(a, 'rb').read()).hexdigest()[:16]),
         '- **%s**:`%s`(sha256 %s)' % (lb, b, hashlib.sha256(open(b, 'rb').read()).hexdigest()[:16]), '',
         '## 分頁', '', '- %s 分頁順序:%s' % (la, ' / '.join(oa)), '- %s 分頁順序:%s' % (lb, ' / '.join(ob)),
         '- 只在 %s:%s' % (la, '、'.join(t for t in oa if t not in B) or '(無)'),
         '- 只在 %s:%s' % (lb, '、'.join(t for t in ob if t not in A) or '(無)'), '']
    tot = 0
    summary = []
    for t in [x for x in oa if x in B] + [x for x in ob if x not in A] + [x for x in oa if x not in B]:
        ca, ma, _ = A.get(t, ({}, [], None))
        cb, mb, _ = B.get(t, ({}, [], None))
        keys = sorted(set(ca) | set(cb), key=lambda k: (int(''.join(ch for ch in k if ch.isdigit())), len(k), k))
        diff = [(k, ca.get(k), cb.get(k)) for k in keys if ca.get(k) != cb.get(k)]
        mdiff_a = [m for m in ma if m not in mb]
        mdiff_b = [m for m in mb if m not in ma]
        summary.append((t, len(ca), len(cb), len(diff), len(mdiff_a) + len(mdiff_b)))
        tot += len(diff)
        if not diff and not mdiff_a and not mdiff_b:
            continue
        o += ['## 分頁「%s」:不同 %d 格%s' % (t, len(diff), (';合併格不同 %d 處' % (len(mdiff_a) + len(mdiff_b))) if (mdiff_a or mdiff_b) else ''), '']
        if diff:
            o += ['| 格 | %s | %s |' % (la, lb), '|---|---|---|']
            for k, va, vb in diff:
                o.append('| %s | %s | %s |' % (k, esc(va) if va is not None else '(空)', esc(vb) if vb is not None else '(空)'))
            o.append('')
        if mdiff_a or mdiff_b:
            o.append('- 合併格只在 %s:%s' % (la, '、'.join(mdiff_a) or '(無)'))
            o.append('- 合併格只在 %s:%s' % (lb, '、'.join(mdiff_b) or '(無)'))
            o.append('')
    o[o.index('## 分頁') - 1:o.index('## 分頁') - 1] = []
    o += ['## 總表', '', '| 分頁 | %s 非空格 | %s 非空格 | 不同格 | 合併格不同 |' % (la, lb), '|---|---|---|---|---|']
    o += ['| %s | %d | %d | %d | %d |' % s for s in summary]
    o += ['', '不同格合計:**%d**' % tot, '']
    open(outp, 'x', encoding='utf-8', newline='\n').write('\n'.join(o))
    print('OUT', outp, '不同格', tot)
    for s in summary:
        print(s)


if __name__ == '__main__':
    main()
