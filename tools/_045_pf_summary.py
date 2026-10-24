# -*- coding: utf-8 -*-
r"""往來 045:把 preflight 全項那一行拆成每一項過 / 不過(照括號深度切 /,括號裡的 / 不切)。只讀。"""
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
t = open(sys.argv[1], encoding='utf-8', errors='replace').read()
line = [l for l in t.splitlines() if l.startswith('preflight 1~')][-1]
body = line.split(':', 1)[1]
parts, depth, cur = [], 0, ''
for ch in body:
    if ch in '([(【':
        depth += 1
    elif ch in ')])】':
        depth -= 1
    if ch == '/' and depth == 0:
        parts.append(cur)
        cur = ''
    else:
        cur += ch
parts.append(cur)
bad = [i + 1 for i, p in enumerate(parts) if p.startswith('不過')]
print('共 %d 項;不過:%s' % (len(parts), bad))
for i, p in enumerate(parts, 1):
    print('%2d %s' % (i, p[:260]))
