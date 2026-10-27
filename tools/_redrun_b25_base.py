# -*- coding: utf-8 -*-
"""第 25 批:先跑借來的量表的基線,看各子項 過 / 不合 / 跑不了(只讀,不造破壞)。"""
import io
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402
import acc_032_recheck_b10 as B10           # noqa: E402
import acc_032_recheck_b11 as B11           # noqa: E402

MAP = [(241, B10.seg07), (242, B10.seg08), (243, B10.seg09), (245, B10.seg11),
       (246, B10.seg12), (247, B10.seg13), (249, B11.seg01)]
want = [int(x) for x in sys.argv[1:]] or [m[0] for m in MAP]
out = os.path.join(R.BOX, 'b25_base.jsonl')
os.makedirs(R.BOX, exist_ok=True)
for n, fn in MAP:
    if n not in want:
        continue
    t0 = time.time()
    res = R.run(fn)
    print('=== %d %s.%s (%.1f s)' % (n, fn.__module__, fn.__name__, time.time() - t0), flush=True)
    if res[0] is None:
        print('   例外', res[1])
    else:
        for i, (k, v, g) in enumerate(res[0]):
            print('   [%d] %s | %s | %s' % (i + 1, v, k[:70], str(g)[:300]), flush=True)
    io.open(out, 'a', encoding='utf-8').write(json.dumps({'n': n, 'res': res}, ensure_ascii=False, default=str) + '\n')
