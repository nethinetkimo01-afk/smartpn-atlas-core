# -*- coding: utf-8 -*-
"""唯讀:印某批結果 jsonl 裡某一段(最後一筆)每一道的判、理由、破壞後實得。用法:python tools\\_redrun_peek.py <批號> <段號>"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
f = os.path.join(r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向', '第%02d批_結果.jsonl' % int(sys.argv[1]))
rec = [json.loads(ln) for ln in io.open(f, encoding='utf-8') if ln.strip()]
rec = [r for r in rec if r['seg'] == int(sys.argv[2])][-1]
print(rec['id'], rec['判定'], rec['秒'], rec['note'])
for d in rec['道']:
    print('-', d['判'], d['道'], '|', d['理由'])
    for g in d['破壞後 指定子項實得']:
        print('    ', str(g)[:700])
