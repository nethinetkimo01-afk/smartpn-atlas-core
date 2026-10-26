# -*- coding: utf-8 -*-
"""第 9 批收尾三處:佇列「跑 · M1 紅向」那一列(80 → 90 / 545、47 → 46)、00_現在狀態 第 35 行尾巴、檢查點帳第 241 筆。
每處先驗原句恰好 1 處 / 上一筆編號 = 240,不重複寫。用法:python tools\\_redrun_b09_ckpt.py"""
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
   '| 已跑 80 / 545 條(往來 031 第四項;第 1~8 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 47(每批 10 條) |',
   '| 已跑 90 / 545 條(往來 031 第四項;第 1~9 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 46(每批 10 條) |')
rw(DC + r'\00_現在狀態.md',
   '佇列 跑 · M1 紅向 已跑 80 / 545、還剩 47 批。',
   '「跑 · M1 紅向 第 9 批(第 81~90 條;10 條:有效翻紅 3、不翻紅 2、跑不了 5;53 道:有效翻紅 41、不翻紅 2、跑不了 10;不翻紅 = 第 83 條 51-1 ②、第 89 條 中樞裁示 條 1 ②)」—— 做完 → `5_產出\\031_往來\\跑M1紅向\\第09批_結果_20261026.md`。佇列 跑 · M1 紅向 已跑 90 / 545、還剩 46 批。')
P = DC + r'\3_過程\檢查點帳.md'
s = io.open(P, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'^\| (\d+) \| 2026-', s, re.M)]
assert nums and nums[-1] == 240, '上一筆不是 240:%s' % nums[-3:]
assert '第 9 批(第 81~90 條' not in s, '已寫過'
nl = '\r\n' if '\r\n' in s else '\n'
row = ('| 241 | 2026-10-26 22:20 | 跑 · M1 紅向 第 9 批(第 81~90 條;10 條:有效翻紅 3、不翻紅 2、跑不了 5;53 道:有效翻紅 41、不翻紅 2、跑不了 10;'
       '依據 031 第四項過閘;第 1、2、4、6、7、10 段各重跑一次,原因照實在結果檔第三節) | `5_產出/031_往來/跑M1紅向/第09批_結果_20261026.md` | '
       'Drive 按檔名查:待同步,本機兩件齊先記,同步後補 id |')
if not s.endswith(nl):
    s += nl
io.open(P, 'w', encoding='utf-8', newline='').write(s + row + nl)
print('已 append 第 241 筆')
