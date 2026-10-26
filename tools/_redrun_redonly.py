# -*- coding: utf-8 -*-
"""唯讀:只印某批每一條紅向欄全文(去掉開頭那段固定前言)。用法:python tools\\_redrun_redonly.py <批號>"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
L = json.load(io.open(os.path.join(r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向', '第%02d批_清單.json' % int(sys.argv[1])), encoding='utf-8'))
for it in L['items']:
    r = it['red']
    k = r.find('做完原樣寫回)')
    print('#%d %s%s\n  %s\n' % (it['n'], it['id'], ' [要 Jim 裁]' if it['jim'] else '', r[k + 7:] if k >= 0 else r))
