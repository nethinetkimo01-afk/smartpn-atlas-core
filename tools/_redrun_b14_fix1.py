# -*- coding: utf-8 -*-
"""redrun_b14.py:5-9-7 / 5-9-8 那兩節的四欄與改名破壞改成只看【子節之前】那一段(sec_of → top_of、R.spec_line → top_line、R.spec_copy_sec → top_copy)。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-mp-model-wt\tools\redrun_b14.py'
s = io.open(P, encoding='utf-8', newline='').read()
n0 = 0
for k in (r"r'#\s+5-9-7\s'", r"r'#\s+5-9-8\s'"):
    for old, new in (("sec_of(spec, %s)" % k, "top_of(spec, %s)" % k), ("sec_of(p, %s)" % k, "top_of(p, %s)" % k),
                     ("R.spec_line(%s" % k, "top_line(%s" % k)):
        n0 += s.count(old)
        s = s.replace(old, new)
    for tag in ('b14s02a', 'b14s02b', 'b14s08a', 'b14s08b'):
        old = "R.spec_copy_sec('%s', %s" % (tag, k)
        if old in s:
            n0 += 1
            s = s.replace(old, "top_copy('%s', %s" % (tag, k))
print('換了 %d 處' % n0)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
