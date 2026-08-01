# -*- coding: utf-8 -*-
r"""A 包：確認畫面上**沒有可點的更新鈕**（Jim 令 2026-08-01）。

理由：員工誤觸「立即更新／有新版本點擊更新」會跳鑰匙失效。
A 包先無更新鈕；未來更新走「按介面即套用自包裹更新包」。

**側算基準**：不是搜原始碼字串，而是**真開瀏覽器**在每個畫面上找
「可點的更新元件」（button/連結/有 onclick 的東西且文字含更新字樣）。
**紅向**：注入一顆可點的更新鈕 → 本測試必須抓到（見 mutate 腳本）。

跑法：python flask_backend/tests/test_no_update_button.py
"""
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'noupd_%d.db' % os.getpid())
PAGES = ['/ie', '/ie-list', '/selfcheck', '/models']
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % (d,)) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    for s in ('', '-shm', '-wal'):
        try: os.remove(WORK + s)
        except OSError: pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    if not db.verify_login('jim', 'uitest2026'):
        cc = sqlite3.connect(WORK)
        r0 = cc.execute("SELECT id FROM sys_users WHERE username='jim'").fetchone(); cc.close()
        if r0: db.update_user(r0[0], password='uitest2026')
        else:  db.create_user('jim', 'Jim', 'admin', 'uitest2026')

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print('=' * 78)
        print('A 包：畫面上沒有可點的更新鈕　port %d' % port)
        print('=' * 78)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page()
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'jim'); pg.fill('#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)

            # 前提：抓得到頁面上其它可點的東西（否則「找不到更新鈕」可能只是選擇器壞了）
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            n_any = pg.evaluate(
                """() => Array.from(document.querySelectorAll('button,a[href],[onclick]'))
                        .filter(e => e.offsetParent !== null).length""")
            ck('P0-前提 ★選擇器抓得到可點元件（否則下面 0 命中沒有意義）', n_any > 0,
               '/ie-list 可點元件 %d 個' % n_any)

            hits_all = []
            for path in PAGES:
                pg.goto(base + path, wait_until='networkidle'); pg.wait_for_timeout(1100)
                hits = pg.evaluate(
                    """() => Array.from(document.querySelectorAll('button,a[href],[onclick]'))
                        .filter(e => {
                          const t=(e.textContent||'')+' '+(e.getAttribute('onclick')||'');
                          return /更新|doUpdate/.test(t);
                        })
                        .map(e => (e.tagName+'#'+(e.id||'?')+':'+(e.textContent||'').trim().slice(0,20)))""")
                ck('★%s 沒有可點的更新元件' % path, not hits, hits or '0 個')
                hits_all += hits
            ck('★★全部畫面合計：可點的更新元件 0 個', not hits_all, hits_all or '0 個')
            br.close()
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass
    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 78); print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 78)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
