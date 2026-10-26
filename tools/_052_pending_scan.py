# -*- coding: utf-8 -*-
"""往來 052:唯讀掃 5_產出\\待中樞裁_20261017起.md —— 每一筆主筆 | N |:有沒有 N-裁 列、段·項欄、全文有沒有「要 Jim 裁」字樣。用法:python tools\\_052_pending_scan.py"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
F = r'D:\smartpn-datacenter\DC\5_產出\待中樞裁_20261017起.md'
text = open(F, encoding='utf-8').read()
main, ruled = {}, {}
for i, ln in enumerate(text.split('\n'), 1):
    m = re.match(r'^\| (\d+)(-裁)? \|', ln)
    if not m:
        continue
    n = int(m.group(1))
    if m.group(2):
        ruled.setdefault(n, []).append(i)
    else:
        main.setdefault(n, []).append((i, ln))
JIM = re.compile(r'要\s*Jim\s*裁')
for n in sorted(main):
    for i, ln in main[n]:
        cells = ln.split(' | ')
        seg = cells[1][:60] if len(cells) > 1 else ''
        print('%3d L%-4d 裁列=%-8s 段項=%s ‖ 要Jim裁=%d 處 ‖ 長 %d' % (n, i, ruled.get(n, '-'), seg, len(JIM.findall(ln)), len(ln)))
print('主筆 %d、有裁列 %d' % (len(main), len(ruled)))
