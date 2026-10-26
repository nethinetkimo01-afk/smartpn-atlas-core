# -*- coding: utf-8 -*-
"""第 16 批:印每條的 v3 條文段(驗收方式 / 紅向)與「查 · 已實作退回」哪一批哪一段有量表。只讀。"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sample_031_impl import V3  # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
RECHECK = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
L = json.load(io.open(r'D:\smartpn-station\沙盒\redrun\b16_list.json', encoding='utf-8'))
items = L['items'] if isinstance(L, dict) and 'items' in L else L
lines = io.open(V3, encoding='utf-8').read().split('\n')
rc = {}
for f in sorted(glob.glob(os.path.join(RECHECK, '第*批_結果.jsonl'))):
    for ln in io.open(f, encoding='utf-8'):
        ln = ln.strip()
        if ln:
            r = json.loads(ln)
            rc.setdefault(r.get('id'), []).append((os.path.basename(f), r.get('seg'), r.get('verdict', r.get('判定'))))
only = sys.argv[1:] if len(sys.argv) > 1 else None
for it in items:
    n = it.get('n') if isinstance(it, dict) else None
    if only and str(n) not in only:
        continue
    print('=' * 30, json.dumps({k: v for k, v in it.items() if k != 'red'}, ensure_ascii=False))
    print('退回量表:', rc.get(it['id']))
    i = it['line'] - 1
    j = i + 1
    while j < len(lines) and not lines[j].startswith('## 條號:') and not lines[j].startswith('# '):
        j += 1
    for k in range(i, j):
        s = lines[k]
        if s.startswith('- **驗收') or s.startswith('- **紅向') or s.startswith('- **狀態') or s.startswith('## 條號') or s.startswith('- **實作'):
            print('L%d %s' % (k + 1, s[:3000]))
