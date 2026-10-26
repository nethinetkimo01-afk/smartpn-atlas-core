# -*- coding: utf-8 -*-
"""把 preflight 1~N 那一行逐項拆開印(回報第一行用)。用法:python tools\\_pf_split.py <preflight 輸出檔>"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
t = io.open(sys.argv[1], encoding='utf-8', errors='replace').read()
print(t[:120].replace('\n', ' '))
body = re.split(r'preflight 1~\d+:', t, 1)[-1]
items = re.split(r'/(?=過|不過\()', body)
ok = [i for i, x in enumerate(items, 1) if x.startswith('過')]
bad = [i for i, x in enumerate(items, 1) if not x.startswith('過')]
print('共 %d 項;過 %s;不過 %s' % (len(items), ok, bad))
for i, x in enumerate(items, 1):
    print(i, x[:200].replace('\n', ' '))
