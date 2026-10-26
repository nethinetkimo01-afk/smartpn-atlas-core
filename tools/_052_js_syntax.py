# -*- coding: utf-8 -*-
"""往來 052 第 77 筆:刪掉 ie_list.html 那一句之後,頁內每一段 <script>(沒有 src 的)過 node --check。用法:python tools\\_052_js_syntax.py <html>"""
import os
import re
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
html = open(sys.argv[1], encoding='utf-8').read()
blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)
bad = 0
for i, b in enumerate(blocks):
    fd, path = tempfile.mkstemp(suffix='.js')
    os.write(fd, b.encode('utf-8'))
    os.close(fd)
    r = subprocess.run(['node', '--check', path], capture_output=True, encoding='utf-8', errors='replace')
    os.remove(path)
    print('第 %d 段 <script>(%d 字元):%s' % (i + 1, len(b), '語法過' if r.returncode == 0 else '語法錯 ' + r.stderr.strip()[:300]))
    bad += r.returncode != 0
print('結果:%d 段、語法錯 %d 段' % (len(blocks), bad))
sys.exit(1 if bad or not blocks else 0)
