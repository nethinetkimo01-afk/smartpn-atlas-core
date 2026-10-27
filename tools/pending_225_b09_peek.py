"""查 · 狀態待查 第 9 批:印清單裡每條的條文與驗收欄(只讀)。用法:python tools/pending_225_b09_peek.py [n...]"""
import io, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, __import__('os').path.dirname(__file__))
from sample_031_impl import V3  # noqa: E402
P = r'D:\smartpn-datacenter\DC\5_產出\031_往來\查狀態待查\第09批_清單.json'
d = json.load(io.open(P, encoding='utf-8'))
lines = io.open(V3, encoding='utf-8').read().split('\n')
want = set(int(x) for x in sys.argv[1:])
for it in d['items']:
    if want and it['n'] not in want:
        continue
    print('=' * 30, it['n'], it['id'], 'L%d' % it['line'])
    lo = it['line'] - 1
    hi = (it['acc_line'] or it['status_line']) - 1
    print('\n'.join(lines[lo:hi])[:2500])
    print('--- 驗收 ---')
    print(it['acc'][:3500])
