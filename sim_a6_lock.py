# -*- coding: utf-8 -*-
r"""SIM · A6 鎖定／解鎖（新世代 `/ie-edit`）—— 照 ORDERS_20260813_1000 的五步跑。

規格出處（逐條抄，見 `D:\smartpn-datacenter`）：
  · `05_狀態機與流程.md` 二節 #9 　待審 →**通過 → 設為鎖定版**→ 已通過；**manager**
  · `05_狀態機與流程.md` 二節 #11　已通過 →**解鎖**→ 草稿；**manager**
  · `05_狀態機與流程.md` 二節 #12　已通過 → 任何修改：★**畫面擋 ＋ 直呼 API 回 409**
  · `05_狀態機與流程.md` **五節「鎖定版的行為」**：畫面上改 → 擋並說明；直呼 API → **409**
  · `04_角色與權限.md` 二節 閘 2 `_require_manager`：admin ✅／manager ✅／
        data_entry ❌／read_only ❌
  · `04_角色與權限.md` 三節 鐵律①❌＝**畫面上看不到入口**；②鎖定版繞過前端也要擋 409
  · **C-019（Jim 2026-08-12）：鎖定 ＝ 停止收新版** → 鎖定期間**送審要擋**
  · `06_界面清單.md` 六　舊世代對照：`btn-approve-stage` 🔒 設為鎖定版／
        `btn-unlock-stage` 🔓 解鎖

★工單寫「05 部七節」，而 05 部只有一~六節（已記 `_ASK.md`）。本檔照**五節**驗。
★紀律：headed 真點真打；`evaluate()` 只用來讀。閘的第二層（直呼 API）是判準本身。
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
PORT = int(os.environ.get('SIM_A6_PORT', '5106'))
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'sim_a6_%d.db' % PORT)
PW = 'sim2026'
ZONE = '針車主流'   # ★BT-18 / C-310 分區名照 Excel(database.py ZONE_ALIAS 舊名「主流」)
SEG = 'stitching'
OUT = os.environ.get('SIM_A6_OUT') or os.path.join(
    r'D:\smartpn-datacenter', 'SIM_A6_%s.md' % time.strftime('%Y%m%d'))

ROWS = []
FAILS = 0


def rec(item, verdict, actual='', blame='', evidence=''):
    global FAILS
    ROWS.append((item, verdict, actual, blame, evidence))
    if verdict == '不過':
        FAILS += 1
    print('  [%s] %-14s %s' % (verdict, item, actual[:145]))
    if blame:
        print('                  判別：%s' % blame)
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


def add_row(pg, text, nt, ac):
    n = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).count()
    tr = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(n - 1)
    type_cell(pg, tr.locator(':is(input,select).pn'), text)
    type_cell(pg, tr.locator(':is(input,select).nt'), nt)
    type_cell(pg, tr.locator(':is(input,select).ac'), ac)
    pg.locator('#btn-save').click()
    pg.wait_for_timeout(1400)


def dlg_ok(pg):
    pg.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
    pg.locator('#atlas-dlg-ok').click()
    pg.wait_for_timeout(1900)


def is_locked():
    """直接查隔離庫：這個 Model 底下有沒有 `ie_stage.is_approved=1`（只讀）。"""
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        return c.execute('SELECT COUNT(*) FROM ie_stage '
                         'WHERE COALESCE(is_approved,0)=1').fetchone()[0]
    finally:
        c.close()


def cell_fingerprint():
    """鎖定期間逐格指紋（只讀）——「擋住了」要證明**值一個位元都沒動**。"""
    import hashlib
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        blob = '|'.join('%s:%s:%s:%s' % r for r in c.execute(
            'SELECT eolr, seq, COALESCE(process_name,\'\'), COALESCE(normal_time,\'\') '
            'FROM model_ie_process WHERE segment=? AND zone=? ORDER BY eolr, seq',
            (SEG, ZONE)))
    finally:
        c.close()
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


def api_as(user, method, path, body=None):
    import http.cookiejar
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(
        BASE + '/api/login',
        data=json.dumps({'username': user, 'password': PW}).encode(),
        headers={'Content-Type': 'application/json'}))
    req = urllib.request.Request(
        BASE + path, method=method, data=json.dumps(body or {}).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with op.open(req) as r:
            return r.status, json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode('utf-8') or '{}')
        except Exception:
            return e.code, {}


def lock_btns(pg):
    return (pg.locator('#btn-approve-stage').is_visible(),
            pg.locator('#btn-unlock-stage').is_visible())


def run_editor_setup(pg, mid):
    rec('①界面', '過' if '/ie-edit' in pg.url else '不過', '走的是 %s' % pg.url,
        evidence='判系統錯前先確認走的是哪一套界面')
    add_row(pg, 'SIM-A', 12.5, 1)
    add_row(pg, 'SIM-B', 10, 1)
    rec('②前提兩道', '過' if is_locked() == 0 else '不過',
        '打完兩道，鎖定版數 = %d（應為 0 ＝ 草稿）' % is_locked(),
        evidence='斷言前先證 X 真的發生了')
    # ★A6-1 editor 看不到鎖定入口（04 部閘 2：data_entry ❌ ＋ 鐵律①）
    s, u = lock_btns(pg)
    rec('A6-1 editor無入口', '過' if not (s or u) else '不過',
        'editor 看得到 鎖定=%s／解鎖=%s（都要 False）' % (s, u),
        blame='' if not (s or u) else '系統錯',
        evidence='04 部閘 2 data_entry ❌ ＋ 三節鐵律①')


VOID_51_1 = 'C-1293 / 規格 10_SPEC 51-1(DC 1_規格/M1_IE/10_SPEC.md:21943)「鎖定版只透過審核產生…不再有獨立的「設為鎖定版 / 解鎖」鈕(manager、admin 都拿掉)」'


def _db_call(expr):
    """佈景:直接呼叫 database 函式(同 SEED;不是被測功能)。回 stdout。"""
    r = subprocess.run([sys.executable, '-c',
        'import os,sys;sys.path.insert(0,%r);os.environ["ATLAS_DB"]=%r;import database as db;'
        'print("RES",%s)' % (FB, DB, expr)],
        cwd=FB, capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    return (r.stdout or '') + (r.stderr or '')


def run_manager(pg, mid):
    # ★★E1 修(2026-10-17):C-1293 / 規格 51-1 把【設為鎖定版 / 解鎖】兩顆鈕拿掉了(鎖定版只透過審核產生)。
    #   ∴ A6-2(manager 兩鈕)/ A6-12(解鎖後兩鈕)無鈕可量 → 記「作廢」(不刪條目);
    #   鎖定/解鎖本身改由佈景直接呼叫 db.lock_model / db.unlock_model(審核核准走的同一支,C-647),
    #   A6-3 / A6-11 變成「佈景真的發生了」的前提斷言,後面那些鎖定期間的擋法照原判準量。
    rec('A6-2 manager兩鈕', '作廢', '設為鎖定版/解鎖鈕已拿掉', evidence=VOID_51_1)

    fp0 = cell_fingerprint()
    out = _db_call('db.lock_model(%d, user="smgr", eolr=60)' % mid)
    n = is_locked()
    rec('A6-3 鎖定', '過' if n >= 1 else '不過',
        '佈景 db.lock_model → `ie_stage.is_approved=1` 共 %d 筆(%s)' % (n, out.strip()[-80:]),
        blame='' if n >= 1 else '系統錯', evidence='05 部 #9;51-1 鎖定走 approve_review → lock_model')

    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(800)
    nb = pg.locator('#btn-approve-stage, #btn-unlock-stage').count()
    lb = pg.locator('#lockbar').is_visible()
    rec('A6-4 鎖後兩鈕', '過' if (nb == 0 and lb) else '不過',
        '鎖定/解鎖鈕節點數=%d／鎖定橫幅=%s（要 0/True）' % (nb, lb),
        blame='' if (nb == 0 and lb) else '系統錯',
        evidence='51-1 兩顆鈕節點數 0;橫幅要**進頁就看得到**')
    return fp0


def run_locked_checks(br, mid, fp0):
    # ★A6-5 鎖定版：editor 畫面上一格都改不了 + 儲存鈕消失（05 部五節）
    ctx = br.new_context(viewport={'width': 1680, 'height': 1000})
    pg = ctx.new_page()
    login(pg, 'sed')
    open_edit(pg, mid)
    d = pg.evaluate("""() => {const a=[...document.querySelectorAll('#grid input')];
      return {n:a.length, enabled:a.filter(i=>!i.disabled).length};}""")
    sv = pg.locator('#btn-save').is_visible()
    sv_dis = pg.evaluate("() => { const b=document.getElementById('btn-save'); return !!b && b.disabled; }")
    lb = pg.locator('#lockbar').is_visible()
    ins = pg.locator('#grid .rowact:visible').count()
    # ★★合約改了(不是放寬):規格書修正單_20261005_鎖定 第 7a 條
    #   (DC 1_規格/M1_IE/歷史修正單/規格書修正單_20261005_鎖定.md:37)「editor 開鎖定版:所有欄位照常可以改,
    #   畫面不鎖;插入/刪除列…一顆都不藏…唯一的限制是「儲存」鈕失效(灰掉,按不下去)」+ 第 8 條橫幅。
    #   ⇒ 原判準(格全鎖、儲存鈕消失、插/×鈕 0 顆)已過期;改成量 7a 的形狀:
    #     鎖定橫幅在、儲存鈕在但 disabled、格可鍵入、插/×鈕照常顯示。真正擋寫入的在 A6-7(API 409)。
    ok = lb and sv and sv_dis and d['enabled'] > 0 and ins > 0
    rec('A6-5 鎖定畫面', '過' if ok else '不過',
        'editor：可鍵入格 %d/%d、儲存鈕可見=%s 灰掉=%s、鎖定橫幅=%s、插/×鈕 %d 顆'
        % (d['enabled'], d['n'], sv, sv_dis, lb, ins),
        blame='' if ok else '系統錯', evidence='修正單 20261005_鎖定 7a / 8')
    # ★A6-6 鎖定期間**送審入口也不給**（C-019 鎖定＝停止收新版）
    sb = pg.locator('#btn-submit-review').is_visible()
    rec('A6-6 鎖時無送審', '過' if not sb else '不過',
        'editor 在鎖定版上看得到送審鈕 = %s（要 False）' % sb,
        blame='' if not sb else '系統錯', evidence='C-019：鎖定 ＝ 停止收新版')
    ctx.close()

    # ★A6-7 直呼 API：四條寫入路 + 送審，鎖定版一律被擋（鐵律②／#12／C-019）
    codes = {
        '整批存檔': api_as('sed', 'POST', '/api/model/%d/ie_rows' % mid,
                        {'eolr': 60, 'segment': SEG,
                         'rows': [{'zone': ZONE, 'seq': 1, 'normal_time': 999}]})[0],
        '改一格': api_as('sed', 'PUT', '/api/model/%d/ie_row' % mid,
                      {'eolr': 60, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                       'normal_time': 999})[0],
        '插道': api_as('sed', 'POST', '/api/model/%d/ie_row' % mid,
                     {'eolr': 60, 'segment': SEG, 'zone': ZONE, 'after_seq': 1})[0],
        '刪道': api_as('sed', 'DELETE', '/api/model/%d/ie_row' % mid,
                     {'eolr': 60, 'segment': SEG, 'zone': ZONE, 'seq': 1})[0],
    }
    ok = all(c == 409 for c in codes.values())
    rec('A6-7 鎖定API409', '過' if ok else '不過',
        '四條寫入路直呼 → %r（05 部五節指名 **409**）' % (codes,),
        blame='' if ok else '系統錯', evidence='鐵律②；四條路要同一把鎖')

    st_sub, j_sub = api_as('sed', 'POST', '/api/model/%d/review/submit' % mid)
    rec('A6-8 鎖時送審擋', '過' if st_sub == 409 else '不過',
        '鎖定期間直呼送審 → HTTP %s，訊息=%s' % (st_sub, (j_sub.get('error') or '')[:70]),
        blame='' if st_sub == 409 else '系統錯',
        evidence='C-019：鎖定 ＝ 停止收新版')

    fp1 = cell_fingerprint()
    rec('A6-9 逐格不漂', '過' if fp1 == fp0 else '不過',
        '鎖定前後逐格指紋 %s → %s' % (fp0, fp1),
        blame='' if fp1 == fp0 else '系統錯',
        evidence='「擋住了」要證明值**一個位元都沒動**，不是只回錯誤碼')

    # ★A6-10 閘 2：editor／viewer 直呼鎖定端點必須 403（能自鎖自解等於沒有鎖）
    g = {u2: api_as(u2, 'POST', '/api/model/%d/lock' % mid)[0] for u2 in ('sed', 'sview')}
    g2 = {u2: api_as(u2, 'DELETE', '/api/model/%d/lock' % mid)[0] for u2 in ('sed', 'sview')}
    ok = all(c == 403 for c in list(g.values()) + list(g2.values()))
    rec('A6-10 閘2', '過' if ok else '不過',
        '鎖定 %r／解鎖 %r（都要 403）' % (g, g2),
        blame='' if ok else '系統錯', evidence='04 部閘 2：data_entry ❌／read_only ❌')


def run_unlock(pg, mid):
    out = _db_call('db.unlock_model(%d, user="smgr", eolr=60)' % mid)
    n = is_locked()
    rec('A6-11 解鎖', '過' if n == 0 else '不過',
        '佈景 db.unlock_model → 鎖定版數 = %d（要 0）(%s)' % (n, out.strip()[-80:]),
        blame='' if n == 0 else '系統錯', evidence='05 部 #11 已通過 →解鎖→ 草稿')
    rec('A6-12 解鎖後兩鈕', '作廢', '設為鎖定版/解鎖鈕已拿掉', evidence=VOID_51_1)


def run_after_unlock(br, mid):
    """★#11 解鎖 →**草稿**：草稿 ＝ 改得動。不驗這條，「解鎖」等於只換了顆鈕。"""
    ctx = br.new_context(viewport={'width': 1680, 'height': 1000})
    pg = ctx.new_page()
    login(pg, 'sed')
    open_edit(pg, mid)
    d = pg.evaluate("""() => {const a=[...document.querySelectorAll('#grid input')];
      return {n:a.length, enabled:a.filter(i=>!i.disabled).length};}""")
    tr = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(0)
    type_cell(pg, tr.locator(':is(input,select).nt'), 33)
    pg.locator('#btn-save').click()
    pg.wait_for_timeout(1600)
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        got = [r[0] for r in c.execute(
            'SELECT normal_time FROM model_ie_process WHERE segment=? AND zone=? '
            'AND eolr=0 ORDER BY seq', (SEG, ZONE))]
    finally:
        c.close()
    ok = d['enabled'] > 0 and 33.0 in got
    rec('A6-13 解鎖後可改', '過' if ok else '不過',
        '可鍵入格 %d/%d；改第 1 道正常時間 → DB = %r（要含 33）'
        % (d['enabled'], d['n'], got),
        blame='' if ok else '系統錯', evidence='05 部 #11 解鎖 → 草稿 ＝ 改得動')
    sb = pg.locator('#btn-submit-review').is_visible()
    rec('A6-14 解鎖後可送審', '過' if sb else '不過',
        '解鎖後 editor 看得到送審鈕 = %s（要 True）' % sb,
        blame='' if sb else '系統錯',
        evidence='C-019 的紅向面：解鎖之後**要收得回新版**，否則就是永遠擋')
    ctx.close()


def run_viewer_ui(br, mid):
    for user, tag in (('sview', 'read_only'),):
        ctx = br.new_context(viewport={'width': 1680, 'height': 1000})
        pg = ctx.new_page()
        login(pg, user)
        open_edit(pg, mid)
        n = pg.locator('#btn-approve-stage:visible, #btn-unlock-stage:visible').count()
        rec('A6-15 %s無入口' % tag, '過' if n == 0 else '不過',
            '%s 看得到的鎖定/解鎖鈕 = %d 顆' % (tag, n),
            blame='' if n == 0 else '系統錯', evidence='04 部閘 2 ＋ 三節鐵律①')
        ctx.close()


def write_report(mid):
    n_ok = sum(1 for r in ROWS if r[1] == '過')
    lines = [
        '# SIM · A6 鎖定／解鎖（新世代 `/ie-edit`）· %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
        '',
        '**過 %d ／ 不過 %d ／ 待判 %d**　環境 %s（隔離庫 `%s`，headed 真點真打）'
        % (n_ok, FAILS, sum(1 for r in ROWS if r[1] == '待判'), BASE, DB),
        '',
        '## ① 對照規格書（逐條抄出處）',
        '',
        '| 出處 | 原文 |',
        '|---|---|',
        '| `05` 二節 #9 | 待審 →**通過 → 設為鎖定版**→ 已通過；**manager** |',
        '| `05` 二節 #11 | 已通過 →**解鎖**→ 草稿；**manager** |',
        '| `05` 二節 #12 | 已通過 → 任何修改：★**畫面擋 ＋ 直呼 API 回 409** |',
        '| `05` **五節** | 鎖定版的行為：畫面上改 → 擋並說明；直呼 API → **409** |',
        '| `04` 閘 2 | `_require_manager`：admin ✅／manager ✅／data_entry ❌／read_only ❌ |',
        '| `04` 三節 | ❌ ＝ **畫面上看不到入口**；鎖定版繞過前端也要擋 409 |',
        '| **C-019** | **鎖定 ＝ 停止收新版** → 鎖定期間**送審要擋** |',
        '| `06` 六節 | 舊世代對照 `btn-approve-stage` 🔒／`btn-unlock-stage` 🔓 |',
        '',
        '## ② 對照系統（補做前的實得）',
        '',
        '- `ie_model_edit.html` 補做前**沒有**鎖定／解鎖鈕（06 部六節逐字記載 🔴 無）。',
        '- 端點 `POST/DELETE /api/model/<id>/lock`（manager 專屬）**早就在**，只缺前端接線。',
        '  ★這一組是八組裡**唯一**真的「只缺前端接線」的（A4／A5 都缺後端）。',
        '- ★**C-019「鎖定期間送審要擋」補做前不成立**：`submit_model_review()` 只做必填檢查，',
        '  沒有看鎖 → 鎖定版照樣送得出去，待審佇列會出現一筆**主管審了也不能動**的東西。',
        '  本輪在該函式補 `_model_locked_error`，且放在必填檢查**之前**',
        '  （先說「這張鎖著」比先說「第 3 道少填一格」有用：後者會讓人填完再撞同一道鎖）。',
        '- ★前端 `CAN_LOCK` 與 `READONLY` **刻意分成兩個旗標**：本頁 READONLY 涵蓋 manager',
        '  （J-11：manager 不改工序數字），而鎖定正是 manager 的職權 —— 兩個角色集相反，',
        '  用一個旗標兼差會在其中一邊改動時安靜地讓另一邊錯。',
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
              '- 紅向：`python sim_a6_redproof.py`。']
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n→ 落檔 %s' % OUT)


def main():
    mid, log = seed()
    print('=' * 96)
    print('SIM A6 鎖定／解鎖 · %s · headed · 隔離庫 %s' % (BASE, DB))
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
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(headless=headless, slow_mo=0 if headless else 40)
                try:
                    ce = br.new_context(viewport={'width': 1680, 'height': 1000})
                    ped = ce.new_page()
                    login(ped, 'sed')
                    open_edit(ped, mid)
                    run_editor_setup(ped, mid)
                    ce.close()

                    cm = br.new_context(viewport={'width': 1680, 'height': 1000})
                    pm = cm.new_page()
                    login(pm, 'smgr')
                    open_edit(pm, mid)
                    fp0 = run_manager(pm, mid)
                    run_locked_checks(br, mid, fp0)
                    run_viewer_ui(br, mid)
                    run_unlock(pm, mid)
                    run_after_unlock(br, mid)
                finally:
                    br.close()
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
