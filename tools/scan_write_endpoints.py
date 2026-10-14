# -*- coding: utf-8 -*-
"""全樹寫入端點權限掃描(中樞 20261014 三輪 一):列出所有 POST/PUT/PATCH/DELETE 端點,
靜態:函式本體前段出現的 _require_* / _can_edit_ie / _unit_allowed* 等閘;
動態(隔離臨時庫,五個角色真登入,空 body):每個角色是否被角色閘擋(401/403)。
輸出 JSON:tools/_write_endpoints.json。不碰任何正式庫。 python tools/scan_write_endpoints.py [--skip-dynamic]"""
import ast, json, os, re, sqlite3, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FB = os.path.join(ROOT, 'flask_backend')
WRITE = {'POST', 'PUT', 'PATCH', 'DELETE'}
DANGER = re.compile(r'/api/logout|/api/login|restore|update/apply|/restart|shutdown|update/run|self_update|backup/run|nightly|swap|first_boot|/system/(update|restart|stop)')

src = open(os.path.join(FB, 'app.py'), encoding='utf-8').read()
tree = ast.parse(src)
lines = src.split('\n')
static = {}
for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
    routes = []
    for d in fn.decorator_list:
        if isinstance(d, ast.Call) and getattr(d.func, 'attr', '') == 'route':
            path = d.args[0].value if d.args and isinstance(d.args[0], ast.Constant) else None
            meths = ['GET']
            for kw in d.keywords:
                if kw.arg == 'methods':
                    meths = [e.value for e in kw.value.elts]
            routes.append((path, meths))
    if not routes:
        continue
    body = '\n'.join(l for l in lines[fn.lineno - 1:min(fn.end_lineno, fn.lineno + 80)] if not l.strip().startswith('#'))
    guards = sorted(set(re.findall(r'(_require_[a-z_]+|_can_edit_ie|_unit_allowed_edit|_unit_allowed|_matrix_block|_header_exists|_ie_locked_only)\(', body)))
    for path, meths in routes:
        static[(path, fn.name)] = (meths, guards, fn.lineno)
rows = []
for (path, fname), (meths, guards, ln) in sorted(static.items(), key=lambda x: x[1][2]):
    w = [m for m in meths if m in WRITE]
    if w:
        rows.append({'path': path, 'func': fname, 'line': ln, 'methods': w, 'static_guards': guards})
# 偽列:更新鍵的閘(_require_updater)寫入端點 api_update_apply/system_update 是危險端點不實打,改探同一支閘的唯讀 GET /api/update/status
rows.append({'path': '/api/update/status', 'func': '_probe_update_status', 'line': 0, 'methods': ['GET'], 'static_guards': ['_require_updater']})
print('寫入端點(去重前,以 route×func;含 1 列探針):', len(rows))
if '--skip-dynamic' not in sys.argv:
    PW = 'scanpw2026xyz'
    P = os.path.join(tempfile.mkdtemp(prefix='wscan_'), 'x.db')
    os.environ['ATLAS_DB'] = P; os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db, migrate
    db.DB_PATH = P; db.init_db()
    c = sqlite3.connect(P); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    ROLES = [('adm', 'admin'), ('mgr', 'manager'), ('ed', 'data_entry'), ('vw', 'read_only'), ('ag', 'agent')]
    for u, r in ROLES:
        assert db.create_user(u, u.upper(), r, PW).get('ok')
    c = sqlite3.connect(P); c.execute('update sys_users set must_change_password=0'); c.commit(); c.close()
    import app as A
    A.app.config['TESTING'] = True
    cls = {}
    for u, _ in ROLES:
        cl = A.app.test_client(); assert cl.post('/api/login', json={'username': u, 'password': PW}).status_code == 200; cls[u] = cl
    mg = cls['mgr']
    uid = {u: sqlite3.connect(P).execute('select id from sys_users where username=?', (u,)).fetchone()[0] for u, _ in ROLES}
    CNT = [0]
    def fresh():
        """每支端點一組全新的 Model + header(editor 已派),破壞性的端點(刪 header/刪 Model)才不會讓後面的探測打到不存在的目標。"""
        CNT[0] += 1
        m = mg.post('/api/model/create', json={'model_key': 'WS-M%d' % CNT[0], 'display_name': 'w'}).get_json()['model_id']
        h = mg.post('/api/model/%d/add_art' % m, json={'art': 'WS-A%d' % CNT[0], 'eolr': 60}).get_json()['header_id']
        assert mg.post('/api/model/%d/assign' % m, json={'user_id': uid['ed']}).get_json().get('ok')
        return m, h
    import hashlib
    def sig():
        c = sqlite3.connect(P); out = {}
        for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by 1").fetchall():
            if t.endswith('_log') or t in ('activity_log', 'sys_sessions'):
                continue
            h = hashlib.sha1()
            for r in c.execute('select * from "%s" order by rowid' % t):
                h.update(repr(r).encode('utf-8', 'replace'))
            out[t] = h.hexdigest()
        c.close(); return out
    def build(path, m, h):
        q = re.sub(r'<int:(\w*(header|hid)\w*)>', str(h), path)
        q = re.sub(r'<int:(\w*model\w*)>', str(m), q)
        q = re.sub(r'<int:\w+>', '1', q)
        return re.sub(r'<[a-z]+:\w+>|<\w+>', '1', q)
    for rw in rows:
        path = rw['path']
        rw['probe_path'] = build(path, 0, 0)
        if DANGER.search(path):
            rw['dynamic'] = 'SKIPPED(危險/會話端點,只讀碼判)'
            continue
        res = {}
        for u, _ in ROLES:
            m_, h_ = fresh()     # 每個角色一組全新目標:前一個角色若把目標刪了,不會影響下一個角色的結果
            p = build(path, m_, h_)
            st = []
            b4 = sig()
            for m in rw['methods']:
                try:
                    st.append(getattr(cls[u], m.lower())(p, json={}).status_code)
                except Exception as e:
                    st.append('ERR:' + type(e).__name__)
            res[u] = st
            if all(x in (401, 403) for x in st):
                rw.setdefault('db_changed_when_blocked', {})[u] = (sig() != b4)
        rw['dynamic'] = res
    json.dump(rows, open(os.path.join(ROOT, 'tools', '_write_endpoints.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
else:
    json.dump(rows, open(os.path.join(ROOT, 'tools', '_write_endpoints.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('done')
