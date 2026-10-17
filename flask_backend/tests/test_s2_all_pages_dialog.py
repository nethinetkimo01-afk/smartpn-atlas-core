# -*- coding: utf-8 -*-
r"""S2 全頁動態驗收：**14 頁**逐頁證明頁面內對話框真的活著。

**為什麼要「動態」而不是只靠靜態守衛**（三個坑各自只有動態抓得到）：
  ① **元件根本沒載到**：`atlas_dialog.js` 若用相對路徑，在 `/admin/users`、`/ie/<id>/detail`
     這種多段路由下會解成 `/admin/atlas_dialog.js` → 被登入守門**轉址到 /login**
     → **拿到一頁 HTML 當 JS 執行**，`window.AtlasDialog` 靜默不存在。
     ★靜態掃檔看不到這件事：檔案裡那行 `<script src=...>` 長得完全正確。
  ② **漏改 async**：變成**未處理的 promise rejection**，`page.on('pageerror')` **收不到**。
     ∴ 本檔另外掛 `unhandledrejection` 監聽器——**這是唯一看得到它的地方**。
  ③ **原生對話框沒清乾淨**：只要還有一個 `window.confirm/prompt/alert` 在動線上，
     使用者勾了 Chrome 的「防止此頁面產生其他對話方塊」之後那一步就會靜默失效。

**側算基準（oracle）從哪來**：
  · 「元件載到了」＝ `typeof window.AtlasDialog === 'object'`（在**真路由**上求值，不是讀檔）。
  · 「對話框真的出現」＝ DOM 裡 `#atlas-dlg` 存在且 `is_visible()`。
    **不是** `page.on('dialog')` 有沒有被呼叫 —— 那正是這個缺陷測不出來的原因。
  · 「取消不留痕」＝ 取消後 `#atlas-dlg` 數量回到 0，且全程 `native == []`。

**紅向怎麼做**：`--redproof` 先跑一輪沒破壞的正向取觀測值，再**實體**把 `/atlas_dialog.js` 的供應
  改成回傳一頁 HTML（模擬①那個轉址情境）再跑一輪；紅向框架（RF.judge）逐頁判 A 段的實得
  `typeof window.AtlasDialog` 是否改變且翻紅（程式判，不靠人判讀）；跑完自動還原並複驗 sha256。

★**未被本檔動態覆蓋的呼叫點**（不做無聲截斷，據實列出，見檔尾 `UNCOVERED`）：
  凡是「對話框藏在某個**網路回應之後**」或「需要先有版本/工序資料」的，本檔到不了，
  已逐條列名並說明理由，交由 I-12（真形狀重跑）覆蓋。
"""
import hashlib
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
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 's2all_%d.db' % os.getpid())
PW = 'uitest2026'
R = []

# ── 逐頁：路由 ＋ 要觸發的**真實產品函式**（全部都是「對話框在任何網路呼叫之前」的入口）──
#    ★用 evaluate 直呼產品函式而不是點按鈕：按鈕的可見性依賴資料與角色，
#      而本檔要驗的是「**元件 + async 接線**」。按鈕接線由既有各頁的功能測試負責。
PAGES = [
    ('ie_list.html',              '/ie-list',            [('newShoe()', 'prompt')]),
    ('models.html',               '/models',             [('renameModel(1,"X")', 'prompt'),
                                                          ('deleteModel(1,0)', 'confirm'),
                                                          ('renameShoe("X")', 'prompt'),
                                                          ('deleteShoe("X")', 'confirm'),
                                                          ('unassign("X",1)', 'confirm')]),
    ('admin_users.html',          '/admin/users',        [('deleteUser(999,"X")', 'confirm'),
                                                          ('quickUnassign(1,"u",1,"m")', 'confirm')]),
    ('backup_admin.html',         '/backup-admin',       [('doRestore("f","t")', 'confirm')]),
    ('equipment_types_admin.html', '/admin/equipment-types',
                                                         [('renameType(1,"X")', 'prompt'),
                                                          ('delType(1,"X")', 'confirm')]),
    ('recalc_cutting_admin.html', '/admin/recalc-cutting', [('apply()', 'confirm'),
                                                            ('rollback("f")', 'confirm')]),
    ('review_queue.html',         '/ie/reviews',         [('approve(1)', 'confirm'),
                                                          ('reject(1)', 'prompt')]),
    ('allocation.html',           '/allocation',         [('prefill()', 'confirm'),
                                                          ('fixDefaults()', 'confirm')]),
    ('ds04.html',                 '/ds04',               [('toggleLock()', 'confirm'),
                                                          ('delRow(1)', 'confirm'),
                                                          ('editVersionParams()', 'alert'),
                                                          ('renameVersion()', 'alert'),
                                                          ('deleteVersion()', 'alert')]),
    ('ds03_ob_interface.html',    '/ds03',               [('newRecord()', 'confirm')]),
    ('ie_detail.html',            '/ie/1',               [('removeArt("X")', 'confirm')]),
    ('ie_interface.html',         '/ie',                 [('addArtToModel(1,"X")', 'prompt'),
                                                          ('changeEolrModal(1)', 'prompt'),
                                                          ('delIeRecord(1,"X")', 'confirm'),
                                                          ('doRemoveArt("X","1",2)', 'confirm')]),
    ('ie_cell_detail.html',       '/ie/1/detail',        [('deleteRow(1)', 'confirm'),
                                                          ('newStage()', 'prompt'),
                                                          ('submitForReview()', 'confirm'),
                                                          ('withdrawReview()', 'confirm'),
                                                          ('showSaveModal()', 'alert')]),
    ('bianche.html',              '/bianche',            []),   # 走真 file input，見 B-bianche
]

UNCOVERED = [
    ('ie_cell_detail.html', 'doImport() 的覆蓋確認',
     '該 confirm 藏在後端回 need_confirm 之後 —— 要先有一份同區既有工序才到得了'),
    ('ie_cell_detail.html', 'switchStage() 的未存確認',
     '需要 pendingCount>0（畫面上先改過格子）'),
    ('ie_cell_detail.html', 'deleteStage()／unlockStage()／approveCurrentStage()',
     '三支第一行就是 `if (!STAGE) return` —— 需要先有版本資料'),
    ('ie_interface.html', 'doRemoveArt() 的「最後一個 ART」二次確認',
     '藏在後端回 needs_confirm 之後'),
    ('ds04.html', 'editVersionParams／renameVersion／deleteVersion 的**有版本**分支',
     '本檔跑的是「尚無版本」分支（一樣會出對話框）；有版本的 prompt 分支需先匯入 DS-04'),
    ('backup_admin.html', 'doRestore 的打字確認第二關',
     '要先通過第一關 confirm；本檔在第一關就取消（取消不留痕的驗證點）'),
]


CUR = None      # 紅向框架:收集 (fid, ok, got);got = 被測產品行為實得值
TRACK = True    # 紅向那一輪 = 證據,不計總表


def ck(n, ok, d='', fid=None, got=None):
    if TRACK:
        R.append((n, bool(ok)))
    if CUR is not None and fid is not None:
        CUR.append((fid, bool(ok), got))
    print('  %s %s%s' % ('[綠]' if ok else ('[紅]' if TRACK else '[紅](證據,不計總表)'), n, ('  <- %s' % d) if d else ''))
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


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import sqlite3
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK)
    migrate.apply_all(c, verbose=False)
    c.commit(); c.close()
    db.create_user('adm', '王管理', 'admin', PW)
    return db


INIT_JS = """
window.__unhandled = [];
window.addEventListener('unhandledrejection', function (e) {
  window.__unhandled.push(String((e.reason && e.reason.message) || e.reason));
});
"""


def run_pass(label, sync_playwright):
    """一輪完整動態驗收(起隔離 serve.py → 14 頁)。"""
    port = freeport()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('S2 全頁動態驗收%s　port %d' % (label, port))
    print('=' * 96)
    try:
        ck('P-0 隔離 serve.py 起得來', wait_health(base), base)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1500, 'height': 900})
            ctx.add_init_script(INIT_JS)
            pg = ctx.new_page()
            native = []
            pg.on('dialog', lambda d: (native.append('%s:%s' % (d.type, d.message[:40])), d.dismiss()))
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))

            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('adm')
            pg.locator('#password').fill(PW)
            pg.click('button[type=submit]')
            pg.wait_for_timeout(1200)
            ck('P-1 admin 登入成功（後面每一頁都靠這個 session）',
               '/login' not in pg.url, '實得 url=%s' % pg.url)

            fired_total = 0
            for fname, route, triggers in PAGES:
                errs.clear()
                pg.goto(base + route, wait_until='domcontentloaded')
                pg.wait_for_timeout(700)

                # ── A 段：元件在**真路由**上載得到（①那個坑唯一看得見的地方）──
                typ = pg.evaluate('typeof window.AtlasDialog')
                ck('A[%s] ★元件在真路由 %s 上載得到（typeof===object）' % (fname, route),
                   typ == 'object', '實得 typeof=%r' % typ, fid='A[%s]' % fname, got=typ)

                # ── B 段：逐個真入口觸發，斷言頁面內對話框出現 ──
                for call, kind in triggers:
                    before = pg.locator('#atlas-dlg').count()
                    pg.evaluate('() => { try { %s; } catch (e) { window.__unhandled.push("sync:"+e.message); } return true; }' % call)
                    ok_appeared = False
                    for _ in range(24):                    # 最多等 ~2.4s
                        if pg.locator('#atlas-dlg').count() == 1 and pg.locator('#atlas-dlg').is_visible():
                            ok_appeared = True
                            break
                        pg.wait_for_timeout(100)
                    ck('B[%s] %s → ★#atlas-dlg 出現在 DOM 且可見' % (fname, call),
                       ok_appeared,
                       '前 %d 個／後 %d 個' % (before, pg.locator('#atlas-dlg').count()))
                    if ok_appeared:
                        fired_total += 1
                        # 該有輸入框的要有；不該有的不能有（prompt vs confirm/alert 分得開）
                        has_input = pg.locator('#atlas-dlg-input').count() == 1
                        ck('B[%s] %s → 型別對得上（%s）' % (fname, call, kind),
                           has_input == (kind == 'prompt'),
                           '實得輸入框 %d 個' % pg.locator('#atlas-dlg-input').count())
                        pg.keyboard.press('Escape')
                        pg.wait_for_timeout(200)
                        ck('B[%s] %s → ★Esc 取消後對話框消失（取消不留痕）' % (fname, call),
                           pg.locator('#atlas-dlg').count() == 0)
                    else:
                        pg.evaluate('() => window.AtlasDialog && window.AtlasDialog.close()')

                unh = pg.evaluate('() => window.__unhandled || []')
                ck('C[%s] ★★全程零「未處理的 promise rejection」（漏改 async 唯一看得到的地方）' % fname,
                   not unh, '實得 %s' % unh[:3])
                ck('C[%s] 全程零 JS 例外（pageerror）' % fname, not errs, '實得 %s' % errs[:2])

            # ── bianche：走**真的 file input**，證明按鈕/事件接線也是通的 ──
            tmpf = os.path.join(os.environ.get('TEMP', '/tmp'), 's2_dummy_%d.xlsx' % os.getpid())
            with open(tmpf, 'wb') as f:
                f.write(b'PK\x03\x04dummy')
            pg.goto(base + '/bianche', wait_until='domcontentloaded')
            pg.wait_for_timeout(900)
            pg.evaluate('() => { window.__unhandled = []; }')
            inp = pg.locator('input[type=file][onchange*="uploadDs04"]')
            ck('B[bianche.html] 前提：DS-04 上傳的 file input 找得到', inp.count() == 1,
               '實得 %d 個' % inp.count())
            if inp.count() == 1:
                inp.set_input_files(tmpf)                 # ★真的觸發 onchange → uploadDs04
                ok_appeared = False
                for _ in range(24):
                    if pg.locator('#atlas-dlg').count() == 1 and pg.locator('#atlas-dlg').is_visible():
                        ok_appeared = True
                        break
                    pg.wait_for_timeout(100)
                ck('B[bianche.html] ★真的選檔 → 版本命名對話框出現（不是 window.prompt）',
                   ok_appeared, '#atlas-dlg 實得 %d 個' % pg.locator('#atlas-dlg').count())
                if ok_appeared:
                    fired_total += 1
                    pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
                    ck('B[bianche.html] ★取消不留痕：對話框消失且 file input 已清空',
                       pg.locator('#atlas-dlg').count() == 0
                       and pg.evaluate('() => document.querySelector(\'input[type=file][onchange*="uploadDs04"]\').value') == '')
                unh = pg.evaluate('() => window.__unhandled || []')
                ck('C[bianche.html] ★★全程零未處理的 promise rejection', not unh, '實得 %s' % unh[:3])
            try:
                os.remove(tmpf)
            except OSError:
                pass

            # ── 全域：從頭到尾一個原生對話框都不能有 ──
            ck('Z-1 ★★全程**零原生對話框**（14 頁、所有入口加總）',
               not native, '實得 %d 個：%s' % (len(native), native[:5]))
            ck('Z-2 真的有東西被觸發（否則上面那條是空的綠燈）',
               fired_total >= 25, '實得觸發並出框 %d 次' % fired_total)
            br.close()
    finally:
        try:
            srv.terminate(); srv.wait(timeout=10)
        except Exception:
            pass
        pass


def main():
    global CUR, TRACK
    redproof = '--redproof' in sys.argv[1:]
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

    dlg_path = os.path.join(ROOT, 'atlas_dialog.js')
    sha_before = sha256(dlg_path)
    VERDICTS = []
    try:
        CUR = [] if redproof else None
        run_pass('（正向）' if redproof else '', sync_playwright)
        base_rows, CUR = CUR, None
        if redproof:
            sys.path.insert(0, os.path.join(ROOT, 'tools'))
            import redframe as RF
            # ★紅向：把元件內容換成一頁 HTML —— 正是「相對路徑被轉址到 /login」時瀏覽器拿到的東西。
            # ★一律用**二進位**讀寫（文字模式在 Windows 會把 \n 寫成 \r\n，還原後位元不一樣）。
            with open(dlg_path, 'rb') as f:
                backup = f.read()
            broken = b'<!doctype html><html><body>login page</body></html>\n'
            mech = None if broken != backup else '破壞沒下成功:換上的內容與原檔相同'
            red_rows = []
            try:
                if mech is None:
                    with open(dlg_path, 'wb') as f:
                        f.write(broken)
                    with open(dlg_path, 'rb') as f:
                        if f.read() != broken:
                            mech = '破壞沒下成功:寫入後讀回不是 HTML'
                if mech is None:
                    CUR, TRACK = red_rows, False
                    try:
                        run_pass('（★紅向模式:atlas_dialog.js 換成 HTML）', sync_playwright)
                    except Exception as ex:   # noqa: BLE001
                        print('  (紅向中斷:%s: %s)' % (ex.__class__.__name__, str(ex)[:200]))
                    finally:
                        CUR, TRACK = None, True
            finally:
                with open(dlg_path, 'wb') as f:
                    f.write(backup)
                ck('紅向-還原 元件檔還原後 sha256 與動手前逐字元相同',
                   sha256(dlg_path) == sha_before,
                   '前 %s／後 %s' % (sha_before[:12], sha256(dlg_path)[:12]))
            base_obs = RF.observations(base_rows)
            for fname, _r, _t in PAGES:      # 每一頁的 A 段都必須轉紅 → 逐頁一個判定
                v = RF.judge('atlas_dialog.js 換成 HTML → %s' % fname, 'A[%s]' % fname, base_obs, red_rows, mech)
                VERDICTS.append(v)
                print('  ' + v.line())
                ck('紅向框架判定 A[%s]:%s' % (fname, v.state), v.counted)
    finally:
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s)
            except OSError:
                pass

    print('\n' + '-' * 96)
    print('★本檔**未**動態覆蓋的呼叫點（不做無聲截斷，逐條列名）：')
    for f, what, why in UNCOVERED:
        print('   · %-24s %-42s %s' % (f, what, why))
    print('-' * 96)

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('S2 全頁動態驗收： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    if VERDICTS:
        print('紅向框架:' + RF.summary(VERDICTS))
        if os.environ.get('RF_REPORT'):
            _j.dump({'reds': [{'name': v.name, 'target': v.target, 'state': v.state, 'why': v.why} for v in VERDICTS]},
                    open(os.environ['RF_REPORT'], 'w', encoding='utf-8'), ensure_ascii=False)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
