# -*- coding: utf-8 -*-
r"""★c-2c（129 上線直接阻斷）：manager 從畫面新建 Model 後掛不上第一個 ART。

129 現場 `model=0`，所有 Model 都要 manager 從零建；建完掛不上 ART ＝ 系統不能用。

本檔在**真畫面**上走完整條動線，全程 Playwright + 截圖：
    建鞋型 → 建 Model → 掛第一個 ART → 掛第二個 ART → 分派給 editor
    → editor 看得到 → 雙擊進得去 → 存一格 → 重開值還在
同時驗 F-064：第二個 ART 掛進來時 Model 的 IE 表**一格不變**（前後 bit 比對）。

★紅向（ATLAS_C2C_REDBACK=1）：把修復抽掉（前端傳 hids[0]、後端不建 header）
  → A-3「掛得上第一個 ART」必紅。
"""
import hashlib
import json as _j
import os
import tempfile  # noqa: E402  E2:測試產物預設改暫存區
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

import _atlas_dlg_helper as _dlg   # ★頁面內對話框的測試側回應器（見該檔檔頭）

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
# E2(2026-10-17 統籌紅線):測試產物預設不得寫進資料中心 ⇒ 沒設 SMARTPN_TEST_OUT 時落在暫存區
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(tempfile.gettempdir(), 'smartpn_test_out')), 'screenshots')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'c2c_%d.db' % os.getpid())
R = []
EOLR = 60
SHOT_N = [300]          # 本檔截圖從 3xx 起，不覆蓋既有 1xx/2xx


def expand_posts(pg):
    """★I-UI §三之二：post 欄群**預設收合**（徽章）→ 要碰那三欄就得先展開。
    產品行為沒變鬆，是這支測試原本略過了「點開」這一步。"""
    pg.evaluate("()=>document.querySelectorAll('table.zt[data-zone]')"
                ".forEach(t=>expandAllPosts(t.dataset.zone,true))")
    pg.wait_for_timeout(150)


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
    # ★I-UI §三之二：post 欄群**預設收合成徽章** → 目標看不到就先把該分區展開。
    #   （產品行為沒放寬；是這支測試原本略過了「點開」那一步。）
    if not loc.is_visible():
        pg.evaluate("()=>document.querySelectorAll('table.zt[data-zone]')"
                    ".forEach(t=>expandAllPosts(t.dataset.zone,true))")
        pg.wait_for_timeout(150)
    # ★★C-741(2026-08-21,E8/G-32):★連刀那一格已經是真的 `<select>` ——
    #   ★對 `<select>` 逐字敲鍵盤 = 瀏覽器【按字母跳 option】,★選到哪一個不受控;
    #   ★∴ 先問 tagName,★是 SELECT 就【真的用選的】。★其餘格子照舊逐字敲。
    if (loc.first.evaluate('e => e.tagName') or '').upper() == 'SELECT':
        loc.first.select_option(str(value))
        pg.wait_for_timeout(30)
        return
    loc.click()
    loc.press_sequentially(str(value), delay=10)
    pg.wait_for_timeout(30)


def cell(z, seq, cls):
    return 'tr[data-zone="%s"][data-seq="%d"] :is(input,select).%s' % (z, seq, cls)


def sheet_fingerprint(dbpath, model_id):
    """Model 的 IE 表本體逐格 bit 指紋（F-064 第二個 ART 不得改動一格）。

    ★取的是 `model_ie_process` 全欄逐列，不是總和 —— 總和相等可能兩邊互相抵消。
    """
    c = sqlite3.connect(dbpath)
    cols = [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')]
    cols = [x for x in cols if x not in ('id', 'updated_at', 'updated_by')]
    rows = c.execute('SELECT %s FROM model_ie_process WHERE model_id=? '
                     'ORDER BY eolr,segment,zone,seq' % ','.join(cols),
                     (model_id,)).fetchall()
    c.close()
    blob = _j.dumps(rows, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest(), len(rows), blob


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    ids = {}
    for un, dn, role in (('mgr', '王經理', 'manager'), ('ed', '陳員工', 'data_entry')):
        db.create_user(un, dn, role, 'uitest2026')
        cc = sqlite3.connect(WORK)
        ids[un] = cc.execute('SELECT id FROM sys_users WHERE username=?', (un,)).fetchone()[0]
        cc.close()
    # ★這裡**刻意不預先建任何 model / ob_header / ob_articles**：
    #   129 現場就是 model=0，全部要 manager 從畫面建起來。
    #   先前的關卡測試都在 setup() 裡手動 INSERT ob_header+ob_articles，
    #   等於繞過了本缺陷 —— 那正是它一路綠燈到現在的原因。
    return db, ids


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
    redback = os.environ.get('ATLAS_C2C_REDBACK') == '1'
    db, ids = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('c-2c 新建 Model → 掛第一個 ART　port %d　EOLR=%d%s'
          % (port, EOLR, '　★紅向模式' if redback else ''))
    print('  前提：model=0、ob_header=0、ob_articles=0（＝129 現場，全部從畫面建）')
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        c0 = sqlite3.connect(WORK)
        pre = tuple(c0.execute('SELECT (SELECT COUNT(*) FROM model),'
                               '(SELECT COUNT(*) FROM ob_header),'
                               '(SELECT COUNT(*) FROM ob_articles)').fetchone())
        c0.close()
        ck('P1 ★前提自證：現場真的是空的（否則後面全是空測）', pre == (0, 0, 0),
           'model=%d ob_header=%d ob_articles=%d' % pre)

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            _dlg.install(ctx)          # ★見下
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            # ★中樞 2026-08-05：畫面上已不是原生 prompt，是**頁面內對話框**。
            #   `pg.on('dialog')` 結構上再也不會被觸發 —— 保留它是為了當**反面證據**
            #   （下面 A-0 斷言「全程零原生對話框」）。真正的回應由 _atlas_dlg_helper
            #   輪詢 #atlas-dlg 並**真的點產品的 #atlas-dlg-ok** 完成。
            ans = _dlg.Answer(pg)      # 用法與原本的 {'v': ...} 完全相同
            native = []
            pg.on('dialog', lambda d: (native.append(d.type), d.dismiss()))

            # ── manager 登入 ──
            pg.goto(base + '/login', wait_until='domcontentloaded')
            typein(pg, '#username', 'mgr'); typein(pg, '#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(800)
            ck('A-0 manager 登入後進得了列表頁', '/ie-list' in pg.url, pg.url)

            # ════ A-1 建鞋型 ════
            print('\n-- A. manager 從畫面把結構建起來 --')
            ans['v'] = 'C2C-SHOE'
            pg.click('#btn-new-shoe'); pg.wait_for_timeout(700)
            ck('A-1 建鞋型：列表上看得到這個鞋型',
               pg.locator('td.shoe', has_text='C2C-SHOE').count() > 0,
               '實得 td.shoe 命中 %d 個' % pg.locator('td.shoe', has_text='C2C-SHOE').count())
            shot(pg, 'c2c_A1_建鞋型')

            # ════ A-2 建 Model ════
            ans['v'] = 'C2C-M1'
            pg.locator('td.shoe', has_text='C2C-SHOE').first.click(button='right')
            pg.wait_for_timeout(400)
            ck('A-2a 右鍵有「在此鞋型新增 Model」', pg.locator('#ctx-newmodel').count() == 1,
               '#ctx-newmodel 實得 %d 個' % pg.locator('#ctx-newmodel').count())
            pg.click('#ctx-newmodel'); pg.wait_for_timeout(1500)
            ck('A-2b 建 Model：列表 td.mk 出現 C2C-M1',
               pg.locator('td.mk', has_text='C2C-M1').count() > 0,
               'td.mk 實得：' + '／'.join(pg.eval_on_selector_all(
                   'td.mk', 'e=>e.map(x=>x.innerText.trim())')))
            shot(pg, 'c2c_A2_建Model')

            # ════ A-3 ★掛第一個 ART（本缺陷所在）════
            row = pg.locator('tr.mrow[data-key="C2C-M1"]').first
            hids_attr = row.get_attribute('data-hids')
            ck('A-3a ★自證缺陷前提：新 Model 底下沒有任何 ob_header',
               not (hids_attr or '').strip(),
               'tr[data-hids] 實得 %r（空 ＝ hids[0] 是 undefined）' % hids_attr)
            row.click(button='right'); pg.wait_for_timeout(400)
            ck('A-3b 右鍵有「新增 ART」', pg.locator('#ctx-addart').count() == 1,
               '#ctx-addart 實得 %d 個' % pg.locator('#ctx-addart').count())
            ans['v'] = 'C2C-ART-1'
            pg.click('#ctx-addart'); pg.wait_for_timeout(1800)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            arts1 = (pg.locator('tr.mrow[data-key="C2C-M1"] td.arts-cell').first.inner_text()
                     if pg.locator('tr.mrow[data-key="C2C-M1"] td.arts-cell').count() else '(無此格)')
            ck('A-3 ★★掛得上第一個 ART（129 上線阻斷項）', 'C2C-ART-1' in arts1,
               'ART 欄實得 %r' % arts1)
            shot(pg, 'c2c_A3_掛第一個ART')

            # ════ A-4 第一個 ART 掛上後，Model 的 IE 表本體 ════
            cmid = sqlite3.connect(WORK)
            MID = cmid.execute("SELECT id FROM model WHERE model_key='C2C-M1'").fetchone()[0]
            cmid.close()
            fp1, n1, _ = sheet_fingerprint(WORK, MID)
            # ★Q3 弱斷言補強：這條原本是 `ck('A-4 …', True, …)` —— 條件寫死 True，
            #   只把列數**印出來**，從來沒有斷言過它。∴ 導入 0 道時它照樣是綠的，
            #   而 D-129-05（建好 Model、ART 也掛上了、IE 本體卻導入 0 道）
            #   就是從這個縫隙漏過去的：「印出來的數字」不是「被斷言過的數字」。
            # ★側算 oracle（獨立於被測物）：直接照 F-064 的規則自己算一次
            #   「這個 ART 在**別的 header** 底下、eolr 相符的 ie_process 有幾道」，
            #   不讀系統回報的 imported。
            cor = sqlite3.connect(WORK)
            expect_n = cor.execute(
                'SELECT COUNT(*) FROM ie_process p JOIN ob_header h ON h.id=p.header_id '
                ' WHERE UPPER(TRIM(p.art))=UPPER(TRIM(?)) AND COALESCE(h.eolr,60)=? '
                '   AND p.header_id NOT IN '
                '       (SELECT header_id FROM ob_articles WHERE model_id=?)',
                ('C2C-ART-1', EOLR, MID)).fetchone()[0]
            cor.close()
            ck('A-4 ★掛完第一個 ART，Model 的 IE 本體道數 ＝ 側算值（不是「印出來就算」）',
               n1 == expect_n,
               'model_ie_process 實得 %d 道／側算來源 %d 道／sha256=%s'
               % (n1, expect_n, fp1[:16]))

            # ════ A-5 掛第二個 ART（F-064：一格不變）════
            row = pg.locator('tr.mrow[data-key="C2C-M1"]').first
            row.click(button='right'); pg.wait_for_timeout(400)
            ans['v'] = 'C2C-ART-2'
            pg.click('#ctx-addart'); pg.wait_for_timeout(1800)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            arts2 = pg.locator('tr.mrow[data-key="C2C-M1"] td.arts-cell').first.inner_text()
            ck('A-5 ★掛得上第二個 ART（兩個都在同一個 Model 底下）',
               'C2C-ART-1' in arts2 and 'C2C-ART-2' in arts2, 'ART 欄實得 %r' % arts2)
            fp2, n2, _ = sheet_fingerprint(WORK, MID)
            ck('A-6 ★F-064：掛第二個 ART 時 IE 表一格不變（前後 bit 比對）',
               fp1 == fp2 and n1 == n2,
               '前 列數=%d sha=%s ／ 後 列數=%d sha=%s' % (n1, fp1[:16], n2, fp2[:16]))
            shot(pg, 'c2c_A5_掛第二個ART_IE表不變')

            # ════ A-7 分派給 editor ════
            row = pg.locator('tr.mrow[data-key="C2C-M1"]').first
            row.click(button='right'); pg.wait_for_timeout(400)
            ck('A-7a 右鍵有「分派給編輯者」', pg.locator('#ctx-assign').count() == 1,
               '#ctx-assign 實得 %d 個' % pg.locator('#ctx-assign').count())
            ans['v'] = 'ed'
            pg.click('#ctx-assign'); pg.wait_for_timeout(1600)
            msg_t = pg.locator('#msg').inner_text()
            ck('A-7 ★分派成功（畫面回報）', '已分派' in msg_t, '#msg 實得 %r' % msg_t)
            shot(pg, 'c2c_A7_分派給editor')

            # ════ B. editor 這一端 ════
            print('\n-- B. editor 看得到 / 進得去 / 存得下 / 重開還在 --')
            # ★換**全新 browser context**（不共用 cookie）＝ 真的用另一個帳號登入，
            #   不是同一個 session 改角色。/logout 沒有 GET 路由（只有 POST /api/logout），
            #   goto 一個不存在的路徑會拿到 404 而 cookie 還在 —— 那會讓 B 段其實還是 manager 在跑。
            # ★關 context 之前先把「manager 段出現過哪些頁面內對話框」取下來
            #   —— context 一關就再也問不到了，而 B-8 要靠它證明 B-7 不是空的綠燈。
            seen_mgr = _dlg.seen(pg)
            ctx.close()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            _dlg.install(ctx)
            pg = ctx.new_page()
            errs2 = []
            pg.on('pageerror', lambda e: errs2.append(str(e)))
            ans = _dlg.Answer(pg)      # ★新 context ＝ 新 page，答案要綁到新的 pg 上
            pg.on('dialog', lambda d: (native.append(d.type), d.dismiss()))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            typein(pg, '#username', 'ed'); typein(pg, '#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1000)
            ck('B-1 ★editor 看得到這個 Model',
               pg.locator('td.mk', has_text='C2C-M1').count() > 0,
               'td.mk 實得：' + '／'.join(pg.eval_on_selector_all(
                   'td.mk', 'e=>e.map(x=>x.innerText.trim())')))
            mine = pg.locator('tr.mrow[data-key="C2C-M1"]').first.get_attribute('data-mine')
            ck('B-2 ★標成「分派給我」（F-031 工作清單）', mine == '1',
               'data-mine 實得 %r' % mine)
            shot(pg, 'c2c_B1_editor看得到')

            pg.locator('td.mk', has_text='C2C-M1').first.dblclick()
            pg.wait_for_timeout(1800)
            ck('B-3 ★雙擊進得去編輯頁', '/ie-edit' in pg.url, pg.url)
            shot(pg, 'c2c_B3_editor進編輯頁')

            # 存一格：裁斷機第 1 列的印线標時（post 欄群，源頭欄）
            typein(pg, cell('裁斷機', 1, 'part'), 'C2C-D1')
            typein(pg, cell('裁斷機', 1, 'ps-post_marking'), '120')
            pg.click('#btn-save'); pg.wait_for_timeout(1800)
            saved_msg = pg.locator('#msg').inner_text() if pg.locator('#msg').count() else ''
            ck('B-4 ★存一格（畫面回報已儲存）', '已儲存' in saved_msg or '儲存' in saved_msg,
               '#msg 實得 %r' % saved_msg)
            shot(pg, 'c2c_B4_存一格')

            url_now = pg.url
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(600)
            pg.goto(url_now, wait_until='networkidle'); pg.wait_for_timeout(1800)
            expand_posts(pg)
            v_part = pg.locator(cell('裁斷機', 1, 'part')).input_value()
            v_mark = pg.locator(cell('裁斷機', 1, 'ps-post_marking')).input_value()
            ck('B-5 ★重開值還在（逐格對）',
               v_part == 'C2C-D1' and float(v_mark or 0) == 120.0,
               '部件名稱=%r 印线標時=%r（期望 C2C-D1 / 120）' % (v_part, v_mark))
            shot(pg, 'c2c_B5_重開值還在')

            ck('B-6 全程 0 個 JS 例外（manager 段 + editor 段）', not errs and not errs2,
               ('例外：' + '／'.join((errs + errs2)[:3])) if (errs or errs2) else '0 個')
            # ★中樞 2026-08-05 加：原生對話框可被使用者用「防止此頁面產生其他對話方塊」
            #   永久關掉；只要還有一個在動線上，那一步就會靜默變成死鈕。
            ck('B-7 ★全程**零原生對話框**（頁面內元件已全面接手）',
               not native, '實得 %s' % native)
            # ★前提斷言：manager 段本來就會開 5 個框（新增鞋型／新增 Model／新增 ART／分派…）。
            #   ★門檻寫 >=4 而不是 True —— 寫死條件的斷言等於沒有斷言（本輪已犯過一次）。
            ck('B-8 ★前提：manager 段真的開過頁面內對話框（否則 B-7 是空的綠燈）',
               len(seen_mgr) >= 4, '實得 %d 個：%s' % (len(seen_mgr), seen_mgr[:6]))
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('c-2c 結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
