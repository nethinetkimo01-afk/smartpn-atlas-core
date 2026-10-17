#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中樞裁1：版本橫幅條件化 —— 自測（D-51 本尊律 + D-46 使用者級模擬）。

中樞裁定：**正式(production)設定下絕不可顯示版本橫幅**——否則 release 推上 129 後，
正式機會被橫幅標成「測試環境」，比沒橫幅更嚴重。橫幅只准在 sandbox/測試設定顯示。

做法（server 端條件化，見 flask_backend/app.py）：
  - /api/health 回應新增 env 鍵（目前 DB 的 db_identity kind；讀不到 fail-safe 回 production）。
  - /version_banner.js 改顯式路由：env=='production' → no-op；否則 → 真正的橫幅 JS。
  - 顯式路由優先於 static_folder='..' 的萬用靜態規則，正式機根本拿不到會渲染的 JS。

驗證分兩層：
  A) Playwright headless(chromium) 驗**渲染後 DOM**（若可用）——對 /、/ie、/bianche、
     /selfcheck 四頁：production 設定斷言 DOM 內無 #smartpn-version-banner；
     sandbox(test) 設定斷言 DOM 內有 #smartpn-version-banner 且文字含「SmartPN 版本」。
  B) 資產內容層（一律跑，不論 Playwright 是否可用）：GET /version_banner.js 直接比對
     內容（production=no-op、sandbox=真JS）、GET /api/health 的 env 鍵。

紅向實證：把 version_banner_js() 的環境判斷拿掉（改回無條件回真 JS，模擬中樞裁1前的
舊行為）→ production 設定下橫幅竟出現 → 斷言應轉紅；復原 → 應轉綠。印出紅→綠數字。

真跑真 Flask（waitress, port 5799，非 5000）、真 HTTP、隔離暫存 schema-only DB，
自建自刪，self-contained。**絕不碰 port 5000 / main / release / 129 / 真庫**。

cp950 安全：所有 print 皆 errors='replace'；所有 subprocess 皆 encoding='utf-8'（不用
text=True 系統預設）。

跑法： python test_1d_banner_conditional.py
"""
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

REPO = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(REPO, 'flask_backend')
APP_PY = os.path.join(BE, 'app.py')
sys.path.insert(0, BE)
sys.path.insert(0, os.path.join(REPO, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
OBS = None   # 紅向框架:收集 (fid, ok, got);got = 被測產品行為的實際值

SIM_PORT = 5799
assert SIM_PORT != 5000, '自測絕不可用 5000（那是 Jim 本機 serve.py，watchdog 護航）'
BASE = f'http://127.0.0.1:{SIM_PORT}'

TEST_USER = 'car1d_cond_test'
TEST_PW = 'Car1dCond!2026'

PAGES = ['/', '/ie', '/bianche', '/selfcheck']

results = []

# Playwright 可用性偵測（一次性）
_PLAYWRIGHT_OK = False
_PLAYWRIGHT_IMPORT_ERR = ''
try:
    from playwright.sync_api import sync_playwright  # noqa: F401
    _PLAYWRIGHT_OK = True
except Exception as e:
    _PLAYWRIGHT_IMPORT_ERR = str(e)


def rec(msg, ok, track=True, fid=None, got=None):
    """track=False：只印證據（紅向實證刻意製造的紅），不計入最終總表。
    fid/got:紅向框架觀測值(OBS 開著時收集)。"""
    if track:
        results.append(ok)
    if fid is not None and OBS is not None:
        OBS.append((fid, bool(ok), got))
    label = f"  {'PASS' if ok else 'FAIL'}{'' if track else '(證據，不計總表)'} — {msg}"
    try:
        print(label, flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(label.encode(enc, 'replace').decode(enc, 'replace') + '\n')
    return ok


def _emit(msg=''):
    try:
        print(msg)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def build_db_with_user(path, kind):
    """建 schema-only 隔離 DB + 一個測試登入帳號，並讓 init_db() 依 ATLAS_DB_KIND 自動
    烙印 kind（見 database.py 的「全新 DB 自動烙印身分」段：只對 _is_new 的全新 DB 生效，
    不動任何既有庫）。自建自刪，不碰任何真庫。"""
    env = dict(os.environ, ATLAS_DB=path, ATLAS_DB_KIND=kind)
    code = (
        "import sys; sys.path.insert(0, r'%s'); import database as db; "
        "db.init_db(); "
        "r = db.create_user(%r, %r, 'read_only', %r); "
        "assert r.get('ok'), r; "
        "import db_identity as di; ident = di.read_identity(di._ro(r'%s')); "
        "assert ident and ident['kind'] == %r, ('brand mismatch', ident); "
        "print('ok')" % (BE, TEST_USER, TEST_USER, TEST_PW, path, kind)
    )
    r = subprocess.run([sys.executable, '-c', code], env=env,
                        capture_output=True, encoding='utf-8', errors='replace')
    assert 'ok' in (r.stdout or ''), (r.stdout or '') + (r.stderr or '')


def http_get(url, opener=None):
    req = urllib.request.Request(url, method='GET')
    _open = (opener.open if opener else urllib.request.urlopen)
    try:
        with _open(req, timeout=8) as resp:
            return resp.status, resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def http_post_json(url, payload, opener=None):
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, method='POST',
                                  headers={'Content-Type': 'application/json'})
    _open = (opener.open if opener else urllib.request.urlopen)
    try:
        with _open(req, timeout=8) as resp:
            return resp.status, resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def start_server(db_path, tmp, kind):
    env = dict(os.environ, ATLAS_DB=db_path, ATLAS_PORT=str(SIM_PORT),
               ATLAS_DB_KIND=kind, SKIP_SCHEMA_GUARD='1')
    logf = open(os.path.join(tmp, f'boot_{int(time.time()*1000)}.log'), 'w', encoding='utf-8')
    p = subprocess.Popen([sys.executable, os.path.join(BE, 'serve.py')],
                         cwd=BE, env=env, stdout=logf, stderr=subprocess.STDOUT)
    up = False
    for _ in range(30):
        try:
            st, _b = http_get(f'{BASE}/login')
            if st == 200:
                up = True
                break
        except Exception:
            pass
        time.sleep(1)
    return p, logf, up


def stop_server(p, logf):
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=8)
        except Exception:
            p.kill()
    try:
        logf.close()
    except Exception:
        pass
    time.sleep(0.5)


def login(opener):
    st, body = http_post_json(f'{BASE}/api/login',
                               {'username': TEST_USER, 'password': TEST_PW}, opener=opener)
    try:
        ok = json.loads(body).get('ok')
    except Exception:
        ok = False
    rec(f"登入測試帳號 {TEST_USER}（st={st}, ok={ok}）", st == 200 and ok)
    return st == 200 and ok


# ── B 層：資產內容層（不論 Playwright 是否可用皆跑）────────────────────────────

def assertion_health_env(label_prefix, expect_env, track=True):
    st, body = http_get(f'{BASE}/api/health')
    try:
        d = json.loads(body)
    except Exception:
        d = {}
    env = d.get('env')
    ok = (st == 200) and (env == expect_env)
    rec(f"{label_prefix} GET /api/health st={st}, env={env!r}（期望={expect_env!r}）", ok, track=track,
        fid='health_env', got=[st, env])
    return ok


def assertion_banner_js_content(label_prefix, opener, expect_noop, track=True):
    st, body = http_get(f'{BASE}/version_banner.js', opener=opener)
    is_noop = 'production: version banner disabled' in body
    has_real = 'smartpn-version-banner' in body and 'renderBanner' in body
    if expect_noop:
        ok = (st == 200) and is_noop and not has_real
        rec(f"{label_prefix} GET /version_banner.js st={st}, 為 no-op（不含真橫幅邏輯）={is_noop and not has_real}",
            ok, track=track, fid='banner_js', got=[st, is_noop, has_real])
    else:
        ok = (st == 200) and has_real and not is_noop
        rec(f"{label_prefix} GET /version_banner.js st={st}, 為真橫幅 JS（含 renderBanner/横幅 id）={has_real and not is_noop}",
            ok, track=track)
    return ok


# ── A 層：Playwright DOM 層 ───────────────────────────────────────────────────

def _login_context_pw(pw_context):
    """用 playwright APIRequestContext 登入，cookie 會自動併入同一 browser context 的
    cookie jar，之後 page.goto() 會自動帶上 session cookie。"""
    r = pw_context.request.post(f'{BASE}/api/login',
                                 data=json.dumps({'username': TEST_USER, 'password': TEST_PW}),
                                 headers={'Content-Type': 'application/json'})
    try:
        ok = r.json().get('ok')
    except Exception:
        ok = False
    rec(f"[Playwright] 登入測試帳號 {TEST_USER}（status={r.status}, ok={ok}）", r.status == 200 and ok)
    return r.status == 200 and ok


def playwright_dom_assertions(label_prefix, expect_banner, track=True):
    """對四頁跑 Playwright headless，斷言 DOM 內橫幅有無（依 expect_banner）。
    回傳 dict page -> ok。"""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context(base_url=BASE)
            if not _login_context_pw(context):
                rec(f"{label_prefix} Playwright 登入失敗，四頁 DOM 斷言略過", False, track=track)
                browser.close()
                return out
            for path in PAGES:
                page = context.new_page()
                try:
                    page.goto(BASE + path, wait_until='networkidle', timeout=15000)
                    # version_banner.js 是 fetch('/api/health') 後才渲染，networkidle 後再等
                    # 一小段確保 microtask/then-chain 跑完（fail-safe 之外的競態緩衝）。
                    page.wait_for_timeout(300)
                    loc = page.locator('#smartpn-version-banner')
                    cnt = loc.count()
                    text = loc.first.text_content() if cnt else ''
                except Exception as e:
                    cnt, text = -1, f'(頁面載入例外：{e})'
                if expect_banner:
                    ok = (cnt == 1) and bool(text) and ('SmartPN 版本' in text)
                    rec(f"{label_prefix} {path} DOM 有 #smartpn-version-banner 且文字含「SmartPN 版本」"
                        f"（count={cnt}, text={text!r}）", ok, track=track)
                else:
                    ok = (cnt == 0)
                    rec(f"{label_prefix} {path} DOM 無 #smartpn-version-banner（count={cnt}）", ok, track=track,
                        fid='dom:' + path, got=cnt)
                out[path] = ok
                page.close()
        finally:
            browser.close()
    return out


# ── 一輪完整驗證（給定 kind、期望 banner 有無）───────────────────────────────

def run_setting(kind, expect_banner, use_playwright, track=True):
    label = f'[{kind}]'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db_path = os.path.join(tmp, f'{kind}.db')
        build_db_with_user(db_path, kind)

        p, logf, up = start_server(db_path, tmp, kind)
        rec(f'{label} 服務起得來（/login 200，port {SIM_PORT}）', up, track=track)
        page_results = {}
        try:
            if up:
                # B 層：資產內容
                assertion_health_env(label, kind, track=track)
                cj = http.cookiejar.CookieJar()
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                if login(opener):
                    assertion_banner_js_content(label, opener, expect_noop=not expect_banner, track=track)

                # A 層：Playwright DOM（若可用）
                if use_playwright:
                    page_results = playwright_dom_assertions(label, expect_banner, track=track)
        finally:
            stop_server(p, logf)
        return page_results


def red_demo(use_playwright, base_obs):
    """紅向實證(紅向框架):把 version_banner_js() 的環境判斷拿掉(改回中樞裁1前的無條件行為),
    在 production 設定下跑【與正向同一組斷言】(expect_banner=False / expect_noop=True),
    用 RF.judge 比對被測觀測值(/version_banner.js 內容、四頁 DOM 橫幅數)與正向不同、且被測斷言翻紅;
    復原後同一斷言應轉綠。破壞走 RF.replace_once(原本 `assert original_block in original` 是恆等式)。"""
    global OBS
    with open(APP_PY, 'r', encoding='utf-8') as f:
        original = f.read()

    START = "@app.route('/version_banner.js')\ndef version_banner_js():"
    END = "\n\n# ── Frontend"
    mech, broken_content = None, None
    try:
        if original.count(START) != 1:
            raise RF.RedInvalid('破壞沒下成功:START 錨點出現 %d 次' % original.count(START))
        si = original.index(START)
        ei = original.index(END, si)
        original_block = original[si:ei]
        broken_block = (
            "@app.route('/version_banner.js')\n"
            "def version_banner_js():\n"
            "    # ★紅向實證用：拿掉環境判斷，模擬裁1前的無條件行為（測試腳本會自動復原）\n"
            "    with open(os.path.join(_repo_root(), 'version_banner.js'), 'r', encoding='utf-8') as f:\n"
            "        body = f.read()\n"
            "    resp = app.response_class(body, mimetype='application/javascript')\n"
            "    resp.headers['Cache-Control'] = 'no-cache'\n"
            "    return resp"
        )
        broken_content = RF.replace_once(original, original_block, broken_block)
    except (RF.RedInvalid, ValueError) as ex:
        mech = str(ex)

    targets = ['banner_js'] + (['dom:' + pth for pth in PAGES] if use_playwright else [])
    red_rows = []
    green_ok = None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db_path = os.path.join(tmp, 'red.db')
        build_db_with_user(db_path, 'production')

        if broken_content is not None:
            # ── 紅：拿掉環境判斷 ──
            with open(APP_PY, 'w', encoding='utf-8') as f:
                f.write(broken_content)
            try:
                p, logf, up = start_server(db_path, tmp, 'production')
                try:
                    if up:
                        OBS = red_rows
                        cj = http.cookiejar.CookieJar()
                        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                        login(opener)
                        assertion_banner_js_content('[紅向-改壞後-production]', opener, expect_noop=True, track=False)
                        if use_playwright:
                            playwright_dom_assertions('[紅向-改壞後-production]', expect_banner=False, track=False)
                        OBS = None
                finally:
                    stop_server(p, logf)
            finally:
                OBS = None
                # ── 復原：無論如何都要把 app.py 寫回原始內容 ──
                with open(APP_PY, 'w', encoding='utf-8') as f:
                    f.write(original)

        with open(APP_PY, 'r', encoding='utf-8') as f:
            restored = f.read()
        rec("復原 app.py 內容與原始逐字元一致", restored == original)

        # ── 綠：復原後重新起服務，production 設定應恢復「無橫幅」──
        p, logf, up = start_server(db_path, tmp, 'production')
        assert up, '紅向實證：服務起不來（復原後）'
        try:
            if use_playwright:
                pr = playwright_dom_assertions('[紅向-復原後-production]', expect_banner=False, track=False)
                green_ok = bool(pr.get('/'))
            else:
                cj = http.cookiejar.CookieJar()
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                login(opener)
                green_ok = assertion_banner_js_content('[紅向-復原後-production]', opener,
                                                        expect_noop=True, track=False)
        finally:
            stop_server(p, logf)

    v = RF.judge('拿掉 version_banner_js() 環境判斷', targets, base_obs, red_rows, mech)
    _emit('  ' + v.line())
    rec("紅向框架判定:%s" % v.state, v.counted)
    rec("紅向實證：復原後 production 設定下橫幅『不出現』＝綠（green_ok 應為 True）", green_ok is True)
    _emit('紅向框架:' + RF.summary([v]))
    return v


def main():
    _emit('=' * 78)
    _emit('中樞裁1：版本橫幅條件化 —— 自測（port %d，非 5000）' % SIM_PORT)
    _emit('=' * 78)

    if _PLAYWRIGHT_OK:
        _emit('Playwright 可用 → 採用 DOM 層驗證（渲染後 DOM，非只搜靜態 HTML）。')
    else:
        _emit(f'[未驗項] Playwright 不可用（{_PLAYWRIGHT_IMPORT_ERR}）→ 退回資產內容層驗證，'
              'DOM 層本身未驗（D-49）。')

    _emit('-' * 78)
    _emit('設定一：production（正式）—— 期望：四頁皆無橫幅')
    _emit('-' * 78)
    global OBS
    OBS = []
    run_setting('production', expect_banner=False, use_playwright=_PLAYWRIGHT_OK)
    base_obs = RF.observations(OBS)   # 紅向框架:正向觀測值
    OBS = None

    _emit('-' * 78)
    _emit('設定二：test（sandbox）—— 期望：四頁皆有橫幅')
    _emit('-' * 78)
    run_setting('test', expect_banner=True, use_playwright=_PLAYWRIGHT_OK)

    _emit('-' * 78)
    _emit('紅向實證（拿掉環境判斷 → production 設定應轉紅 → 復原 → 應轉綠）')
    _emit('-' * 78)
    red_demo(_PLAYWRIGHT_OK, base_obs)

    npass = sum(results)
    nfail = len(results) - npass
    _emit('=' * 78)
    _emit(f'合計 {npass} PASS / {nfail} FAIL / {len(results)} 項')
    if not _PLAYWRIGHT_OK:
        _emit('[未驗項] DOM 渲染層未驗（Playwright 不可用），以資產內容層（/version_banner.js '
              '內容 + /api/health env）代替。')
    _emit('=' * 78)
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
