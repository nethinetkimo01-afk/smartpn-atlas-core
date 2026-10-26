# -*- coding: utf-8 -*-
"""第 12 批:印某一趟 ui 落檔裡 118 列表頁各角色的摘要(只讀)。用法:python tools\\_redrun_b12_peek4.py <tag>"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
J = json.load(io.open(r'D:\smartpn-station\沙盒\redrun\b12\ui_%s\b12_ui.json' % sys.argv[1], encoding='utf-8'))
for role, v in (J.get('118 列表頁各角色') or {}).items():
    if 'hdr' not in v:
        print(role, v)
        continue
    rpm = v['rows_per_model']
    print('==', role, 'n_hdr', v['n_hdr'], [h['t'] for h in v['hdr']])
    print('   ctl', [(c['id'], c['t']) for c in v['ctl']])
    print('   export_vis', v['export_vis'], 'newshoe_vis', v['newshoe_vis'], 'mp_cells', v['mp_cells'], 'null_not_dash', v['mp_null_not_dash'],
          'bad_fmt', v['mp_bad_format'], 'sum_len', v['sum_len'])
    print('   rows/model 分布', {n: list(rpm.values()).count(n) for n in set(rpm.values())}, 'models', len(rpm))
    print('   mp_sample', v['mp_sample'][:6])
