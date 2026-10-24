# -*- coding: utf-8 -*-
"""一次性探查:現行 preflight 第 1 / 13 / 15 項對單一則工單的結果(唯讀)。"""
import glob
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preflight as P   # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
CH = os.path.join(DC, '2_指令', P.CHANNEL)
for n in sys.argv[1:]:
    p = glob.glob(os.path.join(CH, '%s_中樞_*.md' % n))[0]
    print(n, 'c1', P.c1(DC, [p]))
    orig = P.cite_sources
    P.cite_sources = lambda dc, given: [p]
    print(n, 'c13', P.c_cite(DC, [p]))
    P.cite_sources = orig
    print(n, 'c15', P.c_judge(DC, [p]))
