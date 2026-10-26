# -*- coding: utf-8 -*-
"""第 12 批:看 5140 station.db(唯讀開)與 seed 庫裡有沒有【同時有移出(勾選)與總 MP】的樣本(只讀)。"""
import io
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
S = json.load(io.open(r'D:\smartpn-station\沙盒\redrun\b09\seed_base\b13_state.json', encoding='utf-8'))
for tag, p in (('5140', r'D:\smartpn-station\station.db'), ('seed', S['seed_db'])):
    c = sqlite3.connect('file:%s?mode=ro' % p.replace('\\', '/'), uri=True)
    Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]   # noqa: E731
    print('==', tag)
    print(' allocation_item 勾選列(月, 數)', Q('SELECT month, COUNT(*) FROM allocation_item WHERE is_checked=1 GROUP BY month'))
    print(' allocation_item 全部', Q('SELECT COUNT(*) FROM allocation_item'))
    print(' model 有任一段 MP 的', Q('SELECT COUNT(*) FROM model WHERE cutting_mp IS NOT NULL OR stitching_mp IS NOT NULL OR assembly_mp IS NOT NULL'))
    print(' 同時有勾選移出與 Model MP 的 ART 數', Q('SELECT COUNT(DISTINCT ai.art) FROM allocation_item ai JOIN ob_articles oa ON oa.art=ai.art JOIN model m ON m.id=oa.model_id '
                                             'WHERE ai.is_checked=1 AND (m.cutting_mp IS NOT NULL OR m.stitching_mp IS NOT NULL OR m.assembly_mp IS NOT NULL)'))
    print(' ie_process 列', Q('SELECT COUNT(*) FROM ie_process'), ' ds04_orders', Q('SELECT COUNT(*) FROM ds04_orders'))
    c.close()
