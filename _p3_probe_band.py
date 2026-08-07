# -*- coding: utf-8 -*-
r"""P-3 補查：凍結區的欄是否**連續**（底色分隔要成立，前提是那一段真的是一段）。

截圖上看到 `# ｜ 材料類別 ｜ 部件名稱` —— 上色的是第 0、2 欄，第 1 欄沒上色。
若 `sticky` 也是這個形狀，那「凍結區」在結構上根本不是連續的一段：
橫捲時 `材料類別` 會滑到 `部件名稱` 底下，而**兩欄疊在一起是安靜的**（看起來只是欄不見了）。
本檔**只查不改**，逐欄印出 class／position／left／實際 x。
"""
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.abspath(__file__)) + os.sep + 'flask_backend'
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'p3probe_%d.db' % os.getpid())
EOLR, PW = 120, 'p3probe2026'


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def main():
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    c = sqlite3.connect(WORK)
    uid = c.execute('SELECT id FROM sys_users WHERE username=?', ('ed',)).fetchone()[0]
    c.close()
    m = db.create_model('P3-M1', 'P3-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'P3-ART-1', eolr=EOLR, user='mgr')
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
               PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=2); break
        except Exception:
            time.sleep(0.5)
    rq = urllib.request.Request(base + '/api/login', method='POST',
                                headers={'Content-Type': 'application/json'},
                                data=_j.dumps({'username': 'mgr', 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        ck = (f.getheader('Set-Cookie') or '').split(';')[0]
    rq = urllib.request.Request(base + '/api/model/%d/assign' % m, method='POST',
                                headers={'Content-Type': 'application/json', 'Cookie': ck},
                                data=_j.dumps({'user_id': uid}).encode())
    urllib.request.urlopen(rq)
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1600, 'height': 1000}).new_page()
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (m, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1500)
            for zn in ('裁斷機', '裁斷手工', 'YINGHUI'):
                info = pg.evaluate("""(zn)=>{
                  const t=document.querySelector('table.zt[data-zone="'+zn+'"]');
                  if(!t) return null;
                  return [...t.querySelectorAll('thead tr.hdr2 th')].slice(0,6).map((e,i)=>{
                    const s=getComputedStyle(e);
                    return {i:i, txt:e.textContent.replace(/\\s+/g,' ').trim(),
                            cls:e.className, pos:s.position, left:s.left, bg:s.backgroundColor};
                  });
                }""", zn)
                print('\n== %s ==' % zn)
                if not info:
                    print('   （分區不存在）'); continue
                for d in info:
                    print('  [%d] %-10s class=%-18s position=%-8s left=%-6s bg=%s'
                          % (d['i'], d['txt'] or '(空)', d['cls'], d['pos'], d['left'], d['bg']))
                frz = [d['i'] for d in info if 'frz' in d['cls']]
                cont = frz == list(range(len(frz)))
                print('  → 上色/凍結欄索引 %s；**連續？ %s**' % (frz, '是' if cont else '★否'))
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    return 0


if __name__ == '__main__':
    sys.exit(main())
