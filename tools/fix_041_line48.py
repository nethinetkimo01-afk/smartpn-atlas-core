# -*- coding: utf-8 -*-
"""往來 041 第一項第 1 點:IE交接說明.md 第 48 行的密碼字串換成工單指定字面。

密碼字串本身不寫進本檔:從該行「密碼 <字>」位置當場取出、換掉;印出時一律遮掉。
"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\1_規格\IE交接說明.md'
NEW = '密碼:不記錄(用 建測試帳號.bat 建,由操作者當場輸入)'

raw = open(P, 'rb').read()
txt = raw.decode('utf-8')
nl = '\r\n' if '\r\n' in txt else '\n'
lines = txt.split(nl)
s = lines[47]
m = re.search(r'密碼\s*([^\s|)）]+)', s)
if not m:
    print('第 48 行找不到「密碼 <字>」,不動')
    sys.exit(1)
tok = m.group(1)
new = s[:m.start()] + NEW + s[m.end():]
lines[47] = new
out = nl.join(lines)
open(P, 'wb').write(out.encode('utf-8'))
back = open(P, encoding='utf-8').read()
print('改前:', s.replace(tok, '<遮>'))
print('改後:', new)
print('改後全檔仍含該字串:', tok in back)
print('改前位元組', len(raw), '改後位元組', len(out.encode('utf-8')), '行數', len(lines))
