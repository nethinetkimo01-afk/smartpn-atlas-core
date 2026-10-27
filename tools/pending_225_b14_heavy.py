# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 14 批:依序經 heavy.py 類 4 起重活(一次一件)。
已有落檔(b14_tst_<名>.json / b14_svs.json)的段不重跑(A-4 第 5 條:分段、被砍從下一段接)。
heavy.py exit 75(記憶體不足)⇒ 立刻停、本輪結束;exit 76 ⇒ 該件記下、接下一件。
用法:python tools/pending_225_b14_heavy.py"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b14')
JOBS = [('svs', ['svs'], 'b14_svs.json')] + [(n, ['tst', n], 'b14_tst_%s.json' % n) for n in
                                             ('assign', 'assign_pkg', 'pinbao', 'nosub', 'gshift', 'gpe', 'pulled', 'pulled_b14', 'uguard')]
total = len(JOBS)
for i, (name, args, done) in enumerate(JOBS, 1):
    if os.path.exists(os.path.join(BOX, done)):
        print('第 %d 段 / 共 %d 段:%s 已有落檔,不重跑' % (i, total, name), flush=True)
        continue
    print('第 %d 段 / 共 %d 段:%s' % (i, total, name), flush=True)
    r = subprocess.run([sys.executable, os.path.join('tools', 'heavy.py'), 'run', '4', 'p225_b14_%s' % name, '--',
                        sys.executable, os.path.join('tools', 'pending_225_b14_probe.py')] + args, cwd=ROOT)
    print('  heavy rc %d' % r.returncode, flush=True)
    if r.returncode == 75:
        print('記憶體不足,延到下一輪(本輪結束)')
        sys.exit(75)
    if r.returncode == 76:
        print('同一件連續 3 輪記憶體不足,已寫【未解】回報;接下一件')
print('全部段跑完')
