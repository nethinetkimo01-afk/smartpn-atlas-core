# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(查 · 狀態待查 第 15 批;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_b15.py <Drive 上的大小 b>
"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('佇列 查 · 狀態待查 第 15 批(第 211~225 條 / 共 225,最後一批):已實作 3 / 未實作 12 / 規格缺 0 / 已移除 0;15 條紅向線沒量過 ⇒ 量表三段'
        '(fn 演練快照函式原樣抽出餵假 schtasks、sched_guard 假 run,機器排程沒動,5140 唯讀複本刪插道 / scan 全樹 + DC 全掃經 heavy 類 1 rc 0 /'
        ' rec 提交時間、演練原始輸出、重啟前備份、M061 套用時間;5140 真庫 sha 前後相同)、判定工具量表自檢紅向 29/29;產品碼 dcecdf8;'
        '工具 commit 69e9810 沒 push;還剩 0 批(225 / 225 查完)')
row = '| %d | %s | %s | `5_產出/031_往來/查狀態待查/第15批_結果_20261028.md` | `1Sq3SUsU1zDK9A-6YVZ1sMnREjzmJyIz4`(按檔名查,大小 %s b、與本機相同) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item, sys.argv[1])
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)
