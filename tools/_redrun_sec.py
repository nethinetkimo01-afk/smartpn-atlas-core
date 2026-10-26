# -*- coding: utf-8 -*-
"""唯讀:印 10_SPEC.md 某幾節的表格列(或整節前 N 行)。用法:python tools\\_redrun_sec.py <節號正則> [行數上限]"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
SPEC = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC.md'
ls = io.open(SPEC, encoding='utf-8').read().split('\n')
pat, lim = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40
for i, ln in enumerate(ls):
    m = re.match(r'^(#+)\s', ln)
    if m and re.search(pat, ln):
        lv = len(m.group(1))
        print('L%d %s' % (i + 1, ln[:150]))
        n = 0
        for j in range(i + 1, len(ls)):
            m2 = re.match(r'^(#+)\s', ls[j])
            if m2 and len(m2.group(1)) <= lv:
                break
            if ls[j].startswith('|'):
                print('  L%d %s' % (j + 1, ls[j][:260]))
                n += 1
                if n >= lim:
                    break
        break
