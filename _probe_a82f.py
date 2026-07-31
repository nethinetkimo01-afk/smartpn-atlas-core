# -*- coding: utf-8 -*-
"""A8-2 探針 F：把「④(a) 在本機結構上跑不起來」的根因量化（供 STATUS 舉證）。唯讀。"""
import io
import os
import sqlite3
import sys
import tempfile

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

DB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), 'layout_sandbox_5401.db')
c = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
c.row_factory = sqlite3.Row
q = lambda s: c.execute(s).fetchone()[0]
print('DB =', DB)
print('ob_header 總列數            =', q('SELECT COUNT(*) FROM ob_header'))
print('ob_header.lean IS NULL 列數 =', q('SELECT COUNT(*) FROM ob_header WHERE lean IS NULL'))
print('ob_header.lean 非 NULL 列數 =', q('SELECT COUNT(*) FROM ob_header WHERE lean IS NOT NULL'))
print('ob_header.lean 相異值       =', [r[0] for r in c.execute('SELECT DISTINCT lean FROM ob_header')])
print('ob_articles 列數            =', q('SELECT COUNT(*) FROM ob_articles'))
print('ob_articles.model_id 非空   =', q('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL'))
print('model 列數                  =', q('SELECT COUNT(*) FROM model'))
print('ds02_fob 列數（derive 來源） =', q('SELECT COUNT(*) FROM ds02_fob'))
c.close()
