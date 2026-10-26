# -*- coding: utf-8 -*-
"""印 10_SPEC.md 指定節(用 _c975_reg.section_body;用法:python _redrun_b15_sec.py 5-9-9-7 5-9-4-2 ...)。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
sys.path.insert(0, os.path.join(DC, '3_過程', '工具'))
import _c975_reg as REG  # noqa: E402

s = io.open(os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md'), encoding='utf-8', newline='').read()
for c in sys.argv[1:]:
    print('#' * 30, c)
    print(REG.section_body(s, c))
