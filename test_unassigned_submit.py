# -*- coding: utf-8 -*-
"""A-1(中樞 2026-10-13 10:15):沒被指派的 editor 不得送審/撤回——API 擋 403、畫面不渲染送審鈕,兩層都擋。
  一 API:未指派者 送審(model 路/header 路)、撤回 → 403,訊息指名「沒有分派給你」;被指派者照常 200
  二 還原:已被誤送審(用未指派者的名義寫進去的那一筆)→ 被指派的 editor 取消審核 → 草稿版解凍、可以再改
  三 畫面:真瀏覽器,未指派 editor 開編輯頁 → 送審鈕/取消審核鈕節點數 0;被指派 editor 看得到送審鈕
  四 紅向:整台服務拿掉已指派檢查(tools/_red_server.py nosubmitguard)→ 直打 API 又能送審(證明一的 403 不是永遠綠)
隔離:臨時庫 + 隔離 serve.py。  python test_unassigned_submit.py"""
import json as _j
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
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PW = 'usb2026xyz'
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
BASE_ROWS, RED_ROWS = [], []   # 紅向框架:未指派者送審那兩通的產品回應(正向 = 一-1/一-2 新庫第一、二通;紅向 = 四-1/四-2 同樣兩通)


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def q(P, sql, *a):
    c = sqlite3.connect(P)
    try:
        return c.execute(sql, a).fetchall()
    finally:
        c.close()


def build(P):
    os.environ['ATLAS_DB'] = P
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db
    import migrate
    db.DB_PATH = P
    db.init_db()
    c = sqlite3.connect(P); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)       # 被指派
    db.create_user('ed2', '李員工', 'data_entry', PW)      # 沒被指派
    M = db.create_model('USB-1', '送審鞋', 'mgr')['model_id']
    rA = db.add_art_to_model(M, 'USB-A', 60, 'mgr')
    h = rA['header_id']
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    assert db.assign_model_to_user(M, uid).get('ok')
    r = db.upsert_model_ie_row(M, 120, 'stitching', '電腦針車', 1, part_name='P1', normal_time=10, allowance_pct=10, user='ed')
    assert r.get('ok'), r
    return db, M, h, r.get('stage_id')


def start(P, red=''):
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    env = dict(os.environ, ATLAS_DB=P, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    cmd = [sys.executable, '-u', os.path.join(ROOT, 'tools', '_red_server.py'), red] if red else [sys.executable, '-u', 'serve.py']
    srv = subprocess.Popen(cmd, cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = 'http://127.0.0.1:%d' % port
    for _ in range(60):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=2); break
        except Exception:
            time.sleep(0.5)
    return srv, base


def login(base, u):
    rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': u, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, ck_, method, path, body=None):
    rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body or {}).encode(), headers={'Content-Type': 'application/json', 'Cookie': ck_})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode() or '{}')
    except urllib.error.HTTPError as ex:
        return ex.code, _j.loads(ex.read().decode() or '{}')


def stop(srv):
    srv.terminate()
    try:
        srv.wait(timeout=10)
    except Exception:
        srv.kill()


def pending(P, M):
    return q(P, "select count(*) from ie_review r join model_ie_stage s on 1=1 where 0")[0][0] if False else None


def main():
    P = os.path.join(tempfile.mkdtemp(prefix='usb_'), 'a.db')
    db, M, h, sid = build(P)
    srv, base = start(P)
    try:
        ed, ed2 = login(base, 'ed'), login(base, 'ed2')
        # 一 API
        st, j = call(base, ed2, 'POST', '/api/model/%d/review/submit' % M, {})
        BASE_ROWS.append(('submit.model', st == 403, (st, j.get('ok'))))
        ck('一-1 未指派 editor 送審(model 路)→ 403,訊息指名「沒有分派給你…送審」', st == 403 and '沒有分派給你' in j.get('error', '') and '送審' in j.get('error', ''), (st, j))
        st, j = call(base, ed2, 'POST', '/api/ie/review/submit', {'header_id': h, 'stage_id': sid})
        BASE_ROWS.append(('submit.header', st == 403, (st, j.get('ok'))))
        ck('一-2 未指派 editor 送審(header 路)→ 403', st == 403 and '沒有分派給你' in j.get('error', ''), (st, j))
        st, j = call(base, ed2, 'POST', '/api/model/%d/review/withdraw' % M, {})
        ck('一-3 未指派 editor 撤回送審 → 403', st == 403 and '撤回送審' in j.get('error', ''), (st, j))
        st, j = call(base, ed2, 'POST', '/api/ie/review/withdraw', {'header_id': h})
        ck('一-4 未指派 editor 撤回(header 路)→ 403', st == 403, (st, j))
        ck('一-5 被擋之後沒有任何送審紀錄', q(P, 'select count(*) from ie_review')[0][0] == 0, q(P, 'select count(*) from ie_review'))
        # 對照:被指派者照常
        st, j = call(base, ed, 'POST', '/api/model/%d/review/submit' % M, {})
        ck('一-6 對照:被指派 editor 送審 → 200', st == 200 and j.get('ok') is not False, (st, j))
        st, j = call(base, ed, 'POST', '/api/model/%d/review/withdraw' % M, {})
        ck('一-7 對照:被指派 editor 撤回 → 200', st == 200 and j.get('ok') is not False, (st, j))
        # 二 還原:模擬「已被誤送審」(以未指派者名義直接寫進去,等於修好之前發生過的事)
        r = db.submit_model_review(M, 'ed2')
        ck('二-0 前提:製造一筆「ed2 誤送審」(直接寫庫,繞過新的閘)', r.get('ok') is not False, r)
        st, j = call(base, ed, 'PUT', '/api/model/%d/ie_row' % M, {'eolr': 120, 'segment': 'stitching', 'zone': '電腦針車', 'seq': 1, 'normal_time': 11})
        ck('二-1 誤送審之後這一版被凍結:被指派的 ie 改不動(409/待審)', st == 409, (st, j))
        st, j = call(base, ed, 'POST', '/api/model/%d/review/withdraw' % M, {})
        ck('二-2 被指派的 editor 取消審核 → 200(還原)', st == 200 and j.get('ok') is not False, (st, j))
        st, j = call(base, ed, 'PUT', '/api/model/%d/ie_row' % M, {'eolr': 120, 'segment': 'stitching', 'zone': '電腦針車', 'seq': 1, 'normal_time': 12})
        ck('二-3 還原之後草稿版解凍,可以再改', st == 200 and j.get('ok') is not False, (st, j))
        ck('二-4 改的值真的存進去', q(P, "select normal_time from model_ie_process where model_id=? and seq=1 and zone='電腦針車'", M)[0][0] == 12.0)
        # 三 畫面
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            for user, expect in (('ed2', 0), ('ed', 1)):
                pg = br.new_context(viewport={'width': 1500, 'height': 1000}).new_page()
                pg.set_default_timeout(15000)
                pg.goto(base + '/login', wait_until='domcontentloaded')
                pg.locator('#username').fill(user); pg.locator('#password').fill(PW)
                pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
                pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=stitching' % M, wait_until='domcontentloaded'); pg.wait_for_timeout(3500)
                n = pg.locator('#btn-submit-review').count()
                w = pg.locator('#btn-withdraw-review').count()
                if expect == 0:
                    ck('三-1 未指派 editor 的編輯頁:送審鈕/取消審核鈕節點數 = 0(從 DOM 拿掉),並顯示「還沒有分派給你」', n == 0 and w == 0 and '分派給你' in (pg.locator('#assignbar').inner_text() if pg.locator('#assignbar').is_visible() else ''), (n, w))
                else:
                    ck('三-2 對照:被指派 editor 的編輯頁有送審鈕', n == 1 and pg.locator('#btn-submit-review').is_visible(), (n, w))
            br.close()
    finally:
        stop(srv)
    # 四 紅向
    P2 = os.path.join(tempfile.mkdtemp(prefix='usb2_'), 'b.db')
    db, M2, h2, sid2 = build(P2)
    srv, base = start(P2, red='nosubmitguard')
    try:
        ed2 = login(base, 'ed2')
        st, j = call(base, ed2, 'POST', '/api/model/%d/review/submit' % M2, {})
        RED_ROWS.append(('submit.model', st == 403, (st, j.get('ok'))))
        ck('四-1 紅向:拿掉已指派檢查 → 未指派 editor 直打又能送審(200)', st == 200 and j.get('ok') is not False, (st, j))
        st, j = call(base, ed2, 'POST', '/api/ie/review/submit', {'header_id': h2, 'stage_id': sid2})
        RED_ROWS.append(('submit.header', st == 403, (st, j.get('ok'))))
        ck('四-2 紅向:header 路也又能送(不是 403)', st != 403, (st, j))
    except Exception as ex:
        ck('四 紅向服務那一輪跑完沒中斷', False, repr(ex)[:200])
    finally:
        stop(srv)
    # 機制層在 _red_server.py:換不掉就 exit 97、服務起不來 → 該輪沒有觀測值 → 無效
    VS = []
    for nm, t in (('四-1 整台服務拿掉已指派檢查(nosubmitguard)→ model 路送審', 'submit.model'),
                  ('四-2 整台服務拿掉已指派檢查(nosubmitguard)→ header 路送審', 'submit.header')):
        v = RF.judge(nm, t, RF.observations(BASE_ROWS), RED_ROWS)
        VS.append(v)
        print('  ' + v.line())
        ck('紅向框架判有效:' + nm, v.counted, v.why)
    print('=' * 50)
    print('未指派不得送審:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary(VS))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
