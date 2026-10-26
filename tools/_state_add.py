# -*- coding: utf-8 -*-
"""00_現在狀態.md:在第 0 節「往來 NNN 進度」段之後插一段(不存在就插在 050 進度段之後);同名段已在 ⇒ 整段換成新內容。
用法:python tools\\_state_add.py <段名,例「往來 052 進度」> <內容檔(utf-8,一段)>"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
F = r'D:\smartpn-datacenter\DC\00_現在狀態.md'
name, src = sys.argv[1], sys.argv[2]
para = '**%s**' % name + open(src, encoding='utf-8').read().strip('\n')
lines = open(F, encoding='utf-8').read().split('\n')
hit = [i for i, ln in enumerate(lines) if ln.startswith('**%s**' % name)]
if hit:
    lines[hit[0]] = para
else:
    anchors = [i for i, ln in enumerate(lines) if ln.startswith('**往來 ') and '進度**' in ln[:20]]
    at = anchors[-1] + 1
    lines = lines[:at] + ['', para] + lines[at:]
open(F, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
print('已寫 %s;%s;%d b' % (name, '換掉原段' if hit else '新插', os.path.getsize(F)))
