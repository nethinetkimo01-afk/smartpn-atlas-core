# -*- coding: utf-8 -*-
"""C-1390 驗收(中樞 20261010_1620 條 9):ie_row 寫不存在的 post 組 → 422 + 指名缺組;不得 200、不得自動建組。
在庫複本的臨時服務上跑(不碰 5140 庫)。身分:被指派該 Model 的 editor。
  A. 沒有任何組的 Model:PUT ie_row 帶 post_marking_std=12.5 → 422、body 指名『印线/画线』、庫裡 model_post_op 仍 0 列、寬欄沒被寫入
  B. 同上走整批 POST ie_rows → 422(整批回滾,庫內零殘留)
  C. post_values 用不存在的 op_id → 422
  D. 先建組(manager/編輯者走 POST post_ops)再寫 → 200,值可讀回
  E. 清空(None)不存在的組 → 不擋(清空無害)
  F. 紅向:拿掉檢查(monkeypatch 成 no-op 的獨立伺服器)→ A 變回 200(證明斷言真的在測東西)
"""
import os, sys, json, time, shutil, sqlite3, subprocess, socket, urllib.request, urllib.error, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FB = os.path.join(ROOT, 'flask_backend')
PW = 'v422pass'
RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def call(base, path, ck_, method='GET', body=None):
    data = json.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, data=data, headers={'Content-Type': 'application/json', 'Cookie': ck_})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, json.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {'raw': raw[:200]}


def login(base, u):
    rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'},
                                data=json.dumps({'username': u, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def serve(db_path, disable_check=False):
    port = freeport()
    env = dict(os.environ, ATLAS_DB=db_path, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    if disable_check:
        # 紅向:啟動一個把檢查換成 no-op 的服務
        code = ("import database as d; d._post_group_check=lambda *a,**k: None; import runpy,sys; sys.argv=['serve.py']; runpy.run_path('serve.py', run_name='__main__')")
        p = subprocess.Popen([sys.executable, '-u', '-c', code], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    else:
        p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    base = 'http://127.0.0.1:%d' % port
    for _ in range(60):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=2); break
        except Exception:
            time.sleep(0.5)
    return p, base


def build_db(path):
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = path
    import database as db, migrate
    db.init_db()
    c = sqlite3.connect(path); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    m = db.create_model('V422-M', 'V422-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'V422-ART', eolr=120, user='mgr')
    c = sqlite3.connect(path)
    ed = c.execute("select id from sys_users where username='ed'").fetchone()[0]
    c.close()
    return m, ed


def run_cases(base, mid, ed_id, db_path, red=False):
    mgr = login(base, 'mgr')
    call(base, '/api/model/%d/assign' % mid, mgr, 'POST', {'user_id': ed_id})
    ed = login(base, 'ed')
    row = {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1, 'part_name': 'D1', 'layers_per_cut': 4,
           'qty_per_pair': 12, 'cut_per_hour': 300, 'interlock_cut': 1}

    def n_ops():
        c = sqlite3.connect(db_path); n = c.execute('select count(*) from model_post_op where model_id=?', (mid,)).fetchone()[0]; c.close(); return n

    def wide_val():
        c = sqlite3.connect(db_path)
        r = c.execute("select post_marking_std from model_ie_process where model_id=? and segment='cutting' and zone='裁斷機' and seq=1", (mid,)).fetchall()
        c.close(); return [x[0] for x in r]
    st, j = call(base, '/api/model/%d/ie_row' % mid, ed, 'PUT', dict(row, post_marking_std=12.5))
    if red:
        ck('F 紅向:檢查拿掉 → A 變回 HTTP 200(舊的說謊行為)', st == 200 and n_ops() == 0, 'st=%s' % st)
        return
    ck('A PUT ie_row 寫不存在的組 → 422', st == 422, 'st=%s body=%s' % (st, j))
    ck('A 指名缺哪一組(印线/画线)', '印线/画线' in (j.get('error') or '') and j.get('missing_post_group') == ['印线/画线'], j)
    ck('A 沒有自動建組(model_post_op 仍 0 列)', n_ops() == 0, n_ops())
    ck('A 寬欄沒有被寫入', all(v is None for v in wide_val()), wide_val())
    st, j = call(base, '/api/model/%d/ie_rows' % mid, ed, 'POST', {'eolr': 120, 'segment': 'cutting', 'rows': [dict(row, post_marking_std=9)]})
    ck('B 整批 POST ie_rows 寫不存在的組 → 422', st == 422 and j.get('missing_post_group'), 'st=%s %s' % (st, j))
    ck('B 整批回滾:庫內零殘留(沒有 D1 那道)', wide_val() == [] or all(v is None for v in wide_val()), wide_val())
    st, j = call(base, '/api/model/%d/ie_row' % mid, ed, 'PUT', dict(row, post_values=[{'op_id': 999999, 'std': 5}]))
    ck('C post_values 用不存在的 op_id → 422', st == 422 and j.get('missing_post_group'), 'st=%s %s' % (st, j))
    st, j = call(base, '/api/model/%d/ie_row' % mid, ed, 'PUT', dict(row, post_marking_std=None))
    ck('E 清空(None)不存在的組 → 不擋(200)', st == 200, 'st=%s %s' % (st, j))
    st, j = call(base, '/api/model/%d/post_ops' % mid, ed, 'POST', {'segment': 'cutting', 'zone': '裁斷機', 'name_zh': '印线/画线', 'legacy_key': 'post_marking'})
    ck('D 先建組(POST post_ops)成功', st in (200, 201), 'st=%s %s' % (st, j))
    c = sqlite3.connect(db_path)
    op = c.execute("select id from model_post_op where model_id=? and name_zh='印线/画线'", (mid,)).fetchone()
    c.close()
    st, j = call(base, '/api/model/%d/ie_row' % mid, ed, 'PUT', dict(row, post_values=[{'op_id': op[0], 'std': 12.5}] if op else []))
    ck('D 組建好後寫值 → 200', st == 200, 'st=%s %s' % (st, j))
    c = sqlite3.connect(db_path)
    v = c.execute('select std from model_ie_post_value v join model_ie_process p on p.id=v.row_id where p.model_id=? and v.post_op_id=?', (mid, op[0] if op else -1)).fetchone()
    c.close()
    ck('D 值可讀回 = 12.5', v and abs(v[0] - 12.5) < 1e-9, v)


tmp = tempfile.mkdtemp(prefix='v422_')
procs = []
try:
    db1 = os.path.join(tmp, 'a.db'); mid, ed_id = build_db(db1)
    p, base = serve(db1); procs.append(p)
    run_cases(base, mid, ed_id, db1)
    subprocess.run(['taskkill', '/PID', str(p.pid), '/F'], capture_output=True, creationflags=0x08000000)
    # 紅向:新庫 + 檢查拿掉
    for sfx in ('', '-shm', '-wal'):
        pass
    db2 = os.path.join(tmp, 'b.db')
    shutil.copyfile(db1, db2) if False else None
    sys.modules.pop('database', None); sys.modules.pop('migrate', None)
    mid2, ed2 = build_db(db2)
    p2, base2 = serve(db2, disable_check=True); procs.append(p2)
    run_cases(base2, mid2, ed2, db2, red=True)
finally:
    for pr in procs:
        subprocess.run(['taskkill', '/PID', str(pr.pid), '/F'], capture_output=True, creationflags=0x08000000)
    shutil.rmtree(tmp, ignore_errors=True)
print('=' * 50)
print('ie_row 422 驗收:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
