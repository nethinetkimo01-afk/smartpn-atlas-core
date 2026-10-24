# -*- coding: utf-8 -*-
"""往來 045:只掃本次改動 / 新增的檔(git diff + 未追蹤的 .py)對 leak_vocab 的命中數。只印檔名與命中數,不印命中的字。
不是 data_leak_gate 的替代(那支是全樹、push 前必跑);本輪不 push。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOC = os.environ.get('ATLAS_LEAK_VOCAB', r'D:\smartpn-secrets\leak_vocab.txt')
vocab = [l.strip() for l in open(VOC, encoding='utf-8', errors='replace') if l.strip() and not l.startswith('#')]
base = sys.argv[1] if len(sys.argv) > 1 else 'HEAD'
r = subprocess.run(['git', 'diff', '--name-only', base], cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace')
u = subprocess.run(['git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace')
files = sorted(set(x for x in (r.stdout + u.stdout).splitlines() if x.strip() and not x.startswith('_redframe_out')))
tot = 0
for f in files:
    p = os.path.join(ROOT, f)
    if not os.path.isfile(p):
        continue
    t = open(p, encoding='utf-8', errors='replace').read()
    n = sum(t.count(v) for v in vocab)
    tot += n
    print('%4d  %s' % (n, f))
print('詞庫 %d 筆;掃 %d 檔;命中合計 %d' % (len(vocab), len(files), tot))
sys.exit(0 if tot == 0 else 1)
