# -*- coding: utf-8 -*-
"""唯讀:C834 落檔 cells 每格的 kind / lang / said / after 的 msg_text(第 4 批第 60 條寫量表前先看);C833 頂層鍵。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HIST = os.path.join(r'D:\smartpn-datacenter\DC', '9_歸檔', '歷史實得_C編號')
d = json.load(io.open(os.path.join(HIST, 'C834_實得_20260823.json'), encoding='utf-8'))
for k, v in d['cells'].items():
    phases = [p for p in v if isinstance(v.get(p), dict)]
    last = v.get(phases[-1]) if phases else {}
    print(k, v.get('lang'), v.get('kind'), phases, '| said', (v.get('said') or '')[:30], '| last', json.dumps({x: last.get(x) for x in ('msg_text', 'msg_visible', 'sentinel')}, ensure_ascii=False)[:160])
print([k for k in d if k not in ('cells', 'anchors')])
e = json.load(io.open(os.path.join(HIST, 'C833_實得_20260823.json'), encoding='utf-8'))
print('C833 keys', list(e)[:30])
print('C833 how', e.get('how'), '| dom keys', list((e.get('dom') or {}).get('cells', {}))[:30])
print('C833 live', json.dumps(e.get('live'), ensure_ascii=False)[:400])
