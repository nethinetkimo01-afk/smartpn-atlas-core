# -*- coding: utf-8 -*-
"""唯讀:印 10_SPEC 27-6 本文(驗收之前)、26-6 那一句附近、27-3 / 27-4 本文、C834 落檔頂層鍵(第 4 批第 60 條寫量表前先看)。
用法:python tools/pending_225_b04_peek276.py [27-6|26-6|27-3|27-4|c834|c833]"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acc_032_recheck_b10 as B10   # noqa: E402

HIST = os.path.join(r'D:\smartpn-datacenter\DC', '9_歸檔', '歷史實得_C編號')
k = sys.argv[1] if len(sys.argv) > 1 else '27-6'
if k in ('c834', 'c833'):
    d = json.load(io.open(os.path.join(HIST, '%s_實得_20260823.json' % k.upper()), encoding='utf-8'))

    def walk(x, p='', dep=0):
        if isinstance(x, dict):
            for kk, v in x.items():
                if isinstance(v, (dict, list)) and dep < 3:
                    print('  ' * dep + kk, type(v).__name__, len(v))
                    walk(v, p + '/' + kk, dep + 1)
                else:
                    print('  ' * dep + kk, '=', json.dumps(v, ensure_ascii=False)[:200])
        elif isinstance(x, list) and x and dep < 3:
            print('  ' * dep + '[0]', json.dumps(x[0], ensure_ascii=False)[:300])
    walk(d)
else:
    s = B10.flat(B10.sec(k))
    print(len(s))
    print(s.split('【驗收】')[0][:4000])
