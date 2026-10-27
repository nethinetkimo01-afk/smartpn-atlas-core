"""查 · 狀態待查 第 11 批:只讀檢視沙盒落檔的某幾個鍵(不寫任何檔)。

用法:python tools\\pending_225_b11_peek.py <落檔名> [鍵片段 ...]
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BOX = r'D:\smartpn-station\沙盒\p225\b11'
d = json.load(open(os.path.join(BOX, sys.argv[1]), encoding='utf-8'))
want = sys.argv[2:]


def walk(o, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            p = path + '/' + k
            if want and not any(w in p for w in want):
                if isinstance(v, (dict, list)):
                    walk(v, p)
                continue
            print(p, '=', json.dumps(v, ensure_ascii=False)[:1500])


walk(d)
