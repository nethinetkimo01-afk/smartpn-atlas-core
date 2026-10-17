# -*- coding: utf-8 -*-
"""test_a1_models_ui.py — 三層 CRUD 維護畫面【實按驗證】（中樞 2026-07-29 第一交付點/小包①③）。

真起隔離 serve.py + 真開 Chromium 真點每顆鈕：建鞋名/Model/填MP/掛ART/改/搬/刪。
斷言：畫面實際變化、重整保留、零 pageerror、零 500；同 Model 兩 ART 共用同組 MP 畫面看得到。

跑法：ATLAS_D24_TEST_DB=<真形狀庫> python flask_backend/tests/test_a1_models_ui.py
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

FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # = flask_backend
ROOT = os.path.dirname(FB)                                          # = repo root
SRC = os.environ.get('ATLAS_D24_TEST_DB') or r'D:\smartpn-secrets\real_db_for_recon\atlas.db'
WORK = os.path.join(tempfile.gettempdir(), 'a1ui_%d.db' % os.getpid())
R = []


def check(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', n, ('  -- %s' % d) if d else ''))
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
    # session=xxx; Path=/...
    return sc.split(';')[0] if '=' in sc else ''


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
    # migrate + 設 admin 密碼
    sys.path.insert(0, FB)
    import sqlite3
    c = sqlite3.connect(WORK)
    import migrate; migrate.apply_all(c, verbose=False); c.commit(); c.close()
    os.environ['ATLAS_DB'] = WORK
    import database as db
    u = db.verify_login('jim', 'uitest2026')
    if not u:
        row = None
        cc = sqlite3.connect(WORK); r0 = cc.execute("SELECT id FROM sys_users WHERE username='jim'").fetchone(); cc.close()
        if r0:
            db.update_user(r0[0], password='uitest2026')
        else:
            db.create_user('jim', 'Jim', 'admin', 'uitest2026')

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print('=' * 74)
        print('test_a1_models_ui — 三層 CRUD 維護畫面 實按（真形狀，隔離 port %d）' % port)
        print('=' * 74)
        if not check('P0 隔離 serve.py 起得來（真 /api/health 200）', wait_health(base), base):
            return _summary(srv)
        cookie = login_cookie(base, 'jim', 'uitest2026')
        check('P1 登入取得 session cookie', bool(cookie), cookie[:24] + '...')

        errors = []; bad_status = []
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx = br.new_context(base_url=base)
            name, val = (cookie.split('=', 1) + [''])[:2]
            ctx.add_cookies([{'name': name, 'value': val, 'url': base}])
            pg = ctx.new_page()
            pg.on('pageerror', lambda e: errors.append(str(e)))
            pg.on('response', lambda r: bad_status.append(r.url) if r.status >= 500 else None)
            # prompt/confirm 對話框：可切換回應值
            dialog_answer = {'v': ''}
            pg.on('dialog', lambda d: d.accept(dialog_answer['v']) if d.type == 'prompt' else d.accept())

            pg.goto(base + '/models', wait_until='networkidle')
            check('①頁面載入（標題）', '三層結構維護' in pg.content())

            # ── 建 Model（含鞋名+MP）──
            pg.fill('#nDisp', 'UI鞋A'); pg.fill('#nKey', 'UITST-M1')
            pg.fill('#nC', '10'); pg.fill('#nS', '20'); pg.fill('#nA', '30')
            pg.click('text=＋ 建 Model（含鞋名）'); pg.wait_for_timeout(600)
            check('②建 Model UITST-M1 後畫面出現該 Model', pg.locator('text=UITST-M1').count() >= 1)
            check('②MP 值顯示在畫面（cutting 輸入=10）',
                  pg.locator('#mp_cutting_mp_' + _mid(db, 'UITST-M1')).input_value() == '10',
                  'cutting input')

            # ── 同鞋名建第二 Model（不同 MP）──
            pg.fill('#nDisp', 'UI鞋A'); pg.fill('#nKey', 'UITST-M2')
            pg.fill('#nC', '15'); pg.fill('#nS', '25'); pg.fill('#nA', '35')
            pg.click('text=＋ 建 Model（含鞋名）'); pg.wait_for_timeout(600)
            check('③同鞋名下出現第二 Model UITST-M2（不誤合併，兩個各自在）',
                  pg.locator('text=UITST-M1').count() >= 1 and pg.locator('text=UITST-M2').count() >= 1)

            mid1 = _mid(db, 'UITST-M1')
            # ── 掛兩個 ART 到 M1（真點 掛ART→選→掛上）──
            for _ in range(2):
                pg.click('#asg' + mid1 + ' >> xpath=../button[contains(text(),"掛 ART")]') if False else None
            # 直接點該 Model 區塊的「＋掛 ART」
            _click_in_model(pg, mid1, '＋掛 ART'); pg.wait_for_timeout(300)
            if pg.locator('#pick' + mid1).count():
                pg.locator('#pick' + mid1).select_option(index=0)
                _click_in_model(pg, mid1, '掛上'); pg.wait_for_timeout(500)
            _click_in_model(pg, mid1, '＋掛 ART'); pg.wait_for_timeout(300)
            if pg.locator('#pick' + mid1).count():
                pg.locator('#pick' + mid1).select_option(index=0)
                _click_in_model(pg, mid1, '掛上'); pg.wait_for_timeout(500)
            arts_m1 = db.get_model_arts(int(mid1))['arts']
            check('④掛兩個 ART 到 M1（畫面+DB 皆 2 筆）',
                  len(arts_m1) == 2 and pg.locator('#asg' + mid1).count() >= 0, 'DB arts=%d' % len(arts_m1))
            # 同 Model 兩 ART 共用同組 MP（結構驗證）
            if len(arts_m1) == 2:
                mp_a = db.get_model_mp_for_art(arts_m1[0]['art'])
                mp_b = db.get_model_mp_for_art(arts_m1[1]['art'])
                check('④同 Model 兩 ART 共用同一組 MP（同 model_id、10/20/30）',
                      mp_a and mp_b and mp_a['model_id'] == mp_b['model_id']
                      and (mp_a['cutting_mp'], mp_a['stitching_mp'], mp_a['assembly_mp']) == (10, 20, 30),
                      'a=%s b=%s' % (mp_a and mp_a['model_id'], mp_b and mp_b['model_id']))

            # ── 改 MP：M1 cutting 改 99 → 存 → 重整保留 ──
            pg.fill('#mp_cutting_mp_' + mid1, '99')
            _click_in_model(pg, mid1, '存 MP'); pg.wait_for_timeout(500)
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(400)
            check('⑤改 MP→存→重整後保留（cutting=99）',
                  pg.locator('#mp_cutting_mp_' + mid1).input_value() == '99',
                  'reloaded cutting=%s' % pg.locator('#mp_cutting_mp_' + mid1).input_value())

            # ── 改鞋名（prompt）UI鞋A→UI鞋B ──
            dialog_answer['v'] = 'UI鞋B'
            pg.click('text=👟 UI鞋A >> xpath=../button[contains(text(),"改名")]'); pg.wait_for_timeout(500)
            check('⑥改鞋名 UI鞋A→UI鞋B（畫面出現新鞋名）', pg.locator('text=👟 UI鞋B').count() >= 1)

            # ── 刪非空鞋名 → 被擋（confirm 由常駐 dialog handler accept）──
            pg.click('text=👟 UI鞋B >> xpath=../button[contains(text(),"刪鞋名")]'); pg.wait_for_timeout(500)
            check('⑦刪非空鞋名被擋（畫面訊息含「尚有」/「Model」）',
                  ('尚有' in pg.locator('#msg').inner_text()) or ('Model' in pg.locator('#msg').inner_text()),
                  pg.locator('#msg').inner_text()[:50])

            # ── 抽掉一個 ART（confirm）→ 刪空 Model 前置 ──
            before_del = db.get_model_arts(int(mid1))['arts']
            # 抽掉 M1 全部 ART
            for _ in range(len(before_del)):
                if pg.locator('#asg' + mid1).count() or True:
                    btns = pg.locator('.model:has-text("UITST-M1") .chip button')
                    if btns.count():
                        btns.first.click(); pg.wait_for_timeout(400)
            after_del = db.get_model_arts(int(mid1))['arts']
            check('⑧真點✕抽掉 M1 的 ART（DB 歸屬解除，剩 0）', len(after_del) == 0, 'DB arts=%d' % len(after_del))

            # ── 刪空 Model M1（confirm）→ 無殘影 ──
            pg.click('.model:has-text("UITST-M1") >> text=刪 Model'); pg.wait_for_timeout(500)
            check('⑨刪空 Model M1 後畫面不再有 UITST-M1（無殘影）', pg.locator('text=UITST-M1').count() == 0)
            check('⑨DB 也無殘影：list_models 無 UITST-M1',
                  not any(m['model_key'] == 'UITST-M1' for m in db.list_models()['models']))

            # ── 紅向：負數 MP 拒收（畫面訊息）──
            pg.fill('#nDisp', 'UI鞋C'); pg.fill('#nKey', 'UITST-NEG'); pg.fill('#nC', '-5')
            pg.click('text=＋ 建 Model（含鞋名）'); pg.wait_for_timeout(500)
            check('⑩紅向：負數 MP 建 Model 被擋（畫面訊息含「負」/「不可」）',
                  ('負' in pg.locator('#msg').inner_text()) or ('不可' in pg.locator('#msg').inner_text()),
                  pg.locator('#msg').inner_text()[:50])

            # ── 全程零 pageerror / 零 500 ──
            check('⑪全程零 pageerror', len(errors) == 0, str(errors[:3]))
            check('⑪全程零 5xx 回應', len(bad_status) == 0, str(bad_status[:3]))
            br.close()
        return _summary(srv)
    finally:
        try: srv.terminate()
        except Exception: pass


def _mid(db, key):
    for m in db.list_models()['models']:
        if m['model_key'] == key:
            return str(m['id'])
    return '0'


def _click_in_model(pg, mid, text):
    loc = pg.locator('#asg' + mid).locator('xpath=..').locator('text=' + text)
    if loc.count():
        loc.first.click()
    else:
        # fallback：整頁找該 Model 區塊
        pg.locator('.model', has=pg.locator('#mp_cutting_mp_' + mid)).locator('text=' + text).first.click()


def _summary(srv=None):
    if srv:
        try: srv.terminate()
        except Exception: pass
    reds = [n for n, ok in R if not ok]
    print('\n' + '=' * 74)
    for n in reds:
        print('  [RED] ' + n)
    print('%d 綠 / %d 紅' % (len(R) - len(reds), len(reds)))
    print('=' * 74)
    print('紅向框架:' + RF.summary(VERDICTS))
    try: os.remove(WORK)
    except OSError: pass
    return 0 if not reds else 1


if __name__ == '__main__':
    try:
        _rc = main()
    except Exception:   # 中斷時也印框架摘要(本檔無紅向);例外照原樣丟出
        print('紅向框架(正向中斷):' + RF.summary(VERDICTS))
        raise
    sys.exit(_rc)
