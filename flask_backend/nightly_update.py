# -*- coding: utf-8 -*-
"""nightly_update.py — D-48 每晚自動更新排程：執行體 + schtask 註冊器 + 自檢頁寫入。

★設計原則：**延用既有安全鏈，不重建**（D-48 中樞裁）。本檔只是「排程呼叫既有安全鏈」的
  監督器 + no-op 判據 + 自檢頁記錄，一行安全邏輯都不自己發明：
    - release_gate.check_release       → 發佈閘 + already_current（no-op 依據）
    - update_release.reversible_update → 備份+驗份 → pull → migrate → 開機守門（任一步自動回滾）
    - update_release.health_check / _rollback
    - me129_first_update.{stop_service,start_service,stop_watchdog,start_watchdog,fingerprint}
                                       → 服務/看門狗生死 + 健康頁（監督層，活得比服務重啟久）
    - release_gate._git 的非互動慣例（GIT_TERMINAL_PROMPT=0 + GCM 非互動）→ 無憑證乾淨失敗零彈窗

★為什麼是「外部監督器」而不是塞進 /api/system/update（update_release 開頭已述）：
  更新鏈末段是「重啟服務 → 打健康頁 → 不健康就回滾」，而 Flask 端點自己就是被重啟的那個
  進程，一 os._exit(0) 就死了，無法在同一請求內驗「重啟後健康 + 不健康就回滾」。排程執行體
  是活得比服務重啟更久的外部監督者——它管 serve.py 的生死，失敗它負責把程式碼+DB 都退回更新前。

★認證根治（D-48 第 2 項）：排程以**現場使用者身分**（schtask /ru <user> /it）執行，不是 SYSTEM。
  SYSTEM 帳號沒有現場使用者的 GCM 憑證（Windows 認證管理員是 per-user 的），且 session 0 無法
  彈 UI → 這正是 129 更新鍵「GCM 帳號選擇視窗迴圈」的根因。/ru <user> /it：以該使用者的互動
  權杖執行（僅登入時跑、免存密碼）→ git 取用該使用者已存的 GCM 憑證。取不到憑證時，
  release_gate._git 的非互動旗標讓 git 乾淨非 0 失敗、零彈窗（check_release 一律 fail-closed）。

退出碼（schtask「上次結果」＋演練依此判定）：
  0  更新成功；或 already_current no-op（都＝健康、無事）
  1  嘗試更新但失敗 —— **已自動回滾**（程式碼+DB 回到更新前，服務起回舊版）
  2  發佈閘擋下且屬「取不到/讀不到」（fetch_failed／gate_unreadable／branch_missing，含**無憑證**）
     —— 一根手指都沒動，服務不受影響
  3  發佈閘擋下且屬 not_approved（遠端 release≠核可版；等待中樞核可，fail-closed 正常態）

CLI：
  python nightly_update.py --run       走完整安全鏈（預設）
  python nightly_update.py --register  在本機註冊每晚 schtask（/ru <user> /it，非 SYSTEM）
  python nightly_update.py --register --print-only   只印 schtasks 指令，不真的註冊
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE, '..'))
sys.path.insert(0, BASE)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import release_gate as rg          # noqa: E402  發佈閘 + already_current 判據 + 非互動 git 慣例
import update_release as ur        # noqa: E402  reversible_update / health_check / _rollback
import me129_first_update as fu    # noqa: E402  服務/看門狗生死 + fingerprint（監督層）

# 正式名固定。★seam（僅演練隔離用；Jim 操作卡上沒有這些變數）：
NIGHTLY_TASK_NAME = os.environ.get('ATLAS_NIGHTLY_TASK_NAME') or 'SmartPN 每晚自動更新'
# 排程以「現場使用者」身分跑（非 SYSTEM）。129 現場使用者＝ ie5（可經 env 覆寫供演練）。
NIGHTLY_RUNAS = os.environ.get('ATLAS_NIGHTLY_RUNAS') or 'ie5'
# 下班後時段（可設）。預設 20:00。
NIGHTLY_TIME = os.environ.get('ATLAS_NIGHTLY_TIME') or '20:00'
NIGHTLY_BAT_REL = os.path.join('flask_backend', 'nightly_update.bat')
SELFCHECK_REL = os.path.join('flask_backend', 'data', 'nightly_selfcheck.json')


def _emit(msg=''):
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def log(msg):
    _emit('[nightly] %s' % msg)


def _touch(path):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'w').close()
    except Exception:
        pass


def _point_supervisor_at(root):
    """把安全鏈的各模組指到**這個 root** 的 flask_backend / repo。
    正式機上 root＝repo 根 → 與本檔同層（no-op）；演練時 root＝鏡像 repo → 指到鏡像。

    - me129_first_update 的服務/看門狗常數 → 重啟的是**被部署的那份 serve.py**，不是驅動腳本所在那份。
    - release_gate.ROOT → check_release 的 git 查詢（fetch origin、rev-parse origin/release、
      讀 origin/main 治理 gate）在**這個 repo** 上跑，而不是驅動腳本所在的 repo。"""
    fb = os.path.join(root, 'flask_backend')
    fu.BASE = fb
    fu.SERVE_PY = os.path.join(fb, 'serve.py')
    fu.WATCHDOG_PY = os.path.join(fb, 'watchdog.py')
    fu.LOCK_FILE = os.path.join(fb, 'watchdog.lock')
    fu.BOOT_LOG = os.path.join(fb, 'flask_boot.log')
    rg.ROOT = root


def _health_ok(url):
    ok, _ = ur.health_check(url, timeout=6, interval=0.5)
    return ok


# ── 自檢頁：成功/失敗/no-op 都寫（版本、時間、結果）──────────────────────────────

def write_selfcheck(path, entry, keep=30):
    """把本次執行結果寫進自檢 JSON（latest + 有界 history）。員工/manager 經 /api/system/selfcheck 讀。

    ★原子寫（先寫暫存再 rename）：自檢頁在斷電演練裡也可能被半路砍——半寫的 JSON 會讓
      端點解析爆掉，反而看不到任何結果。rename 在同磁碟是原子的，不會留半份。
    """
    entry = dict(entry)
    entry.setdefault('time', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    entry.setdefault('host', socket.gethostname())
    data = {'latest': entry, 'history': []}
    try:
        if os.path.isfile(path):
            with open(path, 'r', encoding='utf-8') as f:
                old = json.load(f)
            hist = old.get('history') or []
            if old.get('latest'):
                hist = [old['latest']] + hist
            data['history'] = hist[:keep - 1]
    except Exception:
        data['history'] = []
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return entry


# ── 執行體：排程呼叫既有安全鏈 ────────────────────────────────────────────────

def nightly_run(root, db_path, branch, port, health_url, stamp, selfcheck_path, sim=None):
    """走完整安全鏈。回傳 (exit_code, entry)。

    sim（僅 ATLAS_DRILL=1 生效）：
      'hang:N'     停服務後、進安全鏈前 sleep N 秒（供演練「斷電」硬砍在最危險時刻）。
      'migratefail' 讓 reversible_update 的 migrate 步強制失敗（驗自動回滾＋DB 完好）。
    """
    _point_supervisor_at(root)
    drill = os.environ.get('ATLAS_DRILL') == '1'
    entry = {'result': None, 'ok': False, 'reason': '', 'detail': '',
             'rolled_back': False, 'branch': branch,
             'local_commit': '', 'approved_commit': '', 'remote_commit': '', 'new_commit': ''}

    def finish(code, result, ok, detail, **extra):
        entry.update(result=result, ok=ok, detail=detail, **extra)
        write_selfcheck(selfcheck_path, entry)
        _emit('')
        _emit('[nightly] result=%s ok=%s exit=%d reason=%s' % (result, ok, code, entry.get('reason')))
        _emit('[nightly] %s' % detail)
        return code, entry

    # ── 0. 發佈閘（同更新鍵那條鏈）＋ no-op 判據 ────────────────────────────────
    _emit('=' * 70)
    _emit('nightly_update — D-48 每晚自動更新（走完整安全鏈；失敗自動回滾）')
    _emit('=' * 70)
    _emit('repo   ：%s' % root)
    _emit('DB     ：%s' % db_path)
    _emit('branch ：%s　port：%d　健康頁：%s' % (branch, port, health_url))
    _emit('')
    log('查發佈閘 release_gate.check_release（非互動 git；無憑證→乾淨 fail-closed）…')
    gate_ok, info = rg.check_release(fetch=True)
    reason = info.get('reason', '')
    entry['reason'] = reason
    entry['approved_commit'] = info.get('approved_commit', '') or ''
    entry['remote_commit'] = info.get('remote_commit', '') or ''
    entry['local_commit'] = info.get('local_commit', '') or ur.head_commit(root)
    log('check_release → ok=%s reason=%s（approved=%s remote=%s local=%s）'
        % (gate_ok, reason, entry['approved_commit'], entry['remote_commit'], entry['local_commit']))

    if reason == 'already_current':
        # 已在核可版。但這**不保證**現場健康：上一晚的更新可能被斷電硬砍在「pull 之後、migrate
        # 未 commit」——那時 HEAD 已是核可版（→ already_current），但 DB schema 落後、或服務根本
        # 沒起來。純 no-op 會把這種半殘狀態留在現場。故 already_current 走**冪等自癒**：
        #   驗開機守門 → 不過就備份+補 migrate（idempotent）；服務沒起來就起起來。全好才算數。
        sguard_ok, problems = ur.check_schema_guard(db_path)
        healthy = _health_ok(health_url)
        if sguard_ok and healthy:
            return finish(0, 'no-op', True,
                          'already_current：現場已在核可版 %s、開機守門過、健康頁 200，排程不動。'
                          % entry['local_commit'])
        # 需要自癒（斷電半殘的冪等修復）。
        log('already_current 但現場非全健康（schema_ok=%s health=%s）→ 冪等自癒'
            % (sguard_ok, healthy))
        pre = fu.fingerprint(db_path)
        had_wd = fu.stop_watchdog()
        if not fu.stop_service(port, timeout=30):            # 工單 20261013 第二項:停不乾淨就不往下(還沒動任何東西)
            if had_wd:
                fu.start_watchdog()
            return finish(1, 'failed', False, '自癒前停服務沒有確認成功(port %d 仍有人聽):一根手指都沒動' % port)
        healed = []
        if not sguard_ok:
            try:
                bpath = ur.timestamped_backup(db_path, os.path.join(BASE, 'backup'), stamp)
                vok, _vd = ur.verify_db_readable(bpath)
            except Exception as e:
                bpath, vok = None, False
                _vd = repr(e)
            if not vok:
                sok, sdetail = fu.start_service(port, db_path, health_url, timeout=60)
                if had_wd:
                    fu.start_watchdog()
                return finish(1, 'failed', False,
                              '自癒前備份/驗份失敗（不敢動 DB）：%s；起回服務=%s' % (_vd, sok))
            mok, mdetail = ur.run_migrate(db_path)
            sguard2, problems2 = ur.check_schema_guard(db_path)
            if not (mok and sguard2):
                if not fu.stop_service(port, timeout=30):
                    log('⚠ 還原前停服務沒有確認成功(port %d 仍有人聽)——仍繼續還原,請人工確認' % port)
                ur.restore_db(bpath, db_path)
                sok, sdetail = fu.start_service(port, db_path, health_url, timeout=60)
                if had_wd:
                    fu.start_watchdog()
                return finish(1, 'failed', False,
                              '自癒 migrate 未修好 schema（migrate=%s，%s）→ 已還原 DB；起回服務=%s'
                              % (mdetail, '；'.join(problems2[:3]), sok), rolled_back=True)
            healed.append('migrate 補 schema：%s' % mdetail)
        sok, sdetail = fu.start_service(port, db_path, health_url, timeout=60)
        if had_wd:
            fu.start_watchdog()
        post = fu.fingerprint(db_path)
        nolost = _same(pre, post)
        if not sok:
            return finish(1, 'failed', False,
                          '自癒後服務仍起不來：%s；DB 指紋 %s（%s）'
                          % (sdetail, '不變' if nolost else '★變了', _fp(post)))
        healed.append('服務已（重）起：%s' % sdetail)
        return finish(0, 'success', bool(nolost),
                      'already_current 冪等自癒完成（%s）；資料%s（%s）'
                      % ('；'.join(healed), '零損失' if nolost else '★變少', _fp(post)),
                      rolled_back=(not sguard_ok))
    if not gate_ok:
        # fetch_failed / gate_unreadable / branch_missing → 取不到/讀不到（含無憑證）；
        # not_approved → 遠端 release≠核可版（等待中樞核可，fail-closed 正常態）。
        if reason == 'not_approved':
            return finish(3, 'skipped', False,
                          info.get('message', '') + '（等待中樞核可，服務照跑、資料不動）')
        return finish(2, 'failed', False,
                      info.get('message', '') + '（一根手指都沒動，服務不受影響）')

    # ── 有可更新的核可版 → 走安全鏈 ──────────────────────────────────────────
    pre = fu.fingerprint(db_path)
    log('可更新至核可版 %s → 進安全鏈。更新前指紋：%s'
        % (entry['approved_commit'], _fp(pre)))
    had_wd = fu.stop_watchdog()
    if not fu.stop_service(port, timeout=30):               # 工單 20261013 第二項:停不乾淨就不換碼(還沒動程式碼/DB)
        if had_wd:
            fu.start_watchdog()
        return finish(1, 'failed', False, '停服務沒有確認成功(port %d 仍有人聽):未動程式碼/DB,放棄這次更新' % port)

    hang_marker = selfcheck_path + '.hang'
    if drill and sim and sim.startswith('hang:'):
        secs = int(sim.split(':', 1)[1])
        log('（演練 hang）停服務後 sleep %d 秒——供硬砍模擬斷電於最危險時刻' % secs)
        _touch(hang_marker)
        time.sleep(secs)

    _restore_migrate = None
    if drill and sim == 'migratefail':
        log('（演練 migratefail）讓 reversible_update 的 migrate 步強制失敗，驗自動回滾')
        _restore_migrate = ur.run_migrate

        def _boom(db):
            return False, '（演練）強制 migrate 失敗'
        ur.run_migrate = _boom
    elif drill and sim and sim.startswith('hangmigrate:'):
        # ★literal「migrate 途中強殺」：pull 已完成、migrate 進行中被砍。SQLite 未 commit 的交易
        #   會整筆回滾 → DB 內容不變；但 HEAD 已是核可版 → 冪等重跑走 already_current 自癒路徑。
        secs = int(sim.split(':', 1)[1])
        _restore_migrate = ur.run_migrate
        _orig = ur.run_migrate

        def _slow(db):
            log('（演練 hangmigrate）migrate 途中 sleep %d 秒供硬砍…' % secs)
            _touch(hang_marker)
            time.sleep(secs)
            return _orig(db)
        ur.run_migrate = _slow

    try:
        r = ur.reversible_update(root, db_path, branch, stamp)
    finally:
        if _restore_migrate is not None:
            ur.run_migrate = _restore_migrate

    if not r['ok']:
        # backup/pull 階段失敗＝什麼都沒動；migrate/schema 階段失敗＝reversible_update 已就地回滾。
        rolled = r.get('rolled_back', False)
        log('安全鏈在 [%s] 階段失敗：%s' % (r['stage'], r['detail']))
        sok, sdetail = fu.start_service(port, db_path, health_url, timeout=60)
        log('起回舊版服務：%s（%s）' % ('OK' if sok else 'FAIL', sdetail))
        if had_wd:
            fu.start_watchdog()
        post = fu.fingerprint(db_path)
        nolost = _same(pre, post)
        entry['local_commit'] = ur.head_commit(root)
        return finish(1, 'failed', False,
                      '[%s] %s；回滾=%s；起回舊版=%s；DB 指紋 %s（%s）'
                      % (r['stage'], r['detail'], rolled, sok,
                         '不變' if nolost else '★變了', _fp(post)),
                      rolled_back=rolled)

    entry['new_commit'] = r.get('new_commit', '') or ''
    log('可逆段全過：%s → %s。重啟新版 + 打健康頁…' % (r['prev_commit'], entry['new_commit']))

    # ── 監督層第 5 步：重啟新版 + 真 HTTP 健康頁；不健康→回滾 ────────────────────
    sok, sdetail = fu.start_service(port, db_path, health_url, timeout=60)
    if not sok:
        log('新版起不來/健康頁不過 → 回滾程式碼+DB，起回舊版')
        if not fu.stop_service(port, timeout=30):
            log('⚠ 回滾前停服務沒有確認成功(port %d 仍有人聽)——仍繼續回滾,請人工確認' % port)
        ur._rollback(root, db_path, r['prev_commit'], r['backup_path'])
        rok, rdetail = fu.start_service(port, db_path, health_url, timeout=60)
        if had_wd:
            fu.start_watchdog()
        post = fu.fingerprint(db_path)
        entry['local_commit'] = ur.head_commit(root)
        return finish(1, 'failed', False,
                      '新版健康頁不過（%s）→ 已回滾到 %s；起回舊版=%s；DB 指紋 %s（%s）'
                      % (sdetail, r['prev_commit'], rok,
                         '不變' if _same(pre, post) else '★變了', _fp(post)),
                      rolled_back=True)

    if had_wd:
        fu.start_watchdog()
    post = fu.fingerprint(db_path)
    entry['local_commit'] = entry['new_commit']
    nolost = _same(pre, post)
    return finish(0, 'success', bool(nolost),
                  '%s → %s，健康頁 200，資料%s（%s）'
                  % (r['prev_commit'], entry['new_commit'],
                     '零損失' if nolost else '★變少', _fp(post)))


def _fp(fp):
    return 'ie_process=%s actual-header=%s Σ=%r 表數=%s' % (
        fp.get('ie_process_rows'), fp.get('actual_headers'),
        fp.get('actual_sum'), fp.get('table_count'))


def _same(a, b):
    return all(a.get(k) == b.get(k) for k in ('ie_process_rows', 'actual_headers', 'actual_sum'))


# ── schtask 註冊（/ru <user> /it，非 SYSTEM；每日固定時段）──────────────────────

def build_schtask_cmd(root, task_name=None, runas=None, run_time=None):
    """組出註冊每晚更新排程的 schtasks 指令（list 形式）。

    /ru <user> /it：以現場使用者的**互動權杖**執行（僅登入時跑、免存密碼）。
      - **非 SYSTEM**：SYSTEM 沒有該使用者的 GCM 憑證、且 session 0 無法彈 UI（GCM 迴圈根因）。
      - /it 免密碼：註冊步在無人值守下不會卡在密碼提示。
    /sc daily /st <time>：每日固定下班後時段。
    /tr "<nightly_update.bat>"：執行體＝走完整安全鏈的那支。
    /f：單型冪等（同名先覆蓋，重跑不報「已存在」）。
    """
    task_name = task_name or NIGHTLY_TASK_NAME
    runas = runas or NIGHTLY_RUNAS
    run_time = run_time or NIGHTLY_TIME
    bat = os.path.join(root, NIGHTLY_BAT_REL)
    return ['schtasks', '/create', '/tn', task_name, '/tr', '"%s"' % bat,
            '/sc', 'daily', '/st', run_time, '/ru', runas, '/it', '/f'], bat


def register_schtask(root, task_name=None, runas=None, run_time=None, print_only=False):
    """註冊 + 驗證每晚更新 schtask。回傳 (ok, detail)。"""
    cmd, bat = build_schtask_cmd(root, task_name, runas, run_time)
    task_name = task_name or NIGHTLY_TASK_NAME
    printable = ' '.join(cmd)
    _emit('  schtasks 指令：%s' % printable)
    if not os.path.isfile(bat):
        return False, '找不到執行體 bat：%s（不像已在含 D-48 的版本上）' % bat
    if print_only:
        return True, '（--print-only）未真的註冊；指令如上'

    import sched_guard as _sg      # ★排程只准逐名白名單、建成功留註冊紀錄(C-1458)
    create, _refused, _msg = _sg.create_task(
        lambda a: subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace', timeout=120),
        cmd, who='nightly_update.register', say=_emit)
    if _refused:
        return False, _msg
    if create.returncode != 0:
        return False, ('schtasks /create rc=%s：%s'
                       % (create.returncode, (create.stderr or create.stdout or '').strip()[-200:]))
    # 驗證用 /xml（**locale-independent**：129 是繁中 Windows，/fo list 的「執行身分」標籤會是
    # cp950 中文，靠標籤字串解析會漏；XML 的 <UserId>/<LogonType>/<Command> 是穩定不受語系影響的）。
    import re
    q = subprocess.run(['schtasks', '/query', '/tn', task_name, '/xml', 'ONE'],
                       capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    xml = q.stdout or ''
    m_uid = re.search(r'<UserId>\s*(.*?)\s*</UserId>', xml, re.I | re.S)
    m_log = re.search(r'<LogonType>\s*(.*?)\s*</LogonType>', xml, re.I | re.S)
    uid = (m_uid.group(1) if m_uid else '').strip()
    logon = (m_log.group(1) if m_log else '').strip()
    points_to_bat = 'nightly_update.bat' in xml
    # SYSTEM 的表示：SID S-1-5-18，或 NT AUTHORITY\SYSTEM／LocalSystem。以上皆判為 SYSTEM＝不通過。
    up = uid.upper()
    is_system = ('S-1-5-18' in up) or ('SYSTEM' in up) or ('LOCALSYSTEM' in up)
    not_system = bool(uid) and not is_system
    ok = q.returncode == 0 and points_to_bat and not_system
    return ok, ('query rc=%s，指向 nightly_update.bat=%s，UserId=%s（非 SYSTEM=%s），LogonType=%s'
                % (q.returncode, points_to_bat, uid or '(空)', not_system, logon or '(空)'))


# ── on-demand 觸發（更新鍵單一通道，中樞 2026-07-20）──────────────────────────────
# ★為什麼按更新鍵要走這裡而不是在服務進程內跑 git：
#   真 129 實戰證：/api/system/update 在**服務身分**（SYSTEM）內執行 git → 服務身分無 GCM 憑證
#   → `fatal: unable to get password` → 更新永遠失敗。把更新鏈搬到有憑證的 **ie5 排程**（同一支
#   nightly_update.py，同一條安全鏈），按更新鍵只負責**觸發**那個排程（schtasks /run），
#   結果由排程寫進 nightly_selfcheck.json、前端輪詢顯示。全系統只剩這一條更新鏈（單一通道）。

def read_selfcheck_latest(selfcheck_path):
    """讀 nightly_selfcheck.json 的 latest（供端點在觸發前拍快照，前端輪詢比對是否有新結果）。
    無檔／壞檔 → None（呼叫端當『還沒有任何結果』）。"""
    try:
        with open(selfcheck_path, 'r', encoding='utf-8') as f:
            return (json.load(f) or {}).get('latest')
    except Exception:
        return None


def trigger_scheduled_update(task_name=None):
    """On-demand 觸發每晚更新 ie5 排程（schtasks /run）。回 (ok, detail)。

    ★不在此跑 git、不動 DB——只叫排程去跑（排程以 ie5 身分、有憑證）。schtasks /run 立即返回，
      真正的更新在排程進程非同步進行；結果看 nightly_selfcheck.json。
    ★排程未註冊（rc!=0）→ 明講需先跑 deploy_129 雙擊包，不靜默當成功。
    ★/it 排程需該使用者已登入才會真的跑——這一點鏡像機模不到（見 STATUS 未驗項）。"""
    task_name = task_name or NIGHTLY_TASK_NAME
    try:
        r = subprocess.run(['schtasks', '/run', '/tn', task_name],
                           capture_output=True, encoding='utf-8', errors='replace', timeout=30)
    except Exception as e:
        return False, 'schtasks /run 例外：%s' % e
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or '').strip()[-200:]
        return False, ('schtasks /run rc=%s：%s（排程「%s」可能未註冊——需先跑 '
                       'nightly_update.py --register 或 deploy_129 雙擊包）' % (r.returncode, tail, task_name))
    return True, '已觸發每晚更新排程「%s」（ie5 身分執行同一條安全鏈；請看下方輪詢結果）' % task_name


def main():
    ap = argparse.ArgumentParser(description='D-48 每晚自動更新排程（執行體 + schtask 註冊器）')
    ap.add_argument('--run', action='store_true', help='走完整安全鏈（預設）')
    ap.add_argument('--register', action='store_true', help='註冊每晚 schtask')
    ap.add_argument('--print-only', action='store_true', help='--register 時只印指令、不真註冊')
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--db', default=None)
    ap.add_argument('--branch', default=os.environ.get('ATLAS_BRANCH') or 'release')
    ap.add_argument('--port', type=int, default=int(os.environ.get('ATLAS_PORT', '5000')))
    ap.add_argument('--health-url', default=None)
    ap.add_argument('--selfcheck', default=None)
    ap.add_argument('--stamp', default=None)
    ap.add_argument('--task-name', default=None)
    ap.add_argument('--runas', default=None)
    ap.add_argument('--time', dest='run_time', default=None)
    ap.add_argument('--simulate', default=None, help='演練 seam（需 ATLAS_DRILL=1）：hang:N / migratefail')
    a = ap.parse_args()

    root = os.path.abspath(a.root)

    if a.register:
        _emit('=' * 70)
        _emit('nightly_update --register — 註冊每晚自動更新 schtask（/ru <user> /it，非 SYSTEM）')
        _emit('=' * 70)
        ok, detail = register_schtask(root, a.task_name, a.runas, a.run_time, a.print_only)
        _emit('  %s %s' % ('[OK]' if ok else '[X] ', detail))
        return 0 if ok else 1

    # 預設 = --run
    db_path = a.db or os.environ.get('ATLAS_DB') or os.path.join(root, 'flask_backend', 'data', 'atlas.db')
    port = a.port
    health_url = a.health_url or 'http://127.0.0.1:%d/api/health' % port
    selfcheck_path = a.selfcheck or os.path.join(root, SELFCHECK_REL)
    stamp = a.stamp or datetime.now().strftime('%Y%m%d_%H%M%S')
    sim = a.simulate if os.environ.get('ATLAS_DRILL') == '1' else None

    try:
        code, _entry = nightly_run(root, db_path, a.branch, port, health_url,
                                   stamp, selfcheck_path, sim=sim)
    except Exception as e:
        # 劇本外例外也要寫自檢頁（紅字），且乾淨非 0 退出——不留半份、不彈窗。
        _emit('[X] nightly_update 劇本外例外：%r' % e)
        try:
            write_selfcheck(selfcheck_path,
                            {'result': 'failed', 'ok': False, 'reason': 'exception',
                             'detail': repr(e)[:300], 'rolled_back': False})
        except Exception:
            pass
        return 1
    return code


if __name__ == '__main__':
    sys.exit(main())
