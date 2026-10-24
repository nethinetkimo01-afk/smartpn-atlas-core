# -*- coding: utf-8 -*-
"""append 一行到檔尾(不覆寫)。用法:python tools/_append_line.py <檔> <行文字>"""
import sys

path, line = sys.argv[1], sys.argv[2]
with open(path, 'rb') as f:
    data = f.read()
with open(path, 'a', encoding='utf-8', newline='\n') as f:
    if data and not data.endswith(b'\n'):
        f.write('\n')
    f.write(line + '\n')
print('appended', path)
