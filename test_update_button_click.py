# -*- coding: utf-8 -*-
"""更新鈕真點擊驗收(R6:真點擊、不搜字串;D-46:全按鈕真點)—— 咬住現行規格。

【2026-10-19 改正(往來 003_中樞_五項裁定與包B範圍_20261019.md 第三項末段)】
  中樞裁:「方向反了 …… 更新鈕修正單仍要求要有 …… 不是作廢,是紅向本身寫反了 → 改正紅向,使其咬住規格現行要求」。
  上一版測的是舊三頁(/ie、/、/ie/1/detail)的 #btn-update 導向 /selfcheck —— 那三顆舊鈕已由 commit 5ea51ab(C-007)移除,
  上一版因此印「作廢待裁」exit 3。但現行規格仍要更新鈕,而它現在在【IE 總表】(ie_list.html,/ie-list)的工具列上。
  ⇒ 本檔改測現行那一顆。

規格依據(DC\\1_規格\\M1_IE\\歷史修正單\\):
  規格書修正單_20261009_工具列按鈕與更新鈕.md
    :3   來源「附 IE 總表工具列截圖」(⇒ 鈕在 IE 總表工具列)
    :25  條 7「旁邊的版本說明文字拿掉 …… 工具列上只留一顆按鈕」
    :26  條 8「按鈕字:「更新」兩字,不隨狀態改字」
    :28  條 9a「綠色 · 可按 —— 共享路徑有比目前版本新的更新包」
    :29  條 9b「灰色 · 按不動 —— 已是最新。要真的 disabled,點下去沒有任何反應」
    :31  條 10「滑過按鈕顯示提示(目前版本、有無新版、新版版號)」
    :32  條 11「取不到共享路徑時 …… 按鈕灰色按不動,提示寫「連不到更新路徑」」
    :33  條 12「更新鈕只有 manager 以上看得到(維持 規格書修正單_20261007_129取包 原規)」
    :34  條 13「更新的結果不寫在工具列:成功或失敗一律用既有的訊息區顯示,失敗要給錯誤編號與一句白話」
    :41/:42/:44/:46  驗收 (d)(e)(g)(i)
  規格書修正單_20261007_129取包.md
    :18  條 5「按下去之後,照更新鍵既有流程走:備份 → 換程式 → 重啟 → 檢查 → 失敗自動退回」
    :19  條 6「權限不變:只有 manager 看得到、按得動;editor、viewer、admin 看不到,直打 API 回 403」
    :26  驗收 (a)「manager 開 IE 總表,更新鍵是反灰的、按不下去」

量法(隔離服務,埠預設 5980,可用 CLICK_PORT 指定;只用 5970-5989):
  V1 manager 開 /ie-list → #btn-update 恰好 1 顆、字 =「更新」
  V2 鈕旁沒有任何文字(#updwrap 文字 =「更新」)
  V3 灰色態(真狀態:隔離樹沒有 update_source.json ⇒ 連不到更新路徑)→ disabled、滑過提示含「連不到更新路徑」、
     硬點一下 → 沒有確認框、沒有送出 /api/update/apply
  V4 綠色態(瀏覽器攔 /api/update/status 回「有第 N 批、連得到」)→ 可按、綠色(class go);真點 → 確認框「要更新到第 N 批嗎?」
     → 按確定 → 瀏覽器真的送出 POST /api/update/apply(★被瀏覽器攔下、回假失敗,不會真的更新)→ 訊息區顯示錯誤編號
  V5 editor / viewer / admin 開 /ie-list → #btn-update 節點數 0
  紅向(破壞打在產品碼 ie_list.html:瀏覽器攔 /ie-list 回應,RF.replace_once 錨點恰好一次;磁碟上的檔不動):
    R1 拿掉鈕(innerHTML 不放 <button>)→ V1 必紅
    R2 解綁(onclick = null)→ V4 必紅
★/api/update/apply 在每一輪都被瀏覽器攔下(page.route),隔離服務也沒有更新來源設定 ⇒ 不可能真的觸發更新。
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
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(HERE, 'flask_backend')
sys.path.insert(0, os.path.join(HERE, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)

PORT = int(os.environ.get('CLICK_PORT', '5980'))
if not (5970 <= PORT <= 5989):
    raise SystemExit('CLICK_PORT 只准 5970-5989(實得 %d)' % PORT)
BASE = 'http://127.0.0.1:%d' % PORT
OUT = os.environ.get('SMARTPN_TEST_OUT') or tempfile.gettempdir()
WORK = os.path.join(OUT, 'updbtn_%d.db' % os.getpid())
PW = 'uitest2026'
USERS = [('mgr', '測試主管', 'manager'), ('ed', '測試編輯', 'data_entry'),
         ('ro', '測試唯讀', 'read_only'), ('adm', '測試管理', 'admin')]
FAKE_BATCH = 999
GREEN_STATUS = {'ok': True, 'current': 1, 'running': False, 'progress': None, 'build': 'TEST', 'batch_verified': True,
                'latest': None, 'available': {'batch': FAKE_BATCH}, 'reachable': True, 'reach_code': None,
                'poll_timeout_s': 960, 'field_lock': False}
FAKE_APPLY = {'ok': False, 'code': 'E-TEST-01', 'error': '測試攔截,沒有真的更新'}

# ── 紅向:破壞打在產品碼 ie_list.html(錨點逐字取自 ie_list.html initUpdateKey())──
RED = {
    'R1 拿掉更新鈕': ('V1', "w.innerHTML = '<button class=\"btn\" id=\"btn-update\" disabled>更新</button>';",
                   "w.innerHTML = '';"),
    'R2 更新鈕解綁(onclick = null)': ('V4', "document.getElementById('btn-update').onclick = applyUpdate;",
                                 "document.getElementById('btn-update').onclick = null;"),
}

RESULTS = []


def record(t, ok, d=''):
    RESULTS.append((t, bool(ok)))
    print('%s %s' % ('[綠]' if ok else '[紅]', t))
    for ln in str(d).splitlines():
        if ln.strip():
            print('     ' + ln)


def build_db():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK)
    migrate.apply_all(c, verbose=False)
    c.commit(); c.close()
    for un, dn, role in USERS:
        r = db.create_user(un, dn, role, PW)
        if not (r or {}).get('ok', True):
            raise SystemExit('建帳號失敗 %s:%s' % (un, r))


def port_free(p):
    s = socket.socket()
    try:
        s.bind(('127.0.0.1', p)); return True
    except OSError:
        return False
    finally:
        s.close()


def wait_health(t=40):
    end = time.time() + t
    while time.time() < end:
        try:
            with urllib.request.urlopen(BASE + '/api/health', timeout=3) as f:
                if f.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def measure(br, red=None):
    """量一輪。red = None(正向)或 RED 的鍵。回 [(fid, ok, 觀測值)]。破壞沒下成功 → 丟 RF.RedInvalid。"""
    obs = []
    mech = {}

    def new_page(user, green=False):
        ctx = br.new_context(viewport={'width': 1400, 'height': 900})
        r = ctx.request.post(BASE + '/api/login', data=json.dumps({'username': user, 'password': PW}),
                             headers={'Content-Type': 'application/json'})
        j = r.json()
        if not j.get('ok') or j.get('must_change_password'):
            raise RuntimeError('登入失敗 %s:%s' % (user, j))
        pg = ctx.new_page()
        posts = []

        def on_apply(route):                         # ★每一輪都攔:不可能真的觸發更新
            posts.append(route.request.method)
            route.fulfill(status=200, content_type='application/json', body=json.dumps(FAKE_APPLY))
        pg.route('**/api/update/apply', on_apply)
        if green:
            pg.route('**/api/update/status', lambda route: route.fulfill(
                status=200, content_type='application/json', body=json.dumps(GREEN_STATUS)))
        if red:
            _tg, old, new = RED[red]

            def on_page(route):
                resp = route.fetch()
                body = resp.text()
                try:
                    body = RF.replace_once(body, old, new)
                    mech['hit'] = mech.get('hit', 0) + 1
                except RF.RedInvalid as e:
                    mech['err'] = str(e)
                route.fulfill(response=resp, body=body)
            pg.route('**/ie-list', on_page)
        return ctx, pg, posts

    def open_list(pg):
        pg.goto(BASE + '/ie-list', wait_until='domcontentloaded')
        try:
            pg.wait_for_selector('#btn-reload', state='attached', timeout=10000)
        except Exception:
            pass
        pg.wait_for_timeout(2500)                    # initUpdateKey 在 loadAll 之後才跑;refreshUpdateKey 再問一次狀態

    # ── V1 / V2 / V3:manager,真狀態(連不到更新路徑)──
    ctx, pg, posts = new_page('mgr')
    open_list(pg)
    n = pg.locator('#btn-update').count()
    txt = pg.locator('#btn-update').first.inner_text().strip() if n else None
    ok = (n == 1 and txt == '更新')
    obs.append(('V1', ok, [n, txt]))
    record('V1 manager 開 IE 總表 → 更新鈕恰好 1 顆、字 =「更新」(工具列按鈕與更新鈕.md:26 條 8、:33 條 12;129取包.md:26 (a))',
           ok, '實得 節點數 %d、字 %r' % (n, txt))
    wtxt = pg.locator('#updwrap').first.inner_text().strip() if pg.locator('#updwrap').count() else None
    ok = (wtxt == '更新')
    obs.append(('V2', ok, wtxt))
    record('V2 更新鈕旁沒有任何文字(工具列按鈕與更新鈕.md:25 條 7、:41 (d))', ok, '實得 #updwrap 文字 %r' % (wtxt,))
    if n:
        dis = pg.locator('#btn-update').first.is_disabled()
        try:
            pg.hover('#updwrap', timeout=3000); pg.wait_for_timeout(300)
        except Exception:
            pass
        tip = pg.evaluate("(document.getElementById('updtip')||{}).textContent||''")
        try:
            pg.click('#btn-update', force=True, timeout=3000)
        except Exception:
            pass
        pg.wait_for_timeout(1200)
        dlg = pg.locator('#atlas-dlg-ok').count() > 0 and pg.locator('#atlas-dlg-ok').first.is_visible()
        g3 = [dis, '連不到更新路徑' in tip, dlg, len(posts)]
    else:
        g3 = ['沒有鈕']
    ok = (g3 == [True, True, False, 0])
    obs.append(('V3', ok, g3))
    record('V3 連不到更新路徑 → 灰色按不動、滑過提示「連不到更新路徑」、硬點沒有任何反應'
           '(工具列按鈕與更新鈕.md:29 條 9b、:32 條 11、:44 (g))', ok,
           '實得 [disabled, 提示含「連不到更新路徑」, 跳確認框, 送出 apply 次數] = %s' % (g3,))
    ctx.close()

    # ── V4:manager,綠色態(有新版、連得到)──
    ctx, pg, posts = new_page('mgr', green=True)
    open_list(pg)
    if pg.locator('#btn-update').count():
        b = pg.locator('#btn-update').first
        en = not b.is_disabled()
        go = 'go' in (b.get_attribute('class') or '')
        try:
            b.click(timeout=3000)
        except Exception:
            pass
        pg.wait_for_timeout(1200)
        dlg = pg.locator('#atlas-dlg-ok').count() > 0 and pg.locator('#atlas-dlg-ok').first.is_visible()
        dmsg = pg.evaluate("document.body.innerText").find('要更新到第 %d 批' % FAKE_BATCH) >= 0 if dlg else False
        if dlg:
            pg.click('#atlas-dlg-ok')
            pg.wait_for_timeout(1500)
        m = pg.evaluate("(document.getElementById('msg')||{}).textContent||''")
        g4 = [en, go, dlg, dmsg, posts.count('POST'), FAKE_APPLY['code'] in m]
    else:
        g4 = ['沒有鈕']
    ok = (g4 == [True, True, True, True, 1, True])
    obs.append(('V4', ok, g4))
    record('V4 有新版 → 綠色可按;真點 → 確認框「要更新到第 N 批嗎?」→ 確定 → 送出 POST /api/update/apply → 失敗結果帶錯誤編號顯示在訊息區'
           '(工具列按鈕與更新鈕.md:28 條 9a、:34 條 13、:42 (e);129取包.md:18 條 5)', ok,
           '實得 [可按, 綠色 go, 跳確認框, 框內「要更新到第 %d 批」, POST apply 次數, 訊息區有 %s] = %s'
           % (FAKE_BATCH, FAKE_APPLY['code'], g4))
    ctx.close()

    # ── V5:editor / viewer / admin 看不到 ──
    g5 = {}
    for un in ('ed', 'ro', 'adm'):
        ctx, pg, _p = new_page(un)
        open_list(pg)
        g5[un] = [pg.locator('#btn-reload').count(), pg.locator('#btn-update').count()]   # 錨:頁有載出來(重新載入鈕在)
        ctx.close()
    ok = all(v == [1, 0] for v in g5.values())
    obs.append(('V5', ok, g5))
    record('V5 editor / viewer / admin 開 IE 總表 → 更新鈕節點數 0(錨:同頁重新載入鈕在)'
           '(工具列按鈕與更新鈕.md:33 條 12、:46 (i);129取包.md:19 條 6)', ok,
           '實得 {帳號: [重新載入鈕數, 更新鈕數]} = %s' % g5)

    if red:
        if mech.get('err'):
            raise RF.RedInvalid(mech['err'])
        if not mech.get('hit'):
            raise RF.RedInvalid('破壞沒下成功:/ie-list 回應一次都沒被改到')
    return obs


def main():
    if not port_free(PORT):
        print('埠 %d 被佔用,不跑' % PORT)
        return 2
    build_db()
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(PORT), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    verdicts = []
    try:
        if not wait_health():
            record('P0 隔離服務起得來', False, BASE)
            return 1
        record('P0 隔離服務起得來', True, BASE)
        with sync_playwright() as pw:
            br = pw.chromium.launch(headless=True)
            print('\n── 正向(產品原樣)──')
            pos = measure(br)
            base = RF.observations(pos)
            n_pos = len(RESULTS)
            for name, (tg, _o, _n) in RED.items():
                print('\n── 紅向:%s(被測 %s)──' % (name, tg))
                mech, res = None, []
                try:
                    res = measure(br, red=name)
                except RF.RedInvalid as e:
                    mech = str(e)
                v = RF.judge(name, tg, base, res, mech)
                verdicts.append(v)
                print('  ' + v.line())
            del RESULTS[n_pos:]                      # 紅向那幾輪的紅不算進正向合計
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
        try:
            os.remove(WORK)
        except Exception:
            pass
    for v in verdicts:
        record('紅向框架判有效:%s' % v.name, v.counted, v.why)
    p = sum(1 for _, ok in RESULTS if ok); t = len(RESULTS)
    print('\n' + '=' * 60)
    print('更新鈕真點擊驗收:%d/%d %s' % (p, t, '全綠' if p == t else '有紅'))
    print('紅向框架:' + RF.summary(verdicts))
    print('=' * 60)
    return 0 if p == t else 1


if __name__ == '__main__':
    sys.exit(main())
