# -*- coding: utf-8 -*-
"""唯讀:第 4 批 15 條在「跑 · M1 紅向」線哪一批、第幾條、結果檔記的判定與子項鍵(只找出處,不沿用實得)。
用法:python tools/pending_225_b04_map.py"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
L = json.load(io.open(os.path.join(DC, '5_產出', '031_往來', '查狀態待查', '第04批_清單.json'), encoding='utf-8'))
want = {x['id']: x['n'] for x in L['items']}
for f in sorted(glob.glob(os.path.join(DC, '5_產出', '031_往來', '跑M1紅向', '第*批_結果.jsonl'))):
    for ln in io.open(f, encoding='utf-8'):
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if d.get('id') in want:
            keys = {k: v for k, v in d.items() if k not in ('子項', '基線', '破壞', '紅向', 'base', 'red')}
            print(want[d['id']], os.path.basename(f), json.dumps(keys, ensure_ascii=False)[:500])
