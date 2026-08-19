# -*- coding: utf-8 -*-
r"""★J① · ⑪欄位明細 的形狀(★唯讀)。"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
XLSX = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'
wb = openpyxl.load_workbook(XLSX, data_only=False)
ws = wb['⑪欄位明細']
print('dims', ws.dimensions, 'max_col', ws.max_column, 'max_row', ws.max_row)
print('--- 前 6 列')
for r in range(1, 7):
    print(r, [str(ws.cell(r, c).value)[:16] if ws.cell(r, c).value is not None else ''
              for c in range(1, ws.max_column + 1)])
print('--- H 欄有值的格數:',
      sum(1 for r in range(1, ws.max_row + 1) if ws.cell(r, 8).value not in (None, '')))
for r in range(1, ws.max_row + 1):
    v = ws.cell(r, 8).value
    if v not in (None, '') and r > 4:
        print('  H%d = %r' % (r, str(v)[:60]))
print('--- 備註 那幾列整列')
for r in (163, 164, 165, 175, 176, 177):
    print(r, [str(ws.cell(r, c).value)[:18] if ws.cell(r, c).value is not None else ''
              for c in range(1, ws.max_column + 1)])
print('--- 針車主流 那一段的列(D 欄欄名 + C 欄欄序)')
for r in range(152, 178):
    print(r, [str(ws.cell(r, c).value)[:18] if ws.cell(r, c).value is not None else ''
              for c in range(1, 7)])
