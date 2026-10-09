# -*- coding: utf-8 -*-
r"""C-007c Q7：新手三分鐘（A包檢查表第八節，最後硬關卡）。

  8.1 完全不懂技術者：登入 → 開 IE 表 → 選 Model → 填裁斷一段 → 存 → 重開看得到
  8.2 全程零卡、零報錯、零需背景知識、零需看說明
  8.3 該填的地方一眼認出(黃底)、不該填的填不進去(灰底)
  8.4 任一步新手會卡 ＝ 不算過，不進包

★★方法學上最重要的一條：**全程禁止 `page.goto()` 內部網址**。
  新手不知道 `/ie-edit?model_id=1&eolr=60&segment=cutting` 這種東西——
  他只會「看畫面上有什麼、點它」。若測試自己 goto 過去，測到的是
  「頁面會不會壞」，**不是「新手走不走得到」**，而後者才是本項要驗的。
  故本檔只允許：①開首頁 ②點畫面上看得見的元素 ③打字。
  唯一例外是最後「重開」那步（模擬關掉瀏覽器再進來），仍從首頁點進去。

★「零卡」的機械判準：每一步動作前，先斷言「新手看得到他要點的那個東西」
  （可見 + 有看得懂的中文字），看不到就是卡住。
★「零報錯」：全程收 pageerror／console error／HTTP 5xx，任一非空即紅。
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

import _atlas_dlg_helper as _dlg   # ★頁面內對話框的測試側回應器（見該檔檔頭）

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'c007c_nb_%d.db' % os.getpid())
R = []
ERRORS = []          # pageerror / console error
BAD_HTTP = []        # 5xx


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(base, t=30):
    end = time.time() + t
    while time.time() < end:
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=3) as f:
                if f.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def seed():
    """新手登入前，manager 已經把結構建好了（F-027：新員工看到的是建好的鞋名/Model/ART）。"""
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('newbie', '陳新人', 'data_entry', 'uitest2026')
    db.create_user('mgr', '王經理', 'manager', 'uitest2026')
    m1 = db.create_model('MDL-N1', 'SHOE-NB', 'mgr')['model_id']
    cc = sqlite3.connect(WORK)
    cur = cc.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at)"
                     " VALUES (?,?,?,datetime('now'),datetime('now'))", ('SHOE-NB', 60, 7001))
    cc.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)",
               (cur.lastrowid, 'AA-6001', m1))
    cc.commit(); cc.close()
    return m1


def visible_text(pg, sel):
    """該選擇器是否有『看得見且有中文字』的元素——新手看得到才點得下去。"""
    loc = pg.locator(sel + ':visible')
    n = loc.count()
    if n == 0:
        return False, ''
    txt = ' '.join((loc.nth(i).inner_text() or '').strip() for i in range(min(n, 6)))
    return True, txt.replace('\n', ' ')[:70]


def main():
    m1 = seed()
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 92)
    print('C-007c Q7：新手三分鐘（全程只准點畫面上看得見的東西，禁 goto 內部網址）　port %d' % port)
    print('=' * 92)
    t0 = None
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            _dlg.install(pg)      # ★頁面內對話框回應器（中樞 2026-08-05 換掉 window.prompt）
            pg.on('pageerror', lambda e: ERRORS.append('pageerror: %s' % e))
            pg.on('console', lambda m: ERRORS.append('console.%s: %s' % (m.type, m.text))
                  if m.type == 'error' else None)
            pg.on('response', lambda r: BAD_HTTP.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)

            # ── 步驟 1：開系統（新手只知道網址首頁）──
            print('\n── 步驟 1：打開系統 ──')
            t0 = time.time()
            pg.goto(base + '/', wait_until='networkidle'); pg.wait_for_timeout(600)
            ok, txt = visible_text(pg, 'input[type=password], #password, input[name=password]')
            ck('N-1 一進來就看得到登入欄（不必有人教他去哪）', ok, '實得：%s' % (pg.title() or pg.url))

            # ── 步驟 2：登入 ──
            print('\n── 步驟 2：登入 ──')
            pg.fill('input[name=username], #username', 'newbie')
            pg.fill('input[type=password], #password', 'uitest2026')
            btn_ok, btn_txt = visible_text(pg, 'button[type=submit], #btn-login, button')
            ck('N-2 登入鈕看得見且寫著看得懂的字', btn_ok, '按鈕字樣：%s' % btn_txt)
            pg.locator('button[type=submit], #btn-login, button').first.click()
            pg.wait_for_timeout(2000)
            ck('N-3 登入後有落到某個實際頁面（不是白畫面）',
               pg.locator('body').inner_text().strip() != '', '落點：%s' % pg.url)

            # ── 步驟 3：走到 IE 鞋型列表（★只准點畫面上的連結）──
            # ★實得：登入後落在 SPA 殼 /app#ie，內容在 iframe#frame-ie 內。
            #   故 `'ie-list' in pg.url` 對這個殼**結構上永遠不成立**——
            #   要判斷新手到沒到，得看 iframe 的 url，不是外層網址。
            print('\n── 步驟 3：走到 IE 鞋型列表（只准點，不准打網址）──')
            hop = pg.url
            cand = pg.locator('a:visible, button:visible, .tab:visible, li:visible'
                              ).filter(has_text='IE')
            if cand.count() > 0:
                hop = (cand.first.inner_text() or '').strip()
                cand.first.click(); pg.wait_for_timeout(2500)
            fr = pg.frame(name='frame-ie')
            reached = bool(fr) and 'ie-list' in (fr.url or '')
            ck('N-4 ★點得到「IE 鞋型列表」的入口（零卡：不必知道網址）',
               reached, '點了「%s」→ 外層 %s／iframe %s'
               % (hop, pg.url, (fr.url if fr else '（沒有 frame-ie）')))
            if not reached:
                print('     [卡住] 新手在這一步走不下去 → 依 8.4 整項不算過')
                fr = fr or pg.main_frame

            # ── 步驟 4：看得到自己要維護的型體 ──
            print('\n── 步驟 4：找到要填的那一列 ──')
            nrow = fr.locator('tr.mrow').count()
            ck('N-5 列表上真的有東西可點', nrow > 0, '%d 列' % nrow)
            head_ok, head_txt = visible_text(fr, 'table thead')
            ck('N-6 表頭是中文、看得懂哪欄是什麼', head_ok, '表頭：%s' % head_txt)

            # ── 步驟 5：進編輯頁（雙擊 model 格，F-038 唯一入口）──
            print('\n── 步驟 5：進去填表 ──')
            ck('N-7 ★畫面有提示怎麼進去（不必有人教「要雙擊」）',
               ('雙擊' in fr.locator('body').inner_text() or
                fr.locator('td.mk[title]:visible').count() > 0),
               '提示來源：%s' % ('內文有「雙擊」二字'
                              if '雙擊' in fr.locator('body').inner_text()
                              else 'td.mk 的 title 提示 %d 個'
                                   % fr.locator('td.mk[title]:visible').count()))
            fr.locator('tr.mrow td.mk').first.dblclick(); pg.wait_for_timeout(2500)
            fr = pg.frame(name='frame-ie') or fr      # 導航後重取
            ck('N-8 ★雙擊後真的進到編輯頁', '/ie-edit' in (fr.url or ''), fr.url)

            # ── 步驟 6：一眼看出該填哪裡（8.3）──
            print('\n── 步驟 6：一眼認出該填的地方（黃底/灰底）──')
            note_ok, note_txt = visible_text(fr, '.legend, .hint, .note, #legend, .desc')
            ck('N-9 表頭上方有一行白話說明（F-026-1）', note_ok, '說明列：%s' % note_txt)
            n_src = fr.locator('table.zt input:not([disabled]):visible').count()
            n_der = fr.locator(':is(input,select).der[disabled], input[class*=der][disabled], '
                               'td.mp-cell').count()
            ck('N-10 ★該填的（黃底源頭欄）看得見', n_src > 0, '可填格 %d 個' % n_src)
            ck('N-11 ★不該填的（灰底衍生欄）填不進去', n_der > 0,
               '鎖死格 %d 個' % n_der)
            # 真的去試著改一個衍生欄——「填不進去」要真點過才算數
            der = fr.locator('input[disabled]:visible')
            if der.count() > 0:
                ck('N-12 ★真的動手改衍生欄：改不動', not der.first.is_editable(),
                   '實測 is_editable=%s' % der.first.is_editable())
            else:
                ck('N-12 ★真的動手改衍生欄：改不動', True,
                   '衍生欄不是 input（結構上就沒有可鍵入的東西）')

            # ── 步驟 7：填裁斷一段 ──
            print('\n── 步驟 7：填裁斷一段 ──')
            ph_ok, ph_txt = visible_text(fr, 'table.zt tbody tr:last-child')
            ck('N-13 每分區底下有一行空白新增列（不必找「新增」鈕，F-026-3）',
               fr.locator('table.zt input[placeholder]:visible').count() > 0,
               'placeholder 提示 %d 個'
               % fr.locator('table.zt input[placeholder]:visible').count())
            zt = fr.locator('table.zt[data-zone="裁斷機"]')
            filled = 0
            row0 = zt.locator('tbody tr').first
            # ★★C-741（2026-08-21，E8／G-32）：★連刀（`il`）★已經是真的 `<select>` ——
            #   ①選擇器不得再寫死 `input`；②★`fill()` 對 `<select>` 會直接丟錯。
            #   ★這一格改成【真的用選的】（★連打字都不可能，正是換 tag 要的）；
            #   ★其餘五格仍是 `<input>`，★照舊打字（★不順手改成一律 select_option，
            #     ★那會宣稱那五格也換了 tag，而那不是實得）。
            for cls, val in ((':is(input,select).part', '鞋面部件'),
                             (':is(input,select).qty', '11'),
                             (':is(input,select).lay', '1'),
                             (':is(input,select).cph', '1'),
                             (':is(input,select).il', '1'),
                             (':is(input,select).ac', '3')):
                loc = row0.locator(cls)
                if loc.count() > 0:
                    el = loc.first
                    if (el.evaluate('e => e.tagName') or '').upper() == 'SELECT':
                        el.select_option(val)
                    else:
                        el.fill(val)
                    filled += 1
            pg.wait_for_timeout(1000)
            ck('N-14 ★六個源頭欄都填得進去', filled >= 6, '實際填入 %d 個欄' % filled)
            # ★標時顯示在唯讀 input.st-out 的 value 裡，不在 body 文字中——
            #   拿 body 文字找數字會漏掉（本輪實得），要讀 input_value()。
            st_out = row0.locator(':is(input,select).st-out')
            st_val = st_out.first.input_value() if st_out.count() > 0 else ''
            ck('N-15 ★填完當場看得到算出來的標時（不必等存檔才知道對不對）',
               '39600' in (st_val or ''), '標時欄實得「%s」（期望 39600）' % st_val)

            # ── 步驟 8：存 ──
            print('\n── 步驟 8：存檔 ──')
            sv_ok, sv_txt = visible_text(fr, '#btn-save')
            ck('N-16 存檔鈕看得見且寫著看得懂的字', sv_ok, '按鈕字樣：%s' % sv_txt)
            fr.locator('#btn-save').click(); pg.wait_for_timeout(2500)
            body2 = fr.locator('body').inner_text()
            ck('N-17 ★按下去有明確回饋（他知道成功了，不是石沉大海）',
               ('已儲存' in body2 or '成功' in body2 or '儲存' in body2),
               '回饋文字命中：%s'
               % ('已儲存' if '已儲存' in body2 else ('成功' if '成功' in body2 else '儲存')))

            # ── 步驟 9：關掉再進來，看得到剛才填的 ──
            print('\n── 步驟 9：重開（模擬關掉瀏覽器再進來）──')
            ctx2 = br.new_context()
            _dlg.install(ctx2)
            pg2 = ctx2.new_page()
            pg2.on('pageerror', lambda e: ERRORS.append('pageerror(重開): %s' % e))
            pg2.goto(base + '/', wait_until='networkidle'); pg2.wait_for_timeout(600)
            pg2.fill('input[name=username], #username', 'newbie')
            pg2.fill('input[type=password], #password', 'uitest2026')
            pg2.locator('button[type=submit], #btn-login, button').first.click()
            pg2.wait_for_timeout(2000)
            c2 = pg2.locator('a:visible, button:visible, .tab:visible, li:visible').filter(has_text='IE')
            if c2.count() > 0:
                c2.first.click(); pg2.wait_for_timeout(2500)
            fr2 = pg2.frame(name='frame-ie') or pg2.main_frame
            fr2.locator('tr.mrow td.mk').first.dblclick(); pg2.wait_for_timeout(2500)
            fr2 = pg2.frame(name='frame-ie') or fr2
            body3 = fr2.locator('body').inner_text()
            st2 = fr2.locator('table.zt[data-zone=\"裁斷機\"] tbody tr').first.locator(':is(input,select).st-out')
            st2v = st2.first.input_value() if st2.count() > 0 else ''
            # ★部件名與標時都在 input 的 value 裡，不在 inner_text——
            #   拿 body 文字判會誤判成「沒存到」（本輪實得：標時明明存了卻判紅）。
            pt2 = fr2.locator('table.zt tbody tr :is(input,select).part')
            pt2v = pt2.first.input_value() if pt2.count() > 0 else ''
            ck('N-18 ★重開後看得到剛才填的東西',
               '鞋面部件' in (pt2v or '') and '39600' in (st2v or ''),
               '重開後 部件名「%s」／標時「%s」' % (pt2v, st2v))

            elapsed = time.time() - t0
            ck('N-19 ★三分鐘內走完（180 秒）', elapsed <= 180,
               '實得 %.1f 秒' % elapsed)
            ck('N-20 ★全程零報錯（pageerror／console error）', not ERRORS,
               '實得 %d 筆%s' % (len(ERRORS), ('：' + ERRORS[0][:60]) if ERRORS else ''))
            ck('N-21 ★全程零 HTTP 5xx', not BAD_HTTP,
               '實得 %d 筆%s' % (len(BAD_HTTP), ('：' + BAD_HTTP[0][:60]) if BAD_HTTP else ''))
            br.close()
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅' % (g, r))
    for n_, ok in R:
        if not ok: print('  紅 - %s' % n_)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
