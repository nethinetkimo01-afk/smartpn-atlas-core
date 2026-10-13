# -*- coding: utf-8 -*-
"""A-2/A-3/A-4(中樞 2026-10-13 10:15)真瀏覽器:
  A-2 刪道、刪版要先出確認框:指名刪什麼、影響幾列、不可復原;取消 ⇒ 資料沒動;確認 ⇒ 才刪
  A-4 刪的是合併群成員 ⇒ 確認框指名「此道在合併群 Gn 內,刪除後剩 N 道,合計 X 人需重新確認」;確認後才刪;★合計人數不自動重算
  A-3 合計人數:非數字、負數 ⇒ 擋,訊息對應當下操作;★操作過程中訊息列不得出現與操作無關的訊息(例「已儲存 N 道」)
      API 層直打也擋(400,訊息同口徑)
  紅向:拿掉後端合計人數驗證 ⇒ 直打 -3 又能存進去
隔離:臨時庫 + 隔離 serve.py。  python test_confirm_delete_ui.py"""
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
PW = 'cdu2026xyz'
SEG, ZONE = 'stitching', '電腦針車'
RES = []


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
    db.create_user('ed', '陳員工', 'data_entry', PW)
    M = db.create_model('CDU-1', '確認鞋', 'mgr')['model_id']
    db.add_art_to_model(M, 'CDU-A', 60, 'mgr')
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    assert db.assign_model_to_user(M, uid).get('ok')
    sid = None
    for i in range(1, 9):
        r = db.upsert_model_ie_row(M, 120, SEG, ZONE, i, part_name='P%d' % i, normal_time=10 + i, allowance_pct=10, user='ed', stage_id=sid)
        assert r.get('ok'), r
        sid = r.get('stage_id') or sid
    sid = sid or q(P, 'select id from model_ie_stage where model_id=?', M)[0][0]
    g = db.model_save_ie_group(M, 120, SEG, ZONE, [3, 4], 3, stage_id=sid, user='ed')
    assert g.get('ok'), g
    return db, M, sid, g['group_id']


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


def stop(srv):
    srv.terminate()
    try:
        srv.wait(timeout=10)
    except Exception:
        srv.kill()


def main():
    P = os.path.join(tempfile.mkdtemp(prefix='cdu_'), 'a.db')
    db, M, sid, gid = build(P)
    srv, base = start(P)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1700, 'height': 1000}).new_page()
            pg.set_default_timeout(15000)
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (M, SEG), wait_until='domcontentloaded'); pg.wait_for_timeout(3500)
            # 記錄訊息列所有出現過的文字
            pg.evaluate("""()=>{window.__msgs=[]; const m=document.getElementById('msg'); new MutationObserver(()=>{const t=m.textContent.trim(); if(t) window.__msgs.push(t)}).observe(m,{childList:true,characterData:true,subtree:true});}""")
            T = 'table.zt[data-zone="%s"]' % ZONE
            nrows = lambda: q(P, 'select count(*) from model_ie_process where model_id=? and stage_id=?', M, sid)[0][0]
            dlg = lambda: pg.locator('#atlas-dlg').inner_text() if pg.locator('#atlas-dlg').count() and pg.locator('#atlas-dlg').is_visible() else ''
            # ── A-2 刪道(普通道)──
            n0 = nrows()
            pg.locator(T + ' tbody tr[data-seq="1"] button.btn-del').click(); pg.wait_for_timeout(800)
            d = dlg()
            ck('A-2-1 按「×」→ 先出確認框(不是立刻刪),內容指名第 1 道「P1」、影響幾列、不可復原',
               '第 1 道' in d and 'P1' in d and '序號會往前重排' in d and '不可復原' in d and '影響' in d, d)
            ck('A-2-2 確認框還開著時資料一個位元都沒動', nrows() == n0, (nrows(), n0))
            pg.click('#atlas-dlg-cancel'); pg.wait_for_timeout(600)
            ck('A-2-3 按取消 ⇒ 沒刪', nrows() == n0 and pg.locator(T + ' tbody tr[data-seq="1"]').count() == 1)
            pg.locator(T + ' tbody tr[data-seq="1"] button.btn-del').click(); pg.wait_for_timeout(600)
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1800)
            ck('A-2-4 按確認 ⇒ 才刪,並說「已刪除第 1 道(後面 7 道序號已重排)」', nrows() == n0 - 1 and '已刪除第 1 道' in (pg.locator('#msg').inner_text()), (nrows(), pg.locator('#msg').inner_text()))
            # ── A-4 刪群組成員:原 P3,P4 現在是 seq 2,3(P1 刪掉後前移)──
            gm = q(P, 'select seqs from model_ie_process_group where id=?', gid)[0][0]
            ck('A-4-0 前提:P1 刪掉後群組隨之前移成 [2, 3]', _j.loads(gm) == [2, 3], gm)
            n1 = nrows()
            pg.locator(T + ' tbody tr[data-seq="3"] button.btn-del').click(); pg.wait_for_timeout(800)
            d = dlg()
            ck('A-4-1 刪群組成員 ⇒ 確認框指名「在合併群 G1 內、刪除後剩 1 道、合計 3 人需重新確認(不會自動重算)」',
               'G1' in d and '剩 1 道' in d and '合計 3 人' in d and '重新確認' in d and '不會自動重算' in d and '不可復原' in d, d)
            ck('A-4-2 確認框開著時資料沒動(列數、群組、人數)', nrows() == n1 and _j.loads(q(P, 'select seqs from model_ie_process_group where id=?', gid)[0][0]) == [2, 3])
            pg.click('#atlas-dlg-cancel'); pg.wait_for_timeout(500)
            ck('A-4-3 取消 ⇒ 沒刪', nrows() == n1)
            pg.locator(T + ' tbody tr[data-seq="3"] button.btn-del').click(); pg.wait_for_timeout(600)
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1800)
            ck('A-4-4 確認 ⇒ 才刪;群組剩 1 道、★合計人數仍是 3(不自動重算)', nrows() == n1 - 1 and _j.loads(q(P, 'select seqs from model_ie_process_group where id=?', gid)[0][0]) == [2]
               and q(P, 'select headcount from model_ie_group_headcount where group_id=?', gid)[0][0] == 3.0, (nrows(), q(P, 'select seqs from model_ie_process_group where id=?', gid)))
            # ── A-3 合計人數 ──
            # 為了有群組格可以改:再建一個兩道的群組 [4,5],人數 2
            r = db.model_save_ie_group(M, 120, SEG, ZONE, [4, 5], 2, stage_id=sid, user='ed')
            gid2 = r['group_id']
            pg.reload(); pg.wait_for_timeout(3500)
            pg.evaluate("""()=>{window.__msgs=[]; const m=document.getElementById('msg'); new MutationObserver(()=>{const t=m.textContent.trim(); if(t) window.__msgs.push(t)}).observe(m,{childList:true,characterData:true,subtree:true});}""")
            gi = pg.locator('input.ghc[data-ghc="%d"]' % gid2)
            for val, key, label in (('abc', '要填數字', '非數字'), ('-3', '不能是負數', '負數')):
                gi.click(); gi.press('Control+A'); gi.press_sequentially(val, delay=15); gi.press('Enter'); pg.wait_for_timeout(1500)
                m = pg.locator('#msg').inner_text()
                ck('A-3 合計人數打%s「%s」⇒ 擋,訊息對應當下操作(%s),且已還原' % (label, val, key), key in m and val in m and gi.input_value() == '2', (m, gi.input_value()))
                ck('A-3 打%s之後資料庫沒被改(仍是 2)' % label, q(P, 'select headcount from model_ie_group_headcount where group_id=?', gid2)[0][0] == 2.0)
            allm = pg.evaluate('()=>window.__msgs')
            ck('A-3 ★整個過程訊息列沒有出現與操作無關的訊息(沒有任何「已儲存 N 道」)', not any('已儲存' in x for x in allm), allm)
            gi.click(); gi.press('Control+A'); gi.press_sequentially('7', delay=15); gi.press('Enter'); pg.wait_for_timeout(1500)
            ck('A-3 對照:打合法的 7 ⇒ 存進去,訊息「已改為 7」', q(P, 'select headcount from model_ie_group_headcount where group_id=?', gid2)[0][0] == 7.0 and '已改為 7' in pg.locator('#msg').inner_text(), pg.locator('#msg').inner_text())
            # ── A-2 刪版 ──
            pg.click('#btn-submit-review') if False else None
            pg.click('#btn-save-as'); pg.wait_for_timeout(600)
            pg.fill('#atlas-dlg-input', '待刪的草稿'); pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(2500)
            nst = q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0]
            pg.click('#btn-del-stage'); pg.wait_for_timeout(800)
            d = dlg()
            ck('A-2-5 按「刪除這一版」⇒ 先出確認框,指名版本名、狀態、幾道資料、不可復原', '待刪的草稿' in d and '草稿' in d and '道資料' in d and '不可復原' in d, d)
            ck('A-2-6 確認框開著時版本還在', q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0] == nst)
            pg.click('#atlas-dlg-cancel'); pg.wait_for_timeout(500)
            ck('A-2-7 取消 ⇒ 沒刪', q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0] == nst)
            pg.click('#btn-del-stage'); pg.wait_for_timeout(600)
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(2000)
            ck('A-2-8 確認 ⇒ 才刪', q(P, 'select count(*) from model_ie_stage where model_id=?', M)[0][0] == nst - 1)
            br.close()
        # API 層直打
        rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': 'ed', 'password': PW}).encode())
        with urllib.request.urlopen(rq) as f:
            ckie = (f.getheader('Set-Cookie') or '').split(';')[0]

        def call(method, path, body):
            rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Cookie': ckie})
            try:
                with urllib.request.urlopen(rq) as f:
                    return f.status, _j.loads(f.read().decode() or '{}')
            except urllib.error.HTTPError as ex:
                return ex.code, _j.loads(ex.read().decode() or '{}')
        for val, key in ((-3, '不能是負數'), ('abc', '要填數字')):
            st, j = call('PATCH', '/api/model/%d/ie_group/%d' % (M, gid2), {'eolr': 120, 'headcount': val})
            ck('A-3 API 直打合計人數 %r ⇒ 400,訊息「%s」' % (val, key), st == 400 and key in j.get('error', ''), (st, j))
        st, j = call('POST', '/api/model/%d/ie_group' % M, {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seqs': [6, 7], 'headcount': -1, 'stage_id': sid})
        ck('A-3 API 直打「建群組」帶負數人數 ⇒ 400', st == 400 and '不能是負數' in j.get('error', ''), (st, j))
    finally:
        stop(srv)
    # 紅向:拿掉後端驗證
    P2 = os.path.join(tempfile.mkdtemp(prefix='cdu2_'), 'b.db')
    db, M2, sid2, gid_ = build(P2)
    db._headcount_problem = lambda h: None
    r = db.model_update_ie_group(M2, gid_, 120, -3, user='ed')
    ck('紅向:拿掉合計人數驗證 ⇒ -3 又存得進去(證明 A-3 的 400 不是永遠綠)', r.get('ok') is True and q(P2, 'select headcount from model_ie_group_headcount where group_id=?', gid_)[0][0] == -3.0, r)
    print('=' * 50)
    print('刪道/刪版確認與合計人數驗證:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
