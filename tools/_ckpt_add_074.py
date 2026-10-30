# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(往來 074 第一項;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_074.py <Drive 上的大小 b>
"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('往來 074 第一項 先查退路(包 A2):判「有但不完整」—— 安裝中途失敗自動還原(第 3、4、5b 步);裝完才發現壞只還原庫與 flask_backend,'
        '舊套被清掉回不來(_cleanup_old.py 無入口)、新排程 Atlas 每日備份 / 開機自啟不撤、手動還原要打備份檔名、入口指回包資料夾;'
        '依 074 停在第一項,sim129 實測與第二項一鍵包沒做;共享資料夾只讀、沒碰 129、沒改產品碼')
row = '| %d | %s | %s | `5_產出/074_往來/074第一項_先查退路_20261030.md` | `152jU-R1VaqJReRoFg2F4EI97YDzEUtII`(按檔名查,大小 %s b、與本機相同) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item, sys.argv[1])
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)
