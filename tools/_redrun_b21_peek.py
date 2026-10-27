# -*- coding: utf-8 -*-
"""第 21 批:看借來的量表基線(b07 seg09~14 / b08 seg01~04)各子項實得。只讀。用法:python tools\\_redrun_b21_peek.py b07 9 10 ... | b08 1 2"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
mod = sys.argv[1]
M = __import__('acc_032_recheck_%s' % mod)
for k in sys.argv[2:]:
    print('=' * 10, mod, 'seg', k)
    try:
        subs, note = M.SEGS[int(k)]()
    except Exception as e:
        print('崩', type(e).__name__, str(e)[:400])
        continue
    for i, s in enumerate(subs, 1):
        print('%d. %s | %s | %s' % (i, s[1], s[0], str(s[2])[:500]))
    print('註', note)
