# -*- coding: utf-8 -*-
r"""SIM · A4 增刪道（新世代 `/ie-edit`）—— 照 ORDERS_20260813_0900 的五步跑。

規格出處（逐條抄，見 `D:\smartpn-datacenter`）：
  · `03_功能需求FRS.md:17`   A4 增刪道
        「`btn-ins`「插」在**下方**插入;`btn-del`「×」刪該道;序號重排」
  · `03_功能需求FRS.md:128`  兩世代覆蓋表：A4 在舊世代 ✅、新世代 **🔴 無**
  · `06_界面清單.md:七`      UI-02b 新世代編輯僅 5 顆鈕，「**沒有插入/刪除鈕**」
  · `06_界面清單.md:六`      舊世代對照：`btn-ins 插 → insertRowAfter(pid)`
                              「★在此列【下方】插入」／`btn-del × → deleteRow(pid)`
  · F-059                    源頭欄兩個 EOLR 一致（實際人數各一組）
  · F-015②／F-016            唯讀不得出現任何可改入口

★紀律（工單「全程紀律」段）：
  headed 瀏覽器真點真打；禁 `fill()`、禁 `evaluate()` 改 DOM、禁直接設 value、
  禁呼叫 `POST /api/…` 造狀態。`evaluate()` **只用來讀**。
★不碰 129、不碰 5000、不改 schema。隔離庫 + 5102 埠。

用法：
    python sim_a4_rowops.py              # 正向（headed）
    python sim_a4_rowops.py --headless   # CI 用
    SIM_A4_REDPROOF=<標籤> python …      # 紅向：故意弄壞一處，斷言必須轉紅
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PORT = int(os.environ.get('SIM_A4_PORT', '5102'))
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'sim_a4_%d.db' % PORT)
PW = 'sim2026'
# ★分區名依 BT-18 改成 Excel 的名字(C-310;database.py ZONE_ALIAS 舊名「主流」→「針車主流」)。
ZONE = '針車主流'             # 針車段的手填分區（欄少、好逐格對）
CANON = 0                     # ★C-511:工序本體只存一列,eolr = CANON_EOLR(0)
SEG = 'stitching'
OUT = os.environ.get('SIM_A4_OUT') or os.path.join(
    r'D:\smartpn-datacenter', 'SIM_A4_%s.md' % time.strftime('%Y%m%d'))
REDPROOF = os.environ.get('SIM_A4_REDPROOF', '')

ROWS = []      # (項, 判定, 實得, 判別, 證據)
FAILS = 0


def rec(item, verdict, actual='', blame='', evidence=''):
    global FAILS
    ROWS.append((item, verdict, actual, blame, evidence))
    if verdict == '不過':
        FAILS += 1
    print('  [%s] %-10s %s' % (verdict, item, actual[:160]))
    if blame:
        print('              判別：%s' % blame)
    return verdict


def wait_health(t=60):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(BASE + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


# ── 種子：隔離庫 + 母本的 100-1（鞋名 100）+ 三個 ART + 分派給編輯者 ────────────
#   ★這一段是**佈景**，不是被測功能；A4 的每一個動作都在瀏覽器上真點。
SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
db.create_user('sadm', 'S管理', 'admin', %(pw)r)
db.create_user('smgr', 'S經理', 'manager', %(pw)r)
uid = db.create_user('sed', 'S編輯', 'data_entry', %(pw)r)
db.create_user('sview', 'S唯讀', 'read_only', %(pw)r)
m = db.create_model('100-1', '100', user='sadm')
mid = m.get('model_id') or m.get('id')
for a in ('100-1-1', '100-1-2', '100-1-3'):
    db.add_art_to_model(mid, a, user='sadm')
if not isinstance(uid, int):
    uid = sqlite3.connect(%(db)r).execute(
        "SELECT id FROM sys_users WHERE username='sed'").fetchone()[0]
db.assign_model_to_user(mid, uid, user='sadm')
print('SEEDOK', mid)
''' % {'fb': FB, 'db': DB, 'pw': PW}


def seed():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(DB + s)
        except OSError:
            pass
    r = subprocess.run([sys.executable, '-c', SEED], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=300)
    out = (r.stdout or '') + (r.stderr or '')
    if 'SEEDOK' not in out:
        return None, out
    return int([l for l in out.splitlines() if l.startswith('SEEDOK')][0].split()[1]), out


# ── UI 原語（全部真點真打）─────────────────────────────────────────────────────
def login(pg, user):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.locator('#username').click()
    pg.keyboard.type(user, delay=12)
    pg.locator('#password').click()
    pg.keyboard.type(PW, delay=12)
    pg.locator('#btnLogin').click()
    # ★E1 修:等登入後的轉頁真的發生(離開 /login)再往下走 —— 只睡 1 秒時,轉頁會在
    #   下一個 goto 途中才到,goto 被中止(net::ERR_ABORTED,本輪實得一次)。
    pg.wait_for_url(lambda u: '/login' not in u, timeout=15000)
    pg.wait_for_load_state('networkidle')


def open_edit(pg, mid, eolr=60):
    pg.goto('%s/ie-edit?model_id=%d&eolr=%d&segment=%s' % (BASE, mid, eolr, SEG),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone="%s"]' % ZONE, timeout=15000)
    pg.wait_for_timeout(400)


def type_cell(pg, loc, text):
    """click → Ctrl+A → type → Tab。**不用 fill()、不設 value**。"""
    loc.click()
    pg.keyboard.press('Control+A')
    pg.keyboard.type(str(text), delay=15)
    pg.keyboard.press('Tab')
    pg.wait_for_timeout(150)


def seqs(pg):
    """畫面上該分區每一列的序號欄文字（**只讀**）。常駐空白新增列也在內。"""
    return pg.evaluate("""(z) => {
      const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone===z);
      if(!t) return null;
      return [...t.querySelectorAll('tbody tr')].map(tr =>
        (tr.querySelector('td.frz-1')||{}).firstChild ?
          tr.querySelector('td.frz-1').firstChild.textContent.trim() : '');
    }""", ZONE)


def names(pg):
    """該分區每一列的**工序名稱**輸入值（只讀）。空白列回 ''。"""
    return pg.evaluate("""(z) => {
      const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone===z);
      if(!t) return null;
      return [...t.querySelectorAll('tbody tr')].map(tr => {
        const i=tr.querySelector(':is(input,select).pn'); return i? i.value.trim() : '';
      });
    }""", ZONE)


def name_input(pg, row_i):
    return pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(row_i) \
             .locator(':is(input,select).pn')


def hdr2_count(pg):
    return pg.locator('table.zt[data-zone="%s"] thead tr.hdr2 th' % ZONE).count()


def db_rows(eolr=CANON):
    """直接查隔離庫：(seq, process_name) 逐列。★只讀，不寫。
    ★C-511 之後源頭列只在 eolr=CANON(0);查 60/120 會是空的 —— A4-6/A4-8 拿它證「沒有第二份」。"""
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        return [(r[0], r[1] or '') for r in c.execute(
            'SELECT seq, process_name FROM model_ie_process '
            'WHERE segment=? AND zone=? AND eolr=? ORDER BY seq', (SEG, ZONE, eolr))]
    finally:
        c.close()


def add_row(pg, text):
    """用**常駐空白新增列**加一道（F-015 一功能一入口），打字後按儲存。"""
    n = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).count()
    type_cell(pg, name_input(pg, n - 1), text)
    pg.locator('#btn-save').click()
    pg.wait_for_timeout(1400)


def run(pg, mid):
    # ── ② 對照系統：先確認我們走的是新世代那一套（判「系統錯」前的必要動作）──
    url = pg.url
    rec('①界面', '過' if '/ie-edit' in url else '不過',
        '走的是 %s' % url, evidence='工單紀律：判系統錯前先確認走的是哪一套界面')

    # ── 佈景：主流分區打三道 A/B/C ────────────────────────────────────────────
    for t in ('SIM-A', 'SIM-B', 'SIM-C'):
        add_row(pg, t)
    got = db_rows()
    rec('②前提三道', '過' if [g[1] for g in got] == ['SIM-A', 'SIM-B', 'SIM-C'] else '不過',
        'DB(EOLR60) = %r' % (got,), blame='' if len(got) == 3 else '系統錯',
        evidence='斷言前先證 X 真的發生了（CLAUDE.md 坑②）')

    # ── A4-1 鈕存在（06 部七：新世代原本「沒有插入/刪除鈕」＝本項要補的東西）──
    n_ins = pg.locator('table.zt[data-zone="%s"] tbody button.btn-ins' % ZONE).count()
    n_del = pg.locator('table.zt[data-zone="%s"] tbody button.btn-del' % ZONE).count()
    rec('A4-1 鈕存在', '過' if (n_ins == 3 and n_del == 3) else '不過',
        '插 %d 顆／× %d 顆（既有 3 道，常駐空白列不給鈕）' % (n_ins, n_del),
        blame='' if n_ins == 3 else '系統錯',
        evidence='03 部 A4：`btn-ins`「插」、`btn-del`「×」')

    txt_ins = pg.locator('table.zt[data-zone="%s"] tbody button.btn-ins' % ZONE).first.inner_text()
    txt_del = pg.locator('table.zt[data-zone="%s"] tbody button.btn-del' % ZONE).first.inner_text()
    rec('A4-2 鈕面字', '過' if (txt_ins == '插' and txt_del == '×') else '不過',
        '實得「%s」「%s」（規格書要「插」「×」）' % (txt_ins, txt_del),
        blame='' if txt_ins == '插' else '系統錯',
        evidence='06 部六：`btn-ins 插` / `btn-del ×`')

    # ── A4-3 欄數契約不得被這兩顆鈕改變（鈕住在序號欄裡）────────────────────
    #   ★不寫死「應該是幾欄」（F-158：寫死的欄數在補欄那天就過期，而過期是安靜的）——
    #     斷言的是**契約本身**：th 數 == 1(序號) + 該分區欄數 + 每組 post 三欄。
    #     鈕住在序號欄裡 ⇒ 這個等式一格都不會動；另開一欄就會當場 +1。
    n_th = hdr2_count(pg)
    want = pg.evaluate("""(z) => { const x=(SHEET.zones||[]).find(v=>v.zone===z);
      return x? 1 + (x.cols||[]).length + 3*((x.post_fields||[]).length) : -1; }""", ZONE)
    rec('A4-3 欄數契約', '過' if (n_th == want and want > 0) else '不過',
        'hdr2 th = %d，契約值 1+欄數+3×post = %d' % (n_th, want),
        blame='' if n_th == want else '系統錯',
        evidence='test_c007b/test_f047/test_f051 都以 `thead tr.hdr2 th` 數為欄數判準')

    # ── A4-4 「插」在**下方**插入 ────────────────────────────────────────────
    pg.locator('table.zt[data-zone="%s"] tbody button.btn-ins' % ZONE).first.click()
    pg.wait_for_timeout(1600)
    got = db_rows()
    ok = [g[1] for g in got] == ['SIM-A', '', 'SIM-B', 'SIM-C']
    rec('A4-4 插在下方', '過' if ok else '不過',
        '在第 1 道按「插」→ DB = %r' % (got,),
        blame='' if ok else '系統錯',
        evidence='03 部 A4「★插入在下方」；空白道，不複製上一道的值')

    # ── A4-5 序號重排（插入後 1..4 連號、無跳號）──────────────────────────────
    s = [x for x in (seqs(pg) or []) if x]
    ok = s == ['1', '2', '3', '4', '5']          # 4 道 + 常駐空白新增列
    rec('A4-5 插後重排', '過' if ok else '不過',
        '畫面序號 = %r（4 道 + 常駐空白列）' % (s,),
        blame='' if ok else '系統錯', evidence='03 部 A4「序號重排」')

    # ── A4-6 F-059：兩個 EOLR 一起位移 ───────────────────────────────────────
    #   ★C-511(EOLR 兩版同源,commit 4ae4068):工序本體一列、eolr=CANON_EOLR ⇒
    #     判準改成「本尊連號 1..4,且 60/120 底下沒有第二份工序列」。
    a, b, c = db_rows(), db_rows(60), db_rows(120)
    ok = [x[0] for x in a] == [1, 2, 3, 4] and b == [] and c == []
    rec('A4-6 兩版同步', '過' if ok else '不過',
        '本尊 seq=%r ／ EOLR60 另存=%r ／ EOLR120 另存=%r' % ([x[0] for x in a], b, c),
        blame='' if ok else '系統錯',
        evidence='F-059：只位移一版 ⇒ 切 EOLR 才看得出來的安靜分岔')

    # ── A4-7 「×」刪該道 + 序號重排（刪中間那道，後面遞補）────────────────────
    #   ★C-616 / C-1453(工單 20261013 第一項,Jim 2026-10-13):刪道【不跳對話框】、按「×」直接作業
    #     (ie_model_edit.html deleteRowAt 註解)⇒ 不再等 #atlas-dlg。
    pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(2) \
      .locator('button.btn-del').click()
    pg.wait_for_timeout(1600)
    got = db_rows()
    ok = got == [(1, 'SIM-A'), (2, ''), (3, 'SIM-C')]
    rec('A4-7 刪+重排', '過' if ok else '不過',
        '刪第 3 道(SIM-B) → DB = %r（要 1,2,3 連號，不得留 1,2,4）' % (got,),
        blame='' if ok else '系統錯', evidence='03 部 A4「序號重排」')

    #   ★比的是**兩版逐格相同**，不是「120 剛好等於 [1,2,3]」——
    #     紅向 M2（只位移本版）實得：120 因為沒被插入過而恰好也是 [1,2,3]，
    #     寫死的那個字面值於是**綠得毫無理由**。斷言要吃兩邊的關係，不是一邊的快照。
    a2, b2, c2 = db_rows(), db_rows(60), db_rows(120)
    ok2 = [x[0] for x in a2] == [1, 2, 3] and b2 == [] and c2 == []
    rec('A4-8 刪兩版同步', '過' if ok2 else '不過',
        '本尊=%r ／ EOLR60 另存=%r ／ EOLR120 另存=%r' % (a2, b2, c2),
        blame='' if ok2 else '系統錯', evidence='F-059：源頭欄兩版逐格相同')

    # ── A4-9 取消刪除 ＝ 一格都不動 ──────────────────────────────────────────
    #   ★作廢(合約改了,不是測試放寬):C-616 / C-1453 刪道不跳對話框 ⇒ 沒有「取消」可按。
    #     記為「作廢」(既不是過也不是不過),不刪這一條,讓報表看得到它為什麼不再測。
    rec('A4-9 取消不留痕', '作廢',
        '刪道已無確認框(C-616/C-1453),無「取消」可按',
        evidence='ie_model_edit.html deleteRowAt 註解:工單 20261013 第一項「直接作業」')

    # ── A4-10 未存的輸入不得被插入沖掉 ───────────────────────────────────────
    type_cell(pg, name_input(pg, 2), 'SIM-C2')
    pg.locator('table.zt[data-zone="%s"] tbody button.btn-ins' % ZONE).first.click()
    pg.wait_for_timeout(2200)
    got = db_rows()
    kept = any(g[1] == 'SIM-C2' for g in got)
    rec('A4-10 不吞未存值', '過' if kept else '不過',
        '改了第 3 道再按「插」→ DB = %r' % (got,),
        blame='' if kept else '系統錯',
        evidence='插／刪都會 load() 重繪，重繪會沖掉未存輸入 ⇒ 先存再動結構')

    # ── A4-11 常駐空白新增列不給鈕（按得下去卻做不到事 ＝ 比沒有鈕更糟）──────
    last = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).count() - 1
    n = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(last) \
          .locator('button.btn-ins, button.btn-del').count()
    rec('A4-11 空白列無鈕', '過' if n == 0 else '不過',
        '常駐空白新增列上的插/×鈕 = %d 顆' % n,
        blame='' if n == 0 else '系統錯', evidence='該列在庫裡不存在')
    return pg


def run_readonly(pg, mid):
    """F-015②／F-016：唯讀帳號**不得出現任何可改入口**。

    ★C-640(commit 849b54c,app.py api_model_ie_sheet):唯讀帳號【只看得到鎖定版】,
      沒有鎖定版時整頁 403「這個型體還沒有鎖定版」⇒ 表格根本不出來,本項就量不到。
      ∴ 佈景:先由 manager 把這個 Model 鎖起來(直接呼叫 db.lock_model,同 SEED 的佈景,
      不是被測功能),唯讀帳號再進來看鎖定版上有沒有插/×入口。
    """
    _lk = subprocess.run([sys.executable, '-c',
        'import os,sys;sys.path.insert(0,%r);os.environ["ATLAS_DB"]=%r;import database as db;'
        'print("LOCK",db.lock_model(%d,user="smgr",eolr=60))' % (FB, DB, mid)],
        cwd=FB, capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    if "'ok': True" not in (_lk.stdout or ''):
        raise RuntimeError('佈景鎖定失敗:%s' % ((_lk.stdout or '') + (_lk.stderr or ''))[-300:])
    login(pg, 'sview')
    open_edit(pg, mid)
    vis = pg.locator('table.zt[data-zone="%s"] tbody button.btn-ins:visible' % ZONE).count() \
        + pg.locator('table.zt[data-zone="%s"] tbody button.btn-del:visible' % ZONE).count()
    # ★先證 X 真的發生(坑②):唯讀帳號真的看到了那幾道(表格在、列在),「0 顆」才有意義;
    #   表格沒出來時也是 0 顆,那種 0 是空的。
    n_tr = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).count()
    ok = vis == 0 and n_tr >= 3
    rec('A4-12 唯讀無入口', '過' if ok else '不過',
        '唯讀帳號看得到的插/×鈕 = %d 顆(該分區列數 %d)' % (vis, n_tr),
        blame='' if ok else '系統錯', evidence='F-015②／F-016')


def api_probe(mid):
    """端點層：manager 直呼插道端點必須被擋（J-11：manager 不得改 IE 工序數字）。
    ★這不是「造狀態」，這**就是**該項的判準（同 UAT U23 的例外）。"""
    import http.cookiejar
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(
        BASE + '/api/login', data=json.dumps({'username': 'smgr', 'password': PW}).encode(),
        headers={'Content-Type': 'application/json'}))
    req = urllib.request.Request(
        BASE + '/api/model/%d/ie_row' % mid, method='POST',
        data=json.dumps({'eolr': 60, 'segment': SEG, 'zone': ZONE, 'after_seq': 1}).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with op.open(req) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    rec('A4-13 manager擋', '過' if code == 403 else '不過',
        'manager POST ie_row → HTTP %s（要 403）' % code,
        blame='' if code == 403 else '系統錯',
        evidence='04 部閘 3／J-11：manager ❌；新開寫入口不得放寬權限')


def write_report(mid):
    n_ok = sum(1 for r in ROWS if r[1] == '過')
    lines = [
        '# SIM · A4 增刪道（新世代 `/ie-edit`）· %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
        '',
        '**過 %d ／ 不過 %d ／ 待判 %d**　環境 %s（隔離庫 `%s`，headed 真點真打）'
        % (n_ok, FAILS, sum(1 for r in ROWS if r[1] == '待判'), BASE, DB),
        '',
        '## ① 對照規格書（逐條抄出處）',
        '',
        '| 出處 | 原文 |',
        '|---|---|',
        '| `03_功能需求FRS.md:17` A4 | 「`btn-ins`「插」在**下方**插入;`btn-del`「×」刪該道;序號重排」 |',
        '| `03_功能需求FRS.md:128` | 兩世代覆蓋表：A4 舊世代 ✅「插」「×」／新世代 **🔴 無** |',
        '| `06_界面清單.md` 七 | UI-02b 新世代僅 5 顆鈕，「★**沒有插入/刪除鈕**」 |',
        '| `06_界面清單.md` 六 | 舊世代 `btn-ins 插 → insertRowAfter(pid)`「★在此列【下方】插入」 |',
        '| F-059 | 源頭欄兩個 EOLR 一致（只有實際人數各一組）|',
        '| F-015②／F-016 | 唯讀帳號不得出現任何可改入口 |',
        '| 04 部閘 3／J-11 | 送審與編輯：**manager ❌** |',
        '',
        '## ② 對照系統（補做前的實得）',
        '',
        '- `ie_model_edit.html` 補做前**沒有** `btn-ins`／`btn-del`，與 06 部七的記載相符。',
        '- 後端 `/api/model/<id>/ie_row` 補做前只有 **PUT（改一道）** 與 **DELETE（刪一道）**，',
        '  **沒有任何位移 seq 的路** → 「序號重排」在 Model 層結構上做不到。',
        '  ∴ 本項不是「只缺前端接線」：`POST /api/model/<id>/ie_row`（插入 + 兩版一起位移）',
        '  與 `delete_model_ie_row` 的刪後重排都是**本輪新增**。',
        '',
        '## ③④ 模擬操作與判定（headed 真點真打）',
        '',
        '| 項 | 判定 | 實得 | 判別 | 依據 |',
        '|---|---|---|---|---|',
    ]
    for it, v, ac, bl, ev in ROWS:
        lines.append('| %s | **%s** | %s | %s | %s |'
                     % (it, v, ac.replace('|', '\\|'), bl or '—', ev.replace('|', '\\|')))
    lines += ['', '## ⑤ 落檔', '', '- 本檔即落檔。model_id=%s，隔離庫 `%s`。' % (mid, DB),
              '- 紅向：`SIM_A4_REDPROOF=<標籤> python sim_a4_rowops.py --headless`。']
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n→ 落檔 %s' % OUT)


def main():
    mid, log = seed()
    print('=' * 96)
    print('SIM A4 增刪道 · %s · headed · 隔離庫 %s' % (BASE, DB))
    if REDPROOF:
        print('★紅向模式：%s' % REDPROOF)
    print('=' * 96)
    if mid is None:
        print('種子失敗：' + log[-800:])
        return 2
    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_health():
            print('server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        headless = '--headless' in sys.argv
        # ★★劇情跑到一半炸掉**也要落檔**：只有跑完才寫報表的話，紅向拿去比對的
        #   會是**上一輪**留下的檔（本輪 A5 紅向踩過，兩個突變各誤判一次）。
        #   炸掉時記一筆 `CRASH`，沒跑到的項在報表裡就是**缺席**，而缺席 ≠ 過。
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(headless=headless, slow_mo=0 if headless else 45)
                try:
                    ctx = br.new_context(viewport={'width': 1680, 'height': 1000})
                    pg = ctx.new_page()
                    login(pg, 'sed')
                    open_edit(pg, mid)
                    run(pg, mid)
                    ctx2 = br.new_context(viewport={'width': 1680, 'height': 1000})
                    run_readonly(ctx2.new_page(), mid)
                finally:
                    br.close()
            api_probe(mid)
        except Exception as ex:
            rec('CRASH', '不過', '劇情中斷：%s' % str(ex).splitlines()[0][:200],
                blame='系統錯', evidence='中斷之後的項目在本報表中缺席 ＝ 沒跑到')
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    write_report(mid)
    print('\n過 %d ／ 不過 %d' % (sum(1 for r in ROWS if r[1] == '過'), FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
