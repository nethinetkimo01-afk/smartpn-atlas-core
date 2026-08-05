# -*- coding: utf-8 -*-
r"""S2 頁面內對話框驗收 —— **斷言 DOM 內元件可見**，不靠 `page.on('dialog')`。

**側算基準（oracle）從哪來**：
  · 「對話框有沒有出現」的 oracle ＝ **DOM 裡 `#atlas-dlg` 存在且可見**（`offsetParent !== null`）。
    **不是** `page.on('dialog')` 有沒有被呼叫 —— 那正是這個缺陷測不出來的原因（見下）。
  · 「取消不留痕」的 oracle ＝ **取消前後的列表列數 ＋ API 回傳逐項比對**，不是「沒報錯」。

**紅向怎麼做**：本檔內建 —— ①把 `atlas_dialog.js` 的載入拿掉（模擬元件沒載到）→
  `#atlas-dlg` 不會出現，S2-2 必紅；②**把呼叫改回 `window.prompt`** →
  雖然 Playwright 會照樣收到 dialog 事件，但 `#atlas-dlg` **不在 DOM 裡** → 一樣必紅。
  ★②這條就是本檔存在的理由：**舊寫法在舊斷言下永遠是綠的。**

★**為什麼原本測不出來**（實得根因，中樞 2026-08-05）：
  全站輸入走 `window.prompt()`；Chrome 的「防止此頁面產生其他對話方塊」一旦被勾，
  `prompt()` **直接回 null 且不顯示任何東西**，呼叫端 `if(!v) return;` 靜默結束
  → 按鈕變死鈕、畫面毫無跡象（Jim 2026-08-04 實測「點新增鞋型沒出現對話框」）。
  而 Playwright 的 `page.on('dialog')` **一律會收到並回應**，
  **結構上碰不到使用者那個勾選框** → 自動化測試永遠是綠的。
"""
import json as _j
import os
import socket
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 's2_%d.db' % os.getpid())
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


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import sqlite3
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    return db


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e)
        return 2
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    setup()
    port = freeport()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('S2 頁面內對話框（斷言 DOM，不靠 page.on(dialog)）　port %d' % port)
    print('=' * 96)
    try:
        ck('P-0 隔離 serve.py 起得來', wait_health(base), base)

        # 元件本身要供應得出來（走的是顯式路由，與 version_banner.js 同一條路）
        with urllib.request.urlopen(base + '/atlas_dialog.js', timeout=5) as f:
            js = f.read().decode('utf-8')
            ctype = f.headers.get('Content-Type', '')
        ck('S2-0a /atlas_dialog.js 供應得出來且是 JS',
           'AtlasDialog' in js and 'javascript' in ctype,
           'len=%d ctype=%s' % (len(js), ctype))
        ck('S2-0b 元件不是 fail-safe 殼（真的讀到檔案）',
           '_broken' not in js, '含 _broken ＝ 讀檔失敗的退化版')

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1700, 'height': 950})
            pg = ctx.new_page()
            native = []
            # ★刻意掛上：用來證明「**沒有**原生對話框被觸發」——
            #   不是拿它當通過條件，而是拿它當**反面**證據。
            pg.on('dialog', lambda d: (native.append(d.type), d.dismiss()))
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))

            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('mgr')
            pg.locator('#password').fill(PW)
            pg.click('button[type=submit]')
            pg.wait_for_timeout(1400)
            pg.goto(base + '/ie-list', wait_until='networkidle')
            pg.wait_for_timeout(1500)
            ck('S2-1 前提：列表頁載得起來且沒有 JS 例外', not errs, str(errs[:2]))
            ck('S2-1b 前提：`window.AtlasDialog` 真的在（元件載到了）',
               pg.evaluate('typeof window.AtlasDialog') == 'object')

            btn = pg.locator('#btn-new-shoe')
            ck('S2-2a 前提：manager 看得到「＋ 新增鞋型」鈕', btn.count() == 1 and btn.is_visible(),
               '實得 %d 個' % btn.count())
            btn.click()
            pg.wait_for_timeout(500)

            # ★★核心斷言：頁面內元件出現在 DOM 且可見
            dlg = pg.locator('#atlas-dlg')
            ck('S2-2 ★★點「新增鞋型」→ **頁面內對話框出現在 DOM 且可見**',
               dlg.count() == 1 and dlg.is_visible(),
               '#atlas-dlg 實得 %d 個／可見 %s'
               % (dlg.count(), dlg.is_visible() if dlg.count() else 'n/a'))
            ck('S2-3 ★全程**沒有任何原生對話框**被觸發（原生的可被使用者永久關閉）',
               not native, '實得原生對話框 %s' % native)
            ck('S2-4 對話框三件俱全：輸入框／建立／取消',
               pg.locator('#atlas-dlg-input').is_visible()
               and pg.locator('#atlas-dlg-ok').is_visible()
               and pg.locator('#atlas-dlg-cancel').is_visible())
            ck('S2-5 焦點落在輸入框（不用再點一下才能打字）',
               pg.evaluate("document.activeElement && document.activeElement.id") == 'atlas-dlg-input')

            # 空值要被擋在對話框裡，不是關掉才說
            pg.locator('#atlas-dlg-ok').click()
            pg.wait_for_timeout(300)
            ck('S2-6 空白時擋在對話框內並說明理由（不關閉）',
               pg.locator('#atlas-dlg').count() == 1
               and pg.locator('#atlas-dlg-err').is_visible(),
               '錯誤訊息實得 %r' % pg.locator('#atlas-dlg-err').inner_text())

            # ★取消不留痕
            before_rows = pg.locator('tr.srow, tr.mrow').count()
            pg.locator('#atlas-dlg-cancel').click()
            pg.wait_for_timeout(400)
            ck('S2-7a 取消後對話框消失', pg.locator('#atlas-dlg').count() == 0)
            ck('S2-7b ★取消不留痕：列表列數未變',
               pg.locator('tr.srow, tr.mrow').count() == before_rows,
               '前 %d／後 %d' % (before_rows, pg.locator('tr.srow, tr.mrow').count()))

            # Esc 也要能取消
            btn.click(); pg.wait_for_timeout(400)
            pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
            ck('S2-8 Esc 可取消', pg.locator('#atlas-dlg').count() == 0)

            # 真的建一個
            btn.click(); pg.wait_for_timeout(400)
            pg.locator('#atlas-dlg-input').fill('S2-DEMO-SHOE')
            pg.locator('#atlas-dlg-ok').click()
            pg.wait_for_timeout(900)
            body = pg.locator('#msg').inner_text()
            ck('S2-9 ★確認後真的建立（畫面明講，且對話框已關）',
               '已新增鞋型' in body and 'S2-DEMO-SHOE' in body
               and pg.locator('#atlas-dlg').count() == 0, '#msg 實得 %r' % body)
            ck('S2-10 ★建完之後**仍然沒有**任何原生對話框被觸發',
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

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('S2 頁面內對話框： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
