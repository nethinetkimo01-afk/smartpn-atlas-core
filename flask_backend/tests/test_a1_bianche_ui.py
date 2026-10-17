# -*- coding: utf-8 -*-
"""test_a1_bianche_ui.py — 編製表畫面【實按驗證】：C/S/A 取數改接後畫面真的照 Model 走。

真起隔離 serve.py + 真開 Chromium 真看那張表（不搜原始碼字串）。斷言：
  ① 未掛 Model 的列，裁斷/針車/成型格子**寫著「未掛Model」**（不是留白——留白會被讀成「不用人」）
  ② 掛上 Model 並填 MP → 重整後那一列顯示的就是 Model 的數字
  ③ 改 Model 的 MP → 畫面跟著變（源頭改即重算）
  ④ 清掉某一段 MP → 該格顯示「未填」，**合計也跟著顯示未填**（不把未填當 0 加出假合計）
  ⑤ 全程零 pageerror、零 5xx

跑法：ATLAS_D24_TEST_DB=<真形狀庫> python flask_backend/tests/test_a1_bianche_ui.py
"""
import os, shutil, socket, subprocess, sys, tempfile, time, json
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# 紅向框架(工單 20261017 第十六項第 1 件):本檔無紅向。
#   docstring/斷言名裡的「紅向」(負數被擋、未填不當 0 等)是正向那一輪裡的反例斷言(驗產品對壞輸入的正確反應),
#   不是「破壞產品後要翻紅」的紅向;本檔沒有任何破壞輪,故 verdicts 為空,不自行發明紅向。
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402
VERDICTS = []

FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get('ATLAS_D24_TEST_DB') or r'D:\smartpn-secrets\real_db_for_recon\atlas.db'
WORK = os.path.join(tempfile.gettempdir(), 'a1bz_%d.db' % os.getpid())
MONTH = '2026-06'
R = []


def check(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', n, ('  -- %s' % (d,)) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(base, t=25):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def login_cookie(base, user, pw):
    data = json.dumps({'username': user, 'password': pw}).encode()
    req = urllib.request.Request(base + '/api/login', data=data, method='POST',
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=5) as r:
        sc = r.headers.get('Set-Cookie', '')
    return sc.split(';')[0] if '=' in sc else ''


def _summary(srv):
    try:
        srv.terminate(); srv.wait(timeout=5)
    except Exception:
        pass
    g = sum(1 for _, ok in R if ok); b = len(R) - g
    print('\n' + '=' * 74)
    print('%d 綠 / %d 紅' % (g, b))
    if b:
        print('紅：')
        for n, ok in R:
            if not ok:
                print('  -', n)
    print('=' * 74)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 1 if b else 0


def main():
    if not os.path.isfile(SRC):
        print('[X] 找不到真形狀庫：%s（R21 換機視同未測）' % SRC)
        return 2
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2

    shutil.copyfile(SRC, WORK)
    for s in ('-shm', '-wal'):
        try: os.remove(WORK + s)
        except OSError: pass
    sys.path.insert(0, FB)
    import sqlite3
    c = sqlite3.connect(WORK)
    import migrate; migrate.apply_all(c, verbose=False); c.commit(); c.close()
    os.environ['ATLAS_DB'] = WORK
    import database as db
    if not db.verify_login('jim', 'uitest2026'):
        cc = sqlite3.connect(WORK)
        r0 = cc.execute("SELECT id FROM sys_users WHERE username='jim'").fetchone(); cc.close()
        if r0:
            db.update_user(r0[0], password='uitest2026')
        else:
            db.create_user('jim', 'Jim', 'admin', 'uitest2026')

    # 挑一個六月真的有訂單的真 ART（畫面上找得到它那一列）
    conn = db.get_conn()
    row = conn.execute(
        '''SELECT oa.art AS art, MIN(oa.header_id) AS hid FROM ds04_orders d
           JOIN ob_articles oa ON oa.art = d.art
           WHERE COALESCE(d.is_deleted,0)=0 GROUP BY oa.art ORDER BY oa.art LIMIT 1''').fetchone()
    conn.close()
    if not row:
        print('[X] 真形狀庫裡沒有「有訂單且有 ob_articles」的 ART'); return 2
    ART, HID = row['art'], row['hid']

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print('=' * 74)
        print('test_a1_bianche_ui — 編製表取數改接 實按（真形狀，ART=%s，port %d）' % (ART, port))
        print('=' * 74)
        if not check('P0 隔離 serve.py 起得來', wait_health(base), base):
            return _summary(srv)
        cookie = login_cookie(base, 'jim', 'uitest2026')
        check('P1 登入取得 session cookie', bool(cookie), cookie[:20] + '...')

        errors = []; bad_status = []
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx = br.new_context(base_url=base)
            name, val = (cookie.split('=', 1) + [''])[:2]
            ctx.add_cookies([{'name': name, 'value': val, 'url': base}])
            pg = ctx.new_page()
            pg.on('pageerror', lambda e: errors.append(str(e)))
            pg.on('response', lambda r: bad_status.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)
            pg.on('dialog', lambda d: d.accept())

            def open_bianche():
                pg.goto(base + '/bianche', wait_until='networkidle')
                try:
                    pg.select_option('#selMonth', MONTH)
                except Exception:
                    pass
                pg.wait_for_timeout(1200)

            def row_cells():
                """回傳畫面上 ART 那一列的 [裁斷, 針車, 成型, 协理给(input), 合計] 文字。"""
                return pg.evaluate('''(art) => {
                    for (const tr of document.querySelectorAll('#csaDetailContainer tr')) {
                        if (!tr.textContent.includes(art)) continue;
                        const tds = [...tr.children].map(td => (td.innerText || '').trim());
                        if (tds.length < 6) continue;
                        return {cut: tds[2], stch: tds[3], asm: tds[4], k: tds[6],
                                title: (tr.children[2] || {}).title || ''};
                    }
                    return null;
                }''', ART)

            open_bianche()
            check('①編製表頁載入（CSA 明細區出現）',
                  pg.locator('#csaDetailContainer').count() > 0)
            cells = row_cells()
            check('①-1 畫面上找得到該 ART 那一列（前提成立）', cells is not None, cells)
            check('②★未掛 Model → 裁斷格寫著「未掛Model」（不是留白）',
                  bool(cells) and cells['cut'] == '未掛Model', cells and cells['cut'])
            check('②-1 針車/成型同樣指名',
                  bool(cells) and cells['stch'] == '未掛Model' and cells['asm'] == '未掛Model',
                  cells and (cells['stch'], cells['asm']))
            check('②-2 合計也不假裝算得出來', bool(cells) and cells['k'] == '未掛Model',
                  cells and cells['k'])
            check('②-3 滑鼠提示指名要去哪裡補（不是只丟一個紅底）',
                  bool(cells) and '/models' in (cells['title'] or ''), cells and cells['title'])

            # ── 掛 Model + 填 MP（走真 API，同 Jim 在 /models 畫面上做的事）──
            m = db.create_model('BZUI-M1', display_name='編製表取數鞋', user='test',
                                cutting_mp=12.0, stitching_mp=24.0, assembly_mp=36.0)
            check('③建 Model 並填 MP', m.get('ok'), m)
            tr = db.transfer_arts([{'art': ART, 'header_id': HID}], m['model_id'], user='test')
            check('③-1 把該 ART 掛上 Model（真的搬動了）',
                  tr.get('ok') and tr.get('count') == 1, tr)

            open_bianche()
            cells = row_cells()
            check('④★重整後該列顯示的就是 Model 的 MP（12/24/36）',
                  bool(cells) and cells['cut'] == '12' and cells['stch'] == '24'
                  and cells['asm'] == '36', cells and (cells['cut'], cells['stch'], cells['asm']))
            check('④-1 合計 ＝ 12+24+36+协理给 ＝ 72', bool(cells) and cells['k'] == '72',
                  cells and cells['k'])

            # ── 改 MP → 畫面跟著變 ──
            db.set_model_mp(m['model_id'], cutting_mp=50.0, user='test')
            open_bianche()
            cells = row_cells()
            check('⑤★改 Model MP 12→50，畫面跟著變（源頭改即重算）',
                  bool(cells) and cells['cut'] == '50', cells and cells['cut'])
            check('⑤-1 合計跟著變 110', bool(cells) and cells['k'] == '110', cells and cells['k'])

            # ── 紅向：清掉一段 MP → 該格「未填」＋合計不得靜默當 0 ──
            db.set_model_mp(m['model_id'], stitching_mp='', user='test')
            open_bianche()
            cells = row_cells()
            check('⑥★清掉針車 MP → 該格寫「未填」', bool(cells) and cells['stch'] == '未填',
                  cells and cells['stch'])
            check('⑥-1 ★合計也顯示未填（沒把未填當 0 算出 86 這種假合計）',
                  bool(cells) and cells['k'] == '未填', cells and cells['k'])
            check('⑥-2 同列裁斷仍顯示 50（一段缺不拖垮其他段）',
                  bool(cells) and cells['cut'] == '50', cells and cells['cut'])

            db.set_model_mp(m['model_id'], stitching_mp=24.0, user='test')
            open_bianche()
            cells = row_cells()
            check('⑦補填回來後合計又算得出（110）', bool(cells) and cells['k'] == '110',
                  cells and cells['k'])

            check('⑧全程零 pageerror', not errors, errors[:3])
            check('⑧-1 全程零 5xx 回應', not bad_status, bad_status[:3])
            br.close()
    finally:
        pass
    return _summary(srv)


if __name__ == '__main__':
    sys.exit(main())
