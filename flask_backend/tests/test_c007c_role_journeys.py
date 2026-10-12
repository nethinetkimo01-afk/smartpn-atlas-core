# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-12,依 C-310:ATOM 標時不再手填】(中樞裁示 20261012 條 3)
#   本檔的 E-5 起要在 ATOM 的 s-standard_time 輸入格手填 7.5,C-310 之後 ATOM 標時由機器切割時間/層數×片數×1.12 算出、不再手填,
#   前提已不存在,跑到該輸入格逾時中止,因此也產不出 c007c_role_result.json。
#   連帶:test_foundation_lock_audit.py 的 F-006(引用本檔 E-8,依賴本檔產物)一併作廢。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過;不得手造 c007c_role_result.json 或任何測試基準檔。
#   清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""C-007c 角色動線實測 —— 不是測功能，是模擬真人上班。

三個角色各走完整動線，每一步斷言「看到什麼 → 能做什麼 → 做完去哪」，任一步走不下去即紅。

  ① 編輯者(data_entry)：登入 → 列表頁看到 manager 分派給我的型體 → 只能編輯派給自己的
     → 雙擊 model 進編輯 → 裁斷各分區逐筆填源頭欄(含 ATOM 手填標時、裁斷機連刀)
     → 新增道 → 新增 ART → 存 → 重開驗持久 → 右鍵送審
  ② manager：分派鞋型 → 收到待審 → 查看 → 通過/駁回(帶原因) → 設鎖定版(與審核獨立) → 解鎖
  ③ 唯讀(read_only)：全程 0 個可改入口

★方法學（HUB_PROTOCOL R6）：真點真跑真斷言，禁搜字串當證據。
★每個畫面的每顆按鈕、每個右鍵項逐一真點，零未點；同一功能入口數 > 1 記缺陷。

跑法：python flask_backend/tests/test_c007c_role_journeys.py
"""
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'c007c_%d.db' % os.getpid())
R = []
DEFECTS = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % (d,)) if d else ''))
    return bool(ok)


def defect(code, desc):
    DEFECTS.append((code, desc))
    print('  [缺陷] %s：%s' % (code, desc))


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


def login(pg, base, user, pw):
    pg.goto(base + '/login', wait_until='domcontentloaded')
    pg.fill('#username', user); pg.fill('#password', pw)
    pg.click('button[type=submit]'); pg.wait_for_timeout(1200)


def seed():
    """模擬數據：1 鞋名 → 2 Model → 各掛 ART。用資料層直接種（種資料不是本測的受測對象）。"""
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()

    users = {}
    for un, dn, role in (('mgr', '王經理', 'manager'),
                         ('ed',  '陳員工', 'data_entry'),
                         ('ro',  '林唯讀', 'read_only')):
        db.create_user(un, dn, role, 'uitest2026')
        cc = sqlite3.connect(WORK)
        users[un] = cc.execute('SELECT id FROM sys_users WHERE username=?', (un,)).fetchone()[0]
        cc.close()

    m1 = db.create_model('MDL-1', 'SHOE-A', 'mgr')['model_id']
    m2 = db.create_model('MDL-2', 'SHOE-A', 'mgr')['model_id']

    # 每個 Model 掛一個 ART，並建對應 ob_header（分派以 header_id 為鍵）
    cc = sqlite3.connect(WORK)
    hids = []
    for i, (mid, art) in enumerate(((m1, 'AA-1001'), (m2, 'AA-1002'))):
        cur = cc.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
                         "VALUES (?,?,?,datetime('now'),datetime('now'))", ('SHOE-A', 60, 1000 + i))
        hid = cur.lastrowid
        hids.append(hid)
        cc.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)",
                   (hid, art, mid))
    cc.commit(); cc.close()
    return db, users, m1, m2, hids


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    for s in ('', '-shm', '-wal'):
        try: os.remove(WORK + s)
        except OSError: pass

    db, users, M1, M2, HIDS = seed()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print('=' * 92)
        print('C-007c 角色動線實測（模擬真人上班）　port %d' % port)
        print('=' * 92)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)

        with sync_playwright() as pw:
            br = pw.chromium.launch()

            # ════════════════════════════════════════════════════════════
            print('\n── ② manager 動線（先跑：編輯者要先被分派才有事做）──')
            ctx_m = br.new_context(); pg = ctx_m.new_page()
            merr = []; pg.on('pageerror', lambda e: merr.append(str(e)))
            login(pg, base, 'mgr', 'uitest2026')
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)

            ck('M-1 登入後到得了列表頁（看到什麼）',
               pg.locator('tr.mrow').count() > 0,
               '%d 列' % pg.locator('tr.mrow').count())
            ck('M-1b 列表頁身分列顯示角色',
               'manager' in pg.locator('#who').inner_text(),
               pg.locator('#who').inner_text())

            # 逐一真點固定鈕（零未點）
            fixed = ['#btn-new-shoe', '#btn-reload', '#btn-export']
            ck('M-2 固定鈕只有 搜尋框+3 顆（F-030）',
               pg.locator('.bar .btn').count() == 3,
               '%d 顆' % pg.locator('.bar .btn').count())
            pg.click('#btn-reload'); pg.wait_for_timeout(700)
            ck('M-2a 真點「重新載入」後列表仍在', pg.locator('tr.mrow').count() > 0)
            pg.fill('#q', 'MDL-1'); pg.wait_for_timeout(400)
            n_f = pg.locator('tr.mrow').count()
            pg.fill('#q', ''); pg.wait_for_timeout(400)
            ck('M-2b 真打搜尋框會過濾', n_f < pg.locator('tr.mrow').count(),
               '過濾後 %d / 全部 %d' % (n_f, pg.locator('tr.mrow').count()))

            # 右鍵選單：逐項存在性（每一項稍後真點）
            pg.locator('tr.mrow').first.click(button='right'); pg.wait_for_timeout(400)
            items = pg.locator('#ctx div:not(.sep)')
            labels = [items.nth(i).inner_text() for i in range(items.count())]
            ck('M-3 右鍵選單開得起來（做完去哪）', items.count() > 0, '／'.join(labels))
            # ★F-038（Jim 2026-08-01 裁定）：右鍵移除「編輯」，其餘五項全部保留。
            for want in ('在此鞋型新增 Model', '批次移轉 ART', 'Model 管理', '送審', '刪除'):
                ck('M-3 右鍵有「%s」（F-029，裁定後仍保留）' % want,
                   any(want in l for l in labels), '／'.join(labels))
            ck('M-3z ★右鍵已無「編輯」項（F-038 裁定）',
               not any(l.strip() == '編輯' for l in labels), '／'.join(labels))
            pg.keyboard.press('Escape'); pg.click('body'); pg.wait_for_timeout(200)

            # ★manager 分派鞋型 —— F-031/F-032：分派是 manager 端的動作
            has_assign_ui = any('分派' in l for l in labels)
            ck('M-4 ★manager 在列表頁有「分派」入口（F-031 要求 manager 端型體分派動作）',
               has_assign_ui, '右鍵項：' + '／'.join(labels))
            if not has_assign_ui:
                defect('D-1', 'manager 在 /ie-list 上沒有任何「分派型體給編輯者」的入口；'
                              '分派 API 存在(/api/ie/<hid>/assign)但畫面沒接上 → 動線斷在第一步')

            # 走 API 完成分派（畫面走不通時的替代路徑，據實標明）
            r_assign = pg.evaluate(
                """async ([hid,uid])=>{const r=await fetch('/api/ie/'+hid+'/assign',
                   {method:'POST',credentials:'same-origin',
                    headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({user_id:uid})});return {s:r.status,j:await r.json()}}""",
                [HIDS[0], users['ed']])
            ck('M-4b 分派 API 以 manager 身分呼叫成功（功能本身存在，F-032）',
               r_assign['s'] == 200 and r_assign['j'].get('ok') is True, str(r_assign))

            # 待審佇列（審核動線）——先讓編輯者送審，這裡先確認頁面到得了
            pg.goto(base + '/ie/reviews', wait_until='networkidle'); pg.wait_for_timeout(800)
            ck('M-5 manager 進得了待審頁 /ie/reviews', 'review' in pg.url or pg.locator('body').count() > 0, pg.url)
            q0 = pg.evaluate("""async()=>{const r=await fetch('/api/ie/review/queue',
                                {credentials:'same-origin'});return {s:r.status,j:await r.json()}}""")
            ck('M-5b 待審佇列 API 通（此時應 0 筆）',
               q0['s'] == 200 and len(q0['j'].get('reviews', [])) == 0, str(q0['s']))

            # ════════════════════════════════════════════════════════════
            print('\n── ① 編輯者動線（最高權重）──')
            ctx_e = br.new_context(); pe = ctx_e.new_page()
            eerr = []; pe.on('pageerror', lambda e: eerr.append(str(e)))
            login(pe, base, 'ed', 'uitest2026')
            pe.goto(base + '/ie-list', wait_until='networkidle'); pe.wait_for_timeout(900)

            ck('E-1 編輯者登入後看到列表頁',
               pe.locator('tr.mrow').count() > 0, '%d 列' % pe.locator('tr.mrow').count())

            # ★F-031：列表頁最重點 = manager 分派給我維護的型體
            body_txt = pe.locator('body').inner_text()
            has_mine = ('分派' in body_txt) or ('我的' in body_txt) or \
                       pe.locator('[data-assigned], .assigned, #my-assign').count() > 0
            ck('E-2 ★★列表頁看得到「manager 分派給我的型體」（F-031 編輯者最重點資訊）',
               has_mine, '分派標示存在=%s' % bool(has_mine))
            if not has_mine:
                defect('D-2', '編輯者在 /ie-list 看不到「分派給我的型體」；'
                              '且 /api/ie/assignments_by_user 需 manager 權限，編輯者結構上拿不到自己的清單')

            r_mine = pe.evaluate(
                """async (uid)=>{const r=await fetch('/api/ie/assignments_by_user?user_id='+uid,
                   {credentials:'same-origin'});return {s:r.status}}""", users['ed'])
            ck('E-2b ★編輯者查得到自己的分派清單（API 層）',
               r_mine['s'] == 200, 'HTTP %s（403＝該端點限 manager）' % r_mine['s'])
            if r_mine['s'] != 200:
                defect('D-3', '/api/ie/assignments_by_user 掛 _require_manager()，'
                              '編輯者查自己的分派會 403 → F-031 在 API 層就不可能達成')

            # ★只能編輯派給自己的、其他鞋型看得到改不了
            ck('E-3 其他鞋型「看得到」（列表未被過濾掉）',
               pe.locator('tr.mrow').count() >= 2, '%d 列' % pe.locator('tr.mrow').count())
            locked_marks = pe.locator('tr.mrow[data-readonly], tr.mrow .lock, tr.mrow[title*="不可"]').count()
            ck('E-3b ★未分派的鞋型在畫面上看得出「改不了」',
               locked_marks > 0, '唯讀標示 %d 處' % locked_marks)
            if locked_marks == 0:
                defect('D-4', '列表頁對「派給我的」與「不是我的」零視覺差異，'
                              '編輯者無法分辨哪些能改 → 只能靠存檔失敗才知道')

            # 雙擊 model 格進編輯（F-025：只准綁 td.mk）
            pe.locator('tr.mrow td.mk').first.dblclick(); pe.wait_for_timeout(1500)
            ck('E-4 雙擊 model 格 → 進編輯頁（做完去哪）', '/ie-edit' in pe.url, pe.url)
            in_edit = '/ie-edit' in pe.url
            if in_edit:
                pe.wait_for_timeout(1200)
                ck('E-4b 編輯頁畫得出分區表', pe.locator('table.zt').count() > 0,
                   '%d 個分區表' % pe.locator('table.zt').count())
                # ★突變④防線：渲染的欄數必須等於後端分區規格給的欄數。
                #   硬編欄數（如 cols.slice(0,5)）會讓這條乾淨判紅，而不是讓下游
                #   E-5 以 TimeoutError 崩掉 —— 崩潰式的紅無法區分「斷言抓到」與
                #   「測試自己壞了」（R6：斷言要說得出它抓到什麼）。
                sys.path.insert(0, FB)
                import database as _db
                _want = _db.get_zone_cols('cutting', '裁斷機') or []
                _posts = _db.post_fields_of(_db.CUTTING_ZONE_TYPE.get('裁斷機', 'A'))
                _exp_th = len(_want) + len(_posts) * 2
                _got_th = pe.locator('table.zt[data-zone="裁斷機"] thead tr.hdr2 th').count()
                ck('E-4c ★渲染欄數＝後端分區規格（突變④防線：硬編欄數必紅）',
                   _got_th >= _exp_th,
                   '裁斷機表頭 th=%d／規格要求 %d（基礎 %d 欄＋後製 %d 組×2）'
                   % (_got_th, _exp_th, len(_want), len(_posts)))

                # ★F-026 版面語言逐項
                ck('F-026-1 頂部常駐白話說明列（黃底/灰底怎麼看）',
                   pe.locator('#legend').count() == 1 and
                   '黃底' in pe.locator('#legend').inner_text() and
                   '灰底' in pe.locator('#legend').inner_text())
                ck('F-026-2 分區＝區段標題列，右側帶分區小計',
                   pe.locator('tr.zone-h').count() == pe.locator('table.zt').count() and
                   pe.locator('tr.zone-h td[data-zone-th]').count() > 0,
                   '%d 標題列 / %d 分區表' % (pe.locator('tr.zone-h').count(),
                                              pe.locator('table.zt').count()))
                cut_tb = 'table.zt[data-zone="裁斷機"] tbody'
                before_vis = pe.locator(cut_tb).is_visible()
                pe.locator('tr.zone-h[data-zone-h="裁斷機"]').click(); pe.wait_for_timeout(300)
                after_vis = pe.locator(cut_tb).is_visible()
                ck('F-026-2b ★真點標題列 → 收合', before_vis and not after_vis,
                   '%s → %s' % (before_vis, after_vis))
                ck('F-026-2c 收合後分區小計仍看得到',
                   pe.locator('tr.zone-h[data-zone-h="裁斷機"] td[data-zone-th]').is_visible())
                pe.locator('tr.zone-h[data-zone-h="裁斷機"]').click(); pe.wait_for_timeout(300)
                ck('F-026-2d 再點 → 展開回來', pe.locator(cut_tb).is_visible())

                ck('F-026-3 每分區常駐一行空白新增列（無「新增」按鈕）',
                   pe.locator('table.zt tbody tr[data-newrow="1"]').count() ==
                   pe.locator('table.zt').count() and
                   pe.locator('button:has-text("新增列"), button:has-text("＋ 新增道")').count() == 0,
                   '%d 空白列' % pe.locator('table.zt tbody tr[data-newrow="1"]').count())
                ck('F-026-4 無值顯示「—」不顯示 0',
                   '—' in pe.locator('tr.zone-h[data-zone-h="ATOM"]').inner_text(),
                   pe.locator('tr.zone-h[data-zone-h="ATOM"]').inner_text()[:60])
                ac = pe.locator('table.zt[data-zone="裁斷機"] :is(input,select).ac').first
                ck('F-026-5 實際人數 placeholder＝「人工判斷」',
                   ac.get_attribute('placeholder') == '人工判斷', ac.get_attribute('placeholder'))
                pe.goto(pe.url.replace('segment=cutting', 'segment=stitching'),
                        wait_until='networkidle'); pe.wait_for_timeout(1200)
                ap = pe.locator('table.zt :is(input,select).ap').first
                ck('F-026-6 寬放% 帶預設（既有列帶值或 placeholder 標預設）',
                   (ap.input_value() or '') != '' or '預設' in (ap.get_attribute('placeholder') or ''),
                   'value=%r ph=%r' % (ap.input_value(), ap.get_attribute('placeholder')))
                pe.goto(pe.url.replace('segment=stitching', 'segment=cutting'),
                        wait_until='networkidle'); pe.wait_for_timeout(1200)
                # ★I-UI §三之三（2026-08-06）：欄寬改由 **class** 決定不再逐欄寫 inline style
                #   （數值欄一律 `.num` 72px、名稱欄 `.flex` 彈性、機器名稱 `.mcn` 140px）。
                #   ∴ 判準改成量**實際算出來的寬**，而不是讀 `style.width`
                #   —— 讀 inline style 在改成 class 之後會一律拿到 0，兩邊都 0 就變成假綠。
                w_name = pe.locator('table.zt[data-zone="裁斷機"] tr.hdr2 th.frz-2').evaluate(
                    "e=>Math.round(e.getBoundingClientRect().width)")
                w_num = pe.locator('table.zt[data-zone="裁斷機"] tr.hdr2 th.num').first.evaluate(
                    "e=>Math.round(e.getBoundingClientRect().width)")
                ck('F-026-7 名稱欄寬 > 數值欄窄（實測算出來的寬，非 inline style）',
                   w_name > w_num, '名稱欄 %dpx > 數值欄 %dpx' % (w_name, w_num))
                ck('F-026-7b ★I-UI §三之三：數值欄統一 **72px**（值域 0-100 的欄不拉寬）',
                   w_num == 72, '實得 %dpx' % w_num)
                tabs = [pe.locator('#tabs button').nth(i).inner_text()
                        for i in range(pe.locator('#tabs button').count())]
                ck('F-026-8 製程段用頁籤（裁斷/針車/成型/STF）',
                   set(tabs) == {'裁斷', '針車', '成型', 'STF'}, '／'.join(tabs))

                # ★逐筆填源頭欄：裁斷機連刀 1 與 2、ATOM 手填標時、每筆寬放不同
                cut = 'table.zt[data-zone="裁斷機"] tbody tr'
                r0 = pe.locator(cut).nth(0)
                r0.locator(':is(input,select).part').fill('鞋面A')
                r0.locator(':is(input,select).lay').fill('1'); r0.locator(':is(input,select).qty').fill('11')
                r0.locator(':is(input,select).cph').fill('1')
                # ★★C-741:連刀 = 真的 `<select>` ⇒ ★用選的,★不是打的。
                r0.locator(':is(input,select).il').select_option('1')
                r0.locator(':is(input,select).ac').fill('3')
                pe.wait_for_timeout(400)
                v1 = r0.locator(':is(input,select).st-out').input_value()
                ck('E-5 裁斷機連刀=1 → 標時 39600（真填真算）', abs(float(v1) - 39600) < 1e-6, v1)
                # ★D-F047-03 修復後：空分區**只有一行**空白新增列（先前憑空多畫一列假的既有列）。
                #   要填第二道，就照真人流程：先存檔，系統才再長出下一行空白新增列。
                pe.locator('#btn-save').click(); pe.wait_for_timeout(1400)
                r1 = pe.locator(cut).nth(1)
                r1.locator(':is(input,select).part').fill('鞋面B')
                r1.locator(':is(input,select).lay').fill('1'); r1.locator(':is(input,select).qty').fill('11')
                r1.locator(':is(input,select).cph').fill('1')
                r1.locator(':is(input,select).il').select_option('2')
                r1.locator(':is(input,select).ac').fill('2')
                pe.wait_for_timeout(400)
                v2 = r1.locator(':is(input,select).st-out').input_value()
                ck('E-5b 裁斷機連刀=2 → 標時 19800', abs(float(v2) - 19800) < 1e-6, v2)
                ck('E-5c ★填第二列＝用常駐空白列新增道（沒有新增鈕也加得出來）',
                   pe.locator(cut).count() >= 2, '%d 列' % pe.locator(cut).count())

                atom = 'table.zt[data-zone="ATOM"] tbody tr'
                pe.locator(atom).first.locator(':is(input,select).part').fill('鞋墊')
                pe.locator(atom).first.locator(':is(input,select).s-standard_time').fill('7.5')
                pe.locator(atom).first.locator(':is(input,select).ac').fill('1')
                pe.wait_for_timeout(400)
                ck('E-6 ATOM 手填標時 7.5（不被公式覆寫）',
                   abs(float(pe.locator(atom).first.locator(':is(input,select).s-standard_time').input_value()) - 7.5) < 1e-9)

                zth = pe.locator('tr.zone-h[data-zone-h="裁斷機"] td[data-zone-th]').inner_text()
                zac = pe.locator('tr.zone-h[data-zone-h="裁斷機"] td[data-zone-ac]').inner_text()
                ck('E-7 分區小計＝逐筆活加總（理論 39600/60+19800/60 = 990）',
                   abs(float(zth) - 990) < 1e-6, zth)
                ck('E-7b 分區實際人數小計＝3+2 = 5', abs(float(zac) - 5) < 1e-9, zac)
                seg_th_before = pe.locator('#seg-mp').inner_text()

                # ★存檔（動線的死穴：員工存不進去 = A 包不成立）
                pe.click('#btn-save'); pe.wait_for_timeout(2500)
                mtxt = pe.locator('#msg').inner_text()
                saved = '已儲存' in mtxt
                ck('E-8 ★★編輯者按「儲存」真的存得進去', saved, mtxt)
                if not saved:
                    defect('D-5', '編輯者存不了 IE 表：PUT /api/model/<id>/ie_row 掛 _require_manager()，'
                                  'data_entry 一律 403 → A 包定義「員工能正確輸入一份完整 IE 表」不成立')

                # 重開驗持久
                pe.reload(wait_until='networkidle'); pe.wait_for_timeout(1600)
                v1r = pe.locator(cut).nth(0).locator(':is(input,select).st-out').input_value() \
                    if pe.locator(cut).count() else ''
                ck('E-9 ★重開後值持久（不漂移）', v1r == v1, '存前 %s／重開 %s' % (v1, v1r))

                # 新增 ART（F-028：編輯者可以新增 ART）
                r_art = pe.evaluate(
                    """async (hid)=>{const r=await fetch('/api/ie/add_art',{method:'POST',
                       credentials:'same-origin',headers:{'Content-Type':'application/json'},
                       body:JSON.stringify({art:'AA-9001',header_id:hid})});
                       return {s:r.status}}""", HIDS[0])
                ck('E-10 ★編輯者可新增 ART（F-028）', r_art['s'] == 200,
                   'HTTP %s' % r_art['s'])
                if r_art['s'] != 200:
                    defect('D-6', '/api/ie/add_art 掛 _require_manager()，'
                                  '與 F-028「編輯者可以新增 ART」直接牴觸')

            # 右鍵送審
            pe.goto(base + '/ie-list', wait_until='networkidle'); pe.wait_for_timeout(900)
            pe.locator('tr.mrow').first.click(button='right'); pe.wait_for_timeout(400)
            has_rv = pe.locator('#ctx-review').count() > 0
            ck('E-11 右鍵有「送審」項', has_rv)
            if has_rv:
                pe.click('#ctx-review'); pe.wait_for_timeout(900)
                rmsg = pe.locator('#msg').inner_text()
                ok_rv = '尚未開放' not in rmsg and '失敗' not in rmsg
                ck('E-11b ★★真點「送審」後真的送出去了', ok_rv, rmsg)
                if not ok_rv:
                    defect('D-7', '列表頁「送審」是死鈕：ctxReview() 只彈「本階段尚未開放」，'
                                  '而 /api/ie/review/submit 早就存在 → F-029 未接線')

            # ════════════════════════════════════════════════════════════
            print('\n── ③ 唯讀動線：全程 0 個可改入口 ──')
            ctx_r = br.new_context(); pr = ctx_r.new_page()
            rerr = []; pr.on('pageerror', lambda e: rerr.append(str(e)))
            login(pr, base, 'ro', 'uitest2026')
            pr.goto(base + '/ie-list', wait_until='networkidle'); pr.wait_for_timeout(900)
            ck('R-1 唯讀登入後看得到列表', pr.locator('tr.mrow').count() > 0)
            # ★判準＝「看不看得到」，不是「DOM 裡有沒有」：display:none 的元素 count() 仍為 1，
            #   拿 count() 判會把已正確隱藏的入口誤判成缺陷（假紅同樣有害）。
            vis_newshoe = pr.locator('#btn-new-shoe:visible').count()
            dom_newshoe = pr.locator('#btn-new-shoe').count()
            ck('R-2 ★唯讀看不到「＋ 新增鞋型」（F-015②/F-027）', vis_newshoe == 0,
               '可見 %d 顆／DOM %d 顆' % (vis_newshoe, dom_newshoe))
            if vis_newshoe:
                defect('D-8', '唯讀帳號看得到「＋ 新增鞋型」按鈕；列表頁未依角色渲染'
                              ' → 違反 F-015②「唯讀帳號不得出現任何可改入口」')
            pr.locator('tr.mrow').first.click(button='right'); pr.wait_for_timeout(400)
            # ★前提斷言（R6）：先確認右鍵選單到底開沒開，否則「0 個可改項」與
            #   「選單根本沒出現」外觀相同，斷言分不出是哪一種。
            ctx_shown = pr.locator('#ctx').is_visible()
            ritems = pr.locator('#ctx div:not(.sep):visible')
            rlabels = [ritems.nth(i).inner_text() for i in range(ritems.count())]
            bad = [l for l in rlabels if any(k in l for k in ('新增', '刪除', '移轉', '送審', '編輯'))]
            ck('R-3 ★唯讀右鍵 0 個可改項', not bad,
               '選單%s；可見項 %d 個%s'
               % ('有開' if ctx_shown else '未開（＝0 入口，亦符合）',
                  len(rlabels), ('，可改項：' + '／'.join(bad)) if bad else ''))
            if bad:
                defect('D-9', '唯讀右鍵選單仍有可改項：%s' % '／'.join(bad))
            pr.keyboard.press('Escape'); pr.click('body')
            pr.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % M1,
                    wait_until='networkidle'); pr.wait_for_timeout(1500)
            # ★前提斷言（R6）：先確認編輯頁真的渲染出來了，否則「0 個可填格」可能只是
            #   頁面根本沒畫（同 CLAUDE.md 坑#2「寫入 0 列卻綠燈」的形狀）。
            n_zt = pr.locator('table.zt').count()
            n_cell_all = pr.locator('table.zt input').count()
            rendered = n_zt > 0 and n_cell_all > 0
            ck('R-4a 前提：唯讀開得了編輯頁且表格真的畫出來', rendered,
               '分區表 %d 個／格子總數 %d' % (n_zt, n_cell_all))
            vis_save = pr.locator('#btn-save:visible').count()
            dom_save = pr.locator('#btn-save').count()
            n_edit = pr.locator('table.zt input:not([disabled])').count()
            ck('R-4 ★唯讀在編輯頁看不到「儲存」', vis_save == 0,
               '可見 %d 顆／DOM %d 顆' % (vis_save, dom_save))
            ck('R-5 ★唯讀在編輯頁 0 個可鍵入格', rendered and n_edit == 0,
               '可填格 %d／格子總數 %d（前提：表格已渲染=%s）' % (n_edit, n_cell_all, rendered))
            if vis_save or n_edit:
                defect('D-10', '唯讀帳號直接開 /ie-edit 仍看到儲存鈕(可見%d)與可填格(%d)：'
                               '編輯頁未依角色渲染' % (vis_save, n_edit))

            # ── 入口數重複檢查（F-015③）──
            # ★F-038 裁定後：「編輯」的入口恰為 1 ＝ 左鍵雙擊 model 格。
            #   兩面都要驗——只驗「右鍵沒有」會漏掉「雙擊也被一起拿掉」的情況
            #   （那就從 2 個入口變成 0 個，功能整個不見，而斷言照樣綠）。
            dup = []
            n_ctx_edit = pe.locator('#ctx-edit').count()
            if n_ctx_edit > 0:
                dup.append('「編輯」：雙擊 model 格 + 右鍵「編輯」＝ 2 個入口')
            pe.goto(base + '/ie-list', wait_until='networkidle'); pe.wait_for_timeout(800)
            pe.locator('tr.mrow td.mk').first.dblclick(); pe.wait_for_timeout(1500)
            dbl_ok = '/ie-edit' in pe.url
            if not dbl_ok:
                dup.append('「編輯」：右鍵已移除但雙擊也進不去＝0 個入口（功能整個不見）')
            ck('X-1 同一功能入口數 ＝ 1（F-015③／F-038 裁定）', not dup,
               '右鍵編輯項 %d 個＋雙擊可進編輯頁=%s → 入口數 %d'
               % (n_ctx_edit, dbl_ok, n_ctx_edit + (1 if dbl_ok else 0)))
            if dup:
                defect('D-11', '同一動作兩個入口：%s（F-029/F-030 同時要求兩者，'
                               '與 F-015③ 相衝突，需 Jim 裁）' % '／'.join(dup))

            ck('零錯誤 三個角色全程零 pageerror',
               not (merr or eerr or rerr), (merr + eerr + rerr)[:2])
            br.close()
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    # ★落結果檔供地基對照（test_foundation_lock_audit.py）讀取。
    #   目的：地基對照的 CROSS 條目不再手抄本檔的綠紅——手抄的第二份表述必然先腐爛
    #   （D-42／R25）。讀不到此檔時 audit 一律標「未跑」，不猜。
    import json
    with open(os.path.join(tempfile.gettempdir(), 'c007c_role_result.json'), 'w',
              encoding='utf-8') as fp:
        json.dump({'assertions': {n_: ok for n_, ok in R},
                   'defects': [c for c, _ in DEFECTS],
                   'green': g, 'red': r}, fp, ensure_ascii=False)
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅' % (g, r))
    for n_, ok in R:
        if not ok: print('  紅 - %s' % n_)
    if DEFECTS:
        print('\n缺陷清單（動線走不下去的點）：')
        for c, d in DEFECTS: print('  %s  %s' % (c, d))
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
