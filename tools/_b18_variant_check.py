# -*- coding: utf-8 -*-
"""第 18 批探針變體先驗:每一對替換在 HEAD 樹(工作樹,產品檔與 HEAD 相同)裡恰好 1 處。不改任何檔。"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import redrun_b18_probe as P   # noqa: E402

dirty = subprocess.run(['git', 'status', '--porcelain', '--', 'flask_backend', '*.html'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
print('產品檔工作樹 vs HEAD 差異:', dirty or '無')
bad = 0
for v, pairs in P.VARIANTS.items():
    for rel, a, b in pairs:
        if a is None:
            continue
        s = io.open(os.path.join(ROOT, rel), encoding='utf-8', newline='').read()
        aa = a.replace('\n', '\r\n') if '\r\n' in s else a
        n = s.count(aa)
        if n != 1:
            bad += 1
            print('✗ %s %s 命中 %d:%s' % (v, rel, n, a[:70]))
print('變體 %d 個,命中不是 1 的 %d 對' % (len(P.VARIANTS), bad))
