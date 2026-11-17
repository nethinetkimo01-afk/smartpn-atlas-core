# -*- coding: utf-8 -*-
r"""WD-IE-01／驗收 A2-2／IE-O04：同一 ART 不得掛兩個以上 Model；第二掛當場擋並指名現掛 Model。

備查：`備查_WD-IE-01_ART不可掛兩Model_20261117.md` 閉集規則 1～2
（匯入 wipe＝IE-P09，本單不驗）。

跑法（隔離庫，不碰 5140）::

    cd D:\smartpn-mp-model-wt\flask_backend
    python tests\test_wd_ie_01_art_one_model.py
"""
from __future__ import print_function

import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'wd_ie_01_%d.db' % os.getpid())
PW = 'uitest2026'
R = []
EOLR = 60
# ART 名稱刻意不含 model_key 子字串，避免「KEY in error」假綠
ART = 'ZZ-WDIE01-X'
ART_H = 'ZZ-WDIE01-HTTP'
ART_B = 'ZZ-WDIE01-BONLY'
KEY_A = 'WDIE01-A'
KEY_B = 'WDIE01-B'
NAME_A = 'WDIE01-SHOE-A'
NAME_B = 'WDIE01-SHOE-B'


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    detail = '' if d in ('', None) else ('  <- %s' % (d if isinstance(d, str) else repr(d),))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, detail))
    return bool(ok)


def freeport():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def count_art(mid, art=ART):
    c = sqlite3.connect(WORK)
    n = c.execute(
        'SELECT COUNT(*) FROM ob_articles WHERE model_id=? AND UPPER(TRIM(art))=UPPER(TRIM(?))',
        (mid, art)).fetchone()[0]
    c.close()
    return n


def setup_db():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    ra = db.create_model(KEY_A, NAME_A, 'mgr')
    rb = db.create_model(KEY_B, NAME_B, 'mgr')
    assert ra.get('ok'), ra
    assert rb.get('ok'), rb
    return db, ra['model_id'], rb['model_id']


def main():
    print('=' * 88)
    print('WD-IE-01 ART 不可掛兩 Model　db=%s' % WORK)
    print('=' * 88)
    db, mid_a, mid_b = setup_db()

    # ── 規則 1～2：database 層 ──────────────────────────────────────────
    r1 = db.add_art_to_model(mid_a, ART, eolr=EOLR, user='mgr')
    ck('D1 掛到 Model A → ok', r1.get('ok') is True, r1)
    ck('D1b Model A 恰 1 列', count_art(mid_a) == 1, 'n=%s' % count_art(mid_a))

    r2 = db.add_art_to_model(mid_b, ART, eolr=EOLR, user='mgr')
    err = (r2.get('error') or '')
    cm = r2.get('current_model') or {}
    named = 'Model「%s」' % KEY_A
    ck('D2 再掛到 Model B → 擋',
       r2.get('ok') is False and r2.get('code') == 'ART_IN_OTHER_MODEL', r2)
    ck('D2b 訊息指名 Model A 的 model_key', named in err, err)
    ck('D2c current_model 指名 A',
       cm.get('model_id') == mid_a and cm.get('model_key') == KEY_A, cm)
    ck('D2d Model B 仍 0 列', count_art(mid_b) == 0, 'n=%s' % count_art(mid_b))
    ck('D2e Model A 仍恰 1 列', count_art(mid_a) == 1, 'n=%s' % count_art(mid_a))

    r3 = db.add_art_to_model(mid_a, ART, eolr=EOLR, user='mgr')
    ck('D3 同 Model 再掛 → 擋(ART_DUP_IN_MODEL 或 UNIQUE_DUP)',
       r3.get('ok') is False and r3.get('code') in ('ART_DUP_IN_MODEL', 'UNIQUE_DUP'), r3)

    # ── HTTP：/api/model/<id>/add_art → 409 + 指名 ──────────────────────
    port = freeport()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ck('H0 serve 起得來', wait_health(base), base)
        rq = urllib.request.Request(
            base + '/api/login', method='POST',
            headers={'Content-Type': 'application/json'},
            data=json.dumps({'username': 'mgr', 'password': PW}).encode())
        with urllib.request.urlopen(rq) as f:
            cookie = (f.getheader('Set-Cookie') or '').split(';')[0]
            j_l = json.loads(f.read().decode('utf-8'))
        ck('H1 login', bool(cookie) and j_l.get('ok') is True, {'cookie': cookie, 'body': j_l})

        def call(method, path, body=None):
            data = None if body is None else json.dumps(body).encode('utf-8')
            req = urllib.request.Request(
                base + path, data=data, method=method,
                headers={'Content-Type': 'application/json', 'Cookie': cookie})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                raw = e.read().decode('utf-8', errors='replace')
                try:
                    j = json.loads(raw)
                except Exception:
                    j = {'ok': False, 'error': raw}
                return e.code, j

        st1, j1 = call('POST', '/api/model/%d/add_art' % mid_a, {'art': ART_H, 'eolr': EOLR})
        ck('H2 POST add_art → Model A 200/ok', st1 == 200 and j1.get('ok') is True, (st1, j1))
        st2, j2 = call('POST', '/api/model/%d/add_art' % mid_b, {'art': ART_H, 'eolr': EOLR})
        err2 = (j2.get('error') or '')
        ck('H3 POST add_art → Model B 409', st2 == 409 and j2.get('ok') is False, (st2, j2))
        ck('H3b code=ART_IN_OTHER_MODEL', j2.get('code') == 'ART_IN_OTHER_MODEL', j2)
        ck('H3c 訊息指名 Model A', named in err2, err2)
        ck('H3d B 庫內無此 ART', count_art(mid_b, ART_H) == 0)

        st_seed, j_seed = call('POST', '/api/model/%d/add_art' % mid_b,
                               {'art': ART_B, 'eolr': EOLR})
        ck('H4 seed ART on B', st_seed == 200 and j_seed.get('ok') is True, (st_seed, j_seed))
        hid_b = j_seed.get('header_id')
        st3, j3 = call('POST', '/api/ie/add_art', {'art': ART_H, 'header_id': hid_b})
        ck('H5 /api/ie/add_art 跨 Model → 409',
           st3 == 409 and j3.get('code') == 'ART_IN_OTHER_MODEL', (st3, j3))
        ck('H5b 訊息指名 Model A', named in (j3.get('error') or ''), j3.get('error'))
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()

    bad = [n for n, ok in R if not ok]
    print('-' * 88)
    print('結果：%d 綠 / %d 紅' % (len(R) - len(bad), len(bad)))
    if bad:
        print('失敗：%s' % ', '.join(bad))
        return 1
    print('PASS vs 備查規則 1～2')
    return 0


if __name__ == '__main__':
    sys.exit(main())
