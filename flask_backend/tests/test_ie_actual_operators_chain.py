# -*- coding: utf-8 -*-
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
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)
            PROMPT = {'v': ''}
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
                    # ★F-073：生産目標（input.tg-out）整欄移出 IE 表 → 六欄變**五欄**。
                    ck('欄位鏈 畫面有 正常時間/寬放%/標時/理論人數/實際人數 五欄',
                       all(pg.locator('input.%s' % c).count() > 0
                           for c in ('nt', 'ap', 'st-out', 'th-out', 'ac')))
                    ck('★F-073 畫面上「生産目標」格數 ＝ 0（加回去必紅）',
                       pg.locator('input.tg-out').count() == 0
                       and pg.get_by_text('生産目標').count() == 0,
                       'input.tg-out=%d 個／「生産目標」字樣=%d 處'
                       % (pg.locator('input.tg-out').count(),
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
            bad_rows, bad_seg = [], []
            for eolr in (60, 120):
                for segk, seglab in SEGS:
                    pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (mid, eolr, segk),
                            wait_until='networkidle')
                    pg.wait_for_timeout(1100)
                    rows = db_rows(mid, eolr, segk)
                    exp_th_sum = exp_ac_sum = 0.0
                    for r in rows:
                        e1 = expect_row(r['normal_time'], r['allowance_pct'], eolr)
                        exp_th_sum += e1['theory']; exp_ac_sum += r['actual_operators']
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

            # ── 紅向①：改一筆源頭 → 該筆理論人數變 ───────────────────────
            pg.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % mid,
                    wait_until='networkidle'); pg.wait_for_timeout(1100)
            th0 = float(pg.locator('input.th-out').first.input_value())
            seg0 = float(pg.locator('#seg-mp').inner_text())
            pg.locator('input.nt').first.fill('99.9'); pg.wait_for_timeout(400)
            th1 = float(pg.locator('input.th-out').first.input_value())
            ck('紅向① ★改一筆正常時間 → 該筆理論人數當場變', abs(th1 - th0) > 1e-6,
               '%s → %s' % (th0, th1))
            ck('紅向①-b 段理論人數也跟著變（不是只有那一格動）',
               abs(float(pg.locator('#seg-mp').inner_text()) - seg0) > 1e-6)

            # ── 紅向②：人工調一筆實際人數 → 段加總跟著變（活加總）──────────
            a0 = float(pg.locator('#seg-actual').inner_text())
            cur = float(pg.locator('input.ac').first.input_value())
            pg.locator('input.ac').first.fill(str(cur + 3.5)); pg.wait_for_timeout(400)
            a1 = float(pg.locator('#seg-actual').inner_text())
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
        tt = ta = 0.0
        for z, s, nt, ap, st, th, ac, shown in detail:
            tt += th; ta += ac
            print('  %-10s %-4d %-10s %-7s %-11.4f %-12.6f %-12s %s'
                  % (z, s, nt, ap, st, th, ac, shown))
        print('  %-10s %-4s %-10s %-7s %-11s %-12.6f %-12s'
              % ('　合計 →', '', '', '', '', tt, ta))

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
