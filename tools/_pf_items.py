# -*- coding: utf-8 -*-
"""把一份輸出檔裡的「preflight 1~N:…」那一行拆成逐項過 / 不過(只看最上層的 /,括號內不拆)。用法:python tools\\_pf_items.py <檔>"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
t = open(sys.argv[1], encoding='utf-8').read()
m = re.search(r'preflight 1~(\d+):(.*)', t)
s = m.group(2).strip()
out, d, cur = [], 0, ''
for ch in s:
    if ch == '(':
        d += 1
    elif ch == ')':
        d -= 1
    if ch == '/' and d == 0:
        out.append(cur)
        cur = ''
    else:
        cur += ch
out.append(cur)
ok = [i + 1 for i, x in enumerate(out) if x.startswith('過')]
bad = [i + 1 for i, x in enumerate(out) if not x.startswith('過')]
print('共 %d 項(標頭寫 1~%s);過 %s;不過 %s' % (len(out), m.group(1), '、'.join(map(str, ok)), '、'.join(map(str, bad))))
