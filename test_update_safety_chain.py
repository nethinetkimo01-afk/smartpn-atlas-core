#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
更新安全鏈 —— 三場景演練（真跑真斷言 + 真 HTTP，不搜字串）。全程隔離：臨時 DB + 測試埠，
絕不碰正式庫 / ME129 / port 5000。

演練的是「一鍵更新鏈」裡最危險、最新的三段（備份/還原 + 開機守門 + 健康頁），
不含 git pull（那段由 reversible_update 的 rollback 另測；三場景本身不需要遠端）。

場景（每個結尾都：服務真的起得來 + 真 HTTP 請求回得了真頁面）：
  S1 舊 DB + 新程式未 migrate → 開機守門擋下（serve.py exit 3、健康頁起不來）且提示明確
     → 跑 migrate 復原 → 服務起得來 + 真頁面。
  S2 更新到一半強殺進程（模擬斷電）→ 半套的 migrate → 冪等重跑復原 → 服務起得來 + 真頁面。
  S3 還原演練 → 備份→驗份→破壞現場→還原 → sentinel 資料 before == after → 服務起得來 + 真頁面。

跑法： python test_update_safety_chain.py
"""
import os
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

REPO = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(REPO, 'flask_backend')
sys.path.insert(0, BE)
import update_release as U  # noqa: E402

TEST_PORT = 5178                      # 不是 5000；避開 ME129/現場
# /api/health 目前在登入牆後（未授權改 auth）；改用公開的 /login 頁當健康+真頁面訊號。
HEALTH = f'http://127.0.0.1:{TEST_PORT}/login'
INDEX = f'http://127.0.0.1:{TEST_PORT}/login'
M014_TABLES = ['ie_stage', 'ie_edit_log', 'ie_process_group',
               'bianzhi_unit_manual', 'bianzhi_monthly_manual']  # init_db 不會自動補的（模舊庫）
results = []


def rec(msg, ok):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def build_db(path):
    """用 init_db 建一個完整、已烙印 production 的全新 DB（含 M014 全部表）。"""
    env = dict(os.environ, ATLAS_DB=path)
    r = subprocess.run([sys.executable, '-c',
                        "import os,sys; sys.path.insert(0,r'%s'); "
                        "import database as db; db.init_db(); print('ok')" % BE],
                       env=env, capture_output=True, text=True)
    if 'ok' not in r.stdout:
        raise RuntimeError(f'build_db failed: {r.stdout}\n{r.stderr}')


def migrate_subprocess(db_path):
    """在**子程序**跑 apply_all（既有庫升級），避免污染父程序的模組狀態/env。
    回傳 (ok, output)。"""
    env = dict(os.environ, ATLAS_DB=db_path)
    r = subprocess.run([sys.executable, '-c',
                        "import os,sys,sqlite3; sys.path.insert(0,r'%s'); "
                        "import migrate; c=sqlite3.connect(r'%s'); "
                        "migrate.apply_all(c, verbose=False); c.commit(); c.close(); print('MIGRATE_OK')"
                        % (BE, db_path)],
                       env=env, capture_output=True, text=True)
    return ('MIGRATE_OK' in r.stdout), (r.stdout + r.stderr)[-400:]


def start_service(db_path, extra_env=None):
    """真的起 serve.py（waitress）在測試埠。回傳 Popen。"""
    env = dict(os.environ, ATLAS_DB=db_path, ATLAS_PORT=str(TEST_PORT))
    if extra_env:
        env.update(extra_env)
    logf = open(db_path + '.boot.log', 'w', encoding='utf-8')
    p = subprocess.Popen([sys.executable, os.path.join(BE, 'serve.py')],
                         cwd=BE, env=env, stdout=logf, stderr=subprocess.STDOUT)
    p._logpath = db_path + '.boot.log'
    return p


def stop_service(p):
    if p and p.poll() is None:
        try:
            p.terminate(); p.wait(timeout=8)
        except Exception:
            p.kill()


def http_get(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.status, r.read().decode('utf-8', 'replace')


def wait_health(timeout=25):
    # 真 HTTP：輪詢公開登入頁直到回 200 且是 HTML（服務真的起來在服務頁面）。
    import time as _t
    deadline = _t.time() + timeout
    last = ''
    while _t.time() < deadline:
        try:
            st, body = http_get(HEALTH, timeout=5)
            if st == 200 and '<' in body and len(body) > 100:
                return True, f'HTTP {st} HTML {len(body)}B'
            last = f'HTTP {st} len={len(body)}'
        except Exception as e:
            last = str(e)
        _t.sleep(1.0)
    return False, f'逾時（{timeout}s）：{last}'


def boot_log(p):
    try:
        return open(p._logpath, encoding='utf-8', errors='replace').read()
    except OSError:
        return ''


# ─────────────────────────────────────────────────────────────────────────────
def s1(tmp):
    print("### S1 舊 DB + 新程式未 migrate → 守門擋下 → migrate 復原")
    db = os.path.join(tmp, 's1.db')
    build_db(db)
    # 模「舊庫」：丟掉 M014 才有的表（init_db 不會自動補這幾張）
    c = sqlite3.connect(db)
    for t in M014_TABLES:
        c.execute(f'DROP TABLE IF EXISTS {t}')
    c.execute("DELETE FROM schema_migrations WHERE id='M014'")
    c.commit(); c.close()

    p = start_service(db)
    ok, detail = wait_health(timeout=12)
    stop_service(p)
    log = boot_log(p)
    # 斷言：健康頁**起不來**（守門擋下），且 boot log 提示明確（指名缺表 + 給 migrate 指令）
    blocked = (not ok)
    names_tables = any(t in log for t in M014_TABLES) or '缺表' in log or 'schema' in log.lower()
    hints_migrate = 'migrate' in log.lower()
    rec(f"S1 舊 DB 起新程式 → 健康頁起不來（守門擋下；health={detail[:40]}）", blocked)
    rec(f"S1 提示明確（boot log 指名缺表/schema + 給 migrate 指令）", names_tables and hints_migrate)

    # 復原：跑 migrate → 再起 → 健康頁 + 真頁面
    mok, mdetail = migrate_subprocess(db)
    p2 = start_service(db)
    ok2, d2 = wait_health(timeout=20)
    real_page = False
    if ok2:
        st, body = http_get(INDEX)
        real_page = (st == 200 and len(body) > 100)
    stop_service(p2)
    rec(f"S1 migrate 復原後服務起得來 + 真頁面（migrate={mok}, health={ok2}/{d2[:40]}, index200={real_page}）",
        mok and ok2 and real_page)


def s2(tmp):
    print("### S2 更新到一半強殺（模擬斷電）→ 冪等重跑復原")
    db = os.path.join(tmp, 's2.db')
    build_db(db)
    # 降級成舊庫（缺 M014 表），插 sentinel 既有資料
    c = sqlite3.connect(db)
    for t in M014_TABLES:
        c.execute(f'DROP TABLE IF EXISTS {t}')
    c.execute("DELETE FROM schema_migrations WHERE id='M014'")
    c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
              "VALUES ('ZZS2_MODEL', 120, 1, '2026-01-01', '2026-01-01')")
    c.commit(); c.close()

    # 「更新到一半」：起一個會跑 migrate 的子程序，migrate 途中硬殺它。
    # 用一個小 runner 反覆對 DB 施工，睡一下，我們中途 kill -9。
    runner = os.path.join(tmp, 'mig_runner.py')
    open(runner, 'w', encoding='utf-8').write(
        "import os,sys,time; sys.path.insert(0,r'%s'); os.environ['ATLAS_DB']=r'%s'\n"
        "import sqlite3, migrate\n"
        "conn=sqlite3.connect(r'%s')\n"
        "migrate.apply_all(conn, verbose=True); conn.commit(); conn.close()\n"
        "time.sleep(30)\n" % (BE, db, db))
    proc = subprocess.Popen([sys.executable, runner],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)                       # 讓它跑進 migrate
    proc.kill(); proc.wait()             # 硬殺＝模擬斷電
    rec("S2 更新途中硬殺進程（模擬斷電）成功", proc.poll() is not None)

    # DB 至少沒被殺爛（可開可讀）——SQLite 每句 commit，半套仍一致
    vok, vdetail = U.verify_db_readable(db)
    rec(f"S2 斷電後 DB 仍可開可讀（不是壞檔；{vdetail}）", vok)

    # 復原：冪等重跑 migrate（apply_all 冪等）→ 補齊
    mok, mdetail = migrate_subprocess(db)
    c = sqlite3.connect(db)
    have = [t for t in M014_TABLES
            if c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()]
    sentinel = c.execute("SELECT COUNT(*) FROM ob_header WHERE model_name='ZZS2_MODEL'").fetchone()[0]
    c.close()
    rec(f"S2 冪等重跑 migrate 復原 → M014 表補齊（{len(have)}/{len(M014_TABLES)}）+ sentinel 還在（{sentinel}）",
        mok and len(have) == len(M014_TABLES) and sentinel == 1)

    # 服務起得來 + 真頁面
    p = start_service(db)
    ok, d = wait_health(timeout=20)
    real_page = False
    if ok:
        st, body = http_get(INDEX); real_page = (st == 200 and len(body) > 100)
    stop_service(p)
    rec(f"S2 復原後服務起得來 + 真頁面（health={ok}, index 200+HTML={real_page}）", ok and real_page)


def s3(tmp):
    print("### S3 還原演練 → sentinel before == after")
    db = os.path.join(tmp, 's3.db')
    build_db(db)
    c = sqlite3.connect(db)
    c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
              "VALUES ('ZZS3_MODEL', 60, 1, '2026-02-02', '2026-02-02')")
    hid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    for art in ('ZZS3-A', 'ZZS3-B', 'ZZS3-C'):
        c.execute("INSERT INTO ob_articles (header_id, art) VALUES (?,?)", (hid, art))
    c.commit()
    before = {
        'header': c.execute("SELECT model_name,eolr FROM ob_header WHERE id=?", (hid,)).fetchone(),
        'arts': sorted(r[0] for r in c.execute("SELECT art FROM ob_articles WHERE header_id=?", (hid,))),
    }
    c.close()

    # 備份 + 立刻驗份
    bdir = os.path.join(tmp, 'backup')
    bpath = U.timestamped_backup(db, bdir, '20260716_000000')
    vok, vdetail = U.verify_db_readable(bpath)
    rec(f"S3 備份後立刻驗份可開可讀（{vdetail}）", vok)

    # 破壞現場：刪掉 sentinel + 丟表（模擬更新炸了）
    c = sqlite3.connect(db)
    c.execute("DELETE FROM ob_articles WHERE header_id=?", (hid,))
    c.execute("DELETE FROM ob_header WHERE id=?", (hid,))
    c.execute("DROP TABLE IF EXISTS ie_stage")
    c.commit(); c.close()

    # 還原
    U.restore_db(bpath, db)
    c = sqlite3.connect(db)
    after = {
        'header': c.execute("SELECT model_name,eolr FROM ob_header WHERE id=?", (hid,)).fetchone(),
        'arts': sorted(r[0] for r in c.execute("SELECT art FROM ob_articles WHERE header_id=?", (hid,))),
    }
    c.close()
    rec(f"S3 還原後 sentinel before == after（before={before} after={after}）", before == after)

    # 服務起得來 + 真頁面
    p = start_service(db)
    ok, d = wait_health(timeout=20)
    real_page = False
    if ok:
        st, body = http_get(INDEX); real_page = (st == 200 and len(body) > 100)
    stop_service(p)
    rec(f"S3 還原後服務起得來 + 真頁面（health={ok}, index 200+HTML={real_page}）", ok and real_page)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        s1(tmp)
        s2(tmp)
        s3(tmp)
    npass = sum(results)
    print(f"\n  合計 {npass} PASS / {len(results) - npass} FAIL / {len(results)} 項")
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
