# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(往來 079 第四項;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_079d.py <Drive 上的大小 b>
"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('往來 079 第四項 agent 列清單:現有實作 10 處(/api/agent/query 只放 admin、agent_answer 是字串比對不是 AI、'
        '/agent-log 卡片只對 admin 顯示);讀得到的版本只有通過版(list_ie_models 只認 model_ie_stage_approved、_ie_locked_only 擋 agent),'
        '未鎖定版讀不到、IE 版本沒有垃圾桶狀態;AI 接法:沒有(產品碼無對外呼叫、無金鑰欄位);列完停手,沒改碼'
        '(Drive 按檔名查,大小 %s b 與本機相同)' % sys.argv[1])
row = '| %d | %s | %s | `5_產出/079_往來/079第四項_agent列清單_20261030.md` | `1laIrWhY4NaunPYugDIKpUuAwNSm1qqnt` |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)
