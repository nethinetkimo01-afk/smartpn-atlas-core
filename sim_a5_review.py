# -*- coding: utf-8 -*-
r"""SIM · A5 送審／撤回（新世代 `/ie-edit`）—— 照 ORDERS_20260813_1000 的五步跑。

規格出處（逐條抄，見 `D:\smartpn-datacenter`）：
  · `05_狀態機與流程.md` 二節 #6　草稿 →**送審**→ 待審　data_entry / admin
        端點 `/api/ie/review/submit`／`/api/model/<id>/review/submit`，`_require_editor`
        ★**manager ❌**
  · `05_狀態機與流程.md` 二節 #7　待審 →**撤回送審**→ 草稿　data_entry
        端點 `/api/ie/review/withdraw`，`_require_editor`
  · `05_狀態機與流程.md` 二節 #13　待審 → 任何修改：**四角色皆 ❌**（待審版凍結）
  · `04_角色與權限.md` 二節 閘 3 `_require_editor`：admin ✅／**manager ❌**／
        data_entry ✅／read_only ❌
  · `04_角色與權限.md` 三節 鐵律①：❌ ＝ **畫面上看不到那個入口**，不是「點了被擋」
        ∴ 每一格 ❌ 兩層驗：①畫面入口數 = 0　②直呼 API 被擋（403/405；動鎖定版 409）
  · `03_功能需求FRS.md` C1　送審／撤回：**pending 時兩鈕互換**；`_require_editor`
  · 劇本 7-2　送審前必填檢查，擋下時**指名到格**

★紀律：headed 真點真打；禁 `fill()`／禁 `evaluate()` 改 DOM／禁直接設 value／
  禁呼叫 `POST /api/…` 造狀態。`evaluate()` 只用來讀。
★唯一例外＝**閘的兩層驗**本身（04 部三節逐字要求「直呼 API 被擋」），同 UAT U23。
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PORT = int(os.environ.get('SIM_A5_PORT', '5104'))
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'sim_a5_%d.db' % PORT)
PW = 'sim2026'
ZONE = '針車主流'   # ★BT-18 / C-310 分區名照 Excel(database.py ZONE_ALIAS 舊名「主流」)
SEG = 'stitching'
OUT = os.environ.get('SIM_A5_OUT') or os.path.join(
    r'D:\smartpn-datacenter', 'SIM_A5_%s.md' % time.strftime('%Y%m%d'))

ROWS = []
FAILS = 0


def rec(item, verdict, actual='', blame='', evidence=''):
    global FAILS
    ROWS.append((item, verdict, actual, blame, evidence))
    if verdict == '不過':
        FAILS += 1
    print('  [%s] %-12s %s' % (verdict, item, actual[:150]))
    if blame:
        print('                判別：%s' % blame)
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


SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
db.create_user('sadm', 'S管理', 'admin', %(pw)r)
db.create_user('smgr', 'S經理', 'manager', %(pw)r)
db.create_user('sed', 'S編輯', 'data_entry', %(pw)r)
db.create_user('sview', 'S唯讀', 'read_only', %(pw)r)
m = db.create_model('100-1', '100', user='sadm')
mid = m.get('model_id') or m.get('id')
for a in ('100-1-1', '100-1-2', '100-1-3'):
    db.add_art_to_model(mid, a, user='sadm')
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


def login(pg, user):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.locator('#username').click()
    pg.keyboard.type(user, delay=12)
    pg.locator('#password').click()
    pg.keyboard.type(PW, delay=12)
    pg.locator('#btnLogin').click()
    # ★E1 修:等轉頁真的離開 /login 再往下;只睡 1 秒時下一個 goto 會被中止(ERR_ABORTED 實得)
    pg.wait_for_url(lambda u: '/login' not in u, timeout=15000)
    pg.wait_for_load_state('networkidle')


def open_edit(pg, mid, eolr=60):
    pg.goto('%s/ie-edit?model_id=%d&eolr=%d&segment=%s' % (BASE, mid, eolr, SEG),
            wait_until='networkidle')
    pg.wait_for_timeout(700)


def type_cell(pg, loc, text):
    loc.click()
    pg.keyboard.press('Control+A')
    pg.keyboard.type(str(text), delay=15)
    pg.keyboard.press('Tab')
    pg.wait_for_timeout(150)


def name_input(pg, row_i):
    return pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(row_i) \
             .locator(':is(input,select).pn')


def add_row(pg, text, nt=None, ac=None):
    n = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).count()
    tr = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(n - 1)
    type_cell(pg, tr.locator(':is(input,select).pn'), text)
    if nt is not None:
        type_cell(pg, tr.locator(':is(input,select).nt'), nt)
    if ac is not None:
        type_cell(pg, tr.locator(':is(input,select).ac'), ac)
    pg.locator('#btn-save').click()
    pg.wait_for_timeout(1400)


def dlg_ok(pg):
    pg.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
    pg.locator('#atlas-dlg-ok').click()
    pg.wait_for_timeout(1800)


def review_status():
    """直接查隔離庫的 `ie_review`（只讀）：每個 header 的最新狀態。"""
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        return [(r[0], r[1]) for r in c.execute(
            'SELECT header_id, status FROM ie_review WHERE id IN '
            '(SELECT MAX(id) FROM ie_review GROUP BY header_id) ORDER BY header_id')]
    finally:
        c.close()


def cell_value(pg, row_i, cls='nt'):
    return pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(row_i) \
             .locator('input.' + cls).input_value()


def api_as(user, method, path, body=None):
    """指定角色直呼 API，回 (HTTP 狀態, body dict)。★04 部三節「兩層驗」的第二層。"""
    import http.cookiejar
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(
        BASE + '/api/login',
        data=json.dumps({'username': user, 'password': PW}).encode(),
        headers={'Content-Type': 'application/json'}))
    req = urllib.request.Request(
        BASE + path, method=method,
        data=json.dumps(body or {}).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with op.open(req) as r:
            return r.status, json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode('utf-8') or '{}')
        except Exception:
            return e.code, {}


def btn_visible(pg, bid):
    return pg.locator('#' + bid).is_visible()


def run(pg, mid):
    rec('①界面', '過' if '/ie-edit' in pg.url else '不過', '走的是 %s' % pg.url,
        evidence='判系統錯前先確認走的是哪一套界面')

    # 佈景：兩道，帶正常時間與實際人數（送審前必填檢查要過得去，7-2）
    add_row(pg, 'SIM-A', nt=12.5, ac=1)
    add_row(pg, 'SIM-B', nt=10, ac=1)
    rec('②前提兩道', '過' if len(review_status()) == 0 else '不過',
        '打完兩道，`ie_review` 目前 %r（應為空 ＝ 草稿）' % (review_status(),),
        evidence='斷言前先證 X 真的發生了')

    # ── A5-1 草稿：只出現「送審」，不出現「取消審核」（03 部 C1 兩鈕互換）──────
    s, w = btn_visible(pg, 'btn-submit-review'), btn_visible(pg, 'btn-withdraw-review')
    rec('A5-1 草稿兩鈕', '過' if (s and not w) else '不過',
        '送審可見=%s／取消審核可見=%s（草稿要 True/False）' % (s, w),
        blame='' if (s and not w) else '系統錯', evidence='03 部 C1「pending 時兩鈕互換」')

    # ── A5-2 送審 → 待審 ────────────────────────────────────────────────────
    pg.locator('#btn-submit-review').click()
    dlg_ok(pg)
    st = review_status()
    ok = bool(st) and all(x[1] == 'pending' for x in st)
    rec('A5-2 送審', '過' if ok else '不過',
        '按「送審」後 `ie_review` = %r（要每個 header 都 pending）' % (st,),
        blame='' if ok else '系統錯', evidence='05 部 #6 草稿 →送審→ 待審')

    # ── A5-3 pending 兩鈕互換 ───────────────────────────────────────────────
    s, w = btn_visible(pg, 'btn-submit-review'), btn_visible(pg, 'btn-withdraw-review')
    rec('A5-3 待審兩鈕', '過' if (not s and w) else '不過',
        '送審可見=%s／取消審核可見=%s（待審要 False/True）' % (s, w),
        blame='' if (not s and w) else '系統錯', evidence='03 部 C1')

    # ── A5-4 待審版凍結：畫面上改不了（05 部 #13 四角色皆不可改）──────────────
    dis = pg.evaluate("""() => {
      const a=[...document.querySelectorAll('#grid input')];
      return {n:a.length, enabled:a.filter(i=>!i.disabled).length};
    }""")
    save_vis = btn_visible(pg, 'btn-save')
    pend_vis = pg.locator('#pendingbar').is_visible()
    ok = dis['enabled'] == 0 and not save_vis and pend_vis
    rec('A5-4 待審凍結畫面', '過' if ok else '不過',
        '可鍵入格 %d/%d、儲存鈕可見=%s、待審橫幅可見=%s'
        % (dis['enabled'], dis['n'], save_vis, pend_vis),
        blame='' if ok else '系統錯',
        evidence='05 部 #13；橫幅要**進頁就看得到為什麼改不了**')

    # ── A5-5 待審版凍結：直呼 API 也要擋（鐵律②／#13）四角色逐一驗 ─────────────
    codes = {}
    for u in ('sadm', 'smgr', 'sed', 'sview'):
        c, j = api_as(u, 'POST', '/api/model/%d/ie_rows' % mid,
                      {'eolr': 60, 'segment': SEG,
                       'rows': [{'zone': ZONE, 'seq': 1, 'normal_time': 999}]})
        codes[u] = c
    ok = all(c in (403, 409) for c in codes.values())
    rec('A5-5 待審凍結API', '過' if ok else '不過',
        '四角色直呼整批存檔 → %r（都要被擋：editor/admin 409、manager/viewer 403）'
        % (codes,), blame='' if ok else '系統錯',
        evidence='04 部三節鐵律②：繞過前端直打 API 也要擋')

    # ── A5-6 待審期間值一格都沒動 ────────────────────────────────────────────
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        vals = [r[0] for r in c.execute(
            'SELECT normal_time FROM model_ie_process WHERE segment=? AND zone=? '
            'AND eolr=0 ORDER BY seq', (SEG, ZONE))]
    finally:
        c.close()
    ok = 999.0 not in vals
    rec('A5-6 值沒被改', '過' if ok else '不過',
        '待審期間四角色打完之後 normal_time = %r（999 不得出現）' % (vals,),
        blame='' if ok else '系統錯', evidence='擋下要**真的沒寫進去**，不是只回錯誤碼')

    # ── A5-7 manager ❌：畫面上看不到送審／撤回入口（鐵律①）───────────────────
    return codes


def run_role_ui(br, mid, user, tag):
    ctx = br.new_context(viewport={'width': 1680, 'height': 1000})
    pg = ctx.new_page()
    login(pg, user)
    open_edit(pg, mid)
    n = pg.locator('#btn-submit-review:visible, #btn-withdraw-review:visible').count()
    rec('A5-7 %s 無入口' % tag, '過' if n == 0 else '不過',
        '%s 看得到的送審/撤回鈕 = %d 顆' % (tag, n),
        blame='' if n == 0 else '系統錯',
        evidence='04 部三節鐵律①：❌ ＝ 畫面上看不到入口')
    ctx.close()


def run_withdraw(pg, mid):
    # ── A5-8 撤回 → 回草稿 ──────────────────────────────────────────────────
    pg.locator('#btn-withdraw-review').click()
    dlg_ok(pg)
    st = review_status()
    ok = bool(st) and all(x[1] == 'withdrawn' for x in st)
    rec('A5-8 撤回', '過' if ok else '不過',
        '按「取消審核」後 `ie_review` = %r（要每個 header 都 withdrawn）' % (st,),
        blame='' if ok else '系統錯', evidence='05 部 #7 待審 →撤回→ 草稿')

    s, w = btn_visible(pg, 'btn-submit-review'), btn_visible(pg, 'btn-withdraw-review')
    rec('A5-9 撤回後兩鈕', '過' if (s and not w) else '不過',
        '送審可見=%s／取消審核可見=%s（回草稿要 True/False）' % (s, w),
        blame='' if (s and not w) else '系統錯', evidence='03 部 C1')

    # ── A5-10 撤回後**真的又能改了**（凍結解除，不是只有鈕變回來）──────────────
    dis = pg.evaluate("""() => {
      const a=[...document.querySelectorAll('#grid input')];
      return {n:a.length, enabled:a.filter(i=>!i.disabled).length};
    }""")
    type_cell(pg, name_input(pg, 0), 'SIM-A2')
    # ★E1 修:儲存鈕看不到時不硬點(硬點會等 30 秒逾時、整條劇情中斷,A5-10 就沒有觀測值)——
    #   「撤回後儲存鈕不見」本身就是本項要抓的缺陷,記進觀測值、照常判。
    save_vis = btn_visible(pg, 'btn-save')
    if save_vis:
        pg.locator('#btn-save').click()
        pg.wait_for_timeout(1500)
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        got = [r[0] for r in c.execute(
            'SELECT process_name FROM model_ie_process WHERE segment=? AND zone=? '
            'AND eolr=0 ORDER BY seq', (SEG, ZONE))]
    finally:
        c.close()
    ok = dis['enabled'] > 0 and save_vis and 'SIM-A2' in got
    rec('A5-10 撤回後可改', '過' if ok else '不過',
        '可鍵入格 %d/%d；儲存鈕可見=%s；改第 1 道存檔後 DB = %r' % (dis['enabled'], dis['n'], save_vis, got),
        blame='' if ok else '系統錯', evidence='05 部 #7 撤回後回草稿')


def api_gates(mid):
    """04 部閘 3 的第二層：直呼送審／撤回端點，逐角色驗。"""
    # ★合約改了(不是放寬):C-1034 / 規格 10_SPEC 8-4-16、8-4-12【二】(DC 1_規格/M1_IE/10_SPEC.md:5939-5943)
    #   「存檔 / 另存 / 送審」那一欄 admin = 不可 ⇒ admin 直呼送審要 403(原判準 admin 200 已過期)。
    want = {'sadm': 403, 'smgr': 403, 'sed': 200, 'sview': 403}
    got = {}
    for u in ('smgr', 'sview'):            # 這兩個要被擋（先打，免得改到狀態）
        got[u] = api_as(u, 'POST', '/api/model/%d/review/submit' % mid)[0]
    got['sed'] = api_as('sed', 'POST', '/api/model/%d/review/submit' % mid)[0]
    api_as('sed', 'POST', '/api/model/%d/review/withdraw' % mid)
    got['sadm'] = api_as('sadm', 'POST', '/api/model/%d/review/submit' % mid)[0]
    api_as('sadm', 'POST', '/api/model/%d/review/withdraw' % mid)
    ok = got == want
    rec('A5-11 閘3 送審', '過' if ok else '不過',
        '直呼送審端點 %r（要 %r）' % (got, want),
        blame='' if ok else '系統錯',
        evidence='10_SPEC 8-4-12【二】/8-4-16(C-1034)：admin ❌／**manager ❌**／data_entry ✅／read_only ❌')

    # 撤回同一道閘（送得出去卻撤不回來 ＝ 把人鎖在待審裡）
    api_as('sed', 'POST', '/api/model/%d/review/submit' % mid)
    g2 = {u: api_as(u, 'POST', '/api/model/%d/review/withdraw' % mid)[0]
          for u in ('smgr', 'sview')}
    g2['sed'] = api_as('sed', 'POST', '/api/model/%d/review/withdraw' % mid)[0]
    ok2 = g2 == {'smgr': 403, 'sview': 403, 'sed': 200}
    rec('A5-12 閘3 撤回', '過' if ok2 else '不過',
        '直呼撤回端點 %r（要 manager/viewer 403、editor 200）' % (g2,),
        blame='' if ok2 else '系統錯', evidence='05 部 #7 `_require_editor`')

    # 7-2：必填未填時送審要**指名到格**。
    #   ★合約改了(不是放寬):規格 10_SPEC 8-4-2(BT-28 · C-450,Jim Q1;DC 1_規格/M1_IE/10_SPEC.md:4605-4608)
    #     「送審按下去一定送得出去。系統只提示不阻止」⇒ 不再 400;但提示仍要【指名到格】
    #     (database.py submit_model_review 的 notice / missing)。判準:200 且 missing 非空且 notice 指名(含「」)。
    c, j = api_as('sed', 'POST', '/api/model/%d/ie_rows' % mid,
                  {'eolr': 60, 'segment': SEG,
                   'rows': [{'zone': ZONE, 'seq': 3, 'process_name': 'SIM-空'}]})
    c2, j2 = api_as('sed', 'POST', '/api/model/%d/review/submit' % mid)
    _nt = j2.get('notice') or j2.get('error') or ''
    named = bool(j2.get('missing')) and '「' in _nt
    rec('A5-13 必填指名', '過' if (c2 == 200 and named) else '不過',
        '缺格送審 → HTTP %s，缺格數=%s，提示=%s' % (c2, len(j2.get('missing') or []), _nt[:90]),
        blame='' if (c2 == 200 and named) else '系統錯',
        evidence='劇本 7-2 + 10_SPEC 8-4-2：提示不阻止，但**指名到格**，不是只說「有欄位未填」')


def write_report(mid):
    n_ok = sum(1 for r in ROWS if r[1] == '過')
    lines = [
        '# SIM · A5 送審／撤回（新世代 `/ie-edit`）· %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
        '',
        '**過 %d ／ 不過 %d ／ 待判 %d**　環境 %s（隔離庫 `%s`，headed 真點真打）'
        % (n_ok, FAILS, sum(1 for r in ROWS if r[1] == '待判'), BASE, DB),
        '',
        '## ① 對照規格書（逐條抄出處）',
        '',
        '| 出處 | 原文 |',
        '|---|---|',
        '| `05_狀態機與流程.md` 二節 #6 | 草稿 →**送審**→ 待審；data_entry / admin；'
        '`_require_editor` ★**manager ❌** |',
        '| `05_狀態機與流程.md` 二節 #7 | 待審 →**撤回送審**→ 草稿；data_entry；`_require_editor` |',
        '| `05_狀態機與流程.md` 二節 #13 | 待審 → 任何修改：**四角色皆 ❌**（待審版凍結）|',
        '| `04_角色與權限.md` 閘 3 | `_require_editor`：admin ✅／**manager ❌**／'
        'data_entry ✅／read_only ❌ |',
        '| `04_角色與權限.md` 三節 | ❌ ＝ **畫面上看不到入口**；每格 ❌ 兩層驗（畫面 0 個入口 ＋ 直呼被擋）|',
        '| `03_功能需求FRS.md` C1 | 送審/撤回：**pending 時兩鈕互換**；`_require_editor` |',
        '| 劇本 7-2 | 送審前必填檢查，擋下時**指名到格** |',
        '',
        '## ② 對照系統（補做前的實得）',
        '',
        '- `ie_model_edit.html` 補做前**沒有**送審／撤回鈕（06 部七逐字記載）。',
        '- 端點：`/api/ie/review/submit`（在）、`/api/ie/review/withdraw`（在，**header 層**）、',
        '  `/api/model/<id>/review/submit`（在，Model 層＋7-2 必填檢查）。',
        '  **缺 Model 層的撤回**與**缺狀態查詢** → 本輪補 `POST /api/model/<id>/review/withdraw`',
        '  與 `GET /api/model/<id>/review`。',
        '- ★**待審版凍結（#13）補做前完全沒有效力**：`pending` 只是 `ie_review` 的一列字，',
        '  寫入端（改一格／整批存／刪道／插道）四條路一條都沒看它 —— 送審後照樣改得動，',
        '  主管審的與員工看的不是同一張表。本輪補 `_model_pending_error`，',
        '  並與鎖定版合成同一個入口 `_model_frozen_error`（四條寫入路一次到齊）。',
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
              '- 紅向：`python sim_a5_redproof.py`。']
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n→ 落檔 %s' % OUT)


def main():
    mid, log = seed()
    print('=' * 96)
    print('SIM A5 送審／撤回 · %s · headed · 隔離庫 %s' % (BASE, DB))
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
        # ★★劇情跑到一半炸掉**也要落檔**（本輪紅向踩到的坑）：
        #   原本只有跑完才寫報表 → 突變讓劇情在中途卡死時，報表檔停在**上一輪**的內容，
        #   而紅向是拿報表比對的 ⇒ 它比到的是舊結果，於是「翻紅集合」看起來像別人的。
        #   ∴ 炸掉時記一筆 `CRASH` 並照樣落檔：**沒跑到的項在報表裡就是不存在**，
        #   而不存在 ≠ 過（紅向的 `got.get(k) != '過'` 會正確判它翻紅）。
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(headless=headless, slow_mo=0 if headless else 40)
                try:
                    ctx = br.new_context(viewport={'width': 1680, 'height': 1000})
                    pg = ctx.new_page()
                    login(pg, 'sed')
                    open_edit(pg, mid)
                    run(pg, mid)
                    run_role_ui(br, mid, 'smgr', 'manager')
                    run_role_ui(br, mid, 'sview', 'read_only')
                    pg.reload(wait_until='networkidle')
                    pg.wait_for_timeout(700)
                    run_withdraw(pg, mid)
                finally:
                    br.close()
            api_gates(mid)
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
