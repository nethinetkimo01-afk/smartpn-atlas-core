# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2(生產目標欄整欄移除,API 回傳也不再帶 production_target)】
#   範圍:c-1b(整頁每一張分區表都有「生産目標」欄)。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""出包前【功能正確性關卡 a–h】—— 專治「三分鐘就被看出是錯的」。

Jim 2026-08-03：前兩版的失效不是服務掛掉，是功能本身錯（Model 位置錯、
MP 沒照 Model 分、欄位重複）。以下每一條都在真畫面上驗，附截圖 + DOM 實得值。

  a. Model 位置：層級必須是 鞋名 → Model → ART
  b. MP 照 Model 分：兩 Model 各一組，改 A 不動 B（逐格 bit 比對）
  c. 欄位不重複：整頁枚舉欄名，同名 >1 = 紅；裁斷機 22 欄、ATOM 8 欄逐欄列出
  d. 同一功能入口數 = 1
  e. 黃底灰底分對：衍生格逐欄點下去打字，打不進去才算對
  f. 「不一定都有」：裁斷機 6 組 post、YINGHUI 2 組、其餘 0 組，沒有的根本不畫
  g. 分區不錯位：逐分區列出其下的道名清單
  h. 逐頁截圖存 00_HANDOFF/screenshots/ 交中樞審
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
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'f047_gate_%d.db' % os.getpid())
R = []
EOLR = 60
SHOT_N = [100]        # 本檔截圖從 1xx 起，不覆蓋逐格輸入那批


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


def hdr_names(pg, zname):
    """★I-UI §三之二：表頭是**兩層** —— 第一層是 post 工序名（跨三欄），第二層才是欄名。
    ∴「欄名」的正確讀法是**兩層合起來**（`印线/画线 標時`）；
    只讀第二層會看到六組一模一樣的「標時」，那不是重複欄，是少讀了一層。
    ★第一層一律 `colspan=3`（含隱藏的兩欄）→ 攤平後與第二層**逐欄對齊**。
    """
    return pg.evaluate("""(zn)=>{
      const t=document.querySelector('table.zt[data-zone="'+zn.replace(/"/g,'\\\\"')+'"]');
      if(!t) return [];
      const top=[];
      [...t.querySelectorAll('thead tr.hdr1 th')].forEach(e=>{
        const n=parseInt(e.getAttribute('colspan')||'1',10);
        const k=e.getAttribute('data-ph1')? (e.textContent.replace(/\\s+/g,' ').trim()) : '';
        for(let i=0;i<n;i++) top.push(k);
      });
      return [...t.querySelectorAll('thead tr.hdr2 th')].map((e,i)=>
        ((top[i]? top[i]+' ' : '')+e.textContent.replace(/\\s+/g,' ').trim()).trim());
    }""", zname)


def cell(z, seq, cls):
    return 'tr[data-zone="%s"][data-seq="%d"] :is(input,select).%s' % (z, seq, cls)


# 兩個 Model 刻意給**不同**源頭欄，才驗得出「MP 照 Model 分」
M1_D1 = {'part': 'D1', 'cat': '皮', 'il': '1', 'lay': '4', 'qty': '12', 'cph': '300',
         'ps-post_marking': '120', 'ps-post_heat': '60'}
M2_D1 = {'part': 'X1', 'cat': '布', 'il': '2', 'lay': '2', 'qty': '6', 'cph': '150',
         'ps-post_marking': '30', 'ps-post_heat': '15'}
# 期望標時：M1 = 3600/300/4*12/1 = 36 ；M2 = 3600/150/2*6/2 = 36... 故意錯開 → 改 qty
M2_D1['qty'] = '5'      # 3600/150/2*5/2 = 30.0
EXP_M1_STD, EXP_M2_STD = 36.0, 30.0
EXP_M1_SEC = 36.0 + 120 + 60      # 216.0
EXP_M2_SEC = 30.0 + 30 + 15       # 75.0


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    ids = {}
    for un, dn, role in (('mgr', '王經理', 'manager'), ('ed', '陳員工', 'data_entry'),
                         ('ro', '林唯讀', 'read_only')):
        db.create_user(un, dn, role, 'uitest2026')
        cc = sqlite3.connect(WORK)
        ids[un] = cc.execute('SELECT id FROM sys_users WHERE username=?', (un,)).fetchone()[0]
        cc.close()
    # 同一鞋名底下兩個 Model，各掛一個 ART —— 驗 a（鞋名→Model→ART）與 b（MP 照 Model 分）
    m1 = db.create_model('GD-M1', 'GOLDEN', 'mgr')['model_id']
    m2 = db.create_model('GD-M2', 'GOLDEN', 'mgr')['model_id']
    cc = sqlite3.connect(WORK); hids = []
    for i, (mid, art) in enumerate(((m1, 'AA-9101'), (m2, 'AA-9102'))):
        cur = cc.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
                         "VALUES (?,?,?,datetime('now'),datetime('now'))", ('GOLDEN', EOLR, 9101 + i))
        hids.append(cur.lastrowid)
        cc.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)",
                   (cur.lastrowid, art, mid))
    cc.commit(); cc.close()
    return db, ids, m1, m2, hids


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
    db, ids, M1, M2, HIDS = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('功能正確性關卡 a–h　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        rq = urllib.request.Request(base + '/api/login', method='POST',
                                    headers={'Content-Type': 'application/json'},
                                    data=_j.dumps({'username': 'mgr',
                                                   'password': 'uitest2026'}).encode())
        with urllib.request.urlopen(rq) as f:
            cookie = (f.getheader('Set-Cookie') or '').split(';')[0]
        for hid in HIDS:
            rq = urllib.request.Request(base + '/api/ie/%d/assign' % hid, method='POST',
                                        headers={'Content-Type': 'application/json',
                                                 'Cookie': cookie},
                                        data=_j.dumps({'user_id': ids['ed']}).encode())
            urllib.request.urlopen(rq).read()
        ck('P1 兩個 Model 都分派給 editor', True, 'GD-M1／GD-M2')

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            typein(pg, '#username', 'ed'); typein(pg, '#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            expand_posts(pg)

            # ════ a. Model 位置：鞋名 → Model → ART ════
            print('\n── a. Model 位置（層級 鞋名 → Model → ART）──')
            heads = pg.eval_on_selector_all(
                'table thead th', 'els => els.map(e => e.textContent.trim())')
            ck('a-1 列表頁欄序含 鞋名/Model/ART 三層', all(
                any(k in h for h in heads) for k in ('鞋名', 'model', 'ART')),
                '實得欄序：' + '｜'.join(heads))
            i_shoe = next((i for i, h in enumerate(heads) if '鞋名' in h), -1)
            i_mdl = next((i for i, h in enumerate(heads) if h.strip().lower() == 'model'), -1)
            i_art = next((i for i, h in enumerate(heads) if 'ART' in h), -1)
            ck('a-2 ★層級順序 鞋名 < Model < ART（不是 Model 掛錯層）',
               -1 < i_shoe < i_mdl < i_art,
               '欄位序位：鞋名=%d Model=%d ART=%d' % (i_shoe, i_mdl, i_art))
            mk = pg.eval_on_selector_all('td.mk', 'els => els.map(e => e.textContent.trim())')
            ck('a-3 ★Model 欄真的畫出兩個 Model', sorted(mk) == ['GD-M1', 'GD-M2'],
               'td.mk 實得：' + '／'.join(mk))
            # ★判準修正：`tr.mrow` 是**每個 EOLR 一列**（母本設計：鞋名/model/ART 用 rowspan
            #   合併成一塊，EOLR 各佔一列）。所以 2 Model × EOLR{60,120} = 4 列是**對的**。
            #   「一個 Model 收一塊、不重複」的正確判準是：**每個 model_key 只出現一個 td.mk 區塊**。
            blocks = pg.eval_on_selector_all('td.mk', 'els => els.map(e => e.textContent.trim())')
            rows_n = pg.locator('tr.mrow').count()
            per = pg.evaluate("""() => { const o={};
                document.querySelectorAll('tr.mrow[data-model]').forEach(
                  tr => { const k=tr.dataset.key; o[k]=(o[k]||0)+1; }); return o; }""")
            ck('a-4 ★一個 Model 收一塊、不重複（F-030）',
               len(blocks) == len(set(blocks)) == 2,
               'td.mk 區塊 %d 個（不重複 %d 個）；tr.mrow %d 列 ＝ 每 Model 各 EOLR 一列 %s'
               % (len(blocks), len(set(blocks)), rows_n, per))
            shot(pg, 'a_列表頁_鞋名Model_ART三層')

            # ════ d. 同一功能入口數 = 1 ════
            print('\n── d. 同一功能入口數 = 1（F-015③／F-038）──')
            fixed = pg.eval_on_selector_all('.bar .btn',
                                            'els => els.map(e => e.textContent.trim())')
            ck('d-1 固定鈕只有 3 顆（F-030）', len(fixed) == 3, '／'.join(fixed))
            pg.locator('tr.mrow').first.click(button='right'); pg.wait_for_timeout(400)
            items = pg.eval_on_selector_all('#ctx div:not(.sep)',
                                            'els => els.map(e => e.textContent.trim())')
            ck('d-2 ★右鍵選單無「編輯」（F-038：編輯的唯一入口是雙擊）',
               not any(x.strip() == '編輯' for x in items), '右鍵項：' + '／'.join(items))
            dup = [x for x in set(items + fixed) if (items + fixed).count(x) > 1]
            ck('d-3 ★固定鈕 + 右鍵項無同名重複入口', not dup,
               ('重複：' + '／'.join(dup)) if dup else '無重複（共 %d 個入口）' % len(items + fixed))
            shot(pg, 'd_右鍵選單_入口枚舉')
            pg.keyboard.press('Escape'); pg.click('body'); pg.wait_for_timeout(200)

            # ════ 進 GD-M1 輸入 ════
            def open_model(name):
                pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(800)
                expand_posts(pg)
                pg.locator('td.mk', has_text=name).first.dblclick()
                pg.wait_for_timeout(1600)

            open_model('GD-M1')
            ck('b-0 雙擊 GD-M1 進得了編輯頁', '/ie-edit' in pg.url, pg.url)
            for cls, v in M1_D1.items():
                typein(pg, cell('裁斷機', 1, cls), v)
            pg.click('#btn-save'); pg.wait_for_timeout(1500)

            # ════ c. 欄位不重複（逐欄列名，不只數欄數）════
            print('\n── c. 欄位不重複（整頁枚舉欄名）──')
            # ★欄數期望值更新（M032，2026-08-03）——**這是預期內的更新，不是把斷言放寬**：
            #   錯一 class-1 要求 post 橫向工序欄群補上【實際人數】欄，每組由
            #   標時+理論人數 兩欄改為 標時+理論人數+實際人數 三欄。
            #   裁斷機 type A：1(序號) + 9(cols) + 6 組 × 3 = 28（原 6 組 × 2 = 22）
            #   ATOM   type C：1 + 7(cols) + 0 組 = 8（無 post 組，不變）
            #   YINGHUI type D：1 + 7 + 2 組 × 3 = 14（原 12，+2）
            # ★F-073（Jim 2026-08-04，依 F-062）：**生産目標整欄移出 IE 表**（月度資料不進地基）。
            #   沿革：F-049 判裁斷段沒這欄 → F-051 改判排程表取值 → F-072 令補回（曾 +1）
            #        → **F-073 整個移出全部段**，F-072 整條失效 → 各 **−1**，回到 28/8/14。
            #   ★這是**依裁定更新期望值，不是把斷言放寬**：欄名是整頁逐欄枚舉出來比對的，
            #     少一欄（例如 post 實際人數欄不見了）照樣判紅；
            #     另加 c-1b 直接驗「生産目標」欄名出現次數 ＝ 0 —— 加回去必紅。
            # ★★F-104（Jim 2026-08-05）：生産目標**恢復** → 各 **+1**，回到 29/9/15。
            #   （F-073 把它們砍成 28/8/14；F-073 與 F-049 均作廢，F-072 隨之復活。）
            #   ★欄名仍是**逐欄枚舉比對**，少一欄照樣判紅 —— 改的是期望值，不是判準。
            for zname, want in (('裁斷機', 29), ('ATOM', 9), ('YINGHUI', 15)):
                names = hdr_names(pg, zname)
                ck('c-1 %s 欄數 = %d' % (zname, want), len(names) == want,
                   '實得 %d 欄：%s' % (len(names), '｜'.join(n or '(序號)' for n in names)))
                named = [n for n in names if n]
                d = sorted({n for n in named if named.count(n) > 1})
                ck('c-2 %s 無同名重複欄' % zname, not d,
                   ('重複欄名：' + '／'.join(d)) if d else '零重複')
            allnames = pg.eval_on_selector_all(
                'table.zt thead tr.hdr2 th',
                "els => els.map(e => e.textContent.replace(/\\s+/g,' ').trim())")
            # ★c-1b（F-073 驗收原文）：**整頁**「生産目標」欄名出現次數 ＝ 0。
            #   不點名分區、不抽樣 —— 掃全部 table.zt 的表頭；加回**任何一個分區**必紅。
            # ★★F-104（Jim 2026-08-05）：**本條整個反轉**。
            #   F-073「全面移除」與 F-049「裁斷段沒有這一欄」**均作廢**——
            #   六份真檔逐字確認 Stitching／Assembly／STF 各分頁**皆有**「生产目标」欄。
            #   ∴ 期望從「＝0」改成「**每一張 table.zt 都要有**」，
            #   **紅向 ＝ 讓它消失必紅**（F-104 明列的紅向）。
            #   ★這是**依裁定更新期望值**，不是放寬：門檻從「0 個」變成「一個都不能少」，
            #     少任何一個分區照樣判紅。
            pt_th = [n for n in allnames if '生産目標' in n or '生產目標' in n]
            zt_n = pg.locator('table.zt').count()
            ck('c-1b ★★整頁每一張分區表都有「生産目標」欄（F-104；讓它消失必紅）',
               len(pt_th) == zt_n and zt_n > 0,
               '實得 %d 處／分區表 %d 張' % (len(pt_th), zt_n))
            # ★c-3 原本是 `len(allnames) > 0` —— 那是弱斷言：整頁只要畫出一個表頭格就綠，
            #   分區塌成一個、欄群整組不見都驗不出來。改成**逐分區驗實際內容**。
            # ★★D-3（中樞 2026-08-05）：裁斷段新增第 9 個分區「同材共裁」→ 期望值 8 → 9。
            #   ★但**不寫死 9**（R25：手寫快照會腐爛——這一行寫死 8 就是這樣當場腐爛的）。
            #   改成**從 `CUTTING_ZONES_SPEC` 機械取得**：分區清單怎麼變，期望值就怎麼變。
            #   ★這不是放寬（D-32／R17）：判準仍是「**逐張數，數量必須完全相符**」，
            #     分區塌成一個、少一個、多一個照樣判紅；變的只是「該有幾個」的來源
            #     —— 從**我手打的數字**換成**系統的分區定版**。
            import importlib
            _dbmod = importlib.import_module('database')
            want_zt = len(_dbmod.CUTTING_ZONES_SPEC)
            zt_cnt = pg.locator('table.zt').count()
            ck('c-3 ★整頁分區表數 ＝ len(CUTTING_ZONES_SPEC)（逐張數，不是「有就好」）',
               zt_cnt == want_zt,
               '實得 %d 張 table.zt／分區定版 %d 個（%s）'
               % (zt_cnt, want_zt, '、'.join(_dbmod.CUTTING_ZONES_SPEC)))
            # 逐分區各自數一次，加總必須等於整頁掃到的表頭格數（跨層一致，沒有分區被漏掃）
            per_zone = pg.eval_on_selector_all(
                'table.zt',
                "els => els.map(t => ({z: t.getAttribute('data-zone'),"
                " n: t.querySelectorAll('thead tr.hdr2 th').length}))")
            ck('c-3b 逐分區欄數加總 ＝ 整頁表頭格數（沒有分區被漏掃）',
               sum(x['n'] for x in per_zone) == len(allnames),
               '逐分區 %s ＝ %d；整頁 %d'
               % ('＋'.join('%s:%d' % (x['z'], x['n']) for x in per_zone),
                  sum(x['n'] for x in per_zone), len(allnames)))

            # ════ f. 「不一定都有」════
            print('\n── f.「不一定都有」：沒有的 post 組根本不畫 ──')
            # ★★F-132（Jim 2026-08-06）：本字典先前**寫死**且把 `EMMA` 記成 0 組 ——
            #   那是 R25 說的「手寫快照會腐爛」，而且它**把一個真缺陷固化成了期望值**：
            #   真形狀庫實得 EMMA **20 列 post 有值**（skiving4／attach8／edge8／heat4），
            #   卻因為 EMMA 掛 `type C`（`post_fields_of('C')` ＝ `[]`）而一欄都不畫。
            #   斷言寫 0 → 這個「資料在、畫面沒有」的缺陷**永遠不會被判紅**。
            # ★改成**從系統定版機械取得**：`post_fields_of(CUTTING_ZONE_TYPE[zone])`。
            #   分區的 type 怎麼變，期望值就怎麼變；**判準不放寬**（仍是逐分區數、
            #   數量必須完全相符，少一組多一組照樣紅），變的只是「該有幾組」的來源
            #   —— 從我手打的數字換成系統的權威定義。
            exp_posts = {zn: len(_dbmod.post_fields_of(_dbmod.CUTTING_ZONE_TYPE.get(zn, 'A')))
                         for zn in _dbmod.CUTTING_ZONES_SPEC}
            for zn, want in exp_posts.items():
                # ★組數要從**表頭**數（每組 2 個 th：標時 + 理論人數），不能跨列數 input
                #   ——那會把「有幾列」乘進去（我第一版數到 12 ＝ 2 列 × 6 組）。
                names = hdr_names(pg, zn)
                grp = sorted({n.rsplit(' ', 1)[0] for n in names
                              if n.endswith(' 標時') or n.endswith(' 理論人數')}
                             - {'標準時間', ''})
                grp = [g for g in grp if g not in ('理論人數',)]
                n = len(grp)
                ck('f-%s post 組數 = %d' % (zn, want), n == want,
                   '實得 %d 組%s（0 = 根本不畫，不是畫成空框）'
                   % (n, ('：' + '／'.join(grp)) if grp else ''))

            # ════ g. 分區不錯位 ════
            print('\n── g. 分區不錯位（逐分區列出其下的道名）──')
            zmap = pg.evaluate("""() => {
                const o = {};
                document.querySelectorAll('table.zt').forEach(t => {
                  const z = t.getAttribute('data-zone');
                  o[z] = Array.from(t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])'))
                    .map(tr => {
                      const i = tr.querySelector(':is(input,select).part, :is(input,select).pn');
                      return i ? i.value.trim() : '';
                    }).filter(Boolean);
                });
                return o; }""")
            ck('g-1 ★D1 掛在「裁斷機」底下，不在別的分區',
               zmap.get('裁斷機') == ['D1'] and all(
                   'D1' not in v for k, v in zmap.items() if k != '裁斷機'),
               '各分區的道：' + '／'.join('%s=%s' % (k, v or '空') for k, v in zmap.items()))

            # ════ e. 黃底灰底分對（逐欄點下去打字）════
            print('\n── e. 黃底灰底：衍生格點下去打不進去才算對 ──')
            der = [('st-out', '標準時間'), ('th-out', '理論人數'),
                   ('po-post_marking', '印线理論人數'), ('po-post_heat', '热压理論人數')]
            for cls, lab in der:
                sel = cell('裁斷機', 1, cls)
                loc = pg.locator(sel)
                before = loc.input_value()
                disabled = loc.is_disabled()
                try:
                    loc.click(timeout=1500)
                    loc.press_sequentially('9', delay=5, timeout=1500)
                except Exception:
                    pass
                after = pg.locator(sel).input_value()
                bg = loc.evaluate("e => getComputedStyle(e).backgroundColor")
                ck('e-灰 %s（%s）打不進去且非黃底' % (lab, cls),
                   disabled and before == after and 'rgba(0, 0, 0, 0)' == bg,
                   'disabled=%s 打字前 %s／打字後 %s 背景 %s' % (disabled, before, after, bg))
            src = [('qty', '片數'), ('lay', '層數'), ('cph', '標準刀數'), ('il', '連刀'),
                   ('ps-post_marking', '印线標時'), ('ac', '實際人數')]
            for cls, lab in src:
                loc = pg.locator(cell('裁斷機', 1, cls))
                bg = loc.evaluate("e => getComputedStyle(e).backgroundColor")
                ck('e-黃 %s（%s）可填且黃底' % (lab, cls),
                   not loc.is_disabled() and bg == 'rgb(255, 248, 220)',
                   'disabled=%s 背景 %s（期望 rgb(255, 248, 220)）' % (loc.is_disabled(), bg))
            shot(pg, 'e_GD-M1_黃灰底與欄位')

            # ════ b. MP 照 Model 分 ════
            print('\n── b. MP 照 Model 分（兩 Model 各一組，改 A 不動 B）──')
            m1_sec = pg.locator('span[data-zone-sec="裁斷機"]').inner_text()
            m1_std = pg.locator(cell('裁斷機', 1, 'st-out')).input_value()
            ck('b-1 GD-M1 裁斷機：標時 %s／IE 秒 %s' % (EXP_M1_STD, EXP_M1_SEC),
               abs(float(m1_std) - EXP_M1_STD) < 1e-6 and abs(float(m1_sec) - EXP_M1_SEC) < 1e-6,
               'DOM 實得 標時 %s／IE 秒 %s' % (m1_std, m1_sec))

            open_model('GD-M2')
            filled = pg.evaluate("""() => Array.from(document.querySelectorAll(
                'tr[data-zone][data-seq] input')).filter(
                  i => !i.disabled && i.value.trim() !== '').length""")
            ck('b-2 ★GD-M2 是獨立的一組（打開時 0 格有值，沒沿用 GD-M1）',
               filled == 0, '有值的源頭欄格數 %d' % filled)
            for cls, v in M2_D1.items():
                typein(pg, cell('裁斷機', 1, cls), v)
            pg.click('#btn-save'); pg.wait_for_timeout(1500)
            m2_sec = pg.locator('span[data-zone-sec="裁斷機"]').inner_text()
            m2_std = pg.locator(cell('裁斷機', 1, 'st-out')).input_value()
            ck('b-3 GD-M2 裁斷機：標時 %s／IE 秒 %s（與 M1 不同）' % (EXP_M2_STD, EXP_M2_SEC),
               abs(float(m2_std) - EXP_M2_STD) < 1e-6 and abs(float(m2_sec) - EXP_M2_SEC) < 1e-6,
               'DOM 實得 標時 %s／IE 秒 %s' % (m2_std, m2_sec))
            shot(pg, 'b_GD-M2_自己的一組MP')

            # 改 GD-M1 一格 → GD-M2 逐格 bit 不動
            def snapshot():
                return pg.evaluate("""() => Array.from(document.querySelectorAll(
                    'tr[data-zone][data-seq] input')).map(i => i.className+'|'+i.value)""")
            m2_before = snapshot()
            open_model('GD-M1')
            typein(pg, cell('裁斷機', 1, 'qty'), '9')      # 12 → 129？不，先清空再打
            pg.locator(cell('裁斷機', 1, 'qty')).fill('')
            typein(pg, cell('裁斷機', 1, 'qty'), '24')
            pg.click('#btn-save'); pg.wait_for_timeout(1500)
            m1_std2 = pg.locator(cell('裁斷機', 1, 'st-out')).input_value()
            ck('b-4 改 GD-M1 片數 12→24：M1 標時 36→72', abs(float(m1_std2) - 72.0) < 1e-6,
               'DOM 實得 %s' % m1_std2)
            shot(pg, 'b_GD-M1_改片數後')
            open_model('GD-M2')
            m2_after = snapshot()
            diff = [(a, b) for a, b in zip(m2_before, m2_after) if a != b]
            ck('b-5 ★改 GD-M1 後 GD-M2 逐格 bit 不動', not diff and len(m2_before) == len(m2_after),
               ('有 %d 格變了：%s' % (len(diff), diff[:5])) if diff
               else '%d 格逐格比對，零差異' % len(m2_before))
            shot(pg, 'b_GD-M2_M1改動後不受影響')

            ck('J-1 全程無 JS 例外', not errs, '／'.join(errs) or '0 個')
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
    print('功能正確性關卡：%d 綠 / %d 紅（共 %d 條）' % (g, n - g, n))
    for nm, o in R:
        if not o:
            print('  [紅] %s' % nm)
    print('=' * 96)
    return 0 if g == n else 1


if __name__ == '__main__':
    sys.exit(main())
