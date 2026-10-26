# -*- coding: utf-8 -*-
"""唯讀核對:10_SPEC 5-9-5-3 節內「MP(舊層 · 已被 IE 秒衍生取代)→」出現在哪幾行(證明第 1 批第 7 段第③道整列刪掉後,判準為什麼仍過)。"""
import sys
import os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R  # noqa: E402

s = R.rd(R.SPEC)
a, b = R.sec_span(s, r'5-9-5-3 ')
start_line = s[:a].count('\n') + 1
lit = 'MP(舊層 · 已被 IE 秒衍生取代)→'
for i, ln in enumerate(s[a:b].split('\n')):
    if lit in ln:
        print('L%d %s' % (start_line + i, ln[:140]))
