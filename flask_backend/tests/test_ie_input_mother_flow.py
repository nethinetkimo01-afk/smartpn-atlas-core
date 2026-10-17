# -*- coding: utf-8 -*-
r"""★階段一唯一驗收：員工能正確輸入一份完整的 IE 表（母本 a→h，真畫面真鍵盤）。

**驗收鐵律（Jim 2026-08-01）**：中樞已用真實數據模擬過的整條數據流，
必須**在真實介面上被正確操作與執行**——建鞋名 → Model → 填 IE 秒 → MP 算出 →
掛 ART → 查詢顯示，每個數字流到對的位置、與中樞模擬值**逐格相同**才算過。
**禁搜字串、禁後端塞值。**

**中樞模擬值（母本，一格不可改）**
    100-1  EOLR60 → 10/11/12   EOLR120 → 15/16/17
    100-2  EOLR60 →  5/ 6/ 7   EOLR120 →  9/10/11
**要打的 IE 秒**＝ MP × (3600÷EOLR)，每段拆 4 道（權重 1:2:3:4，故各道 MP 互不相同）。

**側算基準**：畫面上讀回來的值 ＋ `sqlite3` 直查 `model_ie_process` 兩道獨立基準。
**紅向**：MP 欄不可手改（readonly/disabled）；改 IE 秒 → MP 當場重算；
         改 100-1 → 100-2 逐格 0 變動；鞋名層/ART 層無 MP 端點。

跑法：python flask_backend/tests/test_ie_input_mother_flow.py
"""
import os
import shutil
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
WORK = os.path.join(tempfile.gettempdir(), 'ieflow_%d.db' % os.getpid())
SEGS = [('cutting', '裁斷'), ('stitching', '針車'), ('assembly', '成型')]
SHOE = '100'
MOTHER = {'100-1': {60: (10, 11, 12), 120: (15, 16, 17)},
          '100-2': {60: (5, 6, 7),    120: (9, 10, 11)}}
ARTS = {'100-1': ['100-1-1', '100-1-2', '100-1-3'],
        '100-2': ['100-2-1', '100-2-2', '100-2-3']}
W = [1, 2, 3, 4]
R = []
# ── 紅向框架(工單 20261017 第十六項第 1 件;D 組:壞輸入／擾動式)──────────────
#   紅向① / ①-b:擾動(改 100-1 的 IE 秒)後看「不該動的格」—— 觀測值 = 庫裡逐筆重算的 MP,擾動前 vs 後;
#     隔離檢查的被測觀測值本來就不該變,框架照實判無效。
#   紅向②(三條):壞輸入式 —— 好輸入 = IE 秒那條路(PUT ie_row),壞輸入 = 鞋名層／ART 層／mp_derived PUT;
#     觀測值 = HTTP 碼,被測斷言 = 「這條路可寫」(200/400 視為通)。
#   docstring 也把「MP 欄不可手改」「改 IE 秒 → MP 當場重算」列為紅向:前者只有一次觀測、後者沒有擾動前基準,
#     都沒有破壞輪 → 照實判無效(不替它發明破壞)。中斷 → 框架判無效。
sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF   # noqa: E402
OBS = {}


def obs(name, kind, target, ok, got):
    OBS.setdefault(name, {'target': target, 'good': [], 'bad': []})[kind].append((target, bool(ok), got))


EXPECTED = [
    ('紅向① 改 100-1 → 100-2 六格', '100-2 六格 MP'),
    ('紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120 裁斷 MP', '100-1 EOLR120 裁斷 MP'),
    ('紅向② 鞋名層 MP 端點(壞輸入)vs IE 秒端點(好輸入)', '寫入路徑可用'),
    ('紅向② ART 層 MP 端點(壞輸入)vs IE 秒端點(好輸入)', '寫入路徑可用'),
    ('紅向② mp_derived PUT(壞輸入)vs IE 秒端點(好輸入)', '寫入路徑可用'),
]


def red_verdicts():
    out = []
    for name, target in EXPECTED:
        p = OBS.get(name) or {'good': [], 'bad': []}
        out.append(RF.judge(name, target, RF.observations(p['good']), p['bad']))
    out.append(RF.Verdict('docstring 紅向:MP 欄不可手改(c-鎖)', 'MP 欄 disabled', RF.INVALID,
                          '只有一次觀測(disabled),沒有破壞輪也沒有好/壞輸入對照,無法證明斷言會翻紅'))
    out.append(RF.Verdict('docstring 紅向:改 IE 秒 → MP 當場重算(h)', '#seg-mp 即時值', RF.INVALID,
                          '只比畫面即時值與母本常數,沒有擾動前基準也沒有破壞輪,無法證明斷言會翻紅'))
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


def secs_for(mp, eolr):
    """該段要打的各道 IE 秒（加總 = mp × 除數；各道不等，故各道 MP 互不相同）。"""
    total = mp * (3600.0 / eolr)
    return [round(total * w / sum(W), 6) for w in W]


def db_seg_mp(mid, eolr, seg):
    """第二道獨立基準：直查明細**逐筆重算再加總**（不呼叫產品程式）。

    ★不能 SUM(standard_time) 再除一次——源頭已是「正常時間+寬放%」，
      且每筆寬放率可能不同，先加總再除會算錯。
    """
    c = sqlite3.connect(WORK)
    rows = c.execute('SELECT normal_time, allowance_pct, standard_time FROM model_ie_process '
                     'WHERE model_id=? AND eolr=? AND segment=?', (mid, eolr, seg)).fetchall()
    c.close()
    div = 3600.0 / eolr
    tot, n = 0.0, 0
    for nt, ap, st in rows:
        if nt is not None:
            st = nt * (1.0 + (10.0 if ap is None else float(ap)) / 100.0)
        if st is None:
            continue
        tot += st / div; n += 1
    return tot if n else None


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
    try:
        print('=' * 80)
        print('★階段一驗收：員工輸入一份完整 IE 表（真畫面真鍵盤，從完全空白）　port %d' % port)
        print('=' * 80)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        n0 = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM model').fetchone()[0]
        n1 = sqlite3.connect(WORK).execute(
            'SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        ck('P0-前提 ★起點真的空白（model 0 列、IE 秒 0 列）', n0 == 0 and n1 == 0,
           'model=%d／ie=%d' % (n0, n1))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            _dlg.install(pg)      # ★頁面內對話框回應器（中樞 2026-08-05 換掉 window.prompt）
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)
            PROMPT = _dlg.Answer(pg)
            pg.on('dialog', lambda d: d.accept(PROMPT['v']) if d.type == 'prompt' else d.accept())

            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'jim'); pg.fill('#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)

            # 前置：用 IE 畫面的真表單把 6 顆 ART 建出來（母本 e 要掛的東西）
            pg.goto(base + '/ie', wait_until='networkidle'); pg.wait_for_timeout(1000)
            for mk, arts in ARTS.items():
                pg.click('#btn-new-model'); pg.wait_for_timeout(400)
                pg.fill('#nm-name', SHOE); pg.fill('#nm-art', ', '.join(arts))
                pg.click('text=建立'); pg.wait_for_timeout(1100)
            na = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
            ck('前置 6 顆 ART 用真表單建出來（不是後端塞）', na >= 6, 'ob_articles=%d' % na)

            # ── a. 畫面 A 真點「＋ 新增鞋型」建 100 ──────────────────────────
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(800)
            PROMPT['v'] = SHOE
            pg.click('#btn-new-shoe'); pg.wait_for_timeout(600)
            ck('a ★畫面A 真點「＋ 新增鞋型」→ 列表出現鞋型 %s' % SHOE,
               SHOE in pg.locator('#grid').inner_text())

            # ── b. 右鍵選單「在此鞋型新增 Model」建 100-1 / 100-2 ───────────
            for mk in MOTHER:
                pg.locator('tr.mrow').first.click(button='right'); pg.wait_for_timeout(350)
                ck('b-選單 右鍵開得出選單且有「在此鞋型新增 Model」',
                   pg.locator('#ctx-newmodel').count() == 1) if mk == '100-1' else None
                PROMPT['v'] = mk
                pg.locator('#ctx-newmodel').click(); pg.wait_for_timeout(1100)
            ck('b ★右鍵選單真的建出兩個 Model',
               pg.locator('tr.mrow[data-key="100-1"]').count() >= 1 and
               pg.locator('tr.mrow[data-key="100-2"]').count() >= 1)
            mids = {}
            for mk in MOTHER:
                mids[mk] = int(pg.locator('tr.mrow[data-key="%s"]' % mk).first
                               .get_attribute('data-model'))
            ck('b-前提 兩個 Model 的 id 互不相同', len(set(mids.values())) == 2, mids)

            # ── c/d. 雙擊進編輯頁，在黃底 IE 秒框真鍵入 ─────────────────────
            for mk, per in MOTHER.items():
                pg.locator('tr.mrow[data-key="%s"] td.mk' % mk).first.dblclick()  # ★入口只在 model 那一格（Jim 鐵則）
                pg.wait_for_url('**/ie-edit*', timeout=15000); pg.wait_for_timeout(1200)
                if mk == '100-1':
                    ck('c-頂部 編輯頁有 返回／鞋名·Model／EOLR 60·120／儲存',
                       pg.locator('#btn-back').count() == 1 and
                       pg.locator('#eolr-60').count() == 1 and
                       pg.locator('#eolr-120').count() == 1 and
                       pg.locator('#btn-save').count() == 1,
                       pg.locator('#ttl').inner_text())
                    ck('c-頁籤 段頁籤 裁斷／針車／成型／STF 都在',
                       all(pg.locator('#tab-%s' % s).count() == 1
                           for s in ('cutting', 'stitching', 'assembly', 'stf')))
                    ck('c-鎖 ★MP 欄是鎖死的（readonly＋disabled，員工改不了）',
                       pg.locator('input.th-out').first.is_disabled())
                for eolr, want in per.items():
                    pg.locator('#eolr-%d' % eolr).click(); pg.wait_for_timeout(900)
                    for i, (segk, seglab) in enumerate(SEGS):
                        pg.locator('#tab-%s' % segk).click(); pg.wait_for_timeout(900)
                        secs = secs_for(want[i], eolr)
                        # ★C-007b 後欄位隨分區走：cutting 沒有「正常時間」欄（手填標時／刀數公式），
                        #   stitching/assembly 才有 正常時間+寬放。各段用各段真正的源頭欄填，
                        #   母本數字不變，且仍是**分成 4 道各自輸入再加總**。
                        # ★D-F047-03 修復後：空分區**只有一行**空白新增列（先前每個空分區
                        #   憑空多畫一列假的既有列，這裡才剛好有第 3、第 4 個位置可填）。
                        #   改成照真人流程：填當下可用的空白列，填滿了就存檔讓系統再長出來。
                        #   ★成型段只有 2 個分區，4 道一定要分兩輪才填得完。
                        cls = 's-standard_time' if segk == 'cutting' else 'nt'
                        remain = list(secs)
                        for _round in range(6):
                            if not remain:
                                break
                            news = pg.locator('tr[data-newrow="1"]')
                            placed = 0
                            for k in range(news.count()):
                                if not remain:
                                    break
                                tr = news.nth(k)
                                inp = tr.locator('input.%s' % cls)
                                if inp.count() == 0:      # 該分區沒有這個源頭欄（如裁斷機走刀數公式）
                                    continue
                                inp.first.fill(str(remain.pop(0)))
                                ap = tr.locator('input.ap')
                                if ap.count():
                                    ap.first.fill('0')
                                placed += 1
                            if remain:
                                if not placed:
                                    break
                                pg.locator('#btn-save').click(); pg.wait_for_timeout(1400)
                        ck('g-%s-%s-%d 四道全部填得進去（空白新增列夠用）'
                           % (mk, segk, eolr), not remain,
                           '還沒填完的：%s' % remain if remain else '4/4 填完')
                        pg.wait_for_timeout(350)
                        if mk == '100-1' and eolr == 60 and segk == 'cutting':
                            live = pg.locator('#seg-mp').inner_text()
                            ck('h ★IE 秒一打進去，段 MP 當場算出來（還沒按儲存）',
                               abs(float(live) - want[i]) < 1e-6,
                               '畫面即時顯示 %s（母本 %s）' % (live, want[i]))
                        pg.locator('#btn-save').click(); pg.wait_for_timeout(1400)
                pg.locator('#btn-back').click()
                pg.wait_for_url('**/ie-list*', timeout=15000); pg.wait_for_timeout(900)

            # ── e. 真的掛 ART（在 /models 畫面真點）────────────────────────
            pg.goto(base + '/models', wait_until='networkidle'); pg.wait_for_timeout(1000)
            for mk, arts in ARTS.items():
                mid = mids[mk]
                for a in arts:
                    pg.locator('.model[data-model="%d"] >> text=＋掛 ART' % mid).first.click()
                    pg.wait_for_timeout(400)
                    sel = pg.locator('#asg%d select' % mid)
                    if sel.count():
                        try: sel.first.select_option(value=a)
                        except Exception: sel.first.select_option(label=a)
                    pg.locator('#asg%d >> text=掛上' % mid).first.click()
                    pg.wait_for_timeout(700)
            cnt = {mk: sqlite3.connect(WORK).execute(
                'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', (mids[mk],)).fetchone()[0]
                for mk in MOTHER}
            ck('e ★真的掛 ART：兩個 Model 各 3 顆', all(v == 3 for v in cnt.values()), cnt)

            # ── f. 回列表重整 → 從畫面逐格讀回來對中樞模擬值 ────────────────
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1400)
            screen, bad_cells = {}, []
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    tr = pg.locator('tr.mrow[data-model="%d"][data-eolr="%d"]'
                                    % (mids[mk], eolr)).first
                    tds = tr.locator('td.mp')
                    got = tuple((tds.nth(i).inner_text() or '').strip() for i in range(3))
                    screen[(mk, eolr)] = got
                    for i, w in enumerate(want):
                        if got[i] in ('', '—') or abs(float(got[i]) - w) > 1e-6:
                            bad_cells.append((mk, eolr, SEGS[i][0], w, got[i]))
            ck('f ★★列表畫面逐格對中樞模擬值：2 Model × 2 EOLR × 3 段 ＝ 12 格全同',
               not bad_cells, '不符 %d 格%s' % (len(bad_cells), bad_cells[:3] if bad_cells else ''))
            ck('f-ART ★列表同時查得到 ART（存得住、查得到）',
               all(a in pg.locator('#grid').inner_text() for mk in ARTS for a in ARTS[mk]))

            print('\n  ── 畫面實際跑出的數據流 vs 中樞模擬值（逐格）──')
            print('  %-8s %-6s %-26s %-26s %s'
                  % ('Model', 'EOLR', '中樞模擬(c/s/A)', '畫面實跑(c/s/A)', '判定'))
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    g = screen[(mk, eolr)]
                    same = all(g[i] not in ('', '—') and abs(float(g[i]) - want[i]) < 1e-6
                               for i in range(3))
                    print('  %-8s %-6d %-26s %-26s %s'
                          % (mk, eolr, '/'.join(str(x) for x in want), '/'.join(g),
                             '✅ 相同' if same else '❌ 不符'))

            db_bad = [(mk, e, s) for mk, per in MOTHER.items() for e, want in per.items()
                      for i, s in enumerate([x[0] for x in SEGS])
                      if db_seg_mp(mids[mk], e, s) is None
                      or abs(db_seg_mp(mids[mk], e, s) - want[i]) > 1e-6]
            ck('f-2 ★第二道獨立基準：直查 model_ie_process 算出來也 12 格全同',
               not db_bad, db_bad or '12 格全同')

            # ── f-3 ★取數路徑也要逐格對 ────────────────────────────────────
            #   列表畫面走 list_ie_models()，**編製表取數走 get_model_mp_derived()**——
            #   那是兩條不同的程式路徑。只驗列表的話，取數那條壞掉測試不會紅
            #   （實得：突變「各 Model 各存改成共用」時本測試仍全綠 ＝ 沒測到那條路）。
            api_bad = []
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    d = pg.evaluate(
                        """async (u) => (await fetch(u,{credentials:'same-origin'})).json()""",
                        '/api/model/%d/mp_derived?eolr=%d' % (mids[mk], eolr))
                    for i, (segk, _) in enumerate(SEGS):
                        v = d.get(segk)
                        if v is None or abs(float(v) - want[i]) > 1e-6:
                            api_bad.append((mk, eolr, segk, want[i], v))
            ck('f-3 ★★取數路徑（編製表用的 mp_derived）也 12 格逐格對中樞模擬值',
               not api_bad, '不符 %d 格%s' % (len(api_bad), api_bad[:3] if api_bad else ''))

            # ── 紅向：改 100-1 → 100-2 不動 ───────────────────────────────
            b2 = {e: tuple(db_seg_mp(mids['100-2'], e, s) for s, _ in SEGS) for e in (60, 120)}
            _b1_120 = db_seg_mp(mids['100-1'], 120, 'cutting')
            obs('紅向① 改 100-1 → 100-2 六格', 'good', '100-2 六格 MP', True, b2)
            obs('紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120 裁斷 MP', 'good', '100-1 EOLR120 裁斷 MP',
                _b1_120 is not None and abs(_b1_120 - 15) < 1e-6, _b1_120)
            pg.locator('tr.mrow[data-model="%d"][data-eolr="60"] td.mk' % mids['100-1']).first.dblclick()
            pg.wait_for_url('**/ie-edit*', timeout=15000); pg.wait_for_timeout(1200)
            pg.locator('input.s-standard_time').first.fill('1200')
            pg.locator('#btn-save').click(); pg.wait_for_timeout(1400)
            a2 = {e: tuple(db_seg_mp(mids['100-2'], e, s) for s, _ in SEGS) for e in (60, 120)}
            obs('紅向① 改 100-1 → 100-2 六格', 'bad', '100-2 六格 MP', b2 == a2, a2)
            _a1_120 = db_seg_mp(mids['100-1'], 120, 'cutting')
            obs('紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120 裁斷 MP', 'bad', '100-1 EOLR120 裁斷 MP',
                _a1_120 is not None and abs(_a1_120 - 15) < 1e-6, _a1_120)
            ck('紅向-前提 100-1 的 EOLR60 裁斷 MP 真的變了',
               abs(db_seg_mp(mids['100-1'], 60, 'cutting') - 10) > 1e-6,
               db_seg_mp(mids['100-1'], 60, 'cutting'))
            ck('紅向① ★★改 100-1 → 100-2 的 6 格逐格 0 變動（各 Model 各存各的）',
               b2 == a2, '%s → %s' % (b2, a2))
            ck('紅向①-b ★同 Model 的 EOLR120 沒被動到（EOLR 軸獨立）',
               abs(db_seg_mp(mids['100-1'], 120, 'cutting') - 15) < 1e-6,
               db_seg_mp(mids['100-1'], 120, 'cutting'))

            # ── 紅向：MP 欄無寫入路徑（在瀏覽器內帶 session 打）────────────
            def probe(url, method='PUT'):
                return pg.evaluate(
                    """async ([u,m]) => { const r = await fetch(u,{method:m,
                        headers:{'Content-Type':'application/json'},
                        body: JSON.stringify({cutting_mp:1, mp:1})}); return r.status; }""",
                    [url, method])
            okp = probe('/api/model/%d/ie_row' % mids['100-1'])
            ck('紅向②-前提 對照組：IE 秒那條路是通的（否則 404 只是伺服器壞了）',
               okp in (200, 400), 'HTTP %s' % okp)
            s1 = probe('/api/shoe_name/%s/mp' % SHOE)
            s2 = probe('/api/art/100-1-1/mp')
            s3 = probe('/api/model/%d/mp_derived' % mids['100-1'])
            for _nm, _s in (('紅向② 鞋名層 MP 端點(壞輸入)vs IE 秒端點(好輸入)', s1),
                            ('紅向② ART 層 MP 端點(壞輸入)vs IE 秒端點(好輸入)', s2),
                            ('紅向② mp_derived PUT(壞輸入)vs IE 秒端點(好輸入)', s3)):
                obs(_nm, 'good', '寫入路徑可用', okp in (200, 400), okp)
                obs(_nm, 'bad', '寫入路徑可用', _s in (200, 400), _s)
            ck('紅向② ★鞋名層改 MP 端點不存在', s1 in (404, 405), 'HTTP %s' % s1)
            ck('紅向② ★ART 層改 MP 端點不存在', s2 in (404, 405), 'HTTP %s' % s2)
            ck('紅向② ★MP（衍生）只有 GET，沒有 PUT', s3 in (404, 405), 'HTTP %s' % s3)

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

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 80)
    print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 80)
    vs = red_verdicts()
    for v in vs:
        print('  ' + v.line())
    print('紅向框架:' + RF.summary(vs))
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
