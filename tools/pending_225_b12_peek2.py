# -*- coding: utf-8 -*-
"""只讀:第 12 批 ui 落檔的連刀選項字(三個語言狀態)與 verify 拿到的健康頁鍵。"""
import io, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
d = json.load(io.open(r'D:\smartpn-station\沙盒\p225\b12\b12_ui.json', encoding='utf-8'))
c = d['補量']['cutting / Model 47']
for k in ('zh', 'vi', 'zh2'):
    print(k, c[k]['連刀選項字'])
h = d['verify_vi_headers'].get('health') or {}
print('health 鍵', sorted(h.keys()), 'commit', h.get('commit'), 'build', h.get('build'), 'started_at', h.get('started_at'), 'db_file', h.get('db_file'))
