# -*- coding: utf-8 -*-
"""彙總 041 第一項密碼全掃的分段 jsonl:每段命中檔數、子資料夾分布(只印路徑與行號,不印字串)。"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = sys.argv[1]
full = '--full' in sys.argv
for ln in open(P, encoding='utf-8'):
    d = json.loads(ln)
    if d['kind'] != 'seg':
        continue
    print('== %s 檔 %d 命中檔 %d 行 %d 二進位 %d' % (d['seg'], d['files'], d['hit_files'], d['hit_lines'], len(d['binary_hits'])))
    for b in d['binary_hits']:
        print('   [二進位]', os.path.relpath(b, d['root']))
    if full or d['hit_files'] <= 40:
        for p, ls in d['hits']:
            print('   ', os.path.relpath(p, d['root']), ls[:20])
    else:
        c = collections.Counter()
        ext = collections.Counter()
        for p, ls in d['hits']:
            rel = os.path.relpath(p, d['root']).split(os.sep)
            c[os.sep.join(rel[:2]) if len(rel) > 2 else rel[0]] += 1
            ext[os.path.splitext(p)[1]] += 1
        print('   子資料夾:', c.most_common(25))
        print('   副檔名:', ext.most_common())
