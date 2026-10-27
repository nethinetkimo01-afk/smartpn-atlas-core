"""查 · 狀態待查 第 8 批:印清單每條的條文頭與驗收方式欄(只讀)。"""
import io, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
L = r'D:\smartpn-datacenter\DC\5_產出\031_往來\查狀態待查\第08批_清單.json'
d = json.load(io.open(L, encoding='utf-8'))
v3 = io.open(d['v3'], encoding='utf-8').read().split('\n')
pick = set(int(x) for x in sys.argv[1:]) if len(sys.argv) > 1 else None
for it in d['items']:
    if pick and it['n'] not in pick:
        continue
    print('=' * 30, it['n'], it['id'], 'L', it['line'])
    print('\n'.join(v3[it['line'] - 1: it['status_line'] - 1])[:1500])
    print('--- 驗收')
    print(it['acc'][:4000])
