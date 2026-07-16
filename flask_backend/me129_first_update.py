# -*- coding: utf-8 -*-
"""me129_first_update.py — ME129「首次更新」專用一鍵監督式（取代首按 bootstrap）。

★為什麼首次要獨立一支，不直接用 update_release.py：
  update_release 假設「這台已經是常態更新中的機器」——庫已烙印、schema 已跟上、服務已在跑。
  129 的**第一次**不是這樣：庫可能一支 migrate 都沒套過、identity 從未烙印（開機守門的 I1 會
  直接擋掉啟動）、G-01 的權限洞還沒補上線。首次多三件事，之後永遠不再做：
    1. 補缺表（schema.sql 的表 + MIGRATIONS 的欄，一次補齊到現行程式的期望）
    2. 一次性烙印 production（**僅此一次**；已烙印就跳過，絕不 --force 蓋掉既有身分）
    3. 接管看門狗（見下）
  之後的每次更新走 update_release.py 即可。

★看門狗必須先停（這條是實況，不是潔癖）：
  129 上 start.bat 同時起 serve.py 和 watchdog.py，看門狗每 30s 見 port 5000 沒回應就把
  serve.py 拉起來。更新時我們會停服務、動 DB、換程式碼——這中間看門狗會**搶著把舊程式碼
  配到一半的 DB 拉起來**，或在回滾還原 DB 的半路開一個連線。主檔記的「看門狗雙進程史」正是
  這樣來的。所以：先停看門狗 → 做完 → 再把看門狗放回去。

安全鏈（任一步失敗 → 自動回到更新前，含服務起回舊版並斷言）：
  0. 前置：工作樹必須乾淨（回滾會 git reset --hard，不乾淨＝會吃掉現場檔案 → 直接拒跑）
     拍「更新前快照」：HEAD / 表數 / 指紋（ie_process 列數・actual-header 數・Σ）
  1. 備份 DB → 立刻驗備份可開可讀（開不了 → 中止，什麼都還沒動）
  2. 停看門狗 + 停服務
  3. git pull origin <branch>（失敗 → 中止，程式碼未變）
  4. migrate：schema.sql 補表 + MIGRATIONS 補欄（失敗 → 回滾）
  5. 開機守門 check_schema（配不上 → 回滾）
  6. 未烙印 → 一次性 brand production；已烙印但身分不符 → 回滾（不擅自改身分）
  7. 重啟服務（新版）
  8. 三道斷言：表數＝期望（41）＋ identity 驗身過 ＋ /api/health 200
  失敗回滾：git reset --hard prev + 還原備份 DB + 重啟舊版 + **斷言真的回到更新前**
            （HEAD==prev、指紋==快照、health 200）→ 再把看門狗放回去。

CLI（Jim 只會用第一條）：
  python flask_backend\\me129_first_update.py
  python flask_backend\\me129_first_update.py --dry-run      只印會做什麼，零動作
"""
import argparse
import io
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE, '..'))
sys.path.insert(0, BASE)

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

import update_release as ur  # 備份/驗份/pull/健康頁 一律共用既有實作，不重寫

ACTUAL_COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'
SERVE_PY = os.path.join(BASE, 'serve.py')
WATCHDOG_PY = os.path.join(BASE, 'watchdog.py')
LOCK_FILE = os.path.join(BASE, 'watchdog.lock')
BOOT_LOG = os.path.join(BASE, 'flask_boot.log')
FAIL_STAGES = ('pull', 'migrate', 'schema', 'identity', 'health')


def _emit(msg=''):
    """安全輸出：129 主控台是 cp950，print 中文會 UnicodeEncodeError 炸掉（同 release_gate._emit）。"""
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def log(msg):
    _emit('[first_update] %s' % msg)


# ── 服務／看門狗生死 ──────────────────────────────────────────────────────────

def port_alive(port, host='127.0.0.1'):
    try:
        with socket.create_connection((host, port), timeout=3):
            return True
    except OSError:
        return False


def pids_on_port(port):
    """誰在聽這個 port。★服務不是本腳本的子進程（是 start.bat 起的），所以只能從 port 反查 PID。"""
    pids = set()
    try:
        out = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, timeout=30).stdout or ''
    except Exception:
        return []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and 'LISTENING' in line and parts[1].endswith(':%d' % port):
            try:
                pid = int(parts[-1])
                if pid > 0:
                    pids.add(pid)
            except ValueError:
                pass
    return sorted(pids)


def kill_pid(pid):
    try:
        subprocess.run(['taskkill', '/PID', str(pid), '/F', '/T'],
                       capture_output=True, text=True, timeout=30)
        return True
    except Exception as e:
        log('⚠ 殺不掉 pid=%s：%s' % (pid, e))
        return False


def stop_watchdog():
    """把看門狗停掉並回報它原本在不在（結束時要照原樣放回去）。"""
    pid = None
    try:
        with open(LOCK_FILE) as f:
            pid = int(f.read().strip())
    except Exception:
        pid = None
    if pid:
        log('停看門狗（pid=%s，避免它在更新半路把舊服務拉起來）' % pid)
        kill_pid(pid)
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass
        return True
    log('看門狗未在跑（無 watchdog.lock）→ 更新後也不另外起')
    return False


def start_watchdog():
    log('看門狗放回去')
    try:
        fh = open(os.path.join(BASE, 'watchdog.log'), 'a')
        subprocess.Popen([sys.executable, WATCHDOG_PY], cwd=BASE, stdout=fh, stderr=fh)
        return True
    except Exception as e:
        log('⚠ 看門狗起不回來：%s（服務本身不受影響，請開機或手動跑 start.bat）' % e)
        return False


def stop_service(port, timeout=30):
    pids = pids_on_port(port)
    if not pids:
        log('服務原本沒在跑（port %d 無人聽）' % port)
        return True
    for pid in pids:
        log('停服務（pid=%s，port %d）' % (pid, port))
        kill_pid(pid)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not port_alive(port):
            return True
        time.sleep(1)
    log('⚠ port %d 仍有人聽，服務沒停乾淨' % port)
    return False


def start_service(port, db_path, health_url, timeout=60):
    """起 serve.py 並等健康頁。回傳 (ok, detail)。

    ★serve.py 守門不過會 exit 3（不是卡住）——所以要一邊等健康頁一邊看子進程死了沒，
      否則守門擋下時我們會傻等 60 秒才報「逾時」，把真正的原因（exit 3）蓋掉。
    """
    env = dict(os.environ)
    env['ATLAS_DB'] = db_path
    env['ATLAS_PORT'] = str(port)
    fh = open(BOOT_LOG, 'a')
    proc = subprocess.Popen([sys.executable, SERVE_PY], cwd=BASE, stdout=fh, stderr=fh, env=env)
    deadline = time.time() + timeout
    while time.time() < deadline:
        rc = proc.poll()
        if rc is not None:
            detail = '服務啟動即退出（exit %s）' % rc
            if rc == 3:
                detail += ' → 開機守門擋下（schema 或 identity 不過），詳見 flask_boot.log'
            return False, detail
        if port_alive(port):
            ok, hdetail = ur.health_check(health_url, timeout=20)
            if ok:
                return True, 'pid=%s，%s' % (proc.pid, hdetail)
            return False, '服務起來了但健康頁不過：%s' % hdetail
        time.sleep(1)
    return False, '服務啟動逾時（%ds）' % timeout


# ── 事實量測 ──────────────────────────────────────────────────────────────────

def ro(db_path):
    c = sqlite3.connect('file:' + db_path.replace('\\', '/') + '?mode=ro', uri=True)
    c.execute('PRAGMA query_only = ON')
    return c


def fingerprint(db_path):
    """更新前後拿來比對「資料有沒有變少」的三個數。缺表記 None。"""
    out = {}
    c = ro(db_path)
    try:
        for k, sql in (
            ('ie_process_rows', 'SELECT COUNT(*) FROM ie_process'),
            ('actual_headers', 'SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE ' + ACTUAL_COND),
            ('actual_sum', 'SELECT SUM(actual_operators) FROM ie_process WHERE ' + ACTUAL_COND),
        ):
            try:
                out[k] = c.execute(sql).fetchone()[0]
            except sqlite3.Error:
                out[k] = None
        out['table_count'] = c.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
    finally:
        c.close()
    return out


def expected_table_count():
    """期望表數＝schema.sql + MIGRATIONS 建得出來的表數（現行為 41）。

    ★不寫死 41：41 是**算出來的結果**，不是憲法。寫死的那天有人加一張表，
      斷言就會對著舊數字說「不對」，然後被關掉。真相來源只有一個（M014 的教訓）。
    """
    import release_gate
    return len(release_gate.expected_schema())


def db_kind(db_path):
    import db_identity
    c = ro(db_path)
    try:
        ident = db_identity.read_identity(c)
    finally:
        c.close()
    return (ident or {}).get('kind')


# ── 主鏈 ─────────────────────────────────────────────────────────────────────

def run_first_update(root, db_path, branch, health_url, port, stamp,
                     backup_dir=None, simulate_fail=None, dry_run=False):
    """首次更新全鏈。回傳結果 dict（供測試斷言，不只是印字）。"""
    r = {'ok': False, 'stage': 'init', 'rolled_back': False, 'steps': [],
         'prev_commit': None, 'new_commit': None, 'backup_path': None,
         'pre': None, 'post': None, 'branded': False, 'detail': ''}

    def step(name, ok, detail=''):
        r['steps'].append({'name': name, 'ok': ok, 'detail': detail})
        _emit('  %s %s%s' % ('[OK]' if ok else '[X] ', name, ('　— %s' % detail) if detail else ''))

    # ── 0. 前置 ──
    r['stage'] = 'preflight'
    if not os.path.isfile(db_path):
        r['detail'] = '找不到 DB：%s' % db_path
        step('前置：DB 存在', False, r['detail'])
        return r

    dirty = ur.git(root, 'status', '--porcelain').stdout.strip()
    if dirty:
        # 回滾會 git reset --hard；工作樹有未提交的東西＝回滾會把它吃掉。
        # 現場檔案不是我們能替 Jim 決定丟掉的 → 寧可不跑。
        r['detail'] = ('工作樹不乾淨，拒跑（回滾用 git reset --hard 會丟掉這些改動）：\n' +
                       '\n'.join('      ' + ln for ln in dirty.splitlines()[:10]))
        step('前置：工作樹乾淨', False, '有未提交改動 → 先請中樞處理，不自動丟棄')
        return r
    step('前置：工作樹乾淨', True)

    r['prev_commit'] = ur.head_commit(root)
    pre = fingerprint(db_path)
    r['pre'] = pre
    kind_before = db_kind(db_path)
    step('前置：拍更新前快照', True,
         'HEAD=%s　表數=%s　ie_process=%s　actual-header=%s　Σ=%r' %
         (r['prev_commit'], pre['table_count'], pre['ie_process_rows'],
          pre['actual_headers'], pre['actual_sum']))

    if simulate_fail:
        # 演練用。★守住唯一該守的東西：不准對「本來就已經是 production 的庫」演練。
        #   129 真庫在首按前是未烙印的；已烙印 production ＝ 這是已上線的真庫，
        #   拿它演練強制失敗＝故意在真庫上製造失敗。直接拒跑。
        if simulate_fail not in FAIL_STAGES:
            r['detail'] = '--simulate-fail 只接受：%s' % '/'.join(FAIL_STAGES)
            step('演練參數', False, r['detail'])
            return r
        if kind_before == 'production':
            r['detail'] = '這份 DB 已烙印 production（＝已上線真庫），拒絕在其上演練強制失敗。'
            step('演練防呆', False, r['detail'])
            return r
        _emit('')
        _emit('  ' + '!' * 60)
        _emit('  ! 演練模式：會在 [%s] 階段強制失敗，用來證明回滾真的會回滾。' % simulate_fail)
        _emit('  ' + '!' * 60)

    if dry_run:
        r['ok'] = True
        r['stage'] = 'dry_run'
        r['detail'] = ('[dry-run] 會做：備份+驗份 → 停看門狗/服務 → git pull origin %s → '
                       'migrate 補表補欄 → check_schema → %s → 重啟 → 斷言(表數=%s/identity/health) '
                       '；任一步失敗自動回滾到 %s' %
                       (branch, '一次性 brand production' if not kind_before else '身分已是 %s（不重烙）' % kind_before,
                        expected_table_count(), r['prev_commit']))
        _emit('')
        _emit(r['detail'])
        return r

    # ── 1. 備份 + 驗份（DB 還沒被動到任何一根手指之前）──
    r['stage'] = 'backup'
    backup_dir = backup_dir or os.path.join(BASE, 'backup')
    try:
        bpath = ur.timestamped_backup(db_path, backup_dir, stamp)
    except Exception as e:
        r['detail'] = '備份失敗：%s' % e
        step('1. 備份 DB', False, r['detail'])
        return r
    r['backup_path'] = bpath
    vok, vdetail = ur.verify_db_readable(bpath)
    if not vok:
        r['detail'] = '備份驗證失敗（不敢往下更新）：%s' % vdetail
        step('1. 備份 DB + 驗份', False, r['detail'])
        return r
    step('1. 備份 DB + 驗份', True, '%s（%s）' % (os.path.basename(bpath), vdetail))

    # ── 2. 接管看門狗 + 停服務 ──
    r['stage'] = 'stop'
    had_watchdog = stop_watchdog()
    stop_service(port, timeout=30)
    step('2. 停看門狗 + 停服務', True, '看門狗原本%s在跑' % ('' if had_watchdog else '不'))

    def rollback(reason):
        """回滾：程式碼退回 prev + DB 還原備份 + 起回舊版 + 斷言真的回到更新前。"""
        r['stage'] = 'rollback'
        r['rolled_back'] = True
        _emit('')
        _emit('  ' + '=' * 60)
        _emit('  自動還原中（原因：%s）' % reason)
        _emit('  ' + '=' * 60)
        stop_service(port, timeout=30)
        ur._rollback(root, db_path, r['prev_commit'], bpath)
        back_commit = ur.head_commit(root)
        step('還原：程式碼退回 %s' % r['prev_commit'], back_commit == r['prev_commit'],
             'HEAD=%s' % back_commit)
        post = fingerprint(db_path)
        same = (post['ie_process_rows'] == pre['ie_process_rows'] and
                post['actual_headers'] == pre['actual_headers'] and
                post['actual_sum'] == pre['actual_sum'])
        step('還原：DB 指紋回到更新前', same,
             'ie_process=%s　actual-header=%s　Σ=%r' %
             (post['ie_process_rows'], post['actual_headers'], post['actual_sum']))
        sok, sdetail = start_service(port, db_path, health_url, timeout=60)
        step('還原：舊版服務起得來 + /api/health 200', sok, sdetail)
        if had_watchdog:
            start_watchdog()
        r['post'] = post
        # 零損失斷言：三件都回到更新前才算「安全還原」。
        r['restore_ok'] = bool(back_commit == r['prev_commit'] and same and sok)
        r['detail'] = '%s → 已自動還原到更新前（%s）' % (
            reason, '還原斷言全過' if r['restore_ok'] else '★還原斷言有紅，需人工介入')
        return r

    # ── 3. git pull ──
    r['stage'] = 'pull'
    if simulate_fail == 'pull':
        pull_rc, pull_msg = 1, '（演練）強制 pull 失敗'
    else:
        p = ur.git(root, 'pull', 'origin', branch, timeout=120)
        pull_rc, pull_msg = p.returncode, (p.stderr or p.stdout).strip()[:200]
    if pull_rc != 0:
        # 程式碼還沒變、DB 還沒動 → 不必回滾，起回服務就好。
        step('3. git pull origin %s' % branch, False, pull_msg)
        sok, sdetail = start_service(port, db_path, health_url, timeout=60)
        step('中止：服務起回原狀', sok, sdetail)
        if had_watchdog:
            start_watchdog()
        r['detail'] = 'git pull 失敗（程式碼未變、DB 未動，已起回原服務）：%s' % pull_msg
        return r
    r['new_commit'] = ur.head_commit(root)
    step('3. git pull origin %s' % branch, True, '%s → %s' % (r['prev_commit'], r['new_commit']))

    # ── 4. migrate（自動補缺表 + 補欄）──
    r['stage'] = 'migrate'
    mok, mdetail = ensure_schema(db_path, force_fail=(simulate_fail == 'migrate'))
    if not mok:
        step('4. migrate 補表補欄', False, mdetail)
        return rollback('migrate 失敗：%s' % mdetail)
    step('4. migrate 補表補欄', True, mdetail)

    # ── 5. 開機守門 check_schema ──
    r['stage'] = 'schema'
    if simulate_fail == 'schema':
        sok2, problems = False, ['（演練）強制 check_schema 不過']
    else:
        sok2, problems = ur.check_schema_guard(db_path)
    if not sok2:
        step('5. check_schema 守門', False, '；'.join(problems[:5]))
        return rollback('新程式 schema 配不上這份 DB：%s' % '；'.join(problems[:3]))
    step('5. check_schema 守門', True, '新程式配得上這份 DB')

    # ── 6. identity：未烙印才烙，且僅此一次 ──
    r['stage'] = 'identity'
    import db_identity
    kind_now = db_kind(db_path)
    if simulate_fail == 'identity':
        step('6. identity', False, '（演練）強制 identity 失敗')
        return rollback('（演練）identity 失敗')
    if kind_now is None:
        bok, bmsg = db_identity.brand(db_path, 'production')
        if not bok:
            step('6. 一次性烙印 production', False, bmsg)
            return rollback('烙印失敗：%s' % bmsg)
        r['branded'] = True
        step('6. 一次性烙印 production', True, bmsg + '（首次專用，之後不再烙）')
    elif kind_now != 'production':
        # 不擅自改身分：這代表 129 上擺的不是正式庫，該停下讓人看，不是把它改名成 production。
        step('6. identity', False, '這份 DB 烙印為 %s，不是 production' % kind_now)
        return rollback('DB 身分是 %s 而非 production（不擅自改身分，請中樞確認擺的是不是正式庫）' % kind_now)
    else:
        step('6. identity', True, '已烙印 production（不重烙）')

    # ── 7. 重啟（新版）──
    r['stage'] = 'restart'
    sok3, sdetail3 = start_service(port, db_path, health_url, timeout=60)
    if not sok3:
        step('7. 重啟服務（新版）', False, sdetail3)
        return rollback('新版服務起不來：%s' % sdetail3)
    step('7. 重啟服務（新版）', True, sdetail3)

    # ── 8. 三道斷言 ──
    r['stage'] = 'assert'
    post = fingerprint(db_path)
    r['post'] = post
    exp_tables = expected_table_count()

    a1 = post['table_count'] >= exp_tables
    step('8-1 斷言表數 = %d' % exp_tables, a1, '實得 %d' % post['table_count'])

    iok, iproblems, _ = db_identity.verify(db_path, 'production')
    step('8-2 斷言 identity 驗身過', iok, '；'.join(iproblems) if iproblems else 'production 過三關')

    if simulate_fail == 'health':
        a3, hdetail = False, '（演練）強制健康頁失敗'
    else:
        a3, hdetail = ur.health_check(health_url, timeout=20)
    step('8-3 斷言 /api/health 200', a3, hdetail)

    # 零損失：更新不該讓資料變少。
    nolost = (post['ie_process_rows'] == pre['ie_process_rows'] and
              post['actual_headers'] == pre['actual_headers'] and
              post['actual_sum'] == pre['actual_sum'])
    step('8-4 斷言資料零損失（指紋不變）', nolost,
         'ie_process=%s　actual-header=%s　Σ=%r' %
         (post['ie_process_rows'], post['actual_headers'], post['actual_sum']))

    if not (a1 and iok and a3 and nolost):
        fails = []
        if not a1:
            fails.append('表數 %d≠%d' % (post['table_count'], exp_tables))
        if not iok:
            fails.append('identity 不過')
        if not a3:
            fails.append('健康頁不過')
        if not nolost:
            fails.append('資料變少')
        return rollback('更新後斷言不過：%s' % '、'.join(fails))

    if had_watchdog:
        start_watchdog()
    r['ok'] = True
    r['stage'] = 'done'
    r['detail'] = ('首次更新完成：%s → %s，表數 %d，identity=production%s，健康頁 200，資料零損失' %
                   (r['prev_commit'], r['new_commit'], post['table_count'],
                    '（本次烙印）' if r['branded'] else ''))
    return r


def ensure_schema(db_path, force_fail=False):
    """把這份 DB 補到現行程式的期望：schema.sql 的缺表 + MIGRATIONS 的缺欄。

    ★為什麼是這兩步、而不是只跑 migrate.apply_all：
      期望 schema ＝ schema.sql ＋ MIGRATIONS（release_gate.expected_schema 就是這樣算的）。
      apply_all 只補得了 MIGRATIONS 那半邊；**schema.sql 才有的表它一張都不會建**。
      129 首次更新若只 apply_all，check_schema 會照樣報缺表 → 直接進回滾，首按永遠過不了。
      schema.sql 全 23 張表都是 CREATE TABLE IF NOT EXISTS、且整份沒有任何
      INSERT/UPDATE/DELETE/DROP（已逐句確認）→ 對既有真庫 executescript 是純加法、冪等，
      不會動到任何一列資料。

    回傳 (ok, detail)。
    """
    if force_fail:
        return False, '（演練）強制 migrate 失敗'
    import importlib
    import migrate as _m
    importlib.reload(_m)
    conn = sqlite3.connect(db_path)
    try:
        before = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        with open(os.path.join(BASE, 'schema.sql'), 'r', encoding='utf-8') as f:
            conn.executescript(f.read())
        conn.commit()
        _m.apply_all(conn, verbose=False)
        conn.commit()
        after = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        applied = [row[0] for row in conn.execute('SELECT id FROM schema_migrations ORDER BY id')]
        return True, '表 %d → %d（補 %d 張），已套遷移 %d 支（最後 %s）' % (
            before, after, after - before, len(applied), applied[-1] if applied else '無')
    except Exception as e:
        return False, 'migrate 失敗：%s' % e
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description='ME129 首次更新（一鍵監督式，失敗自動還原）')
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--db', default=None)
    ap.add_argument('--branch', default='release')
    ap.add_argument('--port', type=int, default=int(os.environ.get('ATLAS_PORT', '5000')))
    ap.add_argument('--health-url', default=None)
    ap.add_argument('--backup-dir', default=None)
    ap.add_argument('--stamp', default=None)
    ap.add_argument('--dry-run', action='store_true', help='只印會做什麼，零動作')
    ap.add_argument('--simulate-fail', default=None, choices=FAIL_STAGES,
                    help='演練：在指定階段強制失敗（禁用於已烙印 production 的庫）')
    a = ap.parse_args()

    db_path = a.db or os.environ.get('ATLAS_DB') or os.path.join(BASE, 'data', 'atlas.db')
    health_url = a.health_url or 'http://127.0.0.1:%d/api/health' % a.port
    stamp = a.stamp or datetime.now().strftime('%Y%m%d_%H%M%S')

    _emit('=' * 68)
    _emit('me129_first_update — ME129 首次更新（失敗會自動還原，不用你動手）')
    _emit('=' * 68)
    _emit('repo   ：%s' % a.root)
    _emit('DB     ：%s' % db_path)
    _emit('branch ：%s　健康頁：%s' % (a.branch, health_url))
    _emit('')

    r = run_first_update(a.root, db_path, a.branch, health_url, a.port, stamp,
                         backup_dir=a.backup_dir, simulate_fail=a.simulate_fail,
                         dry_run=a.dry_run)

    _emit('')
    _emit('=' * 68)
    if r['ok']:
        _emit('[OK] %s' % r['detail'])
        _emit('     系統已在新版上跑，可以照常用。')
    elif r['rolled_back']:
        _emit('[X] 更新沒有成功 —— 但系統已自動還原到更新前，可以照常用。')
        _emit('    原因：%s' % r['detail'])
        _emit('    備份：%s' % r['backup_path'])
        if not r.get('restore_ok'):
            _emit('    ★還原斷言有紅 → 請立刻聯絡中樞，不要再按第二次。')
        else:
            _emit('    請把上面整段畫面貼給中樞，不要再按第二次。')
    else:
        _emit('[X] 更新中止：%s' % r['detail'])
        _emit('    （中止＝還沒動到程式碼/DB，系統維持原狀。）')
    _emit('=' * 68)
    return 0 if r['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
