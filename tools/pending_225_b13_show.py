# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 13 批:只讀 —— 比兩趟 b13_pure.json 哪些鍵不同。用法:python tools/pending_225_b13_show.py <舊> <新>"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
a = json.load(io.open(sys.argv[1], encoding='utf-8'))
b = json.load(io.open(sys.argv[2], encoding='utf-8'))


def walk(x, y, path):
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y)):
            walk(x.get(k), y.get(k), path + [k])
    elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
        for i, (u, v) in enumerate(zip(x, y)):
            walk(u, v, path + [i])
    elif x != y:
        print('/'.join(map(str, path)), '|', str(x)[:150], '→', str(y)[:150])


walk(a, b, [])
