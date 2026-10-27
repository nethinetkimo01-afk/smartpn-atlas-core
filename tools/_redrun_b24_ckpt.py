# -*- coding: utf-8 -*-
"""第 24 批收尾:佇列「跑 · M1 紅向」那一列、00_現在狀態 第 35 行那一句、檢查點帳第 256 筆。每一處先斷言舊字面恰 1 處,不重複寫。"""
import datetime
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'


def rd(p):
    return io.open(p, encoding='utf-8', newline='').read()


def wr(p, s):
    io.open(p, 'w', encoding='utf-8', newline='').write(s)


def rep1(s, old, new, what):
    n = s.count(old)
    assert n == 1, '%s:舊字面 %d 處' % (what, n)
    return s.replace(old, new)


# ① 佇列那一列
Q = DC + r'\00_任務順序.md'
q = rd(Q)
q = rep1(q, '| **跑 · M1 紅向** | 已跑 230 / 545 條(往來 031 第四項;第 1~23 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 32(每批 10 條) |',
         '| **跑 · M1 紅向** | 已跑 240 / 545 條(往來 031 第四項;第 1~24 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 31(每批 10 條) |', '任務順序')
wr(Q, q)

# ② 00_現在狀態
S = DC + r'\00_現在狀態.md'
s = rd(S)
s = rep1(s, '— 做完 → `5_產出\\031_往來\\跑M1紅向\\第23批_結果_20261027.md`。佇列 跑 · M1 紅向 已跑 230 / 545、還剩 32 批。',
         '— 做完 → `5_產出\\031_往來\\跑M1紅向\\第23批_結果_20261027.md`。「跑 · M1 紅向 第 24 批(第 231~240 條;10 條:有效翻紅 0、不翻紅 0、跑不了 10;85 道:27 / 0 / 58)」'
         '—— 做完 → `5_產出\\031_往來\\跑M1紅向\\第24批_結果_20261027.md`。佇列 跑 · M1 紅向 已跑 240 / 545、還剩 31 批。', '現在狀態')
wr(S, s)

# ③ 檢查點帳
P = DC + r'\3_過程\檢查點帳.md'
c = rd(P)
nums = [int(m) for m in re.findall(r'(?m)^\| (\d+) \|', c)]
assert nums and nums[-1] == 255, nums[-3:]
now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
row = ('| 256 | %s | 跑 · M1 紅向 第 24 批(第 231~240 條;10 條:有效翻紅 0、不翻紅 0、跑不了 10;85 道:有效翻紅 27、不翻紅 0、跑不了 58;'
       '依據 031 第四項 order_gate exit 0(動手前跑);231~235 借 acc_032_recheck_b09 seg07 / 08 / 09 / 14 / 15;236~240 借 acc_032_recheck_b10 seg01~05;'
       '先跑十支量表基線(_redrun_b24_base.py)只對基線過的子項造破壞;233 ②、234 ④ 第一趟不翻紅查實是我造破壞造錯,改完 --redo 重跑翻紅;5140 station.db 開場 = 收尾 f07dd7e3384179f2) '
       '| `5_產出/031_往來/跑M1紅向/第24批_結果_20261027.md` | Drive 按檔名查:待同步,本機兩件齊先記,同步後補 id |\n' % now)
if not c.endswith('\n'):
    c += '\n'
wr(P, c + row)
print('三處寫好;檢查點帳第 256 筆', now)
