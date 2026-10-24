# -*- coding: utf-8 -*-
r"""往來 046:`00_現在狀態.md` 的「往來 046 進度」那一段(本輪自己的段)設成給定文字。
沒有就插在「往來 045 進度」那一行後面;有就只換那一行。用法:python tools\_046_status.py <文字檔>"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\00_現在狀態.md'
body = io.open(sys.argv[1], encoding='utf-8').read().strip().replace('\n', ' ')
line = '**往來 046 進度**' + body + '\n'
a = io.open(P, encoding='utf-8', newline='').read().splitlines(True)
mine = [i for i, x in enumerate(a) if x.startswith('**往來 046 進度**')]
if len(mine) > 1:
    print('[X] 046 段有 %d 行' % len(mine))
    sys.exit(2)
if mine:
    a[mine[0]] = line
    where = mine[0]
else:
    prev = [i for i, x in enumerate(a) if x.startswith('**往來 045 進度**')]
    if len(prev) != 1:
        print('[X] 找不到唯一的 045 段')
        sys.exit(2)
    where = prev[0] + 1
    a.insert(where, '\n' + line if not a[prev[0]].strip() == '' else line)
io.open(P, 'w', encoding='utf-8', newline='').write(''.join(a))
print('第 %d 行:' % (where + 1), line[:120])
