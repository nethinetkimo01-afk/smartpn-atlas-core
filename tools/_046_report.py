# -*- coding: utf-8 -*-
r"""往來 046:組回報 = 第一行(preflight 全項 + dc_snapshot + order_gate)+ 本文草稿。新檔,已存在就不寫。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = r'D:\smartpn-datacenter\DC\2_指令\00_中樞與執行端往來\046_執行端_回報_20261024.md'
BODY = r'D:\smartpn-datacenter\DC\9_待刪\046_report_body.md'
if os.path.exists(OUT):
    print('[X] 回報已存在,不覆寫')
    sys.exit(2)
first = ('preflight 1~21(2026-10-24 22:12~22:23 跑,經 heavy 類 1 `preflight_046b`;`--order` 046):不過 —— '
         '第 2、3、5、9、12、13、16、18、21 項不過;其餘 12 項過(第 12 項:00_現在狀態.md 沒寫到第 201 筆子項名 ⇒ 當場補上、'
         '`--items 12` 重跑過)'
         ' ‖ dc_snapshot:本輪沒跑全量(類 1 重活),第 9 項照實不過(主檔變大:`00_任務順序.md` 9,419→14,872、`00_現在狀態.md` 18,990→76,990)'
         ' ‖ order_gate:046 第一項 exit 1、第二項 exit 0、第三項 exit 0、**第四項 exit 1**、第五項 exit 0(第一、四項缺判準乾跑表 ⇒ 沒執行)\n')
body = io.open(BODY, encoding='utf-8').read()
tail = '''
## 九 · preflight 不過那幾項(實得,逐字節錄)

| 項 | 實得 |
|---|---|
| 2 | 索引 2026-10-20 之後還有 13 個規格檔改過 |
| 3 | 根目錄多 2 檔(`00_六個月總表.md`、`00_未完事項.md`);現行層髒標記 6 個(共享資料夾的「作廢_…」) |
| 5 | `00_任務順序.md` 10 處、`00_現在狀態.md` 349 處日期戳 / commit 號;`3_過程\\心跳帳.md` 控制字元 1 個(L495 0x07) |
| 9 | 主檔變大(同第一行) |
| 12 | 第一次跑:`00_現在狀態.md` 沒寫到第 201 筆子項名 ⇒ 補進 046 段,`--items 12` 重跑過 |
| 13 | 046 工單本身 L38「查 · 已實作退回」、L165「中樞做事方法」引用沒附行號或 sha256(中樞的工單) |
| 16 | 今天還沒跑 `tools\\gate_selfcheck.py` |
| 18 | 生效後 heredoc 41 次(第一筆例子是 10-24 04:25Z 別的 session);本輪那條被 hook 擋下、沒執行的指令(第六節第 2 點)有沒有算在 41 次裡,沒逐筆核 |
| 21 | 受管檔案 50 檔、68 處 ‖ 更新包副本 960 檔、1387 處(第三節) |
'''
io.open(OUT, 'w', encoding='utf-8').write(first + body + tail)
print('寫好', OUT, os.path.getsize(OUT))
