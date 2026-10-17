# -*- coding: utf-8 -*-
"""中樞裁示 20261014(二輪)一:admin 不得過【編輯 IE】閘(權限總表第 20 列 admin 不可、第 6 列 admin 不能改),與 C-1466 同一類。
逐處(引用 _can_edit_ie / _unit_allowed('ie_edit'|'import') 的端點):
  /api/ie/<hid>/can_edit  /api/ie/stages/<hid> POST  /api/ie/cell/save  add_row  delete_row  insert_row
  save_group  update_group  delete_group  /api/ie/import/apply  以及 /api/model/<id>/ie 回的 can_edit 旗標(畫面入口的依據)
三層:API 403 + 整庫逐表雜湊不變 + 畫面入口(can_edit=false → 畫面唯讀)。對照:editor 過、manager 403、viewer/agent 403。
紅向:test_admin_edit_gate_redproof.py 把 admin 放回去的複本 → 翻紅。"""
import hashlib
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.environ.get('ATLAS_FB_DIR') or os.path.join(ROOT, 'flask_backend')
PW = 'adm2026xyz'
RES = []


def ck(n, ok, d=''):
    RES.append((n, bool(ok)))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()
    if os.environ.get('RF_OBS'):   # 紅向框架:印出被測行為的觀測值(d;沒給 d 時記檢查結果本身)
        import json as _j
        print('RFOBS	' + _j.dumps([n, bool(ok), d if not (isinstance(d, str) and d == '') else bool(ok)], ensure_ascii=False, default=str))
        sys.stdout.flush()


P = os.path.join(tempfile.mkdtemp(prefix='admgate_'), 'x.db')
os.environ['ATLAS_DB'] = P
os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, FB)
import database as db  # noqa: E402
import migrate  # noqa: E402
db.DB_PATH = P
db.init_db()
_c = sqlite3.connect(P); migrate.apply_all(_c, verbose=False); _c.commit(); _c.close()
ROLES = [('adm', 'admin'), ('mgr', 'manager'), ('ed', 'data_entry'), ('vw', 'read_only'), ('ag', 'agent')]
for u, r in ROLES:
    assert db.create_user(u, u.upper(), r, PW).get('ok')
_c = sqlite3.connect(P); _c.execute('update sys_users set must_change_password=0'); _c.commit(); _c.close()
import app as A  # noqa: E402
A.app.config['TESTING'] = True


def q(sql, *a):
    c = sqlite3.connect(P)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def sess(u):
    cl = A.app.test_client()
    r = cl.post('/api/login', json={'username': u, 'password': PW})
    assert r.status_code == 200
    return cl


S = {u: sess(u) for u, _ in ROLES}
UID = {u: q('select id from sys_users where username=?', u)[0][0] for u, _ in ROLES}


def jj(r):
    return r.get_json(force=True, silent=True) or {}


def sig():
    c = sqlite3.connect(P)
    out = {}
    for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by 1").fetchall():
        if t.endswith('_log') or t in ('activity_log', 'sys_sessions'):
            continue
        h = hashlib.sha1()
        for r in c.execute('select * from "%s" order by rowid' % t):
            h.update(repr(r).encode('utf-8', 'replace'))
        out[t] = h.hexdigest()
    c.close()
    return out


mg, ed, ad = S['mgr'], S['ed'], S['adm']
M = jj(mg.post('/api/model/create', json={'model_key': 'AG-M1', 'display_name': 'g'}))['model_id']
HID = jj(mg.post('/api/model/%d/add_art' % M, json={'art': 'AG-A1', 'eolr': 60}))['header_id']
M2 = jj(mg.post('/api/model/create', json={'model_key': 'AG-M2', 'display_name': 'g2'}))['model_id']
HID2 = jj(mg.post('/api/model/%d/add_art' % M2, json={'art': 'AG-A2', 'eolr': 60}))['header_id']
assert jj(mg.post('/api/model/%d/assign' % M, json={'user_id': UID['ed']})).get('ok')
# 備註:舊 header 路的 add_row 現況對任何角色都回 400「table ie_process has no column named interlock_cut」(與角色無關的既存缺陷,見回報);
#   所以夾具改直接寫庫放一道工序與一個群組,角色閘的測試才有真目標。
_c = sqlite3.connect(P)
_c.execute("insert into ie_process(header_id,art,segment,zone,process_name,standard_time,stage_id) values(?,?,?,?,?,?,?)", (HID, 'AG-A1', 'cutting', '裁斷機', '工序1', 10, None))
CELL = _c.execute('select max(id) from ie_process').fetchone()[0]
_c.execute("insert into ie_process_group(header_id,segment,zone,process_ids,headcount) values(?,?,?,?,?)", (HID, 'cutting', '裁斷機', '[%d]' % CELL, 2))
GID = _c.execute('select max(id) from ie_process_group').fetchone()[0]
_c.commit(); _c.close()
ck('前置:夾具有一道工序與一個群組、header 派給 editor', bool(CELL) and bool(GID))
EP = [
    ('can_edit 旗標 GET', 'get', '/api/ie/%d/can_edit' % HID, None, 'flag'),
    ('stages POST', 'post', '/api/ie/stages/%d' % HID, {'stage_name': 'x'}, 'code'),
    ('cell/save', 'post', '/api/ie/cell/save', {'cell_id': CELL, 'field': 'process_name', 'value': 'hack'}, 'code'),
    ('cell/add_row', 'post', '/api/ie/cell/add_row', {'header_id': HID, 'segment': 'cutting', 'zone': '裁斷機', 'process_name': 'z'}, 'code'),
    ('cell/delete_row', 'post', '/api/ie/cell/delete_row', {'header_id': HID, 'cell_id': CELL, 'process_id': CELL, 'id': CELL}, 'code'),
    ('cell/insert_row', 'post', '/api/ie/cell/insert_row', {'header_id': HID, 'segment': 'cutting', 'zone': '裁斷機', 'after_process_id': CELL, 'process_name': 'y'}, 'code'),
    ('cell/save_group', 'post', '/api/ie/cell/save_group', {'header_id': HID, 'segment': 'cutting', 'zone': '裁斷機', 'process_ids': [CELL], 'cell_ids': [CELL], 'headcount': 2}, 'code'),
    ('cell/update_group', 'post', '/api/ie/cell/update_group', {'header_id': HID, 'group_id': GID, 'headcount': 3}, 'code'),
    ('cell/delete_group', 'post', '/api/ie/cell/delete_group', {'header_id': HID, 'group_id': GID}, 'code'),
    ('import/apply', 'post', '/api/ie/import/apply', {'target_header_id': HID, 'header_id': HID, 'source_header_id': HID2, 'segment': 'cutting', 'zone': '裁斷機', 'overwrite': True}, 'code'),
]
b4 = sig()
for name, m, path, body, kind in EP:
    r = getattr(ad, m)(path) if body is None else getattr(ad, m)(path, json=body)
    if kind == 'flag':
        ck('admin %s → can_edit=false' % name, r.status_code == 200 and jj(r).get('can_edit') is False, (r.status_code, jj(r)))
    else:
        ck('admin %s → 403' % name, r.status_code == 403, (r.status_code, r.data[:100]))
ck('三層②:admin 全部被擋後整庫逐表雜湊不變', sig() == b4, [k for k in b4 if sig().get(k) != b4[k]])
for u in ('vw', 'ag', 'mgr'):
    bad = []
    for name, m, path, body, kind in EP:
        if kind == 'flag':
            continue
        r = getattr(S[u], m)(path, json=body)
        if r.status_code != 403:
            bad.append((name, r.status_code))
    ck('對照:%s 打編輯端點全部 403' % u, not bad, bad)
okc = []
for name, m, path, body, kind in sorted(EP, key=lambda e: 'delete' in e[0]):   # 破壞性的放最後,免得先刪掉後面要用的目標
    if kind == 'flag':
        continue
    r = getattr(ed, m)(path, json=body)
    if r.status_code == 403:
        okc.append((name, jj(r).get('error')))
ck('對照:editor(派給他的表)沒有任何一個被 403', not okc, okc)
ck('對照:editor can_edit=true', jj(ed.get('/api/ie/%d/can_edit' % HID)).get('can_edit') is True)
r = ad.get('/api/model/%d/ie?eolr=60&segment=cutting' % M)
ck('三層③:admin 開編輯頁 → can_edit=false(畫面唯讀,不長出編輯入口)', r.status_code == 200 and jj(r).get('can_edit') is False, (r.status_code, jj(r).get('can_edit')))
r = ed.get('/api/model/%d/ie?eolr=60&segment=cutting' % M)
ck('對照:editor 開自己的編輯頁 → can_edit=true', jj(r).get('can_edit') is True, jj(r).get('can_edit'))
_ih = open(os.path.join(ROOT, 'ie_interface.html'), encoding='utf-8').read()
ck('三層③:舊總表頁 ie_interface.html 的「新增鞋型/新增 Model/Model 管理/批次移轉」四顆只在 manager 長出(admin 不長)',
   "if(CURRENT_USER.role === 'manager'){" in _ih and "if(['admin','manager'].includes(CURRENT_USER.role)){" + chr(10) + "      newBtn.style.display" not in _ih)
bad = [n for n, ok in RES if not ok]
print('\n共 %d 項,紅 %d' % (len(RES), len(bad)))
sys.exit(1 if bad else 0)
