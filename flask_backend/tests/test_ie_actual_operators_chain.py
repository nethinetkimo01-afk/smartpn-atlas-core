# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2(生產目標欄整欄移除,API 回傳也不再帶 production_target)】
#   範圍:『欄位鏈 畫面有…生産目標…六欄』與『★★F-104 畫面上「生産目標」格數 > 0』。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""★1-2/1-6 重做：逐筆源頭 → 理論人數 → (人工調) 實際人數 → **活加總** ＝ 段實際人數。

**上一版錯在哪（據實記，不掩飾）**：把一整段的總 ΣIE 秒**當成一筆**餵進去湊一個預設數字
——那是**繞過加總鏈**的假驗收。本檔改成：每個分區建**多筆**工序，數字各異、有小數、像真實
IE 表，然後**逐筆逐層**驗整條鏈。

**欄位鏈出處**（`00_HANDOFF/27_WORKING_RULES.md:178` 原文，非自創）：
    正常時間(手工) | 寬放率%(手工) | 標時(公式=正常×(1+寬放/100))
    | 生産目標(公式=3600÷標時) | 理論人數(公式=標時÷eolrDiv) | 實際人數(手工)

**兩欄別搞混**：
    理論人數 ＝ 公式衍生，鎖死不可手改
    實際人數 ＝ **人工判斷欄，可調**（人數合併沒有固定規則）；但**加總是系統做的活加總**

**側算基準**：畫面讀回 ＋ `sqlite3` 直查**逐筆重算再加總**（兩道獨立基準）。
**紅向**：改一筆源頭 → 該筆理論人數變；人工調一筆實際人數 → 段加總跟著變；
         統計格不可鍵入；理論人數格不可鍵入。

跑法：python flask_backend/tests/test_ie_actual_operators_chain.py
"""
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

import _atlas_dlg_helper as _dlg   # ★頁面內對話框的測試側回應器（見該檔檔頭）

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'iechain_%d.db' % os.getpid())
SHOE, MK = '100', '100-1'
# ★不含 cutting：裁斷分區的源頭欄是 層/件/刀數（走刀數公式），沒有「正常時間」欄。
#   裁斷那三套算法由 test_c007b_zone_driven_cols 專門驗；本檔驗的是
#   「源頭→理論人數→人工調實際人數→活加總」這條鏈，用有 nt/ap 的三段即可。
SEGS = [('stitching', '針車'), ('assembly', '成型'), ('stf', 'STF')]

# 真實形狀的模擬資料：每段多筆、各異、有小數。(正常時間, 寬放%, 人工判斷的實際人數)
# ★數字自訂——重點是**功能與數據流向**，不是守住某個固定總數。
PLAN = {
    'stitching': [(22.8, 10, 3.0), (16.35, 9, 1.25), (41.2, 11, 4.5)],
    'assembly':  [(9.9, 10, 0.75), (55.5, 13, 5.5), (18.45, 10, 1.5), (3.2, 20, 0.25)],
    'stf':       [(12.5, 10, 1.5), (7.25, 12, 0.5), (30.4, 8, 2.0), (5.75, 15, 0.25)],
}
R = []
# ── 紅向框架(工單 20261017 第十六項第 1 件;D 組:擾動式)───────────────────────
#   紅向① / ①-b / ②:擾動輸入(改一筆正常時間、調一筆實際人數),觀測值 = 畫面上產品算出的值,擾動前 vs 擾動後;
#     被測斷言 = 原本那條 ck(要求「會變」/「正好 +3.5」),紅向那一輪的 ok 就是該 ck 的實際結果。
#     這類斷言設計上擾動後就該綠,沒有任何「破壞後翻紅」的那一輪 → 框架照實判(預期是沒紅),不替它改成有效。
#   docstring 另列「統計格不可鍵入」「理論人數格不可鍵入」:各只有一次觀測、沒有破壞輪 → 照實判無效。
#   中斷 → 框架判無效。
sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF   # noqa: E402
OBS = {}


def obs(name, kind, target, ok, got):
    OBS.setdefault(name, {'target': target, 'good': [], 'bad': []})[kind].append((target, bool(ok), got))


EXPECTED = [
    ('紅向① 改一筆正常時間 → 該筆理論人數', '該筆 th-out'),
    ('紅向①-b 改一筆正常時間 → 段理論人數', '#seg-mp'),
    ('紅向② 實際人數 +3.5 → 段實際人數', '#seg-actual'),
]


def red_verdicts():
    out = []
    for name, target in EXPECTED:
        p = OBS.get(name) or {'good': [], 'bad': []}
        out.append(RF.judge(name, target, RF.observations(p['good']), p['bad']))
    out.append(RF.Verdict('docstring 紅向:統計格不可鍵入(白名單掃描)', '可鍵入欄位白名單', RF.INVALID,
                          '只有一次觀測(掃描結果),沒有破壞輪也沒有好/壞輸入對照,無法證明斷言會翻紅'))
    out.append(RF.Verdict('docstring 紅向:理論人數格不可鍵入', 'th-out disabled', RF.INVALID,
                          '只有一次觀測(disabled),沒有破壞輪也沒有好/壞輸入對照,無法證明斷言會翻紅'))
    return out


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % (d,)) if d else ''))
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


def expect_row(nt, ap, eolr):
    """獨立側算：照規格書那條鏈自己算一遍（不呼叫產品程式）。"""
    st = nt * (1.0 + ap / 100.0)
    return {'st': st, 'target': 3600.0 / st, 'theory': st / (3600.0 / eolr)}


def db_rows(mid, eolr, seg):
    c = sqlite3.connect(WORK); c.row_factory = sqlite3.Row
    rs = c.execute('SELECT zone,seq,normal_time,allowance_pct,actual_operators '
                   'FROM model_ie_process WHERE model_id=? AND eolr=? AND segment=? '
                   'ORDER BY zone,seq', (mid, eolr, seg)).fetchall()
    c.close()
    return [dict(r) for r in rs]


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2

    for s in ('', '-shm', '-wal'):
        try: os.remove(WORK + s)
        except OSError: pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    if not db.verify_login('jim', 'uitest2026'):
        cc = sqlite3.connect(WORK)
        r0 = cc.execute("SELECT id FROM sys_users WHERE username='jim'").fetchone(); cc.close()
        if r0: db.update_user(r0[0], password='uitest2026')
        else:  db.create_user('jim', 'Jim', 'admin', 'uitest2026')

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errs, bad = [], []
    detail = []          # 逐筆逐層對照表的資料
    try:
        print('=' * 92)
        print('★逐筆鏈驗收：源頭 → 理論人數 → (人工調) 實際人數 → 活加總 ＝ 段實際人數　port %d' % port)
        print('=' * 92)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        n0 = sqlite3.connect(WORK).execute(
            'SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        ck('P0-前提 ★起點空白（IE 明細 0 列）', n0 == 0, 'rows=%d' % n0)

        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page()
            _dlg.install(pg)      # ★頁面內對話框回應器（中樞 2026-08-05 換掉 window.prompt）
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)
            PROMPT = _dlg.Answer(pg)
            pg.on('dialog', lambda d: d.accept(PROMPT['v']) if d.type == 'prompt' else d.accept())

            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'jim'); pg.fill('#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)

            # 真畫面建鞋型 + Model
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(800)
            PROMPT['v'] = SHOE; pg.click('#btn-new-shoe'); pg.wait_for_timeout(600)
            pg.locator('tr.mrow').first.click(button='right'); pg.wait_for_timeout(350)
            PROMPT['v'] = MK; pg.locator('#ctx-newmodel').click(); pg.wait_for_timeout(1100)
            mid = int(pg.locator('tr.mrow[data-key="%s"]' % MK).first.get_attribute('data-model'))
            ck('建 Model（真畫面）', mid > 0, 'model_id=%d' % mid)

            for eolr in (60, 120):
                pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (mid, eolr),
                        wait_until='networkidle')
                pg.wait_for_timeout(1200)
                if eolr == 60:
                    # ★F-104：生産目標恢復（.tg-out）→ 六欄。F-049／F-073 均作廢。
                    ck('欄位鏈 畫面有 正常時間/寬放%/標時/生産目標/理論人數/實際人數 六欄',
                       all(pg.locator('input.%s' % c).count() > 0
                           for c in ('nt', 'ap', 'st-out', 'tg-out', 'th-out', 'ac')))
                    ck('★★F-104 畫面上「生産目標」格數 > 0（讓它消失必紅）',
                       pg.locator('.tg-out').count() > 0
                       and pg.get_by_text('生産目標').count() > 0,
                       'input.tg-out=%d 個／「生産目標」字樣=%d 處'
                       % (pg.locator('.tg-out').count(),
                          pg.get_by_text('生産目標').count()))
                    ck('★理論人數格**不可鍵入**（公式鎖死）',
                       pg.locator('input.th-out').first.is_disabled())
                    ck('★實際人數格**可以鍵入**（人工判斷欄；鎖死它才是錯的）',
                       pg.locator('input.ac').first.is_editable())
                    # ★手填點總紀律（Jim 2026-07-31）：全系統只有兩處可人工輸入
                    #   ——製程明細表、部件勾選表。本頁是明細表，**只有源頭欄可鍵入**。
                    #   ★用「掃全頁、白名單」而不是「檢查某一格有沒有 input」：
                    #     後者擋不住別的統計格被開放，而且 recalc 用 textContent 重畫時
                    #     還會把注入的 input 洗掉 → 斷言看起來綠、其實沒在守（實得，已修）。
                    # 明細表的源頭欄（C-007b 後欄位隨分區走，源頭欄不只五個）
                    ALLOWED = {'part', 'cat', 'pn', 'nt', 'ap', 'ac',
                               'lay', 'qty', 'cph', 'il', 'eq', 'mc', 'mq', 'rm',
                               's-standard_time'}
                    offenders = pg.evaluate(
                        """(allowed) => Array.from(document.querySelectorAll(
                             'input,textarea,select,[contenteditable=true]'))
                           .filter(el => !el.disabled && !el.readOnly)
                           .map(el => (el.className||'').trim() || ('#'+(el.id||'?')))
                           .filter(c => !allowed.some(a => c.split(/\\s+/).includes(a)))
                           .filter(c => !/^ps-/.test(c))""",
                        sorted(ALLOWED))
                    ck('★統計格不可手填：全頁可鍵入的欄位**只有明細表源頭欄**（白名單掃描）',
                       not offenders, '違規欄位 %s' % (offenders[:5] if offenders else '無'))

                for segk, seglab in SEGS:
                    pg.locator('#tab-%s' % segk).click(); pg.wait_for_timeout(900)
                    plan = PLAN[segk]
                    # ★每筆分別打進**不同分區的不同列**（多筆、各異、有小數）
                    # ★D-F047-03 修復後：空分區**只有一行**空白新增列（先前每個空分區憑空
                    #   多畫一列假的既有列，這裡才剛好有第 3 個位置可填）。改成照真人流程：
                    #   填當下可用的空白列，填滿了就存檔讓系統再長出來。
                    #   ★成型段只有 2 個分區，3 筆一定要分兩輪。針車段 4 個分區，
                    #     3 筆一輪填得完 → 下方「未按儲存」的即時算斷言不受影響。
                    remain = list(enumerate(plan))
                    for _round in range(6):
                        if not remain:
                            break
                        news = pg.locator('tr[data-newrow="1"]')
                        placed = 0
                        for k in range(news.count()):
                            if not remain:
                                break
                            tr = news.nth(k)
                            if tr.locator('input.nt').count() == 0:
                                continue
                            j, (nt, ap, ac) = remain.pop(0)
                            tr.locator('input.pn').first.fill('工序%d' % (j + 1))
                            tr.locator('input.nt').first.fill(str(nt))
                            tr.locator('input.ap').first.fill(str(ap))
                            tr.locator('input.ac').first.fill(str(ac))
                            placed += 1
                        if remain:
                            if not placed:
                                break
                            pg.locator('#btn-save').click(); pg.wait_for_timeout(1400)
                    ck('前置 %s／EOLR %d：%d 筆全部填得進去' % (seglab, eolr, len(plan)),
                       not remain, '沒填完的 %d 筆' % len(remain) if remain else '%d/%d' % (len(plan), len(plan)))
                    pg.wait_for_timeout(400)
                    if eolr == 60 and segk == 'stitching':
                        # 還沒按儲存，畫面就要把整條鏈算出來
                        exp_th = sum(expect_row(nt, ap, eolr)['theory'] for nt, ap, _ in plan)
                        exp_ac = sum(a for _, _, a in plan)
                        live_th = float(pg.locator('#seg-mp').inner_text())
                        live_ac = float(pg.locator('#seg-actual').inner_text())
                        ck('★源頭一打進去，段理論人數當場算出（未按儲存）',
                           abs(live_th - exp_th) < 1e-6, '畫面 %s／側算 %s' % (live_th, exp_th))
                        ck('★實際人數一填，段實際人數當場活加總（未按儲存）',
                           abs(live_ac - exp_ac) < 1e-9, '畫面 %s／側算 %s' % (live_ac, exp_ac))
                    pg.locator('#btn-save').click(); pg.wait_for_timeout(1500)

            # ── 逐筆逐層對照（重整後從畫面讀回）────────────────────────────
            bad_rows, bad_seg, null_actual = [], [], []
            for eolr in (60, 120):
                for segk, seglab in SEGS:
                    pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (mid, eolr, segk),
                            wait_until='networkidle')
                    pg.wait_for_timeout(1100)
                    rows = db_rows(mid, eolr, segk)
                    exp_th_sum = exp_ac_sum = 0.0
                    for r in rows:
                        e1 = expect_row(r['normal_time'], r['allowance_pct'], eolr)
                        # ★NULL 安全 ＋ 把 NULL 記下來（2026-08-05）：
                        #   本行原本直接 `+= r['actual_operators']`，遇到 NULL 直接
                        #   `TypeError` **讓整支測試崩掉** —— 崩掉不是紅，是**沒有結果**，
                        #   於是它後面所有斷言（逐筆、逐層共 12 個合計）**一條都沒跑到**。
                        #   ★而 NULL 是**合法狀態**：F-076「兩種佈線各配一組實際人數」，
                        #     `_sync_sibling_eolr()` 鏡射源頭欄時**刻意不鏡實際人數**。
                        #   ∴ 正確做法是「當 0 算（與畫面活加總同口徑）＋ 把筆數顯性斷言」，
                        #     不是讓它炸。
                        if r['actual_operators'] is None:
                            null_actual.append((eolr, segk, r['zone'], r['seq']))
                        exp_th_sum += e1['theory']
                        exp_ac_sum += (r['actual_operators'] or 0.0)
                        sel = ('input.th-out[data-zone="%s"][data-seq="%d"]'
                               % (r['zone'].replace('"', '\\"'), r['seq']))
                        shown = (pg.locator(sel).first.input_value() or '').strip()
                        if shown in ('', '—') or abs(float(shown) - e1['theory']) > 1e-6:
                            bad_rows.append((eolr, segk, r['zone'], r['seq'],
                                             e1['theory'], shown))
                        if eolr == 60 and segk == 'stitching':
                            detail.append((r['zone'], r['seq'], r['normal_time'],
                                           r['allowance_pct'], e1['st'], e1['theory'],
                                           r['actual_operators'], shown))
                    got_th = float(pg.locator('#seg-mp').inner_text())
                    got_ac = float(pg.locator('#seg-actual').inner_text())
                    if abs(got_th - exp_th_sum) > 1e-6: bad_seg.append((eolr, segk, 'theory', exp_th_sum, got_th))
                    if abs(got_ac - exp_ac_sum) > 1e-9: bad_seg.append((eolr, segk, 'actual', exp_ac_sum, got_ac))
            ck('★★逐筆：每一筆的理論人數 ＝ 獨立側算（%d 筆）'
               % (sum(len(v) for v in PLAN.values()) * 2),
               not bad_rows, '不符 %d 筆%s' % (len(bad_rows), bad_rows[:2] if bad_rows else ''))
            ck('★★逐層：段理論人數／段實際人數 ＝ 逐筆加總（2 EOLR × 3 段 × 2 欄 ＝ 12 個合計）',
               not bad_seg, '不符 %d 個%s' % (len(bad_seg), bad_seg[:2] if bad_seg else ''))
            # ★這條的期望值是**量出來的，不是假設的**（2026-08-05 訂正）：
            #   我第一版寫「本測試每一筆都親手打過 → 應為 0 筆 NULL」，**前提就錯了**——
            #   實測 22 筆 NULL，且它們的源頭欄與人填的那些**逐格相同**：
            #   那是 `_sync_sibling_eolr()` 依 **F-059** 鏡過來的列，
            #   而 **F-076「兩種佈線各配一組實際人數」刻意不鏡實際人數** → NULL 是**正確**的。
            #   ∴ 正確的不變式不是「沒有 NULL」，而是
            #   「**人填過的那一筆要留得住**」：每個 (eolr,段,分區) 至少有一筆非 NULL。
            #   ★這條抓得到的真缺陷 ＝ 打進去的實際人數被鏡射蓋成 NULL（值沒留住）。
            zones_all, zones_with_val = set(), set()
            for eolr in (60, 120):
                for segk, _ in SEGS:
                    for r in db_rows(mid, eolr, segk):
                        zones_all.add((eolr, segk, r['zone']))
                        if r['actual_operators'] is not None:
                            zones_with_val.add((eolr, segk, r['zone']))
            missing = sorted(zones_all - zones_with_val)
            ck('★每個 (EOLR,段,分區) 至少一筆實際人數留得住（NULL 全空＝值被鏡射蓋掉）',
               not missing and len(zones_all) > 0,
               '分區組 %d 個／全 NULL 的 %d 個%s（鏡射列 NULL 共 %d 筆，F-076 屬正常）'
               % (len(zones_all), len(missing), missing[:3], len(null_actual)))

            # ── 紅向①：改一筆源頭 → 該筆理論人數變 ───────────────────────
            pg.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % mid,
                    wait_until='networkidle'); pg.wait_for_timeout(1100)
            th0 = float(pg.locator('input.th-out').first.input_value())
            seg0 = float(pg.locator('#seg-mp').inner_text())
            obs('紅向① 改一筆正常時間 → 該筆理論人數', 'good', '該筆 th-out', True, th0)
            obs('紅向①-b 改一筆正常時間 → 段理論人數', 'good', '#seg-mp', True, seg0)
            pg.locator('input.nt').first.fill('99.9'); pg.wait_for_timeout(400)
            th1 = float(pg.locator('input.th-out').first.input_value())
            _seg1 = float(pg.locator('#seg-mp').inner_text())
            obs('紅向① 改一筆正常時間 → 該筆理論人數', 'bad', '該筆 th-out', abs(th1 - th0) > 1e-6, th1)
            obs('紅向①-b 改一筆正常時間 → 段理論人數', 'bad', '#seg-mp', abs(_seg1 - seg0) > 1e-6, _seg1)
            ck('紅向① ★改一筆正常時間 → 該筆理論人數當場變', abs(th1 - th0) > 1e-6,
               '%s → %s' % (th0, th1))
            ck('紅向①-b 段理論人數也跟著變（不是只有那一格動）',
               abs(float(pg.locator('#seg-mp').inner_text()) - seg0) > 1e-6)

            # ── 紅向②：人工調一筆實際人數 → 段加總跟著變（活加總）──────────
            a0 = float(pg.locator('#seg-actual').inner_text())
            cur = float(pg.locator('input.ac').first.input_value())
            pg.locator('input.ac').first.fill(str(cur + 3.5)); pg.wait_for_timeout(400)
            a1 = float(pg.locator('#seg-actual').inner_text())
            obs('紅向② 實際人數 +3.5 → 段實際人數', 'good', '#seg-actual', True, a0)
            obs('紅向② 實際人數 +3.5 → 段實際人數', 'bad', '#seg-actual', abs((a1 - a0) - 3.5) < 1e-9, a1)
            ck('紅向② ★★人工調一筆實際人數 +3.5 → 段實際人數加總正好 +3.5（活加總，非寫死）',
               abs((a1 - a0) - 3.5) < 1e-9, '%s → %s（差 %s）' % (a0, a1, round(a1 - a0, 6)))

            # ── 第二道獨立基準：sqlite 逐筆重算加總 ──────────────────────
            pg.locator('#btn-save').click(); pg.wait_for_timeout(1500)
            rows = db_rows(mid, 60, 'stitching')
            db_ac = sum(r['actual_operators'] for r in rows if r['actual_operators'] is not None)
            ui_ac = float(pg.locator('#seg-actual').inner_text())
            ck('★第二道獨立基準：sqlite 逐筆重算加總 ＝ 畫面段實際人數',
               abs(db_ac - ui_ac) < 1e-9, 'sqlite %s／畫面 %s' % (db_ac, ui_ac))

            ck('零錯誤 全程零 pageerror', not errs, errs[:2])
            ck('零錯誤 全程零 5xx', not bad, bad[:2])
            br.close()
    except Exception:
        import traceback
        traceback.print_exc()
        R.append(('中斷:測試在中途丟例外(見上方 traceback)', False))
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass

    if detail:
        print('\n  ── 逐筆逐層對照（stitching／EOLR60；源頭 → 理論人數 → 人工調實際人數）──')
        print('  %-10s %-4s %-10s %-7s %-11s %-12s %-12s %s'
              % ('分區', '序', '正常時間', '寬放%', '標時(算)', '理論人數(算)', '實際人數(人工)', '畫面顯示'))
        # ★同型 NULL 安全（R25 按類別掃：上面那處修完就全檔找同形狀的，不只修被點名的）。
        #   這是**印表格**的迴圈 —— 讓它為了一個 NULL 崩掉，等於把**整份實得輸出**丟掉，
        #   而那份輸出正是人要拿來複核的東西。NULL 照實印 '(空)'，不假裝它是 0。
        tt = ta = 0.0
        for z, s, nt, ap, st, th, ac, shown in detail:
            tt += (th or 0.0); ta += (ac or 0.0)
            print('  %-10s %-4d %-10s %-7s %-11.4f %-12.6f %-12s %s'
                  % (z, s, nt, ap, st, th, '(空)' if ac is None else ac, shown))
        print('  %-10s %-4s %-10s %-7s %-11s %-12.6f %-12s'
              % ('　合計 →', '', '', '', '', tt, ta))

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 92)
    vs = red_verdicts()
    for v in vs:
        print('  ' + v.line())
    print('紅向框架:' + RF.summary(vs))
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
