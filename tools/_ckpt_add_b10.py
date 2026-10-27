# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(查 · 狀態待查 第 10 批;Drive id 本輪已用 Drive 查詢按檔名查到)。"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('佇列 查 · 狀態待查 第 10 批(第 136~150 條 / 共 225):已實作 0 / 未實作 15 / 規格缺 0 / 已移除 0;15 條紅向線沒量過 ⇒ 量表四段'
        '(pure 查檔 + 5140 唯讀複本 / src = 第 20 批 src289 原樣重跑 / upd 沙盒真瀏覽器按更新鈕六趟 + upd2 400 MB 大包,兩段經 heavy 類 4 rc 0;'
        '沙盒樹沿用第 9 批 tree_4e71533;5140 真庫 sha 各段前後相同)、判定工具量表自檢紅向 13/13;產品碼 dcecdf8;工具 commit add6ae9 沒 push;還剩 5 批')
row = '| %d | %s | %s | `5_產出/031_往來/查狀態待查/第10批_結果_20261027.md` | `11E1SCoLnGFnuU6TqQS-WwPeKjpu_noTZ`(按檔名查,大小 13424 b、修改時間 = 本機) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)
