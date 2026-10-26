# -*- coding: utf-8 -*-
"""唯讀:印某批清單每一條的驗收方式欄、紅向欄全文,與「查 · 已實作退回」那一條的結果(子項 + got)。用法:python tools\\_redrun_show.py <批號> [第幾條起] [幾條]"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sample_031_impl import V3, parse  # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
b = int(sys.argv[1])
st = int(sys.argv[2]) if len(sys.argv) > 2 else 1
cnt = int(sys.argv[3]) if len(sys.argv) > 3 else 10
L = json.load(io.open(os.path.join(DC, '5_產出', '031_往來', '跑M1紅向', '第%02d批_清單.json' % b), encoding='utf-8'))
_, rules = parse(V3)
acc = {r['id']: '\n'.join(r['acc']) for r in rules}
rc = {}
for f in sorted(glob.glob(os.path.join(DC, '5_產出', '032_往來', '查已實作退回', '第*批_結果.jsonl'))):
    for ln in io.open(f, encoding='utf-8'):
        if ln.strip():
            r = json.loads(ln)
            rc[r['id']] = (os.path.basename(f), r)
for it in L['items'][st - 1:st - 1 + cnt]:
    print('=' * 100)
    print('#%d %s(v3 L%d,紅向 L%d)%s' % (it['n'], it['id'], it['line'], it['red_line'], ' [要 Jim 裁]' if it['jim'] else ''))
    print('--- 驗收方式')
    print(acc.get(it['id'], '(找不到)')[:3000])
    print('--- 紅向')
    print(it['red'][:3000])
    if it['id'] in rc:
        f, r = rc[it['id']]
        print('--- 查·已實作退回 %s:%s' % (f, r.get('verdict', r.get('判定'))))
        for s in r.get('subs', r.get('子項', [])) if isinstance(r.get('subs', r.get('子項')), list) else (r.get('子項') or {}).items():
            print('   ', json.dumps(s, ensure_ascii=False)[:600])
