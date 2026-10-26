# -*- coding: utf-8 -*-
"""唯讀:印 9_待刪\\032_recheck\\ 底下某幾份落檔的頂層鍵,與帶 ok 的子項(名 / ok / got 前 160 字)。用法:python tools\\_redrun_jkeys.py <檔名> ..."""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BOX = r'D:\smartpn-datacenter\DC\9_待刪\032_recheck'


def walk(d, pre='', depth=0):
    if depth > 3 or not isinstance(d, dict):
        return
    for k, v in d.items():
        if isinstance(v, dict) and 'ok' in v:
            print('   %s%s ok=%s %s' % (pre, k, v['ok'], str(v.get('got', ''))[:160].replace('\n', ' ')))
        elif isinstance(v, dict):
            walk(v, pre + k + '/', depth + 1)


for n in sys.argv[1:]:
    d = json.load(io.open(os.path.join(BOX, n), encoding='utf-8'))
    print(n, list(d.keys())[:25])
    walk(d)
