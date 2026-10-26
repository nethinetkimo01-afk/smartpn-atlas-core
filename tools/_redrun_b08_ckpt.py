# -*- coding: utf-8 -*-
"""第 8 批收尾三處:佇列「跑 · M1 紅向」那一列(70 → 80 / 545、48 → 47)、00_現在狀態 第 35 行尾巴、檢查點帳第 240 筆。
每處先驗原句恰好 1 處 / 上一筆編號 = 239,不重複寫。用法:python tools\\_redrun_b08_ckpt.py"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'


def rw(p, old, new):
    s = io.open(p, encoding='utf-8', newline='').read()
    assert s.count(old) == 1, '%s 原句 %d 處' % (p, s.count(old))
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
    print('改了', p)


rw(DC + r'\00_任務順序.md',
   '| 已跑 70 / 545 條(往來 031 第四項;第 1~7 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 48(每批 10 條) |',
   '| 已跑 80 / 545 條(往來 031 第四項;第 1~8 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 47(每批 10 條) |')
rw(DC + r'\00_現在狀態.md',
   '佇列 跑 · M1 紅向 已跑 70 / 545、還剩 48 批。',
   '「跑 · M1 紅向 第 8 批(第 71~80 條;10 條:有效翻紅 1、不翻紅 1、跑不了 8;49 道:有效翻紅 35、不翻紅 2、跑不了 12;不翻紅那條 = 第 79 條 49-11)」—— 做完 → `5_產出\\031_往來\\跑M1紅向\\第08批_結果_20261026.md`。佇列 跑 · M1 紅向 已跑 80 / 545、還剩 47 批。')
P = DC + r'\3_過程\檢查點帳.md'
s = io.open(P, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'^\| (\d+) \| 2026-', s, re.M)]
assert nums and nums[-1] == 239, '上一筆不是 239:%s' % nums[-3:]
assert '第 8 批(第 71~80 條' not in s, '已寫過'
nl = '\r\n' if '\r\n' in s else '\n'
row = ('| 240 | 2026-10-26 19:45 | 跑 · M1 紅向 第 8 批(第 71~80 條;10 條:有效翻紅 1、不翻紅 1、跑不了 8;49 道:有效翻紅 35、不翻紅 2、跑不了 12;'
       '依據 031 第四項過閘;第 1、10 段各重跑一次,原因照實在結果檔第三節) | `5_產出/031_往來/跑M1紅向/第08批_結果_20261026.md` | '
       'Drive 按檔名查:待同步,本機兩件齊先記,同步後補 id |')
if not s.endswith(nl):
    s += nl
io.open(P, 'w', encoding='utf-8', newline='').write(s + row + nl)
print('已 append 第 240 筆')
