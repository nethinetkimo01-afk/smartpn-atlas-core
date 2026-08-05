# -*- coding: utf-8 -*-
r"""★母本鐵則：**只能按 model 進入製程明細表編輯**，鞋名層／ART 層都不行。

**Jim 實測抓到的違規**：原本 `dblclick` 綁在整列 `<tr>` 上，而鞋名／ART 是 rowspan 的
儲存格 → **點那一列任何地方都會進編輯**，等於鞋名和 ART 也成了入口。
入口必須綁在**那一格**，不是那一列。

**側算基準**：不是看按鈕在不在，是**真的雙擊下去看網址有沒有變**（進沒進編輯頁）；
再加端點層——鞋名／ART 沒有對應的編輯 API（不是只把前端藏起來）。
**前提斷言**：model 那條路必須是**通的**（否則「都進不去」可能只是頁面壞了）。
**紅向**：把鞋名／ART 也開放成入口 → 本測試必須紅（見 mutate 腳本）。

跑法：python flask_backend/tests/test_edit_entry_model_only.py
"""
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

import _atlas_dlg_helper as _dlg   # ★頁面內對話框的測試側回應器（見該檔檔頭）

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'entry_%d.db' % os.getpid())
SHOE, MK = '100', '100-1'
ARTS = ['100-1-1', '100-1-2']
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
        print('=' * 80)
        print('★入口鐵則：只能按 model 進編輯（鞋名／ART 不行）　port %d' % port)
        print('=' * 80)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page()
            _dlg.install(pg)      # ★頁面內對話框回應器（中樞 2026-08-05 換掉 window.prompt）
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            PROMPT = _dlg.Answer(pg)   # 用法與原本的 {'v': ...} 相同
            pg.on('dialog', lambda d: d.accept(PROMPT['v']) if d.type == 'prompt' else d.accept())
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'jim'); pg.fill('#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)

            # 建資料：ART + 鞋名 + Model（走真畫面）
            pg.goto(base + '/ie', wait_until='networkidle'); pg.wait_for_timeout(1000)
            pg.click('#btn-new-model'); pg.wait_for_timeout(400)
            pg.fill('#nm-name', SHOE); pg.fill('#nm-art', ', '.join(ARTS))
            pg.click('text=建立'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            PROMPT['v'] = SHOE; pg.click('#btn-new-shoe'); pg.wait_for_timeout(600)
            pg.locator('tr.mrow').first.click(button='right'); pg.wait_for_timeout(350)
            PROMPT['v'] = MK; pg.locator('#ctx-newmodel').click(); pg.wait_for_timeout(1300)
            row = 'tr.mrow[data-key="%s"]' % MK
            ck('前置 列表出現該 Model', pg.locator(row).count() >= 1)
            mid = int(pg.locator(row).first.get_attribute('data-model'))

            def try_dblclick(sel, label):
                """雙擊某一格，回 (是否進了編輯頁, 停在哪個網址)。"""
                pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1100)
                loc = pg.locator(sel).first
                if loc.count() == 0:
                    return None, '（找不到 %s）' % label
                loc.dblclick(); pg.wait_for_timeout(1600)
                return ('/ie-edit' in pg.url), pg.url

            # ① 前提：model 那格是**通的**（否則「都進不去」可能只是頁面壞了）
            ok_m, url_m = try_dblclick('%s td.mk' % row, 'model 格')
            ck('①-前提 ★雙擊 model 那一格 → **進得了**編輯頁（對照組）', ok_m is True, url_m)

            # ② 鞋名格：不得進編輯
            ok_s, url_s = try_dblclick('%s td.shoe' % row, '鞋名格')
            ck('② ★雙擊鞋名 → **不進**編輯頁', ok_s is False, url_s)

            # ③ ART 格：不得進編輯
            ok_a, url_a = try_dblclick('%s td.arts-cell' % row, 'ART 格')
            ck('③ ★雙擊 ART → **不進**編輯頁', ok_a is False, url_a)

            # ④ 端點層：鞋名／ART 沒有編輯 API（不是只藏前端）
            def probe(url):
                return pg.evaluate(
                    """async (u) => { const r = await fetch(u,{method:'PUT',
                        headers:{'Content-Type':'application/json'},
                        body: JSON.stringify({eolr:60,segment:'cutting',zone:'裁斷機',
                                              seq:1,normal_time:1})}); return r.status; }""", url)
            s_ok = probe('/api/model/%d/ie_row' % mid)
            ck('④-前提 ★對照組：從 Model 打編輯 API 是**通的**', s_ok in (200, 400), 'HTTP %s' % s_ok)
            s1 = probe('/api/shoe_name/%s/ie_row' % SHOE)
            s2 = probe('/api/art/%s/ie_row' % ARTS[0])
            ck('④ ★鞋名層的編輯 API **不存在**', s1 in (404, 405), 'HTTP %s' % s1)
            ck('④ ★ART 層的編輯 API **不存在**', s2 in (404, 405), 'HTTP %s' % s2)

            ck('零錯誤 全程零 pageerror', not errs, errs[:2])
            br.close()
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass
    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 80); print('%d 綠 / %d 紅' % (g, r))
    for n_, ok in R:
        if not ok: print('  紅 - %s' % n_)
    print('=' * 80)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
