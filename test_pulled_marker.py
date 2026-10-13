# -*- coding: utf-8 -*-
"""工單 20261013 第四項(依 ⑨ 第 6 條):不相鄰合併時,被拉上來的列要標明「↑ 併入 Gn」(不得只靠 rowspan 讓人猜)。真瀏覽器。
  一 120 的群 [1,3]:第 3 道標「↑ 併入 G1」;第 1 道(群的第一道)、第 2 道(沒併)、相鄰群 [6,7] 的第 7 道都【沒有】標
  二 群 [1,3,5]:第 3、5 道都標;標籤編號依群內最小序號(另一個群 [6,8] ⇒ G2,第 8 道標 G2)
  三 切到 60:標示依 60 的群(群 [2,4]:第 4 道標 G1;120 那些標示不在)
  四 序號欄第一個節點仍是純數字(欄數/對齊自驗那條「序號欄只有數字加鈕」不被破壞);標示有 title 說明原序號與為什麼不在原位
  紅向:舊版畫面(沒有標示)⇒ 一、二、三翻紅(用同一組斷言跑在上一個 commit 的程式上)
隔離:臨時庫 + 隔離 serve.py。  python test_pulled_marker.py [--expect-red]"""
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PW = 'plm2026xyz'
SEG, ZONE = 'stitching', '電腦針車'
RES = []
RED = '--expect-red' in sys.argv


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
    P = os.path.join(tempfile.mkdtemp(prefix='plm_'), 'a.db')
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
    M = db.create_model('PLM-1', '標示鞋', 'mgr')['model_id']
    db.add_art_to_model(M, 'PLM-A', 60, 'mgr')
    uid = q(P, "select id from sys_users where username='ed'")[0][0]
    assert db.assign_model_to_user(M, uid).get('ok')
    sid = None
    for i in range(1, 11):
        r = db.upsert_model_ie_row(M, 120, SEG, ZONE, i, part_name='P%d' % i, normal_time=10 + i, allowance_pct=10, actual_operators=(i % 3) + 1, user='ed', stage_id=sid)
        sid = r.get('stage_id') or sid
    sid = sid or q(P, 'select id from model_ie_stage where model_id=?', M)[0][0]
    # 120:群 [1,3,5](不相鄰兩處)、[6,8](第 8 道被拉)、[9,10](相鄰,不該標);60:群 [2,4]
    for sq in ([1, 3, 5], [6, 8], [9, 10]):
        assert db.model_save_ie_group(M, 120, SEG, ZONE, sq, 3, stage_id=sid, user='ed').get('ok')
    assert db.model_save_ie_group(M, 60, SEG, ZONE, [2, 4], 2, stage_id=sid, user='ed').get('ok')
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
            pg = br.new_context(viewport={'width': 1700, 'height': 1000}).new_page(); pg.set_default_timeout(15000)
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (M, SEG), wait_until='domcontentloaded'); pg.wait_for_timeout(3500)
            T = 'table.zt[data-zone="%s"]' % ZONE
            marks = lambda: pg.evaluate("""(T)=>{const o={}; document.querySelectorAll(T+' tbody tr[data-seq]:not([data-newrow])').forEach(tr=>{const m=tr.querySelector('td.frz-1 .pulled'); o[tr.dataset.seq]=m?m.textContent.trim():''}); return o}""", T)
            m120 = marks()
            ck('一 120:第 3 道標「↑ 併入 G1」;第 1 道(群首)、第 2 道(沒併)、相鄰群的第 10 道都沒標',
               m120.get('3') == '↑ 併入 G1' and m120.get('1') == '' and m120.get('2') == '' and m120.get('10') == '' and m120.get('9') == '', m120)
            ck('二 群 [1,3,5]:第 3、5 道都標 G1;群 [6,8]:第 8 道標 G2(編號依群內最小序號),第 6、7 道沒標',
               m120.get('5') == '↑ 併入 G1' and m120.get('8') == '↑ 併入 G2' and m120.get('6') == '' and m120.get('7') == '', m120)
            first = pg.evaluate("""(T)=>{const td=document.querySelector(T+' tbody tr[data-seq="3"] td.frz-1'); return td.childNodes[0].nodeValue.trim()}""", T)
            ck('四-1 序號欄第一個節點仍是純數字「3」(「序號欄只有數字加鈕」那條自驗不被破壞)', first == '3', first)
            tt = pg.evaluate("""(T)=>document.querySelector(T+' tbody tr[data-seq="3"] td.frz-1 .pulled').title""", T)
            ck('四-2 標示有 title 說明原序號與為什麼不在原位', '原序號是 3' in tt and 'G1' in tt and '第一道' in tt, tt)
            glab = pg.evaluate("""(T)=>[...document.querySelectorAll(T+' td[data-group-cell]')].map(td=>td.dataset.groupLabel)""", T)
            ck('四-3 合併格上也標群的編號(G1、G2、G3),讓「併入 Gn」找得到對象', glab == ['G1', 'G2', 'G3'], glab)
            pg.click('#eolr-60'); pg.wait_for_timeout(2500)
            m60 = marks()
            ck('三 切到 60:標示依 60 的群 [2,4]——第 4 道標「↑ 併入 G1」;120 那些(3、5、8)不在', m60.get('4') == '↑ 併入 G1' and not any(m60.get(k) for k in ('3', '5', '8')), m60)
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    print('=' * 50)
    print('被拉上來的列標示:共 %d 條,通過 %d,沒過 %d%s' % (len(RES), sum(RES), len(RES) - sum(RES), '(--expect-red:舊版應該紅)' if RED else ''))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
