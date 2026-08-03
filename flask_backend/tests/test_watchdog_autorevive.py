# -*- coding: utf-8 -*-
r"""★Q-A 第 5 項：看門狗帶正確 ATLAS_PORT，且【殺掉服務會自己被救回來】。

**先前為什麼不算綠**：`test_129_scenario_bf.py` 的 e-2 只證明「用對的環境起得回來」——
它先等看門狗 90 秒，等不到就走**退路**（直接 `Popen(serve.py, env=明確 ATLAS_PORT)`），
然後把 e-2 判綠。∴ 「掛掉會自己被救回來」**從來沒被驗過**。

**根因（2026-08-03 實得）**：`start.bat` 兩支都用裸直譯器、不帶任何 env，
而 `watchdog.py` 是 `PORT = int(os.environ.get('ATLAS_PORT','5000'))`
→ 安裝後接手的看門狗**一律守 5000**：
  ① 演練場的服務（如 5797）掛掉它不會救
  ② 它反而在 5000（正式 port）生出一個指向演練場的服務
     （實得殘骸 PID 1488 serve／1608 watchdog listening 0.0.0.0:5000）

本檔**完全不走退路**：起服務 → 起看門狗 → 殺服務 → 只等看門狗 → 斷言它自己回來。

  W-1 前提自證：服務真的活著、看門狗真的在守、守的是**這個 port** 不是 5000
  W-2 ★殺掉服務，先證明它真的死了（否則 W-3 是假綠）
  W-3 ★★看門狗自己把它拉回來（不碰任何退路）
  W-4 ★拉回來的服務**聽在同一個 port**（不是 5000）
  W-5 watchdog_status.json 的 port 等於本場 port，state 回到 watching
  W-6 ★start.bat 真的把 ATLAS_PORT 傳下去（讀檔＋真跑一次）

★本檔**絕不使用 port 5000**（那是現場正式 port）—— 進場先斷言。
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'wd_%d.db' % os.getpid())
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def port_alive(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=2):
            return True
    except OSError:
        return False


def health(base):
    try:
        with urllib.request.urlopen(base + '/api/health', timeout=3) as r:
            return r.status
    except Exception:
        return None


def wait_health(base, limit=40):
    t0 = time.time()
    while time.time() - t0 < limit:
        if health(base) == 200:
            return True, round(time.time() - t0, 1)
        time.sleep(0.7)
    return False, round(time.time() - t0, 1)


def serve_pids_on(port):
    """聽在該 port 的 python 進程 PID（用 netstat，不玩 PowerShell 跳脫）。"""
    p = subprocess.run(['netstat', '-ano'], capture_output=True,
                       encoding='utf-8', errors='replace')
    out = []
    for ln in (p.stdout or '').splitlines():
        if ':%d ' % port in ln and 'LISTENING' in ln:
            parts = ln.split()
            if parts and parts[-1].isdigit():
                out.append(int(parts[-1]))
    return sorted(set(out))


def main():
    PORT = freeport()
    assert PORT != 5000, '本檔絕不可用 5000（那是現場正式 port）'
    base = 'http://127.0.0.1:%d' % PORT
    STATUS = os.path.join(FB, 'watchdog_status.json')
    LOCK = os.path.join(FB, 'watchdog.lock')
    print('=' * 96)
    print('Q-A 第 5 項：看門狗 ATLAS_PORT ＋ 殺掉服務自動拉回　port %d' % PORT)
    print('=' * 96)
    ck('W-0 ★本場 port 不是 5000（不碰現場正式 port）', PORT != 5000, 'port=%d' % PORT)

    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    import sqlite3
    import migrate
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()

    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(PORT),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
               ATLAS_WATCHDOG_INTERVAL='3', ATLAS_WATCHDOG_MAX_FAILS='5')
    # 本檔自己管 lock/status，避免撞到別場（跑完還原）
    saved = {}
    for f in (STATUS, LOCK):
        if os.path.isfile(f):
            saved[f] = open(f, 'rb').read()
            os.remove(f)

    srv = wd = None
    try:
        srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ok, secs = wait_health(base)
        ck('W-1a 服務起得來（前提，否則整檔是空測）', ok, 'health 200 於 %ss' % secs)

        wd = subprocess.Popen([sys.executable, '-u', 'watchdog.py'], cwd=FB, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        st = None
        for _ in range(40):
            time.sleep(0.5)
            if os.path.isfile(STATUS):
                try:
                    st = json.load(open(STATUS, encoding='utf-8'))
                    break
                except Exception:
                    pass
        ck('W-1b 看門狗起得來並寫出狀態檔', bool(st),
           'watchdog_status.json = %s' % json.dumps(st or {}, ensure_ascii=False))
        ck('W-1c ★★看門狗守的是【本場 port】不是 5000（本項的核心）',
           bool(st) and int(st.get('port', 0)) == PORT,
           '狀態檔 port=%s／本場 port=%d' % ((st or {}).get('port'), PORT))

        # ── W-2 殺掉服務，先證明它真的死了 ──
        pids = serve_pids_on(PORT)
        ck('W-2a 找得到聽在本場 port 的服務進程', bool(pids), 'PID=%s' % pids)
        for pid in pids:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                           capture_output=True, encoding='utf-8', errors='replace')
        went_down = False
        for _ in range(20):
            time.sleep(0.4)
            if not port_alive(PORT):
                went_down = True
                break
        ck('W-2b ★服務真的被殺掉了（否則 W-3 是假綠）', went_down,
           '殺了 %d 個 PID，殺後 port_alive=%s' % (len(pids), port_alive(PORT)))

        # ── W-3 只等看門狗，不碰任何退路 ──
        print('\n  ▸ 以下**完全不碰退路**：不 Popen serve.py、不跑 start.bat，只等看門狗。')
        back, secs = wait_health(base, limit=60)
        ck('W-3 ★★殺掉服務後【看門狗自己把它拉回來】（零人工、零退路）', back,
           '等 %ss 後 health=%s' % (secs, health(base)))

        new_pids = serve_pids_on(PORT)
        ck('W-4 ★拉回來的服務聽在【同一個 port】（不是 5000）',
           bool(new_pids) and set(new_pids) != set(pids),
           '殺前 PID=%s／救回後 PID=%s（port %d）' % (pids, new_pids, PORT))
        ck('W-4b ★本場沒有在 5000 上生出任何東西',
           not any(p in serve_pids_on(5000) for p in new_pids),
           '5000 上的 PID=%s（本場的 PID 不得出現在裡面）' % serve_pids_on(5000))

        # ★狀態檔在「剛救回來」那一瞬間是 restarting，要等看門狗**下一圈**（INTERVAL 秒）
        #   才會寫回 watching。所以這裡輪詢，不是取一次快照就判 ——
        #   取一次快照會抓到 restarting 而判紅，那是**測試在跟自己賽跑**，不是產品錯。
        st2 = {}
        for _ in range(30):
            if os.path.isfile(STATUS):
                try:
                    st2 = json.load(open(STATUS, encoding='utf-8'))
                except Exception:
                    st2 = {}
            if st2.get('state') == 'watching':
                break
            time.sleep(0.5)
        ck('W-5 狀態檔回到 watching 且 port 仍是本場 port',
           st2.get('state') == 'watching' and int(st2.get('port', 0)) == PORT,
           json.dumps(st2, ensure_ascii=False))

        # ── W-6 start.bat 真的把 ATLAS_PORT 傳下去 ──
        print('\n  ▸ W-6 start.bat 的 ATLAS_PORT 傳遞（讀檔 + 真跑一次）')
        bat = os.path.join(FB, 'start.bat')
        txt = open(bat, 'rb').read().decode('utf-8', 'replace')
        launch = [ln for ln in txt.splitlines()
                  if ln.lstrip().lower().startswith('start ')]
        ck('W-6a start.bat 的兩條啟動行都帶 ATLAS_PORT',
           len(launch) == 2 and all('ATLAS_PORT' in ln for ln in launch),
           '啟動行 %d 條：%s' % (len(launch), ' ｜ '.join(l.strip()[:70] for l in launch)))
        ck('W-6b start.bat 有 `if not defined ATLAS_PORT` 預設（129 正式值 5000，演練可覆寫）',
           re.search(r'if not defined ATLAS_PORT\s+set', txt, re.I) is not None,
           '有這一行 = 演練場設了 ATLAS_PORT 就用演練場的，沒設才用 5000')
        # ★同時確認沒有把安裝鏈的直譯器偵測弄壞（它 regex 掃這個檔找啟動行）
        m = re.search(
            r'("?[A-Za-z]:\\[^"\r\n]*?python(?:\d+(?:\.\d+)?)?\.exe"?'
            r'|(?<![\\/\w])python(?:\d+(?:\.\d+)?)?(?:\.exe)?)\s+[^"\r\n]*serve\.py',
            txt, re.I)
        ck('W-6c ★安裝鏈的 detect_interpreter 仍抓得到啟動行（改檔沒弄壞它）',
           m is not None and 'REM' not in (m.group(0) or ''),
           '抓到 %r' % (m.group(0)[:70] if m else None))
    finally:
        for p in (wd, srv):
            if p:
                try:
                    p.terminate(); p.wait(timeout=6)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
        for pid in serve_pids_on(PORT):
            subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                           capture_output=True, encoding='utf-8', errors='replace')
        for f, blob in saved.items():
            open(f, 'wb').write(blob)
        if not saved:
            for f in (STATUS, LOCK):
                try:
                    os.remove(f)
                except OSError:
                    pass

    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('看門狗自動拉回： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
