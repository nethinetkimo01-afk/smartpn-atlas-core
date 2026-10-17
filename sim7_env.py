# -*- coding: utf-8 -*-
r"""SIM 七幕 · S1 環境 + 共用工具（ORDERS_20260814_1800）。

紀律（工單 S1）：
  ★隔離 server（port 5140，禁 5000）、隔離庫、headed 瀏覽器
  ★四個帳號：admin / manager / editor / viewer
  ★**禁止種資料進庫** —— 種子只建這四個帳號，鞋型/Model/ART/工序全部走真畫面
  ★禁 fill() 一次塞、禁 evaluate() 改 DOM、禁直接設 value、禁呼叫 POST /api/… 代替點擊
    （evaluate() 只用來**讀**；直打 API 只在劇本明寫要驗閘的地方用）
"""
import http.cookiejar
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
# ★★C-684(Jim 2026-08-19 13:4x N-2):★量測用的臨時站改從 **5141** 起。
#   ★5140 讓給【常駐測試站】(`station.py`)—— ★那是 Jim 手上那個網址,★要一直開著。
#   ★兩邊共用一個埠的話:`start_server()` 遇到埠被佔是 fail-loud ⇒ ★每一次量測都會被常駐站擋死。
PORT = int(os.environ.get('SIM7_PORT', '5141'))
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'sim7_%d.db' % PORT)
PW = 'sim2026'
# ★DC = 會同步回 Google Drive 的資訊中心（folder id 1ojm-Y4eDJ78zZ8SXBykB2183Z5H3yNcm）。
#   寫在 DC 之外 = 中樞讀不到 = 對下一棒不存在（ORDERS_20260814_1900）。
# ★E2(2026-10-17 統籌紅線):測試不得寫進資料中心 ⇒ 預設改落暫存區;要寫回資料中心的人自己設 SIM7_DC(原值見下行註解)。
# DC = r'D:\smartpn-datacenter\DC'
DC = os.environ.get('SIM7_DC') or os.path.join(tempfile.gettempdir(), 'sim7_dc')
ORD = os.path.join(DC, '3_過程', '劇本證據')
# ★2026-08-15(ORDERS_20260815_0900 S4):截圖與逐列檔一律帶【當輪日期】。
#   上一輪寫死 shots_20260814 / SIM7_rows.json —— 這一輪只要跑一次
#   就會把 08-14 的證據【就地覆蓋】,而且是靜默的。
#   實得:本輪 S0-2 只跑 `--acts 1` 當基準驗證,SIM7_rows.json 就從 50,093 B
#   被壓成 5,835 B(只剩第一幕 16 列),靠 `git checkout` 才救回來。
#   ∴ 判準改成不變式:輸出檔名帶日期,舊輪的證據在檔名層就不可能被蓋掉。
RUN_DATE = os.environ.get('SIM7_DATE', '20260815')
SHOT = os.path.join(ORD, 'shots_%s' % RUN_DATE)

# ★★C-1065(2026-09-15):`45-2` 步② + `8-4-7b` ④ —— 種子不再建舊那四個帳號,一律用角色名;
#   s7ed2 不改名(`8-4-7b` ②)。依據 Jim 2026-09-05 逐字「账号名称直接用 editor，manager，admin」(`C-926`)。
USERS = {'admin': 'admin', 'manager': 'manager', 'editor': 'editor', 'viewer': 'viewer',
         # ★C-658:★第二個 editor(★裁定 2 的【換人】那一半才量得到)
         'editor2': 's7ed2'}

# ── 只建帳號的種子（★不建任何 Model / ART / 工序）────────────────────────────
SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
db.create_user('admin',   'S7管理', 'admin',      %(pw)r)
db.create_user('manager', 'S7經理', 'manager',    %(pw)r)
db.create_user('editor',  'S7編輯', 'data_entry', %(pw)r)
# ★★C-658:★第二個 editor —— ★裁定 2「反審核後可指派給【任何】editor」的
#   ★【★換人】那一半,★只有一個 editor 帳號的話★量不到(★指派回同一個人
#   ★與「可以指派給任何人」★是兩件事,★而它們在庫裡長得一樣)。
#   ★★種子【只准建帳號】—— 這一行正是那條規則允許的東西;
#   ★鞋型／Model／ART／工序★仍然全部走真畫面。
db.create_user('s7ed2',  'S7編輯乙', 'data_entry', %(pw)r)
db.create_user('viewer',  'S7唯讀', 'read_only',  %(pw)r)
c = sqlite3.connect(%(db)r)
n_model = c.execute("SELECT COUNT(*) FROM model").fetchone()[0]
try:
    n_row = c.execute("SELECT COUNT(*) FROM model_ie_process").fetchone()[0]
except Exception:
    n_row = -1
n_user = c.execute("SELECT COUNT(*) FROM sys_users").fetchone()[0]
c.close()
print('SEEDOK models=%%d rows=%%d users=%%d' %% (n_model, n_row, n_user))
''' % {'fb': FB, 'db': DB, 'pw': PW}


def seed():
    """砍掉舊庫重建；★回傳 (models, rows, users) 讓「庫是空的」成為可比對的數字。"""
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(DB + s)
        except OSError:
            pass
    r = subprocess.run([sys.executable, '-c', SEED], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=600)
    out = (r.stdout or '') + (r.stderr or '')
    line = [l for l in out.splitlines() if l.startswith('SEEDOK')]
    if not line:
        return None, out
    kv = dict(p.split('=') for p in line[0].split()[1:])
    return kv, out


def wait_health(t=90):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(BASE + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def _port_busy(port=None):
    """★埠上有沒有人在聽（★不問它是誰，只問綁不綁得上）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.settimeout(1.0)
        return s.connect_ex(('127.0.0.1', int(port or PORT))) == 0
    finally:
        s.close()


def start_server():
    # ★★C-662（2026-08-19）：★開跑前先問埠——★D6「量測工具自己壞掉」的第一名。
    #   ★★實得（★這一輪花了四跑才釘到）：埠 5140 上有一支 **05:26:28** 啟動的殘留 server，
    #   ★而 `flask_backend/database.py` 是 **06:23** 才改的 ⇒ ★★每一輪都再 spawn 一支新的，
    #     ★而 `wait_health()` 只問「/api/health 回不回 200」—— ★那支舊的會回，
    #     ⇒ ★★測的是【改動前的後端】，★而畫面看起來完全正常（★這正是 D6 要治的形狀）。
    #   ★★★它比「跑不起來」危險：★它會給你一份【綿的】或【紅的】報告，
    #     ★而那份報告量的不是你剛改的那份碼。
    #   ★修法：★開跑前埠已被佔 ⇒ ★★fail-loud（★不静默沿用）；
    #     ★啟完再確認 child 還活著（★綁不上的話 child 會馬上死）。
    if _port_busy():
        raise SystemExit(
            '★★埠 %d 已經有人在聽 ⇒ ★不啟新 server（靜默沿用舊的 = 量錯東西）。'
            '★先殺掉它：Get-NetTCPConnection -LocalPort %d -State Listen '
            '| %% { Stop-Process -Id $_.OwningProcess -Force }' % (PORT, PORT))
    # ★ATLAS_ALLOW_FAULT_INJECT=1：第七幕 7-5「存檔中途斷線」要用的故障注入開關。
    #   app.py L2929-2931 逐字：`fault_at` 只在測試模式下才讀，正式現場不設此變數。
    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT),
               SKIP_SCHEMA_GUARD='1', ATLAS_ALLOW_FAULT_INJECT='1',
               PYTHONIOENCODING='utf-8')
    log = open(os.path.join(tempfile.gettempdir(), 'sim7_server_%d.log' % PORT), 'w')
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                         stdout=log, stderr=subprocess.STDOUT)
    # ★★C-662：★確認【我剛啟的這一支】真的活著 —— ★綁不上埠的話它會馬上死，
    #   ★而 `wait_health()` 會被【別人的 server】答走 ⇒ ★結果看起來是綿的。
    for _ in range(20):
        if p.poll() is not None:
            raise SystemExit(
                '★★剛啟的 server 馬上就死了（rc=%s）⇒ ★不得繼續（繼續等於在量別人的 server）。'
                '★log：%s' % (p.returncode,
                                    os.path.join(tempfile.gettempdir(),
                                                 'sim7_server_%d.log' % PORT)))
        if _port_busy():
            break
        time.sleep(0.5)
    return p


def stop_server(p):
    try:
        p.terminate()
        p.wait(timeout=10)
    except Exception:
        try:
            p.kill()
        except Exception:
            pass


# ── 真畫面操作（全部真點真打）────────────────────────────────────────────────
def login(pg, role):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.locator('#username').click()
    pg.keyboard.press('Control+A')
    pg.keyboard.type(USERS[role], delay=10)
    pg.locator('#password').click()
    pg.keyboard.press('Control+A')
    pg.keyboard.type(PW, delay=10)
    pg.locator('#btnLogin').click()
    pg.wait_for_timeout(900)


def shot(pg, name):
    os.makedirs(SHOT, exist_ok=True)
    p = os.path.join(SHOT, name + '.png')
    try:
        pg.screenshot(path=p, full_page=False)
    except Exception:
        pass
    return os.path.basename(p)


def api_as(user, method, path, body=None):
    """直打 API（只用在劇本明寫要驗閘／樂觀鎖的地方）。回 (status, json)。"""
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(
        BASE + '/api/login',
        data=json.dumps({'username': USERS.get(user, user), 'password': PW}).encode(),
        headers={'Content-Type': 'application/json'}))
    kw = {'method': method, 'headers': {'Content-Type': 'application/json'}}
    # ★★C-115（2026-08-16，第八幕第二趟實得）：白名單原本是 ('POST','PUT','DELETE')，
    #   ★**漏了 PATCH**。後果不是「PATCH 測不準」，是**PATCH 永遠測不到**：
    #     沒帶 body → 後端 `request.get_json(force=True)` 在空 body 上拋 → Flask 回 **400**。
    #   ⇒ 第八幕 8-3／8-5／8-7／8-8 四步全紅，而且 `blame` 欄寫著「系統錯」。
    #   ★逐層查證後：資料層 `model_update_ie_group()` 直接呼叫★回 `{'ok': True, …}`
    #     ⇒ 系統是好的，★壞的是這一行白名單。
    #   ★這是本輪第四次「量測工具自己壞掉」（09_失敗紀錄 第 29／31 次同族）。
    #   ★改成【有 body 就送】，不再維護方法白名單 —— 白名單是列舉，
    #     而列舉一定會漏下一個方法（8-6：修法從列舉改不變式）。
    if method not in ('GET', 'HEAD'):
        kw['data'] = json.dumps(body or {}).encode()
    try:
        with op.open(urllib.request.Request(BASE + path, **kw)) as r:
            return r.status, json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode('utf-8') or '{}')
        except Exception:
            return e.code, {}


def qexec(sql, args=()):
    """★只給【拆鷹架】用：把紅向/闖入測試留下的痕跡清掉，不用來造資料。
    造資料一律走真畫面（禁種資料進庫）。"""
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        c.execute(sql, args)
        c.commit()
        return c.total_changes
    finally:
        c.close()


def qdb(sql, args=()):
    """只讀查隔離庫（判準要落在 DB 真的動了，不是畫面說動了）。"""
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        return c.execute(sql, args).fetchall()
    finally:
        c.close()


# ── 落檔 ────────────────────────────────────────────────────────────────────
class Rec(object):
    """五欄一列：步 / 過不過 / 實得 / 分類 / 證據。"""

    def __init__(self):
        self.rows = []

    def add(self, act, step, verdict, actual='', blame='', evidence=''):
        self.rows.append(dict(act=act, step=step, verdict=verdict, actual=actual,
                              blame=blame, evidence=evidence))
        print('  [%s] %-8s %s' % (verdict, step, str(actual)[:150]))
        if blame:
            print('             分類：%s' % blame)
        return verdict

    def dump(self, path):
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.rows, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    print('=' * 92)
    kv, log = seed()
    if kv is None:
        print('★S1 失敗：種不了帳號\n' + log[-2000:])
        sys.exit(2)
    print('種子：只建四個帳號 → %s' % kv)
    srv = start_server()
    try:
        ok = wait_health()
        print('server %s  %s  隔離庫 %s' % (BASE, '起來了' if ok else '★起不來', DB))
        if not ok:
            sys.exit(2)
        for r in USERS:
            st, js = api_as(r, 'GET', '/api/health')
            print('  %-8s 登入後 /api/health → %s' % (r, st))
        input('（按 Enter 收工）') if '--hold' in sys.argv else None
    finally:
        stop_server(srv)
