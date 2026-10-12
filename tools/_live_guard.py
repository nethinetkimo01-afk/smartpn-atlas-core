# -*- coding: utf-8 -*-
"""_live_guard.py —— 回歸測試不得跑在活的 5140 上(工單 20261012_上線前修正與129安裝 第二項;5140 不留測試資料)。

  resolve_base(base)   測試腳本的標準入口:
        沒給 base(None / '')   → 自動複製 5140 的庫到暫存、在臨時埠起一支隔離的服務,回它的網址(程式結束自動關、刪)
        給的 base 是活的 5140   → 拒跑(exit 3),寫明原因與改法
        其他(別的埠/別的機器)  → 原樣回傳
  guard(base, writes)  只做檢查不改目標:目標是活的 5140 且 writes=True → 拒跑。
        writes=False(純瀏覽的真機驗收,交付三關)也不是預設允許:必須明確設環境變數 LIVE_READONLY_ACCEPTANCE=1,而且仍會留一筆登入日誌(登入本身會寫 activity_log)。
  「活的 5140」= 任何主機的 5140 埠,或庫路徑 = D:\\smartpn-station\\station.db。
  不靠人記得:被擋住時 exit 3,不會繼續往下跑。"""
import atexit
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

LIVE_PORT = 5140
LIVE_DB = r'D:\smartpn-station\station.db'
HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
_CLEAN = []


def is_live(base=None, db=None):
    if base:
        m = re.match(r'^\s*https?://[^/:]+(?::(\d+))?', str(base))
        port = int(m.group(1)) if (m and m.group(1)) else 80
        if port == LIVE_PORT:
            return True
    if db and os.path.normcase(os.path.abspath(db)) == os.path.normcase(LIVE_DB):
        return True
    return False


def _refuse(what, writes):
    print('★拒跑(exit 3):目標是活的 5140(%s)。%s' % (what, '這支測試會寫入(含登入留日誌、補帳號、存檔)' if writes else ''))
    print('  規則:回歸測試一律在資料庫複本或臨時埠上跑;5140 不留測試資料(工單 20261012_上線前修正與129安裝 第二項)。')
    print('  改法:不要給 --base(自動起隔離複本),或用 tools\\rehearsal.py / 臨時埠。')
    sys.exit(3)


def guard(base=None, db=None, writes=True):
    if not is_live(base, db):
        return
    if writes or os.environ.get('LIVE_READONLY_ACCEPTANCE') != '1':
        _refuse(base or db, writes)
    print('[注意] 活的 5140 唯讀真機驗收(LIVE_READONLY_ACCEPTANCE=1):只瀏覽,不輸入、不存檔;登入仍會留一筆日誌。')


def _free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def seed_test_accounts(db):
    """複本裡補測試用帳號(只在複本;5140 本身不放任何測試帳號):admin/manager/editor/viewer,密碼 sim2026;editor 被指派全部 header。"""
    seed = chr(10).join([
        'import database as d',
        'for u, n, r in (("admin", "管理員", "admin"), ("manager", "王經理", "manager"), ("editor", "陳員工", "data_entry"), ("viewer", "檢視", "read_only")):',
        '    d.create_user(u, n, r, "sim2026")',
        'c = d.get_conn()',
        'uid = c.execute("select id from sys_users where username=?", ("editor",)).fetchone()[0]',
        'for (h,) in c.execute("select id from ob_header").fetchall():',
        '    c.execute("insert or ignore into ie_assignments(header_id,user_id) values(?,?)", (h, uid))',
        'c.commit()',
    ])
    subprocess.run([sys.executable, '-c', seed], cwd=BACKEND, env=dict(os.environ, ATLAS_DB=db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8'), check=True, capture_output=True)


def isolated_site(src_db=LIVE_DB):
    """複製 src_db(唯讀 backup)→ 臨時埠起服務 → 回網址;結束自動關服務、刪暫存。"""
    tmp = tempfile.mkdtemp(prefix='iso_site_')
    db = os.path.join(tmp, 'x.db')
    s = sqlite3.connect('file:' + src_db.replace('\\', '/') + '?mode=ro', uri=True)
    t = sqlite3.connect(db)
    s.backup(t)
    t.commit()
    t.close()
    s.close()
    seed_test_accounts(db)
    os.environ['ATLAS_ISOLATED_DB'] = db          # 給需要直接讀庫的腳本(例如挑要驗的 Model)用:讀的是複本,不是 5140
    port = _free_port()
    env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = 'http://127.0.0.1:%d' % port

    def clean():
        try:
            p.terminate()
            p.wait(timeout=10)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)
    atexit.register(clean)
    for _ in range(80):
        try:
            urllib.request.urlopen(base + '/api/health', timeout=2)
            break
        except Exception:
            time.sleep(0.5)
    print('[隔離] 測試跑在 5140 庫的複本 + 臨時埠 %d(%s);結束自動關閉並刪除。' % (port, base))
    return base


def resolve_base(base=None):
    if not base:
        return isolated_site()
    guard(base, writes=True)
    return base
