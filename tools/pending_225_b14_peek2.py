# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 14 批:只讀 —— 判定程式用到的每個 log 前綴各配到幾條、配到哪幾條(防空比對 / 誤配)。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b14')
NEED = {'assign': ['三', '五', '一-3', '一-', '二-', '二', '四'], 'pinbao': ['1a', '1b', '2a', '2b', '4a', '4b', '4c', '5b', '6b', '7', '8d', 'xlsx 未被修改'],
        'nosub': ['S1', 'S2', 'S3', 'U'], 'gshift': ['三', '五-c', '六-1', '紅向框架判有效'], 'gpe': ['三'],
        'pulled': ['一', '二', '三', '四-2'], 'pulled_b14': ['B14-①', 'B14-②', 'B14-③']}
for f, ps in NEED.items():
    names = [(l[0], l[2:].split('   ← ')[0].strip()) for l in io.open(os.path.join(BOX, 'p225_b14_%s.log' % f), encoding='utf-8', errors='replace') if l[:2] in ('✓ ', '✗ ')]
    for p in ps:
        hit = [n for n in names if n[1].startswith(p)]
        print('%s:%s => %d 條 %s' % (f, p, len(hit), ' | '.join(h[0] + h[1][:40] for h in hit)[:300]))
