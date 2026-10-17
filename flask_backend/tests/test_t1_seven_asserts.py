# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2(生產目標欄整欄移除,API 回傳也不再帶 production_target)】
#   範圍:A-2a(前提自證含生産目標 100)、A-2c(標時→生産目標 100→50)、A-2f(刀數 0 → 生産目標『—』)中涉及生産目標的部分。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""T-1 補的**七條斷言** —— `T1_ACTS_VS_TESTS.md` 判定「真的缺」的那幾條。

> **不重造既有幕次**：幕三（`test_c007c_role_journeys` 55/0）、
> 幕五主體（`test_r11_lock_flow` 33/0）中樞已裁定引用。本檔只補下面七條。

| # | 幕 | 斷言 | 為什麼是真的缺 |
|---|---|---|---|
| A-1 | 一 1-7 | **唯讀帳號零可改入口** | 既有測試只驗過 editor／manager，唯讀那條從未逐格驗 |
| A-2 | 四 4-1 | **裁斷機兩步鏈真點聯動**（源頭欄 → 標時 → 生産目標／理論人數 → 分區小計）| 同材共裁那條隨 **F-131 作廢**，改驗裁斷機；★本輪實得畫面 `recalc()` **沒有即時算生産目標**（F-104 復活該欄後前端沒跟上）|
| A-3 | 五 5-5 | 繞過前端直打 API 改鎖定版 → **HTTP 4xx，不得 200** | 既有 `⑤-b` 是**弱斷言**（`4xx 或 ok:false` 二選一），實得回的是 **200** |
| A-4 | 七 7-2 | 必填未填送審 → 擋下並**指名哪一格** | 先前送審不做任何必填檢查 |
| A-5 | 七 7-3 | 負數／文字／**全形數字**擋下，訊息人看得懂 | ★實得 `float('１２３')` ＝ `123.0`，全形**靜默被吃掉** |
| A-6 | 七 7-4 | 兩個 editor 同時改同一道 → **不得互相覆蓋** | 先前是後到者無聲覆蓋 |
| A-7 | 七 7-5 | 存檔中途斷線 → **整筆 rollback，庫內零殘留** | 先前畫面一道一個交易，斷線必留半套 |

## 口徑

隔離庫（`ATLAS_DB` 指 temp）＋隔離 `serve.py`（隨機 port），**不碰真庫／129／5000/5010/5020**。
資料合成去識別化（`T7-M1`／`T7-ART-1`）。每條都附**前提自證**與**紅向**，
不做「呼叫沒報錯就算過」的斷言（R6）。
"""
import hashlib
import json as _j
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
import tempfile  # noqa: E402  紅向修理隊 D:產物預設不得寫進資料中心
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(tempfile.gettempdir(), 'smartpn_test_out')), 'screenshots', 't1_seven_asserts')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 't1seven_%d.db' % os.getpid())
R = []
# ── 紅向框架(工單 20261017 第十六項第 1 件;D 組:壞輸入式)───────────────────
#   本檔的「紅向／紅向自證」都是同一支產品程式吃「好輸入」與「壞輸入」的對照:
#   好輸入那一輪 = 正向基準,壞輸入那一輪 = 紅向。觀測值 = 產品實際回應(HTTP 碼、ok、旗標、畫面字),
#   被測斷言 = 「產品接受／算得出」那一條(壞輸入必須讓它不成立)。
#   中斷(沒跑到)→ 框架判無效;不再用「任何一條紅」當紅向證據。
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402
PAIRS = {}      # 名稱 → {'target': id, 'good': [(fid, ok, got)], 'bad': [(fid, ok, got)]}
PAIR_ORDER = []


def obs(name, kind, target, ok, got):
    """記一輪觀測:kind = 'good'(正向基準)或 'bad'(壞輸入紅向)。got 必須是產品回來的實際值。"""
    if name not in PAIRS:
        PAIRS[name] = {'target': target, 'good': [], 'bad': []}
        PAIR_ORDER.append(name)
    PAIRS[name][kind].append((target, bool(ok), got))


EXPECTED_PAIRS = [
    ('A-2f 刀數填 0(壞輸入)vs 連刀改 2 後(好輸入):標時格', 'A-2:標時算得出'),
    ('A-4a/A-4d 缺正常時間送審 vs 填上後送審', 'A-4:送審被接受'),
    ('A-4g/A-4h 裁斷機抽掉連刀送審 vs 填回後送審', 'A-4g:必填不擋'),
    ('A-5 負數 -3 vs 半形 3', 'A-5:實際人數被接受'),
    ('A-5 文字 abc vs 半形 3', 'A-5:實際人數被接受'),
    ('A-5 全形數字 １２３ vs 半形 3', 'A-5:實際人數被接受'),
    ('A-5 全形小數 １２．５ vs 半形 3', 'A-5:實際人數被接受'),
    ('A-6c/A-6f 舊版本戳 vs 新版本戳', 'A-6:存檔被接受'),
    ('A-7a/A-7d 整批存檔注入斷線 vs 不注入', 'A-7:整批存檔被接受'),
    ('A-7e/A-7d 整批含全形值 vs 全合法', 'A-7:整批存檔被接受'),
    ('A-3b/A-3g 鎖定中改一格 vs 解鎖後同一呼叫', 'A-3:改格被接受'),
]


# ★作廢待裁(2026-10-17 紅向修理隊 D):這兩組紅向要證的保護「必填未填 → 擋送審」已被 C-450 刻意拿掉
#   (DC 1_規格/M1_IE/10_SPEC.md:4605-4610;產品碼 commit a81c83b)。壞輸入在現行合約下本來就該被接受,
#   ⇒ 不再有「翻紅」可言,不計入框架數字;觀測照記、照印,等中樞裁要不要改證「不擋≠不講」(10_SPEC.md:4609)。
VOID_PAIRS = {
    'A-4a/A-4d 缺正常時間送審 vs 填上後送審': 'C-450 送審完全不擋(10_SPEC.md:4605-4610;commit a81c83b)',
    'A-4g/A-4h 裁斷機抽掉連刀送審 vs 填回後送審': 'C-450 送審完全不擋(10_SPEC.md:4605-4610;commit a81c83b)',
}


def red_verdicts():
    out = []
    for name, target in EXPECTED_PAIRS:
        if name in VOID_PAIRS:
            p = PAIRS.get(name) or {'good': [], 'bad': []}
            print('  [作廢待裁] %s(被測 %s):%s;觀測 正向 %r / 壞輸入 %r'
                  % (name, target, VOID_PAIRS[name], [g[2] for g in p['good']], [b[2] for b in p['bad']]))
            continue
        p = PAIRS.get(name) or {'good': [], 'bad': []}
        out.append(RF.judge(name, target, RF.observations(p['good']), p['bad']))
    return out


EOLR = 120
PW = 'uitest2026'
SHOT_N = [0]


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


VOID = []
# ★2026-10-17 紅向修理隊 D:生産目標那幾段依 C-505 已作廢(VOIDED_20261010.md:25;
#   DC 1_規格/M1_IE/中樞裁示_20261012_1045_禁止頂替與區數不得寫死.md:33-37;10_SPEC.md:8168-8169)。
#   判準原文保留、照印,但不計入綠紅(作廢 ≠ 通過),也不再讓已不存在的 input.tg-out 把後面全部卡死。
VOID_WHY = '依 C-505 生産目標欄整欄移除(VOIDED_20261010.md:25;中樞裁示_20261012_1045 條 2)'


def void(n, d='', why=None):
    VOID.append(n)
    print('  [作廢] %s%s  <- %s' % (n, ('  (%s)' % d) if d else '', why or VOID_WHY))


def freeport():
    # 紅向修理隊 D 分支 E:埠固定在本隊範圍 5869-5871(工單紅線:不得用隨機埠撞到別隊或 5000/5040/5140/5797)
    for p in (5869, 5870, 5871):
        s = socket.socket()
        try:
            s.bind(('127.0.0.1', p))
        except OSError:
            continue
        finally:
            s.close()
        return p
    raise SystemExit('5869-5871 都被佔用,不起服務')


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
    try:                                   # 輸出目錄與 repo 不同碟時 relpath 會丟 ValueError(環境問題,不是被測行為)
        shown = os.path.relpath(p, ROOT)
    except ValueError:
        shown = p
    print('     [截圖] %s' % shown.replace('\\', '/'))


def login_cookie(base, user):
    rq = urllib.request.Request(
        base + '/api/login', method='POST',
        headers={'Content-Type': 'application/json'},
        data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, path, cookie, method='GET', body=None):
    """回 (http_status, json)。★不吞例外：4xx/5xx 的**狀態碼本身**就是要驗的東西。"""
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, data=data,
                                headers={'Content-Type': 'application/json',
                                         'Cookie': cookie})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, _j.loads(raw)
        except Exception:
            return e.code, {'raw': raw[:300]}


def grid_fingerprint(base, model_id, cookie):
    """逐格指紋：每段每分區每道的**每一格**攤平排序後 sha256。任何一格漂一個 bit 就變。"""
    cells = []
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        st, j = call(base, '/api/model/%d/ie?eolr=%d&segment=%s' % (model_id, EOLR, seg), cookie)
        if not j.get('ok'):
            continue
        for z in j.get('zones', []):
            for r in z.get('rows', []):
                for k in sorted(r):
                    cells.append('%s|%s|%s|%s=%r' % (seg, z.get('zone'), r.get('seq'), k, r[k]))
    cells.sort()
    return hashlib.sha256('\n'.join(cells).encode('utf-8')).hexdigest(), cells


def row_of(base, mid, cookie, seg, zone, seq):
    st, j = call(base, '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, EOLR, seg), cookie)
    for z in (j.get('zones') or []):
        if z.get('zone') == zone:
            for r in (z.get('rows') or []):
                if r.get('seq') == seq:
                    return r
    return None


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    import sqlite3
    import migrate
    c = sqlite3.connect(WORK)
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    db.create_user('ed2', '林員工', 'data_entry', PW)      # ★7-4 併發要兩個 editor
    db.create_user('ro', '讀者', 'read_only', PW)           # ★1-7 唯讀
    c = sqlite3.connect(WORK)
    ids = {u: c.execute("SELECT id FROM sys_users WHERE username=?", (u,)).fetchone()[0]
           for u in ('ed', 'ed2', 'ro')}
    c.close()
    m = db.create_model('T7-M1', 'T7-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'T7-ART-1', eolr=EOLR, user='mgr')
    return db, m, ids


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
    db, MID, UID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
               PYTHONIOENCODING='utf-8',
               ATLAS_ALLOW_FAULT_INJECT='1')     # ★7-5 的斷線注入只在測試模式下認
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('T-1 補七條斷言（幕一 1-7／幕四 4-1／幕五 5-5／幕七 7-2〜7-5）　port %d　EOLR=%d'
          % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來（前提自證）', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': UID['ed']})
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': UID['ed2']})
        ed = login_cookie(base, 'ed')
        ed2 = login_cookie(base, 'ed2')
        ro = login_cookie(base, 'ro')

        # ══ 前置：editor 建一道裁斷機（劇本 D1：層4 片12 刀300 連刀1 → 標時 36）══
        st, w = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                     {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                      'part_name': 'D1', 'mat_cat': '皮', 'layers_per_cut': 4,
                      'qty_per_pair': 12, 'cut_per_hour': 300, 'interlock_cut': 1,
                      'actual_operators': 2})
        # ★期望值依 C-310 更新(標時 = 正常 ×(1+寬放 10%)):DC 1_規格/M1_IE/10_SPEC.md:8168-8169
        #   「已更新:裁斷機 D1(標時 36→39.6、理論 1.2→1.32)」。原 36 是 2026-08-06 起過期的值。
        ck('P1 前提自證：D1 建得起來且標時 ＝ 39.6（劇本 2-1 的 36 依 C-310 寬放 10% 更新,10_SPEC.md:8169）',
           st == 200 and w.get('ok') and abs((w.get('standard_time_calc') or 0) - 39.6) < 1e-9,
           'HTTP %d／標時 %r／理論人數 %r'
           % (st, w.get('standard_time_calc'), w.get('theory_operators')))

        # ═══ A-1 幕一 1-7：唯讀帳號**零可改入口** ═══════════════════════════════
        print('\n-- A-1 幕一 1-7：唯讀帳號零可改入口 --')
        st_ro, w_ro = call(base, '/api/model/%d/ie_row' % MID, ro, 'PUT',
                           {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                            'actual_operators': 999})
        ck('A-1a ★唯讀直打 API 改一格 → **必須被擋**（不是靠畫面藏起來）',
           st_ro in (401, 403) or w_ro.get('ok') is False,
           'HTTP %d／回應 %r' % (st_ro, w_ro))
        after = row_of(base, MID, mgr, 'cutting', '裁斷機', 1)
        ck('A-1b ★唯讀嘗試寫入後那一格**沒有變**（實際人數仍是 2，不是 999）',
           after and float(after.get('actual_operators') or -1) == 2.0,
           '實得 actual_operators=%r' % (after or {}).get('actual_operators'))
        st_rd, w_rd = call(base, '/api/model/%d/ie_row' % MID, ro, 'DELETE',
                           {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1})
        ck('A-1c ★唯讀刪道也必須被擋（改與刪是同一道權限的兩條路）',
           st_rd in (401, 403) or w_rd.get('ok') is False,
           'HTTP %d／回應 %r' % (st_rd, w_rd))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1900, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            # ── 前提自證：同一頁用 editor 開，**真的有**可改入口 ──────────────
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1200)
            ed_open = pg.evaluate(
                "()=>[...document.querySelectorAll('input,select')]"   # ★★C-741:兩格換 select 了
                ".filter(i=>!i.disabled&&!i.readOnly).length")
            ed_save = pg.locator('#btn-save').is_visible()
            ck('A-1d ★前提自證：**同一頁**用 editor 開有 %d 個可改格、存檔鈕看得到'
               '（否則「唯讀零可改」是空測）' % ed_open,
               ed_open > 0 and ed_save, 'editor 可改格 %d／存檔鈕可見 %s' % (ed_open, ed_save))
            shot(pg, 'editor_可改入口_前提自證')

            # ── 換唯讀帳號看同一頁 ───────────────────────────────────────────
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ro'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1200)
            ro_open = pg.evaluate(
                "()=>[...document.querySelectorAll('input,select')]"   # ★★C-741:兩格換 select 了
                ".filter(i=>!i.disabled&&!i.readOnly)"
                ".map(i=>i.className+'#'+(i.dataset.zone||'')+'/'+(i.dataset.seq||''))")
            ro_save = pg.locator('#btn-save').is_visible()
            ck('A-1e ★★唯讀帳號在編輯頁上**一個可改格都沒有**（逐格枚舉，不是看有沒有灰底）',
               len(ro_open) == 0,
               '實得 %d 個可改格%s' % (len(ro_open), ('：%s' % ro_open[:5]) if ro_open else ''))
            ck('A-1f ★唯讀帳號看不到存檔鈕（IE_UI_SPEC 狀態層：權限不足**不顯示**，不是顯示後禁用）',
               not ro_save, '存檔鈕可見 = %s' % ro_save)
            shot(pg, '唯讀_零可改入口')

            # ═══ A-2 幕四 4-1：裁斷機兩步鏈**真點**聯動 ═══════════════════════
            print('\n-- A-2 幕四 4-1：裁斷機兩步鏈真點聯動 --')
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1200)
            TR = 'tr[data-zone="裁斷機"][data-seq="1"] '

            def cell(sel):
                v = pg.locator(TR + sel).input_value()
                try:
                    return float(v)
                except ValueError:
                    return v

            # ★生産目標欄已依 C-505 移除(畫面沒有 input.tg-out):先自證它真的不在,再只讀現存兩格
            n_tg = pg.locator(TR + 'input.tg-out').count()
            ck('A-2-0 ★前提自證:生産目標格依 C-505 已不在畫面(input.tg-out 0 個;它若復活 → 這條紅,要回頭重審作廢範圍)',
               n_tg == 0, 'input.tg-out %d 個' % n_tg)
            before = {k: cell('input.' + c) for k, c in
                      (('標時', 'st-out'), ('理論人數', 'th-out'))}
            zsec0 = pg.locator('span[data-zone-sec="裁斷機"]').inner_text()
            zth0 = pg.locator('td[data-zone-th="裁斷機"]').inner_text()
            # 期望值依 C-310 更新:10_SPEC.md:8169「D1 標時 36→39.6、理論 1.2→1.32」
            ck('A-2a ★前提自證：改之前畫面上就是劇本的 39.6／1.32（36／1.2 依 C-310 更新,10_SPEC.md:8169;否則下面的「變了」沒有基準）',
               before['標時'] == 39.6 and before['理論人數'] == 1.32,
               '實得 %r／分區小計 IE秒 %s 理論 %s' % (before, zsec0, zth0))
            void('A-2a 子句:改之前生産目標 ＝ 100')
            shot(pg, '聯動_改之前')

            # ★真點：把「層數」4 改成 2（劇本 4-1），**不存檔**，看畫面當下有沒有跟著算
            lay = pg.locator(TR + 'input.lay')
            lay.click(); lay.press('Control+a'); lay.press_sequentially('2', delay=20)
            pg.wait_for_timeout(400)
            after_c = {k: cell('input.' + c) for k, c in
                       (('標時', 'st-out'), ('理論人數', 'th-out'))}
            ck('A-2b ★★兩步鏈第一步：層數 4→2 → **標時 39.6→79.2**（源頭欄 → 標時;原 36→72 依 C-310 ×1.1）',
               after_c['標時'] == 79.2, '實得 %r（原 39.6）' % after_c['標時'])
            ck('A-2c ★★兩步鏈第二步：標時 79.2 → **理論人數 1.32→2.64**'
               '（標時 → 衍生欄，同一次輸入內完成，不必存檔;原 1.2→2.4 依 C-310 ×1.1）',
               after_c['理論人數'] == 2.64,
               '實得 理論人數 %r' % after_c['理論人數'])
            void('A-2c 子句:標時翻倍 → 生産目標 100→50')
            zsec1 = pg.locator('span[data-zone-sec="裁斷機"]').inner_text()
            zth1 = pg.locator('td[data-zone-th="裁斷機"]').inner_text()
            ck('A-2d ★第三步：分區小計跟著動（IE秒 %s→%s／理論 %s→%s，劇本 4-1 的「小計 +1.2」）'
               % (zsec0, zsec1, zth0, zth1),
               zsec1 != zsec0 and zth1 != zth0,
               'IE秒 %r→%r／理論 %r→%r' % (zsec0, zsec1, zth0, zth1))
            shot(pg, '聯動_層數改2之後')

            # ★劇本 4-2：連刀 2→1 標時翻倍（本道連刀 1→2 反向驗，除數確實在算）
            # ★★C-741（2026-08-21）：連刀 ＝ 真的 `<select>` ⇒ ★用選的，★不是敲鍵盤的。
            #   ★`press_sequentially` 對 `<select>` 只會做「按字母跳到某個 option」，
            #     ★看起來像有反應、實際上選到哪一個不受控 —— ★那是最像成功的失敗。
            il = pg.locator(TR + ':is(input,select).il')
            il.select_option('2')
            pg.wait_for_timeout(400)
            ck('A-2e ★劇本 4-2 同型：連刀 1→2 → 標時 79.2→39.6（÷連刀 真的在鏈上，不是裝飾;原 72→36 依 C-310 ×1.1）',
               cell('input.st-out') == 39.6, '實得 %r' % cell('input.st-out'))
            _st_good = pg.locator(TR + 'input.st-out').input_value()
            obs('A-2f 刀數填 0(壞輸入)vs 連刀改 2 後(好輸入):標時格', 'good', 'A-2:標時算得出',
                _st_good not in ('', '—'), _st_good)
            # ★紅向：標時 0 → 生産目標必須顯示「—」，不得除以 0（劇本 7-1）
            cph = pg.locator(TR + 'input.cph')
            cph.click(); cph.press('Control+a'); cph.press_sequentially('0', delay=20)
            pg.wait_for_timeout(400)
            _st_bad = pg.locator(TR + 'input.st-out').input_value()
            obs('A-2f 刀數填 0(壞輸入)vs 連刀改 2 後(好輸入):標時格', 'bad', 'A-2:標時算得出',
                _st_bad not in ('', '—'), _st_bad)
            ck('A-2f★★紅向（劇本 7-1）：刀數填 0 → 標時算不出來 → 標時顯示「—」'
               '，**不得除以 0、不得顯示 0 或 Infinity**',
               _st_bad == '—', '標時 %r' % _st_bad)
            void('A-2f 子句:刀數 0 → 生産目標顯示「—」')
            shot(pg, '聯動_刀數0_生産目標顯示破折號')
            ck('A-2z 全程 0 個 JS 例外', not errs, '實得 %d 個：%s' % (len(errs), errs[:2]))
            br.close()

        # ═══ A-4 幕七 7-2：必填未填送審 → 指名哪一格 ═════════════════════════
        print('\n-- A-4 幕七 7-2：必填未填送審要指名哪一格 --')
        # 先建一道**只填了一半**的針車（有寬放率、沒有正常時間）＝ 有人動過卻沒填完
        call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
             {'eolr': EOLR, 'segment': 'stitching', 'zone': '主流', 'seq': 1,
              'process_name': 'S1', 'allowance_pct': 10})
        st72, w72 = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
        miss = w72.get('missing') or []
        obs('A-4a/A-4d 缺正常時間送審 vs 填上後送審', 'bad', 'A-4:送審被接受', st72 == 200 and w72.get('ok') is True,
            (st72, w72.get('ok'), w72.get('incomplete')))
        # ★2026-10-17 紅向修理隊 D:「必填未填 → 擋送審」這道保護已由 C-450 刻意拿掉
        #   (DC 1_規格/M1_IE/10_SPEC.md:4605-4610「送審按下去一定送得出去…覆蓋 PR-123/PR-124…作廢的四道擋門」;
        #    產品碼 commit a81c83b「C-450 … 送審完全不擋」)。判準原文照印、不計入綠紅。
        void('A-4a ★★必填未填 → 送審**被擋**且 HTTP 4xx（不是 200 配一句提示）',
             '實得 HTTP %d／ok=%r／incomplete=%r;C-450 送審完全不擋 10_SPEC.md:4605-4610'
             % (st72, w72.get('ok'), w72.get('incomplete')), why='C-450 送審完全不擋(10_SPEC.md:4605-4610;commit a81c83b)')
        # 探針善後:C-450 下這一次送審會成功 ⇒ 表進待審;不撤回,下面「填上後送審」測到的是「已有待審」
        call(base, '/api/model/%d/review/withdraw' % MID, ed, 'POST', {})
        named = [m for m in miss
                 if m.get('segment') == 'stitching' and m.get('zone') == '主流'
                 and m.get('seq') == 1 and m.get('field') == 'normal_time']
        ck('A-4b ★★訊息**指名到格**：段／分區／第幾道／哪一欄，四樣都在（不是只說「有欄位未填」）',
           bool(named) and '主流' in w72.get('error', '') and '正常時間' in w72.get('error', ''),
           '指名 %r／訊息 %r' % (named[:1], w72.get('error')))
        ck('A-4c ★訊息裡不得出現堆疊／例外類名（IE_UI_SPEC 狀態層：人看得懂）',
           not any(t in w72.get('error', '')
                   for t in ('Traceback', 'Error:', 'Exception', 'File "')),
           '訊息 %r' % w72.get('error'))
        # ★紅向自證：把缺的那格填上 → 同一個呼叫必須轉綠（證明不是永遠擋）
        call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
             {'eolr': EOLR, 'segment': 'stitching', 'zone': '主流', 'seq': 1,
              'normal_time': 25})
        st72b, w72b = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
        obs('A-4a/A-4d 缺正常時間送審 vs 填上後送審', 'good', 'A-4:送審被接受', st72b == 200 and w72b.get('ok') is True,
            (st72b, w72b.get('ok'), w72b.get('incomplete')))
        ck('A-4d ★★紅向自證：把指名的那一格填上 → 送審**當場過**（證明擋的是缺格不是全擋）',
           st72b == 200 and w72b.get('ok') is True,
           'HTTP %d／回應 %r' % (st72b, {k: w72b.get(k) for k in ('ok', 'count')}))
        # ★A5：送審成功 ＝ 進入待審，而待審版**四角色皆不可改**（05 部 #13）。
        #   下面還要繼續用 PUT 佈景，∴ 探針用完就撤回。**斷言沒改，改的是善後。**
        call(base, '/api/model/%d/review/withdraw' % MID, ed, 'POST', {})
        # ★★PR-123 界線守衛：只有五欄必填，其餘一律**不得**擋送審
        call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
             {'eolr': EOLR, 'segment': 'cutting', 'zone': 'ATOM', 'seq': 1,
              'standard_time': 7.5})          # ★不填部件名稱/實際人數/機器/備註
        st73, w73 = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
        # ★判準是「**有沒有被必填擋**」，不是 ok:True —— 這一連串送審是**必填檢查的探針**，
        #   而送審成功／失敗屬於審核狀態機（例如「已有待審核」）。
        #   混在一起判會讓這一條在測**兩件事**，而紅了分不出是哪一件（弱斷言的反面：糊斷言）。
        ck('A-4e ★★PR-123：**實際人數／部件名稱／機器名稱／機器數量／備註／post 各欄全非必填**'
           ' → 只填時間源頭欄的 ATOM 道**不得**被必填擋下',
           st73 != 400 and w73.get('incomplete') is not True,
           'HTTP %d／incomplete=%r／訊息 %r'
           % (st73, w73.get('incomplete'), w73.get('error') or 'ok'))
        # ★A5：送審成功 ＝ 進入待審，而待審版**四角色皆不可改**（05 部 #13）。
        #   下面還要繼續用 PUT 佈景，∴ 探針用完就撤回。**斷言沒改，改的是善後。**
        call(base, '/api/model/%d/review/withdraw' % MID, ed, 'POST', {})
        # ★水蜘蛛：無標時、實際人數也非必填 → 一格都不填也不得擋（PR-123 理由原文）
        call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
             {'eolr': EOLR, 'segment': 'cutting', 'zone': '水蜘蛛', 'seq': 1,
              'process_name': '水蜘蛛'})
        st74, w74 = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
        ck('A-4f ★★PR-123：水蜘蛛列**無標時、實際人數也非必填** → 不得被必填擋下',
           st74 != 400 and w74.get('incomplete') is not True,
           'HTTP %d／incomplete=%r／訊息 %r'
           % (st74, w74.get('incomplete'), w74.get('error') or 'ok'))
        # ★A5：送審成功 ＝ 進入待審，而待審版**四角色皆不可改**（05 部 #13）。
        #   下面還要繼續用 PUT 佈景，∴ 探針用完就撤回。**斷言沒改，改的是善後。**
        call(base, '/api/model/%d/review/withdraw' % MID, ed, 'POST', {})
        # ★裁斷機四欄：抽掉「連刀」→ 必須擋且指名連刀（證明四欄逐欄都在守）
        import sqlite3 as _sq
        _c = _sq.connect(WORK)
        _c.execute("UPDATE model_ie_process SET interlock_cut=NULL "
                   "WHERE zone='裁斷機' AND seq=1")
        _c.commit(); _c.close()
        st75, w75 = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
        obs('A-4g/A-4h 裁斷機抽掉連刀送審 vs 填回後送審', 'bad', 'A-4g:必填不擋', st75 != 400 and w75.get('incomplete') is not True,
            (st75, w75.get('incomplete')))
        void('A-4g 子句:裁斷機抽掉連刀 → 擋下 HTTP 400',
             '實得 HTTP %d;C-450 送審完全不擋 10_SPEC.md:4605-4610' % st75, why='C-450 送審完全不擋(10_SPEC.md:4605-4610;commit a81c83b)')
        # 「指名連刀」那半句在 C-450 下仍然有效(10_SPEC.md:4609「不擋≠不講:缺格照算、照回給畫面」);
        #   訊息欄由 error 改叫 notice(不擋就沒有 error),兩欄都認。
        ck('A-4g ★★PR-123 逐欄守：裁斷機抽掉**連刀** → **指名「連刀」**'
           '（不是統一喊「標時」;C-450 後只提示不擋,10_SPEC.md:4609）',
           '連刀' in ((w75.get('error') or '') + (w75.get('notice') or ''))
           and any('interlock_cut' in (m.get('fields') or [])
                   for m in (w75.get('missing') or [])),
           'HTTP %d／訊息 %r' % (st75, w75.get('error') or w75.get('notice')))
        call(base, '/api/model/%d/review/withdraw' % MID, ed, 'POST', {})   # 探針善後(同 A-4a)
        call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
             {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
              'interlock_cut': 1})
        st76, w76 = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
        obs('A-4g/A-4h 裁斷機抽掉連刀送審 vs 填回後送審', 'good', 'A-4g:必填不擋', st76 != 400 and w76.get('incomplete') is not True,
            (st76, w76.get('incomplete')))
        ck('A-4h ★紅向自證：連刀填回去 → **必填不再擋**（證明 A-4g 不是永遠紅）',
           st76 != 400 and w76.get('incomplete') is not True,
           'HTTP %d／incomplete=%r' % (st76, w76.get('incomplete')))
        # ★★A5（2026-08-13）：**這一次送審是會成功的**，而成功 ＝ 這張表進入「待審」，
        #   而 05 部二節 #13 說待審版**四角色皆不可改** —— 從這裡以後 A-5／A-6／A-7
        #   全部是寫入斷言，不撤回的話它們測到的會是「被待審擋住」而不是各自要測的東西
        #   （實得：A-5d／A-6b~g／A-7a/d 共 10 條一起翻紅）。
        #   ★上面那幾條把送審當**必填檢查的探針**用，本來就沒打算把表留在待審。
        #     ∴ 探完就撤回，回到草稿再往下測。**斷言一條都沒改**，改的是探針的善後。
        st76w, w76w = call(base, '/api/model/%d/review/withdraw' % MID, ed, 'POST', {})
        ck('A-4i ★探針善後：撤回送審回草稿（否則後面每一條寫入都是在測「被待審擋住」）',
           st76w == 200 and w76w.get('ok'), 'HTTP %d／回應 %r' % (st76w, w76w))

        # ═══ A-5 幕七 7-3：負數／文字／全形數字 ═══════════════════════════════
        print('\n-- A-5 幕七 7-3：負數／文字／全形數字 --')
        cases = [('負數', -3), ('文字', 'abc'), ('全形數字', '１２３'),
                 ('全形小數', '１２．５')]
        bad = []
        for lab, v in cases:
            s, j = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                        {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                         'actual_operators': v})
            msg = j.get('error') or ''
            okblock = (j.get('ok') is False)
            human = msg and not any(t in msg for t in ('Traceback', 'Exception', 'File "'))
            bad.append((lab, v, s, okblock, human, msg))
            obs('A-5 %s %s vs 半形 3' % (lab, v), 'bad', 'A-5:實際人數被接受', j.get('ok') is True,
                (s, j.get('ok'), msg))
        ck('A-5a ★★負數／文字／全形數字**四種全部擋下**（全形是本輪實得的靜默缺口：'
           "`float('１２３')` ＝ 123.0)",
           all(b[3] for b in bad),
           '；'.join('%s→擋下=%s' % (b[0], b[3]) for b in bad))
        ck('A-5b ★訊息人看得懂、且**說得出怎麼修**（全形那條要提到半形）',
           all(b[4] for b in bad)
           and any('半形' in b[5] for b in bad if b[0].startswith('全形')),
           ' ｜ '.join('%s: %s' % (b[0], b[5][:46]) for b in bad))
        keep = row_of(base, MID, mgr, 'cutting', '裁斷機', 1)
        ck('A-5c ★四次非法輸入之後那一格**還是原值**（沒有被寫成 0 或 123）',
           keep and float(keep.get('actual_operators') or -1) == 2.0,
           '實得 actual_operators=%r' % (keep or {}).get('actual_operators'))
        s_ok, j_ok = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                          {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                           'actual_operators': '3'})
        for lab, v in cases:
            obs('A-5 %s %s vs 半形 3' % (lab, v), 'good', 'A-5:實際人數被接受', j_ok.get('ok') is True,
                (s_ok, j_ok.get('ok'), j_ok.get('error') or ''))
        ck('A-5d ★紅向自證：**半形**合法值照樣存得進去（證明不是把這一欄鎖死）',
           j_ok.get('ok') is True and float(j_ok.get('actual_operators')) == 3.0,
           '實得 %r' % j_ok.get('actual_operators'))

        # ═══ A-6 幕七 7-4：兩個 editor 同時改同一道 ═══════════════════════════
        print('\n-- A-6 幕七 7-4：兩個 editor 同時改同一道 --')
        base_row = row_of(base, MID, ed, 'cutting', '裁斷機', 1)
        base_ver = (base_row or {}).get('row_version')
        ck('A-6a ★前提自證：取數 API 帶得出 `row_version`（沒有它就沒有併發的判準）'
           '★用內容雜湊不用 `updated_at`：後者只有**秒精度**，同一秒內兩次寫入判不出來',
           bool(base_ver) and len(base_ver or '') == 16,
           'row_version=%r／updated_at=%r' % (base_ver, (base_row or {}).get('updated_at')))
        # ed 先存（帶自己讀到的版本戳）
        s1, r1 = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                      {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                       'actual_operators': 5, 'base_row_version': base_ver})
        ck('A-6b ★前提自證：第一個人存得進去（HTTP 200／實際人數 ＝ 5）',
           s1 == 200 and r1.get('ok') and float(r1.get('actual_operators')) == 5.0,
           'HTTP %d／實得 %r' % (s1, r1.get('actual_operators')))
        # ed2 拿**同一個舊版本戳**存 → 必須擋
        s2, r2 = call(base, '/api/model/%d/ie_row' % MID, ed2, 'PUT',
                      {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                       'actual_operators': 9, 'base_row_version': base_ver})
        obs('A-6c/A-6f 舊版本戳 vs 新版本戳', 'bad', 'A-6:存檔被接受', s2 == 200 and r2.get('ok') is True,
            (s2, r2.get('ok'), r2.get('conflict')))
        ck('A-6c ★★第二個人拿**進頁時的舊版本**存 → **必須被擋（HTTP 409）**，'
           '不得無聲覆蓋掉同事剛存的 5',
           s2 == 409 and r2.get('conflict') is True,
           'HTTP %d／conflict=%r' % (s2, r2.get('conflict')))
        now = row_of(base, MID, mgr, 'cutting', '裁斷機', 1)
        ck('A-6d ★★衝突被擋之後庫裡仍是**第一個人**的 5（不是 9 —— 這才叫沒有互相覆蓋）',
           now and float(now.get('actual_operators') or -1) == 5.0,
           '實得 %r' % (now or {}).get('actual_operators'))
        ck('A-6e ★訊息說得出是**誰、什麼時候、哪一格**改的（不是只回「衝突」兩個字）',
           ('別人改過' in r2.get('error', '')) and ('裁斷機' in r2.get('error', ''))
           and (r2.get('their_updated_by') == 'ed'),
           '訊息 %r／their_updated_by=%r' % (r2.get('error'), r2.get('their_updated_by')))
        # ★紅向自證：ed2 重新載入拿到新版本戳 → 存得進去
        fresh = row_of(base, MID, ed2, 'cutting', '裁斷機', 1)
        s3, r3 = call(base, '/api/model/%d/ie_row' % MID, ed2, 'PUT',
                      {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                       'actual_operators': 9, 'base_row_version': fresh.get('row_version')})
        obs('A-6c/A-6f 舊版本戳 vs 新版本戳', 'good', 'A-6:存檔被接受', s3 == 200 and r3.get('ok') is True,
            (s3, r3.get('ok'), r3.get('conflict')))
        ck('A-6f ★★紅向自證：重新載入後拿**新版本戳**再存 → 過（證明擋的是舊版本不是全擋）',
           s3 == 200 and r3.get('ok') and float(r3.get('actual_operators')) == 9.0,
           'HTTP %d／實得 %r' % (s3, r3.get('actual_operators')))
        s4, r4 = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                      {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                       'actual_operators': 4})
        ck('A-6g ★既有呼叫端零影響：**不帶** `base_row_version` 時沿用舊行為（後到者覆蓋）',
           s4 == 200 and r4.get('ok') and float(r4.get('actual_operators')) == 4.0,
           'HTTP %d／實得 %r' % (s4, r4.get('actual_operators')))

        # ═══ A-7 幕七 7-5：存檔中途斷線 → 整筆 rollback ═══════════════════════
        print('\n-- A-7 幕七 7-5：存檔中途斷線整筆 rollback --')
        fp_before, cells_before = grid_fingerprint(base, MID, mgr)
        ROWS = [{'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                 'part_name': 'D1', 'actual_operators': 7},
                {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 2,
                 'part_name': 'D2', 'layers_per_cut': 6, 'qty_per_pair': 8,
                 'cut_per_hour': 250, 'interlock_cut': 2, 'actual_operators': 1},
                {'eolr': EOLR, 'segment': 'cutting', 'zone': 'ATOM', 'seq': 1,
                 'part_name': 'D4', 'standard_time': 7.5, 'actual_operators': 1},
                {'eolr': EOLR, 'segment': 'cutting', 'zone': 'EMMA', 'seq': 1,
                 'part_name': 'D5', 'standard_time': 10, 'actual_operators': 1}]
        s5, r5 = call(base, '/api/model/%d/ie_rows' % MID, ed, 'POST',
                      {'eolr': EOLR, 'segment': 'cutting', 'rows': ROWS, 'fault_at': 2})
        obs('A-7a/A-7d 整批存檔注入斷線 vs 不注入', 'bad', 'A-7:整批存檔被接受', s5 == 200 and r5.get('ok') is True,
            (s5, r5.get('ok'), r5.get('rolled_back'), r5.get('saved')))
        ck('A-7a ★★存到第 3 道時斷線 → 回**失敗**且 HTTP 5xx（不得回 200 假裝存好了）',
           s5 == 500 and r5.get('ok') is False and r5.get('rolled_back') is True,
           'HTTP %d／rolled_back=%r／訊息 %r' % (s5, r5.get('rolled_back'), r5.get('error')))
        fp_after, cells_after = grid_fingerprint(base, MID, mgr)
        drift = [(a, b) for a, b in zip(cells_before, cells_after) if a != b]
        ck('A-7b ★★★庫內**零殘留**：逐格指紋與斷線前**逐位元相同**（%d 格逐格比，不是比總和）'
           % len(cells_before),
           fp_after == fp_before and not drift and len(cells_after) == len(cells_before),
           '指紋 %s → %s／格數 %d→%d／漂移 %d 格%s'
           % (fp_before[:16], fp_after[:16], len(cells_before), len(cells_after),
              len(drift), ('：%s' % drift[:2]) if drift else ''))
        d2 = row_of(base, MID, mgr, 'cutting', '裁斷機', 2)
        ck('A-7c ★★前面兩道（斷線點之前）**沒有留下來** —— 這正是「一道一個交易」會漏的東西',
           d2 is None, '第 2 道實得 %r' % (d2 and d2.get('part_name')))
        # ★紅向自證：不注入斷線 → 整批四道全部落庫
        s6, r6 = call(base, '/api/model/%d/ie_rows' % MID, ed, 'POST',
                      {'eolr': EOLR, 'segment': 'cutting', 'rows': ROWS})
        obs('A-7a/A-7d 整批存檔注入斷線 vs 不注入', 'good', 'A-7:整批存檔被接受', s6 == 200 and r6.get('ok') is True,
            (s6, r6.get('ok'), r6.get('rolled_back'), r6.get('saved')))
        obs('A-7e/A-7d 整批含全形值 vs 全合法', 'good', 'A-7:整批存檔被接受', s6 == 200 and r6.get('ok') is True,
            (s6, r6.get('ok'), r6.get('rolled_back'), r6.get('saved')))
        got2 = row_of(base, MID, mgr, 'cutting', '裁斷機', 2)
        got5 = row_of(base, MID, mgr, 'cutting', 'EMMA', 1)
        ck('A-7d ★★紅向自證：不注入斷線 → **四道全部落庫**（證明 rollback 不是「永遠存不進去」）',
           s6 == 200 and r6.get('saved') == 4 and got2 and got5,
           'HTTP %d／saved=%r／第2道 %r／EMMA %r'
           % (s6, r6.get('saved'), (got2 or {}).get('part_name'), (got5 or {}).get('part_name')))
        # ★整批也要先全部驗完再寫：任一道值非法 → 一個字都不寫
        fp_v, _ = grid_fingerprint(base, MID, mgr)
        badrows = [dict(ROWS[0], actual_operators=1),
                   dict(ROWS[1], actual_operators='１２')]     # 第 2 道全形
        s7, r7 = call(base, '/api/model/%d/ie_rows' % MID, ed, 'POST',
                      {'eolr': EOLR, 'segment': 'cutting', 'rows': badrows})
        obs('A-7e/A-7d 整批含全形值 vs 全合法', 'bad', 'A-7:整批存檔被接受', s7 == 200 and r7.get('ok') is True,
            (s7, r7.get('ok'), r7.get('rolled_back'), r7.get('saved')))
        fp_v2, _ = grid_fingerprint(base, MID, mgr)
        ck('A-7e ★★整批**先全部驗完再寫**：第 2 道值非法 → 第 1 道也不准落庫，'
           '且訊息指名「第 2 道」',
           r7.get('ok') is False and '第 2 道' in (r7.get('error') or '')
           and fp_v2 == fp_v,
           'HTTP %d／訊息 %r／指紋 %s→%s'
           % (s7, r7.get('error'), fp_v[:16], fp_v2[:16]))

        # ═══ A-3 幕五 5-5：直打 API 改鎖定版 → HTTP 4xx ═══════════════════════
        print('\n-- A-3 幕五 5-5：繞過前端直打 API 改鎖定版 --')
        # ★鎖定帶 EOLR:合約是「鎖定 = 整個 Model × EOLR」(DC 1_規格/M1_IE/10_SPEC.md:4548;C-513 app.py:3312),
        #   編輯頁那顆鈕也是帶 {eolr, stage_id} 送(ie_model_edit.html:842-843)。不帶 EOLR 時 lock_model 回 ok:true
        #   但 model_ie_stage_approved 一列都沒寫(修正單 ⑥ 後寫入閘只看那張表)⇒ 實得 PUT 200、逐格漂 16 格。
        #   不帶 EOLR 那條路(ie_list.html:685 右鍵鎖定也是送 '{}')另列產品問題回報,不在本檔修。
        stl, wl = call(base, '/api/model/%d/lock' % MID, mgr, 'POST', {'note': '鎖定版', 'eolr': EOLR})
        ck('A-3a ★前提自證：manager 鎖得起來（否則下面是空測）',
           stl == 200 and wl.get('ok'), 'HTTP %d／%r' % (stl, {k: wl.get(k) for k in ('ok',)}))
        fp_lock, cells_lock = grid_fingerprint(base, MID, mgr)
        s8, w8 = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                      {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                       'actual_operators': 999})
        obs('A-3b/A-3g 鎖定中改一格 vs 解鎖後同一呼叫', 'bad', 'A-3:改格被接受', s8 == 200 and w8.get('ok') is True,
            (s8, w8.get('ok'), w8.get('locked')))
        ck('A-3b ★★★劇本 5-5 逐字：繞過前端直打 API 改鎖定版 → **HTTP 4xx，不得 200**'
           '（既有 ⑤-b 是「4xx **或** ok:false」的弱斷言，實得先前回的正是 200）',
           400 <= s8 < 500, 'HTTP %d（期望 4xx）／回應 %r' % (s8, w8.get('error')))
        ck('A-3c ★狀態碼是 409 Conflict 且 body 說得出是哪個版本鎖著',
           s8 == 409 and w8.get('locked') is True and '鎖定版' in (w8.get('error') or ''),
           'HTTP %d／locked=%r' % (s8, w8.get('locked')))
        s9, w9 = call(base, '/api/model/%d/ie_row' % MID, ed, 'DELETE',
                      {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1})
        ck('A-3d ★刪道同樣 4xx（改與刪是同一把鎖的兩條路）',
           400 <= s9 < 500 and w9.get('locked') is True, 'HTTP %d' % s9)
        s10, w10 = call(base, '/api/model/%d/ie_rows' % MID, ed, 'POST',
                        {'eolr': EOLR, 'segment': 'cutting', 'rows': ROWS})
        ck('A-3e ★★**新開的整批存檔口也要被同一把鎖擋住 4xx**'
           '（新寫入口不吃鎖 ＝ 前面兩道閘白做）',
           400 <= s10 < 500 and w10.get('locked') is True,
           'HTTP %d／locked=%r' % (s10, w10.get('locked')))
        fp_l2, cells_l2 = grid_fingerprint(base, MID, mgr)
        drift2 = [(a, b) for a, b in zip(cells_lock, cells_l2) if a != b]
        ck('A-3f ★★三次寫入嘗試後逐格 bit 不漂（%d 格逐格比）' % len(cells_lock),
           fp_l2 == fp_lock and not drift2,
           '指紋 %s → %s／漂移 %d 格' % (fp_lock[:16], fp_l2[:16], len(drift2)))
        # ★紅向自證：解鎖後同一個呼叫必須過（證明擋的是鎖不是別的東西）
        call(base, '/api/model/%d/lock' % MID, mgr, 'DELETE', {'eolr': EOLR})
        s11, w11 = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                        {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                         'actual_operators': 6})
        obs('A-3b/A-3g 鎖定中改一格 vs 解鎖後同一呼叫', 'good', 'A-3:改格被接受', s11 == 200 and w11.get('ok') is True,
            (s11, w11.get('ok'), w11.get('locked')))
        ck('A-3g ★★紅向自證：解鎖後**同一個呼叫**回 200 且真的寫進去 ＝ 6',
           s11 == 200 and w11.get('ok') and float(w11.get('actual_operators')) == 6.0,
           'HTTP %d／實得 %r' % (s11, w11.get('actual_operators')))

        # ═══ A-8 ★接線守衛：畫面**真的**走新路（否則後端綠了、員工沒被保護）═══════
        print('\n-- A-8 接線守衛：畫面真的用整批存檔＋版本戳 --')
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1900, 'height': 1000})
            pg = ctx.new_page()
            seen = []
            pg.on('request', lambda rq: seen.append((rq.method, rq.url, rq.post_data or ''))
                  if '/ie_row' in rq.url else None)
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1200)
            ac = pg.locator('tr[data-zone="裁斷機"][data-seq="1"] input.ac')
            ac.click(); ac.press('Control+a'); ac.press_sequentially('8', delay=20)
            pg.wait_for_timeout(200)
            pg.click('#btn-save'); pg.wait_for_timeout(1800)
            saved = pg.locator('#msg').inner_text()
            batch = [s for s in seen if s[0] == 'POST' and s[1].endswith('/ie_rows')]
            singles = [s for s in seen if s[0] == 'PUT' and s[1].endswith('/ie_row')]
            ck('A-8a ★★畫面存檔走的是**整批**端點：POST /ie_rows **1 次**、'
               'PUT /ie_row **0 次**（一道一個交易就是 7-5 的病灶本身）',
               len(batch) == 1 and len(singles) == 0 and '已儲存' in saved,
               'POST /ie_rows %d 次／PUT /ie_row %d 次／#msg %r'
               % (len(batch), len(singles), saved))
            ck('A-8b ★★送出的 body 裡**每一道都帶了** `base_row_version`（沒帶＝7-4 形同虛設）',
               bool(batch) and '"base_row_version"' in batch[0][2],
               'body 片段 %r' % (batch[0][2][:160] if batch else None))
            got8 = row_of(base, MID, mgr, 'cutting', '裁斷機', 1)
            ck('A-8c ★從畫面存的值真的落庫 ＝ 8（不是「沒報錯」就算）',
               got8 and float(got8.get('actual_operators') or -1) == 8.0,
               '實得 %r' % (got8 or {}).get('actual_operators'))
            ck('A-8d 全程 0 個 JS 例外', not errs, '實得 %d 個：%s' % (len(errs), errs[:2]))
            shot(pg, '整批存檔_成功')
            br.close()

    except Exception:
        # 紅向框架:中斷不再當紅向證據;照實印出、記一條紅,後面沒跑到的紅向由框架判無效
        import traceback
        traceback.print_exc()
        R.append(('中斷:測試在中途丟例外(見上方 traceback)', False))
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
    print('T-1 補七條斷言： %d 綠 / %d 紅 / %d 作廢(不計;C-505 生産目標 3 條 + C-450 送審不擋 2 條)' % (g, b, len(VOID)))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    vs = red_verdicts()
    for v in vs:
        print('  ' + v.line())
    print('紅向框架:' + RF.summary(vs) + ' / 作廢待裁 %d(不計)' % len(VOID_PAIRS))
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
