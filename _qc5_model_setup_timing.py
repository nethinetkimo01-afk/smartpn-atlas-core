# -*- coding: utf-8 -*-
"""ROUND2-a／b：**真畫面**實測「建一個 Model ＋ 搬 ART」要點幾下、耗時多久，
並據此推算 199 鞋型 / 588 ART 全部建完的總操作次數與工時。

★為什麼要真畫面（不是算 API 次數）：Jim 要的是**員工實際要做的動作**。
  API 一次呼叫，在畫面上可能是「右鍵→找選單→點→打字→按 Enter→等重載」六個動作。
  用 API 次數估工時會嚴重低估。

★隔離：自己的現場（`D:\\atlas_model_timing`）＋ 自己的 port 5798，
  **不碰 129、不碰演練場 D:\\atlas_psim129、不碰 5000／5797／5010**。
  DB 是 fixture 的**副本**，原檔唯讀不動。跑完自己收乾淨。
"""
import os, shutil, sqlite3, subprocess, sys, time, io, json
import tempfile  # noqa: E402  E2:測試產物預設改暫存區

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
# ★頁面內對話框的測試側回應器住在 flask_backend/tests（本檔在 repo 根，要自己補路徑）
sys.path.insert(0, os.path.join(FB, 'tests'))
import _atlas_dlg_helper as _dlg   # noqa: E402
FIXTURE = (os.environ.get('ATLAS_FIXTURE_DB') or
           r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
WORK = os.environ.get('QC5_DIR') or (r'D:\atlas_model_timing')
DB = os.path.join(WORK, 'atlas.db')
PORT = int(os.environ.get('QC5_PORT') or '5798')
assert PORT not in (5000, 5010, 5797, 5799), '禁用這些 port'
BASE = 'http://127.0.0.1:%d' % PORT
# E2(2026-10-17 統籌紅線):測試產物預設不得寫進資料中心 ⇒ 沒設 SMARTPN_TEST_OUT 時落在暫存區
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(tempfile.gettempdir(), 'smartpn_test_out')), 'screenshots', 'round2_model_setup')
USER, PW = 'qc5_mgr', 'qc5pass123'

R = []
TIMING = {}
proc = None


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name, ('　← %s' % detail) if detail else ''))


def env():
    e = dict(os.environ)
    e['ATLAS_DB'] = DB
    e['ATLAS_PORT'] = str(PORT)
    e['PYTHONIOENCODING'] = 'utf-8'
    # ★db_identity guard 擋下無烙印的 DB —— 那是**正確行為**（拿錯 DB 開機會安靜地給錯數字）。
    #   這確實是樣本庫（fixture 的副本），走它自己提供的正當途徑宣告身分，**不是繞過閘門**。
    e['ATLAS_DB_KIND'] = 'sample'
    return e


def counts(db=None):
    c = sqlite3.connect(db or DB)
    try:
        out = {}
        for t in ('model', 'model_ie_process', 'ob_header', 'ob_articles', 'ie_process'):
            try:
                out[t] = c.execute('SELECT COUNT(*) FROM ' + t).fetchone()[0]
            except sqlite3.Error:
                out[t] = None
        return out
    finally:
        c.close()


def health():
    import urllib.request
    try:
        with urllib.request.urlopen(BASE + '/api/health', timeout=5) as r:
            return r.status
    except Exception:
        return 0


print('=' * 96)
print('ROUND2-a／b：真畫面實測「建 Model ＋ 搬 ART」的操作次數與耗時')
print('=' * 96)
print('隔離現場：%s　port %d（不碰 129／演練場／5000／5797／5010）' % (WORK, PORT))
print('fixture ：%s（唯讀，只複製不改）' % FIXTURE)
print()

try:
    # ── 建隔離現場 ────────────────────────────────────────────────────────────
    if os.path.isdir(WORK):
        shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK, exist_ok=True)
    shutil.copyfile(FIXTURE, DB)
    pre = counts()
    ck('S-1 fixture 副本建好（＝129 現場快照的忠實副本）',
       pre['ie_process'] == 10295 and pre['ob_header'] == 199 and pre['ob_articles'] == 588,
       'ie_process=%s ob_header=%s ob_articles=%s' % (pre['ie_process'], pre['ob_header'], pre['ob_articles']))
    ck('S-2 ★進場前 model 表根本不存在（＝D-129-01 記載的 129 現場形態）',
       pre['model'] is None, 'model=%r model_ie_process=%r' % (pre['model'], pre['model_ie_process']))

    mg = subprocess.run([sys.executable, os.path.join(FB, 'migrate.py')], cwd=FB,
                        capture_output=True, encoding='utf-8', errors='replace',
                        timeout=900, env=env())
    ck('S-3 migrate 跑完（建出 model／model_ie_process 表）', mg.returncode == 0,
       'exit %s　%s' % (mg.returncode, (mg.stdout or '').strip().splitlines()[-1][:90] if mg.stdout else ''))
    post_mig = counts()
    ck('S-4 ★★migrate 之後 Model 仍然是 **0** —— 員工登入沒有 Model 可進（本輪要解的問題）',
       post_mig['model'] == 0,
       'model=%s　而 ob_header=%s／ob_articles=%s／ie_process=%s（資料都在，只是沒有 Model）'
       % (post_mig['model'], post_mig['ob_header'], post_mig['ob_articles'], post_mig['ie_process']))

    # ★把副本烙印為 sample：`ATLAS_DB_KIND` 只宣告「我要的是樣本庫」，DB 自己也得有烙印才對得上。
    #   這是 db_identity 自己文件寫的正當途徑（`--brand sample`），**不是繞過閘門**——
    #   閘門要擋的是「拿錯 DB 安靜地給錯數字」，而這份確實是 fixture 的副本。
    bi = subprocess.run([sys.executable, os.path.join(FB, 'db_identity.py'),
                         '--brand', 'sample', '--db', DB, '--force'], cwd=FB,
                        capture_output=True, encoding='utf-8', errors='replace',
                        timeout=300, env=env())
    ck('S-5a 副本烙印為 sample（db_identity 的正當途徑，非繞過）', bi.returncode == 0,
       'exit %s　%s' % (bi.returncode, (bi.stdout or '').strip().splitlines()[-1][:90] if bi.stdout else ''))

    code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
            'print("R:%%r" %% (d.create_user(%r,"QC5 Manager","manager",%r),))' % (FB, USER, PW))
    su = subprocess.run([sys.executable, '-c', code], cwd=FB, capture_output=True,
                        encoding='utf-8', errors='replace', timeout=300, env=env())
    ck('S-5 種 manager 帳號', "'ok': True" in (su.stdout or '') or 'UNIQUE' in (su.stdout or '') + (su.stderr or ''),
       ((su.stdout or '') + (su.stderr or '')).strip()[-100:])

    proc = subprocess.Popen([sys.executable, os.path.join(FB, 'serve.py')], cwd=FB,
                            stdout=open(os.path.join(WORK, 'serve.log'), 'w'),
                            stderr=subprocess.STDOUT, env=env())
    t0 = time.time()
    while time.time() - t0 < 90 and health() != 200:
        if proc.poll() is not None:
            break
        time.sleep(1)
    ck('S-6 服務起得來（隔離 port %d 健康頁 200）' % PORT, health() == 200,
       'status=%s（等 %ds）' % (health(), int(time.time() - t0)))
    if health() != 200:
        raise SystemExit('服務沒起來，後面不做')

    # ── 真畫面計時 ───────────────────────────────────────────────────────────
    os.makedirs(SHOTS, exist_ok=True)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(viewport={'width': 1600, 'height': 1000})
        _dlg.install(pg)
        dialogs = []
        # ★三個入口（新增鞋型／新增 Model／新增 ART）**中樞 2026-08-05 起已改成頁面內對話框**。
        #   `pg.on('dialog')` 結構上再也不會被觸發 —— 保留它是為了當**反面證據**
        #   （證明沒有任何原生對話框漏網）。真正的回應由 _atlas_dlg_helper 完成：
        #   輪詢 #atlas-dlg → 填 window.__dlgAnswer → **真的 click 產品的 #atlas-dlg-ok**。
        #   ★用法不變：每個動作前一樣先設好 `ans['v']`。
        ans = _dlg.Answer(pg)

        def on_dialog(d):
            dialogs.append(d.message)
            d.accept(ans['v'] or '')
        pg.on('dialog', on_dialog)

        pg.goto(BASE + '/login', wait_until='domcontentloaded')
        pg.fill('#username', USER)
        pg.fill('#password', PW)
        pg.click('button[type=submit]')
        pg.wait_for_timeout(1500)
        pg.goto(BASE + '/ie-list', wait_until='networkidle')
        pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(SHOTS, '01_ie_list_before.png'), full_page=True)
        ck('T-0 manager 登入並開到 /ie-list（真畫面）', 'ie' in pg.url, pg.url)

        # ① 建一個 Model（含新增鞋型）—— 逐動作計時
        # ★操作次數的口徑：**真人在畫面上要做的動作**，不是 API 次數。
        #   一個 prompt ＝ 打字 ＋ 按「確定」，計 1 次操作（打字量另計）。
        SHOE = 'QC5-SHOE-A'
        MKEY = 'QC5-M1'
        clicks = 0
        keys = 0
        t_start = time.time()

        ans['v'] = SHOE
        pg.click('#btn-new-shoe'); clicks += 1          # ①按「新增鞋型」
        clicks += 1; keys += len(SHOE)                   # ②prompt 打字＋確定
        pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(SHOTS, '02_after_new_shoe.png'), full_page=True)
        row = pg.locator('tr.mrow[data-shoe="%s"]' % SHOE)
        ck('T-1 新增鞋型後畫面上出現該鞋型列', row.count() == 1, '實得 %d 列' % row.count())

        row.first.click(button='right'); clicks += 1     # ③右鍵
        pg.wait_for_timeout(600)
        ans['v'] = MKEY
        pg.click('#ctx-newmodel'); clicks += 1           # ④點「新增 Model」
        clicks += 1; keys += len(MKEY)                   # ⑤prompt 打字＋確定
        pg.wait_for_timeout(1800)
        t_model = time.time() - t_start
        TIMING['build_one_model_sec'] = round(t_model, 2)
        TIMING['build_one_model_clicks'] = clicks
        TIMING['build_one_model_keystrokes'] = keys
        pg.screenshot(path=os.path.join(SHOTS, '03_after_new_model.png'), full_page=True)
        c1 = counts()
        ck('T-2 ★真的建出 1 個 Model（DB 實得，不是畫面說有）', c1['model'] == 1,
           'model=%s（點 %d 下、打字 %d 字、耗時 %.1fs）' % (c1['model'], clicks, keys, t_model))

        # ② 搬第 1 個 ART —— F-064：第一個掛上的 ART，它的內容成為該 Model 的 IE 本體
        # ★用**真庫裡真的有 IE 資料**的 ART（動態查，不寫死料號 → 不觸 leak gate L1）。
        #   第一版用自己編的假料號，導入 0 道 → 「IE 本體不變」前後都是 0，
        #   **那條斷言根本沒測到它宣稱的事**（CLAUDE.md 坑#2），而且會嚴重低估耗時：
        #   真 ART 要把該 ART 的工序逐道搬進 model_ie_process，那才是真正花時間的地方。
        _c = sqlite3.connect(DB)
        try:
            # ★選法很要緊：588 個 ART 裡**只有 170 個**在 ie_process 有自己的資料
            #   （同 header 多個 ART 共用一份 IE ＝ F-064 的既有資料形態）。
            #   拿「自己沒有 IE 資料」的 ART 去測，導入 0 道是**正確行為**，測不出缺陷。
            #   ∴ 必須挑「ie_process.art 真的有列」的那種，才判得準。
            real_arts = [r[0] for r in _c.execute(
                'SELECT a.art FROM ob_articles a '
                'WHERE EXISTS (SELECT 1 FROM ie_process p WHERE p.art = a.art) '
                'GROUP BY a.art '
                'ORDER BY (SELECT COUNT(*) FROM ie_process p WHERE p.art = a.art) DESC '
                'LIMIT 2')]
            n_rows_of_first = _c.execute(
                'SELECT COUNT(*) FROM ie_process WHERE art = ?',
                (real_arts[0],)).fetchone()[0] if real_arts else 0
        finally:
            _c.close()
        ck('T-2b 取到真庫裡**真的有 IE 資料**的 ART 兩個（動態查，不寫死料號）',
           len(real_arts) == 2 and n_rows_of_first > 0,
           '取到 %d 個；第一個那顆的來源 header 有 %d 道 ie_process（料號不印，避免外洩）'
           % (len(real_arts), n_rows_of_first))
        art1 = real_arts[0] if real_arts else 'QC5ART1'
        a_clicks = 0
        t_a = time.time()
        mrow = pg.locator('tr.mrow[data-key="%s"]' % MKEY)
        if mrow.count():
            mrow.first.click(button='right'); a_clicks += 1
            pg.wait_for_timeout(600)
            ans['v'] = art1
            pg.click('#ctx-addart'); a_clicks += 1
            a_clicks += 1; pg.wait_for_timeout(2200)
        t_art1 = time.time() - t_a
        TIMING['move_one_art_sec'] = round(t_art1, 2)
        TIMING['move_one_art_clicks'] = a_clicks
        TIMING['move_one_art_keystrokes'] = len(art1)
        pg.screenshot(path=os.path.join(SHOTS, '04_after_add_art1.png'), full_page=True)
        c2 = counts()
        ck('T-3 ★真的搬進第 1 個 ART（畫面上看得到掛在該 Model 底下）',
           mrow.count() > 0 and art1 in mrow.first.inner_text(),
           '（料號不印）點 %d 下、耗時 %.1fs' % (a_clicks, t_art1))
        ck('T-3b ★★前提斷言：第 1 個 ART 真的**導入了 IE 本體**（>0 道）'
           '—— 沒有這一條，下面的「一格不變」會在兩邊都是 0 時假綠',
           (c2['model_ie_process'] or 0) > 0,
           'model_ie_process 導入後=%s（來源 header 有 %d 道）'
           % (c2['model_ie_process'], n_rows_of_first))

        # ③ 搬第 2 個 ART —— 驗 Jim 要求 c 的「搬移只動歸屬指標，ART 內容逐格 bit 不變」
        mip_before = c2['model_ie_process']
        # 逐格指紋（不只比列數：列數相同而內容被改，比總數是看不出來的）
        def mip_fingerprint():
            _c2 = sqlite3.connect(DB)
            try:
                import hashlib
                rows = list(_c2.execute('SELECT * FROM model_ie_process ORDER BY id'))
                return hashlib.sha256(repr(rows).encode('utf-8')).hexdigest()[:16], len(rows)
            finally:
                _c2.close()
        fp_before, n_before = mip_fingerprint()
        art2 = real_arts[1] if len(real_arts) > 1 else 'QC5ART2'
        mrow.first.click(button='right'); pg.wait_for_timeout(600)
        ans['v'] = art2
        pg.click('#ctx-addart'); pg.wait_for_timeout(2500)
        c3 = counts()
        fp_after, n_after = mip_fingerprint()
        ck('T-4 ★★第 2 個 ART 只掛歸屬指標：IE 本體**逐格 bit 不變**'
           '（比 sha256 指紋，不只比列數）—— F-064／Jim 要求 c 的既有保證',
           fp_after == fp_before and n_after == n_before and n_before > 0,
           '列數 %s→%s　指紋 %s→%s' % (n_before, n_after, fp_before, fp_after))
        ck('T-4b 畫面照實說明第 2 個 ART 的處置（不得靜默）',
           art2 in mrow.first.inner_text(), '（料號不印）兩個 ART 都顯示在該 Model 列上=%s'
           % (art1 in mrow.first.inner_text() and art2 in mrow.first.inner_text()))
        pg.screenshot(path=os.path.join(SHOTS, '05_after_add_art2.png'), full_page=True)
        br.close()

except SystemExit as e:
    print('[中止] %s' % e)
except Exception as e:
    import traceback
    traceback.print_exc()
    ck('★腳本自身沒有例外', False, repr(e)[:200])
finally:
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
    print()
    print('  [收尾] 服務已停；隔離區保留供查證：%s' % WORK)

# ── 推算 ──────────────────────────────────────────────────────────────────────
print()
print('=' * 96)
print('實測彙總（單筆）')
for k, v in TIMING.items():
    print('  %-28s %s' % (k, v))
if TIMING.get('build_one_model_sec') and TIMING.get('move_one_art_sec'):
    N_MODEL, N_ART = 199, 588
    per_m = TIMING['build_one_model_sec']
    per_a = TIMING['move_one_art_sec']
    cl_m = TIMING['build_one_model_clicks']
    cl_a = TIMING['move_one_art_clicks']
    total_sec = N_MODEL * per_m + N_ART * per_a
    total_clicks = N_MODEL * cl_m + N_ART * cl_a
    total_keys = N_MODEL * TIMING['build_one_model_keystrokes'] + N_ART * TIMING['move_one_art_keystrokes']
    print()
    print('推算 199 鞋型 / 588 ART 全部建完（★機器速度，人只會更慢）')
    print('  總點擊數      = 199×%d + 588×%d = %d 下' % (cl_m, cl_a, total_clicks))
    print('  總打字數      = %d 字' % total_keys)
    print('  總耗時（機器）= 199×%.1fs + 588×%.1fs = %.0f 秒 ＝ %.1f 小時'
          % (per_m, per_a, total_sec, total_sec / 3600.0))
    print('  ★人工加成：真人要找列、核對鞋名/料號、打錯重來，'
          '保守以機器速度的 3 倍估 → **%.1f 小時**' % (total_sec * 3 / 3600.0))
    print('  一人一天（8 小時）→ %s'
          % ('★★超過，需要批次入口' if total_sec * 3 / 3600.0 > 8 else '一天做得完'))
    json.dump(TIMING, open(os.path.join(ROOT, '_qc5_timing.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=2)
g = sum(1 for _, o in R if o)
print()
print('結果：%d 綠 / %d 紅（共 %d 條）　截圖：%s' % (g, len(R) - g, len(R), SHOTS))
sys.exit(0 if g == len(R) else 1)
