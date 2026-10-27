# -*- coding: utf-8 -*-
"""唯讀:印第 4 批清單每條的 id / v3 行 / 驗收欄,並列出紅向線哪支 redrun_bNN 有提到該條號。
用法:python tools/pending_225_b04_peek.py [n]"""
import glob
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(r'D:\smartpn-datacenter\DC', '5_產出', '031_往來', '查狀態待查', '第04批_清單.json')
d = json.load(io.open(P, encoding='utf-8'))
want = int(sys.argv[1]) if len(sys.argv) > 1 else None
srcs = {}
for f in sorted(glob.glob(os.path.join(HERE, 'redrun_b*.py'))):
    srcs[os.path.basename(f)] = io.open(f, encoding='utf-8').read()
for x in d['items']:
    if want and x['n'] != want:
        continue
    sid = x['id'].replace('SPEC ', '').replace('§', '')
    hits = [k for k, s in srcs.items() if re.search(re.escape(sid) + r'(?![-\d])', s)]
    print('=' * 8, x['n'], x['id'], 'L%s' % x['line'], '紅向線提到:', hits)
    print(x['acc'] if want else x['acc'][:300])
