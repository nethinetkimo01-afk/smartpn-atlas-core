# -*- coding: utf-8 -*-
r"""★錯二②③（Jim 2026-08-03）：生産目標改為【取值欄】，讀排程表。

F-051：**生産目標 ＝ 排程表取值（`ds04_orders.per_hour_output`），鍵 ＝ 部門 + ART**；
「生産目標 ＝ 3600 ÷ 標準時間」**作廢**。
「已確認」＝ 排程表確認視窗按過（`/ds04` 的 `#btnConfirm` → `toggleLock` → `ds04_lock` 有列）。

驗（真畫面，四個狀態各走一遍）：
  T-1 裁斷四個分區欄組都補回「生産目標」欄（type A/C/M/E 逐一列名）
  T-2 ★未匯入 → 顯示「—」，**不顯示 0**、**不等於 3600÷標時**
  T-3 ★已匯入但未確認 → 仍「—」，畫面說得出為什麼
  T-4 ★確認後 → 顯示排程表那個值（逐格對）
  T-5 ★改標時 → 生産目標**不變**（它不是 3600÷標時；這條專治舊公式偷偷跑回來）
  T-6 ★同一 Model 的 ART 在不同部門有不同值 → 「—」＋列出，不硬挑一個
  T-7 生産目標格仍鎖死不可填（取值欄不是手填欄）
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
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
SHOTS = os.path.join(ROOT, '00_HANDOFF', 'screenshots')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'f051_%d.db' % os.getpid())
R = []
EOLR = 60
SHOT_N = [350]
ART1, ART2 = 'F051-ART-1', 'F051-ART-2'
PHO = 135.0          # 排程表小時排量（生産目標）
PHO2 = 96.0          # 另一個部門的不同值（驗多值 fail-loud）
# 裁斷機 D1：3600/300/4*12/1 = 36 秒 → 舊公式會算出 3600/36 = 100（正是要證明它不再出現）
D1 = {'part': 'D1', 'cat': '皮', 'il': '1', 'lay': '4', 'qty': '12', 'cph': '300'}
OLD_FORMULA = 100.0


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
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


def shot(pg, name):
    SHOT_N[0] += 1
    p = os.path.join(SHOTS, '%d_%s.png' % (SHOT_N[0], name))
    pg.screenshot(path=p, full_page=True)
    print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))


def typein(pg, sel, value):
    loc = pg.locator(sel)
    loc.click()
    loc.press_sequentially(str(value), delay=10)
    pg.wait_for_timeout(30)


def cell(z, seq, cls):
    return 'tr[data-zone="%s"][data-seq="%d"] input.%s' % (z, seq, cls)


def tg(pg, z='裁斷機', seq=1):
    return pg.locator(cell(z, seq, 'tg-out')).input_value().strip()


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'uitest2026')
    db.create_user('ed', '陳員工', 'data_entry', 'uitest2026')
    cc = sqlite3.connect(WORK)
    ed = cc.execute("SELECT id FROM sys_users WHERE username='ed'").fetchone()[0]
    cc.close()
    m = db.create_model('F051-M1', 'F051-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, ART1, eolr=EOLR, user='mgr')
    return db, m, ed


def sql(stmt, args=()):
    c = sqlite3.connect(WORK); c.execute(stmt, args); c.commit(); c.close()


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    os.makedirs(SHOTS, exist_ok=True)
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    db, MID, EDID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('錯二②③ F-051：生産目標 ＝ 排程表取值　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        cc = sqlite3.connect(WORK)
        pre = tuple(cc.execute('SELECT (SELECT COUNT(*) FROM ds04_orders),'
                               '(SELECT COUNT(*) FROM ds04_lock)').fetchone())
        cc.close()
        ck('P1 ★前提自證：排程表真的還沒匯入、也沒確認', pre == (0, 0),
           'ds04_orders=%d ds04_lock=%d' % pre)
        rq = urllib.request.Request(base + '/api/login', method='POST',
                                    headers={'Content-Type': 'application/json'},
                                    data=_j.dumps({'username': 'mgr',
                                                   'password': 'uitest2026'}).encode())
        with urllib.request.urlopen(rq) as f:
            cookie = (f.getheader('Set-Cookie') or '').split(';')[0]
        rq = urllib.request.Request(base + '/api/model/%d/assign' % MID, method='POST',
                                    headers={'Content-Type': 'application/json',
                                             'Cookie': cookie},
                                    data=_j.dumps({'user_id': EDID}).encode())
        urllib.request.urlopen(rq).read()

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1900, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            typein(pg, '#username', 'ed'); typein(pg, '#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            url = base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR)
            pg.goto(url, wait_until='networkidle'); pg.wait_for_timeout(1600)

            # ════ T-1 四個分區欄組都有生産目標 ════
            print('\n-- T-1 裁斷四個分區欄組都補回「生産目標」欄 --')
            #  type A 裁斷機／type C ATOM／type M 裁斷手工／type E 移印
            # 欄數 ＝ 1(序號) + cols；裁斷機另加 6 組 post × 3
            for zname, ty, want in (('裁斷機', 'A', 29), ('ATOM', 'C', 9),
                                    ('裁斷手工', 'M', 6), ('移印', 'E', 6)):
                names = pg.eval_on_selector_all(
                    'table.zt[data-zone="%s"] thead tr:nth-child(2) th' % zname,
                    "els => els.map(e => e.innerText.replace(/\\s+/g,' ').trim())")
                ck('T-1 %s（type %s）有「生産目標」欄' % (zname, ty), '生産目標' in names,
                   '實得 %d 欄：%s' % (len(names), '｜'.join(n or '(序號)' for n in names)))
                ck('T-1b %s 欄數 = %d' % (zname, want), len(names) == want,
                   '實得 %d' % len(names))
            shot(pg, 'f051_T1_裁斷四分區都有生産目標')

            # ════ T-2 未匯入 → 「—」，且不等於 3600÷標時 ════
            print('\n-- T-2 排程表未匯入 → 「—」（不顯示 0、不算公式）--')
            for cls, v in D1.items():
                typein(pg, cell('裁斷機', 1, cls), v)
            pg.wait_for_timeout(300)
            st = pg.locator(cell('裁斷機', 1, 'st-out')).input_value().strip()
            ck('T-2a 標時算得出來（前提，否則 T-2b 是空測）', abs(float(st) - 36.0) < 1e-9,
               '標時實得 %r（期望 36）' % st)
            v = tg(pg)
            ck('T-2b ★生産目標 ＝「—」', v == '—', '實得 %r' % v)
            ck('T-2c ★不是 0', v != '0', '實得 %r' % v)
            ck('T-2d ★★不是舊公式 3600÷36 = %s（舊公式沒有偷偷跑回來）' % OLD_FORMULA,
               v != str(OLD_FORMULA) and v != '100', '實得 %r' % v)
            why = pg.locator('#ptnote').inner_text().strip()
            ck('T-2e 畫面說得出為什麼是「—」', '尚未匯入' in why or '還沒有' in why,
               '#ptnote 實得 %r' % why)
            shot(pg, 'f051_T2_未匯入_顯示破折號')
            # 真人流程：填完就存（後面要重載好幾次，沒存的列重載就沒了）
            pg.click('#btn-save'); pg.wait_for_timeout(1600)
            ck('T-2f 存得下（後續重載才有列可對）', '已儲存' in pg.locator('#msg').inner_text(),
               '#msg 實得 %r' % pg.locator('#msg').inner_text())

            # ════ T-3 已匯入但未確認 → 仍「—」 ════
            print('\n-- T-3 已匯入但未按「確認本月資料」→ 仍「—」--')
            sql("INSERT INTO ds04_orders (dept,lean,model_name,art,order_no,qty,"
                "per_hour_output,created_at,is_deleted) VALUES (?,?,?,?,?,?,?,?,0)",
                ('1部', 'L1', 'F051-SHOE', ART1, 'O-1', 600, PHO, '2026-08-03'))
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1600)
            v = tg(pg)
            ck('T-3a ★匯入了但沒確認 → 仍是「—」', v == '—', '實得 %r' % v)
            why = pg.locator('#ptnote').inner_text().strip()
            ck('T-3b 畫面明講是「還沒確認」', '確認' in why, '#ptnote 實得 %r' % why)
            shot(pg, 'f051_T3_已匯入未確認_仍破折號')

            # ════ T-4 確認後 → 顯示排程表那個值 ════
            print('\n-- T-4 按過確認（ds04_lock 有列）→ 顯示排程表的值 --')
            sql("INSERT INTO ds04_lock (month,locked_at,locked_by) VALUES (?,?,?)",
                ('2026-08', '2026-08-03 00:00:00', 'mgr'))
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1600)
            v = tg(pg)
            ck('T-4 ★生産目標 ＝ 排程表 per_hour_output ＝ %s' % PHO,
               abs(float(v) - PHO) < 1e-9, '實得 %r' % v)
            why = pg.locator('#ptnote').inner_text().strip()
            ck('T-4b 有值時不再顯示「為什麼是 —」', why == '', '#ptnote 實得 %r' % why)
            shot(pg, 'f051_T4_確認後_顯示排程表值')

            # ════ T-5 改標時 → 生産目標不變 ════
            print('\n-- T-5 改標時 → 生産目標不變（它不是 3600÷標時）--')
            typein(pg, cell('裁斷機', 1, 'cph'), '')
            pg.locator(cell('裁斷機', 1, 'cph')).fill('600')
            pg.locator(cell('裁斷機', 1, 'cph')).dispatch_event('input')
            pg.wait_for_timeout(400)
            st2 = pg.locator(cell('裁斷機', 1, 'st-out')).input_value().strip()
            v2 = tg(pg)
            ck('T-5a 標時真的變了（前提自證）', st2 != st, '標時 %r → %r' % (st, st2))
            ck('T-5b ★★標時變了但生産目標**一格不變** ＝ %s' % PHO,
               abs(float(v2) - PHO) < 1e-9,
               '生産目標實得 %r（若變成 3600÷%s ＝ 舊公式跑回來了）' % (v2, st2))
            shot(pg, 'f051_T5_改標時_生産目標不變')

            # ════ T-7 仍鎖死不可填 ════
            info = pg.eval_on_selector(cell('裁斷機', 1, 'tg-out'),
                                       'e => ({dis:e.disabled, ro:e.readOnly})')
            ck('T-7 ★生産目標格仍鎖死不可填（取值欄不是手填欄）',
               info['dis'] is True, 'disabled=%s readOnly=%s' % (info['dis'], info['ro']))

            # ════ T-6 多值 → fail-loud ════
            print('\n-- T-6 同一 Model 的 ART 在不同部門有不同生産目標 → 不硬挑 --')
            rq = urllib.request.Request(
                base + '/api/model/%d/add_art' % MID, method='POST',
                headers={'Content-Type': 'application/json', 'Cookie': cookie},
                data=_j.dumps({'art': ART2}).encode())
            urllib.request.urlopen(rq).read()
            sql("INSERT INTO ds04_orders (dept,lean,model_name,art,order_no,qty,"
                "per_hour_output,created_at,is_deleted) VALUES (?,?,?,?,?,?,?,?,0)",
                ('2部', 'L2', 'F051-SHOE', ART2, 'O-2', 400, PHO2, '2026-08-03'))
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1600)
            v3 = tg(pg)
            ck('T-6a ★多值時顯示「—」（不取第一筆、不取平均）', v3 == '—', '實得 %r' % v3)
            why = pg.locator('#ptnote').inner_text().strip()
            ck('T-6b 畫面明講是「多個不同的生産目標」', '多個不同' in why,
               '#ptnote 實得 %r' % why)
            shot(pg, 'f051_T6_多值_failloud')
            ck('T-8 全程 0 個 JS 例外', not errs,
               ('例外：' + '／'.join(errs[:3])) if errs else '0 個')
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('錯二 F-051 結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
