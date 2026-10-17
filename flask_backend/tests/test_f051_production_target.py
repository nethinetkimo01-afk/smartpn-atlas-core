# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2(生產目標欄整欄移除,API 回傳也不再帶 production_target)】
#   範圍:整檔(F-051/F-073/F-104 年代的『生產目標』欄與取值鏈四態斷言;生產目標欄已整欄移除,IE 側不再有它)。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""★F-073（Jim 2026-08-04，依 F-062）：生産目標【整欄移出 IE 表】。

**本檔口徑已整支翻轉**（原本驗「IE 表有這一欄且取值正確」，現在驗「IE 表一格都沒有」）。

沿革（歷史條目不刪，只記現行口徑）：
  F-049 判裁斷段沒這欄 → F-051 改判為排程表取值（3600÷標時 作廢）
  → F-072 令裁斷四分區補回 → **F-073 整個移出全部段全部分區**。F-072 整條失效。
理由：生産目標 ＝ 排程表**每月**給的值 ＝ 月度資料；IE 表是地基永不變（F-062）。
      把月度資料放進 IE 表 ＝ **地基污染**。它只出現在編制表側。

★**取值鏈 `production_target_for_model()` 保留**（編制表側仍要用）——
  所以本檔**不是**把舊斷言刪掉了事：IE 表側翻成反向驗證，取值鏈四態照驗，
  牙齒一顆沒少（原本 22 條，現在仍逐條對實際內容，不是「有沒有東西」）。

驗：
  T-1 ★裁斷四個分區欄組**都沒有**「生産目標」欄（type A/C/M/E 逐一列名）＋欄數各 −1
  T-2 ★填完源頭欄、標時算得出來（前提自證）後，整頁「生産目標」出現次數 ＝ 0
  T-2d ★舊公式 3600÷標時 的值**不出現在該列任何一格**（舊公式沒有偷偷跑回來）
  T-3 ★API 回應**不含**該欄的任何鍵（production_target / target_output / *_state…）
  T-4 ★取值鏈四態仍然活著（後端直呼，編制表側要用）：未匯入／已匯入未確認／已確認／多值
  T-5 ★★**排程表已匯入且已確認、取值鏈拿得到真值**時，IE 表**依然一格都沒有**
       —— 這條是 F-073 的真牙齒：值存在 ≠ 該漏進 IE 表
  T-7 ★存檔重載後仍然沒有這一欄（不是只有第一次渲染時沒有）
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
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots')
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


# ★F-073：原本的 tg() 取數助手（讀 input.tg-out）已刪除 —— 那個元素不再存在，
#   留著一個指向已移除元素的助手，下一個人會以為那條路還在。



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
    print('F-073：生産目標【整欄移出 IE 表】＋取值鏈四態仍活著　port %d　EOLR=%d'
          % (port, EOLR))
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

            # ════ T-1 四個分區欄組都【有】生産目標（★F-104 整組反轉）════
            #
            # ★★F-104（Jim 2026-08-05）：**F-049 與 F-073 均作廢**。
            #   六份真檔逐字確認：IE 表 Stitching／Assembly／STF 各分頁**皆有**「生产目标」欄；
            #   F-073 之前的 F-072「裁斷四分區一律補回」隨之復活。
            #   ∴ 本段從「**沒有**必綠」整組翻成「**沒有**必紅」。
            #   ★這是**依裁定更新期望值**，不是放寬判準：欄名仍逐欄枚舉比對、
            #     欄數仍精確比對，少一欄照樣紅；且新增 T-2d 逐格驗公式（判準比先前**更嚴**）。
            print('\n-- T-1 裁斷四個分區欄組都【有】「生産目標」欄（F-104）--')
            #  type A 裁斷機／type C ATOM／type M 裁斷手工／type E 移印
            # 欄數 ＝ 1(序號) + cols；裁斷機另加 6 組 post × 3。★F-104 各 +1（回到 F-073 之前）
            for zname, ty, want in (('裁斷機', 'A', 29), ('ATOM', 'C', 9),
                                    ('裁斷手工', 'M', 6), ('移印', 'E', 6)):
                names = pg.eval_on_selector_all(
                    'table.zt[data-zone="%s"] thead tr.hdr2 th' % zname,
                    "els => els.map(e => e.textContent.replace(/\\s+/g,' ').trim())")
                ck('T-1 %s（type %s）★★有「生産目標」欄（讓它消失必紅）' % (zname, ty),
                   ('生産目標' in names) or ('生產目標' in names),
                   '實得 %d 欄：%s' % (len(names), '｜'.join(n or '(序號)' for n in names)))
                ck('T-1b %s 欄數 = %d（F-104 後 +1）' % (zname, want), len(names) == want,
                   '實得 %d' % len(names))
            shot(pg, 'f104_T1_裁斷四分區都有生産目標')

            # ════ T-2 填源頭欄、標時算得出來（前提自證）→ 整頁該欄 0 次 ════
            print('\n-- T-2 前提自證（標時真的算得出來）→ 整頁「生産目標」0 次 --')
            for cls, v in D1.items():
                typein(pg, cell('裁斷機', 1, cls), v)
            pg.wait_for_timeout(300)
            st = pg.locator(cell('裁斷機', 1, 'st-out')).input_value().strip()
            # ★前提自證：標時算不出來的話，下面「沒有生産目標」是空測（本來就沒東西可算）
            ck('T-2a 標時算得出來（前提自證，否則 T-2b~T-2d 是空測）',
               abs(float(st) - 36.0) < 1e-9, '標時實得 %r（期望 36）' % st)
            n_tg = pg.locator('.tg-out').count()
            body_txt = pg.locator('body').inner_text()
            ck('T-2b ★★整頁「生産目標」格數 > 0（讓它消失必紅）', n_tg > 0, '實得 %d 格' % n_tg)
            ck('T-2c ★★整頁看得到「生産目標」字樣（F-104）',
               ('生産目標' in body_txt) or ('生產目標' in body_txt),
               '整頁文字長度 %d' % len(body_txt))
            # ★★T-2d（F-104 的真正驗收，判準比 F-073 那版**更嚴**）：
            #   生産目標 ＝ **3600 ÷ 標準時間**，逐格對側算。
            #   本列標時 36 → 期望 3600÷36 ＝ **100**。
            #   ★注意這與 F-073 那版的 T-2d 語意**完全相反**：
            #     當時 100 是「舊公式偷跑回來」的證據；F-104 之後 **100 才是正確答案**。
            tg_txt = pg.eval_on_selector_all(
                'tr[data-zone="裁斷機"][data-seq="1"] .tg-out',
                "els => els.map(e => (e.value !== undefined ? e.value : e.textContent || '').trim())")
            want_tg = 3600.0 / float(st)
            ok_tg = bool(tg_txt) and all(
                abs(float(v) - want_tg) < 1e-6 for v in tg_txt if v not in ('', '—'))
            ck('T-2d ★★生産目標 ＝ 3600 ÷ 標時（逐格對側算：3600÷%s ＝ %s）' % (st, want_tg),
               ok_tg, '該列 tg 格實得 %s' % tg_txt)
            shot(pg, 'f104_T2_整頁有生産目標')
            pg.click('#btn-save'); pg.wait_for_timeout(1600)
            ck('T-2f 存得下（後續重載才有列可對）', '已儲存' in pg.locator('#msg').inner_text(),
               '#msg 實得 %r' % pg.locator('#msg').inner_text())

            # ════ T-3 API 回應不含該欄任何鍵 ════
            print('\n-- T-3 API 回應【不含】生産目標的任何鍵 --')
            rq = urllib.request.Request(
                base + '/api/model/%d/ie?eolr=%d&segment=cutting' % (MID, EOLR),
                headers={'Cookie': cookie})
            with urllib.request.urlopen(rq) as f:
                sheet_json = _j.loads(f.read().decode('utf-8'))
            # ★★中樞 2026-08-06 裁 **PR-122**：`production_target` **要帶鍵**
            #   （＝ F-104 的 `3600÷標時`，工序層衍生欄；前端要顯示就要拿得到，值可為 null）。
            #   ★**F-051 那條取值鏈的四個鍵仍然不得出現**（`target_output`／`_state`／
            #     `_note`／`_detail`）—— 那是「值取自排程表」那條**已作廢**的路，
            #     冒出來就代表舊路被接回去。判準沒有放寬，是把「一律不准」精確化成
            #     「作廢的那四個不准、F-104 那一個必須有」。
            BAD_KEYS = ('target_output', 'production_target_state',
                        'production_target_note', 'production_target_detail')
            top_bad = [k for k in BAD_KEYS if k in sheet_json]
            row_bad = sorted({k for z in sheet_json.get('zones', [])
                              for r in z.get('rows', []) for k in BAD_KEYS if k in r})
            all_rows = [r for z in sheet_json.get('zones', []) for r in z.get('rows', [])]
            no_key = [r.get('seq') for r in all_rows if 'production_target' not in r]
            ck('T-3a ★sheet 頂層不含**已作廢取值鏈**的任何鍵', not top_bad,
               '實得殘留 %s；頂層鍵 %s' % (top_bad, sorted(sheet_json.keys())))
            ck('T-3b ★每一列都不含已作廢取值鏈的鍵（逐列掃，不抽樣）', not row_bad,
               '實得殘留 %s；列數 %d' % (row_bad, len(all_rows)))
            ck('T-3c ★★每一列都**帶得出** `production_target` 鍵（PR-122；值可為 null）',
               bool(all_rows) and not no_key,
               '列數 %d／缺鍵的道 %s' % (len(all_rows), no_key))

            # ════ T-4 取值鏈四態仍然活著（編制表側要用）════
            print('\n-- T-4 取值鏈 production_target_for_model() 四態仍活著（編制表側）--')
            # ① 未匯入
            s1 = db.production_target_for_model(MID)
            ck('T-4a 未匯入 → state=not_imported 且 value=None',
               s1.get('state') == 'not_imported' and s1.get('value') is None, '實得 %r' % s1)
            # ② 已匯入未確認
            sql("INSERT INTO ds04_orders (dept,lean,model_name,art,order_no,qty,"
                "per_hour_output,created_at,is_deleted) VALUES (?,?,?,?,?,?,?,?,0)",
                ('1部', 'L1', 'F051-SHOE', ART1, 'O-1', 600, PHO, '2026-08-03'))
            s2 = db.production_target_for_model(MID)
            ck('T-4b 已匯入但未確認 → state=not_confirmed 且 value=None',
               s2.get('state') == 'not_confirmed' and s2.get('value') is None, '實得 %r' % s2)
            # ③ 已確認 → 拿得到真值
            sql("INSERT INTO ds04_lock (month,locked_at,locked_by) VALUES (?,?,?)",
                ('2026-08', '2026-08-03 00:00:00', 'mgr'))
            s3 = db.production_target_for_model(MID)
            ck('T-4c ★已確認 → 取值鏈拿得到真值 ＝ %s（編制表側靠這個）' % PHO,
               s3.get('value') is not None and abs(float(s3['value']) - PHO) < 1e-9,
               '實得 %r' % s3)

            # ════ T-5 ★★取值鏈有真值，IE 表依然一格都沒有 ════
            print('\n-- T-5 ★★取值鏈拿得到真值，IE 表【依然】一格都沒有 --')
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1600)
            body2 = pg.locator('body').inner_text()
            # ★★F-104 反轉後這條**更有牙齒**：IE 表現在**有**生産目標欄了，
            #   但它的值必須是 **3600÷標時（工序層）**，
            #   **絕不能等於排程表的小時排量（訂單層、每月變）**。
            #   F-104 原文：「兩者並存，**不互相取代**」。
            #   ∴ 從「整頁 0 次」改成「有欄，但**沒有任何一格等於排程表那個值**」。
            tg_all = pg.eval_on_selector_all(
                '.tg-out',
                "els => els.map(e => (e.value !== undefined ? e.value : e.textContent || '').trim())")
            leaked = [v for v in tg_all
                      if v not in ('', '—') and abs(float(v) - float(PHO)) < 1e-6]
            ck('T-5a ★★排程表取值 ＝ %s；IE 表有生産目標欄，但**沒有任何一格等於它**'
               '（兩層並存、不互相取代 —— F-104 的真牙齒）' % PHO,
               len(tg_all) > 0 and not leaked,
               'tg 格數 %d／等於排程表值的 %d 格' % (len(tg_all), len(leaked)))
            ck('T-5b ★重載後該列的值也沒有冒出 %s' % PHO,
               str(PHO) not in [v.strip() for v in pg.eval_on_selector_all(
                   'tr[data-zone="裁斷機"][data-seq="1"] input',
                   "els => els.map(e => (e.value||'').trim())")],
               '該列各格 %s' % pg.eval_on_selector_all(
                   'tr[data-zone="裁斷機"][data-seq="1"] input',
                   "els => els.map(e => (e.value||'').trim())"))
            shot(pg, 'f073_T5_取值鏈有值但IE表仍無此欄')

            # ④ 多值 → fail-loud（取值鏈側，不硬挑一個）
            rq = urllib.request.Request(
                base + '/api/model/%d/add_art' % MID, method='POST',
                headers={'Content-Type': 'application/json', 'Cookie': cookie},
                data=_j.dumps({'art': ART2}).encode())
            urllib.request.urlopen(rq).read()
            sql("INSERT INTO ds04_orders (dept,lean,model_name,art,order_no,qty,"
                "per_hour_output,created_at,is_deleted) VALUES (?,?,?,?,?,?,?,?,0)",
                ('2部', 'L2', 'F051-SHOE', ART2, 'O-2', 400, PHO2, '2026-08-03'))
            s4 = db.production_target_for_model(MID)
            ck('T-4d ★多值 → state=ambiguous 且 value=None（不取第一筆、不取平均）',
               s4.get('state') == 'ambiguous' and s4.get('value') is None, '實得 %r' % s4)

            # ════ T-7 存檔重載後仍然沒有（不是只有第一次渲染時沒有）════
            print('\n-- T-7 存檔＋重載後仍然沒有這一欄 --')
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1600)
            names_a = pg.eval_on_selector_all(
                'table.zt[data-zone="裁斷機"] thead tr.hdr2 th',
                "els => els.map(e => e.textContent.replace(/\\s+/g,' ').trim())")
            rows_n = pg.locator('tr[data-zone="裁斷機"][data-seq]').count()
            ck('T-7a 重載後列還在（前提自證，否則 T-7b 是空測）', rows_n >= 1,
               '裁斷機列數 %d' % rows_n)
            ck('T-7b ★重載後裁斷機欄數仍 = 29 且仍**有**「生産目標」（F-104）',
               len(names_a) == 29 and (('生産目標' in names_a) or ('生產目標' in names_a)),
               '實得 %d 欄：%s' % (len(names_a), '｜'.join(n or '(序號)' for n in names_a)))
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
    print('F-073 結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
