# -*- coding: utf-8 -*-
r"""中樞裁定②：【編製表取到的段人數 ＝ IE 表畫面上的段實際人數合計】—— 真畫面實測。

**病（129 真庫實得，非紙上）**：合併之後**人數只寫在群組上**（`ie_process_group.headcount`），
被合併各列的 `actual_operators` 是 **NULL**。畫面 `calcZoneTotals()` 對每個群只計一次 headcount；
編製表 `zone_actual()` 逐列加 `act or 0` → **整個合併群組算成 0**。
逐筆實據（header=36 電腦針車）：pid 34403/34404/34441 的 act 全是 None，
群 g151 headcount=9.50 → **畫面 9.50 ／ 編製表 0.00**。

**定因**：H1（讀不同表）不成立——兩邊都讀 `ie_process`；
        H2（合併處理不同）**成立且是唯一成因**（`(std>0 OR act>0)` 那條 WHERE 貢獻 +0.00）；
        H3（鎖定版過濾）成立但非成因（只是讓編製表看得到的列少）。

**修法**：下游服從上游 —— `zone_actual()` 改吃 `zone_actual_merged()`，
        它是 `ie_cell_detail.html::calcZoneTotals()` 的**逐條鏡像**，不是另一套算法。

驗（真畫面 + 逐格對）：
  C-0 前提：合併列的 actual_operators 真的是 NULL（否則本檔測不出任何東西）
  C-1 ★IE 表畫面（Playwright 真渲染）分區總計「實際人數」＝ 群 headcount ＋ 未合併列
  C-2 ★編製表取到的針車人數 ＝ **同一個數**
  C-3 ★★改一筆合併 → 畫面總計變 → 編製表同步變（逐格對）
  C-4 對照組：修前的舊算法會給出不同的數（證明本檔測得出這個病）
  C-5 合併後【理論人數】不受影響（合併只動實際人數那一欄）
  C-6 M032 的 post 欄群在舊 ART 層沒有 `_act`（∴ 改不到合併），真畫面確認合併鈕仍在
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
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'qbmerge_%d.db' % os.getpid())
R = []
SHOT_N = [400]
EOLR = 120
ZONE = '電腦針車'          # ★ database.py STITCH_ZONES 的成員，編製表真的會取它的實際人數
SEG = 'stitching'
ART = 'QB-ART-1'
LEAN = 'QB-LEAN-1'
HC1, HC2 = 9.5, 4.0        # 合併人數：原值 → 改後
SOLO_ACT = 2.0             # 一道未合併的，填自己的實際人數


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
    return p


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'qbpass2026')

    NOW = '2026-08-04 00:00:00'
    conn = sqlite3.connect(WORK)
    cur = conn.cursor()
    cur.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
                "VALUES (?,?,?,?,?)", ('QB-SHOE', EOLR, 1, NOW, NOW))
    hid = cur.lastrowid
    cur.execute("INSERT INTO ob_articles (header_id, art) VALUES (?,?)", (hid, ART))
    # ★鎖定版：編製表只讀 is_approved=1 的 stage（database.py::_locked_stage_clause）
    cur.execute("INSERT INTO ie_stage (header_id, stage_name, is_approved) VALUES (?,?,1)",
                (hid, 'v1'))
    sid = cur.lastrowid
    # 三道要被合併的（實際人數刻意留 NULL —— 這正是 129 真庫的樣子），一道不合併
    pids = []
    for seq, st in ((1, 82.83), (2, 95.81), (3, 107.36)):
        cur.execute("INSERT INTO ie_process (header_id, art, segment, zone, stage, seq, "
                    "standard_time, actual_operators, stage_id) VALUES (?,?,?,?,1,?,?,NULL,?)",
                    (hid, ART, SEG, ZONE, seq, st, sid))
        pids.append(cur.lastrowid)
    cur.execute("INSERT INTO ie_process (header_id, art, segment, zone, stage, seq, "
                "standard_time, actual_operators, stage_id) VALUES (?,?,?,?,1,?,?,?,?)",
                (hid, ART, SEG, ZONE, 4, 50.0, SOLO_ACT, sid))
    solo = cur.lastrowid
    # 編製表需要的訂單與 EOLR 設定
    cur.execute("INSERT INTO ds04_orders (dept, lean, model_name, art, qty, created_at) "
                "VALUES (?,?,?,?,?,?)", ('QB-DEPT', LEAN, 'QB-SHOE', ART, 1000, NOW))
    cur.execute("INSERT INTO lean_eolr_settings (lean, month, eolr, updated_at) "
                "VALUES (?,?,?,?)", (LEAN, '2026-06', EOLR, NOW))
    conn.commit(); conn.close()

    r = db.save_ie_process_group(hid, SEG, ZONE, sid, pids, HC1)
    return db, hid, sid, pids, solo, r


def bianche_stitch(db, month='2026-06'):
    """編製表取到的針車人數（該 lean 那一列）。"""
    d = db.get_bianche_data(month)
    for row in d.get('rows', d.get('results', [])) or []:
        if row.get('art') == ART or row.get('lean') == LEAN:
            for k in ('stitching_lg', 'stch_lg', '针车标准人数', 'stitching'):
                if k in row and row[k] is not None:
                    return float(row[k]), row
    return None, d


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
    db, HID, SID, PIDS, SOLO, gres = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 100)
    print('裁定②：編製表取到的段人數 ＝ IE 表畫面段實際人數合計　port %d  header=%d' % (port, HID))
    print('=' * 100)
    try:
        ck('C-0a 隔離 serve.py 起得來', wait_health(base), base)
        ck('C-0b 前提：合併建得起來', gres.get('ok') is True, str(gres))
        cc = sqlite3.connect(WORK)
        acts = [r[0] for r in cc.execute(
            'SELECT actual_operators FROM ie_process WHERE id IN (%s)'
            % ','.join('?' * len(PIDS)), PIDS)]
        gcnt = cc.execute('SELECT COUNT(*) FROM ie_process_group WHERE header_id=?',
                          (HID,)).fetchone()[0]
        cc.close()
        ck('C-0c ★前提：被合併三道的 actual_operators 真的是 NULL（否則本檔是空測）',
           all(a is None for a in acts) and gcnt == 1,
           'act=%r／群數=%d' % (acts, gcnt))

        EXP1 = HC1 + SOLO_ACT          # 9.5 + 2.0 = 11.5
        # ── C-2 編製表 ──
        b1, raw1 = bianche_stitch(db)
        ck('C-2 ★編製表取到的針車人數 ＝ %s（合併群只計一次 %s ＋ 未合併 %s）'
           % (EXP1, HC1, SOLO_ACT),
           b1 is not None and abs(b1 - EXP1) < 1e-9, '實得 %r' % b1)

        # ── C-4 對照組：舊算法（逐列加 act）會給出不同的數 ──
        cc = sqlite3.connect(WORK)
        old = sum((r[0] or 0) for r in cc.execute(
            "SELECT actual_operators FROM ie_process WHERE header_id=? AND zone=? "
            "AND (flag IS NULL OR flag!='deleted')", (HID, ZONE)))
        cc.close()
        ck('C-4 ★對照組：修前的舊算法（逐列加 act）＝ %s ≠ %s（證明本檔測得出這個病）'
           % (old, EXP1), abs(float(old) - EXP1) > 1e-9,
           '舊算法實得 %s（合併三道是 NULL→0，只剩未合併那道 %s）' % (old, SOLO_ACT))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1900, 'height': 1100})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'mgr'); pg.fill('#password', 'qbpass2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            pg.goto(base + '/ie/%d/detail?segment=%s' % (HID, SEG), wait_until='networkidle')
            pg.wait_for_timeout(2000)

            def screen_actual():
                el = pg.locator('tr.zone-total-row[data-total-zone="%s"] td.zt-actual' % ZONE)
                if el.count() == 0:
                    return None
                t = el.first.inner_text().strip()
                try:
                    return float(t)
                except ValueError:
                    return None

            s1 = screen_actual()
            ck('C-1 ★★IE 表畫面分區總計「實際人數」＝ %s（真渲染，非後端算給它的）' % EXP1,
               s1 is not None and abs(s1 - EXP1) < 1e-9, '畫面實得 %r' % s1)
            ck('C-3a ★★兩邊逐格相等：畫面 %r ＝ 編製表 %r' % (s1, b1),
               s1 is not None and b1 is not None and abs(s1 - b1) < 1e-9,
               '畫面=%r 編製表=%r' % (s1, b1))
            # C-6 合併 UI 在真畫面上還在（M032 之後）
            nmerge = pg.locator('button.cut-merge-btn').count()
            nspan = pg.locator('td[rowspan]').count()
            ck('C-6a ★M032 之後合併 UI 仍在真畫面上（「合」鈕數 > 0）', nmerge > 0,
               '「合」鈕 %d 個／rowspan 合併格 %d 個' % (nmerge, nspan))
            shot(pg, 'qb_合併_修前後_IE表段合計%s' % EXP1)

            # ── C-5 理論人數不受合併影響 ──
            th = pg.locator('tr.zone-total-row[data-total-zone="%s"] td.zt-theory' % ZONE)
            th_v = float(th.first.inner_text().strip()) if th.count() else None
            exp_th = (82.83 + 95.81 + 107.36 + 50.0) / (3600.0 / EOLR)
            ck('C-5 ★合併不影響【理論人數】：分區理論 ＝ Σ標時÷(3600÷EOLR) ＝ %.4f' % exp_th,
               th_v is not None and abs(th_v - exp_th) < 0.01, '畫面實得 %r' % th_v)

            # ══ C-3 改一筆合併 → 兩邊同步變 ══
            print('\n-- C-3 ★改一筆合併人數 %s → %s，看兩邊是否同步變 --' % (HC1, HC2))
            gid = sqlite3.connect(WORK).execute(
                'SELECT id FROM ie_process_group WHERE header_id=?', (HID,)).fetchone()[0]
            r = pg.evaluate("""async ([gid, hc]) => {
                const r = await fetch('/api/ie/cell/update_group', {method:'POST',
                    headers:{'Content-Type':'application/json'},
                    body: JSON.stringify({group_id: gid, headcount: hc})});
                return {s: r.status, j: await r.json()};
            }""", [gid, HC2])
            ck('C-3b 改合併人數的 API 回 200', r['s'] == 200, str(r))
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(2000)

            EXP2 = HC2 + SOLO_ACT       # 4.0 + 2.0 = 6.0
            s2 = screen_actual()
            ck('C-3c ★IE 表畫面段合計跟著變成 %s' % EXP2,
               s2 is not None and abs(s2 - EXP2) < 1e-9, '畫面實得 %r' % s2)
            b2, _ = bianche_stitch(db)
            ck('C-3d ★★編製表取到的值**同步**變成 %s' % EXP2,
               b2 is not None and abs(b2 - EXP2) < 1e-9, '編製表實得 %r' % b2)
            ck('C-3e ★★改後兩邊仍逐格相等：畫面 %r ＝ 編製表 %r' % (s2, b2),
               s2 is not None and b2 is not None and abs(s2 - b2) < 1e-9,
               '畫面=%r 編製表=%r' % (s2, b2))
            ck('C-3f ★變化量一致：畫面 Δ=%s ／ 編製表 Δ=%s ／ 期望 Δ=%s'
               % (None if (s1 is None or s2 is None) else round(s2 - s1, 6),
                  None if (b1 is None or b2 is None) else round(b2 - b1, 6),
                  round(HC2 - HC1, 6)),
               None not in (s1, s2, b1, b2)
               and abs((s2 - s1) - (HC2 - HC1)) < 1e-9
               and abs((b2 - b1) - (HC2 - HC1)) < 1e-9)
            shot(pg, 'qb_合併改成%s_兩邊同步' % HC2)
            ck('C-7 全程 0 個 JS 例外', not errs,
               ('例外：' + '／'.join(errs[:3])) if errs else '0 個')
            br.close()

        # ── C-6b M032 的 post 欄群在舊 ART 層沒有 _act ──
        cc = sqlite3.connect(WORK)
        cols = [r[1] for r in cc.execute('PRAGMA table_info(ie_process)')]
        cc.close()
        post_act = [c for c in cols if c.startswith('post_') and c.endswith('_act')]
        ck('C-6b ★舊 ART 層 ie_process 沒有 post_*_act 欄 ∴ M032 結構上碰不到合併',
           not post_act, 'post_*_act 實得 %r；post_* 共 %d 欄'
           % (post_act, len([c for c in cols if c.startswith('post_')])))
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 100)
    print('裁定② 合併跨層自洽結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 100)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
