# -*- coding: utf-8 -*-
"""唯讀:印 Jim 總表〈J 項原文〉第 60、62、65、66、67、69 筆裡含「要 Jim 裁」的那一段(核對 redrun_545_list 的點名抽取)。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
t = io.open(r'D:\smartpn-datacenter\DC\5_產出\Jim待裁總表_20261019_v4.md', encoding='utf-8').read()
for n in (60, 62, 65, 66, 67, 69):
    row = re.search(r'^\| %d \|.*$' % n, t, re.M).group(0)
    for s in re.split(r'(?=[①②③④⑤⑥])', row):
        if re.search(r'要\s*Jim\s*裁', s):
            print('[%d] %s' % (n, s[:700]))
