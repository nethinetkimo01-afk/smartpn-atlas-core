# -*- coding: utf-8 -*-
r"""IE 一覽「每個 Model 一列、MP 就地可填」實按驗證（Jim 真機驗出 2026-07-31）。

**側算基準**：畫面上看到／填進去的值，一律回頭用 **sqlite3 直查 `model` 表**當獨立基準對，
不拿同一支 API 的欄位互比。API 若整條壞掉，直查那一側不會跟著壞。

**紅向怎麼做**：
  ① 改 A 這個 Model 的格子 → **B、C 兩個 Model 的 8 格逐格比對必須 0 變動**（互不覆蓋）；
  ② 填負數 → 畫面必須擋下且**值要退回原本的**（不留一個「看起來存好了」的畫面）；
  ③ 重整後值還在（存進 DB 了，不是只留在畫面上）。

現場情境（Jim 在 129 上看到的）：鞋名底下三個 Model 被迫共用 EOLR 60/120 那兩組 MP。
本測試證明：改完之後畫面上一個 Model 一列，各填各的。

跑法：python flask_backend/tests/test_a1_ie_model_mp_ui.py
"""
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 紅向框架(工單 20261017 第十六項第 1 件):本檔無紅向。
#   docstring/斷言名裡的「紅向」(負數被擋、未填不當 0 等)是正向那一輪裡的反例斷言(驗產品對壞輸入的正確反應),
#   不是「破壞產品後要翻紅」的紅向;本檔沒有任何破壞輪,故 verdicts 為空,不自行發明紅向。
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402
VERDICTS = []

FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get('ATLAS_D24_TEST_DB') or r'D:\smartpn-secrets\real_db_for_recon\atlas.db'
WORK = os.path.join(tempfile.gettempdir(), 'iempui_%d.db' % os.getpid())
SEGS = ('cutting_mp', 'stitching_mp', 'assembly_mp', 'stock_mp')
SHOE = 'UIMP-鞋名'
PLAN = {
    'UIMP-A': (11.0, 21.0, 31.0, 41.0),
    'UIMP-B': (12.0, 22.0, 32.0, 42.0),
    'UIMP-C': (13.0, 23.0, 33.0, 43.0),
}
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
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


def raw(mid):
    c = sqlite3.connect(WORK); c.row_factory = sqlite3.Row
    r = c.execute('SELECT %s FROM model WHERE id=?' % ','.join(SEGS), (mid,)).fetchone()
    c.close()
    return tuple(r[s] for s in SEGS) if r else None


def main():
    if not os.path.isfile(SRC):
        print('[X] 找不到真形狀庫：%s（R21 換機視同未測）' % SRC); return 2
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2

    shutil.copyfile(SRC, WORK)
    for s in ('-shm', '-wal'):
        try: os.remove(WORK + s)
        except OSError: pass
    sys.path.insert(0, FB)
    c = sqlite3.connect(WORK)
    import migrate; migrate.apply_all(c, verbose=False); c.commit(); c.close()
    os.environ['ATLAS_DB'] = WORK
    import database as db
    if not db.verify_login('jim', 'uitest2026'):
        cc = sqlite3.connect(WORK)
        r0 = cc.execute("SELECT id FROM sys_users WHERE username='jim'").fetchone(); cc.close()
        if r0: db.update_user(r0[0], password='uitest2026')
        else:  db.create_user('jim', 'Jim', 'admin', 'uitest2026')

    # ── 種出 Jim 的形狀：一個鞋名、三個 Model，各自四段不同；ART 分掛 ────────────
    ids = {}
    for k, mp in PLAN.items():
        res = db.create_model(k, SHOE, 'test', cutting_mp=mp[0], stitching_mp=mp[1],
                              assembly_mp=mp[2], stock_mp=mp[3])
        ids[k] = res.get('model_id')
    conn = db.get_conn()
    arts = conn.execute('SELECT art, header_id FROM ob_articles ORDER BY id LIMIT 3').fetchall()
    conn.close()
    for (k, a) in zip(PLAN.keys(), arts):
        db.transfer_arts([{'art': a['art'], 'header_id': a['header_id']}], to_model_id=ids[k])

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print('=' * 74)
        print('IE 一覽：每個 Model 一列、MP 就地可填（真形狀，隔離 port %d）' % port)
        print('=' * 74)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        ck('P0-前提 三個 Model 都種好且 id 互不相同（否則下面在測同一顆）',
           len(set(ids.values())) == 3, ids)

        errs, bad = [], []
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append('%s %s' % (r.status, r.url)) if r.status >= 500 else None)
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'jim'); pg.fill('#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie', wait_until='networkidle')
            pg.wait_for_timeout(1500)

            rows = pg.locator('tr.tr-model-mp')
            ck('① 畫面真的出現「每個 Model 一列」', rows.count() >= 3, '實得 %d 列' % rows.count())

            def inp(k, seg):
                return pg.locator('input.mp-inp[data-model="%d"][data-seg="%s"]' % (ids[k], seg))

            shown = {k: tuple((inp(k, s).input_value() or '') for s in SEGS) for k in PLAN}
            ck('② ★畫面上三個 Model 各顯示自己的四段（與直查 model 表逐格相同）',
               all(all(float(shown[k][i]) == PLAN[k][i] for i in range(4)) for k in PLAN), shown)
            ck('②-1 ★三組數字在畫面上真的互不相同（否則是在看三份一樣的東西）',
               len(set(shown.values())) == 3, list(shown.values()))

            before = {k: raw(ids[k]) for k in PLAN}
            box = inp('UIMP-A', 'cutting_mp')
            box.fill('77.5'); box.press('Tab'); pg.wait_for_timeout(1200)
            ck('③ ★就地改 A 的裁斷 → DB 真的變成 77.5（存的是那個 Model）',
               raw(ids['UIMP-A'])[0] == 77.5, '實得 %s' % (raw(ids['UIMP-A']),))
            after = {k: raw(ids[k]) for k in PLAN}
            moved = [(k, i, before[k][i], after[k][i]) for k in ('UIMP-B', 'UIMP-C')
                     for i in range(4) if before[k][i] != after[k][i]]
            ck('③-1 ★★另外兩個 Model 共 8 格逐格比對，變動 0 格（互不覆蓋）',
               not moved, '變動 %d 格%s' % (len(moved), moved[:3] if moved else ''))
            ck('③-2 A 自己沒改到的三段也沒被動到（只改那一格）',
               after['UIMP-A'][1:] == before['UIMP-A'][1:],
               '%s → %s' % (before['UIMP-A'], after['UIMP-A']))

            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1500)
            ck('④ ★重整後值還在（真的存進 DB，不是只留在畫面上）',
               inp('UIMP-A', 'cutting_mp').input_value() == '77.5',
               inp('UIMP-A', 'cutting_mp').input_value())

            pg.on('dialog', lambda d: d.accept())
            b2 = inp('UIMP-B', 'stock_mp')
            b2.fill('-9'); b2.press('Tab'); pg.wait_for_timeout(1500)
            ck('⑤ ★紅向：填負數被擋，DB 一格沒動',
               raw(ids['UIMP-B'])[3] == PLAN['UIMP-B'][3],
               '實得 %s（期望 %s）' % (raw(ids['UIMP-B'])[3], PLAN['UIMP-B'][3]))
            # ★數值比較，不比字串：畫面會顯示 "42"、期望值是 42.0，字串比會判成不符——
            #   那是斷言在挑格式，不是在測「值有沒有退回」（假紅同樣有害，坑#3）。
            ck('⑤-1 ★被擋之後畫面把值退回原本的（不留「看起來存好了」的畫面）',
               (b2.input_value() or '').strip() != '' and
               float(b2.input_value()) == float(PLAN['UIMP-B'][3]),
               '畫面 %r／期望 %r' % (b2.input_value(), PLAN['UIMP-B'][3]))

            e2 = inp('UIMP-C', 'stock_mp')
            e2.fill(''); e2.press('Tab'); pg.wait_for_timeout(1200)
            ck('⑥ ★清空 ＝ 明確存成未填(NULL)，不是存成 0（未填≠0）',
               raw(ids['UIMP-C'])[3] is None, '實得 %r' % (raw(ids['UIMP-C'])[3],))

            ck('⑦ 全程零 pageerror', not errs, errs[:2])
            ck('⑦-1 全程零 5xx 回應', not bad, bad[:2])
            br.close()
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 74)
    print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 74)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if r == 0 else 1


if __name__ == '__main__':
    try:
        _rc = main()
    except Exception:   # 中斷時也印框架摘要(本檔無紅向);例外照原樣丟出
        print('紅向框架(正向中斷):' + RF.summary(VERDICTS))
        raise
    sys.exit(_rc)
