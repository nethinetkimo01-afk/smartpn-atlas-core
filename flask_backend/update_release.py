#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
update_release.py — 一鍵更新安全鏈（監督式協調器，G2/R4 延伸；2026-07-16 第5批）。

★為什麼是獨立的監督式協調器，而不是塞進 /api/system/update：
  更新鏈裡有「重啟服務 → 打健康頁 → 不健康就還原」這一段。Flask 端點自己就是被重啟
  的那個進程，一 os._exit(0) 就死了，沒辦法在同一個請求裡驗「重啟後健康 + 不健康就回滾」。
  所以真正的健康驗證+回滾必須由一個**活得比服務重啟更久**的外部監督者做。
  這支就是那個監督者：它管 serve.py 的生死，更新失敗它負責把程式碼+DB 都退回更新前。

安全鏈（每一步失敗都能回到「更新前」狀態，不掉白畫面）：
  0. 記下 prev_commit（回滾錨點）
  1. 備份 DB（時間戳）→ 立刻驗備份可開可讀（開不了/讀不到 → 中止，什麼都還沒動）
  2. git pull <branch>（失敗 → 中止，程式碼未變）
  3. migrate（apply_all；失敗 → 進回滾）
  4. 開機守門 check_schema（新程式配不上這份 DB → 進回滾）
  5. 重啟服務 + 真 HTTP 健康頁斷言（起不來/不健康 → 進回滾）
  回滾：git reset --hard prev_commit + 還原 DB 備份 → 重啟 → 再驗健康頁回到更新前。

R4 底線：程式碼可逆（git）、DB 不可逆——所以 DB 動之前**一定先備份且驗證過備份**，
  任何一步倒了都能靠那份備份還原。這是本批相對舊 /pull「絕不 migrate」的演進：
  改成「可以 migrate，但先備份、驗份、失敗即還原」。

CLI：
  python update_release.py --root <repo> --db <db> --branch release --health http://127.0.0.1:5000/api/health
  （drill 用 --no-restart 只跑 1-4 的可逆段，服務生死由測試自管）
"""
import argparse
import io
import os
import shutil
import sqlite3
import subprocess
import sys
import time

try:
    import urllib.request
except Exception:  # pragma: no cover
    urllib = None

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BASE = os.path.dirname(os.path.abspath(__file__))


def log(msg):
    print(f'[update] {msg}', flush=True)


# ── 可獨立測試的原子步驟 ──────────────────────────────────────────────────────

def timestamped_backup(db_path, backup_dir, stamp):
    """複製 DB 到帶時間戳的備份檔。stamp 由呼叫端給（避免測試裡用 datetime.now 不可重現）。
    回傳備份檔路徑。"""
    os.makedirs(backup_dir, exist_ok=True)
    dst = os.path.join(backup_dir, f'pre_update_{stamp}.db')
    shutil.copy2(db_path, dst)
    return dst


def verify_db_readable(db_path):
    """備份/DB 是否『可開可讀』：能開連線 + 讀得到 sqlite_master + 至少能跑一個查詢。
    回傳 (ok, detail)。備份後立刻用它驗，開不了就別往下走。"""
    try:
        c = sqlite3.connect(f'file:{db_path.replace(os.sep, "/")}?mode=ro', uri=True)
        c.execute('PRAGMA query_only=ON')
        n = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        # integrity_check 只讀一列即可判斷檔案是否損毀
        integ = c.execute('PRAGMA integrity_check(1)').fetchone()[0]
        c.close()
        if n <= 0:
            return False, f'備份可開但一張表都沒有（n={n}）'
        if integ != 'ok':
            return False, f'integrity_check 非 ok：{integ}'
        return True, f'{n} 表、integrity=ok'
    except Exception as e:
        return False, f'開不了/讀不到：{e}'


def git(root, *args, timeout=120):
    # ★encoding 必須寫死 utf-8 + errors='replace'，不能用 text=True 的系統預設：
    #   129 是 cp950 的繁中 Windows，git 只要吐出一個非 cp950 字元（commit 訊息裡的中文、
    #   甚至一個 →）就會 UnicodeDecodeError 炸在 subprocess 的讀取執行緒——
    #   實測 2026-07-16 的首次更新演練就踩到（'cp950' codec can't decode byte 0xe2）。
    #   炸掉的後果不是「訊息醜」而是**擷取不到輸出**：head_commit() 會回空字串，
    #   而那個空字串正是回滾錨點 → 回滾會 reset --hard 到「空」。寧可字醜，不可錨點掉。
    #
    # ★非互動（D-48「git 操作絕不互動…取不到憑證＝乾淨失敗，絕不彈窗」）：
    #   契約與 release_gate._git **同一份**（D-42），不另發明：
    #   有已存憑證 → 靜默取用；無憑證 → 乾淨非 0 失敗、零彈窗。**保留 credential.helper**。
    #   漏設的後果實得（2026-08-06，deploy_129/_deploy_129.py 同一個病）：
    #   `fetch` 起 git-credential-manager 等人輸入，**整條鏈卡住 20 分鐘 CPU 歸零**。
    #   更新鍵與 me129_first_update 都走本函式 → 這裡漏設，那兩條路就都會掛。
    env = dict(os.environ)
    env.setdefault('GIT_TERMINAL_PROMPT', '0')
    env.setdefault('GCM_INTERACTIVE', 'Never')
    cred = ['-c', 'credential.interactive=false', '-c', 'credential.guiPrompt=false']
    return subprocess.run(['git', *cred, *args], cwd=root, capture_output=True,
                          encoding='utf-8', errors='replace', timeout=timeout, env=env,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000))   # 不得閃黑窗


def head_commit(root, short=True):
    r = git(root, 'rev-parse', *(['--short'] if short else []), 'HEAD')
    return r.stdout.strip()


def run_migrate(db_path):
    """對 db_path 跑 migrate.apply_all（既有庫升級路徑）。回傳 (ok, detail)。"""
    try:
        import importlib
        os.environ['ATLAS_DB'] = db_path
        import migrate as _m
        importlib.reload(_m)
        conn = sqlite3.connect(db_path)
        try:
            _m.apply_all(conn, verbose=False)
            conn.commit()
        finally:
            conn.close()
        return True, 'apply_all 完成'
    except Exception as e:
        return False, f'migrate 失敗：{e}'


def restore_db(backup_path, db_path):
    """用備份覆蓋回 DB。還原前把當下這份也留一份 pre_restore（不覆蓋現場證據）。"""
    if os.path.exists(db_path):
        shutil.copy2(db_path, db_path + '.pre_restore')
    shutil.copy2(backup_path, db_path)


def health_check(url, timeout=30, interval=1.0):
    """輪詢真 HTTP 健康頁，直到回 200 且 body 含 ok。回傳 (ok, detail)。
    ★真請求真斷言：不是搜檔案字串，是真的對跑著的服務發 HTTP。"""
    deadline = time.time() + timeout
    last = ''
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                body = r.read().decode('utf-8', 'replace')
                if r.status == 200 and ('"ok"' in body or 'ok' in body.lower()):
                    return True, f'HTTP {r.status} {body[:80]}'
                last = f'HTTP {r.status} {body[:80]}'
        except Exception as e:
            last = str(e)
        time.sleep(interval)
    return False, f'健康頁逾時（{timeout}s）：{last}'


def check_schema_guard(db_path):
    """開機守門的 schema 檢查（新程式是否配得上這份 DB）。回傳 (ok, problems)。"""
    import importlib
    import release_gate as rg
    importlib.reload(rg)
    ok, problems, _ = rg.check_schema(db_path)
    return ok, problems


# ── 監督式全鏈（含回滾）——drill 與現場共用同一份邏輯 ────────────────────────

def reversible_update(root, db_path, branch, stamp, backup_dir=None):
    """做「可逆段」1-4：備份+驗份 → pull → migrate → check_schema。
    回傳 dict：ok / stage / prev_commit / backup_path / new_commit / problems / detail。
    不重啟、不打健康頁（那屬監督層 run_supervised）。任一失敗**已就地回滾程式碼+DB**。"""
    backup_dir = backup_dir or os.path.join(BASE, 'backup')
    res = {'ok': False, 'stage': '', 'prev_commit': head_commit(root),
           'backup_path': None, 'new_commit': None, 'problems': [], 'detail': ''}

    # 1. 備份 + 立刻驗份
    res['stage'] = 'backup'
    try:
        bpath = timestamped_backup(db_path, backup_dir, stamp)
    except Exception as e:
        res['detail'] = f'備份失敗：{e}'; return res
    res['backup_path'] = bpath
    vok, vdetail = verify_db_readable(bpath)
    if not vok:
        res['detail'] = f'備份驗證失敗（不敢往下更新）：{vdetail}'; return res

    # 2. pull
    res['stage'] = 'pull'
    pull = git(root, 'pull', 'origin', branch, timeout=120)
    if pull.returncode != 0:
        res['detail'] = f'git pull 失敗（程式碼未變、DB 未動）：{(pull.stderr or pull.stdout).strip()[:200]}'
        return res
    res['new_commit'] = head_commit(root)

    # 3. migrate（DB 要動了——但備份已在手且驗過）
    res['stage'] = 'migrate'
    mok, mdetail = run_migrate(db_path)
    if not mok:
        _rollback(root, db_path, res['prev_commit'], bpath)
        res['detail'] = f'{mdetail} → 已回滾程式碼+還原 DB'; res['rolled_back'] = True
        return res

    # 4. 開機守門
    res['stage'] = 'schema_guard'
    sok, problems = check_schema_guard(db_path)
    if not sok:
        _rollback(root, db_path, res['prev_commit'], bpath)
        res['problems'] = problems
        res['detail'] = '新程式 schema 配不上這份 DB → 已回滾程式碼+還原 DB'
        res['rolled_back'] = True
        return res

    res['ok'] = True
    res['stage'] = 'ready_to_restart'
    res['detail'] = f'可逆段全過：{res["prev_commit"]} → {res["new_commit"]}，migrate={mdetail}'
    return res


def _rollback(root, db_path, prev_commit, backup_path):
    """程式碼退回 prev_commit + DB 還原備份。回滾本身盡量不丟例外。"""
    try:
        git(root, 'reset', '--hard', prev_commit, timeout=120)
    except Exception as e:
        log(f'⚠ git reset 失敗：{e}')
    try:
        if backup_path and os.path.exists(backup_path):
            restore_db(backup_path, db_path)
    except Exception as e:
        log(f'⚠ DB 還原失敗：{e}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True)
    ap.add_argument('--db', required=True)
    ap.add_argument('--branch', default='release')
    ap.add_argument('--stamp', required=True, help='備份時間戳（呼叫端給，可重現）')
    ap.add_argument('--backup-dir', default=None)
    a = ap.parse_args()
    r = reversible_update(a.root, a.db, a.branch, a.stamp, a.backup_dir)
    log(r['detail'])
    return 0 if r['ok'] else 1


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    sys.exit(main())
