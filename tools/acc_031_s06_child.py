# -*- coding: utf-8 -*-
"""acc_031_sample 第 6 段(§15-2)的子行程。環境:ATLAS_DB = 9_待刪 複本、ATLAS_ALLOW_FAULT_INJECT=1(只在這個子行程)。
用 Flask test_client(不開埠),印一行 JSON。"""
import inspect
import io
import json
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as db  # noqa: E402
import migrate  # noqa: E402
DBP = os.environ['ATLAS_DB']
c = sqlite3.connect(DBP)
migrate.apply_all(c, verbose=False)
c.commit()
c.close()
import app as A  # noqa: E402

PW = 'acc031-s06-pw'
out = {}
for u, r in (('s06_ed1', 'data_entry'), ('s06_ed2', 'data_entry'), ('s06_mgr', 'manager')):
    x = db.create_user(u, u, r, PW)
    assert x.get('ok'), x
c = sqlite3.connect(DBP)
mid, sid = c.execute('SELECT model_id, stage_id FROM model_ie_process GROUP BY model_id, stage_id ORDER BY COUNT(normal_time) DESC LIMIT 1').fetchone()
c.execute("UPDATE model SET model_key='ACC031-S06' WHERE id=?", (mid,))
c.commit()
uid = {r[0]: r[1] for r in c.execute("SELECT username, id FROM sys_users WHERE username LIKE 's06_%'")}
c.close()


def client(u):
    cl = A.app.test_client()
    r = cl.post('/api/login', json={'username': u, 'password': PW})
    assert r.status_code == 200, (u, r.status_code, r.get_data(as_text=True)[:200])
    return cl


m = client('s06_mgr')
for u in ('s06_ed1', 's06_ed2'):
    r = m.post('/api/model/%d/assign' % mid, json={'user_id': uid[u]})
    assert r.status_code == 200, r.get_data(as_text=True)[:200]
a, b = client('s06_ed1'), client('s06_ed2')
sh = a.get('/api/model/%d/ie?eolr=120&segment=cutting' % mid).get_json()
z = next(zz for zz in sh['zones'] if zz['rows'])
row = z['rows'][0]
v0 = row.get('row_version')
key = dict(eolr=120, segment='cutting', zone=z['zone'], seq=row['seq'], stage_id=sid)


def nt():
    cc = sqlite3.connect(DBP)
    v = cc.execute('SELECT normal_time FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment=? AND zone=? AND seq=?',
                   (mid, sid, 'cutting', z['zone'], row['seq'])).fetchone()
    cc.close()
    return v[0] if v else 'NO_ROW'


rb = b.put('/api/model/%d/ie_row' % mid, json=dict(key, normal_time=11.5, base_row_version=v0))
after_b = nt()
ra = a.put('/api/model/%d/ie_row' % mid, json=dict(key, normal_time=22.5, base_row_version=v0))
after_a = nt()
sh2 = a.get('/api/model/%d/ie?eolr=120&segment=cutting' % mid).get_json()
v1 = next(rr for zz in sh2['zones'] if zz['zone'] == z['zone'] for rr in zz['rows'] if rr['seq'] == row['seq']).get('row_version')
rc = a.put('/api/model/%d/ie_row' % mid, json=dict(key, normal_time=33.5, base_row_version=v1))
out['lock'] = {'row_version_0': v0, 'B': rb.status_code, 'after_B': after_b, 'A_old': ra.status_code, 'after_A_old': after_a,
               'A_new': rc.status_code, 'after_A_new': nt()}


def count_rows():
    cc = sqlite3.connect(DBP)
    v = cc.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND stage_id=?', (mid, sid)).fetchone()[0]
    cc.close()
    return v


mx = max(rr['seq'] for rr in z['rows'])
rows = [dict(eolr=120, segment='cutting', zone=z['zone'], seq=mx + 100 + i, normal_time=1.0 + i) for i in range(5)]
n0 = count_rows()
rf = a.post('/api/model/%d/ie_rows' % mid, json={'eolr': 120, 'segment': 'cutting', 'rows': rows, 'fault_at': 3, 'stage_id': sid})
n1 = count_rows()
rn = a.post('/api/model/%d/ie_rows' % mid, json={'eolr': 120, 'segment': 'cutting', 'rows': rows, 'stage_id': sid})
n2 = count_rows()
out['fault'] = {'n0': n0, 'fault_status': rf.status_code, 'n_after_fault': n1, 'normal_status': rn.status_code,
                'n_after_normal': n2, 'normal_body': rn.get_data(as_text=True)[:160]}

# ③ 15-2 表那 14 支:route + method 存在;method 打錯 ⇒ 405;閘逐字(反引號裡的函式名出現在 view 原始碼)
spec = io.open(os.environ['ACC_SPEC'], encoding='utf-8', errors='replace').read().split('\n')
s = next(i for i, ln in enumerate(spec) if ln.startswith('## 15-2 '))
tbl = []
prev_gate = ''
for ln in spec[s:s + 25]:
    m_ = re.match(r'^\| ★?`(/api/[^`]+)` \| \*?\*?([A-Z/]+)\*?\*? \| ([^|]*) \|', ln)
    if m_:
        g = m_.group(3).strip()
        if g.startswith('同上'):
            g = prev_gate + g[2:]
        else:
            prev_gate = g
        tbl.append((m_.group(1), m_.group(2), g))
rules = {}
for r_ in A.app.url_map.iter_rules():
    pat = re.sub(r'<(?:int:)?([a-z_]+)>', '<x>', r_.rule)
    rules.setdefault(pat, []).append(r_)
res = []
for path, meth, gate in tbl:
    pat = re.sub(r'<[a-z_]+>', '<x>', path)
    rs = rules.get(pat, [])
    have = set()
    srcs = ''
    for r_ in rs:
        have |= set(r_.methods or ())
        try:
            srcs += inspect.getsource(A.app.view_functions[r_.endpoint])
        except Exception:
            pass
    want = meth.split('/')
    exists = all(w in have for w in want)
    probe = path.replace('<id>', str(mid)).replace('<gid>', '999999')
    wrong = 'PATCH' if 'PATCH' not in have else 'PUT'
    st_wrong = a.open(probe, method=wrong).status_code if rs else None
    toks = re.findall(r'`([^`]+)`', gate)
    names = [re.sub(r'\(.*', '', t) for t in toks]
    gate_ok = all(n in srcs for n in names)
    res.append({'path': path, 'method': meth, 'exists': exists, 'wrong_method': wrong, 'wrong_status': st_wrong,
                'gate_tokens': names, 'gate_in_src': gate_ok})
out['table'] = res
fn = [r_.endpoint for r_ in A.app.url_map.iter_rules()]
out['reorder'] = [e for e in fn if re.search(r'reorder|resequence|move_row|sort', A.app.view_functions[e].__name__)]
print('ACC031_S06 ' + json.dumps(out, ensure_ascii=False, default=str))
