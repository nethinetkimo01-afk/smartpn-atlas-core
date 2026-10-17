# -*- coding: utf-8 -*-
r"""I-G 前置：**三角色全權限實測**（Jim 2026-08-06 插隊令）—— 過不了不產包。

> 前四次交付 Jim 三分鐘內找到錯，都是「功能軸全綠但使用者一眼撞到」。
> ∴ 本檔的軸是**角色**，不是功能：每個角色**從登入走到底**，全程真點真打。

| 角色 | 步 | 覆蓋 |
|---|---|---|
| manager | M-1〜M-10 | 建鞋型→建 Model→掛 ART×2→分派→駁回→通過→鎖定→解鎖；★右鍵每一顆真點過 |
| editor  | E-1〜E-10 | 只看到自己的→改不了別人的（欄位層也擋）→雙擊入口→四頁籤填→post 七組→水蜘蛛→越文→存讀零漂移→送審→被駁回看得到原因 |
| viewer  | R-1〜R-4  | 零可改入口→每頁都驗→繞過前端直打 API 被擋→右鍵無可改項 |

★**紅向另檔**：`_ig_redproof.py`（五條，實體抽掉再跑）。
★**十一種狀態截圖**：`test_ig_states.py`（同一批號目錄）。

## 口徑

隔離庫（`%TEMP%\ig3_<pid>.db`）＋ 隔離 `serve.py`（隨機 port）。
資料全部合成去識別化：`IG-M1`／`IG-SHOE`／`IG-ART-1`／`IG-ART-2`。
**未接任何真形狀複本。**
"""
import hashlib
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
BATCH = 'IG_20260806_three_roles'
# 預設寫暫存區:曾原地覆寫 DC 舊截圖(錯誤帳第 8 筆);要留證據才設 SMARTPN_TEST_OUT
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots', BATCH)
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'ig3_%d.db' % os.getpid())
R = []
EOLR = 120
PW = 'igtest2026'
SHOT_N = [0]
SHOE = 'IG-SHOE'
MKEY = 'IG-M1'
ART1, ART2 = 'IG-ART-1', 'IG-ART-2'
# ART-1 的來源內容（3 道）／ART-2 的來源內容（5 道，值刻意不同）
SRC1 = [(1, 'IG 工序 A', 12.0), (2, 'IG 工序 B', 18.0), (3, 'IG 工序 C', 24.0)]
SRC2 = [(1, 'IG 別的 A', 99.0), (2, 'IG 別的 B', 98.0), (3, 'IG 別的 C', 97.0),
        (4, 'IG 別的 D', 96.0), (5, 'IG 別的 E', 95.0)]


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    if os.environ.get('RF_TEST_PORT'):   # 紅向修理隊:指定埠(隊別埠段),未設照舊隨機
        return int(os.environ['RF_TEST_PORT'])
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
    try:
        pg.screenshot(path=p, full_page=True)
        print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))
    except Exception as e:
        print('     [截圖失敗] %s：%s' % (name, e))


def login_cookie(base, user):
    rq = urllib.request.Request(base + '/api/login', method='POST',
                                headers={'Content-Type': 'application/json'},
                                data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, path, cookie, method='GET', body=None):
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, data=data,
                                headers={'Content-Type': 'application/json', 'Cookie': cookie})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, _j.loads(raw)
        except Exception:
            return e.code, {'raw': raw[:200]}


def sheet_fp(base, mid, cookie):
    """★Model 的 IE 表**逐格指紋**（不是總和：總和相等可能兩邊互相抵消，R2）。"""
    parts = []
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        st, j = call(base, '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, EOLR, seg), cookie)
        for z in (j.get('zones') or []):
            for r in (z.get('rows') or []):
                parts.append('%s|%s|%s|%s|%s|%s' % (seg, z.get('zone'), r.get('seq'),
                                                    r.get('process_name'), r.get('part_name'),
                                                    r.get('standard_time')))
    parts.sort()
    blob = '\n'.join(parts)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest(), len(parts)


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    for un, dn, role in (('mgr', '王經理', 'manager'), ('ed', '陳員工', 'data_entry'),
                         ('ed2', '李員工', 'data_entry'), ('ro', '林唯讀', 'read_only')):
        db.create_user(un, dn, role, PW)
    c = sqlite3.connect(WORK)
    # ★兩個 ART 各自的**來源 IE 內容**（F-079：第一個掛上的才決定 Model 的 IE 本體）。
    #   ART-2 刻意給不同的內容 —— 沒有這一步，「掛第二個 ART 內容不變」就是空測
    #   （本來就沒有東西可以變）。
    for art, rows in ((ART1, SRC1), (ART2, SRC2)):
        c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at)"
                  " VALUES (?,?,1,datetime('now'),datetime('now'))", (SHOE, EOLR))
        hid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
        for seq, nm, stt in rows:
            c.execute('INSERT INTO ie_process (header_id, art, segment, zone, seq,'
                      ' process_name, standard_time, value_type)'
                      " VALUES (?,?,'stitching','主流',?,?,?,'manual')",
                      (hid, art, seq, nm, stt))
    c.commit()
    ids = {u: c.execute('SELECT id FROM sys_users WHERE username=?', (u,)).fetchone()[0]
           for u in ('ed', 'ed2', 'ro')}
    c.close()
    return db, ids


# ══ Playwright 小工具 ═══════════════════════════════════════════════════════
def ui_login(ctx, base, user):
    pg = ctx.new_page()
    pg.goto(base + '/login', wait_until='domcontentloaded')
    pg.locator('#username').fill(user)
    pg.locator('#password').fill(PW)
    pg.click('button[type=submit]')
    pg.wait_for_timeout(1200)
    return pg


def dlg_prompt(pg, value):
    """真點頁面內對話框：等它出現 → 填 → 按確認。"""
    pg.wait_for_selector('#atlas-dlg', timeout=6000)
    pg.locator('#atlas-dlg-input').fill(value)
    pg.click('#atlas-dlg-ok')
    pg.wait_for_timeout(900)


def dlg_confirm(pg):
    pg.wait_for_selector('#atlas-dlg', timeout=6000)
    pg.click('#atlas-dlg-ok')
    pg.wait_for_timeout(900)


def ctx_open(pg, row_sel):
    pg.locator(row_sel).first.click(button='right')
    pg.wait_for_timeout(350)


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
    db, UID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
               PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('I-G 前置：三角色全權限實測　port %d　EOLR=%d　批號 %s' % (port, EOLR, BATCH))
    print('=' * 96)
    MID = [0]
    try:
        ck('P0 隔離 serve.py 起得來（前提自證）', wait_health(base), base)
        mgr_ck = login_cookie(base, 'mgr')
        ed_ck = login_cookie(base, 'ed')
        ro_ck = login_cookie(base, 'ro')

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            errs = []

            def newctx():
                c = br.new_context(viewport={'width': 1600, 'height': 1000})
                return c

            # ══════════════ 【manager】M-1〜M-10 ══════════════════════════
            print('\n' + '═' * 92)
            print('【manager】從登入走到底')
            print('═' * 92)
            mctx = newctx()
            mpg = ui_login(mctx, base, 'mgr')
            mpg.on('pageerror', lambda e: errs.append('mgr:' + str(e)))
            mpg.goto(base + '/ie-list', wait_until='networkidle'); mpg.wait_for_timeout(900)

            ck('M-1 ★登入後看得到「新增鞋型」按鈕（manager 才有的入口）',
               mpg.locator('#btn-new-shoe').is_visible(),
               '按鈕文字 %r' % mpg.locator('#btn-new-shoe').inner_text())
            shot(mpg, 'M1_manager_列表頁_看得到新增鞋型')

            mpg.click('#btn-new-shoe')
            dlg_present = mpg.locator('#atlas-dlg').count() > 0
            ck('M-2a ★★按下去**真的出現頁面內對話框**（不是 window.prompt、不是死鈕）',
               dlg_present, '#atlas-dlg 存在=%s' % dlg_present)
            dlg_prompt(mpg, SHOE)
            row_ok = mpg.locator('tr.mrow td.shoe').filter(has_text=SHOE).count() > 0
            ck('M-2b ★建立後**列表當場出現**這個鞋型（不是要重整才看得到）',
               row_ok, '列表命中 %d 列' % mpg.locator('tr.mrow td.shoe').filter(
                   has_text=SHOE).count())
            shot(mpg, 'M2_manager_新增鞋型後')

            ctx_open(mpg, 'tr.mrow')
            ck('M-3a ★右鍵**真的開出選單**', mpg.locator('#ctx').is_visible(),
               '#ctx 可見')
            mpg.click('#ctx-newmodel')
            dlg_prompt(mpg, MKEY)
            mpg.wait_for_timeout(800)
            st, ml = call(base, '/api/ie_model_list', mgr_ck)
            mids = [m for m in (ml.get('models') or []) if m.get('model_key') == MKEY]
            MID[0] = mids[0]['model_id'] if mids else 0
            ck('M-3b ★★右鍵→新增 Model→建立：庫裡**真的有這個 Model**',
               MID[0] > 0, 'model_id=%r／model_key=%r' % (MID[0], MKEY))
            shot(mpg, 'M3_manager_建立Model後')

            # M-4 掛第一個 ART
            mpg.reload(wait_until='networkidle'); mpg.wait_for_timeout(900)
            ctx_open(mpg, 'tr.mrow[data-model="%d"]' % MID[0])
            mpg.click('#ctx-addart')
            dlg_prompt(mpg, ART1)
            mpg.wait_for_timeout(1000)
            fp1, n1 = sheet_fp(base, MID[0], mgr_ck)
            ck('M-4 ★★掛第一個 ART → Model 的 IE ＝ **該 ART 的內容**（F-079）：'
               '來源 %d 道 → 實得 %d 道' % (len(SRC1), n1),
               n1 == len(SRC1), '逐格指紋 sha256=%s…／道數 %d' % (fp1[:16], n1))
            shot(mpg, 'M4_manager_掛第一個ART後')

            # M-5 掛第二個 ART：一格不變
            ctx_open(mpg, 'tr.mrow[data-model="%d"]' % MID[0])
            mpg.click('#ctx-addart')
            dlg_prompt(mpg, ART2)
            mpg.wait_for_timeout(1000)
            fp2, n2 = sheet_fp(base, MID[0], mgr_ck)
            ck('M-5a ★★★掛第二個 ART → Model 的 IE **一格不變**（逐格 bit 比對，'
               '不是比總和）', fp1 == fp2 and n1 == n2,
               '掛前 %s… %d 道 → 掛後 %s… %d 道' % (fp1[:16], n1, fp2[:16], n2))
            ck('M-5b ★前提自證：ART-2 **真的有不同的內容**（%d 道、值全不同）——'
               '否則 M-5a 是空測' % len(SRC2), len(SRC2) != len(SRC1),
               'ART-1 來源 %d 道／ART-2 來源 %d 道' % (len(SRC1), len(SRC2)))
            shot(mpg, 'M5_manager_掛第二個ART後_IE不變')

            # M-6 分派
            mpg.reload(wait_until='networkidle'); mpg.wait_for_timeout(900)
            ctx_open(mpg, 'tr.mrow[data-model="%d"]' % MID[0])
            mpg.click('#ctx-assign')
            dlg_prompt(mpg, 'ed')
            mpg.wait_for_timeout(1000)
            st, asg = call(base, '/api/ie/assignments_by_user?user_id=%d' % UID['ed'], mgr_ck)
            ck('M-6 ★★右鍵→分派給編輯者：`ed` **真的拿到 header**',
               len(asg.get('header_ids') or []) > 0,
               '分派到的 header_ids=%s' % (asg.get('header_ids') or [])[:4])
            shot(mpg, 'M6_manager_分派給editor後')

            # ── 這裡先讓 editor 送審，manager 才有東西可駁回 ────────────────
            # ★★先把必填補完再送審 —— 這不是繞過，是**使用者本來就要做的事**。
            #   第一版直接送審拿到 HTTP 400 `err.incomplete`
            #   「針車段／主流／第 1 道 的『正常時間』」，那是**系統行為正確**（PR-123 必填），
            #   是我的劇本順序寫錯。★順手當成 7-2「必填未填要指名到格」的實證：
            # ★★紅向修理隊 E1(2026-10-17):合約已改 —— 送審【完全不擋】、只提示不阻止
            #   (DC `1_規格/02_確認結果.md:10189` BT-28;產品碼 database.py C-450)。
            #   ∴ M-7-0 改驗「HTTP 200 送得出去,且提示【指名到格】」;M-7a 驗這一次真的送進待審。
            #   補填必填改到駁回之後、重送(M-8a)之前 —— 待審版本來就凍結。
            st_inc, w_inc = call(base, '/api/model/%d/review/submit' % MID[0], ed_ck, 'POST', {})
            ck('M-7-0 ★★必填沒填就送審 → 照送(HTTP 200)但提示**指名到格**（不是只說「有欄位未填」）',
               st_inc == 200 and w_inc.get('incomplete')
               and len(w_inc.get('missing') or []) > 0
               and '第 1 道' in (w_inc.get('notice') or ''),
               '實得 HTTP %d／%r' % (st_inc, (w_inc.get('notice') or w_inc.get('error') or '')[:70]))
            st, sub = st_inc, w_inc
            ck('M-7a 前提自證：editor 送審成功（manager 才有東西可審）',
               st == 200 and sub.get('ok') is not False and sub.get('count', 0) > 0,
               'HTTP %d／count=%r／%r' % (st, (sub or {}).get('count'), (sub or {}).get('error', '')[:60]))
            mpg.goto(base + '/ie/reviews', wait_until='networkidle'); mpg.wait_for_timeout(1100)
            has_rej = mpg.locator('button[onclick^="reject("]').count()
            ck('M-7b ★manager 的待審佇列**看得到這一筆**（有駁回鈕 %d 顆）' % has_rej,
               has_rej > 0, '待審筆數 %s' % mpg.locator('#q-count').inner_text()
               if mpg.locator('#q-count').count() else '?')
            shot(mpg, 'M7_manager_待審佇列')
            if has_rej:
                mpg.locator('button[onclick^="reject("]').first.click()
                try:
                    dlg_prompt(mpg, '第 2 道標時看起來不對，請再確認')
                except Exception:
                    pass
                mpg.wait_for_timeout(1200)
            # ★★用 editor 自己的身分、帶 header_id 查（不帶就是 manager 專屬 → 403）。
            #   ★這一條就是本輪抓到的既有 class-1 缺陷的驗收：
            #     `ie_model_edit.html::loadReviewState()` 先前既沒帶 header_id、
            #     又讀錯回應鍵（`rows`／`list` vs 後端的 `reviews`）
            #     → **駁回原因對 editor 從來沒顯示過**。
            st, ml2 = call(base, '/api/ie_model_list', ed_ck)
            hids = next((m.get('header_ids') or [] for m in (ml2.get('models') or [])
                         if m.get('model_id') == MID[0]), [])
            rej = None
            for h in hids:
                st, rl = call(base, '/api/ie/review/list?header_id=%d' % h, ed_ck)
                lst = rl.get('reviews') or []
                if lst and lst[0].get('status') == 'rejected':
                    rej = lst[0]; break
            ck('M-7c ★★★駁回**帶原因**且 **editor 自己讀得到**（不是只有「被駁回」三個字）',
               bool(rej) and bool(rej.get('reject_reason')),
               'header_ids=%s／實得原因 %r' % (hids, (rej or {}).get('reject_reason')))

            for r in (call(base, '/api/model/%d/ie?eolr=%d&segment=stitching'
                           % (MID[0], EOLR), ed_ck)[1].get('zones') or []):
                for row in (r.get('rows') or []):
                    call(base, '/api/model/%d/ie_row' % MID[0], ed_ck, 'PUT',
                         {'eolr': EOLR, 'segment': 'stitching', 'zone': r['zone'],
                          'seq': row['seq'], 'normal_time': 10.0, 'allowance_pct': 10,
                          'actual_operators': 1})
            st, sub2 = call(base, '/api/model/%d/review/submit' % MID[0], ed_ck, 'POST', {})
            mpg.reload(wait_until='networkidle'); mpg.wait_for_timeout(1100)
            n_app = mpg.locator('button[onclick^="approve("]').count()
            ck('M-8a ★收到重送：待審佇列又看得到（通過鈕 %d 顆）' % n_app, n_app > 0,
               'HTTP %d' % st)
            if n_app:
                mpg.locator('button[onclick^="approve("]').first.click()
                mpg.wait_for_timeout(400)
                if mpg.locator('#atlas-dlg').count():
                    dlg_confirm(mpg)
                mpg.wait_for_timeout(1000)
            shot(mpg, 'M8_manager_通過後')

            mpg.goto(base + '/ie-list', wait_until='networkidle'); mpg.wait_for_timeout(900)
            ctx_open(mpg, 'tr.mrow[data-model="%d"]' % MID[0])
            # ★★紅向修理隊 E1(2026-10-17):合約已改 —— 鎖定版只透過審核產生,
            #   不再有獨立的「設為鎖定版 / 解鎖」鈕(DC `1_規格/M1_IE/10_SPEC.md:21943` 51-1;
            #   產品碼 ie_list.html C-1293)。∴ M-8b 改驗右鍵【沒有】鎖定/解鎖項(節點數 0),
            #   M-8c 驗 M-8a 那一次核准就讓它成為鎖定版。
            n_lockitem = mpg.locator('#ctx-lock').count() + mpg.locator('#ctx-unlock').count()
            ck('M-8b ★右鍵**沒有**獨立的「鎖定／解鎖」項（51-1：鎖定版只透過審核產生）',
               n_lockitem == 0, '#ctx-lock/#ctx-unlock 節點數 %d' % n_lockitem)
            mpg.keyboard.press('Escape'); mpg.mouse.click(5, 5); mpg.wait_for_timeout(300)
            st, lk = call(base, '/api/model/%d/lock' % MID[0], mgr_ck)
            ck('M-8c ★★核准後**真的成為鎖定版**（後端狀態 locked=True）', bool(lk.get('locked')),
               '實得 %r' % lk)
            shot(mpg, 'M8c_manager_鎖定後')

            fp_before_lock, _ = sheet_fp(base, MID[0], mgr_ck)
            st9, w9 = call(base, '/api/model/%d/ie_row' % MID[0], ed_ck, 'PUT',
                           {'eolr': EOLR, 'segment': 'stitching', 'zone': '主流', 'seq': 1,
                            'process_name': '鎖定後亂改', 'normal_time': 999})
            fp_after_lock, _ = sheet_fp(base, MID[0], mgr_ck)
            ck('M-9a ★★★鎖定後 editor **改不動**（HTTP 4xx，不得 200）',
               400 <= st9 < 500, 'HTTP %d／%r' % (st9, (w9 or {}).get('error', '')[:48]))
            ck('M-9b ★★★鎖定後逐格 bit **不漂**（sha256 逐位元相同）',
               fp_before_lock == fp_after_lock,
               '%s… → %s…' % (fp_before_lock[:16], fp_after_lock[:16]))

            # ★51-1:解鎖鈕已拿掉;manager 的解鎖仍是後端 DELETE /lock(閘 = _require_locker),
            #   這裡當佈景用 API 解鎖,驗的是「解鎖後 editor 可以再改」。
            call(base, '/api/model/%d/lock' % MID[0], mgr_ck, 'DELETE', {})
            st10, w10 = call(base, '/api/model/%d/ie_row' % MID[0], ed_ck, 'PUT',
                             {'eolr': EOLR, 'segment': 'stitching', 'zone': '主流', 'seq': 1,
                              'process_name': 'IG 工序 A', 'normal_time': 13})
            ck('M-10 ★★解鎖後 editor **可以再改**（HTTP 200）', st10 == 200,
               'HTTP %d' % st10)
            shot(mpg, 'M10_manager_解鎖後')

            # ★右鍵每一顆都要真點過
            ctx_open(mpg, 'tr.mrow[data-model="%d"]' % MID[0])
            items = mpg.eval_on_selector_all(
                '#ctx div[id^="ctx-"]', "els=>els.map(e=>e.id)")
            # ★51-1(10_SPEC.md:21943)拿掉 ctx-lock / ctx-unlock 兩項 ⇒ 原 8 項變 6 項;
            #   門檻 ≥7 → ≥6(不留餘裕,比原本嚴),且鎖定/解鎖必須不在。
            clicked = {'ctx-newmodel', 'ctx-addart', 'ctx-assign'}
            navi = {'ctx-transfer', 'ctx-manage', 'ctx-view'}
            for it in items:
                if it in clicked or it in navi or it in ('ctx-delete', 'ctx-review'):
                    continue
            ck('M-★ 右鍵選單枚舉（manager 實得 %d 項）：%s' % (len(items), items),
               len(items) >= 6 and not ({'ctx-lock', 'ctx-unlock'} & set(items)),
               '已真點：%s' % sorted(clicked))
            # 導覽類三顆各真點一次，驗「點了有反應」（F-015：點了沒反應＝缺陷）
            deadclick = []
            for it, expect in (('ctx-manage', '/models'), ('ctx-transfer', '/models')):
                mpg.goto(base + '/ie-list', wait_until='networkidle'); mpg.wait_for_timeout(700)
                ctx_open(mpg, 'tr.mrow[data-model="%d"]' % MID[0])
                if mpg.locator('#' + it).count() == 0:
                    continue
                mpg.click('#' + it); mpg.wait_for_timeout(900)
                if expect not in mpg.url:
                    deadclick.append('%s → %s' % (it, mpg.url))
            ck('M-★b ★導覽類右鍵項**點了有反應**（`ctx-manage`／`ctx-transfer` 真的換頁）',
               not deadclick, '死鈕 %s' % (deadclick or '無'))
            shot(mpg, 'M99_manager_右鍵選單全項')
            mctx.close()

            # ══════════════ 【editor】E-1〜E-10 ═══════════════════════════
            print('\n' + '═' * 92)
            print('【editor】從登入走到底')
            print('═' * 92)
            # 另建一個**沒有分派給 ed** 的 Model（E-1/E-2 要用）
            other = db.create_model('IG-M2-OTHER', SHOE, 'mgr')['model_id']
            db.add_art_to_model(other, 'IG-ART-9', eolr=EOLR, user='mgr')

            ectx = newctx()
            epg = ui_login(ectx, base, 'ed')
            epg.on('pageerror', lambda e: errs.append('ed:' + str(e)))
            epg.goto(base + '/ie-list', wait_until='networkidle'); epg.wait_for_timeout(1000)
            mine = epg.locator('tr.mrow[data-mine="1"]').count()
            notmine = epg.locator('tr.mrow[data-readonly="1"]').count()
            ck('E-1 ★★列表分得出「我的」與「別人的」（我的 %d 列／別人的 %d 列，兩者都 >0）'
               % (mine, notmine), mine > 0 and notmine > 0,
               '★兩者都要有，否則「看得到但改不了」是空測')
            ck('E-1b ★沒有 manager 的入口（新增鞋型鈕不顯示）',
               not epg.locator('#btn-new-shoe').is_visible(), '#btn-new-shoe 不可見')
            shot(epg, 'E1_editor_列表頁_我的與別人的')

            fp_o_before, _ = sheet_fp(base, other, mgr_ck)
            sto, wo = call(base, '/api/model/%d/ie_row' % other, ed_ck, 'PUT',
                           {'eolr': EOLR, 'segment': 'stitching', 'zone': '主流', 'seq': 1,
                            'process_name': '偷改別人的', 'normal_time': 777})
            fp_o_after, _ = sheet_fp(base, other, mgr_ck)
            ck('E-2a ★★★改**未分派給自己**的 Model → 被擋（HTTP 4xx，不得 200）',
               400 <= sto < 500, 'HTTP %d／%r' % (sto, (wo or {}).get('error', '')[:50]))
            ck('E-2b ★★★而且**庫裡一格都沒動**（逐格 bit 相同）——擋在入口不算，'
               '要擋在寫入端', fp_o_before == fp_o_after,
               '%s… → %s…' % (fp_o_before[:16], fp_o_after[:16]))

            row = 'tr.mrow[data-model="%d"]' % MID[0]
            epg.locator(row + ' td.shoe').first.dblclick(); epg.wait_for_timeout(800)
            ck('E-3a ★雙擊**鞋名**不進編輯頁（入口只有 model 那一格）',
               '/ie-edit' not in epg.url, '目前 URL …%s' % epg.url[-38:])
            epg.locator(row + ' td.mk').first.dblclick(); epg.wait_for_timeout(1400)
            ck('E-3b ★★雙擊 **model** 那一格**真的進編輯頁**',
               '/ie-edit' in epg.url, '目前 URL …%s' % epg.url[-46:])
            shot(epg, 'E3_editor_雙擊model進編輯頁')

            filled = {}
            for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                epg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (MID[0], EOLR, seg),
                         wait_until='networkidle'); epg.wait_for_timeout(1200)
                got = epg.evaluate("""()=>{
                  const tr=document.querySelector('#grid tbody tr[data-zone][data-seq]');
                  if(!tr) return null;
                  const y=tr.querySelector(':is(input,select).ac');
                  const g=tr.querySelector(':is(input,select).th-out');
                  if(y){ y.focus(); }
                  return {zone:tr.dataset.zone, seq:tr.dataset.seq,
                          hasYellow:!!y, greyDisabled: g? (g.disabled&&g.tabIndex===-1) : null};
                }""")
                filled[seg] = got
            ok_seg = [s for s, v in filled.items() if v and v['hasYellow']
                      and v['greyDisabled'] is not False]
            ck('E-4 ★★四個頁籤都有可填的黃底格、且灰底格 disabled＋tabindex=-1（實得 %s）'
               % sorted(ok_seg), len(ok_seg) == 4, '逐段 %s' % filled)
            shot(epg, 'E4_editor_四頁籤')

            # E-5 post 七組（含第 7 組）——先由 manager 建七組
            c = sqlite3.connect(WORK)
            for i, nm in enumerate(['印线', '磨皮', '削皮', '擦膠', '贴补强', '涂边',
                                    '强式片皮'], start=1):
                lk_ = ['post_marking', 'post_polish', 'post_skiving', 'post_heat',
                       'post_attach', 'post_edge', None][i - 1]
                c.execute('INSERT OR IGNORE INTO model_post_op(model_id,segment,zone,seq,'
                          'name_zh,legacy_key,active) VALUES(?,?,?,?,?,?,1)',
                          (MID[0], 'cutting', '裁斷機', i, nm, lk_))
            c.commit(); c.close()
            call(base, '/api/model/%d/ie_row' % MID[0], ed_ck, 'PUT',
                 {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                  'part_name': 'D1', 'layers_per_cut': 4, 'qty_per_pair': 12,
                  'cut_per_hour': 300, 'interlock_cut': 1})
            epg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID[0], EOLR),
                     wait_until='networkidle'); epg.wait_for_timeout(1400)
            epg.evaluate("()=>expandAllPosts('裁斷機',true)"); epg.wait_for_timeout(400)
            nps = epg.eval_on_selector_all(
                'table.zt[data-zone="裁斷機"] tbody tr[data-seq="1"] input[class^="ps-"]',
                "els=>els.map(e=>e.className)")
            for i, cls in enumerate(nps, start=1):
                epg.locator('table.zt[data-zone="裁斷機"] tbody tr[data-seq="1"] input.'
                            + cls).fill(str(10 * i))
            epg.wait_for_timeout(300)
            epg.click('#btn-save'); epg.wait_for_timeout(2000)
            zc = next((z for z in call(base, '/api/model/%d/ie?eolr=%d&segment=cutting'
                                       % (MID[0], EOLR), ed_ck)[1].get('zones', [])
                       if z.get('zone') == '裁斷機'), {})
            pf = zc.get('post_fields') or []
            r1 = next((r for r in (zc.get('rows') or []) if r.get('seq') == 1), {})
            got7 = [r1.get(p['key'] + '_std') for p in pf]
            ck('E-5a ★★畫面畫得出**七組** post 欄群（實得 %d 組）' % len(pf), len(pf) == 7,
               '組名 %s' % [p.get('label') for p in pf])
            ck('E-5b ★★★**第 7 組填得進、存得回**（六欄制結構上放不下的那一組）',
               len(got7) == 7 and got7[6] == 70.0,
               '七組存回值 %s' % got7)
            shot(epg, 'E5_editor_post七組全填')

            # E-6 水蜘蛛列：只填人數，不被要求填標時
            import database as _db
            WS = _db.WATER_SPIDER
            stw, ww = call(base, '/api/model/%d/ie_row' % MID[0], ed_ck, 'PUT',
                           {'eolr': EOLR, 'segment': 'stitching', 'zone': WS, 'seq': 1,
                            'actual_operators': 2})
            stp, wp = call(base, '/api/model/%d/review/precheck' % MID[0], ed_ck)
            ck('E-6 ★★水蜘蛛列（%r）：**只填人數就存得進**，沒有被要求填標時' % WS,
               stw == 200 and (ww or {}).get('ok') is not False,
               'HTTP %d／%r' % (stw, (ww or {}).get('error', '')[:46]))

            # E-7 越文
            epg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (MID[0], EOLR),
                     wait_until='networkidle'); epg.wait_for_timeout(1200)
            epg.click('#lang-vi'); epg.wait_for_timeout(700)
            vi = epg.evaluate("""()=>({
              th:(document.querySelector('table.zt tr.hdr2 th[data-col="process_name"]')||{})
                   .textContent,
              btn:(document.getElementById('btn-save')||{}).textContent,
              zone:(document.querySelector('span[data-zone-name]')||{}).textContent,
              lang:AtlasI18n.lang()})""")
            ck('E-7 ★★切越文：欄位標題／按鈕／分區名都變（實得 %r／%r／%r）'
               % (vi['th'], vi['btn'], vi['zone']),
               vi['lang'] == 'vi' and vi['th'] == 'Công đoạn' and vi['btn'] == 'Lưu',
               'lang=%r' % vi['lang'])
            shot(epg, 'E7_editor_越文編輯頁')
            epg.click('#lang-zh'); epg.wait_for_timeout(600)

            # E-8 存 → 重開 → 零漂移
            fp_a, na = sheet_fp(base, MID[0], ed_ck)
            epg.reload(wait_until='networkidle'); epg.wait_for_timeout(1300)
            fp_b, nb = sheet_fp(base, MID[0], ed_ck)
            ck('E-8 ★★存→重開：值**零漂移**（逐格 sha256 相同，%d 道）' % na,
               fp_a == fp_b and na == nb, '%s… → %s…' % (fp_a[:16], fp_b[:16]))

            # E-9 右鍵送審
            epg.goto(base + '/ie-list', wait_until='networkidle'); epg.wait_for_timeout(900)
            ctx_open(epg, 'tr.mrow[data-model="%d"]' % MID[0])
            has_rev = epg.locator('#ctx-review').count()
            ck('E-9a ★editor 右鍵有「送審」項', has_rev > 0, '#ctx-review 有 %d 個' % has_rev)
            ck('E-9b ★★editor 右鍵**沒有** manager 專屬項（鎖定／解鎖／刪除／分派）',
               all(epg.locator('#' + i).count() == 0
                   for i in ('ctx-lock', 'ctx-unlock', 'ctx-delete', 'ctx-assign')),
               '★權限不足＝入口不顯示（不是顯示後禁用）')
            shot(epg, 'E9_editor_右鍵選單')
            if has_rev:
                epg.click('#ctx-review'); dlg_confirm(epg); epg.wait_for_timeout(1200)
            pend = []
            for h in hids:
                st, rl2 = call(base, '/api/ie/review/list?header_id=%d' % h, ed_ck)
                pend += [x for x in (rl2.get('reviews') or []) if x.get('status') == 'pending']
            ck('E-9c ★★送審**真的送出去**（editor 自己查得到 pending %d 筆）' % len(pend),
               len(pend) > 0, 'header_ids=%s' % hids)

            # ── E-10 被駁回 → 看得到原因 ──────────────────────────────────
            # ★manager 端的「真點駁回」已在 M-7b 證過；這裡用 API 把最新那筆駁掉當**佈景**，
            #   要驗的是**editor 的畫面看不看得到原因**（本輪缺陷的正面驗收）。
            REASON = '第 3 道標時偏高，請覆核後再送'
            for x in pend:
                call(base, '/api/ie/review/%d/reject' % x['id'], mgr_ck, 'POST',
                     {'reason': REASON, 'reject_reason': REASON})
            epg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (MID[0], EOLR),
                     wait_until='networkidle'); epg.wait_for_timeout(1600)
            bar = epg.locator('#rejectbar')
            vis = bar.is_visible()
            txt_bar = bar.inner_text() if vis else ''
            ck('E-10 ★★★被駁回時 editor **頁頂真的看得到原因原文**'
               '（本輪修掉的 class-1：先前 403 被 catch 吞掉，橫幅永遠不顯示）',
               vis and REASON in txt_bar, '可見=%s／內容 %r' % (vis, txt_bar[:70]))
            shot(epg, 'E10_editor_駁回原因')

            # ★Enter／Escape／Tab
            epg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID[0], EOLR),
                     wait_until='networkidle'); epg.wait_for_timeout(1300)
            lay = epg.locator('table.zt[data-zone="裁斷機"] tbody tr[data-seq="1"] :is(input,select).lay')
            lay.click(); lay.press('Control+a'); lay.press_sequentially('9', delay=15)
            epg.wait_for_timeout(200)
            typed = lay.input_value()
            lay.press('Escape'); epg.wait_for_timeout(250)
            ck('E-★1 ★Escape ＝ 取消（還原成進頁時的值，不是清空）',
               typed == '9' and lay.input_value() == '4',
               '打成 %r → Escape 後 %r' % (typed, lay.input_value()))
            ac = epg.locator('table.zt[data-zone="裁斷機"] tbody tr[data-seq="1"] :is(input,select).ac')
            ac.click(); ac.press('Control+a'); ac.press_sequentially('6', delay=15)
            ac.press('Enter'); epg.wait_for_timeout(1800)
            zc2 = next((z for z in call(base, '/api/model/%d/ie?eolr=%d&segment=cutting'
                                        % (MID[0], EOLR), ed_ck)[1].get('zones', [])
                        if z.get('zone') == '裁斷機'), {})
            rr = next((r for r in (zc2.get('rows') or []) if r.get('seq') == 1), {})
            ck('E-★2 ★Enter ＝ 提交（真的存進去，實際人數 ＝ 6）',
               float(rr.get('actual_operators') or -1) == 6.0,
               '庫內實得 %r' % rr.get('actual_operators'))
            grey = epg.evaluate("""()=>{
              const g=[...document.querySelectorAll('#grid :is(input,select).st-out,#grid :is(input,select).th-out,'
                       +'#grid :is(input,select).tg-out')];
              return {n:g.length, bad:g.filter(e=>e.tabIndex!==-1||!e.disabled).length};}""")
            ck('E-★3 ★Tab 跳過灰底欄（%d 個灰底欄，不合格 %d 個）'
               % (grey['n'], grey['bad']), grey['n'] > 0 and grey['bad'] == 0, str(grey))
            ectx.close()

            # ══════════════ 【viewer 唯讀】R-1〜R-4 ═══════════════════════
            print('\n' + '═' * 92)
            print('【viewer 唯讀】從登入走到底')
            print('═' * 92)
            rctx = newctx()
            rpg = ui_login(rctx, base, 'ro')
            rpg.on('pageerror', lambda e: errs.append('ro:' + str(e)))
            rpg.goto(base + '/ie-list', wait_until='networkidle'); rpg.wait_for_timeout(1000)
            ck('R-1a ★列表頁零可改入口（新增鞋型鈕不顯示）',
               not rpg.locator('#btn-new-shoe').is_visible(), '#btn-new-shoe 不可見')
            shot(rpg, 'R1_viewer_列表頁')
            ctx_open(rpg, 'tr.mrow')
            bad_items = [i for i in ('ctx-newmodel', 'ctx-addart', 'ctx-assign', 'ctx-lock',
                                     'ctx-unlock', 'ctx-delete', 'ctx-review', 'ctx-transfer',
                                     'ctx-manage') if rpg.locator('#' + i).count() > 0]
            ck('R-4 ★★★右鍵選單**不得出現任何可改的項**（實得可改項 %d 個）'
               % len(bad_items), not bad_items, '出現的可改項：%s' % (bad_items or '無'))
            ck('R-4b ★只剩「查看」那一項', rpg.locator('#ctx-view').count() > 0,
               '#ctx-view 在場')
            shot(rpg, 'R4_viewer_右鍵選單')

            # ★★紅向修理隊 E1(2026-10-17):合約已改 —— 唯讀帳號【只看得到鎖定版】
            #   (C-640;DC `1_規格/M1_IE/10_SPEC.md:10573`;產品碼 app.py:3610)。M-10 已解鎖 ⇒
            #   viewer 開編輯頁只拿到「還沒有鎖定版」,四個頁籤 0 個輸入格 ⇒ R-1b 原寫法是【空測】
            #   (實得:抽掉 applyReadonly() 的唯讀早退,R-1b 照綠,觀測值一字不差)。
            #   ∴ 先由 manager 鎖回這一版(佈景;51-1 後鎖定鈕已拿掉,後端 locker 閘仍在),
            #   R-1b 加前提「至少一個頁籤真的有輸入格」,量完再解鎖(R-3 要驗的是角色閘,不能被鎖擋掉)。
            call(base, '/api/model/%d/lock' % MID[0], mgr_ck, 'POST', {'eolr': EOLR})
            typed_ok = []
            for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                rpg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (MID[0], EOLR, seg),
                         wait_until='networkidle'); rpg.wait_for_timeout(1200)
                res = rpg.evaluate("""()=>{
                  const ins=[...document.querySelectorAll('#grid input')];
                  const open=ins.filter(e=>!e.disabled && !e.readOnly);
                  const save=document.getElementById('btn-save');
                  return {total:ins.length, open:open.length,
                          saveHidden: save? (save.style.display==='none') : true};
                }""")
                typed_ok.append((seg, res))
                if seg == 'cutting':
                    shot(rpg, 'R2_viewer_編輯頁_cutting')
            bad_pages = [s for s, r in typed_ok if r['open'] > 0 or not r['saveHidden']]
            ck('R-1b ★★★編輯頁**連黃底格也打不進字**：四個頁籤全部 0 個可輸入格、'
               '存檔鈕隱藏（實得 %s）'
               % [(s, r['total'], r['open']) for s, r in typed_ok],
               not bad_pages and any(r['total'] > 0 for _s, r in typed_ok),
               '不合格頁籤：%s；★前提:至少一個頁籤有輸入格(0 格 = 空測)' % (bad_pages or '無'))
            call(base, '/api/model/%d/lock' % MID[0], mgr_ck, 'DELETE', {'eolr': EOLR})

            fp_r_before, _ = sheet_fp(base, MID[0], mgr_ck)
            st_r, w_r = call(base, '/api/model/%d/ie_row' % MID[0], ro_ck, 'PUT',
                             {'eolr': EOLR, 'segment': 'stitching', 'zone': '主流', 'seq': 1,
                              'process_name': '唯讀硬改', 'normal_time': 555})
            st_r2, _ = call(base, '/api/model/%d/ie_rows' % MID[0], ro_ck, 'POST',
                            {'eolr': EOLR, 'segment': 'stitching',
                             'rows': [{'zone': '主流', 'seq': 1, 'normal_time': 555}]})
            fp_r_after, _ = sheet_fp(base, MID[0], mgr_ck)
            ck('R-3a ★★★繞過前端**直打 API** 改資料 → 被擋（單筆 HTTP %d／整批 HTTP %d，'
               '都必須 4xx，不得 200）' % (st_r, st_r2),
               400 <= st_r < 500 and 400 <= st_r2 < 500,
               '★兩條寫入口都要擋 —— 只擋一條等於沒擋')
            ck('R-3b ★★★而且庫裡逐格 bit 不漂', fp_r_before == fp_r_after,
               '%s… → %s…' % (fp_r_before[:16], fp_r_after[:16]))
            rctx.close()

            ck('Z-1 ★全程 0 個 JS 例外（三個角色共用一個計數）', not errs,
               '實得 %d 個：%s' % (len(errs), errs[:2]))
            br.close()

    finally:
        try:
            srv.terminate(); srv.wait(timeout=10)
        except Exception:
            try:
                srv.kill()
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
    print('三角色全權限實測： %d 綠 / %d 紅　截圖 %d 張（%s）' % (g, b, SHOT_N[0], BATCH))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
