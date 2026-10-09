# -*- coding: utf-8 -*-
"""紅向實證(summary_tab_check 的斷言真的會紅,不是調成永遠綠):把公式一個一個弄壞,看對應斷言是不是紅。"""
import math, os, subprocess, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
CODE = r'''
import os, sys, math
os.environ['SUMMARY_CHECK_PURE_ONLY'] = '1'
sys.path.insert(0, %(here)r); sys.path.insert(0, %(fb)r)
import database as d
%(mut)s
sys.argv = ['summary_tab_check.py']
import summary_tab_check as t
t.main()
'''
MUTS = {
 '不進位(CSA/C2B 直接取整捨去)': "d._ceil_int = lambda v: None if v is None else int(float(v))",
 '四捨五入代替進位(58.5 → 58)': "d._ceil_int = lambda v: None if v is None else int(round(float(v)))",
 '進位前沒先 round(浮點雜訊被進位)': "d._ceil_int = lambda v: None if v is None else int(math.ceil(float(v)))",
 '缺一段當 0 去加': "d._sum_all = lambda vals: float(sum(v or 0.0 for v in vals))",
 'PPH 分母拿錯(除以 0.9)': "_o = d._div; d._div = lambda a, b: _o(a, None if b is None else float(b) * 0.9)",
}
fb = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
for name, mut in MUTS.items():
    r = subprocess.run([sys.executable, '-c', CODE % dict(here=HERE, fb=fb, mut=mut)], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=fb)
    red = [l.split(' ')[1] for l in r.stdout.splitlines() if l.startswith('✗')]
    print('突變【%s】→ 紅的斷言:%s %s' % (name, red or '(沒有!斷言沒擋住)', '' if red else '★★這條突變沒被抓到'))
# 對照組:不弄壞
r = subprocess.run([sys.executable, '-c', CODE % dict(here=HERE, fb=fb, mut='pass')], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=fb)
print('對照組(不弄壞)→', [l for l in r.stdout.splitlines() if l.startswith('純函式')])
