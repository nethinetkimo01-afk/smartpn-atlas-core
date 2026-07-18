#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
更新安全鏈 —— git pull + 回滾 段（真跑真斷言）。補 test_update_safety_chain.py 沒涵蓋的
「reversible_update 全鏈 + 自動回滾」：在臨時 git repo（bare origin + 工作副本）演練，
不碰正式庫 / 真 remote / ME129。

  C1 happy path：備份→驗份→pull→migrate→開機守門 → ready_to_restart；
     斷言 HEAD 前進到 release、備份檔存在且可讀、prev_commit 記對。
  C2 任一步失敗 → 自動回滾：強制 migrate 失敗 → reversible_update 必須
     git reset --hard 回 prev + 還原 DB 備份；斷言 HEAD 退回 prev、DB sentinel 完好。

跑法： python test_update_chain_git.py
"""
import os
import sqlite3
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

REPO = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(REPO, 'flask_backend')
sys.path.insert(0, BE)
import update_release as U  # noqa: E402

results = []
GENV = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t',
            GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')


def rec(msg, ok):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def git(root, *args):
    return subprocess.run(['git', *args], cwd=root, capture_output=True, encoding='utf-8', errors='replace', env=GENV)


def build_db(path):
    env = dict(os.environ, ATLAS_DB=path)
    r = subprocess.run([sys.executable, '-c',
                        "import sys; sys.path.insert(0,r'%s'); import database as db; db.init_db(); print('ok')" % BE],
                       env=env, capture_output=True, encoding='utf-8', errors='replace')
    assert 'ok' in r.stdout, r.stdout + r.stderr


def make_sandbox(tmp, tag='s'):
    """建一個 work repo：main 一顆 commit，release 分支多一顆。回傳 work root。"""
    base = os.path.join(tmp, tag)
    origin = os.path.join(base, 'origin.git')
    work = os.path.join(base, 'work')
    seed = os.path.join(base, 'seed')
    os.makedirs(seed)
    open(os.path.join(seed, 'app.txt'), 'w').write('v1\n')
    git(seed, 'init', '-q')
    git(seed, 'checkout', '-q', '-b', 'main')
    git(seed, 'add', '-A'); git(seed, 'commit', '-qm', 'v1 main')
    git(seed, 'clone', '-q', '--bare', seed, origin)
    git(seed, 'remote', 'add', 'origin', origin)
    git(seed, 'push', '-q', 'origin', 'main')
    # release 分支：多一顆 commit
    git(seed, 'checkout', '-q', '-b', 'release')
    open(os.path.join(seed, 'app.txt'), 'w').write('v2 release\n')
    git(seed, 'add', '-A'); git(seed, 'commit', '-qm', 'v2 release')
    git(seed, 'push', '-q', 'origin', 'release')
    # work：從 origin clone，checkout main（現場停在 main=v1）
    git(base, 'clone', '-q', origin, work)
    git(work, 'checkout', '-q', 'main')
    return work


def c1_happy(tmp):
    print("### C1 reversible_update happy path（pull→migrate→守門→ready）")
    work = make_sandbox(tmp, 'c1')
    db = os.path.join(tmp, 'c1.db')
    build_db(db)
    prev = U.head_commit(work)
    r = U.reversible_update(work, db, 'release', '20260716_c1',
                            backup_dir=os.path.join(tmp, 'bk1'))
    now = U.head_commit(work)
    rec(f"C1 全鏈通過到 ready_to_restart（stage={r['stage']}, detail={r['detail'][:50]}）",
        r['ok'] and r['stage'] == 'ready_to_restart')
    rec(f"C1 HEAD 前進到 release（prev={prev} → now={now}，不同）", now != prev)
    rec(f"C1 備份檔存在且可讀（{os.path.basename(r['backup_path'] or '')}）",
        bool(r['backup_path']) and U.verify_db_readable(r['backup_path'])[0])
    rec(f"C1 prev_commit 記對（={r['prev_commit']}）", r['prev_commit'] == prev)


def c2_rollback(tmp):
    print("### C2 任一步失敗 → 自動回滾（強制 migrate 失敗）")
    work = make_sandbox(tmp, 'c2')
    db = os.path.join(tmp, 'c2.db')
    build_db(db)
    # sentinel 資料（回滾後必須完好）
    c = sqlite3.connect(db)
    c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
              "VALUES ('ZZC2_MODEL', 120, 1, '2026-03-03', '2026-03-03')")
    c.commit(); c.close()
    prev = U.head_commit(work)

    # 強制 migrate 失敗，觸發回滾（不改真碼，只在測試期 monkeypatch）
    orig = U.run_migrate
    U.run_migrate = lambda dbp: (False, '（測試強制失敗）')
    try:
        r = U.reversible_update(work, db, 'release', '20260716_c2',
                                backup_dir=os.path.join(tmp, 'bk2'))
    finally:
        U.run_migrate = orig
    now = U.head_commit(work)

    rec(f"C2 更新中止且標記已回滾（ok={r['ok']}, rolled_back={r.get('rolled_back')}, stage={r['stage']}）",
        (not r['ok']) and r.get('rolled_back') is True)
    rec(f"C2 程式碼回滾：HEAD 退回 prev（prev={prev} == now={now}）", now == prev)

    c = sqlite3.connect(db)
    sentinel = c.execute("SELECT COUNT(*) FROM ob_header WHERE model_name='ZZC2_MODEL'").fetchone()[0]
    vok, _ = U.verify_db_readable(db)
    c.close()
    rec(f"C2 DB 還原後 sentinel 完好且可讀（sentinel={sentinel}, readable={vok}）",
        sentinel == 1 and vok)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        c1_happy(tmp)
        c2_rollback(tmp)
    npass = sum(results)
    print(f"\n  合計 {npass} PASS / {len(results) - npass} FAIL / {len(results)} 項")
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
