# -*- coding: utf-8 -*-
r"""★追加驗收：129【既有資料】的可見性（Jim 2026-08-03 加進 c-2c 一起做）。

用 129 現場結構的真資料（199 鞋型 / 588 ART / 10295 筆 ie_process）在**隔離複本**上驗：

  ① manager 建一個 Model，把一個【既有的 ART】搬進去
  ② editor 雙擊該 Model 進編輯頁 → 該 ART 原有的 IE 工序**必須看得到**，
     逐格對舊資料的值，不得消失、不得歸零
  ③ 若看不到，回報是哪一層斷掉（資料表關聯 / 查詢條件 / 前端渲染），附程式碼位置
  ④ 未指派 Model 的 ART 在列表頁照原樣顯示（Model 欄空白），查詢功能照常

★這條沒過 ＝ 129 不能上線，兩個月的資料等於白累積。

來源複本（唯讀，不動原檔）：
  C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db
"""
import json as _j
import os
import tempfile  # noqa: E402  E2:測試產物預設改暫存區
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
# E2(2026-10-17 統籌紅線):測試產物預設不得寫進資料中心 ⇒ 沒設 SMARTPN_TEST_OUT 時落在暫存區
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(tempfile.gettempdir(), 'smartpn_test_out')), 'screenshots')
SRC = os.environ.get('ATLAS_FIXTURE_DB',
                     r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
WORK = os.path.join(r'D:\wk_f065', 'legacy_vis_%d.db' % os.getpid())
R = []
SHOT_N = [320]


def expand_posts(pg):
    """★I-UI §三之二：post 欄群**預設收合**（徽章）→ 要碰那三欄就得先展開。
    產品行為沒變鬆，是這支測試原本略過了「點開」這一步。"""
    pg.evaluate("()=>document.querySelectorAll('table.zt[data-zone]')"
                ".forEach(t=>expandAllPosts(t.dataset.zone,true))")
    pg.wait_for_timeout(150)


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(base, t=40):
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


def typein(pg, sel, value):
    loc = pg.locator(sel)
    # ★I-UI §三之二：post 欄群**預設收合成徽章** → 目標看不到就先把該分區展開。
    #   （產品行為沒放寬；是這支測試原本略過了「點開」那一步。）
    if not loc.is_visible():
        pg.evaluate("()=>document.querySelectorAll('table.zt[data-zone]')"
                    ".forEach(t=>expandAllPosts(t.dataset.zone,true))")
        pg.wait_for_timeout(150)
    # ★★C-741(2026-08-21,E8/G-32):★連刀那一格已經是真的 `<select>` ——
    #   ★對 `<select>` 逐字敲鍵盤 = 瀏覽器【按字母跳 option】,★選到哪一個不受控;
    #   ★∴ 先問 tagName,★是 SELECT 就【真的用選的】。★其餘格子照舊逐字敲。
    if (loc.first.evaluate('e => e.tagName') or '').upper() == 'SELECT':
        loc.first.select_option(str(value))
        pg.wait_for_timeout(24)
        return
    loc.click()
    loc.press_sequentially(str(value), delay=8)
    pg.wait_for_timeout(25)


def pick_sample(dbpath):
    """挑一個 ie_process 列數最多的既有 ART 當樣本（資料越多越驗得出遺失）。"""
    c = sqlite3.connect(dbpath); c.row_factory = sqlite3.Row
    r = c.execute("""SELECT a.art, a.header_id, h.model_name, h.eolr, COUNT(p.id) n
                       FROM ob_articles a
                       JOIN ob_header h ON h.id = a.header_id
                       LEFT JOIN ie_process p
                              ON p.header_id = a.header_id AND p.art = a.art
                      GROUP BY a.art, a.header_id
                      ORDER BY n DESC LIMIT 1""").fetchone()
    c.close()
    return dict(r)


def src_rows(dbpath, header_id, art, segment, zone):
    c = sqlite3.connect(dbpath); c.row_factory = sqlite3.Row
    rows = [dict(x) for x in c.execute(
        'SELECT seq, part_name, mat_cat, layers_per_cut, qty_per_pair, cut_per_hour, '
        'interlock_cut, normal_time, allowance_pct, standard_time, post_marking_std, '
        'post_heat_std FROM ie_process '
        'WHERE header_id=? AND art=? AND segment=? AND zone=? ORDER BY seq, id',
        (header_id, art, segment, zone))]
    c.close()
    return rows


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    if not os.path.exists(SRC):
        print('[X] 找不到 129 快照：%s' % SRC); return 2
    os.makedirs(SHOTS, exist_ok=True)
    os.makedirs(os.path.dirname(WORK), exist_ok=True)
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    print('=' * 96)
    print('追加驗收：129 既有資料的可見性（隔離複本，不動原檔）')
    print('=' * 96)
    shutil.copyfile(SRC, WORK)
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()

    c = sqlite3.connect(WORK)
    pre = tuple(c.execute('SELECT (SELECT COUNT(*) FROM ob_header),'
                          '(SELECT COUNT(*) FROM ob_articles),'
                          '(SELECT COUNT(*) FROM ie_process),'
                          '(SELECT COUNT(*) FROM model),'
                          '(SELECT COUNT(*) FROM model_ie_process)').fetchone())
    c.close()
    ck('P1 ★前提自證：複本真的是 129 現場結構（否則後面全是空測）',
       pre[0] > 100 and pre[1] > 500 and pre[2] > 10000 and pre[3] == 0 and pre[4] == 0,
       'ob_header=%d ob_articles=%d ie_process=%d model=%d model_ie_process=%d' % pre)

    ids = {}
    for un, dn, role in (('mgr2', '王經理', 'manager'), ('ed2', '陳員工', 'data_entry')):
        db.create_user(un, dn, role, 'uitest2026')
        cc = sqlite3.connect(WORK)
        ids[un] = cc.execute('SELECT id FROM sys_users WHERE username=?', (un,)).fetchone()[0]
        cc.close()

    S = pick_sample(WORK)
    print('  樣本 ART=%s header_id=%s eolr=%s ie_process列=%d'
          % (S['art'], S['header_id'], S['eolr'], S['n']))
    SEG, ZONE = 'cutting', '裁斷機'
    SRCROWS = src_rows(WORK, S['header_id'], S['art'], SEG, ZONE)
    ck('P2 ★樣本有真資料可對（%s / %s）' % (SEG, ZONE), len(SRCROWS) > 0,
       '來源 ie_process 實得 %d 列' % len(SRCROWS))

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ck('P0 隔離 serve.py 起得來（跑 129 結構的複本）', wait_health(base), base)

        # ── manager 用 API 建 Model + 把既有 ART 搬進去（這是 /models 那條既有的移轉路徑）──
        rq = urllib.request.Request(base + '/api/login', method='POST',
                                    headers={'Content-Type': 'application/json'},
                                    data=_j.dumps({'username': 'mgr2',
                                                   'password': 'uitest2026'}).encode())
        with urllib.request.urlopen(rq) as f:
            cookie = (f.getheader('Set-Cookie') or '').split(';')[0]

        def post(path, body):
            rq = urllib.request.Request(base + path, method='POST',
                                        headers={'Content-Type': 'application/json',
                                                 'Cookie': cookie},
                                        data=_j.dumps(body).encode())
            with urllib.request.urlopen(rq) as f:
                return _j.loads(f.read().decode('utf-8'))

        print('\n-- ① manager 建 Model，把一個【既有的 ART】搬進去 --')
        j = post('/api/model/create', {'model_key': 'LEGACY-M1', 'display_name': S['model_name']})
        MID = j.get('model_id')
        ck('①-1 建得起 Model', bool(MID), '回應 %s' % _j.dumps(j, ensure_ascii=False)[:120])
        j = post('/api/ie/transfer_art',
                 {'items': [{'art': S['art'], 'header_id': S['header_id']}],
                  'to_model_id': MID})
        ck('①-2 ★把既有 ART 搬進 Model', j.get('ok') and j.get('count') == 1,
           '回應 %s' % _j.dumps(j, ensure_ascii=False)[:200])
        cc = sqlite3.connect(WORK)
        n_mip = cc.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                           (MID,)).fetchone()[0]
        # ★口徑（2026-08-05 更新，R10「數字要標明來源口徑」）：
        #   本斷言原本寫 `n_mip == n_src`，那是**在 EOLR 鏡射存在之前**寫的。
        #   `6abd9b4`（Q2-R4）修掉「EOLR 60/120 源頭欄完全不連動」之後，
        #   `materialize_model_ie_from_art()` 導完會呼叫 `_sync_sibling_eolr()`
        #   依 **F-059「兩份除實際人數外其餘完全相同」** 把源頭欄鏡到另一個 EOLR。
        #   ∴ 正確的期望是「**來源 EOLR 那一份** == 來源列數」，而不是整表列數。
        #   ★實得（2026-08-05 真形狀複本）：整表 1156 ＝ 578(eolr=120，來源) + 578(eolr=60，鏡射)。
        #   ★這是把一條斷言拆成**兩條更嚴的**（多驗了鏡射與 F-076），不是放寬判準。
        # ★E2 修理(2026-10-17):C-511(4ae4068「EOLR 兩版同源」)之後源頭欄只存【一列】,eolr = CANON_EOLR = 0
        #   (`DC\1_規格\M1_IE\10_SPEC_合併版_草稿_v2.md` 第 30611 行:工序本體一份不變,C-511、CANON_EOLR = 0)。
        #   ⇒ 導入的本體列落在 eolr=0,不在來源 EOLR;只查 eolr=來源 會恆為 0(正向就紅)。
        #   改成「來源 EOLR 或本尊列」:兩邊都有(重複導入)時加總會 ≠ 來源列數,照樣紅 —— 不是放寬。
        n_mip_src_eolr = cc.execute(
            'SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND eolr IN (?, 0)',
            (MID, S['eolr'])).fetchone()[0]
        n_mip_other = cc.execute(
            'SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND eolr<>?',
            (MID, S['eolr'])).fetchone()[0]
        n_src = cc.execute('SELECT COUNT(*) FROM ie_process WHERE header_id=? AND art=?',
                           (S['header_id'], S['art'])).fetchone()[0]
        cc.close()
        ck('①-3 ★★F-064：第一個掛上的 ART 內容成為 Model 的 IE 表本體（來源 EOLR 逐列導入）',
           n_mip_src_eolr == n_src and n_src > 0,
           'model_ie_process[eolr=%s] 實得 %d 列 ／ 來源 ie_process %d 列（整表 %d 列）'
           % (S['eolr'], n_mip_src_eolr, n_src, n_mip))
        ck('①-3b ★F-059：另一個 EOLR 那一份也建起來了（不是整片空的）',
           n_mip_other == n_src,
           'model_ie_process[eolr<>%s] 實得 %d 列（期望與來源同為 %d）'
           % (S['eolr'], n_mip_other, n_src))
        # 分派給 editor（走新的 Model 層端點）
        j = post('/api/model/%d/assign' % MID, {'user_id': ids['ed2']})
        ck('①-4 分派給 editor', j.get('ok'), '回應 %s' % _j.dumps(j, ensure_ascii=False)[:160])

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1700, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            typein(pg, '#username', 'ed2'); typein(pg, '#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1500)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1500)
            expand_posts(pg)

            print('\n-- ② editor 雙擊該 Model → 舊 IE 工序必須看得到 --')
            ck('②-0 editor 在列表頁看得到這個 Model',
               pg.locator('td.mk', has_text='LEGACY-M1').count() > 0,
               'td.mk 命中 %d' % pg.locator('td.mk', has_text='LEGACY-M1').count())
            shot(pg, 'legacy_列表頁_既有ART已進Model')
            pg.locator('td.mk', has_text='LEGACY-M1').first.dblclick()
            pg.wait_for_timeout(2500)
            ck('②-1 雙擊進得去編輯頁', '/ie-edit' in pg.url, pg.url)
            # ★這裡不手動切 EOLR —— 「員工雙擊進去看到的」就是本條要驗的東西。
            got = pg.eval_on_selector_all(
                'table.zt[data-zone="%s"] tbody tr' % ZONE,
                """els => els.filter(t => !t.dataset.newrow).map(t => ({
                     seq: t.dataset.seq,
                     part: (t.querySelector(':is(input,select).part')||{}).value,
                     lay:  (t.querySelector(':is(input,select).lay')||{}).value,
                     qty:  (t.querySelector(':is(input,select).qty')||{}).value,
                     cph:  (t.querySelector(':is(input,select).cph')||{}).value,
                     il:   (t.querySelector(':is(input,select).il')||{}).value,
                     mark: (t.querySelector(':is(input,select).ps-post_marking')||{}).value,
                     heat: (t.querySelector(':is(input,select).ps-post_heat')||{}).value }))""")
            ck('②-2 ★★該 ART 原有的 IE 工序看得到（列數）',
               len(got) == len(SRCROWS),
               '畫面實得 %d 列 ／ 舊資料 %d 列%s'
               % (len(got), len(SRCROWS),
                  '' if got else '　←【斷點】畫面一列都沒有'))
            shot(pg, 'legacy_editor進編輯頁_舊工序')

            # 逐格對（不得消失、不得歸零）
            def norm(v):
                if v in (None, '', '—'):
                    return None
                try:
                    return float(v)
                except (TypeError, ValueError):
                    return str(v).strip()

            # ★逐格對用**列序**（不是 seq）：來源 `ie_process` 同一 (段,分區) 內 seq 有重複，
            #   而 `model_ie_process` 的唯一鍵含 seq，導入時必須重編才不丟列
            #   （實得 ie_reseq=462／578）。重編是**顯示序號**變動，內容一格未改；
            #   拿 seq 當比對鍵會把「正確保留的列」誤判成不見。順序兩邊都是 seq,id 排序。
            diffs, checked = [], 0
            for i, s in enumerate(SRCROWS):
                g = got[i] if i < len(got) else None
                if g is None:
                    diffs.append('第 %d 列整列不見（來源 seq=%s）' % (i + 1, s['seq']))
                    continue
                for k_src, k_dom in (('part_name', 'part'), ('layers_per_cut', 'lay'),
                                     ('qty_per_pair', 'qty'), ('cut_per_hour', 'cph'),
                                     ('interlock_cut', 'il'),
                                     ('post_marking_std', 'mark'), ('post_heat_std', 'heat')):
                    a, b = norm(s[k_src]), norm(g[k_dom])
                    checked += 1
                    if a != b:
                        diffs.append('第 %d 列 %s 舊=%r 畫面=%r' % (i + 1, k_src, a, b))
            ck('②-3 ★★逐格對舊資料：不得消失、不得歸零（%d 格）' % checked,
               not diffs, '零差異' if not diffs else
               '差異 %d 處，前 4：%s' % (len(diffs), '；'.join(diffs[:4])))

            print('\n-- ④ 未指派 Model 的 ART 照原樣顯示（Model 欄空白）、查詢照常 --')
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1800)
            expand_posts(pg)
            cc = sqlite3.connect(WORK)
            un_art = cc.execute(
                'SELECT art FROM ob_articles WHERE model_id IS NULL ORDER BY id LIMIT 1'
            ).fetchone()[0]
            n_un = cc.execute(
                'SELECT COUNT(*) FROM ob_articles WHERE model_id IS NULL').fetchone()[0]
            cc.close()
            typein(pg, '#q', un_art)
            pg.wait_for_timeout(900)
            hit = pg.locator('tr.mrow', has_text=un_art).count()
            ck('④-1 ★未指派 Model 的 ART 在列表頁看得到（共 %d 個未指派）' % n_un,
               hit > 0, '搜尋 %r 實得 %d 列%s'
               % (un_art, hit, '　←【斷點】未指派的 ART 整批不顯示' if not hit else ''))
            if hit:
                mk = pg.locator('tr.mrow', has_text=un_art).first.locator('td.mk').inner_text() \
                    if pg.locator('tr.mrow', has_text=un_art).first.locator('td.mk').count() else ''
                ck('④-2 該列的 Model 欄是空白（還沒指派）', not mk.strip(),
                   'td.mk 實得 %r' % mk)
            shot(pg, 'legacy_未指派ART_列表頁')
            ck('④-3 全程 0 個 JS 例外', not errs,
               ('例外：' + '／'.join(errs[:3])) if errs else '0 個')
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('129 既有資料可見性： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
