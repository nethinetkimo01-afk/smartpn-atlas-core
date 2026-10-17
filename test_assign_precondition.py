# -*- coding: utf-8 -*-
"""指派前置條件:Model 或 ART 為空 → 不可指派(規格書修正單_20261012_指派前置條件_無Model或ART不可指派;Jim 2026-10-12 15:10)。
  一 函式層:Model 空(空白鍵 / 未歸屬 ART)→ 擋,指名缺 Model;Model 底下沒 ART → 擋,指名缺 ART;兩者皆有 → 照常指派;被擋後沒有留下任何指派
  二 API 層:直呼 → 422(不是 200),body 指名缺哪一項;合格 → 200
  三 畫面層:真瀏覽器,manager 在列表頁對 Model 為空的列按右鍵 → 指派入口顯示「不可用」並寫明原因,點了顯示原因(不靜默);合格的列照常
  四 紅向:拿掉檢查 → 沒有 Model 的型體真的指派得出去(必須被抓到)
  五 匯入不受影響:建出 Model 為空的資料不被這條擋(只擋指派這個動作)
隔離:臨時庫 + 隔離 serve.py。  python test_assign_precondition.py"""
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
PW = 'asg2026x'
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
BASE_ROWS = []


def arow(fid, r):
    """被測行為:指派函式回傳;ok = 有擋住(產品正確)。"""
    return (fid, r.get('ok') is False and r.get('missing') == 'model', (r.get('ok'), r.get('code'), r.get('missing')))


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def n_assign(p):
    c = sqlite3.connect(p)
    n = c.execute('select count(*) from ie_assignments').fetchone()[0]
    c.close()
    return n


def main():
    sys.path.insert(0, FB)
    P = os.path.join(tempfile.mkdtemp(prefix='asg_'), 'a.db')
    os.environ['ATLAS_DB'] = P
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(P); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    c = sqlite3.connect(P); uid = c.execute("select id from sys_users where username='ed'").fetchone()[0]; c.close()
    A = db.create_model('ASG-A', '甲鞋型', 'mgr')['model_id']             # 有 Model、有 ART → 可指派
    rA = db.add_art_to_model(A, 'ASG-ART-1', 60, 'mgr')
    B = db.create_model('ASG-B', '乙鞋型', 'mgr')['model_id']             # 有 Model、沒有 ART → 擋(缺 ART)
    c = sqlite3.connect(P)                                              # Model 為空(鍵空白)但有 ART:匯入允許建出這種資料
    C = c.execute("insert into model(model_key, display_name, created_by) values('', '丙鞋型', 'imp')").lastrowid
    hC = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values('丙鞋型',60,1,'t','t')").lastrowid
    c.execute("insert into ob_articles(header_id, art, model_id) values(?,?,?)", (hC, 'ASG-ART-3', C))
    c.commit(); c.close()
    rU = db.create_ie_record('ASG-ART-U', '丁鞋型', 60)                   # ART 沒掛任何 Model
    hU = rU['header_id']
    c = sqlite3.connect(P); hB = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values('乙鞋型',60,1,'t','t')").lastrowid; c.commit(); c.close()
    ck('五 前提:Model 為空的資料能被建出來(匯入不被這條擋)', C and hC and hU, (C, hC, hU))

    # ── 一 函式層 ──
    base = n_assign(P)
    r = db.assign_model_to_user(A, uid)
    ck('一-1 Model 與 ART 都有 → 指派成功', r.get('ok') is True, r)
    ck('一-1b 指派真的寫進去', n_assign(P) == base + 1)
    n1 = n_assign(P)
    r = db.assign_model_to_user(B, uid)
    ck('一-2 Model 底下沒有 ART → 擋,code=ASSIGN_PRECONDITION,指名缺 ART', r.get('ok') is False and r.get('code') == 'ASSIGN_PRECONDITION' and r.get('missing') == 'art' and 'ART' in r.get('error', ''), r)
    r = db.assign_model_to_user(C, uid)
    BASE_ROWS.append(arow('model.C', r))
    ck('一-3 Model 為空(鍵空白)但有 ART → 擋,指名缺 Model', r.get('ok') is False and r.get('missing') == 'model' and 'Model' in r.get('error', ''), r)
    r = db.set_ie_assignment(hU, uid)
    BASE_ROWS.append(arow('header.hU', r))
    ck('一-4 ART 沒掛任何 Model 的 header → 擋,指名缺 Model', r.get('ok') is False and r.get('missing') == 'model', r)
    r = db.set_ie_assignment(hB, uid)
    ck('一-5 沒有任何 ART 的 header → 擋,指名缺 ART', r.get('ok') is False and r.get('missing') == 'art', r)
    ck('一-6 被擋的四次沒有留下任何指派', n_assign(P) == n1, (n1, n_assign(P)))
    c = sqlite3.connect(P)
    C2 = c.execute("insert into model(model_key, display_name, created_by) values('', '戊鞋型', 'imp')").lastrowid     # 第二個空 Model(M060 後可共存)
    hC2 = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values('戊鞋型',60,1,'t','t')").lastrowid
    c.execute("insert into ob_articles(header_id, art, model_id) values(?,?,?)", (hC2, 'ASG-ART-5', C2)); c.commit(); c.close()
    r = db.assign_model_to_user(C2, uid)
    ck('一-6b 第二個 Model 欄為空的 Model(新 key)也擋,指名缺 Model', r.get('ok') is False and r.get('missing') == 'model', r)
    ck('一-6c 匯入的就是這種資料(很多筆空 Model 並存),全部不可指派', n_assign(P) == n1, (n1, n_assign(P)))
    ck('一-7 不替人補 Model:Model 為空的那筆仍是空(沒被自動補值)', sqlite3.connect(P).execute('select model_key from model where id=?', (C,)).fetchone()[0] == '')

    # ── 補 Model 後即可指派(Model 管理改鍵 = 補上 Model;條 4:manager 逐筆補)──
    rk = db.update_model(C2, model_key='ASG-C2', user='mgr')
    ck('一-8 manager 在 Model 管理補上 Model(改鍵)成功', rk.get('ok') is True, rk)
    r = db.assign_model_to_user(C2, uid)
    ck('一-9 補上 Model 之後同一筆可以指派(上線初期的正常路徑)', r.get('ok') is True, r)
    # ── 二 API 層 + 三 畫面層 ──
    from playwright.sync_api import sync_playwright
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    base_url = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=P, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base_url + '/api/health', timeout=2); break
            except Exception:
                time.sleep(0.5)
        rq = urllib.request.Request(base_url + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': 'mgr', 'password': PW}).encode())
        with urllib.request.urlopen(rq) as f:
            ck_ = (f.getheader('Set-Cookie') or '').split(';')[0]

        def call(path, method='POST', body=None):
            rq = urllib.request.Request(base_url + path, method=method, data=_j.dumps(body or {}).encode() if method != 'GET' else None, headers={'Content-Type': 'application/json', 'Cookie': ck_})
            try:
                with urllib.request.urlopen(rq) as f:
                    return f.status, _j.loads(f.read().decode())
            except urllib.error.HTTPError as ex:
                return ex.code, _j.loads(ex.read().decode() or '{}')
        n2 = n_assign(P)
        st, j = call('/api/model/%d/assign' % B, body={'user_id': uid})
        ck('二-1 直呼 API:Model 底下沒 ART → 422(不是 200),指名缺 ART', st == 422 and j.get('missing') == 'art' and 'ART' in j.get('error', ''), (st, j))
        st, j = call('/api/model/%d/assign' % C, body={'user_id': uid})
        ck('二-2 直呼 API:Model 為空 → 422,指名缺 Model', st == 422 and j.get('missing') == 'model', (st, j))
        st, j = call('/api/ie/%d/assign' % hU, body={'user_id': uid})
        ck('二-3 直呼 API(header 路):ART 未掛 Model → 422,指名缺 Model', st == 422 and j.get('missing') == 'model', (st, j))
        st, j = call('/api/ie/%d/assign' % hB, body={'user_id': uid})
        ck('二-4 直呼 API(header 路):沒有 ART → 422,指名缺 ART', st == 422 and j.get('missing') == 'art', (st, j))
        st, j = call('/api/ie/%d/assign_check' % hU, method='GET')
        ck('二-5 assign_check:不可指派並說明原因', st == 200 and j.get('can_assign') is False and j.get('missing') == 'model' and j.get('reason'), (st, j))
        st, j = call('/api/ie/%d/assign_check' % rA['header_id'], method='GET')
        ck('二-6 assign_check:合格的回可指派', st == 200 and j.get('can_assign') is True, (st, j))
        ck('二-7 API 被擋的四次沒有留下指派', n_assign(P) == n2, (n2, n_assign(P)))
        st, j = call('/api/ie/%d/assign' % rA['header_id'], body={'user_id': uid})
        ck('二-8 對照組:合格的直呼 API → 200', st == 200 and j.get('ok') is True, (st, j))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1500, 'height': 1000}).new_page()
            pg.goto(base_url + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('mgr'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base_url + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1200)

            def ctx_for(mid):
                pg.evaluate("(m)=>{const tr=document.querySelector('tr.mrow[data-model=\"'+m+'\"]'); if(!tr) throw new Error('no row'); tr.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,clientX:200,clientY:200}));}", str(mid))
                pg.wait_for_timeout(300)
                return pg.evaluate("()=>{const e=document.getElementById('ctx-assign'); return e?{t:e.textContent.trim(), c:e.className}:null}")
            for mid, miss, nm in ((C, 'Model', 'Model 為空'), (B, 'ART', '沒有 ART')):
                it = ctx_for(mid)
                ck('三 畫面:%s 的列 → 指派入口顯示不可用並寫明原因' % nm, it and 'disabled' in it['c'] and '不可用' in it['t'] and miss in it['t'], it)
                pg.click('#ctx-assign'); pg.wait_for_timeout(400)
                tx = pg.locator('#msg').inner_text()
                ck('三 畫面:點了不靜默,顯示原因(指名缺 %s)' % miss, '不可指派' in tx and miss in tx, tx)
            it = ctx_for(A)
            ck('三 畫面:對照組 合格的列 → 指派入口正常(不是 disabled)', it and 'disabled' not in it['c'] and '不可用' not in it['t'], it)
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    # ── 四 紅向:拿掉檢查 → 沒有 Model 的型體真的指派得出去 ──
    o1, o2 = db.assign_block_for_header, db.assign_block_for_model
    db.assign_block_for_header = lambda *a, **k: None
    db.assign_block_for_model = lambda *a, **k: None
    mech = None if (db.assign_block_for_header is not o1 and db.assign_block_for_model is not o2) else 'assign_block_* 沒被換掉'
    n3 = n_assign(P)
    rr = db.set_ie_assignment(hU, uid)
    rr2 = db.assign_model_to_user(C, uid)
    db.assign_block_for_header, db.assign_block_for_model = o1, o2
    VS = []
    for nm, t in (('四 拿掉檢查 → header 路 set_ie_assignment(hU)', 'header.hU'), ('四 拿掉檢查 → model 路 assign_model_to_user(C)', 'model.C')):
        v = RF.judge(nm, t, RF.observations(BASE_ROWS), [arow('header.hU', rr), arow('model.C', rr2)], mech)
        VS.append(v)
        print('  ' + v.line())
        ck('紅向框架判有效:' + nm, v.counted, v.why)
    ck('四 紅向:拿掉檢查 → 沒有 Model 的型體真的派得出去(證明上面的擋不是永遠綠)', rr.get('ok') and rr2.get('ok') and n_assign(P) > n3, (rr, rr2, n3, n_assign(P)))

    print('=' * 50)
    print('指派前置條件:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary(VS))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
