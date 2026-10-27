"""查 · 狀態待查 第 10 批:只讀檢視清單裡各條的驗收方式欄全文(不寫任何檔)。

用法:python tools\\pending_225_b10_show.py [n ...]
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\5_產出\031_往來\查狀態待查\第10批_清單.json'
d = json.load(open(P, encoding='utf-8'))
want = set(sys.argv[1:])
seen = {}
for x in d['items']:
    if want and str(x['n']) not in want:
        continue
    print('=' * 70)
    print(x['n'], 'L%s' % x['line'], x['id'])
    print('狀態:', x['status'])
    body = x['acc']
    if body in seen:
        print('(驗收欄與第', seen[body], '條相同)')
        continue
    seen[body] = x['n']
    print(body)
