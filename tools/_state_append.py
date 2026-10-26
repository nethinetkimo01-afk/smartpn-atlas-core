# -*- coding: utf-8 -*-
"""00_現在狀態.md:在以「**<段名>**」開頭的那一行(恰好 1 行)尾巴接一句。用法:python tools\\_state_append.py <段名> <內容檔(utf-8,一句)>"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
F = r'D:\smartpn-datacenter\DC\00_現在狀態.md'
name, src = sys.argv[1], sys.argv[2]
add = open(src, encoding='utf-8').read().strip('\n')
lines = open(F, encoding='utf-8').read().split('\n')
hit = [i for i, ln in enumerate(lines) if ln.startswith('**%s**' % name)]
assert len(hit) == 1, hit
lines[hit[0]] = lines[hit[0]].rstrip() + add
open(F, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
print('已接在「%s」那一行尾巴;%d b' % (name, os.path.getsize(F)))
