# -*- coding: utf-8 -*-
"""檢查點帳 append 第 7 批那一筆(先驗上一筆編號 = 238,不重複寫)。用法:python tools\\_redrun_b07_ckpt.py"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
s = io.open(P, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'^\| (\d+) \| 2026-', s, re.M)]
assert nums and nums[-1] == 238, '上一筆不是 238:%s' % nums[-3:]
assert '第 7 批(第 61~70 條' not in s, '已寫過'
nl = '\r\n' if '\r\n' in s else '\n'
row = ('| 239 | 2026-10-26 18:44 | 跑 · M1 紅向 第 7 批(第 61~70 條;10 條:有效翻紅 2、跑不了 8;61 道:有效翻紅 42、不翻紅 0、跑不了 19;'
       '依據 031 第四項過閘,053 已讀閘不過) | `5_產出/031_往來/跑M1紅向/第07批_結果_20261026.md` | '
       'Drive 按檔名查(18:44):只查到 10-24 別夾的同名舊檔 第07批_結果_20261025.md / 第07批_結果.jsonl,本批 第07批_結果_20261026.md 還沒出現 ⇒ 同步中,本機兩件齊先記,同步後補 id |')
if not s.endswith(nl):
    s += nl
io.open(P, 'w', encoding='utf-8', newline='').write(s + row + nl)
print('已 append 第 239 筆')
