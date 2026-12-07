"""Dry: sys_users manager/admin bridge into allocation _current_user.

Skips cleanly when Flask is not installed in the runner env.
Does NOT touch tip `_closed_endpoint`.

Run from repo root:
  PYTHONUTF8=1 python3 flask_backend/tests/test_alloc_sys_bridge.py
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
os.chdir(ROOT)


def main():
    import importlib
    import database as db

    fd, db_path = tempfile.mkstemp(suffix='.db', prefix='atlas_alloc_bridge_')
    os.close(fd)
    os.environ['ATLAS_DB'] = db_path
    importlib.reload(db)
    db.init_db()

    out = db.create_user('mgrbridge', 'Mgr Bridge', 'manager', 'x')
    assert out.get('ok'), out
    conn = db.get_conn()
    try:
        uid = conn.execute(
            "SELECT id FROM sys_users WHERE username='mgrbridge'").fetchone()[0]
    finally:
        conn.close()

    try:
        import app as flask_app
        importlib.reload(flask_app)
    except ImportError as e:
        print(f'SKIP: cannot import app ({e})')
        try:
            os.remove(db_path)
        except OSError:
            pass
        return 0
    client = flask_app.app.test_client()

    with client.session_transaction() as sess:
        sess.clear()
    r = client.get('/api/allocation/me')
    assert r.status_code == 200
    body = r.get_json()
    assert body.get('user') is None, body
    print('  OK no session → user=null')

    with client.session_transaction() as sess:
        sess.clear()
        sess['user_id'] = uid
    r = client.get('/api/allocation/me')
    assert r.status_code == 200
    body = r.get_json()
    u = body.get('user')
    assert u and u.get('role') == 'admin', body
    assert u.get('username') == 'mgrbridge', body
    print(f'  OK manager bridge → role={u["role"]} username={u["username"]}')

    r = client.post('/api/allocation/prefill', json={'month': '6.2026'})
    assert r.status_code == 200, (r.status_code, r.get_json())
    body = r.get_json()
    assert body.get('ok') is True, body
    print(f'  OK prefill via bridge status=200 ok={body.get("ok")} inserted={body.get("inserted")}')

    print('PASS: alloc sys bridge')
    try:
        os.remove(db_path)
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
