# -*- coding: utf-8 -*-
"""第 12 批:看 seed 庫(唯讀)的 model_post_op、ie_process 欄位、ie_stage(只讀)。"""
import io
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
S = json.load(io.open(r'D:\smartpn-station\沙盒\redrun\b09\seed_base\b13_state.json', encoding='utf-8'))
c = sqlite3.connect('file:%s?mode=ro' % S['seed_db'].replace('\\', '/'), uri=True)
Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]   # noqa: E731
print('model_post_op cols', Q('PRAGMA table_info(model_post_op)'))
print('model_post_op std', Q('SELECT * FROM model_post_op WHERE model_id=?', S['std'][0]))
print('ie_process cols', [(r[1], r[3], r[4]) for r in Q('PRAGMA table_info(ie_process)')])
print('ie_stage for 100232', Q('SELECT * FROM ie_stage WHERE header_id=100232'))
print('ob_articles 100232', Q('SELECT header_id, art, model_id FROM ob_articles WHERE header_id=100232'))
