# -*- coding: utf-8 -*-
"""往來 052 第一項:
  ① 裁定表每一筆(83 / 82 / 43 / 42 / 48 / 81 / 73 / 78 / 79 / 84 / 77 / 74 / 76 / 71 / 70)在待中樞裁清單 append 一列 `| N-裁 |`,
     裁定與理由兩格逐字取自 052 工單那張表(不重寫)。
  ② 原文逐字有「要 Jim 裁」的主筆(052 逐字「逐筆以原文『要 Jim 裁』字樣為準」),整列逐字搬進 Jim待裁總表_20261019_v4.md 新節〈J 項原文〉,
     封面加 J 段一筆一行;待中樞裁那一列改寫成一行「已裁(往來 052)· 已轉 Jim 待裁總表〈Jn〉」。
  ③ 核對:搬走的每一列在 Jim 總表逐字找得到;兩檔改前全文備份在 5_產出\\052_裁定十筆\\。
用法:python tools\\_052_pending_apply.py [--dry]"""
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
PEND = os.path.join(DC, '5_產出', '待中樞裁_20261017起.md')
JIM = os.path.join(DC, '5_產出', 'Jim待裁總表_20261019_v4.md')
ORDER = os.path.join(DC, '2_指令', '00_中樞與執行端往來', '052_中樞_裁掉待中樞裁十筆_門鈴死因與preflight解鎖_20261026.md')
OUT = os.path.join(DC, '5_產出', '052_裁定十筆')
ORDER_REL = r'`2_指令\00_中樞與執行端往來\052_中樞_裁掉待中樞裁十筆_門鈴死因與preflight解鎖_20261026.md` 第一項〈裁定〉'
DRY = '--dry' in sys.argv
JIM_RE = re.compile(r'要\s*Jim\s*裁')

# ① 052 裁定表
order = open(ORDER, encoding='utf-8').read()
sec = order.split('### 裁定', 1)[1].split('### 其餘的筆', 1)[0]
rulings = []
for ln in sec.split('\n'):
    m = re.match(r'^\| \*\*([\d /]+)\*\* \| (.*) \| (.*) \|$', ln)
    if m:
        nums = [int(x) for x in re.findall(r'\d+', m.group(1))]
        rulings.append((nums, m.group(2), m.group(3)))
ruled_nums = [n for ns, _, _ in rulings for n in ns]
assert sorted(ruled_nums) == sorted([83, 82, 43, 42, 48, 81, 73, 78, 79, 84, 77, 74, 76, 71, 70]), ruled_nums

text = open(PEND, encoding='utf-8').read()
lines = text.split('\n')
main = {}
existing_ruled = set()
for i, ln in enumerate(lines):
    m = re.match(r'^\| (\d+)(-裁)? \|', ln)
    if m:
        (existing_ruled.add(int(m.group(1))) if m.group(2) else main.setdefault(int(m.group(1)), []).append(i))
for n in ruled_nums:
    assert n in main and n not in existing_ruled, '第 %d 筆:主筆不在或已有裁列' % n

# ② 要 Jim 裁的主筆(不含本則裁掉的、不含已有裁列的)
to_jim = [n for n in sorted(main) if n not in existing_ruled and n not in ruled_nums
          and any(JIM_RE.search(lines[i]) for i in main[n])]
for n in to_jim:
    assert len(main[n]) == 1, '第 %d 筆主筆不只一列' % n

jtext = open(JIM, encoding='utf-8').read()
assert '| **J · ' not in jtext and '### J 項原文' not in jtext, 'Jim 總表已有 J 段(不重複搬)'
cover = ['| **J · 待中樞裁清單轉來(往來 052 第一項)%d 筆** | | | |' % len(to_jim)]
body = ['', '### J 項原文(逐字,從 `5_產出\\待中樞裁_20261017起.md` 整列搬來;往來 052 第一項「其餘的筆:全部轉給 Jim」)', '',
        '> 搬法:原文逐字有「要 Jim 裁」的筆整列搬來,一個字不改(052 逐字「逐筆以原文『要 Jim 裁』字樣為準」)。',
        '> 最右一格「執行端目前怎麼做」是執行端當時的現況,**不是建議答案**(本頁不寫建議答案)。原列的表頭:',
        '', '| # | 段 · 項 | 問題 | 依據 | 執行端目前怎麼做 |', '|---|---|---|---|---|']
moved = {}
for k, n in enumerate(to_jim, 1):
    row = lines[main[n][0]]
    cnt = len(JIM_RE.findall(row))
    cover.append('| J%d | 待中樞裁第 %d 筆原文裡標「要 Jim 裁」的 %d 處,各要怎麼定? | 第 %d 筆裡標要 Jim 裁的那幾處 | 本頁〈J 項原文〉第 %d 筆;原處 `5_產出\\待中樞裁_20261017起.md` |'
                 % (k, n, cnt, n, n))
    body.append(row)
    moved[n] = ('J%d' % k, row)
    lines[main[n][0]] = ('| %d | 已裁(往來 052)· 已轉 Jim 待裁總表〈J%d〉 | 原列逐字搬到 `5_產出\\Jim待裁總表_20261019_v4.md`〈J 項原文〉第 %d 筆 | %s「其餘的筆」 | — |'
                         % (n, k, n, ORDER_REL.replace('〈裁定〉', '')))

# 裁列 append(接在檔尾最後一列表格之後)
add = []
for ns, verdict, why in rulings:
    for n in ns:
        add.append('| %d-裁 | 中樞裁定 2026-10-26(往來 052 第一項) | %s | %s;理由(052 逐字):%s | 照 052 執行,結果 `5_產出\\052_裁定十筆\\052第一項_結果_20261026.md` |'
                   % (n, verdict, ORDER_REL, why))
last = max(i for i, ln in enumerate(lines) if ln.startswith('| '))
lines = lines[:last + 1] + add + lines[last + 1:]
new_pend = '\n'.join(lines)

# Jim 總表:封面 J 段接在 I 段那一列之後;原文節接在「### 備註」之前
jl = jtext.split('\n')
ii = [i for i, ln in enumerate(jl) if ln.startswith('| I |')]
assert len(ii) == 1
jl = jl[:ii[0] + 1] + cover + jl[ii[0] + 1:]
bi = [i for i, ln in enumerate(jl) if ln.strip() == '### 備註']
assert len(bi) == 1
jl = jl[:bi[0]] + body + [''] + jl[bi[0]:]
cnt_line = [i for i, ln in enumerate(jl) if ln.startswith('**封面 48 項,對應 188 條。**')]
assert len(cnt_line) == 1
jl[cnt_line[0]] = ('**封面 %d 項,對應 188 條 + J 段 %d 筆(條數見各筆原文)。**(2026-10-26 往來 052 第一項加 J 段 %d 筆;原寫「封面 48 項,對應 188 條。」)'
                   % (48 + len(to_jim), len(to_jim), len(to_jim)))
new_jim = '\n'.join(jl)

ok = all(row in new_jim for _, row in moved.values())
ok_keep = all(ln in new_pend for i, ln in enumerate(text.split('\n')) if not any(i == main[n][0] for n in to_jim))
print('裁列 append %d 列:%s' % (len(add), ', '.join('%d-裁' % n for n in ruled_nums)))
print('轉 Jim %d 筆:%s' % (len(to_jim), ', '.join('%d→%s' % (n, moved[n][0]) for n in to_jim)))
print('核對:搬走的列在 Jim 總表逐字找得到 = %s;其餘原列在待中樞裁清單逐字都在 = %s' % (ok, ok_keep))
if DRY or not (ok and ok_keep):
    sys.exit(0 if ok and ok_keep else 1)
shutil.copyfile(PEND, os.path.join(OUT, '待中樞裁_改前.md'))
shutil.copyfile(JIM, os.path.join(OUT, 'Jim待裁總表_v4_改前.md'))
open(PEND, 'w', encoding='utf-8', newline='').write(new_pend)
open(JIM, 'w', encoding='utf-8', newline='').write(new_jim)
print('已寫:%s(%d → %d b)、%s(%d → %d b)' % (PEND, len(text.encode()), len(new_pend.encode()), JIM, len(jtext.encode()), len(new_jim.encode())))
