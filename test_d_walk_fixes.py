# -*- coding: utf-8 -*-
"""中樞裁示 20261014 一:走查缺陷 D-1 D-2 D-3 D-4 D-5 D-9 的逐項實測(隔離臨時庫,Flask test_client,不碰 5140)。
  D-1 匯出:五個角色都 200 且是可開啟的 xlsx(含真資料格)
  D-2 刪還有 ART 的 Model:非 2xx(409),庫不變;刪空 Model 200;不存在 404
  D-3 manager 讀非送審版:200 且內容就是被指名的那一版(不再 403、不再被釘版)
  D-4 admin 更新鍵:API 403;manager 不是 403;畫面程式不再讓 admin 長出「更新」
  D-5 admin 過 manager 閘:建/改/刪 Model、掛 ART、移轉、指派、五個檔案匯入 → 全 403 且整庫不變;
      對照組 manager 過閘、editor 可掛 ART、viewer/agent 不可
  D-9 刪道連動清 model_ie_row_actual / model_ie_post_actual(同交易),逐格比對:他道的格一格不動
紅向:環境變數 ATLAS_FB_DIR 指到「被改回舊行為的 flask_backend 複本」→ 對應項必翻紅(由 test_d_walk_fixes_redproof.py 跑)。
  python test_d_walk_fixes.py"""
import io
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.environ.get('ATLAS_FB_DIR') or os.path.join(ROOT, 'flask_backend')
HTML = os.environ.get('ATLAS_HTML_DIR') or ROOT   # 紅向用:畫面檔改回舊行為的複本
PW = 'dwalk2026xyz'
SEG, ZONE = 'stitching', '電腦針車'
RES = []


def ck(n, ok, d=''):
    RES.append((n, bool(ok)))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()
    if os.environ.get('RF_OBS'):   # 紅向框架:印出被測行為的觀測值(d;沒給 d 時記檢查結果本身)
        import json as _j
        print('RFOBS	' + _j.dumps([n, bool(ok), d if not (isinstance(d, str) and d == '') else bool(ok)], ensure_ascii=False, default=str))
        sys.stdout.flush()


P = os.path.join(tempfile.mkdtemp(prefix='dwalk_'), 'x.db')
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
    assert db.create_user(u, u.upper(), r, PW).get('ok'), u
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
    c = A.app.test_client()
    r = c.post('/api/login', json={'username': u, 'password': PW})
    assert r.status_code == 200, (u, r.status_code, r.data[:100])
    return c


S = {u: sess(u) for u, _ in ROLES}
UID = {u: q('select id from sys_users where username=?', u)[0][0] for u, _ in ROLES}


def jj(r):
    try:
        return r.get_json(force=True, silent=True) or {}
    except Exception:
        return {}


def sig():
    """整庫逐表內容雜湊(排除 *_log),證明被擋的那一下沒改到資料庫。"""
    import hashlib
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


# ── 共用資料:一個有 ART、有版本、有道的 Model ───────────────────────────────
mg, ed = S['mgr'], S['ed']
M = jj(mg.post('/api/model/create', json={'model_key': 'DW-M1', 'display_name': '走查鞋'}))['model_id']
ra = jj(mg.post('/api/model/%d/add_art' % M, json={'art': 'DW-ART-1', 'eolr': 60}))
HID = ra['header_id']
assert jj(mg.post('/api/model/%d/assign' % M, json={'user_id': UID['ed']})).get('ok')
SID = None
for i in range(1, 6):
    b = {'eolr': 60, 'segment': SEG, 'zone': ZONE, 'seq': i, 'part_name': 'P%d' % i, 'normal_time': 10 + i, 'allowance_pct': 10, 'actual_operators': 1}
    if SID:
        b['stage_id'] = SID
    j = jj(ed.put('/api/model/%d/ie_row' % M, json=b))
    SID = SID or j.get('stage_id')
assert SID
db.save_ie_sheet_data(HID, [('Cutting', 1, 1, 'D1測試格', None), ('Cutting', 2, 3, 42, None), ('Assembly 1', 1, 1, 'X', None)])

# ── D-1 匯出 ────────────────────────────────────────────────────────────────
import openpyxl  # noqa: E402
for u, role in ROLES:
    r = S[u].get('/api/ie/export/%d' % HID)
    ok = r.status_code == 200
    d = ''
    if ok:
        try:
            wb = openpyxl.load_workbook(io.BytesIO(r.data))
            ok = 'Cutting' in wb.sheetnames and wb['Cutting'].cell(1, 1).value == 'D1測試格' and str(wb['Cutting'].cell(2, 3).value) == '42' and 'MP 彙總' in wb.sheetnames
            d = wb.sheetnames
        except Exception as e:
            ok = False
            d = repr(e)
    else:
        d = (r.status_code, r.data[:120])
    ck('D-1 匯出 %s(%s) → 200 且是含真資料格的 xlsx' % (u, role), ok, d)
HID2 = jj(mg.post('/api/model/%d/add_art' % M, json={'art': 'DW-ART-2', 'eolr': 120})).get('header_id')
r = ed.get('/api/ie/export/%d' % (HID2 or HID))
ck('D-1 沒有明細資料的表也能匯出(200)', r.status_code == 200, (r.status_code, r.data[:100]))

# ── D-3 manager 讀非送審版 ──────────────────────────────────────────────────
sid2 = jj(ed.post('/api/model/%d/ie_stages' % M, json={'stage_name': 'v2草稿', 'eolr': 60, 'source_stage_id': SID})).get('stage_id')
ed.post('/api/model/%d/review/submit' % M, json={'eolr': 60, 'stage_id': SID})
r = mg.get('/api/model/%d/ie?eolr=60&segment=%s&stage_id=%s' % (M, SEG, sid2))
j = jj(r)
ck('D-3 manager 指名讀非送審版(草稿)→ 200', r.status_code == 200, (r.status_code, j.get('error')))
ck('D-3 回的就是被指名的那一版(stage_id 一致,不被釘回送審版)', str(j.get('stage_id')) == str(sid2), (j.get('stage_id'), sid2))
ck('D-3 內容有道(編輯頁不再空白)', bool(j.get('zones') or j.get('rows') or j.get('rows_by_zone') or len(str(j)) > 400), str(j)[:200])
r2 = mg.get('/api/model/%d/ie?eolr=60&segment=%s&stage_id=%s' % (M, SEG, SID))
ck('D-3 manager 讀送審版也是 200', r2.status_code == 200, r2.status_code)

# ── D-4 admin 更新鍵 ────────────────────────────────────────────────────────
_sc = S['adm'].get('/api/update/status').status_code
ck('D-4 admin 打 /api/update/status → 403', _sc == 403, _sc)
ck('D-4 manager 打 /api/update/status 不是 403', S['mgr'].get('/api/update/status').status_code != 403)
for u in ('ed', 'vw', 'ag'):
    ck('D-4 %s 打 /api/update/status → 403' % u, S[u].get('/api/update/status').status_code == 403)
html = open(os.path.join(HTML, 'ie_list.html'), encoding='utf-8').read()
ck("D-4 畫面:initUpdateKey 只放 manager(admin 不長出「更新」)", "if(!ME || ME.role!=='manager') return;   // D-4" in html and "(ME.role!=='manager' && ME.role!=='admin')) return;\n  if(document.getElementById('updwrap'))" not in html)

# ── D-5 admin 過 manager 的閘 ───────────────────────────────────────────────
ad = S['adm']
M_SPARE = jj(mg.post('/api/model/create', json={'model_key': 'DW-M2', 'display_name': '備用'}))['model_id']
before = sig()
attempts = [
    ('建 Model', 'post', '/api/model/create', {'model_key': 'DW-X', 'display_name': 'x'}),
    ('改 Model', 'put', '/api/model/%d' % M_SPARE, {'model_key': 'DW-M2b'}),
    ('掛 ART(model 路)', 'post', '/api/model/%d/add_art' % M_SPARE, {'art': 'DW-ART-9', 'eolr': 60}),
    ('掛 ART(ie 路)', 'post', '/api/ie/add_art', {'header_id': HID, 'art': 'DW-ART-8'}),
    ('移轉 ART', 'post', '/api/ie/transfer_art', {'items': [{'art': 'DW-ART-1', 'header_id': HID}], 'to_model_id': M_SPARE}),
    ('指派(model 路)', 'post', '/api/model/%d/assign' % M, {'user_id': UID['ed']}),
    ('指派(ie 路)', 'post', '/api/ie/%d/assign' % HID, {'user_id': UID['ed']}),
    ('刪 Model', 'delete', '/api/model/%d' % M_SPARE, None),
    ('匯入 ds01', 'post', '/api/ds01/upload', {}),
    ('匯入 ds02', 'post', '/api/ds02/upload', {}),
    ('匯入 ds04', 'post', '/api/ds04/import', {}),
    ('匯入 bianche', 'post', '/api/bianche/import_manual', {}),
    ('匯入 corrections', 'post', '/api/result/import_corrections', {}),
]
for name, m, path, body in attempts:
    r = getattr(ad, m)(path, json=body) if body is not None else getattr(ad, m)(path)
    ck('D-5 admin %s → 403' % name, r.status_code == 403, (r.status_code, r.data[:100]))
ck('D-5 admin 全部被擋後整庫逐表雜湊不變', sig() == before, [k for k in before if sig().get(k) != before[k]])
# 對照組:manager 過閘(同一批端點不是 403)
for name, m, path, body in [a for a in attempts if a[0] in ('匯入 ds01', '匯入 ds02', '匯入 ds04', '匯入 bianche', '匯入 corrections')]:
    r = getattr(mg, m)(path, json=body)
    ck('D-5 對照:manager %s 不是 403' % name, r.status_code != 403, r.status_code)
r = mg.post('/api/model/create', json={'model_key': 'DW-OK', 'display_name': 'ok'})
ck('D-5 對照:manager 建 Model → 200 且庫真的多一筆', r.status_code == 200 and q("select count(*) from model where model_key='DW-OK'")[0][0] == 1, (r.status_code, jj(r)))
ck('D-5 對照:manager 掛 ART → 200', mg.post('/api/model/%d/add_art' % M_SPARE, json={'art': 'DW-ART-7', 'eolr': 60}).status_code == 200)
ck('D-5 對照:editor 掛 ART → 200(F-028)', ed.post('/api/model/%d/add_art' % M_SPARE, json={'art': 'DW-ART-6', 'eolr': 60}).status_code == 200)
for u in ('vw', 'ag'):
    ck('D-5 對照:%s 掛 ART → 403' % u, S[u].post('/api/model/%d/add_art' % M_SPARE, json={'art': 'DW-ART-5', 'eolr': 60}).status_code == 403)
ck('D-5 對照:editor 建 Model → 403', ed.post('/api/model/create', json={'model_key': 'DW-E', 'display_name': 'e'}).status_code == 403)
shtml = open(os.path.join(HTML, 'ie_list.html'), encoding='utf-8').read()
mhtml = open(os.path.join(HTML, 'models.html'), encoding='utf-8').read()
ck("D-5 畫面:「新增鞋型」與右鍵建/指派/移轉只給 manager,models.html 的改刪掛鍵也只給 manager",
   "CAN_MODEL_WRITE = ()=>ME.role==='manager'" in shtml and "$('btn-new-shoe').style.display = CAN_MODEL_WRITE()" in shtml
   and "const CAN_MANAGE = AtlasRoleUI.role()==='manager'" in mhtml)

# ── D-2 回應碼說謊 ──────────────────────────────────────────────────────────
nm = jj(mg.post('/api/model/create', json={'model_key': 'DW-M3', 'display_name': 'D2'}))['model_id']
mg.post('/api/model/%d/add_art' % nm, json={'art': 'DW-ART-D2', 'eolr': 60})
b4 = sig()
r = mg.delete('/api/model/%d' % nm)
ck('D-2 刪還有 ART 的 Model → 非 2xx(409)', r.status_code == 409 and jj(r).get('ok') is False, (r.status_code, jj(r)))
ck('D-2 被擋後 Model 還在、庫不變', sig() == b4 and q('select count(*) from model where id=?', nm)[0][0] == 1)
em = jj(mg.post('/api/model/create', json={'model_key': 'DW-M4', 'display_name': 'empty'}))['model_id']
r = mg.delete('/api/model/%d' % em)
ck('D-2 刪空 Model → 200 且真的刪了', r.status_code == 200 and jj(r).get('ok') is True and q('select count(*) from model where id=?', em)[0][0] == 0, (r.status_code, jj(r)))
r = mg.delete('/api/model/999999')
ck('D-2 刪不存在的 Model → 404', r.status_code == 404, (r.status_code, jj(r)))

# ── D-9 刪道連動清兩張實際人數表(逐格比對) ─────────────────────────────────
M9 = jj(mg.post('/api/model/create', json={'model_key': 'DW-M9', 'display_name': 'D9'}))['model_id']
mg.post('/api/model/%d/add_art' % M9, json={'art': 'DW-ART-D9', 'eolr': 60})
mg.post('/api/model/%d/assign' % M9, json={'user_id': UID['ed']})
S9 = None
for i in range(1, 6):
    b = {'eolr': 60, 'segment': SEG, 'zone': ZONE, 'seq': i, 'part_name': 'Q%d' % i, 'normal_time': 10, 'allowance_pct': 10, 'actual_operators': 1}
    if S9:
        b['stage_id'] = S9
    _j = jj(ed.put('/api/model/%d/ie_row' % M9, json=b))
    S9 = S9 or _j.get('stage_id')
rows = q('select id, seq, eolr from model_ie_process where model_id=? and stage_id=? order by seq, eolr', M9, S9)
c = sqlite3.connect(P)
for rid, seq, e in rows:
    c.execute('insert or replace into model_ie_row_actual(row_id,eolr,actual_operators,updated_by) values(?,?,?,?)', (rid, e, seq + 0.5, 'ed'))
    c.execute('insert or replace into model_ie_post_actual(row_id,post_op_id,legacy_key,eolr,act,updated_by) values(?,?,?,?,?,?)', (rid, 0, 'k%d' % seq, e, seq + 0.25, 'ed'))
c.commit(); c.close()
gone = [rid for rid, seq, e in rows if seq == 3]
keep = [rid for rid, seq, e in rows if seq != 3]


def cells(ids):
    if not ids:
        return []
    ph = ','.join('?' * len(ids))
    return (q('select row_id,eolr,actual_operators,updated_by from model_ie_row_actual where row_id in (%s) order by row_id,eolr' % ph, *ids),
            q('select row_id,post_op_id,legacy_key,eolr,act,updated_by from model_ie_post_actual where row_id in (%s) order by row_id,eolr' % ph, *ids))


keep_before = cells(keep)
ck('D-9 前置:被刪那道的 row_actual/post_actual 刪前真的有格(斷言 X 真的發生)', gone and len(cells(gone)[0]) >= 1 and len(cells(gone)[1]) >= 1, cells(gone))
r = ed.delete('/api/model/%d/ie_row' % M9, json={'eolr': 60, 'segment': SEG, 'zone': ZONE, 'seq': 3, 'stage_id': S9})
ck('D-9 刪道成功(200,deleted ≥ 1)', r.status_code == 200 and jj(r).get('deleted', 0) >= 1, (r.status_code, jj(r)))
ck('D-9 被刪那道的 row_actual 一格不留', cells(gone)[0] == [], cells(gone)[0])
ck('D-9 被刪那道的 post_actual 一格不留', cells(gone)[1] == [], cells(gone)[1])
ck('D-9 逐格比對:其他道(列 id 不變)的兩張表每一格刪前刪後完全相同', cells(keep) == keep_before, (cells(keep), keep_before))
orph = q('select count(*) from model_ie_row_actual where row_id not in (select id from model_ie_process)')[0][0] + \
       q('select count(*) from model_ie_post_actual where row_id not in (select id from model_ie_process)')[0][0]
ck('D-9 整庫兩張表孤兒 = 0', orph == 0, orph)

bad = [n for n, ok in RES if not ok]
print('\n共 %d 項,紅 %d' % (len(RES), len(bad)))
sys.exit(1 if bad else 0)
