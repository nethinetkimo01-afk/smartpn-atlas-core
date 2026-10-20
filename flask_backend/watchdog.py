#!/usr/bin/env python3
"""Watchdog: every 30s checks port 5000; restarts the server (serve.py) if down.

B1-C（2026-07-16）補三件現場會咬人的事：
  1. 重啟不無限重試：連續失敗 MAX_FAILS 次就停手 + 寫狀態檔。
     ★為什麼要停手：服務起不來通常是「起不來的原因還在」（守門擋、port 被占、DB 壞）。
       每 30s 重試一次不會讓它變好，只會每 30s 生一個新進程、洗掉 log、把 CPU 吃滿，
       真正的錯誤訊息被自己的重試洗到看不見。停手不是放棄，是把現場**留在可診斷的狀態**。
  2. 狀態檔 watchdog_status.json：管理頁/中樞看得到「它還在守 / 它放棄了、為什麼」。
     沒有狀態檔的看門狗＝安靜地死掉，跟沒有看門狗一樣。
  3. log rotation：watchdog.log / flask_boot.log 無限長大會塞爆磁碟（正是 B1 要防的）。
"""
import socket, subprocess, time, os, sys, datetime, atexit, json

# Launch via waitress (serve.py), not app.py — see test_output/ie_stress_waitress.md.
SERVE_PY  = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'serve.py')
BOOT_LOG  = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_boot.log')
LOCK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'watchdog.lock')
STATUS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'watchdog_status.json')
PORT     = int(os.environ.get('ATLAS_PORT', '5000'))   # 與 serve.py 同一個來源，自測才能用別的 port
INTERVAL = int(os.environ.get('ATLAS_WATCHDOG_INTERVAL', '30'))
MAX_FAILS = int(os.environ.get('ATLAS_WATCHDOG_MAX_FAILS', '5'))   # 連續失敗幾次後停手
LOG_MAX_BYTES = int(os.environ.get('ATLAS_LOG_MAX_BYTES', str(5 * 1024 * 1024)))
LOG_KEEP = int(os.environ.get('ATLAS_LOG_KEEP', '3'))
_proc    = None
_fails   = 0

PYTHON = sys.executable


def rotate_log(path, max_bytes=LOG_MAX_BYTES, keep=LOG_KEEP):
    """超過 max_bytes 就把 x.log 轉存成 x.log.1（.1→.2…），只留 keep 份。

    ★自己寫而不用 logging.RotatingFileHandler：這些 log 是**子進程用 shell 重導向寫的**
      （start.bat 的 >> flask_boot.log），檔案握把不在 Python 手上，RotatingFileHandler
      管不到。輪替只能在「開檔前」這個時間點做，所以放在這裡。
    """
    try:
        if not os.path.isfile(path) or os.path.getsize(path) < max_bytes:
            return False
        for i in range(keep, 0, -1):
            older, newer = f'{path}.{i}', (f'{path}.{i-1}' if i > 1 else path)
            if os.path.isfile(newer):
                if i == keep and os.path.isfile(older):
                    os.remove(older)        # 最舊的丟掉
                os.replace(newer, older)
        return True
    except OSError:
        return False   # 輪替失敗不能讓看門狗掛掉——它的本業是守服務


def write_status(state, detail=''):
    """狀態檔：giving_up / watching / restarting。管理頁與中樞靠它知道看門狗還活著沒。"""
    try:
        with open(STATUS_FILE, 'w', encoding='utf-8') as f:
            json.dump({'state': state, 'detail': detail, 'fails': _fails,
                       'pid': os.getpid(), 'port': PORT,
                       'at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')},
                      f, ensure_ascii=False)
    except OSError:
        pass


def log(msg):
    ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f'[{ts}] {msg}', flush=True)


def port_alive():
    try:
        with socket.create_connection(('127.0.0.1', PORT), timeout=3):
            return True
    except OSError:
        return False


def start_flask():
    """起服務並回報「真的起來了沒」（以 port 為準，不以 Popen 沒丟例外為準）。"""
    global _proc
    log('Starting server serve.py (waitress) on port %d ...' % PORT)
    rotate_log(BOOT_LOG)      # 開檔前輪替：這是唯一握把不在別人手上的時機
    boot_fh = open(BOOT_LOG, 'a')
    # ★把 ATLAS_PORT **明確傳下去**，不靠繼承（Q-A 第 5 項，2026-08-03 修）。
    #   舊碼 `Popen([PYTHON, SERVE_PY], cwd=..., stdout=..., stderr=...)` 沒有 `env=` →
    #   子進程繼承看門狗當下的環境。多數時候剛好一致，但**結構上允許**
    #   「看門狗守 A、它拉起來的服務聽 B」這種錯配：
    #   看門狗判 A 沒回應 → 起一個聽 B 的服務 → A 永遠不會活 → 連續失敗 MAX_FAILS 次後
    #   giving_up，而 B 那邊其實跑得好好的。這種現場沒有人回推得出來。
    #   ∴ 這裡用 `dict(os.environ)` 複製一份並**把 PORT 釘死**（PORT 就是本看門狗守的那個），
    #   讓「守的 port」與「起的 port」在同一個變數上，不可能分岔。
    env = dict(os.environ)
    env['ATLAS_PORT'] = str(PORT)
    _proc = subprocess.Popen(
        [PYTHON, SERVE_PY],
        cwd=os.path.dirname(SERVE_PY),
        stdout=boot_fh,
        stderr=boot_fh,
        env=env,
    )
    time.sleep(5)
    if port_alive():
        log(f'Server started (pid={_proc.pid})')
        return True
    rc = _proc.poll()
    # ★serve.py 守門不過會 exit 3 —— 那不是「慢，再等等」，是「這份 DB/程式配不起來」，
    #   重試一百次也一樣。把退出碼講出來，讓 log 有得查。
    log('WARNING: server not responding on port %d%s'
        % (PORT, f'（進程已退出 exit={rc}）' if rc is not None else '（進程還在，但沒起來）'))
    return False


# ── 防多開機制 (single-instance guard) ────────────────────────────────────────
# 啟動時：若已有 watchdog 正常運作(lock 內 PID 存活 且 port 5000 alive) → 本實例退出。
# 否則(lock 不存在 / PID 已死 / port 沒起來) → 取得控制權，寫入自己的 PID。
def pid_alive(pid):
    """Windows: 用 tasklist 判斷該 PID 進程是否存在；非 Windows fallback os.kill(pid,0)。"""
    if not pid or pid <= 0:
        return False
    try:
        out = subprocess.check_output(
            ['tasklist', '/FI', f'PID eq {pid}', '/NH', '/FO', 'CSV'],
            encoding='utf-8', errors='replace', stderr=subprocess.DEVNULL,
        )
        return f'"{pid}"' in out   # CSV 欄位如 "python.exe","<pid>",... ；查無時為 INFO: No tasks
    except Exception:
        try:
            os.kill(pid, 0)        # POSIX fallback
            return True
        except Exception:
            return False


def read_lock():
    try:
        with open(LOCK_FILE) as f:
            return int(f.read().strip())
    except Exception:
        return None


def write_lock():
    with open(LOCK_FILE, 'w') as f:
        f.write(str(os.getpid()))


def clear_lock():
    """程式結束時清除自己持有的 lock（不誤刪別的實例寫的 lock）。"""
    try:
        if read_lock() == os.getpid():
            os.remove(LOCK_FILE)
    except Exception:
        pass


def acquire_or_exit():
    existing = read_lock()
    if existing and existing != os.getpid() and pid_alive(existing) and port_alive():
        # ★訊息裡的 port 不可寫死 5000：一寫死，日誌就會在演練場說謊
        #   （實得：同一份 watchdog.log 裡 5797 與 5000 交錯，看的人分不出哪顆守哪個）。
        log(f'已有 watchdog 運作中 (pid={existing}, port {PORT} alive)，本實例退出')
        sys.exit(0)
    if existing and not pid_alive(existing):
        log(f'偵測到殘留 lock (pid={existing} 已不存在)，接管控制權')
    write_lock()
    atexit.register(clear_lock)
    log(f'取得 watchdog 控制權 (pid={os.getpid()})')


def main_loop(max_iterations=None):
    """看門狗主迴圈。max_iterations 給自測用（不給＝永遠跑，正式現場的樣子）。"""
    global _fails
    n = 0
    while max_iterations is None or n < max_iterations:
        n += 1
        # 2-24 條 10~13:更新流程換版期間會寫維護旗標 ⇒ 這一圈不重啟、不動備援頁(服務本來就短暫不在)。
        #   旗標過了最長時限(= 更新總逾時)會被 maint_state 自己刪掉 ⇒ 下一圈照常接管,不會永遠停在維護。
        try:
            import update_common as _uc
            _ms = _uc.maint_state()
        except Exception:
            _ms = None
        if _ms == 'active':
            write_status('maintenance', '更新換版中,暫停重啟')
            if max_iterations is None or n < max_iterations:
                time.sleep(INTERVAL)
            continue
        if _ms == 'expired':
            log('維護模式超過最長時限,自動解除,恢復接管')
        try:                           # 備援頁(更新失敗留下的)佔著埠 ≠ 服務活著:先讓出埠,再往下走「重啟」
            import update_common as _uc
            if _uc.standby_alive():
                log('埠被備援頁佔著(服務不在):讓出埠並重啟服務')
                _uc.standby_stop(PORT)
        except Exception:
            pass
        if port_alive():
            if _fails:
                log(f'服務恢復（先前連續失敗 {_fails} 次）')
            _fails = 0
            write_status('watching', f'port {PORT} alive')
        elif _fails >= MAX_FAILS:
            # 停手：不再重試，但**繼續守著**——服務若被人手動修好，下一圈就會偵測到並歸零。
            # 停的是「重啟」，不是「監看」。
            write_status('giving_up',
                         f'連續 {_fails} 次重啟後 port {PORT} 仍無回應 → 已停止重試，'
                         f'等待人工處理（詳見 flask_boot.log）。修好後本程式會自動恢復監看。')
            log(f'已停止重試（連續失敗 {_fails} 次）— 狀態寫入 {os.path.basename(STATUS_FILE)}')
        else:
            log(f'Port {PORT} down — restarting Flask ...（第 {_fails + 1} 次）')
            if _proc:
                try:
                    _proc.terminate()
                except Exception:
                    pass
            write_status('restarting', f'第 {_fails + 1} 次重啟')
            if start_flask():
                _fails = 0
                write_status('watching', '重啟成功')
            else:
                _fails += 1
                write_status('restarting', f'第 {_fails} 次重啟失敗')
        rotate_log(LOG_FILE)
        if max_iterations is None or n < max_iterations:
            time.sleep(INTERVAL)
    return _fails


LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'watchdog.log')

if __name__ == '__main__':
    acquire_or_exit()
    log(f'Watchdog started — monitoring port {PORT} every {INTERVAL}s'
        f'（連續失敗 {MAX_FAILS} 次即停止重試並寫狀態檔）')
    write_status('watching', 'started')
    main_loop()
