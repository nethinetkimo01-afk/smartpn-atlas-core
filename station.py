# -*- coding: utf-8 -*-
r"""常駐測試站(Jim 2026-08-19 13:4x `_INBOX` N-2)。

Jim 逐字:「2,★開固定的,★寫完就更新過來」
  ★開一個固定的服務,★一直開著 —— 不要跑完測試就關
  ★網址與帳密固定不變;★每次改完程式 → 立刻更新到那個常駐站
  ★掛掉 → 自己重起,並在 _OUTBOX 記一行

★埠 5140 = ★Jim 手上那個網址(看板 / _OUTBOX / 可驗清單 都印著它)⇒ ★常駐站佔它。
★量測腳本(`sim7_env`)★改用 5141 起(★它的 `start_server()` 遇到埠被佔是 fail-loud,
  ★兩邊共用一個埠的話,★常駐站會把每一次量測擋死)。
★庫放 repo 之外(`D:\smartpn-station\station.db`)—— ★重起不洗掉,★也不會被 git 看到。

用法:
  python station.py start | stop | restart | status
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

# ★★C-684:★看門狗是用 `pythonw` 起的(★Jim:不得開新 console)⇒ ★那時 `sys.stdout` 是 None,
#   ★直接 `.reconfigure()` 會在 import 當下就炸掉,★而且★沒有畫面看得到它炸了。
#   ★實得:第一版就是這樣死的 —— ★看門狗起來 2 秒後就不見了,★站掛了也沒人重起。
if getattr(sys.stdout, 'reconfigure', None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PORT = int(os.environ.get('STATION_PORT', '5140'))
BASE = 'http://127.0.0.1:%d' % PORT
HOME = r'D:\smartpn-station'
DB = os.path.join(HOME, 'station.db')
PIDF = os.path.join(HOME, 'station.pid')
LOG = os.path.join(HOME, 'station.log')
TIMEOUT = 20          # ★Jim:任何外部呼叫一律設逾時,最多 20 秒
# 往來 022 第一項第 32 筆(中樞裁定 2026-10-20):5140 的備份不得送進真共享 `IE系統備份`(會污染正式備份區、
#   並在那裡跑 30 天輪替刪舊檔)⇒ 起站一律把共享備份目的地指到本機 share_test;目的地是 UNC 就不起站。
BACKUP_SHARE = os.path.join(HOME, 'share_test')


def backup_share():
    """5140 的共享備份目的地;是 UNC(\\\\主機\\…)⇒ 擋下不起站。"""
    d = BACKUP_SHARE
    if not d or d.replace('/', '\\').startswith('\\\\'):
        raise SystemExit('★5140 的備份目的地不得是 UNC 路徑(往來 022 第 32 筆):%r' % d)
    return d

# C-1481(中樞裁 2026-10-15):seed 只建結構、套 migration,★不得補任何帳號。
#   原本每次 start 都補回 admin/manager/editor/s7ed2/viewer(密碼寫死),會推翻 10-14 刪帳號裁定(C-1468)。
#   紅向:test_station_seed_no_accounts.py(把補帳號放回去必須翻紅)。
SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
print('SEED_OK')
'''


def _busy():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.settimeout(1.0)
        return s.connect_ex(('127.0.0.1', PORT)) == 0
    finally:
        s.close()


def health():
    """★回 (通不通, 說明) —— ★只問 /api/health,★逾時 %d 秒。""" % TIMEOUT
    try:
        with urllib.request.urlopen(BASE + '/api/health', timeout=TIMEOUT) as r:
            return r.status == 200, '%d %s' % (r.status, r.read(200).decode('utf-8', 'replace'))
    except Exception as e:
        return False, '%s: %s' % (type(e).__name__, str(e)[:120])


def _pid():
    try:
        return int(open(PIDF).read().strip())
    except Exception:
        return None


def _listen_pid():
    """★誰在聽 PORT —— ★問作業系統,★不問 pid 檔(C-896)。

    ★為什麼要這一支:pid 檔是【我們自己記的】,★它會不見(★見 `stop()` 的註解);
      ★而【誰在聽那個埠】是★作業系統的事實,★不會因為我們把檔刪了就變。
    ★★這一支是 `stop()` 找不到 pid 時的退路,★也是 `start()` 把 pid 檔補回來的來源。
    """
    try:
        p = subprocess.run(['netstat', '-ano'], capture_output=True, timeout=TIMEOUT,
                           creationflags=0x08000000)   # CREATE_NO_WINDOW:pythonw 起的子行程不得閃黑窗
        out = (p.stdout or b'').decode('utf-8', 'replace')
    except Exception:
        return None
    for ln in out.splitlines():
        # ★要比【本地位址那一欄】結尾是 :PORT,★而且★只認 LISTENING ——
        #   ★不加 LISTENING 會撈到 TIME_WAIT／ESTABLISHED 那些【對方】的 pid。
        parts = ln.split()
        if len(parts) >= 5 and 'LISTENING' in ln and parts[1].endswith(':%d' % PORT):
            try:
                return int(parts[-1])
            except ValueError:
                continue
    return None


def seed():
    os.makedirs(HOME, exist_ok=True)
    src = SEED % {'fb': FB, 'db': DB}
    p = subprocess.run([sys.executable, '-c', src], cwd=FB, capture_output=True,
                       timeout=180, env=dict(os.environ, PYTHONIOENCODING='utf-8'),
                       creationflags=0x08000000)   # CREATE_NO_WINDOW
    out = (p.stdout or b'').decode('utf-8', 'replace') + (p.stderr or b'').decode('utf-8', 'replace')
    if 'SEED_OK' not in out:
        raise SystemExit('★建結構 / 套 migration 失敗:%s' % out[-600:])
    return out.strip().splitlines()[-1:]


def start():
    try:                                  # 更新失敗時可能留著備援頁佔著埠:先讓出來,才起得了真站
        sys.path.insert(0, FB)
        import update_common as _uc
        _uc.standby_stop(PORT)
    except Exception as e:
        print('備援頁檢查略過(%s)' % e)
    if _busy():
        ok, msg = health()
        if ok:
            # ★★C-896:★這一條路★原本不寫 pid 檔 ⇒ ★pid 檔一旦不見就★永遠補不回來,
            #   ★而看門狗【碼比站新】那條靠 `getmtime(PIDF)`,★檔不在就 OSError → return
            #   ⇒ ★★重起那條路★安靜地死掉(★實得:pid 檔不存在而站跑著,watch.log
            #     「停了(pid=None,埠 5140 還有人在聽:True)」重複十餘次,★長期沒人發現)。
            #   ★∴ ★在這裡★把它補回來 —— ★來源是【誰在聽那個埠】這個作業系統事實。
            lp = _listen_pid()
            if lp and _pid() != lp:
                try:
                    open(PIDF, 'w').write(str(lp))
                    print('★pid 檔補回來了:%s ← 真的在聽 %d 的是 pid %d' % (PIDF, PORT, lp))
                except OSError as e:
                    print('★pid 檔補不回來(%s)—— ★據實印,★不當成起站失敗' % e)
            print('已經在跑了:%s(%s)' % (BASE, msg))
            return 0
        raise SystemExit('★埠 %d 有人在聽,★但 /api/health 不通:%s' % (PORT, msg))
    share = backup_share()
    os.makedirs(share, exist_ok=True)
    seed()
    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT), ATLAS_BACKUP_SHARE=share,
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)   # ★故障注入是測試用的,常駐站不開
    log = open(LOG, 'a', encoding='utf-8', errors='replace')
    log.write('\n==== start %s ====\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
    log.flush()
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                         stdout=log, stderr=subprocess.STDOUT,
                         creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
    open(PIDF, 'w').write(str(p.pid))
    for _ in range(60):
        if p.poll() is not None:
            raise SystemExit('★剛啟的常駐站馬上就死了(rc=%s),★log:%s' % (p.returncode, LOG))
        ok, msg = health()
        if ok:
            print('起來了:%s pid=%d %s' % (BASE, p.pid, msg))
            return 0
        time.sleep(1)
    raise SystemExit('★起了 60 秒還不通,★log:%s' % LOG)


def stop():
    # ★★C-687(2026-08-19):★taskkill ★會卡住 —— ★15:46 那次卡滿 60 秒丟 TimeoutExpired,
    #   ★看門狗當場中斷,★之後站掛了就★沒有人再把它起來(★Jim 16:0x 親查 5140 沒有輸出)。
    #   ★∴ ★這裡不得讓例外飛出去:★逾時縮短、★接住、★接不住還有下面那段等埠放掉。
    # ★★C-896:★找 pid 的順序 —— ★pid 檔 → ★找不到就問【誰在聽那個埠】。
    #   ★只看 pid 檔的話,★檔一不見就★連殺都殺不動(★而那正是本節那條鏈的第二步)。
    pid = _pid() or _listen_pid()
    rc = None
    if pid:
        try:
            r = subprocess.run(['taskkill', '/PID', str(pid), '/F'],   # ★不加 /T(2026-10-09 事故:/T 連更新行程一起殺);站沒有需要一起殺的子行程
                               capture_output=True, timeout=20,
                               creationflags=0x08000000)   # CREATE_NO_WINDOW
            rc = r.returncode
        except Exception as e:
            print('★taskkill 沒有正常結束(%s)—— ★不當成致命,繼續往下等埠放掉' % e)
    for _ in range(20):
        if not _busy():
            break
        time.sleep(0.5)

    # ★★C-896:★判【停了沒有】★一律以【埠有沒有真的放掉】為準 ——
    #   ★不是以【taskkill 有沒有被呼叫】為準(★原本連它的離開碼都沒人看)。
    #   ★實得:`taskkill` 對【另一個 S4U 工作階段】起的行程會回★存取被拒(rc=1),
    #     ★而舊碼把它吞掉、★照樣刪 pid 檔、★照樣印【停了】★照樣 return 0
    #     ⇒ ★★行程還活著而把手被丟掉 ⇒ ★之後誰都重起不了它,★而且★不報錯。
    if _busy():
        print('★★沒停成功:埠 %d 還有人在聽(pid=%s,taskkill 離開碼=%s)。'
              '★pid 檔★保留不刪 —— ★刪了就再也找不到它。' % (PORT, pid, rc))
        return 1

    try:
        os.remove(PIDF)
    except Exception:
        pass
    print('停了(pid=%s,埠 %d 還有人在聽:False)' % (pid, PORT))
    return 0


def status():
    ok, msg = health()
    print(json.dumps({'網址': BASE, 'pid': _pid(), '埠有人在聽': _busy(),
                      '通不通': ok, '說明': msg, '庫': DB},
                     ensure_ascii=False))
    return 0 if ok else 1


def data():
    """★把【最近一次量測跑出來的庫】搬進常駐站,★然後重起。

    ★為什麼是搬,不是另外種一份:★sim7 那條紀律是「★禁止種資料進庫 —— 種子只建帳號,
      鞋型/Model/ART/工序★全部走真畫面」⇒ ★那份庫裡的每一列★都是真畫面點出來的。
      ★另外寫一支「塞示範資料」的腳本 = ★憑空生一份沒人點過的資料給 Jim 看。
    ★帳號一模一樣(admin / manager / editor / s7ed2 / viewer,同一組密碼;
      ★C-945 依規格 8-4-7 改成角色名,★s7ed2 那一位不改 —— 見 8-4-7b ②)。
    """
    import glob
    import shutil
    cands = sorted(glob.glob(os.path.join(tempfile.gettempdir(), 'sim7_*.db')),
                   key=os.path.getmtime, reverse=True)
    if not cands:
        raise SystemExit(r'★找不到任何量測庫(%TEMP%\sim7_*.db)')
    src = cands[0]
    stop()
    shutil.copyfile(src, DB)
    print('搬進來了:%s → %s(%d bytes,%s)'
          % (src, DB, os.path.getsize(DB),
             time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(src)))))
    return start()


if __name__ == '__main__':
    cmd = (sys.argv[1] if len(sys.argv) > 1 else 'status').lower()
    if cmd == 'start':
        sys.exit(start())
    if cmd == 'stop':
        sys.exit(stop())
    if cmd == 'data':
        sys.exit(data())
    if cmd == 'restart':
        stop()
        sys.exit(start())
    sys.exit(status())
