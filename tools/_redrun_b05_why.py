# -*- coding: utf-8 -*-
"""唯讀:第 5 批瀏覽器段幾趟 probe func 的落檔重點(錯 / 功能03 直打 / 功能06 清單)。用法:python tools\\_redrun_b05_why.py"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
B = r'D:\smartpn-datacenter\DC\9_待刪\redrun\b05'
for tag in ('base', 'art_nochk', 'as_list', 'as_nowrite', 'um_nowrite', 'cm_nowrite', 'art_null', 'as_valid'):
    p = os.path.join(B, 'f_' + tag, 'b11_func.json')
    if not os.path.exists(p):
        print(tag, '沒有落檔')
        continue
    J = json.load(io.open(p, encoding='utf-8'))
    print('==', tag, '錯:', (J.get('錯') or '')[:900])
    f3 = J.get('功能03') or {}
    print('   03 直打', f3.get('不指定 Model 直打'), f3.get('直打前後 ob_articles 列數'), f3.get('直打那個 ART 在 ob_articles 的列數'))
    f6 = J.get('功能06') or {}
    print('   06 清單', json.dumps(f6.get('① 分派框清單'), ensure_ascii=False)[:600])
    print('   有的功能', [k for k in J if k.startswith('功能')])
