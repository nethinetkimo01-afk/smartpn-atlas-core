# -*- coding: utf-8 -*-
"""第 25 批收尾:佇列「跑 · M1 紅向」那一列、00_現在狀態 第 35 行那一句、檢查點帳第 257 筆。每一處先斷言舊字面恰 1 處,不重複寫。"""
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
q = rep1(q, '| **跑 · M1 紅向** | 已跑 240 / 545 條(往來 031 第四項;第 1~24 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 31(每批 10 條) |',
         '| **跑 · M1 紅向** | 已跑 250 / 545 條(往來 031 第四項;第 1~25 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 30(每批 10 條) |', '任務順序')
wr(Q, q)

# ② 00_現在狀態
S = DC + r'\00_現在狀態.md'
s = rd(S)
s = rep1(s, '—— 做完 → `5_產出\\031_往來\\跑M1紅向\\第24批_結果_20261027.md`。佇列 跑 · M1 紅向 已跑 240 / 545、還剩 31 批。',
         '—— 做完 → `5_產出\\031_往來\\跑M1紅向\\第24批_結果_20261027.md`。「跑 · M1 紅向 第 25 批(第 241~250 條;10 條:有效翻紅 0、不翻紅 1、跑不了 9;97 道:47 / 1 / 49)」'
         '—— 做完 → `5_產出\\031_往來\\跑M1紅向\\第25批_結果_20261027.md`;階段回報第 201~250 條 → `階段回報_第201至250條_20261027.md`。佇列 跑 · M1 紅向 已跑 250 / 545、還剩 30 批。', '現在狀態')
wr(S, s)

# ③ 檢查點帳
P = DC + r'\3_過程\檢查點帳.md'
c = rd(P)
nums = [int(m) for m in re.findall(r'(?m)^\| (\d+) \|', c)]
assert nums and nums[-1] == 256, nums[-3:]
now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
row = ('| 257 | %s | 跑 · M1 紅向 第 25 批(第 241~250 條;10 條:有效翻紅 0、不翻紅 1(§第二十五部)、跑不了 9;97 道:有效翻紅 47、不翻紅 1、跑不了 49;'
       '依據 031 第四項 order_gate exit 0(動手前跑;第一次標題片段「M1」exit 2 沒動手);241~243 / 245~247 借 acc_032_recheck_b10 seg07 / 08 / 09 / 11 / 12 / 13、249 借 b11 seg01;244 / 248 / 250 驗收方式欄逐字自寫 j244 / j248 / j250;'
       '第 2、8 段第一趟是我造破壞 / 自寫量表寫錯,改完 --redo;開工時一次全樹 grep 沒經 heavy.py,當場停掉;階段回報第 201~250 條同輪寫;5140 station.db 開場 = 收尾 f07dd7e3384179f2) '
       '| `5_產出/031_往來/跑M1紅向/第25批_結果_20261027.md`、`5_產出/031_往來/跑M1紅向/階段回報_第201至250條_20261027.md` | Drive 按檔名查:待同步,本機兩件齊先記,同步後補 id |\n' % now)
if not c.endswith('\n'):
    c += '\n'
wr(P, c + row)
print('三處寫好;檢查點帳第 257 筆', now)
