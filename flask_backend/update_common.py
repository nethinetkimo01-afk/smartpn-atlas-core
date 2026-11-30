# -*- coding: utf-8 -*-
"""update_common.py —— 更新流程的共用件(規格 `規格書修正單_20261009_更新流程驗收與逾時`)。

  ① 逾時設定:從 `update_settings.json` 讀(總逾時 + 每步逾時);讀不到就用下面 DEFAULTS(初值 = 預演實測 ×5)。
  ② 行程存活:`pid_alive(pid)`;更新行程 pid 記在結果檔,畫面問狀態時用它判「running 但行程已不在」。
  ③ 未完成標記 `data/update_in_progress.json`:換程式【之前】寫下,成功或回滾做完才清。
     服務/站啟動時先看它(`recover_if_unfinished`):標記還在、更新行程已不在 ⇒ 上次死在半路 ⇒ 自動回滾。
     (不能靠更新行程自己記得回滾:停電、當機、被殺,它都沒機會。)
  ④ 回滾共用件 `unswap` / `restore_state`:更新行程失敗時用,開機自動收尾也用,只有一份實作。

★本檔只用標準庫,而且不 import app / database —— 開機收尾要在「服務自己都還沒起來」時就能跑。
"""
import ctypes
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
RESULT = os.path.join(DATA, 'update_result.json')
STATE = os.path.join(DATA, 'update_state.json')
MARKER = os.path.join(DATA, 'update_in_progress.json')
SETTINGS = os.path.join(HERE, 'update_settings.json')


def bind_install_tree(tree):
    """離線包用 pack 內 first_boot 驅動時,狀態檔必須寫進【安裝樹】而非 pack。"""
    global HERE, DATA, RESULT, STATE, MARKER, SETTINGS, MAINT, STANDBY_PID, NOTICE
    HERE = os.path.join(os.path.abspath(tree), 'flask_backend')
    DATA = os.path.join(HERE, 'data')
    RESULT = os.path.join(DATA, 'update_result.json')
    STATE = os.path.join(DATA, 'update_state.json')
    MARKER = os.path.join(DATA, 'update_in_progress.json')
    SETTINGS = os.path.join(HERE, 'update_settings.json')
    MAINT = os.path.join(DATA, 'update_maintenance.json')
    STANDBY_PID = os.path.join(DATA, 'standby.pid')
    NOTICE = os.path.join(DATA, 'update_notice.json')

# 初值 = 預演實測 ×5(實測表見 DC\5_產出\更新逾時實測_20261009.md);現場要調只改 update_settings.json,不改程式。
DEFAULTS = {
    'total_s': 900,
    'steps_s': {'stage': 180, 'backup': 180, 'stop': 60, 'swap': 120, 'stamp': 30, 'migrate': 300, 'start': 120, 'health': 120,
                'verify': 60, 'rollback': 300},
    # 筆數比對時略過的表(這幾張本來就會在更新期間變動)
    'rowcount_ignore': ['activity_log', 'system_log', 'sessions', 'login_attempts'],
    'countdown_s': 180,          # 按下更新後、真正停站前的倒數(讓大家先存檔)
    'est_minutes': 1,            # 備援頁顯示的「約 N 分鐘」
    'tmp_reserve_mb': 200,       # 取包到本機暫存:除了包本身大小,還要多留的空間(MB);不足 ⇒ 複製前就停(E-UPD-04)
    'tmp_dir': '',               # 本機暫存位置;空 = 自動(129 安裝樹 <C:\\SmartPN>\\app ⇒ <C:\\SmartPN>\\_tmp;其它 ⇒ <tree>\\flask_backend\\data\\update_stage)
    # ★往來 045 第一項:'field_lock' 鍵已拿掉(查不到條文);設定檔裡有這個鍵 ⇒ 讀到也忽略。
}
STEP_LABEL = {'precheck': '權限預檢', 'countdown': '倒數中,請先存檔', 'stage': '下載更新檔', 'backup': '備份資料庫', 'stop': '停止服務', 'swap': '換程式',
              'stamp': '寫入批次戳記', 'migrate': '升級資料庫',
              'start': '啟動服務', 'health': '檢查服務', 'verify': '核對資料筆數', 'rollback': '回滾'}


def settings():
    s = {'total_s': DEFAULTS['total_s'], 'steps_s': dict(DEFAULTS['steps_s']),
         'rowcount_ignore': list(DEFAULTS['rowcount_ignore']), 'countdown_s': DEFAULTS['countdown_s'],
         'est_minutes': DEFAULTS['est_minutes'],
         'tmp_reserve_mb': DEFAULTS['tmp_reserve_mb'], 'tmp_dir': DEFAULTS['tmp_dir']}
    try:
        with io.open(SETTINGS, encoding='utf-8-sig') as f:
            d = json.load(f)
        if isinstance(d.get('total_s'), (int, float)) and d['total_s'] > 0:
            s['total_s'] = d['total_s']
        for k, v in (d.get('steps_s') or {}).items():
            if isinstance(v, (int, float)) and v > 0:
                s['steps_s'][k] = v
        for k in ('countdown_s', 'est_minutes'):
            if isinstance(d.get(k), (int, float)) and d[k] >= 0:
                s[k] = d[k]
        if isinstance(d.get('tmp_reserve_mb'), (int, float)) and d['tmp_reserve_mb'] >= 0:
            s['tmp_reserve_mb'] = d['tmp_reserve_mb']
        if isinstance(d.get('tmp_dir'), str):
            s['tmp_dir'] = d['tmp_dir']
        if isinstance(d.get('rowcount_ignore'), list):
            s['rowcount_ignore'] = d['rowcount_ignore']
    except Exception:
        pass
    return s


def stage_dir(tree):
    """本機暫存位置(規格 20261009取包與安裝一律先複製到本機 條 3:固定一處,不用桌面/%TEMP%)。
    設定 tmp_dir 優先;否則安裝樹最後一層叫 app ⇒ 它旁邊的 _tmp(129 = C:\\SmartPN\\_tmp);其它站(開發/演練)⇒ 樹內 data\\update_stage。"""
    d = (settings().get('tmp_dir') or '').strip()
    if d:
        return d
    tree = os.path.abspath(tree)
    if os.path.basename(tree).lower() == 'app':
        return os.path.join(os.path.dirname(tree), '_tmp')
    return os.path.join(tree, 'flask_backend', 'data', 'update_stage')


def read_json(p):
    try:
        with io.open(p, encoding='utf-8-sig') as f:
            return json.load(f)
    except Exception:
        return None


def write_json(p, obj):
    """先寫暫存再換名:斷電/被殺時不會留下寫一半的 JSON(留下的要嘛是舊的、要嘛是新的)。"""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(obj, ensure_ascii=False))
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    os.replace(tmp, p)


def pid_alive(pid):
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)           # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = ctypes.c_ulong(0)
        if not k.GetExitCodeProcess(h, ctypes.byref(code)):
            return False
        return code.value == 259                    # STILL_ACTIVE
    finally:
        k.CloseHandle(h)


def boot_time():
    """這台機器開機的時間(epoch 秒)。標記比它舊 ⇒ 機器重開過 ⇒ 標記裡的更新行程一定已死(pid 可能被別人重用)。"""
    try:
        return time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000.0
    except Exception:
        return 0


def _same_file(a, b):
    """兩個檔內容相同?讀不到(被鎖)⇒ False(呼叫者照常去複製)。"""
    try:
        import filecmp
        return os.path.isfile(b) and filecmp.cmp(a, b, shallow=False)
    except Exception:
        return False


def unswap(tree, rbdir):
    n = 0
    for dp, dn, fn in os.walk(rbdir):
        for f in fn:
            src = os.path.join(dp, f)
            rel = os.path.relpath(src, rbdir)
            if rel == '_added.txt':
                continue
            dst = os.path.join(tree, rel)
            # 2026-10-20(2-18 條 15 / 021 P-2):換程式中途被擋下的那個檔根本沒被蓋掉(內容 = 備份)⇒ 不必、也不該再寫它
            #   (它可能還被鎖著,硬寫會讓回滾自己失敗);內容不同的才寫回。
            if _same_file(src, dst):
                n += 1
                continue
            shutil.copy2(src, dst)
            n += 1
    ap = os.path.join(rbdir, '_added.txt')
    if os.path.exists(ap):
        for rel in [l.strip() for l in io.open(ap, encoding='utf-8') if l.strip()]:
            t = os.path.join(tree, rel)
            if os.path.exists(t):
                os.remove(t)
    return n


def db_may_have_changed(phase):
    """升級庫開始之後,資料庫才可能被動過;在那之前(停站、換程式)庫原封不動,不必、也不該拿備份蓋掉。"""
    return phase in ('migrate', 'start', 'health', 'verify')


def restore_state(tree, rbdir, db, bk, phase, say=print):
    """回滾共用:程式退回 → (庫可能被動過才)把備份還原回去。呼叫前,服務必須已停。回 (退回檔數, 是否還原了庫)。"""
    n = 0
    if rbdir and os.path.isdir(rbdir):
        n = unswap(tree, rbdir)
    restored = False
    if db_may_have_changed(phase) and bk and os.path.isfile(bk):
        for sfx in ('-wal', '-shm'):
            for _i in range(20):                   # 檔案鎖放掉要一點時間:重試最多 ~10 秒
                try:
                    if os.path.exists(db + sfx):
                        os.remove(db + sfx)
                    break
                except OSError:
                    time.sleep(0.5)
        shutil.copy2(bk, db)
        restored = True
    say('退回:程式 %d 檔;資料庫%s' % (n, '已用更新前備份還原' if restored else '未動過,不需還原'))
    return n, restored


def _prev_batch_restore(marker):
    """回滾時把 update_state.json 改回更新前的批次(健檢要對的是批次,失敗就不該留著新批次號)。"""
    prev = marker.get('prev_batch')
    try:
        if prev is None:
            if os.path.exists(STATE):
                os.remove(STATE)
        else:
            write_json(STATE, {'batch': prev, 'at': time.strftime('%Y-%m-%d %H:%M:%S')})
    except Exception:
        pass


def recover_if_unfinished(say=print):
    """★開機自動收尾。服務/站啟動【之前】呼叫。
    標記不在 → 回 None。標記在而更新行程還活著(且沒逾時太久)→ 回 'busy'(更新正在做,不要碰)。
    標記在而更新行程已不在(死了、停電、當機)→ 自動回滾、清標記、寫失敗結果 → 回 'rolled_back';
    回滾自己出錯 → 標記保留、結果寫「回滾失敗,請找 Jim」→ 回 'failed'(下次啟動會再試一次)。
    ★呼叫者在此之後照常把服務起來 —— 回滾不依賴看門狗、也不依賴更新行程記得做。"""
    m = read_json(MARKER)
    if not m:
        return None
    now = time.time()
    started = float(m.get('ts') or 0)
    rebooted = started < boot_time() - 5
    total = settings()['total_s']
    if (not rebooted) and pid_alive(m.get('pid')) and (now - started) < total * 2:
        return 'busy'
    say('★偵測到上次更新沒做完(第 %s 批,停在「%s」,更新行程 %s):自動回滾' %
        (m.get('target'), STEP_LABEL.get(m.get('phase'), m.get('phase')), '已不在' if not rebooted else '隨重開機消失'))
    code, reason = 'E-UPD-14', '上次更新中途中斷,已自動回滾,系統維持原版本'
    try:
        # 服務若有殘留(例如更新行程死了但新服務已起) —— 呼叫者(serve/station)此刻是要啟動的一方,埠上不會有東西;不在這裡殺行程
        restore_state(m.get('tree') or os.path.dirname(HERE), m.get('rbdir'), m.get('db'), m.get('backup'), m.get('phase'), say)
        _prev_batch_restore(m)
        os.remove(MARKER)
        res = {'running': False, 'ok': False, 'batch': m.get('prev_batch'), 'from': m.get('prev_batch'), 'ts': now,
               'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'code': code, 'reason': reason, 'scope': '',
               'last_line': '開機自動收尾:' + reason, 'log': ['開機自動收尾:' + reason], 'recovered': True}
        write_json(RESULT, res)
        _incident(m, code, reason)
        return 'rolled_back'
    except Exception as e:
        code, reason = 'E-UPD-15', '自動回滾失敗,請找 Jim(%s: %s)' % (type(e).__name__, str(e)[:120])
        say('★' + reason)
        try:
            write_json(RESULT, {'running': False, 'ok': False, 'batch': None, 'from': m.get('prev_batch'), 'ts': now,
                                'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'code': code, 'reason': reason, 'scope': '',
                                'last_line': reason, 'log': [reason]})
            _incident(m, code, reason)
        except Exception:
            pass
        return 'failed'


INCIDENT_DIR = r'D:\smartpn-datacenter\DC\5_產出\更新事故'


def _incident(marker, code, reason, extra=''):
    """事故紀錄:資料中心有這個資料夾才寫(129 沒有就略過;寫不進去不影響更新結果)。"""
    try:
        d = INCIDENT_DIR
        if not os.path.isdir(os.path.dirname(d)):
            return
        os.makedirs(d, exist_ok=True)
        name = time.strftime('%Y%m%d_%H%M%S') + '_第%s批_%s.md' % (marker.get('target'), code)
        with io.open(os.path.join(d, name), 'w', encoding='utf-8') as f:
            f.write('# 更新事故 %s\n\n- 時間:%s\n- 批:第 %s 批(原為第 %s 批)\n- 停在:%s\n- 代碼:%s\n- 說明:%s\n- 備份:%s\n%s\n' % (
                code, time.strftime('%Y-%m-%d %H:%M:%S'), marker.get('target'), marker.get('prev_batch'),
                STEP_LABEL.get(marker.get('phase'), marker.get('phase')), code, reason, marker.get('backup'), extra))
    except Exception:
        pass


# ── 看門狗維護模式(2-24 條 10~13)──────────────────────────────────────────
# 換版開始前寫這個旗標,看門狗看到它就暫停重啟;換版結束或逾時中止後清掉。
# 旗標自帶最長時限 until(= 更新總逾時,條 13):過了時限,看門狗自己把旗標刪掉、恢復接管 —— 更新行程死在半路也不會永遠停在維護。
MAINT = os.path.join(DATA, 'update_maintenance.json')


def maint_enter(seconds, pid=None, step=''):
    now = time.time()
    write_json(MAINT, {'since': now, 'until': now + float(seconds), 'pid': pid or os.getpid(), 'step': step})


def maint_exit():
    try:
        os.remove(MAINT)
        return True
    except OSError:
        return not os.path.exists(MAINT)


def maint_state(path=None):
    """看門狗每一輪問一次。回 'active'(維護中,不要重啟)/ None(沒有旗標,照常)。
    旗標過了最長時限 ⇒ 刪掉旗標、回 'expired'(看門狗照常接管)。旗標壞了(讀不到 until)⇒ 當作過期,不得卡住看門狗。"""
    p = path or MAINT
    if not os.path.exists(p):
        return None
    m = read_json(p) or {}
    try:
        until = float(m.get('until'))
    except Exception:
        until = 0
    if time.time() < until:
        return 'active'
    try:
        os.remove(p)
    except OSError:
        pass
    return 'expired'


# ── 權限(2-18 條 15、16)──────────────────────────────────────────────────
# 本機動作被作業系統或安全軟體擋下的錯誤:存取被拒 5、共用違規 32、鎖定違規 33、沒有該權限 1314
LOCAL_DENIED = {5, 32, 33, 1314}


def local_denied(ex):
    return isinstance(ex, PermissionError) or getattr(ex, 'winerror', None) in LOCAL_DENIED


def identity():
    """當時的執行身分(日誌用):網域\\帳號;拿不到就寫拿不到,不猜。"""
    try:
        u = os.environ.get('USERNAME') or ''
        d = os.environ.get('USERDOMAIN') or ''
        import getpass
        u = u or getpass.getuser()
        return ('%s\\%s' % (d, u)) if d else u
    except Exception:
        return '(查不到執行身分)'


def os_error_text(ex):
    """作業系統回的原始錯誤(日誌用):winerror / errno / 系統訊息 / 檔名。"""
    return 'winerror=%s errno=%s %s 檔=%s' % (getattr(ex, 'winerror', None), getattr(ex, 'errno', None),
                                            getattr(ex, 'strerror', None) or str(ex), getattr(ex, 'filename', None))


def _probe_write(d):
    """在 d 裡做一次最小的試寫:建 → 寫 → 刪。回 None = 過;否則回例外。"""
    try:
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, '_perm_probe_%d.tmp' % os.getpid())
        with open(p, 'w') as f:
            f.write('x')
        os.remove(p)
        return None
    except Exception as e:                       # noqa: BLE001
        return e


def _probe_kill_right(pid):
    """服務控制的試查:對該 pid 要一次「可結束」的控制代碼(PROCESS_TERMINATE),拿得到就放掉 —— 不結束它。"""
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x0001, False, int(pid))
    if not h:
        err = ctypes.GetLastError()
        if err == 87:                            # 參數錯 = 行程已不在,不算權限問題
            return None
        e = OSError(None, ctypes.FormatError(err).strip(), None, err)
        return e
    k.CloseHandle(h)
    return None


def perm_precheck(stage, tree, pids=()):
    """權限預檢(2-18 條 16):暫存目錄、程式樹各試寫一次,服務控制(要停的那幾個 pid)各試查一次。
    回 [(項目, 位置, 例外)](空 = 全過)。不改任何東西:試寫的檔當場刪掉,試查不結束行程。"""
    bad = []
    e = _probe_write(stage)
    if e is not None:
        bad.append(('暫存目錄', stage, e))
    for d in (os.path.join(tree, 'flask_backend'), tree):
        e = _probe_write(d)
        if e is not None:
            bad.append(('程式樹', d, e))
            break
    for pid in pids:
        if pid:
            e = _probe_kill_right(pid)
            if e is not None:
                bad.append(('服務控制', 'pid %s' % pid, e))
    return bad


# ── 備援頁(standby.py)與更新通知 ──────────────────────────────────────────
STANDBY_PID = os.path.join(DATA, 'standby.pid')
NOTICE = os.path.join(DATA, 'update_notice.json')


def _port_free(port):
    s = socket.socket()
    s.settimeout(0.6)
    try:
        return s.connect_ex(('127.0.0.1', int(port))) != 0
    finally:
        s.close()


def _cmdline(pid):
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                            "(Get-CimInstance Win32_Process -Filter 'ProcessId=%d').CommandLine" % int(pid)],
                           capture_output=True, timeout=30, creationflags=0x08000000)
        return (r.stdout or b'').decode('utf-8', 'replace')
    except Exception:
        return ''


def standby_stop(port=None, wait=15):
    """把備援頁殺掉(只殺那一個 pid,不加 /T),等埠放掉。沒有備援頁在跑 ⇒ 什麼都不做。回 True = 沒有東西佔著(或已放掉)。"""
    try:
        pid = int(io.open(STANDBY_PID, encoding='utf-8').read().strip())
    except Exception:
        return True
    if pid_alive(pid) and 'standby.py' in _cmdline(pid):          # pid 檔可能過期(pid 被別的行程重用):確認真的是備援頁才殺
        subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True, creationflags=0x08000000)
    for _ in range(int(wait * 2)):
        if not pid_alive(pid) or 'standby.py' not in _cmdline(pid):
            break
        time.sleep(0.5)
    try:
        os.remove(STANDBY_PID)
    except OSError:
        pass
    if port is None:
        return True
    for _ in range(int(wait * 2)):
        if _port_free(port):
            return True
        time.sleep(0.5)
    return _port_free(port)


def standby_start(port, mode='updating', minutes=3):
    """起備援頁佔住埠。先把舊的備援頁停掉(換模式用)。起不來不丟例外 —— 它只是讓畫面好看,不是更新成敗的條件。"""
    try:
        standby_stop(None, 5)
        for _ in range(20):
            if _port_free(port):
                break
            time.sleep(0.5)
        os.makedirs(DATA, exist_ok=True)
        subprocess.Popen([sys.executable, os.path.join(HERE, 'standby.py'), '--port', str(port), '--mode', mode,
                          '--minutes', str(int(minutes)), '--pidfile', STANDBY_PID], cwd=HERE,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=0x00000008 | 0x08000000)
        return True
    except Exception:
        return False


def standby_alive():
    try:
        pid = int(io.open(STANDBY_PID, encoding='utf-8').read().strip())
        return pid_alive(pid) and 'standby.py' in _cmdline(pid)
    except Exception:
        return False


def notice():
    """給畫面的更新通知:倒數中 → {'mode':'countdown','seconds_left':n,'minutes':m};否則 {'mode':None}。"""
    n = read_json(NOTICE)
    if not n:
        return {'mode': None}
    left = float(n.get('start_at', 0)) - time.time()
    if left <= 0:
        return {'mode': 'updating', 'minutes': n.get('est_minutes')}
    return {'mode': 'countdown', 'seconds_left': int(left) + 1, 'minutes': max(1, int((left + 59) // 60)), 'target': n.get('target')}
