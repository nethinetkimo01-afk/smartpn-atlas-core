# -*- coding: utf-8 -*-
"""第 18 批量表基線乾跑(只印,不寫結果檔):j171~j176 對 base 探針落檔。用法:python tools\\_b18_basedry.py [171 ...]"""
import sys
import os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_b18 as B      # noqa: E402
import redrun_b18_lib as L  # noqa: E402

want = sys.argv[1:] or ['171', '172', '173', '174', '175', '176']
for n in want:
    g = getattr(B, 'j' + n)
    try:
        res = g(L.ctx_base())
    except Exception as e:
        import traceback
        print(n, '量表崩', traceback.format_exc()[-800:])
        continue
    print('==', n)
    for i, (k, v, got) in enumerate(res, 1):
        print('  %2d [%s] %s  %s' % (i, v, k[:70], (got or '')[:160]))
