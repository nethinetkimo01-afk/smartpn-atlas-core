# -*- coding: utf-8 -*-
"""往來 045 第二項:9_待刪 第一層裡【沒進移動計畫】的每一項,列大小、建立日、修改日、為什麼留。只讀。"""
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
TD = os.path.join(DC, '9_待刪')
st = json.load(open(os.path.join(TD, '045_space_seg', 'state.json'), encoding='utf-8'))
c3 = set(st['plan']['C3'])
TODAY = time.strftime('%Y-%m-%d')
rows = []
for n in sorted(os.listdir(TD)):
    rel = os.path.join('9_待刪', n)
    if rel in c3:
        continue
    p = os.path.join(TD, n)
    s = os.stat(p)
    size, cnt, today_files = 0, 0, 0
    if os.path.isdir(p):
        for dp, dns, fns in os.walk(p):
            for f in fns:
                q = os.stat(os.path.join(dp, f))
                size += q.st_size
                cnt += 1
                today_files += time.strftime('%Y-%m-%d', time.localtime(q.st_mtime)) == TODAY
    else:
        size, cnt = s.st_size, 1
    rows.append((size, n, time.strftime('%Y-%m-%d %H:%M', time.localtime(s.st_ctime)),
                 time.strftime('%Y-%m-%d %H:%M', time.localtime(s.st_mtime)), cnt, today_files))
rows.sort(reverse=True)
print('留下 %d 項,合計 %.1f MB' % (len(rows), sum(r[0] for r in rows) / 1048576.0))
for r in rows[:40]:
    print('%9.1f MB  建 %s  改 %s  %5d 檔(今天改 %d)  %s' % (r[0] / 1048576.0, r[2], r[3], r[4], r[5], r[1]))
