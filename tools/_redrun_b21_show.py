"""第 21 批:印清單各條從條號到「條文逐字」之前(驗收方式欄 + 紅向欄)。只讀。"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
V3 = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC_合併版_草稿_v3.md'
LST = r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第21批_清單.json'
lines = open(V3, encoding='utf-8').read().split('\n')
items = json.load(open(LST, encoding='utf-8'))['items']
want = set(sys.argv[1:])
for it in items:
    if want and str(it['n']) not in want:
        continue
    i = int(it['line']) - 1
    print('=' * 20, it['n'], it['id'])
    while i < len(lines) and not lines[i].startswith('- **條文逐字**'):
        print(f'{i + 1}: {lines[i]}')
        i += 1
