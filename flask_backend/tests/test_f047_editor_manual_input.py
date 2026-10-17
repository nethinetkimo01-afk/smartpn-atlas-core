# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2(生產目標欄整欄移除,API 回傳也不再帶 production_target)】
#   範圍:TGT-*(生産目標格出現次數=1、生産目標=3600÷標時)。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""GOLDEN_DATASET_v2：**用 editor 帳號從畫面一格一格打進去**，逐格對期望值。

★Jim 2026-08-03 定死的驗證方式（v2 檔尾）：
  「不是把資料種進資料庫，是用編輯者帳號從畫面一格一格輸入。」
  「Playwright 全程附截圖 + DOM 實得值，禁用 API 直接寫入資料庫代替人工輸入。」

∴ 本檔的紀律：
  ① IE 的九道源頭欄 **一格都不種**——全部 `click()` + 逐字 `press_sequentially()` 打進去。
  ② 讀值一律讀 **DOM 實得**（`input_value()` / `inner_text()`），不讀 API 回應。
  ③ 每一步存截圖到 `00_HANDOFF/screenshots/`，交中樞審。
  ④ 只有「帳號 + 鞋名/Model/ART 結構」用資料層建 —— 那是 manager 層的事（F-027/F-028），
     **不是 IE 資料**，且編輯者本來就看不到那些入口。IE 資料 0 筆種入（本檔會自證：
     進畫面時九個分區全空）。

逐格對帳範圍（Jim 指定）：
  標時 9 格／生產目標 9 格(★F-073 後改驗「出現次數=0」)／理論人數 9 格／post ops 3 格／分區小計 6 格／段合計 3 段。
"""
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
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'f047_ui_%d.db' % os.getpid())
R = []
EOLR = 60
DIV = 3600.0 / EOLR
SHOT_N = [0]


def expand_posts(pg):
    """★I-UI §三之二：post 欄群**預設收合**（徽章）→ 要碰那三欄就得先展開。
    產品行為沒變鬆，是這支測試原本略過了「點開」這一步。"""
    pg.evaluate("()=>document.querySelectorAll('table.zt[data-zone]')"
                ".forEach(t=>expandAllPosts(t.dataset.zone,true))")
    pg.wait_for_timeout(150)


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def near(a, b, tol=1e-5):
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


# ★取樣來源修正 2026-10-12(中樞 20261012 條 2;依據 ⑨系統基本功能 第 7 條『全程完整精度,取整只在顯示層』+ C-944 畫面一律顯示到小數第一位):
#   畫面值是顯示層取整,不能拿去和完整精度的期望值比 1e-5;這幾條改成『容許顯示精度內的取整誤差(≤ 0.05)』。期望值、程式、顯示一字未動。
# ★【已改未驗】(中樞 20261012_0850 條 4):ZS/ZT/SEG 這幾條本輪沒有跑到。嘗試補夾具(為 裁斷機 建六個 post 組)後仍在
#   `ps-post_marking` 逾時。★2026-10-13 更新:徽章/收合已移除(BT-38/C-861),post 恆全展開,「輸入格不在 DOM」那個原因已不成立;
#   現在逾時的真原因是本檔建出來的 GD-M1 沒有 裁斷機 的 post 組(model_post_op 空),所以 `ps-post_marking` 根本不存在;
#   且本檔 ROWS 的 D3/D4/D5 手填標時、YINGHUI post 都是 ⑪ 寫法,
#   資料頁籤已無對應輸入欄(見 規格缺_D3至D9…20261012)。補夾具補不起來,不得算成過。見 00_未完事項 A14。
def near_disp(a, b):
    return near(a, b, tol=0.05 + 1e-9)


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
    p = os.path.join(SHOTS, '%02d_%s.png' % (SHOT_N[0], name))
    pg.screenshot(path=p, full_page=True)
    print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))
    return p


def typein(pg, sel, value):
    """★真點真打：先 click 進格子，再逐字敲。不用 fill()（那是一次性塞值，不是打字）。"""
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
        pg.wait_for_timeout(36)
        return
    loc.click()
    loc.press_sequentially(str(value), delay=12)
    pg.wait_for_timeout(40)


def cell(z, seq, cls):
    return 'tr[data-zone="%s"][data-seq="%d"] :is(input,select).%s' % (z, seq, cls)


# ── GOLDEN_DATASET_v2 九道源頭欄（中樞裁定②）───────────────────────────────
#   ★裁斷手工（type M）畫面上沒有正常時間/寬放率兩欄（真庫實查，見 J-F047-1），
#     故 D3/D4 以標時輸入：30.4×1.08＝32.832、5.75×1.15＝6.6125。
ROWS = [
    # (segment, zone, 期望 seq, {css class: 要打的字}, 說明)
    ('cutting', '裁斷機', 1, {'part': 'D1', 'cat': '皮', 'il': '1', 'lay': '4',
                             'qty': '12', 'cph': '300',
                             'ps-post_marking': '120', 'ps-post_heat': '60'}, 'D1'),
    ('cutting', '裁斷機', 2, {'part': 'D2', 'cat': '布', 'il': '2', 'lay': '6',
                             'qty': '8', 'cph': '250'}, 'D2'),
    ('cutting', '裁斷手工', 1, {'pn': 'D3', 's-standard_time': '32.832'}, 'D3'),
    ('cutting', '裁斷手工', 2, {'pn': 'D4', 's-standard_time': '6.6125'}, 'D4'),
    ('cutting', 'ATOM', 1, {'part': 'D5', 'cat': '皮', 's-standard_time': '7.5'}, 'D5'),
    ('cutting', 'YINGHUI', 1, {'part': 'D6', 'cat': '布', 's-standard_time': '11',
                               'ps-post_marking': '45'}, 'D6'),
    ('stitching', '電腦針車', 1, {'pn': 'S1', 'nt': '12.5', 'ap': '10'}, 'S1'),
    ('stitching', '電腦針車', 2, {'pn': 'S2', 'nt': '20', 'ap': '15'}, 'S2'),
    ('assembly', '成型主區', 1, {'pn': 'A1', 'nt': '25', 'ap': '8'}, 'A1'),
]

# 期望值（獨立側算，不從系統反推）
EXP_STD = {'D1': 36.0, 'D2': 9.6, 'D3': 32.832, 'D4': 6.6125, 'D5': 7.5,
           'D6': 11.0, 'S1': 13.75, 'S2': 23.0, 'A1': 27.0}
# ★期望值更新（F-073／Jim 2026-08-04，依 F-062）——**預期內更新，不是把斷言放寬**：
#   生産目標是排程表每月給的**月度資料**，IE 表是地基永不變 → **整欄移出 IE 表**。
#   沿革：F-049 沒這欄 → F-051 改判取值欄 → F-072 令補回 → **F-073 整個移出**。
#   ∴ 九格的正確期望值從「顯示 —」變成「**這一格根本不存在**」。
#   ★牙齒沒少，反而更硬：原本驗「值是 —」（欄不見了也會綠，因為讀不到就是空），
#     現在驗「**該欄在畫面上出現次數 ＝ 0**」＋「舊公式的值不出現在該列任何一格」。
#   舊公式沿革值（哪天冒出來就是它跑回來了）：D1 會是 3600/36=100、S1 會是 3600/13.75=261.81…
EXP_TGT_FORBIDDEN = {k: 3600.0 / v for k, v in EXP_STD.items()}


def abs_or_none(s):
    """把畫面字串轉成 float；轉不動（'—'、空字串、文字欄）回 None。
    用來判「這一格的值是不是舊公式算出來的那個數」，而不是拿字串硬比
    —— 字串比會被 '100' vs '100.0' vs '100.000000' 這種格式差異騙過去。"""
    try:
        return float(str(s).replace(',', '').strip())
    except (TypeError, ValueError):
        return None
EXP_TH = {k: v / DIV for k, v in EXP_STD.items()}
EXP_POST_OPS = {('裁斷機', 1, 'post_marking'): 120.0 / DIV,      # 印线 → 2.0
                ('裁斷機', 1, 'post_heat'): 60.0 / DIV,          # 热压 → 1.0
                ('YINGHUI', 1, 'post_marking'): 45.0 / DIV}      # 烘鞋垫 → 0.75
EXP_ZONE_SEC = {'裁斷機': 225.6, '裁斷手工': 39.4445, 'ATOM': 7.5,
                'YINGHUI': 56.0, '電腦針車': 36.75, '成型主區': 27.0}
EXP_SEG_SEC = {'cutting': 328.5445, 'stitching': 36.75, 'assembly': 27.0}
ROW_ZONE = {d: (z, s) for (_, z, s, _, d) in ROWS}
SEG_OF = {d: seg for (seg, _, _, _, d) in ROWS}


def setup_structure():
    """只建【帳號 + 鞋名/Model/ART】—— manager 層的結構（F-028），**不是 IE 資料**。"""
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    ids = {}
    for un, dn, role in (('mgr', '王經理', 'manager'),
                         ('ed', '陳員工', 'data_entry'),
                         ('ro', '林唯讀', 'read_only')):
        db.create_user(un, dn, role, 'uitest2026')
        cc = sqlite3.connect(WORK)
        ids[un] = cc.execute('SELECT id FROM sys_users WHERE username=?', (un,)).fetchone()[0]
        cc.close()
    m1 = db.create_model('GD-M1', 'GOLDEN', 'mgr')['model_id']
    cc = sqlite3.connect(WORK)
    cur = cc.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
                     "VALUES (?,?,?,datetime('now'),datetime('now'))", ('GOLDEN', EOLR, 9001))
    hid = cur.lastrowid
    cc.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)",
               (hid, 'AA-9101', m1))
    cc.commit(); cc.close()
    return db, ids, m1, hid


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

    db, ids, M1, HID = setup_structure()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('GOLDEN v2：editor 帳號畫面逐格輸入 + 逐格對帳　port %d　EOLR=%d' % (port, EOLR))
    print('截圖目錄：00_HANDOFF/screenshots/')
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        # 分派給 editor（manager 的動作；畫面尚無入口，D-1 已登錄，走 API 完成前置）
        import json as _j
        rq = urllib.request.Request(base + '/api/login', method='POST',
                                    headers={'Content-Type': 'application/json'},
                                    data=_j.dumps({'username': 'mgr',
                                                   'password': 'uitest2026'}).encode())
        with urllib.request.urlopen(rq) as f:
            ck_cookie = (f.getheader('Set-Cookie') or '').split(';')[0]
        rq = urllib.request.Request(base + '/api/ie/%d/assign' % HID, method='POST',
                                    headers={'Content-Type': 'application/json',
                                             'Cookie': ck_cookie},
                                    data=_j.dumps({'user_id': ids['ed']}).encode())
        with urllib.request.urlopen(rq) as f:
            ck('P1 manager 把 GD-M1 分派給 editor（前置，非 IE 資料）', f.status == 200)

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))

            # ── 一、editor 從登入頁真的登入 ──
            print('\n── 一、editor 登入（真打帳密）──')
            pg.goto(base + '/', wait_until='domcontentloaded'); pg.wait_for_timeout(500)
            ck('L-1 根路徑落登入頁（G0 命脈①）', '/login' in pg.url, pg.url)
            shot(pg, 'editor_登入頁')
            typein(pg, '#username', 'ed')
            typein(pg, '#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            who = pg.locator('#who').inner_text()
            # 【依 C-1258 / 10_SPEC 第 49 部 49-2 更新期望值】頁首那一格只顯示顯示名,括號裡的角色程式字(data_entry)已拿掉(2026-10-03);
            #   舊期望『data_entry in #who』早於 49-2,沒隨條文更新。登入成功改看顯示名在頁首;角色改由 /api/me 讀(角色本身沒變、只是不在頁首顯示)。
            me = pg.evaluate("fetch('/api/me').then(r=>r.json())")
            ck('L-2 editor 登入成功且角色正確(顯示名在頁首;角色由 /api/me 讀)',
               '陳員工' in who and 'data_entry' not in who and (me.get('user') or {}).get('role') == 'data_entry', '%s／%s' % (who, (me.get('user') or {}).get('role')))
            ck('L-3 列表頁看得到被分派的 GD-M1', pg.locator('tr.mrow').count() > 0,
               '%d 列' % pg.locator('tr.mrow').count())
            shot(pg, 'editor_鞋型列表')

            # ── 二、雙擊 model 進編輯頁（F-038：編輯的唯一入口）──
            print('\n── 二、雙擊 model 進編輯頁（F-038 唯一入口）──')
            pg.locator('td.mk').first.dblclick(); pg.wait_for_timeout(1600)
            ck('E-1 雙擊 model 格進得了編輯頁', '/ie-edit' in pg.url, pg.url)
            if 'eolr=60' not in pg.url:
                pg.click('#eolr-60'); pg.wait_for_timeout(1200)
            ck('E-2 EOLR 切到 60（真點切換鈕）', 'eolr=60' in pg.url or
               'on' in (pg.locator('#eolr-60').get_attribute('class') or ''), pg.url)
            # ★自證：進來時 IE 資料是 0 筆（沒有任何種資料）
            #   只數**源頭欄**（黃底可填的）——衍生欄本來就顯示「—」，把它算成「有值」
            #   會讓這條永遠紅（我第一版就是這樣寫錯的）。
            filled = pg.evaluate(
                """() => Array.from(document.querySelectorAll(
                     'tr[data-zone][data-seq] input')).filter(
                       i => !i.disabled && i.value.trim() !== '').length""")
            ck('E-3 ★進畫面時源頭欄 0 格有值（自證未種資料）', filled == 0,
               '有值的源頭欄格數 %d' % filled)
            nrow = pg.locator('tr[data-zone][data-seq]').count()
            nnew = pg.locator('tr[data-newrow="1"]').count()
            ck('E-4 ★空分區只有一行空白新增列（D-F047-03）', nrow == nnew,
               '總列數 %d／空白新增列 %d（相等才對；不等 ＝ 有憑空補出來的假既有列）'
               % (nrow, nnew))
            shot(pg, 'editor_編輯頁_輸入前_全空')

            # ── 三、一格一格打進去 ──
            print('\n── 三、九道源頭欄：一格一格真打（不是 fill、不是 API）──')
            tabs = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型'}
            for seg in ('cutting', 'stitching', 'assembly'):
                rows_here = [r for r in ROWS if r[0] == seg]
                if seg != 'cutting':
                    # ★頁籤是 SPA 式切換（setSeg 只改 JS 狀態、**不改 URL**），
                    #   故判準看 `#tab-<seg>` 有沒有 on，不是看網址（第一版看錯地方）。
                    pg.click('#tab-%s' % seg); pg.wait_for_timeout(1300)
                    ck('T-%s 真點頁籤切到 %s 段' % (seg, tabs[seg]),
                       'on' in (pg.locator('#tab-%s' % seg).get_attribute('class') or ''),
                       '#tab-%s class=%r' % (seg, pg.locator('#tab-%s' % seg).get_attribute('class')))
                for (_, zone, seq, fields, label) in rows_here:
                    # 每次都打進該分區當下那一行**空白新增列**（seq 由系統給）
                    tr = pg.locator('tr[data-zone="%s"][data-newrow="1"]' % zone)
                    got_seq = int(tr.get_attribute('data-seq'))
                    if got_seq != seq:
                        ck('IN-%s 空白新增列 seq' % label, False,
                           '期望 seq=%d／實得 %d' % (seq, got_seq))
                    for cls, val in fields.items():
                        typein(pg, cell(zone, got_seq, cls), val)
                    print('     [打完] %s → %s seq%d：%s' %
                          (label, zone, got_seq, '／'.join('%s=%s' % kv for kv in fields.items())))
                    pg.click('#btn-save'); pg.wait_for_timeout(1500)
                    ok_msg = pg.locator('#msg.ok').count() > 0
                    ck('IN-%s 存檔成功（畫面回報）' % label, ok_msg,
                       pg.locator('#msg').inner_text())
                shot(pg, 'editor_%s段_輸入後' % seg)

            # ── 四、存檔後重開，值還在（G0 命脈④）──
            print('\n── 四、重開頁面：值不漂移（G0 命脈④）──')
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1400)
            expand_posts(pg)
            drift = []
            for (seg, zone, seq, fields, label) in ROWS:
                if seg != 'cutting':
                    continue
                for cls, val in fields.items():
                    got = pg.locator(cell(zone, seq, cls)).input_value()
                    if not (got == val or near(got, val)):
                        drift.append('%s.%s 打 %s／重開 %s' % (label, cls, val, got))
            ck('P-1 裁斷段重開後源頭欄零漂移', not drift, '／'.join(drift) or '全部一致')

            # ── 五、逐格對帳 ──
            print('\n── 五、逐格對帳（DOM 實得 vs GOLDEN v2 期望）──')

            cur_seg = ['cutting']          # reload 後回到 URL 帶的 segment

            def goto_seg(seg):
                if cur_seg[0] != seg:
                    pg.click('#tab-%s' % seg); pg.wait_for_timeout(1200)
                    cur_seg[0] = seg

            # ★標時欄在畫面上是哪一顆 input，**依該分區的 std_source 而定**（F-035）：
            #   裁斷機＝刀數公式 → 灰底衍生欄 `st-out`
            #   裁斷手工/ATOM/YINGHUI＝手填 → **黃底源頭欄 `s-standard_time`**
            #   針車/成型＝寬放公式 → 灰底衍生欄 `st-out`
            STD_CLS = {'D1': 'st-out', 'D2': 'st-out',
                       'D3': 's-standard_time', 'D4': 's-standard_time',
                       'D5': 's-standard_time', 'D6': 's-standard_time',
                       'S1': 'st-out', 'S2': 'st-out', 'A1': 'st-out'}
            print('\n  ▸ 標時 9 格')
            for label, exp in EXP_STD.items():
                goto_seg(SEG_OF[label]); z, s = ROW_ZONE[label]
                got = pg.locator(cell(z, s, STD_CLS[label])).input_value()
                ck('STD-%s 標時（%s）' % (label, STD_CLS[label]), near(got, exp),
                   '期望 %s／DOM 實得 %s' % (exp, got))

            # ★★★本區塊的口徑本輪**整個翻面**（2026-08-06，據地基原文，非自行判斷）：
            #   `F-104`（Jim 2026-08-05）逐字寫著「**F-049 與 F-073 均作廢**」，
            #   生産目標 ＝ `3600 ÷ 標準時間`、**灰底衍生欄**、紅向「讓生產目標欄消失 → **必紅**」。
            #   ∴ 這裡原本那條「舊公式 3600÷標時 **不得**出現在該列任何一格」
            #   守的是**已作廢的 F-073** —— 而它先前之所以是綠的，
            #   是因為畫面 `recalc()` 停在 F-073 的世界、**根本沒在算這一欄**
            #   （格子畫得出來、值永遠空白）。**＝ 把缺陷固化成期望值**
            #   （F-132 EMMA 那次同型：守衛寫死了錯的期望，於是真缺陷被鎖住）。
            #   本輪改成守 F-104：**這一格必須等於 3600÷標時**。判準沒有放寬，是換了正確的那把尺。
            print('\n  ▸ 生產目標 9 格：**F-104 ＝ 3600÷標時**（F-073 已作廢）')
            for label, exp_tgt in EXP_TGT_FORBIDDEN.items():
                goto_seg(SEG_OF[label]); z, s = ROW_ZONE[label]
                loc = pg.locator(cell(z, s, 'tg-out'))
                ck('TGT-%s ★★生産目標格出現次數 ＝ 1（F-104；讓它消失必紅）' % label,
                   loc.count() == 1, '該欄在畫面上出現次數 %d' % loc.count())
                got = loc.input_value() if loc.count() == 1 else None
                ck('TGT-%s ★★生産目標 ＝ 3600÷標時 ＝ %.6f（F-104，**灰底衍生欄**）'
                   % (label, exp_tgt),
                   got is not None and abs_or_none(got) is not None
                   and abs(abs_or_none(got) - exp_tgt) < 1e-6,
                   'DOM 實得 %r／期望 %.6f' % (got, exp_tgt))
                ck('TGT-%s ★該格是**衍生欄**（唯讀灰底），不得手改' % label,
                   loc.count() == 1 and loc.get_attribute('readonly') is not None,
                   'readonly=%r' % (loc.get_attribute('readonly') if loc.count() == 1 else None))

            print('\n  ▸ 理論人數 9 格（標時÷60）')
            for label, exp in EXP_TH.items():
                goto_seg(SEG_OF[label]); z, s = ROW_ZONE[label]
                got = pg.locator(cell(z, s, 'th-out')).input_value()
                ck('TH-%s 理論人數' % label, near(got, exp),
                   '期望 %.6f／DOM 實得 %s' % (exp, got))

            print('\n  ▸ post ops 3 格')
            goto_seg('cutting')
            for (z, s, key), exp in EXP_POST_OPS.items():
                got = pg.locator(cell(z, s, 'po-' + key)).input_value()
                ck('POST-%s.%s' % (z, key), near(got, exp),
                   '期望 %s／DOM 實得 %s' % (exp, got))

            print('\n  ▸ 分區小計 6 格（分區 IE 秒 ＋ 分區理論人數）')
            for zone, exp in EXP_ZONE_SEC.items():
                seg = 'cutting' if zone in ('裁斷機', '裁斷手工', 'ATOM', 'YINGHUI') else (
                    'stitching' if zone == '電腦針車' else 'assembly')
                goto_seg(seg)
                sec = pg.locator('span[data-zone-sec="%s"]' % zone).inner_text()
                th = pg.locator('td[data-zone-th="%s"]' % zone).inner_text()
                ck('ZS-%s 分區 IE 秒' % zone, near_disp(sec, exp),
                   '期望 %s／DOM 實得 %s%s' % (exp, sec,
                     '　★45.6 ＝ post 沒進小計' if zone == '裁斷機' else ''))
                ck('ZT-%s 分區小計（理論人數）' % zone, near_disp(th, exp / DIV),
                   '期望 %.6f／DOM 實得 %s' % (exp / DIV, th))

            print('\n  ▸ 段合計 3 段')
            for seg, exp in EXP_SEG_SEC.items():
                goto_seg(seg)
                sec = pg.locator('#seg-ie-sec').inner_text()
                mp = pg.locator('#seg-mp').inner_text()
                ck('SEG-%s IE 秒合計' % seg, near_disp(sec, exp),
                   '期望 %s／DOM 實得 %s' % (exp, sec))
                ck('SEG-%s 理論人數合計' % seg, near_disp(mp, exp / DIV),
                   '期望 %.6f／DOM 實得 %s' % (exp / DIV, mp))
                shot(pg, '對帳_%s段' % seg)

            ck('J-1 頁面全程無 JS 例外', not errs, '／'.join(errs) or '0 個')
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s)
            except OSError:
                pass

    g = sum(1 for _, o in R if o); n = len(R)
    print('\n' + '=' * 96)
    print('editor 畫面逐格輸入：%d 綠 / %d 紅（共 %d 條）　截圖 %d 張'
          % (g, n - g, n, SHOT_N[0]))
    for nm, o in R:
        if not o:
            print('  [紅] %s' % nm)
    print('=' * 96)
    return 0 if g == n else 1


if __name__ == '__main__':
    sys.exit(main())
