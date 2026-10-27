# -*- coding: utf-8 -*-
"""只印某批清單每一條的「驗收方式」欄全文(清單 json 的 acc 欄)。
用法:python tools/pending_225_acc.py <清單.json> [n ...]
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
L = json.load(io.open(sys.argv[1], encoding='utf-8'))
want = set(int(x) for x in sys.argv[2:])
for it in L['items']:
    if want and it['n'] not in want:
        continue
    print('=' * 10, it['n'], it['id'], 'L%d' % it['line'])
    print(it['acc'])
