# -*- coding: utf-8 -*-
"""第 25 批:自寫量表 j244 / j248 / j250 / j245r2 的基線(只讀,不造破壞)。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_b25 as B25                    # noqa: E402

for nm in sys.argv[1:] or ['j244', 'j248', 'j250', 'j245r2']:
    res = B25.run_s(getattr(B25, nm))
    print('===', nm)
    if res[0] is None:
        print('   例外', res[1])
        continue
    for i, (k, v, g) in enumerate(res[0]):
        print('   [%d] %s | %s | %s' % (i + 1, v, k[:60], g[:400]))
