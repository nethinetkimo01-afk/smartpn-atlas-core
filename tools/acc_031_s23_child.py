# -*- coding: utf-8 -*-
"""acc_031_sample 第 23 段的子行程:同一顆庫、同一支碼,只把 Excel 拿掉(ATLAS_IE_SPEC_XLSX 指向不存在的檔)。
印一行 JSON:三支的結果,與【把 get_zone_cols 開頭那一道 ie_excel_ok() 守衛拿掉】之後 screen_cols 的欄數。"""
import inspect
import json
import os
import sqlite3
import sys
import textwrap

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as db  # noqa: E402

out = {'excel_ok': db.ie_excel_ok()}
g = db.get_zone_cols('cutting', '裁斷機')
s = db.screen_cols('cutting', '裁斷機')
out['get_zone_cols'] = None if g is None else len(g)
out['screen_cols'] = None if s is None else len(s)
c = sqlite3.connect(os.environ['ATLAS_DB'])
c.row_factory = sqlite3.Row
mid, sid = c.execute('SELECT model_id, stage_id FROM model_ie_process GROUP BY model_id, stage_id ORDER BY COUNT(*) DESC LIMIT 1').fetchone()
try:
    db._stage_cells(c, mid, 120, sid)
    out['stage_cells'] = '沒丟例外'
except Exception as e:
    out['stage_cells'] = '丟例外 %s' % type(e).__name__
src = textwrap.dedent(inspect.getsource(db.get_zone_cols))
guard = '    if not ie_excel_ok():\n        return None\n'
out['guard_found'] = src.count(guard)
if out['guard_found'] == 1:
    ns = db.__dict__
    exec(compile(src.replace(guard, ''), 'get_zone_cols_red', 'exec'), ns)
    s2 = db.screen_cols('cutting', '裁斷機')
    out['red_screen_cols'] = None if s2 is None else len(s2)
print('ACC031_S23 ' + json.dumps(out, ensure_ascii=False))
