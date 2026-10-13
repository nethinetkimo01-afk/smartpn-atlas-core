# -*- coding: utf-8 -*-
"""B-1/B-3/B-4/B-5/B-6(中樞 2026-10-13 10:15)真瀏覽器(瀏覽器時區固定 Asia/Ho_Chi_Minh = UTC+7,才分得出『UTC 直接顯示』與『本地時間』):
  B-1 送審橫幅、審核佇列、審核記錄的時間是本地時間(不是資料庫的 UTC 字串)
  B-3 鎖定版上第一次打字 ⇒ 訊息說清楚「還沒存、要按另存新版才會存成新草稿」
  B-4 另存新版取了已存在的名字 ⇒ 訊息說【實際的名字】並說明被自動加了編號;與版本下拉一致
  B-5 切 60↔120、切版本之後,訊息列是乾淨的(不留上一個動作的訊息)
  B-6 審核佇列「查看」開的是新的 Model 編輯頁並帶送審的那一版(不是舊的 /ie/<id>/detail)
隔離:臨時庫 + 隔離 serve.py。  python test_b_fixes.py"""
import json as _j
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PW = 'bfx2026xyz'
SEG, ZONE = 'stitching', '針車主流'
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


def main():
    P = os.path.join(tempfile.mkdtemp(prefix='bfx_'), 'a.db')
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
    M = db.create_model('BFX-1', '修正鞋', 'mgr')['model_id']
    db.add_art_to_model(M, 'BFX-A', 60, 'mgr')
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    assert db.assign_model_to_user(M, uid).get('ok')
    sid = None
    for i in range(1, 5):
        r = db.upsert_model_ie_row(M, 120, SEG, ZONE, i, part_name='P%d' % i, normal_time=10 + i, allowance_pct=10, user='ed', stage_id=sid)
        sid = r.get('stage_id') or sid
    sid = sid or q(P, 'select id from model_ie_stage where model_id=?', M)[0][0]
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
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()

            def newpage(user):
                ctx = br.new_context(viewport={'width': 1700, 'height': 1000}, timezone_id='Asia/Ho_Chi_Minh')
                pg = ctx.new_page(); pg.set_default_timeout(15000)
                pg.goto(base + '/login', wait_until='domcontentloaded')
                pg.locator('#username').fill(user); pg.locator('#password').fill(PW)
                pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
                return ctx, pg
            ctx_e, pe = newpage('ed')
            url = base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (M, SEG)
            pe.goto(url, wait_until='domcontentloaded'); pe.wait_for_timeout(3500)
            # ── B-1 送審橫幅 ──
            pe.click('#btn-submit-review'); pe.wait_for_timeout(700); pe.click('#atlas-dlg-ok'); pe.wait_for_timeout(2000)
            bar = pe.locator('#pendingbar').inner_text()
            m = re.search(r'時間：(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})', bar)
            raw = q(P, 'select submitted_at from ie_review order by id desc limit 1')[0][0]
            shown = datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S') if m else None
            ck('B-1a 送審橫幅的時間 = 資料庫 UTC + 7 小時(本地),不是 UTC 原字串', shown is not None and abs((shown - (datetime.strptime(raw[:19], '%Y-%m-%d %H:%M:%S') + timedelta(hours=7))).total_seconds()) < 2 and m.group(1) != raw[:19], (bar, raw))
            ctx_m, pm = newpage('mgr')
            pm.goto(base + '/ie/reviews', wait_until='domcontentloaded'); pm.wait_for_timeout(2500)
            qt = pm.locator('body').inner_text()
            m2 = re.search(r'送審時間：(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})', qt)
            ck('B-1b 審核佇列的送審時間也是本地(UTC+7)', bool(m2) and m2.group(1) == shown.strftime('%Y-%m-%d %H:%M:%S'), (m2.group(1) if m2 else qt[:200], shown))
            # ── B-6 查看 ──
            with ctx_m.expect_page(timeout=8000) as npg:
                pm.locator('button.b-view').first.click()
            pv = npg.value; pv.wait_for_timeout(3500)
            ck('B-6 「查看」開的是新的 Model 編輯頁,並帶送審的那一版', '/ie-edit' in pv.url and ('model_id=%d' % M) in pv.url and ('stage_id=%d' % sid) in pv.url, pv.url)
            pb = pv.locator('#pendingbar')
            ck('B-6b 開出來的頁面真的是那一版(顯示「正在送審中」)', pb.count() and pb.is_visible(), pv.locator('body').inner_text()[:150])
            # 通過鎖定
            rid = q(P, 'select id from ie_review order by id desc limit 1')[0][0]
            pm.evaluate("async(id)=>{await fetch('/api/ie/review/'+id+'/approve',{method:'POST'})}", rid)
            pm.reload(); pm.wait_for_timeout(1500)
            pm.click('#tab-hist'); pm.wait_for_timeout(1200)
            ht = pm.locator('body').inner_text()
            ap = q(P, 'select reviewed_at from ie_review where id=?', rid)[0][0]
            ap_local = (datetime.strptime(ap[:19], '%Y-%m-%d %H:%M:%S') + timedelta(hours=7)).strftime('%Y-%m-%d %H:%M:%S')
            ck('B-1c 審核記錄的時間也是本地', ap_local in ht and ap[:19] not in ht, (ap, ap_local))
            # ── B-3 鎖定版打字 ──
            pe.goto(url, wait_until='domcontentloaded'); pe.wait_for_timeout(3500)
            f = pe.locator('table.zt[data-zone="%s"] tbody tr[data-seq="2"] input.nt' % ZONE).first
            f.click(); f.press_sequentially('9', delay=15); pe.wait_for_timeout(400)
            mt = pe.locator('#msg').inner_text()
            ck('B-3 鎖定版第一次打字 ⇒ 訊息說「還沒存,要按另存新版才會存成新草稿」', '還沒存' in mt and '另存新版' in mt, mt)
            # ── B-4 同名另存 ──
            pe.click('#btn-save-as'); pe.wait_for_timeout(600)
            name0 = q(P, 'select stage_name from model_ie_stage where model_id=? order by id limit 1', M)[0][0]
            pe.fill('#atlas-dlg-input', name0); pe.click('#atlas-dlg-ok'); pe.wait_for_timeout(2500)
            mt = pe.locator('#msg').inner_text()
            real = q(P, "select stage_name from model_ie_stage where model_id=? and stage_name like ? order by id desc limit 1", M, name0 + ' (%')[0][0]
            ck('B-4a 同名另存 ⇒ 訊息說實際的名字「%s」,並說明被自動加了編號' % real, real in mt and '自動加了編號' in mt, (mt, real))
            sel_txt = pe.evaluate("()=>[...document.getElementById('stage-sel').options].map(o=>o.textContent.trim())")
            ck('B-4b 訊息裡的名字與版本下拉一致', any(real in x for x in sel_txt), sel_txt)
            # ── B-5 清訊息 ──
            ck('B-5-前提 切之前訊息列有字', len(pe.locator('#msg').inner_text().strip()) > 0)
            pe.click('#eolr-60'); pe.wait_for_timeout(1800)
            ck('B-5a 切到 60 之後訊息列是乾淨的', pe.locator('#msg').inner_text().strip() == '', pe.locator('#msg').inner_text())
            pe.click('#eolr-120'); pe.wait_for_timeout(1500)
            pe.evaluate("()=>msg('上一個動作的訊息',true)")
            opts = pe.evaluate("()=>[...document.getElementById('stage-sel').options].map(o=>o.value)")
            pe.locator('#stage-sel').select_option(opts[-1]); pe.wait_for_timeout(2000)
            ck('B-5b 切版本之後訊息列是乾淨的', pe.locator('#msg').inner_text().strip() == '', pe.locator('#msg').inner_text())
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    print('=' * 50)
    print('B-1/3/4/5/6:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
