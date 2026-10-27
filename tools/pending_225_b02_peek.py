# -*- coding: utf-8 -*-
"""唯讀:印 10_SPEC 某一節原文(佇列「查 · 狀態待查」第 2 批寫量表前讀條文用)。
用法:python tools/pending_225_b02_peek.py "<節號正規式,例 5-9-5-3 >" [最多字數]
"""
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
sys.path.insert(0, __import__('os').path.dirname(__file__))
import redrun_common as R  # noqa: E402

s = R.rd(R.SPEC)
sp = R.sec_span(s, sys.argv[1])
if not sp:
    print('找不到節', sys.argv[1])
    sys.exit(1)
n = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
print('起於第 %d 行;長 %d 字' % (s[:sp[0]].count('\n') + 1, sp[1] - sp[0]))
print(s[sp[0]:sp[1]][:n])
