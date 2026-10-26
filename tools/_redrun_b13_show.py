# -*- coding: utf-8 -*-
"""第 13 批:印某一趟 probe 落檔的摘要(只讀)。用法:python tools\\_redrun_b13_show.py i18n|scan <tag>"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
B = r'D:\smartpn-station\沙盒\redrun\b13'
kind, tag = sys.argv[1], sys.argv[2]
if kind == 'i18n':
    d = json.load(io.open(os.path.join(B, 'i18n_' + tag, 'b13_i18n.json'), encoding='utf-8'))
    for l, r in d['三語'].items():
        print('==', l, 'lang', r['lang'], 'ls', r['ls'], 'fb', r['fb'], 'ph', r['ph_n'], r['ph'][:3], 'th3行', sum(1 for x in r['th_lines'] if len(x) == 3), '/', len(r['th_lines']))
        for k, v in r['cls'].items():
            print('   ', k, v[:8])
        print('    user', r['user'][:8])
    print(json.dumps(d['錯誤訊息頁(不帶 model_id)'], ensure_ascii=False, indent=0)[:1500])
else:
    d = json.load(io.open(os.path.join(B, 'scan_' + tag, 'b02_scan_c948.json'), encoding='utf-8'))
    print('母體', d['母體']['枚舉出的頁'], d['母體']['本支要走的頁'], '合計', d['合計'], '截圖', d['截圖'], '變體', d['變體'], '子集', d['子集'])
    for k, v in d['角色'].items():
        print(k, v['登入碼'], v['過'], v['不合'], v['導開'], v['量不到'], v['命中合計'])
        for r in v['rows'][:40]:
            print('    %-28s %-22s 白 %-4s 命中 %-3s 對照 %s' % (r['url'][:28], r['判'][:22], r.get('白名單內'), r.get('命中數'), {k2: v2 for k2, v2 in (r.get('對照組') or {}).items() if k2 != '注得進去'}))
    six = {}
    for role, pg in d['額外']['六類'].items():
        for u, c in pg.items():
            for k, n in c.items():
                if isinstance(n, int):
                    six[k] = six.get(k, 0) + n
    print('六類合計', six)
    print('jimbar', json.dumps(d['額外']['jimbar'], ensure_ascii=False))
