# -*- coding: utf-8 -*-
"""往來 054 第一項把 acc_032_recheck_b13 / b14 的 BOX 改到 `D:\\smartpn-station\\沙盒\\032_recheck`(建立面),
判定模組 import 時讀的「查 · 已實作退回」第 13 / 14 批那一刻落檔還在舊夾 `DC\\9_待刪\\032_recheck\\`
(054 第二項沒做,舊夾沒搬)。照 054 結果檔第 29 行「判定若要讀舊落檔要先拷過去」:只拷那 8 份 json(copy2,原檔不動),
拷完逐份比 sha256。用法:python tools\\_redrun_b07_seedcopy.py
"""
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OLD = r'D:\smartpn-datacenter\DC\9_待刪\032_recheck'
NEW = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
NAMES = ('b13_api36.json', 'b13_pure.json', 'b13_seed.json', 'b13_ui33.json', 'b13_ui36.json',
         'b14_api.json', 'b14_gate6.json', 'b14_ui40.json')


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


os.makedirs(NEW, exist_ok=True)
bad = 0
for n in NAMES:
    a, b = os.path.join(OLD, n), os.path.join(NEW, n)
    if os.path.exists(b):
        print('已在(不覆寫) %s' % n)
    else:
        shutil.copy2(a, b)
    ok = sha(a) == sha(b)
    bad += not ok
    print('%s %s %s' % ('✓' if ok else '✗', n, sha(a)[:12]))
print('不合 %d 份' % bad)
sys.exit(1 if bad else 0)
