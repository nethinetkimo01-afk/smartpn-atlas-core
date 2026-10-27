# -*- coding: utf-8 -*-
"""第 5 批唯讀找出處(三):沙盒庫起一個沙盒站,看 GET /api/model/<id>/ie 一列長什麼樣、白名單欄有哪些。只印。
用法:python tools/pending_225_b05_peek3.py
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
import pending_225_b05_probe as B   # noqa: E402

stt = B.P13.state()
B.P13.mk_tools()
srv = B.P13.Srv(stt['root'], 5995, 'peek', src=stt['seed_db'])
try:
    mid, sid = stt['std']
    ed = B.P13.Client(srv, 'editor')
    st, d = ed.call('GET', '/api/model/%d/ie?segment=cutting&eolr=120&stage_id=%d' % (mid, sid))
    print('http', st, 'keys', list(d)[:20])
    z = (d.get('zones') or [{}])[0]
    print('zone keys', list(z)[:30])
    r = (z.get('rows') or [{}])[0]
    print('row keys', sorted(r))
    print('row', json.dumps(r, ensure_ascii=False, default=str)[:1500])
    CC = B.import_tool('cell_compare', dict(B.P13.tool_env(srv)))
    print('writable', CC.writable_fields())
    print('db cols', [x['name'] for x in B.q(srv.db, 'PRAGMA table_info(model_ie_process)')])
finally:
    srv.stop()
