# -*- coding: utf-8 -*-
r"""★J① · 先【看清楚】規格書上那些「備註」長在哪裡(★唯讀,★一格都不改)。"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
XLSX = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'

wb = openpyxl.load_workbook(XLSX, data_only=False)
tot = 0
for ws in wb.worksheets:
    hits = []
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and '備註' in c.value:
                hits.append(c)
    if not hits:
        continue
    print('=== %s(%d 格)' % (ws.title, len(hits)))
    for c in hits:
        ctx = [ws.cell(c.row, i).value for i in range(max(1, c.column - 3), c.column + 3)]
        print('  %-5s %-14r  ←鄰格 %s'
              % (c.coordinate, c.value[:40],
                 [str(v)[:14] if v is not None else '' for v in ctx]))
    tot += len(hits)
print('★總命中 %d 格' % tot)
