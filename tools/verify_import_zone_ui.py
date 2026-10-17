# -*- coding: utf-8 -*-
"""C-1397 真畫面驗收(中樞 20261012 條 1):分區匯入(import_model_ie_zone / 畫面『匯入』)遇到目標 Model 沒有對應工序組時,
畫面必須明確說:『有 N 格未匯入:目標 Model 沒有對應的工序組／缺的組:〈逐一列名〉／要匯入請先在目標 Model 建立這些工序組,再重匯』。
不得自動建組、不得靜默吞掉。

做法:隔離庫(臨時)+ 隔離 serve.py + 真瀏覽器、被指派的 editor 身分,真跑畫面上的匯入處理函式 doImport(),讀 #msg。
  情境 A 目標完全沒有組 → 缺 3 組全列名
  情境 B 目標有其中 1 組 → 只列缺的 2 組,對得上的那組值有進去
  情境 C(紅向對照)目標 3 組都有 → 不得出現『未匯入』,訊息是成功樣式
  python tools/verify_import_zone_ui.py
"""
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _outname import stamped      # 量測輸出不得覆寫(中樞 20261012_0850 條 3)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FB = os.path.join(ROOT, 'flask_backend')
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '分區匯入畫面_20261012')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'impzone_%d.db' % os.getpid())
PW = 'uitest2026'
EOLR = 120
RES = []
GROUPS = [('印线', 'post_marking', 120.0), ('削皮', 'post_skiving', 80.0), ('涂边', 'post_edge', 60.0)]


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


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


def login_cookie(base, user):
    rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'},
                                data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, path, cookie, method='GET', body=None):
    rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body).encode() if body is not None else None,
                                headers={'Content-Type': 'application/json', 'Cookie': cookie})
    with urllib.request.urlopen(rq) as f:
        return _j.loads(f.read().decode('utf-8'))


def mk_groups(c, mid, names):
    for i, (nm, lk, _v) in enumerate(GROUPS, start=1):
        if nm in names:
            c.execute('INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,legacy_key,active) VALUES(?,?,?,?,?,?,1)',
                      (mid, 'cutting', '裁斷機', i, nm, lk))


def main():
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    for s_ in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s_)
        except OSError:
            pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    c = sqlite3.connect(WORK)
    ed_id = c.execute("SELECT id FROM sys_users WHERE username='ed'").fetchone()[0]
    c.close()
    src = db.create_model('SRC-M', 'SRC', 'mgr')['model_id']
    db.add_art_to_model(src, 'SRC-ART-1', eolr=EOLR, user='mgr')
    tA = db.create_model('TGT-A', 'TGT', 'mgr')['model_id']
    tB = db.create_model('TGT-B', 'TGT', 'mgr')['model_id']
    tC = db.create_model('TGT-C', 'TGT', 'mgr')['model_id']
    for i_, t_ in enumerate((tA, tB, tC), 1):          # 目標要有 ART 才能分派給 editor(該 ART 無任何 post 值,不會建組)
        db.add_art_to_model(t_, 'TGT-ART-%d' % i_, eolr=EOLR, user='mgr')
    c = sqlite3.connect(WORK)
    mk_groups(c, src, [g[0] for g in GROUPS])
    mk_groups(c, tB, ['印线'])
    mk_groups(c, tC, [g[0] for g in GROUPS])
    c.commit(); c.close()

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ck('隔離 serve.py 起得來', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        for m in (src, tA, tB, tC):
            call(base, '/api/model/%d/assign' % m, mgr, 'POST', {'user_id': ed_id})
        ed = login_cookie(base, 'ed')
        c = sqlite3.connect(WORK)
        ops = {r[0]: r[1] for r in c.execute("SELECT name_zh,id FROM model_post_op WHERE model_id=?", (src,))}
        c.close()
        r = call(base, '/api/model/%d/ie_row' % src, ed, 'PUT',
                 {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1, 'part_name': 'D1', 'layers_per_cut': 4,
                  'qty_per_pair': 12, 'cut_per_hour': 300, 'interlock_cut': 1,
                  'post_values': [{'op_id': ops[nm], 'std': v} for nm, _k, v in GROUPS]})
        ck('前提:來源 Model 一列帶 3 組 post 值寫得進去', r.get('ok') is not False, r)

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)

            def run(tag, tgt):
                pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (tgt, EOLR), wait_until='networkidle')
                pg.wait_for_timeout(1200)
                pg.evaluate("([z,p])=>doImport(z,p)", ['裁斷機', {'model_id': src, 'name': 'SRC-M'}])
                pg.wait_for_timeout(1500)
                m = pg.locator('#msg')
                txt = m.inner_text(); cls = m.get_attribute('class') or ''
                pg.screenshot(path=stamped(os.path.join(OUT, '%s.png' % tag)), full_page=False)
                c = sqlite3.connect(WORK)
                n_grp = c.execute("SELECT COUNT(*) FROM model_post_op WHERE model_id=?", (tgt,)).fetchone()[0]
                n_val = c.execute("SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id WHERE p.model_id=? AND v.std IS NOT NULL", (tgt,)).fetchone()[0]
                c.close()
                return txt, cls, n_grp, n_val

            txt, cls, n_grp, n_val = run('A_目標沒有任何組', tA)
            print('--- A 畫面訊息 ---\n' + txt + '\n---')
            ck('A 畫面說「有 3 格未匯入」', '有 3 格未匯入' in txt, txt)
            ck('A 逐一列出缺的 3 組(印线、削皮、涂边)', all(n in txt for n in ('印线', '削皮', '涂边')) and '缺的組' in txt, txt)
            ck('A 說明怎麼補:先建工序組再重匯', '要匯入請先在目標 Model 建立這些工序組,再重匯' in txt, txt)
            ck('A 訊息是錯誤/警示樣式(不是綠色成功)', 'err' in cls, cls)
            ck('A 沒有自動建組(目標組數仍 0)且值 0 格', n_grp == 0 and n_val == 0, (n_grp, n_val))

            txt, cls, n_grp, n_val = run('B_目標只有印线', tB)
            print('--- B 畫面訊息 ---\n' + txt + '\n---')
            ck('B 只說 2 格未匯入、只列缺的「削皮、涂边」,不列已對上的「印线」',
               '有 2 格未匯入' in txt and '削皮' in txt and '涂边' in txt and '缺的組:削皮' in txt.replace(' ', '') and '印线' not in txt.split('缺的組')[1], txt)
            ck('B 對得上的那組值有進去(1 格),且沒有自動多建組(組數仍 1)', n_val == 1 and n_grp == 1, (n_grp, n_val))

            txt, cls, n_grp, n_val = run('C_目標三組都有_紅向對照', tC)
            print('--- C 畫面訊息 ---\n' + txt + '\n---')
            ck('C(紅向對照)三組都對得上 → 不出現「未匯入」,成功樣式,3 格值都進去',
               '未匯入' not in txt and 'ok' in cls and 'err' not in cls and n_val == 3, (txt, cls, n_val))
            ck('全程 0 個 JS 例外', not errs, errs[:2])
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
        for s_ in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s_)
            except OSError:
                pass
    print('=' * 50)
    print('分區匯入畫面:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), sum(RES), len(RES) - sum(RES), OUT))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
