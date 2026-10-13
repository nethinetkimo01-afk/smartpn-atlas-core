import json as _j, os, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request, urllib.error
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\smartpn-mp-model-wt'
FB = os.path.join(ROOT, 'flask_backend')
P = os.path.join(tempfile.mkdtemp(prefix='gp_'), 'a.db')
os.environ['ATLAS_DB'] = P; os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, FB)
import database as db, migrate
db.init_db()
c = sqlite3.connect(P); migrate.apply_all(c, verbose=False); c.commit(); c.close()
PW = 'probe2026x'
db.create_user('mgr', '王經理', 'manager', PW)
db.create_user('ed', '陳員工', 'data_entry', PW)      # 未指派任何型體
db.create_user('ed2', '李員工', 'data_entry', PW)     # 指派了 M
M = db.create_model('GP-1', '探針鞋', 'mgr')['model_id']
rA = db.add_art_to_model(M, 'GP-ART-1', 60, 'mgr')
h = rA['header_id']
uid2 = sqlite3.connect(P).execute("select id from sys_users where username='ed2'").fetchone()[0]
print('assign ed2 ->', db.assign_model_to_user(M, uid2))
s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
env = dict(os.environ, ATLAS_DB=P, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
base = 'http://127.0.0.1:%d' % port
try:
    for _ in range(60):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=2); break
        except Exception:
            time.sleep(0.5)

    def login(u):
        rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': u, 'password': PW}).encode())
        with urllib.request.urlopen(rq) as f:
            return (f.getheader('Set-Cookie') or '').split(';')[0]

    def call(ck, method, path, body=None):
        rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body or {}).encode() if method != 'GET' else None, headers={'Content-Type': 'application/json', 'Cookie': ck})
        try:
            with urllib.request.urlopen(rq) as f:
                return f.status, _j.loads(f.read().decode() or '{}')
        except urllib.error.HTTPError as ex:
            try:
                return ex.code, _j.loads(ex.read().decode() or '{}')
            except Exception:
                return ex.code, {}
    ed, ed2 = login('ed'), login('ed2')
    # 先讓 ed2 開一張 IE 表(建 stage)
    st, j = call(ed2, 'GET', '/api/model/%d/ie?eolr=60&segment=cutting' % M)
    print('ed2 開表', st, str(j)[:80])
    tests = [
        ('PUT  ie_row  (對照:B 類,應 403)', 'PUT', '/api/model/%d/ie_row' % M, {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機', 'part_name': 'x', 'layers_per_cut': 4}),
        ('POST model/review/submit', 'POST', '/api/model/%d/review/submit' % M, {'eolr': 60}),
        ('POST model/review/withdraw', 'POST', '/api/model/%d/review/withdraw' % M, {}),
        ('POST ie/review/submit', 'POST', '/api/ie/review/submit', {'header_id': h, 'stage_id': 1}),
        ('POST ie/review/withdraw', 'POST', '/api/ie/review/withdraw', {'header_id': h}),
        ('POST ie/stages/delete', 'POST', '/api/ie/stages/%d/1/delete' % h, {}),
        ('POST ie/add_art', 'POST', '/api/ie/add_art', {'model_name': '探針鞋', 'art': 'GP-ART-X', 'eolr': 60}),
        ('POST model/add_art', 'POST', '/api/model/%d/add_art' % M, {'art': 'GP-ART-Y', 'eolr': 60}),
        ('POST ds03/save', 'POST', '/api/ds03/save', {}),
        ('DELETE ds03/delete', 'DELETE', '/api/ds03/delete', {}),
        ('POST ds03/add_art', 'POST', '/api/ds03/add_art', {}),
        ('POST lookup/add', 'POST', '/api/lookup/add', {}),
    ]
    for name, m, p, b in tests:
        a = call(ed, m, p, b)
        z = call(ed2, m, p, b)
        print('%-32s  ed(未指派)=%s %s | ed2(已指派)=%s %s' % (name, a[0], str(a[1].get('error', a[1].get('ok')))[:46], z[0], str(z[1].get('error', z[1].get('ok')))[:46]))
finally:
    srv.terminate()
