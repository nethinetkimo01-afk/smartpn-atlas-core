# -*- coding: utf-8 -*-
r"""129 模擬環境劇本 **b–f** —— 補既有 pack drill 沒驗到的五條（中樞 2026-08-03 令）。

既有 `test_deploy_129_pack_drill.py` 已覆蓋：
  a 斷網無憑證真雙擊 exit 0／g rollback／h 移走 bundle 必紅／劇本 A B C D
本檔補：
  b 安裝後根路徑**用 Playwright 真渲染登入頁**（不接受只驗 API），附截圖
  c 三角色各登入一次；editor 雙擊進編輯頁，**存一格、重開值還在**
  d **放三分鐘**：服務起來後觀察 180 秒，每 30 秒打一次 health ＋ 重開一次頁面
  e 重開機模擬：停掉服務，照**開機自啟流程**重起，服務要自己回來
  f 重跑安全：同一個包再裝一次，前後 `ie_process` 筆數與 Σ **相同**

★**沿用不重造**（R-INC1）：直接 import pack drill 當函式庫，用它的
  `build_sim_origin/build_pack/build_sim_repo/double_click/http_health/...`，
  不另寫一套鏡像現場。
★跑法：`set ATLAS_DRILL=1 & set ATLAS_FIXTURE_DB=... & python test_129_scenario_bf.py`
★**不可與 pack drill 同時跑**（共用同一個鏡像現場與 port）。
★紅向框架(工單 20261017 第十六項第 1 件;F 組改造):本檔唯一的紅向 f-6 依構造恆真(破壞下在拋棄式探針),
  走 RF.judge 判無效;結束印「紅向框架:」並寫 _redframe_out/test_129_scenario_bf.txt 與 _report.json。
  只看清單、不起演練:python test_129_scenario_bf.py --redframe-static
"""
import atexit
import os
import sqlite3
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots')
sys.path.insert(0, ROOT)

import test_deploy_129_pack_drill as drill      # noqa: E402  ★沿用既有劇本的現場建置

# ★頁面內對話框回應器（2026-08-06 補接；**沿用既有那一份，不自寫第二份**）：
#   I-1（25731c1／00a6157）把全站 window.prompt/confirm 換成頁面內元件之後，
#   本檔的 `pg.on('dialog', …)` **結構上再也不會被觸發** —— 而症狀不是報錯，是
#   「點了新增鞋型 → 框開著沒人按 → 後面等一個永遠不會出現的列 → 逾時」。
#   實得（本輪 I-H 重跑 bf）：c-2a「待建 Model 的鞋型列 0 列」後整支 Timeout。
#   ★這與 QUEUE_STATE 記的「25731c1 沒動任何測試、打斷 6 支既有測試」是同一件事，
#     本檔是**第 7 支漏網的**（它要跑 20 分鐘 129 演練，那一輪沒跑到它）。
#   ★`_atlas_dlg_helper` 早就為這個情形準備好相容介面：`ans = Answer(pg)` 取代
#     `ans = {'v': None}`，其餘 `ans['v'] = …` 一行都不用改。
sys.path.insert(0, os.path.join(ROOT, 'flask_backend', 'tests'))
import _atlas_dlg_helper as dlg                 # noqa: E402

R = []
# ── 紅向框架(工單 20261017 第十六項第 1 件;F 組改造):RF 與寫檔沿用 pack drill 那一份(同一個做法只留一份) ──
RF = drill.RF
RF_FILE = 'test_129_scenario_bf.py'
RF_CATALOG = [('f-6 指紋偵測器有牙', ('f-3', 'f-4'))]
# ★AF 修(2026-10-17):f-6 原本依構造恆真(拋棄式 dict 探針)→ 改成 f6_teeth(庫複本真的少一列、同一支 fp() 重量),這張表清空。
RF_STRUCTURAL = {}
VERDICTS = []
SHOT_N = [200]          # 本檔截圖從 2xx 起
BASE = 'http://127.0.0.1:%d' % drill.SIM_PORT
USERS = (('bf_mgr', '王經理', 'manager'),
         ('bf_ed', '陳員工', 'data_entry'),
         ('bf_ro', '林唯讀', 'read_only'))
PW = 'bf123456'
# ★Jim 本機既有的排程工作（**不是**演練產物）：演練前後必須完全相同（A-4b）。
JIM_TASKS = ('SMARTPN_QUEUE_RESUME', 'SMARTPN_AUTO_RUN')


# ── D-42 單一表述：這四支**只有一份**，在 test_deploy_129_pack_drill.py ─────────
# ★為什麼收斂（2026-08-04 實得，代價很貴）：先前 bf 與 pack drill 各留一份副本，
#   結果 5000 隔離只補在 bf 那份 —— pack drill 一跑就重演同一個病（a–h 只綠了一半）。
#   **兩份實作必然有一份先腐爛**；同型第四次的 ATLAS_NIGHTLY_TASK_NAME 也是這樣漏的。
#   ∴ 這裡只留別名，改行為一律改 pack drill 那一份，兩支劇本自動同步。
n_listen_5000 = drill.n_listen_5000
user_env_get = drill.user_env_get
user_env_set = drill.user_env_set
task_state = drill.task_state


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def shot(pg, name):
    SHOT_N[0] += 1
    p = os.path.join(SHOTS, '%d_%s.png' % (SHOT_N[0], name))
    pg.screenshot(path=p, full_page=True)
    print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))


def fp(path=None):
    """資料指紋：ie_process 筆數 + 標時 Σ（f 的判準，逐項比不是比字串）。path 預設 = 鏡像 129 的庫(AF 修:可指定,f-6 紅向用)。"""
    c = sqlite3.connect('file:%s?mode=ro' % (path or drill.SIM_DB).replace('\\', '/'), uri=True)
    try:
        n = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
        s = c.execute('SELECT ROUND(COALESCE(SUM(standard_time),0),2) FROM ie_process').fetchone()[0]
        t = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        return {'ie_process': n, 'sum_std': s, 'tables': t}
    finally:
        c.close()


def f6_teeth(db_src, fp_before):
    """f-6 指紋偵測器有牙(AF 修 2026-10-17)。原本破壞下在拋棄式 dict(Σ+1.0)、只比 probe != fp_after,依構造恆真。
    改成:把「裝完的庫」複製兩份到暫存區 —— 正向那份不動;紅向那份真的刪掉一列 ie_process(模擬重裝弄丟資料),
    兩份都用【同一支 fp()】(f-3 / f-4 用的那支)重新量,再跟 fp_before 比。fp() 的 SQL 被改壞或比對被拿掉 → 本紅向抓得到。"""
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix='af_bf6_')
    try:
        pos, red = os.path.join(tmp, 'pos.db'), os.path.join(tmp, 'red.db')
        shutil.copy2(db_src, pos)
        shutil.copy2(db_src, red)
        c = sqlite3.connect(red)
        try:
            n0 = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
            c.execute('DELETE FROM ie_process WHERE rowid = (SELECT MIN(rowid) FROM ie_process WHERE standard_time > 0)')
            c.commit()
            n1 = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
        finally:
            c.close()
        mech = None if n1 == n0 - 1 else '破壞沒下成功:ie_process 沒有少一列(%s → %s)' % (n0, n1)

        def rows(x):
            return [('f-3', fp_before['ie_process'] == x['ie_process'], x['ie_process']),
                    ('f-4', fp_before['sum_std'] == x['sum_std'], x['sum_std'])]
        base = rows(fp(pos))
        red_rows = [] if mech else rows(fp(red))
        v = RF.judge('f-6 指紋偵測器有牙', ('f-3', 'f-4'), RF.observations(base), red_rows, mech)
        VERDICTS.append(v)
        ck('f-6 紅向框架:%s' % v.line(), v.counted)
        return v
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def f6_sandbox():
    """AF 修:沙箱跑 f-6 —— 合成庫(drill.sb_make_db,名字全是 SB-FAKE-*)當「裝完的庫」;fp_before 用同一支 fp() 量。
    不起服務、不建排程、不寫使用者層變數、不開瀏覽器。整套 b–f 演練(真雙擊重裝)本機跑不了,這裡只證「偵測器有牙」。"""
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix='af_bf_')
    try:
        db = os.path.join(tmp, 'after.db')
        drill.sb_make_db(db)
        before = fp(db)
        ck('沙箱 f-6 前提:合成庫 ie_process > 0 且 Σ > 0', before['ie_process'] > 0 and before['sum_std'] > 0, before)
        f6_teeth(db, before)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def seed_roles():
    """三個角色帳號（驗證用，跑完刪掉）。用現場那支 python，走真 database.create_user。"""
    ok = True
    for un, dn, role in USERS:
        code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
                'print("R:%%r" %% (d.create_user(%r,%r,%r,%r),))'
                % (drill.SIM_FB, un, dn, role, PW))
        p = drill.run([drill.SIM_PY_EXE, '-c', code], cwd=drill.SIM_FB,
                      timeout=300, env=drill.sim_env())
        out = (p.stdout or '') + (p.stderr or '')
        if "'ok': True" not in out and 'UNIQUE' not in out:
            ok = False
            print('     [X] 建帳號失敗 %s：%s' % (un, out.strip()[-160:]))
    return ok


def drop_roles():
    names = ','.join(repr(u[0]) for u in USERS)
    code = ('import sys;sys.path.insert(0,r"%s");import sqlite3,database as d;'
            'c=sqlite3.connect(d.DB_PATH);'
            'c.execute("DELETE FROM sys_users WHERE username IN (%s)");c.commit();'
            'print("REMAIN:%%d" %% c.execute("SELECT COUNT(*) FROM sys_users WHERE username IN (%s)").fetchone()[0])'
            % (drill.SIM_FB, names, names))
    p = drill.run([drill.SIM_PY_EXE, '-c', code], cwd=drill.SIM_FB,
                  timeout=300, env=drill.sim_env())
    return 'REMAIN:0' in ((p.stdout or '') + (p.stderr or ''))


def wait_health(limit=90):
    end = time.time() + limit
    while time.time() < end:
        st, _ = drill.http_health()
        if st == 200:
            return True, round(limit - (end - time.time()), 1)
        time.sleep(1.5)
    return False, limit


def serve_pids():
    """現場的 serve.py 進程 PID。

    ★第一版把路徑丟進 PowerShell `-like` 樣式並**多跳脫了一層反斜線** → 一個都抓不到，
      於是「殺服務」其實什麼都沒殺，e-2「服務自己回來」變成假綠。
      改成 PowerShell 只負責列出 (PID, CommandLine)，**比對在 Python 這邊做**，不玩跳脫。
    """
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
          "ForEach-Object { $_.ProcessId.ToString() + '|' + $_.CommandLine }")
    p = drill.run(['powershell', '-NoProfile', '-Command', ps], timeout=120)
    out, key = (p.stdout or ''), drill.SIM_REPO.lower()
    pids = []
    for line in out.splitlines():
        if '|' not in line:
            continue
        pid, cmd = line.split('|', 1)
        c = cmd.lower()
        if 'serve.py' in c and key in c and pid.strip().isdigit():
            pids.append(int(pid.strip()))
    return pids


def login_ui(pg, user):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.fill('#username', user); pg.fill('#password', PW)
    pg.click('button[type=submit]'); pg.wait_for_timeout(1400)


def _main_body():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    os.makedirs(SHOTS, exist_ok=True)
    print('=' * 96)
    print('129 劇本 b–f（補既有 pack drill 的缺口）　port %d' % drill.SIM_PORT)
    print('=' * 96)

    # ══ D-DRILL-01：本尊 5000 隔離（同型第三次；前兩次都修錯層，見 DEFECT_LOG）══
    # A-1 前提：進場前本尊 5000 必須是 0（不是 0 就代表現場已有東西，停下不硬跑）
    n5000_entry = n_listen_5000()
    ck('A-1 ★進場前本尊 5000 監聽數 ＝ 0', n5000_entry == 0, '實得 %s' % n5000_entry)
    if n5000_entry != 0:
        print('\n★A-1 紅：本尊 port 已被佔，拒絕開跑（不得在污染的現場演練）。')
        return 1
    # A-2 把演練隔離身分釘進使用者層 —— 攔的是**排程繼承的環境**那條路徑。
    # ★D-42：釘哪些變數、怎麼還原，只有 pack drill 那一份說了算（本檔不再自備一套）。
    #   2026-08-04 定因：只釘 ATLAS_PORT 是不夠的——`ATLAS_NIGHTLY_TASK_NAME` 沒釘，
    #   服務被排程重啟後就退回預設任務名，後續每顆更新鍵都 503（pack drill 9 紅的根因）。
    _saved_task = task_state(drill.DRILL_NIGHTLY_TASK)
    # ★Jim 既有的排程：演練前後必須一字不差（A-4b）。這才是「機器沒被改變」的保證。
    _saved_jim = {n: task_state(n) for n in JIM_TASKS}
    print('     [排程基線] %s'
          % '／'.join('%s=%s' % (n, _saved_jim[n]) for n in JIM_TASKS))
    # 兜底同 pack drill：pin_drill_env() 內部已 atexit 註冊還原（前置在 try 之外，
    # 一旦拋例外 finally 不會跑，機器會被**永久**留在隔離身分——那比不設更糟）。
    _saved_env = drill.pin_drill_env()
    _saved_port = _saved_env['ATLAS_PORT']
    for _n in sorted(drill.PINNED_ENV):
        ck('A-2 ★使用者層 %s 已釘成演練值（排程啟動時讀得到）' % _n,
           user_env_get(_n) == drill.PINNED_ENV[_n](),
           '原值=%r → 現值=%r' % (_saved_env[_n], user_env_get(_n)))

    # ── 前置：照既有劇本建鏡像現場並真雙擊安裝一次 ────────────────────────
    print('\n── 前置：建鏡像現場 → 建包 → 真雙擊安裝（斷網＋無憑證）──')
    drill.kill_sim_pythons(); drill.cleanup_tasks()
    rel_sha, wt = drill.build_sim_origin()
    drill.build_pack()
    drill.build_sim_repo()
    drill.start_old_watchdog()
    p0 = drill.double_click(ATLAS_SIM_CRED='no_cred')
    ck('P0 真雙擊安裝 exit 0（斷網＋無憑證）', p0.returncode == 0, 'exit %s' % p0.returncode)
    ck('P1 碼已在核可版', drill.sim_head() == rel_sha,
       'HEAD=%s／核可=%s' % (drill.sim_head(), rel_sha))
    ok_h, secs = wait_health()
    ck('P2 服務起來（health 200）', ok_h, '等 %ss' % secs)
    # A-3 ★安裝鏈（含它自己觸發的 D-48 排程）跑完，立刻驗本尊 5000 仍是 0。
    #     前兩次就是在這個窗口被佔的（PID 1488/1608、15344/1736），而且都是跑完才發現。
    n5000_post = n_listen_5000()
    ck('A-3 ★★安裝鏈（含其自行觸發的排程）之後，本尊 5000 監聽數仍 ＝ 0',
       n5000_post == 0, '實得 %s（進場前 %s）' % (n5000_post, n5000_entry))

    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            # ★裝在 context 上（不是單一 page）：之後每個新分頁都自動帶著，見 helper 檔頭。
            #   它**真的點產品自己的 #atlas-dlg-ok**，不 stub AtlasDialog、不繞過 validate——
            #   繞過就變成「測試自己演一遍」，產品接線壞掉時照樣綠（R6：綠燈不等於證據）。
            dlg.install(ctx)
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))

            # ── b 根路徑真渲染登入頁 ────────────────────────────────────
            print('\n── b 安裝後：根路徑用真瀏覽器渲染登入頁（不接受只驗 API）──')
            pg.goto(BASE + '/', wait_until='domcontentloaded'); pg.wait_for_timeout(700)
            ck('b-1 根路徑落 /login', '/login' in pg.url, pg.url)
            ck('b-2 登入表單三件真的畫出來（不是白頁）',
               pg.locator('#username').is_visible() and pg.locator('#password').is_visible()
               and pg.locator('button[type=submit]').is_visible(),
               'username/password/submit 皆可見')
            body = pg.locator('body').inner_text()
            ck('b-3 ★未登入看不到業務資料（D-C007c-05 同型）',
               '鞋名' not in body and 'ART' not in body, '登入頁字數 %d' % len(body))
            shot(pg, 'b_129安裝後_根路徑登入頁')

            # ── c 三角色登入 + editor 存一格重開還在 ────────────────────
            print('\n── c 三角色各登入一次；editor 存一格、重開值還在 ──')
            ck('c-0 建三個驗證帳號', seed_roles())
            for un, dn, role in USERS:
                login_ui(pg, un)
                pg.goto(BASE + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
                who = pg.locator('#who').inner_text()
                ck('c-1 %s（%s）登入成功且角色正確' % (un, role), role in who, who)
                shot(pg, 'c_%s_登入後列表' % role)

            # ★真 129 裝完 Model 層是空的 —— 那是**正常起點**（F-028：建鞋型/Model 是
            #   manager 的事，不是資料庫預先塞好）。所以要驗的不是「有沒有現成 Model」，
            #   而是「manager 從畫面建得出來 → 派給 editor → editor 填得進去」這條真動線。
            #   （舊 129 資料要不要回填成 Model 是另一個問題，記 J-129-1，與本條無關。）
            print('\n  ▸ c-manager：從畫面建鞋型 → 建 Model → 掛 ART → 分派給 editor')
            login_ui(pg, 'bf_mgr')
            pg.goto(BASE + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            ans = dlg.Answer(pg)     # ★原本是 {'v': None} ＋ pg.on('dialog')；見檔頭註
            ans['v'] = 'BF-SHOE'
            pg.click('#btn-new-shoe'); pg.wait_for_timeout(1200)
            # ★前提自證（舊的 d.accept() 做不到這件事）：先斷言「**真的有對話框開過**」。
            #   沒有這條，回應器若沒裝上、或按鈕改了 id，c-2a 也可能因為別的路徑而綠 ——
            #   那就是空測。helper 把每次出現的標題記進 sessionStorage，跨 goto 也數得到。
            _seen = dlg.seen(pg)
            ck('c-2a-pre ★前提：新增鞋型的**頁面內對話框真的開過**（不是零互動就冒出一列）',
               len(_seen) >= 1, '本頁開過的對話框標題：%s' % _seen)
            ck('c-2a manager 從畫面建得出鞋型',
               pg.locator('tr.mrow[data-shoe="BF-SHOE"]').count() == 1,
               '待建 Model 的鞋型列 %d 列'
               % pg.locator('tr.mrow[data-shoe="BF-SHOE"]').count())
            pg.locator('tr.mrow[data-shoe="BF-SHOE"]').first.click(button='right')
            pg.wait_for_timeout(500)
            ans['v'] = 'BF-M1'
            pg.click('#ctx-newmodel'); pg.wait_for_timeout(1800)
            ck('c-2b manager 從畫面建得出 Model',
               pg.locator('td.mk', has_text='BF-M1').count() == 1,
               'td.mk 實得 %s' % pg.eval_on_selector_all(
                   'td.mk', 'e=>e.map(x=>x.innerText.trim())'))
            row = pg.locator('tr.mrow[data-key="BF-M1"]').first
            row.click(button='right'); pg.wait_for_timeout(500)
            ans['v'] = 'BF-9001'
            # ★三條前提斷言（2026-08-06 補）：c-2c 判紅時原本只印得出「（尚未掛）」，
            #   而「沒掛上」有三種完全不同的死法，光看那四個字**分不出是哪一種**：
            #     ① 右鍵選單根本沒出「新增 ART」項（權限／mid 沒帶到）→ 連點都沒點
            #     ② 點了但對話框沒開（接線斷）                        → 沒有輸入
            #     ③ 都對，是後端拒收                                  → 產品自己會把原因寫進 #msg
            #   ∴ 逐段自證，讓紅**指名到那一段**。這三條也是 c-2c 的防空測前提。
            _n_addart = pg.locator('#ctx-addart').count()
            ck('c-2c-pre1 右鍵選單真的出「新增 ART」項（manager ∈ CAN_EDIT 且 mid 有帶到）',
               _n_addart > 0, '#ctx-addart 項數 %d；選單全項＝%s' % (
                   _n_addart, pg.eval_on_selector_all(
                       '#ctx div:not(.sep)', 'e=>e.map(x=>x.id||x.innerText.trim())')))
            _seen0 = len(dlg.seen(pg))
            if _n_addart:
                pg.click('#ctx-addart')
                # ★等 2500 不是 1800：materialize_model_ie_from_art 要在**真形狀庫**上
                #   導入第一個 ART 的整份 IE（fixture 實測 ie_process 10295 列），會比合成庫慢。
                pg.wait_for_timeout(2500)
            ck('c-2c-pre2 新增 ART 的**對話框真的開過**（接線沒斷）',
               len(dlg.seen(pg)) > _seen0, '本頁開過的框：%s' % dlg.seen(pg))
            _msg = ''
            try:
                _msg = pg.locator('#msg').inner_text().strip()[:120]
            except Exception:
                pass
            ck('c-2c 掛得上 ART', 'BF-9001' in pg.locator('tr.mrow[data-key="BF-M1"]')
               .first.inner_text(),
               '列文字＝%s｜★產品自己說的訊息＝%r'
               % (pg.locator('tr.mrow[data-key="BF-M1"]').first.inner_text()[:60], _msg))
            row = pg.locator('tr.mrow[data-key="BF-M1"]').first
            row.click(button='right'); pg.wait_for_timeout(500)
            ans['v'] = 'bf_ed'
            assign = pg.locator('#ctx div:not(.sep)', has_text='分派')
            if assign.count():
                assign.first.click(); pg.wait_for_timeout(1800)
            ck('c-2d 從畫面分派給 editor（分派入口存在）', assign.count() > 0,
               '右鍵「分派」項數 %d' % assign.count())
            shot(pg, 'c_manager_建鞋型Model並分派')

            login_ui(pg, 'bf_ed')
            pg.goto(BASE + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            nmk = pg.locator('td.mk').count()
            # ★這條紅是**產品阻斷項**，不是測試環境問題：真 129 快照裝完後 Model 層是空的，
            #   員工登入看到 0 個 Model → 一格都輸入不了。附 DB 實得數字讓紅講得清楚。
            dbn = {}
            try:
                c = sqlite3.connect('file:%s?mode=ro' % drill.SIM_DB.replace('\\', '/'), uri=True)
                for t in ('model', 'model_ie_process', 'ie_process', 'ob_articles', 'ob_header'):
                    try:
                        dbn[t] = c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0]
                    except Exception:
                        dbn[t] = '無此表'
                c.close()
            except Exception as e:
                dbn = {'_err': repr(e)[:80]}
            ck('c-2 ★editor 看得到 manager 剛建並分派的 Model（＝員工開始得了工）', nmk > 0,
               '畫面 %d 個 Model 區塊；真庫實得 %s' % (nmk, dbn))

            # ── c-5 列表頁欄位重驗（Jim 2026-08-04 令：理論人數改成含 post 後未重驗）──
            # ★口徑（Jim 母本，F-026）：鞋名｜model｜ART｜eolr｜cutting｜stitching｜Assembly
            #   ＋ 前置序號/操作欄 ＝ 8 欄。**印出實得欄名**，不只比數字——
            #   數字對而欄名錯是「看起來正常的錯誤」，那種沒有人會發現。
            heads = pg.eval_on_selector_all(
                'table thead tr:last-child th',
                "els => els.map(e => e.innerText.replace(/\\s+/g,' ').trim())")
            ck('c-5 ★列表頁欄數 ＝ 8（理論人數改含 post 後重驗）', len(heads) == 8,
               '實得 %d 欄：%s' % (len(heads), '｜'.join(h or '(空)' for h in heads)))
            # ★2026-08-06 改判準（**收嚴不是放寬**）：本條原本比對表頭**顯示文字**裡有沒有
            #   'cutting'／'stitching'，而 I-B1 三語層上線後表頭會依當前語言顯示
            #   （zh 實得「裁斷｜針車｜成型」）→ 欄位明明都在，斷言卻判紅。
            #   ★正解是改吃**語言無關的鍵** `data-col`（Q5_DONE ④：data-* 維持原始鍵，
            #     只有顯示文字換語言）。這比原本嚴：顯示文字會隨語言變，鍵不會，
            #     而且「欄還在不在」問的本來就是鍵，不是那一格印了什麼字。
            cols = pg.eval_on_selector_all(
                'table thead tr:last-child th',
                "els => els.map(e => e.dataset.col || '')")
            ck('c-5b-pre 表頭每一欄都帶 data-col（沒有鍵就只能比顯示文字，那會隨語言漂）',
               all(c for c in cols), 'data-col 實得：%s' % '｜'.join(c or '(無)' for c in cols))
            for want in ('cutting', 'stitching'):
                ck('c-5b 列表頁仍有「%s」欄（比 data-col 鍵，與顯示語言無關）' % want,
                   want in cols,
                   'data-col＝%s｜顯示文字＝%s'
                   % ('｜'.join(cols), '｜'.join(h or '(空)' for h in heads)))
            shot(pg, 'c_列表頁8欄_理論人數含post後重驗')

            if nmk:
                tgt_mk = pg.locator('td.mk', has_text='BF-M1')
                (tgt_mk.first if tgt_mk.count() else pg.locator('td.mk').first).dblclick()
                pg.wait_for_timeout(1800)
                ck('c-3 editor 雙擊進得了編輯頁', '/ie-edit' in pg.url, pg.url)
                tgt = pg.locator('tr[data-newrow="1"] input.ac').first
                tgt.click(); tgt.fill(''); tgt.press_sequentially('7', delay=15)
                pg.wait_for_timeout(300)
                before = tgt.input_value()
                pg.click('#btn-save'); pg.wait_for_timeout(1800)
                shot(pg, 'c_editor_存一格')
                url_keep = pg.url
                pg.goto(BASE + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(600)
                pg.goto(url_keep, wait_until='networkidle'); pg.wait_for_timeout(1600)
                after = pg.locator('tr[data-zone] input.ac').first.input_value()
                ck('c-4 ★存一格後重開，值還在（G0 命脈④）', after == before,
                   '存的 %r／重開讀回 %r' % (before, after))
                shot(pg, 'c_editor_重開後值還在')

            # ── d 放三分鐘 ──────────────────────────────────────────────
            print('\n── d 放三分鐘：180 秒觀察，每 30 秒 health ＋ 重開頁面 ──')
            # ★用**全新未登入的 context**看根路徑。第一版沿用 c 段登入過的分頁 → 帶著 session
            #   cookie，根路徑本來就該進 /app 而不是 /login，被我誤判成「畫面掛了」6 次。
            ctx_anon = br.new_context(viewport={'width': 1280, 'height': 800})
            pa = ctx_anon.new_page()
            rounds, bad = [], []
            t0 = time.time()
            for k in range(1, 7):
                while time.time() - t0 < k * 30:
                    time.sleep(1)
                st, _ = drill.http_health()
                page_ok, note = False, ''
                try:
                    pa.goto(BASE + '/', wait_until='domcontentloaded', timeout=20000)
                    pa.wait_for_timeout(400)
                    page_ok = ('/login' in pa.url) and pa.locator('#username').is_visible()
                except Exception as e:
                    note = repr(e)[:80]
                rounds.append((k * 30, st, page_ok))
                print('     第 %3ds：health=%s　畫面正常=%s %s' % (k * 30, st, page_ok, note))
                if st != 200 or not page_ok:
                    bad.append(k * 30)
            ck('d-1 ★180 秒內 6 次 health 全 200', all(r[1] == 200 for r in rounds),
               '／'.join('%ds=%s' % (r[0], r[1]) for r in rounds))
            ck('d-2 ★180 秒內 6 次重開頁面全部正常', all(r[2] for r in rounds),
               ('掛掉的秒數：%s' % bad) if bad else '6/6 正常')
            shot(pa, 'd_180秒觀察_最後一次')

            # ── e 重開機模擬 ────────────────────────────────────────────
            print('\n── e 重開機模擬：停掉服務 → 照開機自啟流程重起 ──')
            # ★e-2b 的基線在**這裡**取，不在退路分支裡取（原本擺在 `if not back:` 內，
            #   看門狗一旦成功就整段不執行 ＝ 最該守的那條在最常見的路徑上根本沒守）。
            n5000_before = n_listen_5000()
            took_fallback = False
            pids = serve_pids()
            ck('e-1 找得到現場的服務進程', bool(pids), 'PID=%s' % pids)
            for pid in pids:
                drill.run(['taskkill', '/F', '/PID', str(pid)], timeout=60)
            # ★必須先證明「真的停掉了」，否則 e-2「服務自己回來」是假綠
            #   （第一版抓不到 PID → 什麼都沒殺 → e-2 照樣綠）。
            went_down, st_after_kill = False, None
            for _ in range(12):
                time.sleep(0.7)
                st_after_kill, _ = drill.http_health()
                if st_after_kill != 200:
                    went_down = True
                    break
            ck('e-1b ★服務真的被停掉了（否則 e-2 是假綠）', went_down,
               '殺了 %d 個 PID，殺後 health=%s' % (len(pids), st_after_kill))
            print('     殺掉後 health=%s' % st_after_kill)
            # 129 的開機自啟＝看門狗把服務拉回來（start.bat 由看門狗/開機項驅動）
            back, secs = wait_health(limit=90)
            path = '看門狗自動拉回'
            if not back:
                # ★★ 絕不可用裸 `start.bat` 當退路（2026-08-03 踩到並已收拾）：
                #    start.bat **不釘 port**，靠環境變數決定；在劇本的 env 管道外啟動它，
                #    ATLAS_PORT 傳不到 → serve.py 用預設 **5000**，那是 Jim 的本尊 port，
                #    而且綁 0.0.0.0（實得：PID 8744 listening 0.0.0.0:5000）。
                #    改為用**現場那支 python ＋ 明確 env** 直接起 serve.py，
                #    並在起之前先確認 5000 沒被我們碰到。
                env = drill.sim_env()
                env['ATLAS_PORT'] = str(drill.SIM_PORT)          # 明確釘死，不靠繼承
                subprocess.Popen([drill.SIM_PY_EXE, 'serve.py'],
                                 cwd=drill.SIM_FB, env=env,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
                back, secs = wait_health(limit=90)
                path = '★退路：直接起 serve.py（現場 python ＋ 明確 ATLAS_PORT）'
                took_fallback = True
            # ★口徑（上一棒指出、本輪落實）：**先驗看門狗**；退路只在看門狗失效時走，
            #   而且**走了退路就不得算「服務自己回來」的證據**——
            #   原本退路成功也判 e-2 綠，於是第 5 項修好之前，e-2 一直是靠退路在綠。
            ck('e-2 ★★看門狗自己把服務拉回來（走退路不算數）',
               back and not took_fallback,
               '途徑=%s，等 %ss，新 PID=%s' % (path, secs, serve_pids()))
            if took_fallback:
                ck('e-2r 退路確實把服務救回來了（僅供診斷，不構成 e-2 的證據）', back,
                   '途徑=%s' % path)
            # ★e-2b：中樞 2026-08-04 裁定①「往後演練一律禁用 5000」。
            #   斷言是**前後都必須是 0**，不是「前後相同」——
            #   「相同」在兩邊都是 1 時也會綠，而那正是 08-03／08-04 兩次佔住本尊 port 的形狀。
            n5000_after = n_listen_5000()
            ck('e-2b ★★本尊 5000 監聽數：演練前 ＝ 0 且 演練後 ＝ 0',
               n5000_before == 0 and n5000_after == 0,
               '前=%s／後=%s（任一非 0 即紅；不接受「前後相同」）'
               % (n5000_before, n5000_after))
            # ★同樣用未登入的 context 看根路徑（登入過的分頁會正確地進 /app，不是壞掉）
            pa.goto(BASE + '/', wait_until='domcontentloaded'); pa.wait_for_timeout(700)
            ck('e-3 重起後畫面仍正常（未登入者的根路徑仍是登入頁）',
               '/login' in pa.url and pa.locator('#username').is_visible(), pa.url)
            shot(pa, 'e_重起後_登入頁')

            # ── f 重跑安全 ──────────────────────────────────────────────
            print('\n── f 重跑安全：同一個包再裝一次，前後資料必須相同 ──')
            fp_before = fp()
            print('     裝前：%s' % fp_before)
            p2 = drill.double_click(ATLAS_SIM_CRED='no_cred')
            ck('f-1 第二次雙擊同樣 exit 0', p2.returncode == 0, 'exit %s' % p2.returncode)
            ok_h2, _ = wait_health()
            ck('f-2 重裝後服務仍活（health 200）', ok_h2)
            fp_after = fp()
            print('     裝後：%s' % fp_after)
            ck('f-3 ★ie_process 筆數相同', fp_before['ie_process'] == fp_after['ie_process'],
               '前 %s／後 %s' % (fp_before['ie_process'], fp_after['ie_process']))
            ck('f-4 ★標時 Σ 相同', fp_before['sum_std'] == fp_after['sum_std'],
               '前 %s／後 %s' % (fp_before['sum_std'], fp_after['sum_std']))
            ck('f-5 表數相同', fp_before['tables'] == fp_after['tables'],
               '前 %s／後 %s' % (fp_before['tables'], fp_after['tables']))
            # ★紅向：偵測器要有牙 —— 動一格就必須翻紅（否則「相同」是恆等式，不是證據）
            # ★AF 修(2026-10-17):原本這裡是拋棄式 dict 探針(Σ+1.0)比 probe != fp_after —— 依構造恆真、沒有重跑 fp(),
            #   已拿掉;改由下一行 f6_teeth 在庫複本上真的刪一列、用同一支 fp() 重量。
            # 紅向框架(AF 修):原本依構造恆真 → 改成 f6_teeth:裝完的庫複本真的少一列,同一支 fp() 重量必須翻紅
            f6_teeth(drill.SIM_DB, fp_before)
            shot(pg, 'f_重裝後_資料守恆')

            ck('J-1 全程無 JS 例外', not errs, '／'.join(errs[:3]) or '0 個')
            br.close()
    finally:
        try:
            ck('Z-1 驗證帳號已刪除（殘留 0）', drop_roles())
        except Exception as e:
            print('     [X] 清帳號失敗：%r' % e)
        # ★劇本自己收乾淨（Jim 令 2026-08-04）：不得留殘骸給下一棒。
        #   *實得教訓*：2026-08-03 那輪留下 serve(1488)+watchdog(1608) 佔住本尊 5000，
        #   要中樞裁定才有人敢動；2026-08-04 又復發一次（PID 2872/8900）。
        #   ∴ 收拾不是「有空再做」，是劇本的一部分。
        #   ★順序：**先看門狗再服務**（顛倒的話看門狗會立刻把服務拉回來）。
        #   ★只收本演練的 PID（依 cmdline 含隔離目錄）——R26：名單外一根手指都不碰。
        try:
            drill.stop_sim_watchdog()
        except Exception as e:
            print('     [X] 收看門狗失敗：%r' % e)
        try:
            killed = drill.kill_sim_pythons()
            print('     [收拾] 收掉本演練 python %d 顆：%s' % (len(killed), killed))
        except Exception as e:
            print('     [X] 收 python 失敗：%r' % e)
        try:
            drill.cleanup_tasks()
        except Exception as e:
            print('     [X] 收排程失敗：%r' % e)
        ck('Z-2 ★收拾後本演練 port %d 沒人聽' % drill.SIM_PORT,
           not drill.dep.port_alive(drill.SIM_PORT))
        # ★A-4（Jim 2026-08-04 補）：演練不得改變機器的排程狀態。
        #   ★第一版把這條寫成「前後相同」＝**斷言寫錯**（實得 前=Ready／後=ABSENT 判紅）：
        #     `atlas_pack_drill_nightly` 是**演練自己的產物**，`cleanup_tasks()` 清掉它是正確行為；
        #     而「前=Ready」本身是上一輪中途被砍、清理沒跑到的**殘留**。
        #     ∴ 正確口徑要分兩半：
        #       · 演練自己的排程 → **跑完必須清乾淨（ABSENT）**，留著才是殘骸；
        #       · Jim 既有的排程 → **前後必須完全相同**（那才是「機器沒被改變」的保證）。
        _now_task = task_state(drill.DRILL_NIGHTLY_TASK)
        ck('A-4a ★演練自己的排程 %s 跑完已清乾淨（不留殘骸）' % drill.DRILL_NIGHTLY_TASK,
           _now_task == 'ABSENT', '實得 %s（進場時 %s，Ready 代表上一輪留下的殘留）'
           % (_now_task, _saved_task))
        _bad = [(n, a, b) for n, a, b in
                ((n, _saved_jim.get(n), task_state(n)) for n in JIM_TASKS) if a != b]
        ck('A-4b ★★Jim 既有排程前後完全相同（機器沒被演練改變）', not _bad,
           ('變動：%s' % _bad) if _bad else
           '／'.join('%s=%s' % (n, _saved_jim[n]) for n in JIM_TASKS))
        # 隔離身分還原（沒還原＝把整台機器留在演練值上，比不設更糟：
        # ATLAS_PORT 沒還原 Jim 的服務會起錯 port；ATLAS_NIGHTLY_TASK_NAME 沒還原
        # 則正式更新鍵會去叫一個演練用的、早已被清掉的排程名 → 永遠 503）
        for _n in sorted(drill.PINNED_ENV):
            user_env_set(_n, _saved_env[_n])
            ck('A-5 ★使用者層 %s 已還原成演練前的值' % _n,
               user_env_get(_n) == _saved_env[_n],
               '演練前=%r／還原後=%r' % (_saved_env[_n], user_env_get(_n)))
        ck('Z-3 ★★收拾後本尊 5000 監聽數 ＝ 0（不是「與演練前相同」——見 e-2b）',
           n_listen_5000() == 0, '實得 %s' % n_listen_5000())

    g = sum(1 for _, o in R if o); n = len(R)
    print('\n' + '=' * 96)
    print('129 劇本 b–f：%d 綠 / %d 紅（共 %d 條）　截圖 %d 張'
          % (g, n - g, n, SHOT_N[0] - 200))
    for nm, o in R:
        if not o:
            print('  [紅] %s' % nm)
    print('=' * 96)
    return 0 if g == n else 1


def main():
    if '--redframe-sandbox' in sys.argv:
        # AF 修:只跑 f-6(合成庫;不起服務、不建排程、不寫使用者層變數、不開瀏覽器)
        f6_sandbox()
        print('紅向框架:' + RF.summary(VERDICTS))
        drill.rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑')
        return 0 if VERDICTS and all(v.counted for v in VERDICTS) and all(ok for _, ok in R) else 1
    if '--redframe-static' in sys.argv:
        # 只判「依構造就無效」的(不必跑);不起服務、不建排程、不寫使用者層變數、不開瀏覽器
        for name, target in RF_CATALOG:
            if name in RF_STRUCTURAL:
                VERDICTS.append(RF.judge(name, target, {}, [], RF_STRUCTURAL[name]))
        for v in VERDICTS:
            print(v.line())
        print('紅向框架:' + RF.summary(VERDICTS))
        drill.rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑')
        return 0
    rc = 2
    try:
        rc = _main_body()
    finally:
        print('紅向框架:' + RF.summary(VERDICTS))
        drill.rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '本輪沒跑到(前提不成立提早結束或中途中斷)')
    if VERDICTS and not all(v.counted for v in VERDICTS):
        rc = rc or 1
    return rc


if __name__ == '__main__':
    sys.exit(main())
