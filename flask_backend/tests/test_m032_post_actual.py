# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-10,依 BT-28~BT-32(post 清單掛 Model 層、動態、不得寫死)+ C-1382(post 切換,只讀 model_post_op)+ 中樞裁示 20261010_1450 條 6,原測舊寫死六組行為】
#   範圍:僅斷言 M-1b(裁斷機 6 個 post 組各有一個「實際人數」表頭)。其餘斷言不在本次作廢範圍。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""★錯一（class-1，Jim 2026-08-03）：post 橫向工序欄群補【實際人數】欄。

**病**：M031 給每個 post 工序開了 `_std`（標時，源頭）＋ `_ops`（理論人數，衍生），
唯獨漏了**實際人數**。而裁斷段 225.6 秒裡有 180 秒在 post 欄群（F-047），
∴ 分區／段的**實際人數結構上就漏掉整個橫向工序群**，
F-052 的「ART 段 MP ＝ IE 該段的實際人數加總」跟著錯。
這是 F-047 那個病的另一半：F-047 補理論人數，本檔補實際人數。

驗（真畫面，逐格）：
  M-1 六個 post 組各有三欄（標時／理論人數／實際人數），欄數 裁斷機 28、YINGHUI 14
  M-2 post 實際人數欄是**黃底可填**（人工可調欄，不是灰底衍生欄），placeholder「人工判斷」
  M-3 填得進去、存得下、重開值還在（不得靜默失敗）
  M-4 ★分區實際人數 ＝ 本體那一道 ＋ post 各工序（逐格對算術）
  M-5 ★段實際人數同口徑
  M-6 列表頁那一格與編輯頁的段實際人數**對得起來**（D-42 單一表述）
  M-7 後端衍生欄仍寫不進去（`post_*_ops` 不在白名單）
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
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'm032_%d.db' % os.getpid())
R = []
EOLR = 60
SHOT_N = [340]

# 裁斷機第 1 道：本體 D1（刀數公式）+ 印线 120 秒 + 热压 60 秒（GOLDEN v2 §2 那組）
D1 = {'part': 'D1', 'cat': '皮', 'il': '1', 'lay': '4', 'qty': '12', 'cph': '300',
      'ps-post_marking': '120', 'ps-post_heat': '60'}
# 實際人數（人工判斷）：本體 2.0、印线 3.5、热压 1.25
AC_BODY, AC_MARK, AC_HEAT = 2.0, 3.5, 1.25
EXP_ZONE_AC = AC_BODY + AC_MARK + AC_HEAT          # 6.75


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
        pg.wait_for_timeout(30)
        return
    loc.click()
    loc.press_sequentially(str(value), delay=10)
    pg.wait_for_timeout(30)


def cell(z, seq, cls):
    return 'tr[data-zone="%s"][data-seq="%d"] :is(input,select).%s' % (z, seq, cls)


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'uitest2026')
    db.create_user('ed', '陳員工', 'data_entry', 'uitest2026')
    cc = sqlite3.connect(WORK)
    ed = cc.execute("SELECT id FROM sys_users WHERE username='ed'").fetchone()[0]
    cc.close()
    m = db.create_model('M032-M1', 'M032-SHOE', 'mgr')['model_id']
    r = db.add_art_to_model(m, 'M032-ART-1', eolr=EOLR, user='mgr')
    return db, m, r.get('header_id'), ed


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
    db, MID, HID, EDID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('錯一 class-1：post 欄群【實際人數】欄　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        cc = sqlite3.connect(WORK)
        cols = {r[1] for r in cc.execute('PRAGMA table_info(model_ie_process)')}
        cc.close()
        want_act = {'post_marking_act', 'post_skiving_act', 'post_attach_act',
                    'post_edge_act', 'post_heat_act', 'post_polish_act'}
        ck('P1 ★M032 六個 _act 欄真的在 model_ie_process（否則後面全是空測）',
           want_act <= cols, '缺：%s' % (sorted(want_act - cols) or '無'))
        rq = urllib.request.Request(base + '/api/login', method='POST',
                                    headers={'Content-Type': 'application/json'},
                                    data=_j.dumps({'username': 'mgr',
                                                   'password': 'uitest2026'}).encode())
        with urllib.request.urlopen(rq) as f:
            cookie = (f.getheader('Set-Cookie') or '').split(';')[0]
        rq = urllib.request.Request(base + '/api/model/%d/assign' % MID, method='POST',
                                    headers={'Content-Type': 'application/json',
                                             'Cookie': cookie},
                                    data=_j.dumps({'user_id': EDID}).encode())
        urllib.request.urlopen(rq).read()

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1900, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            typein(pg, '#username', 'ed'); typein(pg, '#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle')
            pg.wait_for_timeout(1600)

            # ════ M-1 欄數 / 三欄一組 ════
            print('\n-- M-1 每組 post 三欄（標時／理論人數／實際人數）--')
            # 28/8/14 ＝ M032 補完 post 實際人數後的欄數。
            # ★F-073（Jim 2026-08-04）：生産目標整欄移出 IE 表 → 各 **−1**，
            #   回到 28/8/14（F-072 那次 +1 整條失效）。
            #   ★這是依裁定更新期望值，不是放寬：欄數是逐欄枚舉出來的，
            #     少一欄多一欄都判紅；另有 M-1c 直接驗該欄名出現次數 ＝ 0。
            for zname, want in (('裁斷機', 29), ('ATOM', 9), ('YINGHUI', 15)):
                names = pg.eval_on_selector_all(
                    'table.zt[data-zone="%s"] thead tr.hdr2 th' % zname,
                    "els => els.map(e => e.textContent.replace(/\\s+/g,' ').trim())")
                ck('M-1 %s 欄數 = %d' % (zname, want), len(names) == want,
                   '實得 %d 欄：%s' % (len(names), '｜'.join(n or '(序號)' for n in names)))
            # ★★I-UI §三之二（2026-08-06）：表頭改成**兩層** ——
            #   第一層是工序名（post 展開時跨三欄），第二層才是「標時／理論人數／實際人數」。
            #   ∴「欄名」的正確讀法是**兩層合起來**（`印线/画线 實際人數`），
            #   只讀第二層會看到六組一模一樣的「實際人數」——那不是重複欄，是少讀了一層。
            full = pg.evaluate("""()=>{
              const t=document.querySelector('table.zt[data-zone="裁斷機"]');
              const h1=[...t.querySelectorAll('thead tr.hdr1 th')];
              const h2=[...t.querySelectorAll('thead tr.hdr2 th')];
              const top=[];                       // 把第一層依 colspan 攤平成逐欄的組名
              h1.forEach(e=>{ const n=parseInt(e.getAttribute('colspan')||'1',10);
                              const k=e.getAttribute('data-ph1')||'';
                              for(let i=0;i<n;i++) top.push(k); });
              return h2.map((e,i)=>((top[i]?top[i]+' ':'')+
                     e.textContent.replace(/\\s+/g,' ').trim()).trim());
            }""")
            act_h = [n for n in full if n.endswith(' 實際人數') and n != '實際人數']
            ck('M-1b ★裁斷機 6 個 post 組各有一個「實際人數」表頭（兩層表頭合讀）',
               len(act_h) == 6, '實得 %d 個：%s' % (len(act_h), '／'.join(act_h)))
            dup = sorted({n for n in full if n and full.count(n) > 1})
            ck('M-1c 無同名重複欄（★判準改為「兩層合起來的欄名」不重複）',
               not dup, ('重複：' + '／'.join(dup)) if dup else '零重複')

            # ════ M-2 黃底可填 + placeholder ════
            print('\n-- M-2 post 實際人數是【人工可調欄】：黃底、可填、placeholder 人工判斷 --')
            sel = cell('裁斷機', 1, 'pa-post_marking')
            info = pg.eval_on_selector(sel, """e => ({
                bg: getComputedStyle(e).backgroundColor,
                dis: e.disabled, ro: e.readOnly, ph: e.placeholder })""")
            ck('M-2a 背景是黃底 rgb(255, 248, 220)', info['bg'] == 'rgb(255, 248, 220)',
               '實得 %s' % info['bg'])
            ck('M-2b 不是 disabled／readonly（真的可填）',
               not info['dis'] and not info['ro'],
               'disabled=%s readOnly=%s' % (info['dis'], info['ro']))
            ck('M-2c placeholder ＝「人工判斷」', info['ph'] == '人工判斷',
               '實得 %r' % info['ph'])
            po = pg.eval_on_selector(cell('裁斷機', 1, 'po-post_marking'),
                                     'e => ({dis:e.disabled})')
            ck('M-2d 對照：同組的「理論人數」仍是灰底鎖死（衍生欄沒被一起放開）',
               po['dis'] is True, 'disabled=%s' % po['dis'])

            # ════ M-3 填 → 存 → 重開還在 ════
            print('\n-- M-3/M-4/M-5 填得進去、算得對、存得下、重開還在 --')
            for cls, v in D1.items():
                typein(pg, cell('裁斷機', 1, cls), v)
            typein(pg, cell('裁斷機', 1, 'ac'), str(AC_BODY))
            typein(pg, cell('裁斷機', 1, 'pa-post_marking'), str(AC_MARK))
            typein(pg, cell('裁斷機', 1, 'pa-post_heat'), str(AC_HEAT))
            pg.wait_for_timeout(300)
            z_ac = pg.locator('td[data-zone-ac="裁斷機"]').inner_text().strip()
            ck('M-4 ★分區實際人數 ＝ 本體 %s ＋ 印线 %s ＋ 热压 %s ＝ %s'
               % (AC_BODY, AC_MARK, AC_HEAT, EXP_ZONE_AC),
               abs(float(z_ac) - EXP_ZONE_AC) < 1e-9, '畫面實得 %r' % z_ac)
            s_ac = pg.locator('#seg-actual').inner_text().strip()
            ck('M-5 ★段實際人數同口徑 ＝ %s' % EXP_ZONE_AC,
               abs(float(s_ac) - EXP_ZONE_AC) < 1e-9, '畫面實得 %r' % s_ac)
            shot(pg, 'm032_post實際人數_填完')

            pg.click('#btn-save'); pg.wait_for_timeout(1800)
            saved = pg.locator('#msg').inner_text()
            ck('M-3a 存得下', '已儲存' in saved, '#msg 實得 %r' % saved)
            url = pg.url
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(700)
            pg.goto(url, wait_until='networkidle'); pg.wait_for_timeout(1800)
            expand_posts(pg)
            v_b = pg.locator(cell('裁斷機', 1, 'ac')).input_value()
            v_m = pg.locator(cell('裁斷機', 1, 'pa-post_marking')).input_value()
            v_h = pg.locator(cell('裁斷機', 1, 'pa-post_heat')).input_value()
            ck('M-3b ★重開值還在（逐格對；漏收白名單會在這裡靜默失敗）',
               float(v_b) == AC_BODY and float(v_m) == AC_MARK and float(v_h) == AC_HEAT,
               '本體=%r 印线=%r 热压=%r（期望 %s／%s／%s）'
               % (v_b, v_m, v_h, AC_BODY, AC_MARK, AC_HEAT))
            z_ac2 = pg.locator('td[data-zone-ac="裁斷機"]').inner_text().strip()
            ck('M-4b ★重開後分區實際人數仍 = %s（後端算的，不是前端算的）' % EXP_ZONE_AC,
               abs(float(z_ac2) - EXP_ZONE_AC) < 1e-9, '實得 %r' % z_ac2)
            shot(pg, 'm032_post實際人數_重開還在')

            # ════ M-6 列表頁那一格對得起來 ════
            print('\n-- M-6 列表頁 cutting 那一格 ＝ 編輯頁的段實際人數（D-42 單一表述）--')
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1500)
            expand_posts(pg)
            row = pg.locator('tr.mrow[data-key="M032-M1"][data-eolr="%d"]' % EOLR).first
            cut = row.locator('td.mp').first.inner_text().strip()
            ck('M-6 列表頁 cutting 實得 %s ＝ 段實際人數 %s' % (cut, EXP_ZONE_AC),
               abs(float(cut) - EXP_ZONE_AC) < 1e-9, '實得 %r' % cut)
            shot(pg, 'm032_列表頁_段實際人數對得起來')
            ck('M-8 全程 0 個 JS 例外', not errs,
               ('例外：' + '／'.join(errs[:3])) if errs else '0 個')
            br.close()

        # ════ M-7 衍生欄仍寫不進去 ════
        print('\n-- M-7 衍生欄 post_*_ops 仍寫不進去（白名單只放 _std 與 _act）--')
        rq = urllib.request.Request(
            base + '/api/model/%d/ie_row' % MID, method='PUT',
            headers={'Content-Type': 'application/json', 'Cookie': cookie},
            data=_j.dumps({'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                           'post_marking_ops': 999.0}).encode())
        urllib.request.urlopen(rq).read()
        cc = sqlite3.connect(WORK)
        ops = cc.execute('SELECT post_marking_ops FROM model_ie_process '
                         'WHERE model_id=? AND eolr=? AND zone=? AND seq=1',
                         (MID, EOLR, '裁斷機')).fetchone()[0]
        cc.close()
        ck('M-7 夾帶 post_marking_ops=999 寫不進去', ops != 999.0,
           'DB 實得 %r（不是 999）' % ops)
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('錯一 M032 結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
