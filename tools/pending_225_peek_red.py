# -*- coding: utf-8 -*-
"""讀「跑 · M1 紅向」某批結果 jsonl 裡指定條號的逐筆內容(只讀、只印)。
用法:python tools/pending_225_peek_red.py <批號 2 位> <條號序 n> [n ...]
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向'
b = sys.argv[1]
want = set(int(x) for x in sys.argv[2:])
for f in glob.glob(os.path.join(D, '第%s批_結果.jsonl' % b)):
    for l in io.open(f, encoding='utf-8'):
        try:
            j = json.loads(l)
        except Exception:
            continue
        if j.get('n') in want:
            print('=' * 8, j.get('n'), j.get('id'))
            print(json.dumps(j, ensure_ascii=False, indent=1)[:5000])
