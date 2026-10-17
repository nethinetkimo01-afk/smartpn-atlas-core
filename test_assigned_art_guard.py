# -*- coding: utf-8 -*-
"""已指派的 header 不得因「移走 ART」而失去 ART / Model(Jim 2026-10-13;接 規格書修正單_20261012_指派前置條件)。
  一 函式層:remove_art_from_header 移到沒有 ART 且已指派 → 擋(帶 confirm_delete 也擋),指名已指派給誰;
            transfer_arts 把 ART 抽離 Model 使「合格的已指派 header」變不合格 → 整批擋、整批回滾;
            對照組:沒指派 / 移後仍有 ART / 移後仍有 Model / 匯入來的本來就不合格者 → 不被這條擋;解除指派後可移
  二 API 層:/api/ie/remove_art、/api/ie/transfer_art 被擋 → 422(不是 200),body 帶 code=ASSIGNED_ART_REMOVE 與 assigned_to
  三 畫面層:真瀏覽器,manager 在 Model 管理(models.html)按 ART 的「✕ 抽掉」、在 IE 介面(ie_interface.html)移除 ART
            → 畫面顯示原因並指名已指派給誰,資料沒變
  四 紅向:函式層拿掉檢查 → 真的移得掉、指派一起消失;整台服務拿掉檢查(tools/_red_server.py noassignedguard)
            → API 回 200、畫面不再擋(證明上面的擋不是永遠綠)
隔離:臨時庫 + 隔離 serve.py。  python test_assigned_art_guard.py"""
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
PW = 'grd2026xyz'
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def judge(name, target, base_rows, red_rows, mech=None):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('紅向框架判有效:' + name, v.counted, v.why)


def fn_rows(P, ids, r, r2):
    """函式層兩個動作的結果列;ok = 檢查有擋住(產品正確)。"""
    return [('fn.remove', r.get('code') == 'ASSIGNED_ART_REMOVE', (r.get('ok'), r.get('code'), r.get('deleted_header'), n_assign(P, ids['hY']))),
            ('fn.transfer', r2.get('code') == 'ASSIGNED_ART_REMOVE', (r2.get('ok'), r2.get('code')))]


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
    """建一份測試庫:回各情境的 id。"""
    os.environ['ATLAS_DB'] = P
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db
    import migrate
    db.DB_PATH = P            # 同一個行程要建多份庫:database 模組的路徑在 import 時固定,這裡重指
    db.init_db()
    c = sqlite3.connect(P); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    G1 = db.create_model('GRD-1', '甲鞋型', 'mgr')['model_id']
    G2 = db.create_model('GRD-2', '乙鞋型', 'mgr')['model_id']
    G3 = db.create_model('GRD-3', '丙鞋型', 'mgr')['model_id']
    c = sqlite3.connect(P)

    def hdr(name, eolr=60):
        return c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values(?,?,1,'t','t')", (name, eolr)).lastrowid

    def art(h, a, m):
        c.execute("insert into ob_articles(header_id, art, model_id) values(?,?,?)", (h, a, m))
    hX = hdr('甲鞋型'); art(hX, 'GRD-X1', G1); art(hX, 'GRD-X2', G1)          # 兩個 ART、已指派
    hY = hdr('乙鞋型'); art(hY, 'GRD-Y', G2)                                  # 單一 ART、已指派(合格)
    hN = hdr('丙鞋型'); art(hN, 'GRD-N', G3)                                  # 單一 ART、沒指派
    hZ = hdr('丁鞋型'); art(hZ, 'GRD-Z', None)                                # 匯入來的:ART 沒掛 Model(本來就不合格)、已指派
    hW = hdr('戊鞋型'); art(hW, 'GRD-W1', G1); art(hW, 'GRD-W2', G2)          # 兩個 ART 在不同 Model、已指派
    for h in (hX, hY, hZ, hW):
        c.execute("insert into ie_assignments(header_id, user_id) values(?,?)", (h, uid))
    c.commit(); c.close()
    return db, dict(uid=uid, G1=G1, G2=G2, G3=G3, hX=hX, hY=hY, hN=hN, hZ=hZ, hW=hW)


def n_assign(P, h=None):
    return q(P, 'select count(*) from ie_assignments' + (' where header_id=%d' % h if h else ''))[0][0]


def start(P, red=''):
    port = None
    for cand in range(int(os.environ.get('GRD_PORT_LO', '5823')), int(os.environ.get('GRD_PORT_HI', '5839')) + 1):
        s = socket.socket()
        try:
            if s.connect_ex(('127.0.0.1', cand)) == 0:
                continue                      # 有人在聽 → 不用
            s.close(); s = socket.socket(); s.bind(('127.0.0.1', cand)); port = cand
            break
        except OSError:
            continue
        finally:
            s.close()
    if port is None:
        raise RuntimeError('埠範圍內沒有空埠')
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


def api(base, cookie, path, body=None, method='POST'):
    rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body or {}).encode() if method != 'GET' else None,
                                headers={'Content-Type': 'application/json', 'Cookie': cookie})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode())
    except urllib.error.HTTPError as ex:
        return ex.code, _j.loads(ex.read().decode() or '{}')


def login(base):
    rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': 'mgr', 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def main():
    P = os.path.join(tempfile.mkdtemp(prefix='grd_'), 'a.db')
    db, ids = build(P)
    uid, hX, hY, hN, hZ, hW = ids['uid'], ids['hX'], ids['hY'], ids['hN'], ids['hZ'], ids['hW']
    G1, G2, G3 = ids['G1'], ids['G2'], ids['G3']
    ck('前提:五個情境都建出來,已指派的有 4 顆', n_assign(P) == 4 and q(P, 'select count(*) from ob_articles')[0][0] == 7, n_assign(P))

    # ── 一 函式層:remove_art_from_header ──
    r = db.remove_art_from_header('GRD-X1', hX)
    ck('一-1 對照:兩個 ART 的已指派 header 移走其中一個 → 成功(移後仍有 ART)', r.get('ok') is True and r.get('deleted_header') is False, r)
    ck('一-1b 該 header 仍在、指派仍在、只少一個 ART', n_assign(P, hX) == 1 and q(P, 'select art from ob_articles where header_id=?', hX) == [('GRD-X2',)])
    r = db.remove_art_from_header('GRD-X2', hX)
    ck('一-2 已指派、移走最後一個 ART → 擋,code=ASSIGNED_ART_REMOVE', r.get('ok') is False and r.get('code') == 'ASSIGNED_ART_REMOVE', r)
    ck('一-2b 錯誤訊息指名已指派給誰(陳員工 / ed)與要先解除指派', '陳員工' in r.get('error', '') and 'ed' in r.get('error', '') and '解除指派' in r.get('error', ''), r.get('error'))
    ck('一-2c assigned_to 列出該人', [u['username'] for u in r.get('assigned_to', [])] == ['ed'], r.get('assigned_to'))
    r2 = db.remove_art_from_header('GRD-X2', hX, confirm_delete=True)
    ck('一-3 帶 confirm_delete 也擋(確認刪除不等於可以繞過)', r2.get('ok') is False and r2.get('code') == 'ASSIGNED_ART_REMOVE', r2)
    ck('一-3b 被擋之後 header、ART、指派都還在(零損失)', n_assign(P, hX) == 1 and q(P, 'select count(*) from ob_articles where header_id=?', hX)[0][0] == 1
       and q(P, 'select count(*) from ob_header where id=?', hX)[0][0] == 1)
    r = db.remove_art_from_header('GRD-N', hN)
    ck('一-4 對照:沒指派的 header 移走最後一個 ART → 仍照舊先要確認(needs_confirm),不被這條擋', r.get('needs_confirm') is True and r.get('code') != 'ASSIGNED_ART_REMOVE', r)
    db.remove_ie_assignment(hX, uid)
    r = db.remove_art_from_header('GRD-X2', hX, confirm_delete=True)
    ck('一-5 先解除指派之後,同一筆可以移走(整顆清掉)', r.get('ok') is True and r.get('deleted_header') is True, r)

    # ── 一 函式層:transfer_arts ──
    r = db.transfer_arts([{'art': 'GRD-Y', 'header_id': hY}], to_model_id=None, user='mgr')
    ck('一-6 已指派且合格的 header,把 ART 抽離 Model(解除歸屬)→ 擋', r.get('ok') is False and r.get('code') == 'ASSIGNED_ART_REMOVE', r)
    ck('一-6b 錯誤訊息指名已指派給誰、說明移後會沒有 Model、要先解除指派', '陳員工' in r.get('error', '') and 'Model' in r.get('error', '') and '解除指派' in r.get('error', ''), r.get('error'))
    ck('一-6c 被擋之後歸屬沒變、指派還在、沒寫移轉紀錄', q(P, "select model_id from ob_articles where art='GRD-Y'") == [(G2,)] and n_assign(P, hY) == 1
       and q(P, "select count(*) from model_transfer_log where art='GRD-Y'")[0][0] == 0)
    r = db.transfer_arts([{'art': 'GRD-Y', 'header_id': hY}], to_model_id=G3, user='mgr')
    ck('一-7 對照:移到另一個有 Model 鍵的 Model → 成功(移後仍合格)', r.get('ok') is True and r.get('count') == 1, r)
    r = db.transfer_arts([{'art': 'GRD-W2', 'header_id': hW}, {'art': 'GRD-W1', 'header_id': hW}], to_model_id=None, user='mgr')
    ck('一-8 整批:第二筆讓已指派 header 失去 Model → 整批擋下', r.get('ok') is False and r.get('code') == 'ASSIGNED_ART_REMOVE', r)
    ck('一-8b 整批回滾:第一筆的歸屬也沒被改(W2 仍在 GRD-2、W1 仍在 GRD-1)', q(P, "select model_id from ob_articles where art='GRD-W2'") == [(G2,)]
       and q(P, "select model_id from ob_articles where art='GRD-W1'") == [(G1,)])
    r = db.transfer_arts([{'art': 'GRD-Z', 'header_id': hZ}], to_model_id=None, user='mgr')
    ck('一-9 匯入來、本來就不合格(ART 沒掛 Model)的已指派 header 不被這條擋(不是由合格變不合格)', r.get('ok') is True, r)
    db.remove_ie_assignment(hY, uid)
    r = db.transfer_arts([{'art': 'GRD-Y', 'header_id': hY}], to_model_id=None, user='mgr')
    ck('一-10 先解除指派之後,同一筆可以抽離 Model', r.get('ok') is True, r)

    # ── 二 API + 三 畫面(正常服務)──
    P2 = os.path.join(tempfile.mkdtemp(prefix='grd2_'), 'b.db')
    db, ids = build(P2)
    uid, hX, hY, hN, hZ, hW = ids['uid'], ids['hX'], ids['hY'], ids['hN'], ids['hZ'], ids['hW']
    srv, base = start(P2)
    try:
        ck_ = login(base)
        n0 = n_assign(P2)
        BASE_API = []
        st, j = api(base, ck_, '/api/ie/remove_art', {'header_id': hY, 'art': 'GRD-Y', 'confirm_delete': True})
        BASE_API.append(('api.remove', st == 422, (st, j.get('code'))))
        ck('二-1 API remove_art:已指派、最後一個 ART → 422(不是 200),code 與 assigned_to', st == 422 and j.get('code') == 'ASSIGNED_ART_REMOVE' and j.get('assigned_to'), (st, j))
        st, j = api(base, ck_, '/api/ie/transfer_art', {'items': [{'art': 'GRD-Y', 'header_id': hY}], 'to_model_id': None})
        BASE_API.append(('api.transfer', st == 422, (st, j.get('code'))))
        ck('二-2 API transfer_art:已指派、抽離 Model → 422,錯誤訊息指名陳員工', st == 422 and j.get('code') == 'ASSIGNED_ART_REMOVE' and '陳員工' in j.get('error', ''), (st, j))
        ck('二-3 被擋的兩次沒有改任何東西(指派數、ART 歸屬)', n_assign(P2) == n0 and q(P2, "select model_id from ob_articles where art='GRD-Y'") == [(ids['G2'],)], n_assign(P2))
        st, j = api(base, ck_, '/api/ie/remove_art', {'header_id': hX, 'art': 'GRD-X1'})
        ck('二-4 對照:API 移走兩個 ART 中的一個 → 200', st == 200 and j.get('ok') is True, (st, j))

        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1500, 'height': 1000}).new_page()
            pg.set_default_timeout(15000)          # 掛住就讓它紅,不要拖到整輪逾時
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('mgr'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            # Model 管理:按 ART 的 ✕
            pg.goto(base + '/models', wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
            pg.evaluate("(h)=>{unassign('GRD-Y',h); return 1}", hY); pg.wait_for_timeout(500)
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(900)
            tx = pg.locator('#msg').inner_text()
            ck('三-1 畫面(Model 管理 ✕ 抽掉):顯示原因並指名已指派給陳員工', '陳員工' in tx and '解除指派' in tx, tx)
            BASE_API.append(('ui.unassign', '解除指派' in tx, ('解除指派' in tx, '已抽掉' in tx)))
            ck('三-1b 資料沒變(ART 仍掛在 GRD-2)', q(P2, "select model_id from ob_articles where art='GRD-Y'") == [(ids['G2'],)])
            # IE 介面:移除 ART
            pg.goto(base + '/ie', wait_until='domcontentloaded'); pg.wait_for_timeout(1200)
            pg.evaluate("([a,h])=>{doRemoveArt(a,String(h),1); return 1}", ['GRD-Y', hY]); pg.wait_for_timeout(500)
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1000)           # 「確認移除 ART」
            dlg = pg.locator('#atlas-dlg-msg').inner_text() if pg.locator('#atlas-dlg-msg').count() else ''
            ck('三-2 畫面(IE 介面 移除 ART):彈出「移除失敗」並指名已指派給陳員工', '陳員工' in dlg and '解除指派' in dlg, dlg)
            ck('三-2b 資料沒變(ART、header、指派都在)', q(P2, "select count(*) from ob_articles where art='GRD-Y'")[0][0] == 1 and n_assign(P2, hY) == 1)
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    # ── 四 紅向 ──
    # (a) 函式層:拿掉檢查
    # 紅向框架:正向基準 —— 另一份新庫、同兩個動作、不破壞
    P3b = os.path.join(tempfile.mkdtemp(prefix='grd3b_'), 'cb.db')
    db, idsb = build(P3b)
    # ★2026-10-17 紅向修理:fn.transfer 原本用「只抽 W2」——hW 另有 W1 掛 G1,抽 W2 不會讓 hW 失去 Model,
    #   產品本來就不擋(正確行為),所以正向那一輪 fn.transfer 就「紅」、談不上翻紅。改成 hX 兩個 ART 整批抽離
    #   (= 一-8 同形狀:已指派 header 會因此失去 Model → 必擋)。
    XB = lambda i: [{'art': 'GRD-X1', 'header_id': i['hX']}, {'art': 'GRD-X2', 'header_id': i['hX']}]  # noqa: E731
    base_fn = fn_rows(P3b, idsb, db.remove_art_from_header('GRD-Y', idsb['hY'], confirm_delete=True),
                      db.transfer_arts(XB(idsb), to_model_id=None, user='mgr'))
    P3 = os.path.join(tempfile.mkdtemp(prefix='grd3_'), 'c.db')
    db, ids = build(P3)
    o = db._assignees_of_header
    db._assignees_of_header = lambda *a, **k: []
    mech_a = None if db._assignees_of_header is not o else '_assignees_of_header 沒被換掉'
    r = db.remove_art_from_header('GRD-Y', ids['hY'], confirm_delete=True)
    r2 = db.transfer_arts(XB(ids), to_model_id=None, user='mgr')
    db._assignees_of_header = o
    judge('四-a 函式層拿掉檢查 → remove_art_from_header', 'fn.remove', base_fn, fn_rows(P3, ids, r, r2), mech_a)
    judge('四-a 函式層拿掉檢查 → transfer_arts(hX 兩個 ART 整批抽離 Model)', 'fn.transfer', base_fn, fn_rows(P3, ids, r, r2), mech_a)
    ck('四-a 紅向(函式層):拿掉檢查 → 已指派的真的被移到沒有 ART(指派一起消失)、Model 真的被抽掉', r.get('ok') is True and r.get('deleted_header') is True
       and n_assign(P3, ids['hY']) == 0 and r2.get('ok') is True, (r, r2))
    # (b) 整台服務拿掉檢查
    # 紅向框架:正向基準 = 同一份新庫、同一串動作、正常服務(red='');紅向 = noassignedguard。兩輪動作逐字相同。
    def seq(red):
        P4 = os.path.join(tempfile.mkdtemp(prefix='grd4_'), 'd.db')
        db, ids = build(P4)
        srv, base = start(P4, red=red)
        rows = []
        lab = '紅向' if red else '正向基準'
        try:
            ck_ = login(base)
            st, j = api(base, ck_, '/api/ie/remove_art', {'header_id': ids['hY'], 'art': 'GRD-Y', 'confirm_delete': True})
            rows.append(('api.remove', st == 422, (st, j.get('code'), n_assign(P4, ids['hY']))))
            if red:
                ck('四-b 紅向(API):拿掉檢查 → 回 200、已指派的真的被清掉(證明二-1 的 422 不是永遠綠)', st == 200 and n_assign(P4, ids['hY']) == 0, (st, j))
            # ★2026-10-17 紅向修理:被測改成 hX 兩個 ART 整批抽離 Model(必擋);原本「只抽 W2」產品本來就不擋(正確),
            #   正向就紅。抽 W2 那一步保留成下面畫面那一步的前置(之後 W1 是 hW 最後一個有 Model 的 ART)。
            st, j = api(base, ck_, '/api/ie/transfer_art', {'items': [{'art': 'GRD-X1', 'header_id': ids['hX']},
                                                                     {'art': 'GRD-X2', 'header_id': ids['hX']}], 'to_model_id': None})
            rows.append(('api.transfer', st == 422, (st, j.get('code'), q(P4, "select count(*) from ob_articles where header_id=? and model_id is null", ids['hX'])[0][0])))
            if red:
                ck('四-c 紅向(API):拿掉檢查 → transfer_art 回 200', st == 200 and j.get('ok') is True, (st, j))
            st0, j0 = api(base, ck_, '/api/ie/transfer_art', {'items': [{'art': 'GRD-W2', 'header_id': ids['hW']}], 'to_model_id': None})
            ck('四-b~d %s 前置:抽 W2(hW 仍有 W1 掛 Model,不該被擋)→ 200' % lab, st0 == 200, (st0, j0))
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                br = pw.chromium.launch()
                pg = br.new_context(viewport={'width': 1500, 'height': 1000}).new_page()
                pg.set_default_timeout(15000)          # 掛住就讓它紅,不要拖到整輪逾時
                pg.goto(base + '/login', wait_until='domcontentloaded')
                pg.locator('#username').fill('mgr'); pg.locator('#password').fill(PW)
                pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
                pg.goto(base + '/models', wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
                pg.evaluate("(h)=>{unassign('GRD-W1',h); return 1}", ids['hW']); pg.wait_for_timeout(500)
                pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(900)
                tx = pg.locator('#msg').inner_text()
                if red:
                    ck('四-d 紅向(畫面):拿掉檢查 → 畫面不再出現「解除指派」的擋(顯示已抽掉)', '解除指派' not in tx and '已抽掉' in tx, tx)
                rows.append(('ui.unassign', '解除指派' in tx, ('解除指派' in tx, '已抽掉' in tx)))
                br.close()
        except Exception as ex:
            ck('四-b~d %s那一輪跑完沒中斷' % lab, False, repr(ex)[:200])
        finally:
            srv.terminate()
            try:
                srv.wait(timeout=10)
            except Exception:
                srv.kill()
        return rows
    BASE_SEQ = seq('')
    RED_API = seq('noassignedguard')
    # 機制層:_red_server 換不掉就 exit 97、根本起不來 → 該輪沒有觀測值(judge 自然判無效)
    judge('四-b 整台服務拿掉檢查(noassignedguard)→ API remove_art', 'api.remove', BASE_SEQ, RED_API)
    judge('四-c 整台服務拿掉檢查(noassignedguard)→ API transfer_art', 'api.transfer', BASE_SEQ, RED_API)
    judge('四-d 整台服務拿掉檢查(noassignedguard)→ 畫面 ✕ 抽掉', 'ui.unassign', BASE_SEQ, RED_API)

    print('=' * 50)
    print('已指派 header 移走 ART 防呆:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
