# -*- coding: utf-8 -*-
"""往來 014 第二項 驗收 A-1~A-6 + 紅向(建測試帳號.bat)。

★跑在沙盒:station.db 的線上一致複本 + 另一個埠(備份 / 共享備份指暫存夾);5140 本體不動。
★bat 是【真的】在一個新主控台視窗裡跑:本支用 WriteConsoleInputW 把按鍵打進那個視窗、ReadConsoleOutputCharacterW 讀畫面
  —— A-3「不回顯」看的是畫面上真的有什麼字,不是看程式碼。
★密碼每次執行當場隨機產生,只在記憶體裡;結果檔、畫面輸出一律不印密碼(往來 014 第三節第 3 條)。
紅向:bat + py 複本改成「把輸入的密碼也寫進 mk.log」→ A-2 必須翻紅;複本與 log 驗完即刪(那個檔含密碼)。
用法:python tools/acc_014_mk_account.py --out <結果.json>
"""
import argparse
import ast
import ctypes
import hashlib
import http.cookiejar
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from ctypes import wintypes
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATION = r'D:\smartpn-station'
STATION_DB = os.path.join(STATION, 'station.db')
BAT = os.path.join(STATION, '建測試帳號.bat')
PYF = os.path.join(STATION, 'mk_test_account.py')
DC = r'D:\smartpn-datacenter\DC'
SCAN_ROOTS = [STATION, DC, HERE]
PY = sys.executable
PORT = 5874
RESULTS = []


def rec(fid, ok, got, phase='正向'):
    RESULTS.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, got), flush=True)
    return ok


def new_pw():
    while True:
        p = secrets.token_urlsafe(12)
        if p[0].isalnum():
            return p


# ---------- 主控台:打字與讀畫面 ----------

k32 = ctypes.WinDLL('kernel32', use_last_error=True)


class KEY_EVENT_RECORD(ctypes.Structure):
    _fields_ = [('bKeyDown', wintypes.BOOL), ('wRepeatCount', wintypes.WORD), ('wVirtualKeyCode', wintypes.WORD),
                ('wVirtualScanCode', wintypes.WORD), ('UnicodeChar', wintypes.WCHAR), ('dwControlKeyState', wintypes.DWORD)]


class _EV(ctypes.Union):
    _fields_ = [('KeyEvent', KEY_EVENT_RECORD), ('pad', ctypes.c_byte * 16)]


class INPUT_RECORD(ctypes.Structure):
    _fields_ = [('EventType', wintypes.WORD), ('Event', _EV)]


class COORD(ctypes.Structure):
    _fields_ = [('X', wintypes.SHORT), ('Y', wintypes.SHORT)]


class SMALL_RECT(ctypes.Structure):
    _fields_ = [('Left', wintypes.SHORT), ('Top', wintypes.SHORT), ('Right', wintypes.SHORT), ('Bottom', wintypes.SHORT)]


class CSBI(ctypes.Structure):
    _fields_ = [('dwSize', COORD), ('dwCursorPosition', COORD), ('wAttributes', wintypes.WORD),
                ('srWindow', SMALL_RECT), ('dwMaximumWindowSize', COORD)]


def _open(name):
    h = k32.CreateFileW(name, 0xC0000000, 3, None, 3, 0, None)
    if h in (-1, 0xFFFFFFFF, ctypes.c_void_p(-1).value):
        raise OSError('開不了 %s(%d)' % (name, ctypes.get_last_error()))
    return h


k32.CreateFileW.restype = wintypes.HANDLE


class Console:
    """在新主控台視窗跑一支 bat,把自己掛到那個主控台上打字、讀畫面。"""

    def __init__(self, bat, env):
        self.p = subprocess.Popen(['cmd.exe', '/c', bat], env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
        k32.FreeConsole()
        for _ in range(100):
            if k32.AttachConsole(self.p.pid):
                break
            time.sleep(0.1)
        else:
            raise OSError('掛不上主控台(%d)' % ctypes.get_last_error())
        self.cin, self.cout = _open('CONIN$'), _open('CONOUT$')

    def screen(self):
        info = CSBI()
        k32.GetConsoleScreenBufferInfo(self.cout, ctypes.byref(info))
        n = info.dwSize.X * (info.dwCursorPosition.Y + 1)
        buf = ctypes.create_unicode_buffer(n + 1)
        got = wintypes.DWORD()
        k32.ReadConsoleOutputCharacterW(self.cout, buf, n, COORD(0, 0), ctypes.byref(got))
        return buf.value[:got.value]

    def wait(self, *needles, timeout=60):
        t = time.time()
        while time.time() - t < timeout:
            s = self.screen()
            for nd in needles:
                if nd in s:
                    return nd, s
            if self.p.poll() is not None:
                break
            time.sleep(0.2)
        return None, self.screen()

    def type(self, text):
        recs = []
        for ch in text:
            vk = 0x0D if ch == '\r' else 0
            for down in (1, 0):
                r = INPUT_RECORD()
                r.EventType = 1
                r.Event.KeyEvent = KEY_EVENT_RECORD(down, 1, vk, 0, ch, 0)
                recs.append(r)
        arr = (INPUT_RECORD * len(recs))(*recs)
        n = wintypes.DWORD()
        k32.WriteConsoleInputW(self.cin, arr, len(recs), ctypes.byref(n))
        time.sleep(0.3)

    def close(self):
        try:
            self.type('\r')            # 結束 pause
            self.p.wait(timeout=20)
        except Exception:
            self.p.kill()
        k32.CloseHandle(self.cin)
        k32.CloseHandle(self.cout)
        k32.FreeConsole()
        return self.p.returncode


def run_bat(bat, env, name, pw):
    """跑一次 bat:打帳號;要密碼就打兩次。回傳 (結果, 整個畫面文字)。"""
    c = Console(bat, env)
    try:
        hit, s = c.wait('帳號(')
        if not hit:
            return 'no-prompt', s
        c.type(name + '\r')
        hit, s = c.wait('密碼(至少', '已存在,未改動', '[X]')
        if hit == '密碼(至少':
            c.type(pw + '\r')
            hit, s = c.wait('再輸入一次密碼')
            c.type(pw + '\r')
            hit, s = c.wait('[OK]', '[X]')
        _, s = c.wait('Press any key', '請按任意鍵', timeout=5)
        return hit, s
    finally:
        c.close()


# ---------- 沙盒站 ----------

class Srv:
    def __init__(self, tmp):
        self.base = 'http://127.0.0.1:%d' % PORT
        self.db = os.path.join(tmp, 'sbx.db')
        src, dst = sqlite3.connect(STATION_DB), sqlite3.connect(self.db)
        src.backup(dst)
        dst.close()
        src.close()
        env = dict(os.environ, ATLAS_DB=self.db, ATLAS_PORT=str(PORT), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
                   ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk'), ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'))
        for d in ('bk', 'share'):
            os.makedirs(os.path.join(tmp, d), exist_ok=True)
        env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
        self.log = open(os.path.join(tmp, 'srv.log'), 'w', encoding='utf-8', errors='replace')
        self.p = subprocess.Popen([PY, '-u', 'serve.py'], cwd=os.path.join(HERE, 'flask_backend'), env=env,
                                  stdout=self.log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(120):
            if self.p.poll() is not None:
                raise SystemExit('沙盒站起不來,log %s' % self.log.name)
            try:
                urllib.request.urlopen(self.base + '/api/health', timeout=2).read()
                return
            except Exception:
                time.sleep(0.5)
        raise SystemExit('沙盒站 60 秒沒起來')

    def stop(self):
        self.p.kill()
        self.p.wait(timeout=30)
        self.log.close()


def login(srv, name, pw):
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    req = urllib.request.Request(srv.base + '/api/login', json.dumps({'username': name, 'password': pw}).encode(),
                                 {'Content-Type': 'application/json'})
    try:
        r = op.open(req, timeout=20)
        st, j = r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        st, j = e.code, json.loads(e.read() or b'{}')
    return st, j, op


def row(db, name):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    r = c.execute('SELECT * FROM sys_users WHERE username=?', (name,)).fetchone()
    other = c.execute("SELECT password_hash FROM sys_users WHERE username<>? AND password_hash LIKE 'pbkdf2$%' ORDER BY id LIMIT 1", (name,)).fetchone()
    c.close()
    return (dict(r) if r else None), (other[0] if other else None)


def screen_check(srv, name, pw):
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport={'width': 1600, 'height': 1000}).new_page()
        pg.goto(srv.base + '/login')
        pg.fill('#username', name)
        pg.fill('#password', pw)
        pg.keyboard.press('Enter')
        pg.wait_for_url(lambda u: '/login' not in u, timeout=20000)
        pg.goto(srv.base + '/ie-list')
        pg.wait_for_function("()=>{const b=document.getElementById('btn-summary-import');return b && b.style.display!=='none';}", timeout=20000)
        out['ie_list_url'] = pg.url
        out['ie_import_nodes'] = pg.locator('#btn-summary-import').count()
        out['ie_import_visible'] = pg.locator('#btn-summary-import').is_visible()
        pg.goto(srv.base + '/lc')
        pg.wait_for_function("()=>{const b=document.getElementById('btn-lc-import');return b && b.style.display!=='none';}", timeout=20000)
        out['lc_import_nodes'] = pg.locator('#btn-lc-import').count()
        b.close()
    return out


# ---------- A-2 掃描 ----------

def scan(needles, roots):
    """全檔逐位元組找 needles(utf-8 與 utf-16le 兩種)。回 {needle 序號: [命中檔]}, 檔數, 位元組, 讀不到的檔。"""
    from concurrent.futures import ThreadPoolExecutor
    pats = [(i, enc, n.encode(enc)) for i, n in enumerate(needles) for enc in ('utf-8', 'utf-16-le')]
    ov = max(len(p) for _, _, p in pats)

    def one(fp):
        found, size = set(), 0
        try:
            with open(fp, 'rb') as fh:
                tail = b''
                while True:
                    ch = fh.read(8 << 20)
                    if not ch:
                        break
                    blk = tail + ch
                    for i, _, p in pats:
                        if p in blk:
                            found.add(i)
                    tail = blk[-ov:]
                    size += len(ch)
        except OSError:
            return fp, None, 0
        return fp, found, size

    paths = [os.path.join(d, f) for root in roots for d, _, fs in os.walk(root) for f in fs]
    print('A-2 掃描:%d 檔' % len(paths), flush=True)
    hits = {i: [] for i in range(len(needles))}
    files = size = 0
    unread = []
    with ThreadPoolExecutor(16) as ex:
        for k, (fp, found, sz) in enumerate(ex.map(one, paths, chunksize=64), 1):
            if found is None:
                unread.append(fp)
                continue
            files += 1
            size += sz
            for i in found:
                hits[i].append(fp)
            if k % 10000 == 0:
                print('  已掃 %d / %d 檔' % (k, len(paths)), flush=True)
    return hits, files, size, unread


def static_check(pyf, bat, pw):
    """bat / py 內容:沒有那串密碼、密碼只從 getpass 來(沒有預設值)、py 沒有任何寫檔(open / logging)。"""
    src, bsrc = open(pyf, encoding='utf-8').read(), open(bat, encoding='utf-8', errors='replace').read()
    tree = ast.parse(src)
    pw_src, writes = [], []
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ('pw', 'pw2') for t in n.targets):
            v = n.value
            ok = (isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == 'getpass' and len(v.args) == 1 and not v.keywords)
            pw_src.append(ok)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'open':
            writes.append('open() 第 %d 行' % n.lineno)
        if isinstance(n, (ast.Import, ast.ImportFrom)) and any((a.name or '').startswith('logging') for a in n.names):
            writes.append('import logging 第 %d 行' % n.lineno)
    return {'pw_in_files': (pw in src) or (pw in bsrc), 'pw_only_from_getpass': bool(pw_src) and all(pw_src) and len(pw_src) == 2,
            'file_writes': writes, 'bat_has_set_password': any(k in bsrc.lower() for k in ('password=', 'pw=', 'pass='))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    tmp = os.path.join(r'D:\smartpn-station\沙盒', '014_建帳號沙盒_%s' % ts)
    os.makedirs(tmp)
    name, pw = 'acc014_%s' % secrets.token_hex(3), new_pw()
    red_name, red_pw = 'red014_%s' % secrets.token_hex(3), new_pw()
    print('沙盒:%s;帳號 %s(密碼當場隨機產生,不印)' % (tmp, name), flush=True)
    srv = Srv(tmp)
    env = dict(os.environ, MKUSER_SANDBOX_DB=srv.db)
    env.pop('ATLAS_DB', None)
    red_dir = os.path.join(STATION, '_014_red_%s' % ts)
    try:
        # A-1 / A-3:真的跑 bat
        hit, s = run_bat(BAT, env, name, pw)
        rec('bat 跑完', hit == '[OK]', '畫面結果「%s」' % hit)
        rec('前提:畫面讀得到(帳號名有回顯在畫面上)', name in s, '帳號名在畫面上:%s;畫面 %d 字' % (name in s, len(s)))
        rec('前提:bat 寫的是沙盒庫', ('資料庫:%s' % srv.db) in s, '畫面「資料庫:…」指沙盒:%s' % (('資料庫:%s' % srv.db) in s))
        rec('A-3 不回顯', pw not in s and '*' * len(pw) not in s, '密碼在畫面上:%s;同長度星號:%s' % (pw in s, '*' * len(pw) in s))
        st, j, op = login(srv, name, pw)
        rec('A-1 登得進去(API)', st == 200 and j.get('ok') and (j.get('user') or {}).get('role') == 'admin' and not j.get('must_change_password'),
            'HTTP %s ok=%s role=%s 要改密碼=%s' % (st, j.get('ok'), (j.get('user') or {}).get('role'), j.get('must_change_password')))
        r = op.open(srv.base + '/ie-list', timeout=20)
        page = r.read().decode('utf-8', 'replace')
        rec('A-1 進得了 IE 總表', r.status == 200 and '/login' not in r.url and 'btn-summary-import' in page, 'HTTP %s 最後網址 %s' % (r.status, r.url.replace(srv.base, '')))
        st2, j2, _ = login(srv, name, pw + 'x')
        rec('對照:錯密碼登不進', st2 != 200 or not j2.get('ok'), 'HTTP %s ok=%s' % (st2, j2.get('ok')))
        sc = screen_check(srv, name, pw)
        rec('A-1 畫面登入 → IE 總表', sc['ie_list_url'].endswith('/ie-list'), '畫面登入後到 %s' % sc['ie_list_url'].replace(srv.base, ''))
        rec('A-6 角色對(IE 總表 匯入入口節點數 = 1)', sc['ie_import_nodes'] == 1 and sc['ie_import_visible'], '節點 %d、看得到 %s' % (sc['ie_import_nodes'], sc['ie_import_visible']))
        rec('A-6 角色對(LC 成本表 匯入入口節點數 = 1)', sc['lc_import_nodes'] == 1, '節點 %d' % sc['lc_import_nodes'])
        # A-5
        u, other = row(srv.db, name)
        hp, op_ = u['password_hash'].split('$'), (other or '').split('$')
        want = hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(hp[2]), int(hp[1])).hex() if len(hp) == 4 else None
        rec('A-5 庫裡存雜湊', pw not in u['password_hash'] and len(hp) == 4 and hp[0] == 'pbkdf2' and want == hp[3],
            '不是明文:%s;格式 pbkdf2$次數$鹽$雜湊:%s;重算吻合:%s' % (pw not in u['password_hash'], len(hp) == 4, want == hp[3] if want else False))
        rec('A-5 格式與既有使用者列相同', len(op_) == 4 and op_[0] == hp[0] and op_[1] == hp[1] and len(op_[2]) == len(hp[2]) and len(op_[3]) == len(hp[3]),
            '既有列 次數 %s / 鹽 %d / 雜湊 %d;新列 次數 %s / 鹽 %d / 雜湊 %d' % (op_[1] if len(op_) == 4 else '?', len(op_[2]) if len(op_) == 4 else 0,
                                                                  len(op_[3]) if len(op_) == 4 else 0, hp[1], len(hp[2]), len(hp[3])))
        rec('角色 / 啟用', u['role'] == 'admin' and u['active'] == 1 and u['locked'] == 0, 'role=%s active=%s locked=%s' % (u['role'], u['active'], u['locked']))
        # A-4
        before = u['password_hash']
        hit, s = run_bat(BAT, env, name, new_pw())
        u2, _ = row(srv.db, name)
        rec('A-4 不覆寫(畫面)', hit == '已存在,未改動' and '密碼(至少' not in s, '畫面結果「%s」;有沒有問密碼:%s' % (hit, '密碼(至少' in s))
        rec('A-4 不覆寫(庫)', u2['password_hash'] == before, '雜湊前後相同:%s' % (u2['password_hash'] == before))
        st, j, _ = login(srv, name, pw)
        rec('A-4 原密碼仍可登入', st == 200 and j.get('ok'), 'HTTP %s ok=%s' % (st, j.get('ok')))
        # 靜態:bat / py 內容
        stc = static_check(PYF, BAT, pw)
        rec('A-2 bat / py 內容沒有密碼', not stc['pw_in_files'] and stc['pw_only_from_getpass'] and not stc['file_writes'] and not stc['bat_has_set_password'],
            '那串密碼在 bat/py:%s;密碼只從 getpass 來:%s;寫檔 %s;bat 有設密碼變數:%s' % (stc['pw_in_files'], stc['pw_only_from_getpass'], stc['file_writes'] or '無', stc['bat_has_set_password']))
        # 紅向:複本改成把密碼寫進 mk.log
        os.makedirs(red_dir)
        src = open(PYF, encoding='utf-8').read()
        anchor = "    pw2 = getpass.getpass('再輸入一次密碼: ')\n"
        assert src.count(anchor) == 1
        red_src = src.replace(anchor, anchor + "    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mk.log'), 'a', encoding='utf-8').write(pw + '\\n')\n")
        open(os.path.join(red_dir, 'mk_test_account.py'), 'w', encoding='utf-8').write(red_src)
        shutil.copyfile(BAT, os.path.join(red_dir, '建測試帳號.bat'))
        hit, s = run_bat(os.path.join(red_dir, '建測試帳號.bat'), env, red_name, red_pw)
        rec('紅向前提:改壞的 bat 跑完、log 真的寫了', hit == '[OK]' and os.path.isfile(os.path.join(red_dir, 'mk.log')), '畫面「%s」;mk.log 在:%s' % (hit, os.path.isfile(os.path.join(red_dir, 'mk.log'))), '紅向')
        srv.stop()
        srv = None
        t0 = time.time()
        hits, nf, nb, unread = scan([pw, red_pw], SCAN_ROOTS)
        rel = lambda L: [os.path.relpath(x, red_dir) if x.startswith(red_dir) else x for x in L]  # noqa: E731
        rec('A-2 密碼沒落檔(全掃 D:\\smartpn-station、DC、repo 工作樹)', not hits[0], '%d 命中;掃 %d 檔 %.2f GB、%.0f 秒;讀不到 %d 檔' % (len(hits[0]), nf, nb / 1e9, time.time() - t0, len(unread)))
        rec('A-2 讀不到的檔不在這次會寫的地方', not [x for x in unread if x.startswith(tmp) or x.startswith(red_dir)], '讀不到:%s' % (unread[:5] or '無'))
        rec('紅向 A-2 翻紅(改成寫 log)', len(hits[1]) >= 1 and all(x.startswith(red_dir) for x in hits[1]), '改壞那次的密碼 %d 命中,全在紅向複本夾:%s(%s)' % (len(hits[1]), all(x.startswith(red_dir) for x in hits[1]), rel(hits[1])), '紅向')
        red_stc = static_check(os.path.join(red_dir, 'mk_test_account.py'), os.path.join(red_dir, '建測試帳號.bat'), red_pw)
        rec('紅向 靜態檢查也翻紅', bool(red_stc['file_writes']), '寫檔 %s' % red_stc['file_writes'], '紅向')
    finally:
        if srv:
            srv.stop()
        if os.path.isdir(red_dir):
            shutil.rmtree(red_dir)            # 含密碼的 log,驗完即刪
    rec('紅向複本與 log 已刪', not os.path.exists(red_dir), '%s 還在:%s' % (os.path.basename(red_dir), os.path.exists(red_dir)), '紅向')
    out = {'when': ts, 'sandbox': tmp, 'port': PORT, 'account': name, 'bat': BAT, 'py': PYF,
           'pass': sum(r['ok'] for r in RESULTS), 'total': len(RESULTS), 'results': RESULTS}
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('%d / %d 過' % (out['pass'], out['total']))
    return 0 if out['pass'] == out['total'] else 1


if __name__ == '__main__':
    sys.exit(main())
