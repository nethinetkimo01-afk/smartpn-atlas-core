# -*- coding: utf-8 -*-
r"""I-A 出口證據：對話框元件的**真畫面截圖** ＋ 三條硬指標。

出口（Jim 2026-08-05「逐項交付」）：
  ① 全站 `window.prompt/confirm` ＝ **0**
  ② 點「新增鞋型」**出對話框**的截圖
  ③ 紅向：改回 `window.prompt` **必紅**（由 `test_s2_all_pages_dialog.py --redproof` 提供）

截圖存 `00_HANDOFF/screenshots/I-A/`。
★用**合成資料**（BS-SHOE / BS-ART-1），不碰真形狀庫 —— 截圖是 PNG，leak gate 掃不到，
  拍真資料就等於用截圖洩漏（交接單第 3 條坑）。
"""
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots', 'I-A')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'ia_%d.db' % os.getpid())
PW = 'uitest2026'
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close()
    return p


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
        print('[X] playwright 不可用：%s' % e)
        return 2
    os.makedirs(SHOTS, exist_ok=True)

    # ── ① 靜態硬指標：全站殘留計數 ──────────────────────────────────────────
    pat = re.compile(r'(?<![.\w])(prompt|confirm)\s*\(')
    residual = []
    for f in sorted(os.listdir(ROOT)):
        if not f.endswith('.html'):
            continue
        txt = open(os.path.join(ROOT, f), encoding='utf-8').read()
        for i, ln in enumerate(txt.split('\n'), 1):
            s = ln.strip()
            if pat.search(ln) and not s.startswith(('//', '*', '/*', '<!--')):
                residual.append('%s:%d' % (f, i))
    ck('I-A① 全站 window.prompt/confirm 殘留 ＝ 0（註解不計）',
       not residual, '實得 %d 處：%s' % (len(residual), residual[:5]))

    n_pages = sum(1 for f in os.listdir(ROOT)
                  if f.endswith('.html')
                  and 'atlas_dialog.js' in open(os.path.join(ROOT, f), encoding='utf-8').read())
    ck('I-A① 前提：真的有頁面掛上元件（否則上一條是空的綠燈）',
       n_pages >= 14, '實得 %d 頁' % n_pages)

    # ── ② 真畫面截圖 ────────────────────────────────────────────────────────
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import sqlite3
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shots = []
    try:
        ck('I-A 前提：隔離 serve.py 起得來', wait_health(base), base)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1500, 'height': 900})
            pg = ctx.new_page()
            native = []
            pg.on('dialog', lambda d: (native.append(d.type), d.dismiss()))

            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('mgr'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1200)

            def shot(name):
                p = os.path.join(SHOTS, name)
                pg.screenshot(path=p, full_page=True)
                shots.append(name)
                print('     [截圖] 00_HANDOFF/screenshots/I-A/%s' % name)

            shot('01_列表頁_按下之前.png')
            pg.locator('#btn-new-shoe').click()
            pg.wait_for_timeout(600)
            dlg = pg.locator('#atlas-dlg')
            ck('I-A② ★點「＋ 新增鞋型」→ 頁面內對話框出現在 DOM 且可見',
               dlg.count() == 1 and dlg.is_visible(),
               '#atlas-dlg 實得 %d 個' % dlg.count())
            shot('02_點新增鞋型_對話框出現.png')

            pg.locator('#atlas-dlg-ok').click(); pg.wait_for_timeout(400)
            ck('I-A② 空白被擋在對話框內並說明理由（不關閉）',
               pg.locator('#atlas-dlg').count() == 1
               and pg.locator('#atlas-dlg-err').is_visible(),
               '錯誤訊息實得 %r' % pg.locator('#atlas-dlg-err').inner_text())
            shot('03_空白被擋在框內.png')

            pg.locator('#atlas-dlg-input').fill('BS-SHOE')
            pg.locator('#atlas-dlg-ok').click(); pg.wait_for_timeout(1000)
            body = pg.locator('#msg').inner_text()
            ck('I-A② 確認後真的建立（畫面明講，且對話框已關）',
               '已新增鞋型' in body and pg.locator('#atlas-dlg').count() == 0,
               '#msg 實得 %r' % body)
            shot('04_建立成功_對話框已關.png')

            ck('I-A③ ★★全程**零原生對話框**（原生的可被使用者永久關閉）',
               not native, '實得 %s' % native)
            br.close()
    finally:
        try:
            srv.terminate(); srv.wait(timeout=10)
        except Exception:
            pass
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s)
            except OSError:
                pass

    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 90)
    print('I-A 出口證據： %d 綠 / %d 紅　截圖 %d 張' % (g, b, len(shots)))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 90)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
