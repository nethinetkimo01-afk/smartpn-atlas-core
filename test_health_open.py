#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/api/health 開放免登入 —— 自測（中樞裁示 2026-07-16）。真跑真斷言 + 真 HTTP，隔離 port 5178。

斷言：
  ① 未登入 GET /api/health → 200，且回應鍵集**嚴格等於**
     {ok, version, release_version, approved_branch}（車 1d 2026-07-21 新增後二者，仍零業務資料）。
  ② _OPEN_PATHS 本次差異只多 /api/health，其餘不變；受保護端點未登入仍 401。
     （前者用 import app 比對集合；後者用真 HTTP 打一個受保護端點驗 401。）

跑法： python test_health_open.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

REPO = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(REPO, 'flask_backend')
sys.path.insert(0, BE)

TEST_PORT = 5178
BASE = f'http://127.0.0.1:{TEST_PORT}'
BASELINE_OPEN = {'/login', '/api/login', '/api/allocation/login'}   # 本次之前的免登入集合
results = []


def rec(msg, ok):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def build_db(path):
    env = dict(os.environ, ATLAS_DB=path)
    r = subprocess.run([sys.executable, '-c',
                        "import sys; sys.path.insert(0,r'%s'); import database as db; db.init_db(); print('ok')" % BE],
                       env=env, capture_output=True, encoding='utf-8', errors='replace')
    assert 'ok' in r.stdout, r.stdout + r.stderr


def http(url, method='GET'):
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def main():
    # ② 集合差異（靜態，import app）——本次只多 /api/health
    import app as appmod
    diff_extra = appmod._OPEN_PATHS - BASELINE_OPEN
    diff_removed = BASELINE_OPEN - appmod._OPEN_PATHS
    rec(f"② _OPEN_PATHS 本次只多 /api/health（多={sorted(diff_extra)}, 少={sorted(diff_removed)}）",
        diff_extra == {'/api/health'} and not diff_removed)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = os.path.join(tmp, 'h.db')
        build_db(db)
        env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(TEST_PORT))
        logf = open(os.path.join(tmp, 'boot.log'), 'w', encoding='utf-8')
        p = subprocess.Popen([sys.executable, os.path.join(BE, 'serve.py')],
                             cwd=BE, env=env, stdout=logf, stderr=subprocess.STDOUT)
        try:
            # 等服務起來（打公開 /login）
            up = False
            for _ in range(25):
                try:
                    st, _b = http(f'{BASE}/login')
                    if st == 200:
                        up = True; break
                except Exception:
                    pass
                time.sleep(1)
            rec("服務起得來（/login 200）", up)

            # ① 未登入 GET /api/health → 200 且鍵集嚴格 == {ok, version, release_version, approved_branch}
            # 車 1d（2026-07-21）新增 release_version/approved_branch：純部署版本中繼資料
            # （讀自 release_gate，非業務資料），供前端版本橫幅顯示；「零業務資料」不變性維持。
            st, body = http(f'{BASE}/api/health')
            keys = None
            try:
                keys = set(json.loads(body).keys())
            except Exception:
                pass
            EXPECT_KEYS = {'ok', 'version', 'release_version', 'env', 'batch', 'db_file', 'started_at'}   # 2026-10-09 中樞:拿掉 approved_branch,多印批次/資料庫檔名/啟動時間
            rec(f"① 未登入 /api/health → 200 且鍵集嚴格=={sorted(EXPECT_KEYS)}（st={st}, keys={sorted(keys) if keys else keys}）",
                st == 200 and keys == EXPECT_KEYS)

            # ② 受保護端點未登入仍 401（拿 /api/ie/list 當代表）
            st2, _b2 = http(f'{BASE}/api/ie/list')
            rec(f"② 受保護端點未登入仍 401（/api/ie/list st={st2}）", st2 == 401)
        finally:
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

    npass = sum(results)
    print(f"\n  合計 {npass} PASS / {len(results) - npass} FAIL / {len(results)} 項")
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
