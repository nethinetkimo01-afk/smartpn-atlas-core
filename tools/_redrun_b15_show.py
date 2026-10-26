# -*- coding: utf-8 -*-
"""印某份 jsonl 結果檔指定段的最後一筆(用法:python _redrun_b15_show.py <jsonl> <seg>...)。"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = sys.argv[1]
want = [int(x) for x in sys.argv[2:]]
last = {}
for ln in io.open(p, encoding='utf-8'):
    if ln.strip():
        d = json.loads(ln)
        last[d['seg']] = d
for k in want:
    print(json.dumps(last.get(k), ensure_ascii=False, indent=1)[:6000])
