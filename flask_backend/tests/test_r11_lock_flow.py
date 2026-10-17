# -*- coding: utf-8 -*-
r"""R11 鎖定動線完整實測（★從未測過）—— Playwright 真點真打 ＋ 截圖。

**為什麼這條最重要**：整個專案的目標鏈是
`IE → 版本控制（鎖定版 ＝ trusted source）→ 編制表 → 滿載率/效率 → 決策`。
**如果鎖定版鎖不住，「trusted source」這四個字就是假的**，
下游每一個數字都建立在一個可以被隨手改掉的東西上。

動線（Jim 指定順序，一步都不跳）：
  editor 送審 → manager 待審佇列看到 → 查看 → 鎖定
  → ★驗真凍結（editor 改不動、**每一格逐格 bit 不漂**）
  → 解鎖 → 可再改且值正確 → 駁回（帶原因）→ editor 看得到原因 → 重送

★**凍結怎麼驗才算數**（弱斷言防治）：
  ① **不是**「畫面變灰」就算 —— 前端灰底只是 CSS，繞過前端照樣寫得進去。
     必須**直接打 API**（模擬繞過前端），看後端**擋不擋**。
  ② **不是**「總和沒變」就算 —— 總和相等可能兩邊互相抵消。
     必須**逐格取值、逐格比對 bit**（存前存後每一格字串完全相同）。
  ③ 前提自證：鎖定前那一格**真的改得動**（否則「改不動」是空測 —— 本來就沒權限）。
"""
import hashlib
import json as _j
import os
import tempfile  # noqa: E402  E2:測試產物預設改暫存區
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import _atlas_dlg_helper as _dlg   # ★頁面內對話框的測試側回應器（見該檔檔頭）

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
# E2(2026-10-17 統籌紅線):測試產物預設不得寫進資料中心 ⇒ 沒設 SMARTPN_TEST_OUT 時落在暫存區
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(tempfile.gettempdir(), 'smartpn_test_out')), 'screenshots', 'r11_lock_flow')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'r11_%d.db' % os.getpid())
R = []
EOLR = 60
SHOT_N = [0]
PW = 'uitest2026'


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
    p = os.path.join(SHOTS, '%02d_%s.png' % (SHOT_N[0], name))
    pg.screenshot(path=p, full_page=True)
    print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))


def login_cookie(base, user):
    rq = urllib.request.Request(
        base + '/api/login', method='POST',
        headers={'Content-Type': 'application/json'},
        data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, path, cookie, method='GET', body=None):
    """回 (http_status, json)。★不吞例外：403/400 也要看得到內容，那正是要驗的東西。"""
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
    """★逐格指紋：把 IE 表每一段每一分區每一道的**每一格**攤平成有序字串再取 sha256。
    用它比「總和有沒有變」硬得多 —— 任何一格漂一個 bit，指紋就變。
    回 (指紋, 攤平後的逐格清單)。"""
    cells = []
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        st, j = call(base, '/api/model/%d/ie?eolr=%d&segment=%s' % (model_id, EOLR, seg),
                     cookie)
        if not j.get('ok'):
            continue
        for z in j.get('zones', []):
            for r in z.get('rows', []):
                for k in sorted(r):
                    cells.append('%s|%s|%s|%s=%r' % (seg, z.get('zone'), r.get('seq'), k, r[k]))
    cells.sort()
    return hashlib.sha256('\n'.join(cells).encode('utf-8')).hexdigest(), cells


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    import sqlite3
    c = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    c = sqlite3.connect(WORK)
    edid = c.execute("SELECT id FROM sys_users WHERE username='ed'").fetchone()[0]
    c.close()
    m = db.create_model('R11-M1', 'R11-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'R11-ART-1', eolr=EOLR, user='mgr')
    return db, m, edid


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
    db, MID, EDID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('R11 鎖定動線完整實測（★從未測過）　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': EDID})
        ed = login_cookie(base, 'ed')

        # ── 前置：editor 從畫面填一份 IE 表（真點真打）────────────────────
        print('\n-- 前置：editor 從畫面填 IE（真點真打，不種資料）--')
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1900, 'height': 1000})
            _dlg.install(ctx)     # ★頁面內對話框回應器（中樞 2026-08-05 換掉 window.confirm）
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('dialog', lambda d: d.accept())
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1500)
            for cls, v in (('part', 'R11-D1'), ('cat', '皮'), ('il', '1'),
                           ('lay', '4'), ('qty', '12'), ('cph', '300'), ('ac', '2')):
                # E2 修理(2026-10-17):C-741 起「連刀」是 <select class="il">(ie_model_edit.html selHtml),
                #   只找 input.il 會 30 秒逾時、整支中斷(紅向那一輪基準取不到)。下一行原本就有 SELECT 分支,選擇器要涵蓋它。
                loc = pg.locator('tr[data-zone="裁斷機"][data-seq="1"] :is(input,select).%s' % cls)
                # ★★C-741:★連刀 = `<select>` ⇒ 用選的(★其餘格子照舊敲)。
                if (loc.first.evaluate('e => e.tagName') or '').upper() == 'SELECT':
                    loc.first.select_option(str(v))
                else:
                    loc.click(); loc.press_sequentially(v, delay=8)
            pg.wait_for_timeout(300)
            pg.click('#btn-save'); pg.wait_for_timeout(1600)
            saved = pg.locator('#msg').inner_text()
            ck('S-0 editor 填得進去也存得下（前提自證）', '已儲存' in saved, '#msg %r' % saved)
            shot(pg, 'editor_填好IE表')

            fp0, cells0 = grid_fingerprint(base, MID, ed)
            ck('S-0b 逐格指紋抓得到（前提自證：有格子可比，否則凍結是空測）',
               len(cells0) > 0, '攤平 %d 格／指紋 %s' % (len(cells0), fp0[:16]))

            # ── ① editor 送審（右鍵，真點）────────────────────────────────
            print('\n-- ① editor 送審（列表頁右鍵 → 送審）--')
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1400)
            row = pg.locator('tr.mrow[data-model="%d"]' % MID)
            ck('①-a 列表頁看得到自己被分派的 Model（前提自證）', row.count() >= 1,
               '實得 %d 列' % row.count())
            row.first.click(button='right'); pg.wait_for_timeout(400)
            ck('①-b 右鍵選單有「送審」項', pg.locator('#ctx-review').count() == 1,
               '實得 %d 個' % pg.locator('#ctx-review').count())
            shot(pg, 'editor_右鍵送審選單')
            pg.locator('#ctx-review').click(); pg.wait_for_timeout(1500)
            m1 = pg.locator('#msg').inner_text()
            ck('①-c ★送審成功（畫面明講 manager 收到）', '已送審' in m1, '#msg %r' % m1)
            shot(pg, 'editor_送審後')

            # ── ② manager 待審佇列看到 ────────────────────────────────────
            print('\n-- ② manager 待審佇列 --')
            st, q = call(base, '/api/ie/review/queue', mgr)
            pend = [r for r in q.get('reviews', []) if r.get('status') == 'pending']
            ck('②-a ★manager 待審佇列真的收到（不是「送審沒報錯」就算）',
               st == 200 and len(pend) >= 1,
               'HTTP %d／pending %d 筆：%s' % (st, len(pend),
                                              [(r.get('id'), r.get('header_id')) for r in pend]))
            REVIEW_ID = pend[0]['id'] if pend else None
            HID = pend[0]['header_id'] if pend else None

            # ★manager 必須開**獨立 browser context** —— 同一個 context 共用 cookie jar，
            #   mgr 一登入就把 editor 的 session 蓋掉，後面所有標著「editor 看到…」的斷言
            #   其實是 manager 在看（本輪截圖 07 的頁首實得「王經理（manager）」抓到這件事）。
            #   ★兩個角色 ＝ 兩個 context，這是驗角色動線的前提，不是潔癖。
            ctx2 = br.new_context(viewport={'width': 1900, 'height': 1000})
            _dlg.install(ctx2)
            pg2 = ctx2.new_page()
            pg2.on('dialog', lambda d: d.accept())
            pg2.goto(base + '/login', wait_until='domcontentloaded')
            pg2.locator('#username').fill('mgr'); pg2.locator('#password').fill(PW)
            pg2.click('button[type=submit]'); pg2.wait_for_timeout(1400)
            pg2.goto(base + '/ie/reviews', wait_until='networkidle'); pg2.wait_for_timeout(1400)
            qtxt = pg2.locator('body').inner_text()
            ck('②-b manager 在**畫面上**也看得到待審（不只 API）',
               'R11-SHOE' in qtxt or '待審' in qtxt, '畫面文字長度 %d' % len(qtxt))
            shot(pg2, 'manager_待審佇列')

            # ── ③ 查看 ────────────────────────────────────────────────────
            print('\n-- ③ manager 查看那張 IE 表 --')
            st3, sheet3 = call(base, '/api/model/%d/ie?eolr=%d&segment=cutting'
                               % (MID, EOLR), mgr)
            n_rows = sum(len(z.get('rows', [])) for z in sheet3.get('zones', []))
            ck('③ manager 查看得到內容（★驗道數，不是「有回應」就算）',
               st3 == 200 and sheet3.get('ok') and n_rows >= 1,
               'HTTP %d／實得 %d 道' % (st3, n_rows))

            # ── ④ 鎖定 ────────────────────────────────────────────────────
            print('\n-- ④ manager 鎖定 --')
            # ★前提自證：鎖定前必須是「沒鎖」，否則下面「鎖定後改不動」是空測
            st4z, lk0 = call(base, '/api/model/%d/lock' % MID, ed)
            ck('④-0 前提自證：鎖定前狀態 ＝ 未鎖（否則下面全是空測）',
               st4z == 200 and lk0.get('locked') is False,
               'HTTP %d／回應 %r' % (st4z, lk0))
            # ★editor 不得自己鎖（鎖定是 manager 的權，editor 能自鎖等於沒有審核）
            st4y, lky = call(base, '/api/model/%d/lock' % MID, ed, 'POST', {})
            ck('④-a ★editor **不能**自己鎖定（否則審核形同虛設）',
               st4y in (401, 403) or (isinstance(lky, dict) and lky.get('ok') is False),
               'HTTP %d／回應 %r' % (st4y, lky))
            # ★E2 修理(2026-10-17):原本從【列表頁右鍵 → 鎖定】(#ctx-lock)鎖,那個入口已被規格拿掉 ——
            #   `DC\1_規格\M1_IE\10_SPEC.md` 51-1 逐字【鎖定版只透過審核產生；不再有獨立的「設為鎖定版 / 解鎖」鈕
            #   (manager、admin 都拿掉)】(C-1293;ie_list.html 該段已改成註解、節點數 0)。
            #   ⇒ 鎖定動線改走現行唯一的路:manager 對 ② 那一筆送審【審核通過】(51-3:已有鎖定版時第一趟回
            #   need_lock_confirm,帶 confirm 再送一次)。⑤ 起的凍結斷言一個字未改。
            pg2.goto(base + '/ie-list', wait_until='networkidle'); pg2.wait_for_timeout(1400)
            mrow = pg2.locator('tr.mrow[data-model="%d"]' % MID)
            ck('④-a2 manager 列表頁看得到該 Model（前提自證）', mrow.count() >= 1,
               '實得 %d 列' % mrow.count())
            st4a, ap = call(base, '/api/ie/review/%s/approve' % REVIEW_ID, mgr, 'POST', {})
            if isinstance(ap, dict) and (ap.get('need_lock_confirm') or ap.get('need_confirm')):
                st4a, ap = call(base, '/api/ie/review/%s/approve' % REVIEW_ID, mgr, 'POST', {'confirm': True})
            ck('④-a3 ★manager 審核通過 ② 那一筆送審（51-1:鎖定版只透過審核產生）',
               st4a == 200 and isinstance(ap, dict) and ap.get('ok') is not False,
               'HTTP %d／回應 %r' % (st4a, ap))
            ck('④-b ★審核通過 ⇒ 該版成為鎖定版（manager 專屬）',
               call(base, '/api/model/%d/lock' % MID, ed)[1].get('locked') is True,
               '鎖定狀態 %r' % (call(base, '/api/model/%d/lock' % MID, ed)[1],))
            st4b, lk = 200, {'ok': True}
            st4c, lk2 = call(base, '/api/model/%d/lock' % MID, ed)
            ck('④-c ★鎖定狀態讀得到（畫面要據此變唯讀並說得出為什麼）',
               st4c == 200 and lk2.get('locked') is True,
               'HTTP %d／回應 %r' % (st4c, lk2))

            # ── ⑤ ★★驗真凍結 ─────────────────────────────────────────────
            print('\n-- ⑤ ★★驗真凍結：editor 改不動 ＋ 每格逐格 bit 不漂 --')
            fp1, cells1 = grid_fingerprint(base, MID, ed)
            ck('⑤-a 鎖定當下逐格指紋 ＝ 鎖定前（鎖定本身不得動到任何一格）',
               fp1 == fp0,
               '鎖前 %s／鎖後 %s' % (fp0[:16], fp1[:16]))
            # ★繞過前端，直接打 API —— 前端灰底擋不住這條路
            st5, w = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                          {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                           'actual_operators': 999})
            ck('⑤-b ★★鎖定後 editor 直打 API 改實際人數 → **必須被擋**'
               '（前端灰底不算數，這條才是真凍結）',
               st5 in (400, 403, 409) or (isinstance(w, dict) and w.get('ok') is False),
               'HTTP %d／回應 %r' % (st5, w))
            fp2, cells2 = grid_fingerprint(base, MID, ed)
            drift = [(a, b) for a, b in zip(cells1, cells2) if a != b]
            ck('⑤-c ★★寫入嘗試後逐格 bit 不漂（%d 格逐格比，不是比總和）' % len(cells1),
               fp2 == fp1 and not drift,
               '指紋 %s → %s／漂移 %d 格：%s'
               % (fp1[:16], fp2[:16], len(drift), drift[:3]))
            # 刪道也要擋（同一把鎖，兩條路）
            st5d, wd = call(base, '/api/model/%d/ie_row' % MID, ed, 'DELETE',
                            {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1})
            ck('⑤-d ★鎖定後 editor 刪道也必須被擋（改與刪是同一把鎖的兩條路）',
               st5d in (400, 403, 409) or (isinstance(wd, dict) and wd.get('ok') is False),
               'HTTP %d／回應 %r' % (st5d, wd))
            fp2b, _ = grid_fingerprint(base, MID, ed)
            ck('⑤-e ★刪道嘗試後逐格 bit 仍不漂', fp2b == fp1,
               '%s → %s' % (fp1[:16], fp2b[:16]))
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1600)
            bar = pg.locator('#lockbar')
            who = pg.locator('#ttl').inner_text() + ' ' + pg.locator('body').inner_text()[:200]
            ck('⑤-f0 ★前提自證：這一頁**真的是 editor 在看**（不是 manager 的 session）'
               '—— 兩角色共用 context 會讓後面所有「editor 看到…」變成假的',
               '陳員工' in who and '王經理' not in who,
               '頁首身分實得 %r' % who[:120].replace('\n', ' '))
            ck('⑤-f ★editor **一進頁就看得到**這是鎖定版（不是按存檔才被擋 ——'
               '填了半小時才報錯等於把人的時間丟掉）',
               bar.count() == 1 and bar.is_visible() and '鎖定版' in bar.inner_text(),
               '橫幅實得 %r' % (bar.inner_text() if bar.count() else None))
            ck('⑤-g ★鎖定版畫面上的源頭欄**全部改不動**（顯示層與後端同步）',
               pg.locator('#grid input:not([disabled])').count() == 0,
               '可鍵入格數實得 %d' % pg.locator('#grid input:not([disabled])').count())
            shot(pg, 'editor_鎖定後看到的畫面')

            # ── ⑥ 解鎖 → 可再改且值正確 ───────────────────────────────────
            print('\n-- ⑥ manager 解鎖 → editor 可再改且值正確 --')
            st6z, ulz = call(base, '/api/model/%d/lock' % MID, ed, 'DELETE')
            ck('⑥-0 ★editor **不能**自己解鎖（能自解等於沒有鎖）',
               st6z in (401, 403) or (isinstance(ulz, dict) and ulz.get('ok') is False),
               'HTTP %d／回應 %r' % (st6z, ulz))
            st6, ul = call(base, '/api/model/%d/lock' % MID, mgr, 'DELETE')
            ck('⑥-a 解鎖成功（manager 專屬）', st6 == 200 and ul.get('ok'),
               'HTTP %d／回應 %r' % (st6, ul))
            st6b, w2 = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                            {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                             'actual_operators': 7})
            ck('⑥-b ★解鎖後 editor 改得動（否則「改不動」是權限問題不是鎖）',
               st6b == 200 and w2.get('ok'), 'HTTP %d／回應 %r' % (st6b, w2))
            st6c, sh6 = call(base, '/api/model/%d/ie?eolr=%d&segment=cutting'
                             % (MID, EOLR), ed)
            got6 = None
            for z in sh6.get('zones', []):
                for r in z.get('rows', []):
                    if z.get('zone') == '裁斷機' and r.get('seq') == 1:
                        got6 = r.get('actual_operators')
            ck('⑥-c ★解鎖後改的值**真的落庫且正確** ＝ 7（不是「沒報錯」就算）',
               got6 is not None and abs(float(got6) - 7.0) < 1e-9, '實得 %r' % got6)

            # ── ⑦ 駁回帶原因 → editor 看得到 → 重送 ───────────────────────
            print('\n-- ⑦ 駁回（帶原因）→ editor 看得到 → 重送 --')
            REASON = 'R11 實測：裁斷機第 1 道實際人數請重新確認'
            # ★★A5（2026-08-13）：這裡**必須先重送一次**，`REVIEW_ID` 那一筆已經不是 pending 了。
            #   為什麼：05 部二節 #9「待審 →**通過 → 設為鎖定版**」是同一個轉移，
            #   ∴ ⑤ 鎖定時那筆送審就結掉了（approved）；⑥ 解鎖 → #11 回**草稿**，
            #   也不會留著 pending。而 `reject_review` 本來就只收 pending（防重複審核）。
            #   ★**不是把斷言放寬**：⑦-a/b/c 驗的東西（駁回帶得進原因、editor 讀得到、
            #     看得到原文）一字未改，改的只是「要有一筆**現在正在待審**的送審可以駁」
            #     這個前提 —— 那正是狀態機說的樣子。
            #   ★沒有這一步的話 ⑦ 是在駁一筆已通過的送審，那條路在 05 部裡不存在。
            st7z, rz = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
            ck('⑦-0 ★解鎖後重送審成功（#11 解鎖回草稿 → 才送得出去）',
               st7z == 200 and rz.get('ok'), 'HTTP %d／回應 %r' % (st7z, rz))
            st7y, q0 = call(base, '/api/ie/review/queue', mgr)
            _p0 = [r for r in q0.get('reviews', []) if r.get('status') == 'pending'
                   and str(r.get('header_id')) == str(HID)]
            REVIEW_ID = _p0[0]['id'] if _p0 else REVIEW_ID
            st7, rj = call(base, '/api/ie/review/%s/reject' % REVIEW_ID, mgr, 'POST',
                           {'reason': REASON})
            ck('⑦-a 駁回成功且**帶得進原因**', st7 == 200 and rj.get('ok'),
               'HTTP %d／回應 %r' % (st7, rj))
            st7b, rl = call(base, '/api/ie/review/list?header_id=%s' % HID, ed)
            mine = [r for r in rl.get('reviews', []) if r.get('id') == REVIEW_ID]
            ck('⑦-b ★editor 讀得到「被駁回」這件事', bool(mine)
               and mine[0].get('status') == 'rejected',
               '實得 %r' % (mine[0] if mine else None))
            ck('⑦-c ★★editor 看得到**駁回原因原文**（不是只看到「被駁回」三個字）',
               bool(mine) and mine[0].get('reject_reason') == REASON,
               '實得 %r／期望 %r' % (mine[0].get('reject_reason') if mine else None, REASON))
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1400)
            shot(pg, 'editor_看到駁回')
            st7d, re2 = call(base, '/api/model/%d/review/submit' % MID, ed, 'POST', {})
            ck('⑦-d ★駁回後可以重送（動線接得回去，不是死路）',
               st7d == 200 and re2.get('ok'), 'HTTP %d／回應 %r' % (st7d, re2))
            st7e, q2 = call(base, '/api/ie/review/queue', mgr)
            pend2 = [r for r in q2.get('reviews', []) if r.get('status') == 'pending']
            ck('⑦-e ★重送後 manager 待審佇列**又收到一筆**（逐筆驗，不是「有回應」）',
               len(pend2) >= 1, 'pending %d 筆' % len(pend2))
            shot(pg2, 'manager_重送後待審')

            ck('Z 全程 0 個 JS 例外', not errs,
               ('例外：' + '／'.join(errs[:3])) if errs else '0 個')
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('R11 鎖定動線結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
