# -*- coding: utf-8 -*-
"""只讀檢視第 12 批沙盒落檔:python tools/pending_225_b12_show.py <段> [鍵前綴]"""
import io, json, os, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = os.path.join(r'D:\smartpn-station\沙盒\p225\b12', 'b12_%s.json' % sys.argv[1])
d = json.load(io.open(p, encoding='utf-8'))
pre = sys.argv[2] if len(sys.argv) > 2 else ''
for k, v in d.items():
    if k.startswith(pre):
        print('==', k)
        print(json.dumps(v, ensure_ascii=False, indent=1)[:6000])
