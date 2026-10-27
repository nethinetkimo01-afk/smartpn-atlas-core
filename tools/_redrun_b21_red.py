"""第 21 批:印清單各條的紅向欄(與驗收方式欄)。只讀。用法:python tools\\_redrun_b21_red.py [red|acc] [n ...]"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
V3 = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC_合併版_草稿_v3.md'
LST = r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第21批_清單.json'
L = open(V3, encoding='utf-8').read().split('\n')
items = json.load(open(LST, encoding='utf-8'))['items']
mode = sys.argv[1] if len(sys.argv) > 1 else 'red'
want = set(sys.argv[2:])
for x in items:
    if want and str(x['n']) not in want:
        continue
    i = int(x['line']) - 1
    print('=' * 10, x['n'], x['id'], x.get('jim'))
    if mode == 'red':
        while not L[i].startswith('- **紅向**'):
            i += 1
        print(L[i])
    else:
        while not L[i].startswith('- **驗收方式**'):
            i += 1
        while not L[i].startswith('- **紅向**'):
            print(L[i])
            i += 1
