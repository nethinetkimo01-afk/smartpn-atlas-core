"""第 13 批:逐條印 v3 的 狀態 / 驗收方式(只讀)。"""
import io, json, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
V = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC_合併版_草稿_v3.md'
L = open(V, encoding='utf-8').read().split('\n')
lst = json.load(open(r'D:\smartpn-datacenter\DC\5_產出\031_往來\跑M1紅向\第13批_清單.json', encoding='utf-8'))
only = set(sys.argv[1:])
for it in lst['items']:
    if only and str(it['n']) not in only:
        continue
    s = it['line'] - 1
    e = s + 1
    while e < len(L) and not L[e].startswith('## 條號:'):
        e += 1
    blk = L[s:e]
    print('=' * 20, it['n'], it['id'], s + 1, '~', e)
    out = []
    for i, x in enumerate(blk):
        if x.startswith('- **紅向**'):
            break
        if x.startswith('- **出自**') or x.startswith('- **類型**') or x.startswith('- **出處**'):
            continue
        out.append(x)
    print('\n'.join(out))
