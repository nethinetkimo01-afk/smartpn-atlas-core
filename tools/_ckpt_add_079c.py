# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(往來 079 第三項;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_079c.py <Drive 上的大小 b>
"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('往來 079 第三項 刪 MP 只列清單:畫面入口 6 處、存 MP 路由 7 支、讀者 10 處(編制表 C/S/A 直接吃 Model 手填三格)、'
        '規格 1,404 行 / 48 份、匯出 59 行(規格那一半查不完)、測試 21 支;「實際 MP」規格 0 行 ⇒ 寫 02_OUT;'
        'sim129 存值 model 96 列 0 列有值、model_mp 0、ob_epph 0,129 未量;080 第二項被擋不生效,照判也是停手;沒改碼、沒刪資料'
        '(Drive 按檔名查,大小 %s b 與本機相同)' % sys.argv[1])
row = '| %d | %s | %s | `5_產出/079_往來/079第三項_刪MP列清單_20261030.md` | `1wiFWGWD_3gGdeiOx2WnTTxIqX_D2DNz1` |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)
