# -*- coding: utf-8 -*-
"""第 17 批:印 pages / review 組落檔重點(只讀)。用法:python tools\\_redrun_b17_peek3.py <夾名> ..."""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
PB = r'D:\smartpn-station\沙盒\redrun\b17\probe'
for nm in sys.argv[1:]:
    fn = 'b17_pages.json' if nm.startswith('pages') else 'b17_review.json'
    d = json.load(io.open(os.path.join(PB, nm, fn), encoding='utf-8'))
    print('=' * 8, nm, '錯', d.get('錯'))
    if fn == 'b17_pages.json':
        print(' 頁母體', len(d.get('頁母體', [])))
        for role, rr in (d.get('角色') or {}).items():
            both = [p['路由'] for p in rr['頁'] if p.get('編輯') and p.get('鎖定')]
            ed = sorted(set(x for p in rr['頁'] for x in (p.get('編輯') or [])))
            lk = sorted(set(x for p in rr['頁'] for x in (p.get('鎖定') or [])))
            err = [p['路由'] for p in rr['頁'] if p.get('錯')]
            print(' ', role, '登入', rr['登入'], '頁', len(rr['頁']), '同頁兩顆', both, '錯', err)
            print('    編輯類', ed[:12])
            print('    鎖定類', lk[:12], ' 看得見的鈕合計', sum(p.get('看得見的鈕') or 0 for p in rr['頁']))
    else:
        print(' 母體', d.get('母體'))
        for role, rr in (d.get('角色') or {}).items():
            print(' ', role, {k: v for k, v in rr.items() if not k.startswith('截圖')})
        print(' API', json.dumps(d.get('直打審核 API(通過)'), ensure_ascii=False)[:700])
