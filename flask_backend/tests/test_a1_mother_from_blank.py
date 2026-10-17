# -*- coding: utf-8 -*-
r"""★母本驗收：從【完全空白】用真滑鼠真鍵盤一筆一筆建，最後逐格對 Jim 手繪母本。

**死規則（母本明文）**：**不准用後端塞值驗**。本檔全程走真實畫面：
真開 Chromium、真點按鈕、真打字。唯一不經畫面的只有「建空庫 + 開伺服器 + 建管理員帳號」
——那是**開機**，不是**建資料**。

**母本（一格不可改）**：
    鞋名 100
      Model 100-1（ART: 100-1-1, 100-1-2, 100-1-3）
        EOLR 60  → cutting 10, stitching 11, Assembly 12
        EOLR 120 → cutting 15, stitching 16, Assembly 17
      Model 100-2（ART: 100-2-1, 100-2-2, 100-2-3）
        EOLR 60  → cutting 5,  stitching 6,  Assembly 7
        EOLR 120 → cutting 9,  stitching 10, Assembly 11

**側算基準**：填完後**重整畫面**，從**畫面上讀回來**逐格對母本；
再用 `sqlite3` 直查 `model_mp` 當第二道獨立基準（畫面與 DB 兩邊都要對得上）。

**紅向**：① 改 100-1 的一格 → 100-2 的 6 格逐格 0 變動；
② 鞋名層／ART 層改 MP → 後端根本沒有那條路（端點不存在，404/405）；
③ EOLR 軸：同 Model 的 60 與 120 是兩組不同數字。

跑法：python flask_backend/tests/test_a1_mother_from_blank.py
"""
import json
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
WORK = os.path.join(tempfile.gettempdir(), 'mother_%d.db' % os.getpid())
SEGS = ('cutting_mp', 'stitching_mp', 'assembly_mp')

SHOE = '100'
MOTHER = {
    '100-1': {60: (10, 11, 12), 120: (15, 16, 17)},
    '100-2': {60: (5, 6, 7),    120: (9, 10, 11)},
}
ARTS = {'100-1': ['100-1-1', '100-1-2', '100-1-3'],
        '100-2': ['100-2-1', '100-2-2', '100-2-3']}
R = []
# ── 紅向框架(工單 20261017 第十六項第 1 件;D 組:壞輸入／擾動式)──────────────
#   ① / ①-b:擾動(改 100-1 一格)後看「不該動的格」—— 觀測值 = 庫裡被測格擾動前 vs 擾動後;
#     這類「隔離」檢查的被測觀測值本來就不該變,框架會照實判無效(破壞沒改變被測行為)。
#   ②:壞輸入式 —— 好輸入 = Model 層 mp_eolr 端點,壞輸入 = 鞋名層／ART 層端點;觀測值 = HTTP 碼,
#     被測斷言 = 「這條路可寫 MP」(200/400 視為通)。
#   ③:沒有任何擾動或壞輸入,只比兩個庫值 → 恆等式,照實判無效。
#   中斷 → 框架判無效。
sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF   # noqa: E402
OBS = {}   # 名稱 → {'target', 'good': [...], 'bad': [...]}


def obs(name, kind, target, ok, got):
    OBS.setdefault(name, {'target': target, 'good': [], 'bad': []})[kind].append((target, bool(ok), got))


EXPECTED = [
    ('紅向① 改 100-1 → 100-2 六格', '100-2 六格'),
    ('紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120', '100-1 EOLR120'),
    ('紅向② 鞋名層 MP 端點(壞輸入)vs Model 層(好輸入)', 'MP 寫入路徑可用'),
    ('紅向② ART 層 MP 端點(壞輸入)vs Model 層(好輸入)', 'MP 寫入路徑可用'),
]


def red_verdicts():
    out = []
    for name, target in EXPECTED:
        p = OBS.get(name) or {'good': [], 'bad': []}
        out.append(RF.judge(name, target, RF.observations(p['good']), p['bad']))
    out.append(RF.Verdict('紅向③ 同 Model 的 60 與 120 是兩組不同數字', '100-2 60 vs 120', RF.INVALID,
                          '恆等式:沒有下任何破壞或壞輸入,只比兩個已存的庫值,無法證明斷言會翻紅'))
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


def raw(mid, eolr):
    c = sqlite3.connect(WORK); c.row_factory = sqlite3.Row
    r = c.execute('SELECT %s FROM model_mp WHERE model_id=? AND eolr=?'
                  % ','.join(SEGS), (mid, eolr)).fetchone()
    c.close()
    return tuple(r[s] for s in SEGS) if r else None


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
    db.init_db()                       # 空庫：只有 schema，沒有任何業務資料
    c = sqlite3.connect(WORK)
    import migrate; migrate.apply_all(c, verbose=False); c.commit(); c.close()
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
        print('=' * 78)
        print('★母本驗收：從完全空白手動建（真滑鼠真鍵盤）　port %d' % port)
        print('=' * 78)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        n0 = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM model').fetchone()[0]
        ck('P0-前提 ★起點真的是空白（model 表 0 列）', n0 == 0, 'model=%d 列' % n0)

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)
            pg.on('dialog', lambda d: d.accept())

            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'jim'); pg.fill('#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)

            # ── 前置：在 IE 畫面用真表單把 6 顆 ART 建出來（母本 e 要掛的東西）──────
            pg.goto(base + '/ie', wait_until='networkidle'); pg.wait_for_timeout(1200)
            for mk, arts in ARTS.items():
                pg.click('#btn-new-model'); pg.wait_for_timeout(400)
                pg.fill('#nm-name', SHOE)
                pg.fill('#nm-art', ', '.join(arts))
                pg.click('text=建立'); pg.wait_for_timeout(1200)
            got_arts = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
            ck('前置 ★6 顆 ART 用 IE 畫面的真表單建出來（不是後端塞）', got_arts >= 6,
               'ob_articles=%d 列' % got_arts)

            # ── a. 真點「＋ 新增鞋型」建 100 ────────────────────────────────────
            pg.goto(base + '/models', wait_until='networkidle'); pg.wait_for_timeout(900)
            pg.fill('#nShoe', SHOE)
            pg.click('#btn-add-shoe'); pg.wait_for_timeout(500)
            ck('a 真點「＋ 新增鞋型」→ 畫面出現鞋型 %s' % SHOE,
               pg.locator('.shoe[data-shoe="%s"]' % SHOE).count() >= 1)

            # ── b. 真點「＋ 新增 Model」建 100-1、100-2 ────────────────────────
            for mk in MOTHER:
                pg.locator('.shoe[data-shoe="%s"] >> text=＋ 新增 Model' % SHOE).first.click()
                pg.wait_for_timeout(300)
                pg.fill('#nmk-%s' % SHOE, mk)
                pg.locator('text=建立').last.click()
                pg.wait_for_timeout(1000)
            ck('b 真點「＋ 新增 Model」建出兩個 Model',
               pg.locator('.model[data-key="100-1"]').count() == 1 and
               pg.locator('.model[data-key="100-2"]').count() == 1)

            def mid_of(mk):
                return int(pg.locator('.model[data-key="%s"]' % mk).first.get_attribute('data-model'))
            ids = {mk: mid_of(mk) for mk in MOTHER}
            ck('b-前提 兩個 Model 的 id 互不相同（否則下面在測同一顆）',
               len(set(ids.values())) == 2, ids)

            # ── c/d. 真點 Model 上的「✎ 編輯 MP」→ 填 60 與 120 兩組 ──────────
            for mk, per in MOTHER.items():
                mid = ids[mk]
                # ★編輯鈕在 Model 上：不按它，格子是鎖的
                locked = pg.locator('input.mp-e[data-model="%d"]' % mid).first.is_disabled()
                ck('c-鎖 %s 未按編輯鈕前，MP 格子是鎖住的' % mk, locked)
                pg.locator('.btn-edit-mp[data-model="%d"]' % mid).click()
                pg.wait_for_timeout(300)
                for eolr, (cu, st, asm) in per.items():
                    for seg, val in zip(SEGS, (cu, st, asm)):
                        pg.locator('input.mp-e[data-model="%d"][data-eolr="%d"][data-seg="%s"]'
                                   % (mid, eolr, seg)).fill(str(val))
                    pg.locator('.btn-save-mp[data-model="%d"][data-eolr="%d"]' % (mid, eolr)).click()
                    pg.wait_for_timeout(900)
                    pg.locator('.btn-edit-mp[data-model="%d"]' % mid).click()   # 重載後重新解鎖
                    pg.wait_for_timeout(300)
            ck('c/d 兩個 Model × 兩個 EOLR 都填完並按存', True, '（逐格對母本見下）')

            # ── e. 真的掛 ART ────────────────────────────────────────────────
            for mk, arts in ARTS.items():
                mid = ids[mk]
                for a in arts:
                    pg.locator('.model[data-model="%d"] >> text=＋掛 ART' % mid).first.click()
                    pg.wait_for_timeout(400)
                    sel = pg.locator('#asg%d select' % mid)
                    if sel.count():
                        sel.first.select_option(label=a) if a in sel.first.inner_text() else \
                            sel.first.select_option(value=a)
                    pg.locator('#asg%d >> text=掛上' % mid).first.click()
                    pg.wait_for_timeout(700)
            cnt = {mk: sqlite3.connect(WORK).execute(
                'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', (ids[mk],)).fetchone()[0]
                for mk in MOTHER}
            ck('e ★真的掛 ART：兩個 Model 各掛到 3 顆', all(v == 3 for v in cnt.values()), cnt)

            # ── f. 重整 → 從畫面逐格讀回來對母本 ──────────────────────────────
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1400)
            screen, bad_cells = {}, []
            for mk, per in MOTHER.items():
                mid = ids[mk]
                for eolr, want in per.items():
                    got = tuple((pg.locator(
                        'input.mp-e[data-model="%d"][data-eolr="%d"][data-seg="%s"]'
                        % (mid, eolr, s)).input_value() or '').strip() for s in SEGS)
                    screen[(mk, eolr)] = got
                    for i, w in enumerate(want):
                        if got[i] == '' or float(got[i]) != float(w):
                            bad_cells.append((mk, eolr, SEGS[i], w, got[i]))
            ck('f ★★重整後【畫面】逐格對母本：2 Model × 2 EOLR × 3 段 ＝ 12 格全部相同',
               not bad_cells, '不符 %d 格%s' % (len(bad_cells), bad_cells[:3] if bad_cells else ''))
            print('\n  ── 從空白手動建出來的成品 vs 母本（逐格）──')
            print('  %-8s %-6s %-22s %-22s %s' % ('Model', 'EOLR', '母本(c/s/A)', '成品畫面(c/s/A)', '判定'))
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    g = screen[(mk, eolr)]
                    same = all(g[i] != '' and float(g[i]) == float(want[i]) for i in range(3))
                    print('  %-8s %-6d %-22s %-22s %s'
                          % (mk, eolr, '/'.join(str(x) for x in want), '/'.join(g),
                             '✅ 相同' if same else '❌ 不符'))

            db_bad = [(mk, e) for mk, per in MOTHER.items() for e, want in per.items()
                      if raw(ids[mk], e) != tuple(float(x) for x in want)]
            ck('f-2 ★第二道獨立基準：直查 model_mp 也逐格相同（畫面與 DB 兩邊都對得上）',
               not db_bad, db_bad or '12 格全同')

            # ── 紅向① 改 100-1 一格 → 100-2 六格 0 變動 ─────────────────────
            before2 = {e: raw(ids['100-2'], e) for e in (60, 120)}
            before1_120 = raw(ids['100-1'], 120)
            obs('紅向① 改 100-1 → 100-2 六格', 'good', '100-2 六格', True, before2)
            obs('紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120', 'good', '100-1 EOLR120',
                before1_120 == (15.0, 16.0, 17.0), before1_120)
            pg.locator('.btn-edit-mp[data-model="%d"]' % ids['100-1']).click(); pg.wait_for_timeout(300)
            pg.locator('input.mp-e[data-model="%d"][data-eolr="60"][data-seg="cutting_mp"]'
                       % ids['100-1']).fill('88')
            pg.locator('.btn-save-mp[data-model="%d"][data-eolr="60"]' % ids['100-1']).click()
            pg.wait_for_timeout(900)
            ck('紅向①-前提 100-1 的 EOLR60 cutting 真的變成 88',
               raw(ids['100-1'], 60)[0] == 88.0, raw(ids['100-1'], 60))
            after2 = {e: raw(ids['100-2'], e) for e in (60, 120)}
            obs('紅向① 改 100-1 → 100-2 六格', 'bad', '100-2 六格', before2 == after2, after2)
            _a1_120 = raw(ids['100-1'], 120)
            obs('紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120', 'bad', '100-1 EOLR120',
                _a1_120 == (15.0, 16.0, 17.0), _a1_120)
            ck('紅向① ★★改 100-1 → 100-2 的 6 格逐格 0 變動（Model 軸獨立）',
               before2 == after2, '%s → %s' % (before2, after2))
            ck('紅向①-b ★同 Model 的另一個 EOLR 沒被動到（EOLR 軸獨立）',
               raw(ids['100-1'], 120) == (15.0, 16.0, 17.0), raw(ids['100-1'], 120))

            ck('紅向③ ★同 Model 的 60 與 120 是兩組不同數字',
               raw(ids['100-2'], 60) != raw(ids['100-2'], 120),
               '60=%s／120=%s' % (raw(ids['100-2'], 60), raw(ids['100-2'], 120)))

            # ── 紅向② 鞋名層／ART 層改 MP：後端根本沒有那條路 ──────────────────
            #   ★一定要**在瀏覽器裡**打（帶著 session）：用 urllib 從外面打會拿到 401，
            #     而 401 分不出「端點不存在」與「沒登入」——那樣的斷言等於沒在測（坑#2）。
            def probe(url):
                return pg.evaluate(
                    """async (u) => { const r = await fetch(u, {method:'PUT',
                         headers:{'Content-Type':'application/json'},
                         body: JSON.stringify({cutting_mp: 1})}); return r.status; }""", url)
            ok_ep = probe('/api/model/%d/mp_eolr' % ids['100-1'])
            ck('紅向②-前提 ★對照組：Model 層那條路是**通的**（否則下面 404 可能只是伺服器壞了）',
               ok_ep in (200, 400), 'HTTP %s' % ok_ep)
            s1 = probe('/api/shoe_name/%s/mp' % SHOE)
            s2 = probe('/api/art/100-1-1/mp')
            for _nm, _s in (('紅向② 鞋名層 MP 端點(壞輸入)vs Model 層(好輸入)', s1),
                            ('紅向② ART 層 MP 端點(壞輸入)vs Model 層(好輸入)', s2)):
                obs(_nm, 'good', 'MP 寫入路徑可用', ok_ep in (200, 400), ok_ep)
                obs(_nm, 'bad', 'MP 寫入路徑可用', _s in (200, 400), _s)
            ck('紅向② ★鞋名層改 MP 的端點**不存在**（不是把按鈕藏起來）',
               s1 in (404, 405), 'HTTP %s' % s1)
            ck('紅向② ★ART 層改 MP 的端點**不存在**', s2 in (404, 405), 'HTTP %s' % s2)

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
    print('\n' + '=' * 78)
    print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 78)
    vs = red_verdicts()
    for v in vs:
        print('  ' + v.line())
    print('紅向框架:' + RF.summary(vs))
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
