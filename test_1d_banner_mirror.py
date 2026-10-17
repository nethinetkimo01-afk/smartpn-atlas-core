#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
車 1d：版本橫幅（release_version 讀自 release_gate + cache-bust）—— 鏡像驗證自測。

D-46 使用者級模擬 + D-51 本尊律「預賽」：真跑真 Flask（waitress, port 5799，非 5000）、
真 HTTP、隔離暫存 schema-only DB，自建自刪，self-contained。**絕不碰 port 5000 / main /
release / 129 / 真庫**——port 5000 是 Jim 本機開機自啟 serve.py（watchdog 護航），零觸碰。

斷言：
  1. GET /api/health → 200，JSON 含 release_version 鍵；且先斷言「有讀到 release」這個
     前提真的成立（00_HANDOFF/RELEASE_GATE.json 有 approved_commit → release_version
     必須非空且 == approved_commit 前 7 碼）——防「綠燈不等於證據」。
  2. GET /（已登入）→ 200，HTML 內含橫幅 script 標籤 + cache-bust query
     （正則 version_banner\\.js\\?v=）。
  3. 紅向實證：把 health() 暫時改成寫死版本號（模擬「沒讀 release」），證明斷言 1 會紅；
     復原後再證明轉綠——證明斷言真的在測東西，不是永遠綠燈。
  4. cp950 安全：本檔所有 print 皆 errors='replace'；所有 subprocess 皆 encoding='utf-8'
     （不用 text=True 系統預設）。

跑法： python test_1d_banner_mirror.py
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
GATE_FILE = os.path.join(REPO, '00_HANDOFF', 'RELEASE_GATE.json')
sys.path.insert(0, BE)
sys.path.insert(0, os.path.join(REPO, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
OBS = None   # 紅向框架:收集 (fid, ok, got);got = 被測產品行為的實際值

SIM_PORT = 5799
assert SIM_PORT != 5000, '鏡像驗證絕不可用 5000（那是 Jim 本機 serve.py，watchdog 護航）'
BASE = f'http://127.0.0.1:{SIM_PORT}'

TEST_USER = 'car1d_mirror_test'
TEST_PW = 'Car1d!Mirror2026'

results = []


def rec(msg, ok, track=True, fid=None, got=None):
    """track=False：只印證據（例如紅向實證刻意製造的紅），不計入最終 PASS/FAIL 總表——
    否則刻意的紅會讓整支測試的 exit code 誤報失敗，反而模糊了『紅向實證本身是綠色證據』。"""
    if track:
        results.append(ok)
    if fid is not None and OBS is not None:
        OBS.append((fid, bool(ok), got))
    try:
        print(f"  {'PASS' if ok else 'FAIL'}{'' if track else '(證據，不計總表)'} — {msg}", flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        label = f"  {'PASS' if ok else 'FAIL'}{'' if track else '(證據，不計總表)'} — {msg}"
        sys.stdout.write(label.encode(enc, 'replace').decode(enc, 'replace') + '\n')
    return ok


def _emit(msg=''):
    try:
        print(msg)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def build_db_with_user(path):
    """建 schema-only 隔離 DB + 一個測試登入帳號（自建自刪，不碰任何真庫）。"""
    env = dict(os.environ, ATLAS_DB=path)
    code = (
        "import sys; sys.path.insert(0, r'%s'); import database as db; "
        "db.init_db(); "
        "r = db.create_user(%r, %r, 'read_only', %r); "
        "assert r.get('ok'), r; print('ok')" % (BE, TEST_USER, TEST_USER, TEST_PW)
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


def start_server(db_path, tmp):
    env = dict(os.environ, ATLAS_DB=db_path, ATLAS_PORT=str(SIM_PORT),
               SKIP_SCHEMA_GUARD='1')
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


def load_expected_release_short():
    try:
        with open(GATE_FILE, 'r', encoding='utf-8') as f:
            g = json.load(f)
        return (g.get('approved_commit') or '')[:7]
    except Exception:
        return ''


def assertion_health_release(label_prefix, track=True):
    """跑一輪 GET /api/health，回傳 (health_ok, health_json)。health_ok = 斷言 1 是否通過。

    track=False：紅向實證刻意製造壞狀態時使用——該次的紅是**證據**，不計入最終總表，
    否則刻意的紅會讓整支測試 exit code 誤報失敗（見 rec() 的說明）。
    """
    expected = load_expected_release_short()
    st, body = http_get(f'{BASE}/api/health')
    try:
        d = json.loads(body)
    except Exception:
        d = {}
    has_key = 'release_version' in d
    # 前提：RELEASE_GATE.json 確實有 approved_commit（先斷言前提真的成立）
    precond_ok = bool(expected)
    rec(f"{label_prefix} 前提：RELEASE_GATE.json 有 approved_commit（expected={expected!r}）", precond_ok, track=track)
    rv = d.get('release_version', None)
    match_ok = precond_ok and bool(rv) and rv == expected
    rec(f"{label_prefix} GET /api/health st={st}, keys含release_version={has_key}, "
        f"release_version={rv!r} == approved_commit前7碼={expected!r}", st == 200 and has_key and match_ok, track=track,
        fid='health_release', got=[st, has_key, rv])
    return (st == 200 and has_key and match_ok), d


def assertion_index_banner(opener):
    st, body = http_get(f'{BASE}/', opener=opener)
    has_tag = bool(re.search(r'version_banner\.js\?v=', body))
    rec(f"GET / st={st}, HTML 含橫幅 script 標籤+cache-bust query（version_banner.js?v=）＝{has_tag}",
        st == 200 and has_tag)
    return st == 200 and has_tag


def login(opener):
    st, body = http_post_json(f'{BASE}/api/login',
                               {'username': TEST_USER, 'password': TEST_PW}, opener=opener)
    try:
        ok = json.loads(body).get('ok')
    except Exception:
        ok = False
    rec(f"登入測試帳號 {TEST_USER}（st={st}, ok={ok}）", st == 200 and ok)
    return st == 200 and ok


def red_demo(base_obs):
    """紅向實證(紅向框架):暫時把 health() 改寫死版本號,RF.judge 比對 /api/health 的 release_version
    觀測值與正向不同、且斷言 1 翻紅;復原後再證明轉綠。破壞走 RF.replace_once(原本 `assert … in` 是恆等式)。"""
    global OBS
    with open(APP_PY, 'r', encoding='utf-8') as f:
        original = f.read()

    START = "@app.route('/api/health', methods=['GET'])\ndef health():"
    END = "\n\n# ── System update"
    mech, broken_content = None, None
    try:
        if original.count(START) != 1:
            raise RF.RedInvalid('破壞沒下成功:START 錨點出現 %d 次' % original.count(START))
        si = original.index(START)
        ei = original.index(END, si)
        original_block = original[si:ei]
        broken_block = (
            "@app.route('/api/health', methods=['GET'])\n"
            "def health():\n"
            "    # ★紅向實證用：暫時寫死版本號，模擬「沒讀 release」（測試腳本會自動復原）\n"
            "    return jsonify({'ok': True, 'version': '1.6', "
            "'release_version': 'DEADC0DE', 'approved_branch': ''})"
        )
        broken_content = RF.replace_once(original, original_block, broken_block)
    except (RF.RedInvalid, ValueError) as ex:
        mech = str(ex)

    red_rows = []
    green_ok = None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db_path = os.path.join(tmp, 'red.db')
        build_db_with_user(db_path)

        if broken_content is not None:
            # ── 紅：把 health() 換成寫死版本 ──
            with open(APP_PY, 'w', encoding='utf-8') as f:
                f.write(broken_content)
            try:
                p, logf, up = start_server(db_path, tmp)
                try:
                    if up:
                        OBS = red_rows
                        assertion_health_release('[紅向-改壞後]', track=False)
                finally:
                    OBS = None
                    stop_server(p, logf)
            finally:
                # ── 復原：無論如何都要把 app.py 寫回原始內容 ──
                with open(APP_PY, 'w', encoding='utf-8') as f:
                    f.write(original)

        # 確認復原內容與原始完全一致
        with open(APP_PY, 'r', encoding='utf-8') as f:
            restored = f.read()
        rec("復原 app.py 內容與原始逐字元一致", restored == original)

        # ── 綠：復原後重新起服務，同一斷言應轉綠 ──
        p, logf, up = start_server(db_path, tmp)
        assert up, '紅向實證：服務起不來（復原後）'
        try:
            green_ok, _ = assertion_health_release('[紅向-復原後]')
        finally:
            stop_server(p, logf)

    v = RF.judge('health() 改寫死版本號', 'health_release', base_obs, red_rows, mech)
    _emit('  ' + v.line())
    rec("紅向框架判定:%s" % v.state, v.counted)
    rec("紅向實證：復原後斷言 1 轉綠（green_ok 應為 True）", green_ok is True)
    _emit('紅向框架:' + RF.summary([v]))
    return v


def main():
    global OBS
    base_obs = {}
    _emit('=' * 78)
    _emit('車 1d 版本橫幅 —— 鏡像驗證（port %d，非 5000）' % SIM_PORT)
    _emit('=' * 78)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db_path = os.path.join(tmp, 'banner.db')
        build_db_with_user(db_path)

        p, logf, up = start_server(db_path, tmp)
        rec('服務起得來（/login 200，port 5799）', up)
        try:
            if up:
                # 斷言 1：/api/health 含 release_version，且與 RELEASE_GATE.json 相符
                OBS = []
                assertion_health_release('斷言1')
                base_obs = RF.observations(OBS)   # 紅向框架:正向觀測值
                OBS = None

                # 斷言 2：/（已登入）含橫幅 script + cache-bust query
                cj = http.cookiejar.CookieJar()
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                if login(opener):
                    assertion_index_banner(opener)
                else:
                    rec('斷言2 略過（登入失敗，無法驗證需登入頁面）', False)
        finally:
            stop_server(p, logf)

    # 斷言 3：紅向實證
    _emit('-' * 78)
    _emit('紅向實證（改壞 health() → 應紅 → 復原 → 應綠）')
    _emit('-' * 78)
    red_demo(base_obs)

    npass = sum(results)
    nfail = len(results) - npass
    _emit('=' * 78)
    _emit(f'合計 {npass} PASS / {nfail} FAIL / {len(results)} 項')
    _emit('=' * 78)
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
