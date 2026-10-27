"""第 20 批:在本輪重跑的 b07_http_main.json 上跑借來的量表(b07 seg03 / seg04 / seg08)看基線。只讀。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402
import acc_032_recheck_b07 as B7            # noqa: E402

h = B7.need('b07_http_main.json')
print('真庫 sha256 不變', h.get('真庫 sha256 不變'), 'head', h.get('head'))
s3 = R.patched(B7.seg03, [("lp = need('b07_list.json')", "lp = {}")])
for nm, fn in (('seg03', s3), ('seg04', B7.seg04), ('seg08', B7.seg08)):
    subs, err = R.run(fn)
    print('=' * 10, nm, err)
    for s in subs or []:
        print('  ', s[0][:60], '|', s[1], '|', str(s[2])[:int(sys.argv[1]) if len(sys.argv) > 1 else 160])
