# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 9 批前置:判定模組 acc_032_recheck_b18 在 import 時讀「查 · 已實作退回」第 18 批那一刻的落檔
(`沙盒\\032_recheck\\b18_*.json`),那 7 份還在舊夾 `DC\\9_待刪\\032_recheck\\`(往來 054 第二項沒做,舊夾沒搬)。
照第 8 批 `_redrun_b08_seedcopy.py` 同一做法(依 054 結果檔第 29 行「判定若要讀舊落檔要先拷過去」):只拷那 7 份(copy2,原檔不動),
拷完逐份比 sha256。用法:python tools\\_redrun_b09_seedcopy.py
"""
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OLD = r'D:\smartpn-datacenter\DC\9_待刪\032_recheck'
NEW = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
NAMES = ('b18_base.json', 'b18_dev.json', 'b18_mig.json', 'b18_ui.json', 'b18_ui2.json', 'b18_upd.json', 'b18_end.json')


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
