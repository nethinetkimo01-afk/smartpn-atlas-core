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
PW = 'sim2026'
TIMEOUT = 20          # ★Jim:任何外部呼叫一律設逾時,最多 20 秒

SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
for u, n, r in (('s7adm','S7管理','admin'), ('s7mgr','S7經理','manager'),
                ('s7ed','S7編輯','data_entry'), ('s7ed2','S7編輯二','data_entry'),
                ('s7view','S7檢視','viewer')):
    try: db.create_user(u, n, r, %(pw)r)
    except Exception: pass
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


def seed():
    os.makedirs(HOME, exist_ok=True)
    src = SEED % {'fb': FB, 'db': DB, 'pw': PW}
    p = subprocess.run([sys.executable, '-c', src], cwd=FB, capture_output=True,
                       timeout=180, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    out = (p.stdout or b'').decode('utf-8', 'replace') + (p.stderr or b'').decode('utf-8', 'replace')
    if 'SEED_OK' not in out:
        raise SystemExit('★種帳號失敗:%s' % out[-600:])
    return out.strip().splitlines()[-1:]


def start():
    if _busy():
        ok, msg = health()
        if ok:
            print('已經在跑了:%s(%s)' % (BASE, msg))
            return 0
        raise SystemExit('★埠 %d 有人在聽,★但 /api/health 不通:%s' % (PORT, msg))
    seed()
    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT),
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
    pid = _pid()
    if pid:
        try:
            subprocess.run(['taskkill', '/PID', str(pid), '/F', '/T'],
                           capture_output=True, timeout=20)
        except Exception as e:
            print('★taskkill 沒有正常結束(%s)—— ★不當成致命,繼續往下等埠放掉' % e)
    for _ in range(20):
        if not _busy():
            break
        time.sleep(0.5)
    try:
        os.remove(PIDF)
    except Exception:
        pass
    print('停了(pid=%s,埠 %d 還有人在聽:%s)' % (pid, PORT, _busy()))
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
    ★帳號一模一樣(s7adm / s7mgr / s7ed / s7ed2 / s7view,同一組密碼)。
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
