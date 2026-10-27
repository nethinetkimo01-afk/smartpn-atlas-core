# -*- coding: utf-8 -*-
"""第 17 批:印 submit 組各落檔夾的重點(只讀)。用法:python tools\\_redrun_b17_peek2.py <夾名> ..."""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
PB = r'D:\smartpn-station\沙盒\redrun\b17\probe'
for nm in sys.argv[1:]:
    d = json.load(io.open(os.path.join(PB, nm, 'b17_submit.json'), encoding='utf-8'))
    r = d.get('回應') or {}
    j = r.get('json') or {}
    print('=' * 8, nm, '錯', d.get('錯'))
    print(' 前置', d.get('資料前置'))
    print(' 載入後 dirty', d.get('載入後 gridDirty()'), '載入 ≥400', d.get('回應 ≥400(載入期間)'))
    print(' 送審 http', r.get('http'), 'ok', j.get('ok'), 'missing', j.get('missing_count'), 'err', j.get('error'))
    print(' 整趟 ≥400', json.dumps(d.get('回應 ≥400(整趟)'), ensure_ascii=False)[:900])
    print(' #msg', (d.get('#msg') or {}).get('text', '')[:200])
    print(' #badnote', (d.get('#badnote') or {}).get('visible'), (d.get('#badnote') or {}).get('text', '')[:200])
    print(' 圈', d.get('圈出的格(.bad)', [])[:6], ' pending', d.get('pending 前→後'))
