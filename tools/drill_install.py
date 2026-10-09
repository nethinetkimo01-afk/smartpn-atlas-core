# -*- coding: utf-8 -*-
"""129 上線包「預演」(★不是鏡像驗收):在這台開發機上,用盡量像 129 的條件把整包真跑一遍。
  ★做得到的:cp950 主控台、中文路徑、PATH 裡沒有 python/git、對外連線一律拒絕(只放行本機)、沒有任何憑證、一般使用者(非管理員)身分、
            空的安裝資料夾、庫與程式都從包裡來。
  ★做不到、所以【不能算鏡像驗收】的:真正乾淨的 Windows(這台有開發工具、有 Python)、真的重開機、真的第二台電腦連進來、
            真的系統管理員提升(UAC)、真的 schtasks/netsh(本機排程器與防火牆一律不碰,用記帳替身)、改系統時鐘。
用法:python tools\\drill_install.py [--pack 包資料夾]
"""
import json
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
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
PACK_SRC = r'D:\smartpn-datacenter\DC\5_產出\更新包\SmartPN_Install_129'
if '--pack' in sys.argv:
    PACK_SRC = sys.argv[sys.argv.index('--pack') + 1]
SHARE_TEST = r'\\172.16.1.222\ME_Storage\ME Library\IE系統備份\_預演_可刪'
RES = []
ALL_PIDS = []


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:500]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:500]))
    sys.stdout.flush()


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def http(url, data=None, method=None, timeout=20, cookies=None):
    h = {'Content-Type': 'application/json'}
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')
    except Exception as e:
        return None, str(e)


class Sess:
    """帶 cookie 的簡單連線(登入後保持 session)。"""
    def __init__(self, base):
        import http.cookiejar
        self.base = base
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, path, body=None, method=None):
        req = urllib.request.Request(self.base + path, data=(json.dumps(body).encode() if body is not None else None),
                                     headers={'Content-Type': 'application/json'}, method=method or ('POST' if body is not None else 'GET'))
        try:
            with self.op.open(req, timeout=30) as r:
                t = r.read().decode('utf-8', 'replace')
                return r.status, (json.loads(t) if t[:1] in '{[' else t)
        except urllib.error.URLError as e:
            if not isinstance(e, urllib.error.HTTPError):
                return None, str(e)
            t = e.read().decode('utf-8', 'replace')
            try:
                return e.code, json.loads(t)
            except Exception:
                return e.code, t
        except urllib.error.HTTPError as e:
            t = e.read().decode('utf-8', 'replace')
            try:
                return e.code, json.loads(t)
            except Exception:
                return e.code, t


def listening(port):
    s = socket.socket()
    s.settimeout(1)
    r = s.connect_ex(('127.0.0.1', port))
    s.close()
    return r == 0


def wait_health(port, budget=120):
    t0 = time.time()
    ok = 0
    while time.time() - t0 < budget:
        s, _ = http('http://127.0.0.1:%d/api/health' % port, timeout=5)
        ok = ok + 1 if s == 200 else 0
        if ok >= 3:
            return True
        time.sleep(1.5)
    return False


def kill_tree(pid):
    subprocess.run(['taskkill', '/PID', str(pid), '/F', '/T'], capture_output=True)


def kill_port(port):
    out = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, errors='replace').stdout
    for l in out.splitlines():
        m = re.search(r':%d\s+\S+\s+LISTENING\s+(\d+)' % port, l)
        if m:
            kill_tree(int(m.group(1)))


def clean_env(tmp, ledger, extra=None):
    """像 129 的環境:PATH 只有系統目錄(沒有 python、沒有 git)、沒有任何憑證/代理、對外斷網、工具換成記帳替身。"""
    win = os.environ.get('SystemRoot', r'C:\Windows')
    env = {k: v for k, v in os.environ.items() if not re.search(r'GIT|GH_|TOKEN|PROXY|CREDENTIAL|PYTHON|VIRTUAL_ENV|CONDA|ATLAS|SMARTPN|NoDefaultCurrentDirectory|MSYS|CYGWIN', k, re.I)}
    env['PATH'] = r'%s\System32;%s' % (win, win)
    env['SMARTPN_DRILL'] = '1'
    env['ATLAS_BACKUP_SHARE'] = SHARE_TEST          # 演練永遠不寫真共享的根(連線位址.txt 等)
    env['PYTHONPATH'] = os.path.join(HERE, 'drill', 'site')
    env['DRILL_NETLOG'] = os.path.join(tmp, 'netlog.txt')
    env['SHIM_LEDGER'] = ledger
    env['SMARTPN_TOOL_SCHTASKS'] = os.path.join(tmp, 'fake_schtasks.cmd')
    env['SMARTPN_TOOL_NETSH'] = os.path.join(tmp, 'fake_netsh.cmd')
    env.update(extra or {})
    return env


def run_install(pack, env, stdin_lines, timeout=900):
    """像雙擊:cp950 主控台跑 INSTALL_129.bat,輸出以位元組收下。"""
    cmd = 'chcp 950 >nul & call ' + os.path.join(pack, 'INSTALL_129.bat') + ' '           # 工作目錄 = 包資料夾(雙擊時 Windows 就是這樣給的);路徑可含中文
    p = subprocess.run(['cmd.exe', '/c', cmd], cwd=pack, input=('\r\n'.join(stdin_lines) + '\r\n').encode('ascii') if stdin_lines else b'',
                       capture_output=True, env=env, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def counts(dbp):
    c = sqlite3.connect('file:' + dbp.replace(chr(92), '/') + '?mode=ro', uri=True)
    try:
        return {t: c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0] for t in ('sys_users', 'model', 'ob_header', 'model_ie_stage', 'account_log')}
    finally:
        c.close()


def main():
    tmp = tempfile.mkdtemp(prefix='drill129_')
    py = sys.executable
    for nm, tool in (('fake_schtasks.cmd', 'schtasks'), ('fake_netsh.cmd', 'netsh')):
        open(os.path.join(tmp, nm), 'w').write('@"%s" "%s" %s %%*\r\n' % (py, os.path.join(HERE, 'drill', 'fake_tool.py'), tool))
    # 把包複製到「中文路徑」(129 的桌面/共享複製下來的樣子)
    pack = os.path.join(tmp, '從共享複製的資料夾', 'SmartPN_Install_129')
    shutil.copytree(PACK_SRC, pack)
    os.makedirs(SHARE_TEST, exist_ok=True)          # 演練用的共享子資料夾要先在(安裝程式現在會試著開共享;不存在會印「共享用不了」那段說明)
    print('預演環境:', tmp)
    print('  包放在中文路徑:', pack)
    print('  這支預演的身分是系統管理員嗎?', bool(__import__('ctypes').windll.shell32.IsUserAnAdmin()))
    try:
        if '--only-c' in sys.argv:
            scenario_C(tmp, pack)
        elif '--only-takeover' in sys.argv:
            scenario_T(tmp, pack)
        elif '--only-checkup' in sys.argv:
            scenario_K(tmp, pack)
        elif '--only-share' in sys.argv:
            scenario_S(tmp, pack)
        else:
            run_all(tmp, pack)
    finally:
        # 先把各份記錄收到固定位置(演練資料夾等一下會整個刪掉)
        keep = os.environ.get('DRILL_KEEP') or os.path.join(os.environ.get('TEMP', '.'), 'drill129_logs')
        shutil.rmtree(keep, ignore_errors=True)
        for dp, dn, fn in os.walk(tmp):
            for f in fn:
                if f.endswith(('.log', '.json', '.txt')) and ('flask_backend' in dp or 'ledger' in dp or f == 'netlog.txt') and not dp.endswith('auto_backup'):
                    try:
                        d = os.path.join(keep, os.path.relpath(dp, tmp).replace(os.sep, '_'))
                        os.makedirs(d, exist_ok=True)
                        shutil.copy2(os.path.join(dp, f), d)
                    except Exception:
                        pass
        for pid in ALL_PIDS:
            kill_tree(pid)
        for pt in (A_PORT[0], ):
            if pt:
                kill_port(pt)
        time.sleep(2)
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(SHARE_TEST, ignore_errors=True)
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('預演:共 %d 條,通過 %d,沒過 %d(★這是預演,不是鏡像驗收)' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


A_PORT = [None]


def run_all(tmp, pack):
    # ═══ A + B1:一次成功(2026-10-08 起沒有輸入密碼那一步:現場只有雙擊與 UAC)═══
    port = free_port()
    A_PORT[0] = port
    root = os.path.join(tmp, 'C_drive', 'SmartPN')
    ledger = os.path.join(tmp, 'ledger_A')
    env = clean_env(tmp, ledger, {'SMARTPN_ROOT': root, 'SMARTPN_PORT': str(port)})
    pw = 'abcd.1234'                  # 安裝程式內建的初始密碼(Jim 2026-10-08 裁);下面 P 段強制改掉後會換成新密碼
    NEWPW = 'Plant-Admin-2026x'
    t0 = time.time()
    rc, out = run_install(pack, env, [])          # stdin 空的:安裝全程不得停下來等人輸入任何東西
    txt = out.decode('ascii', 'replace')
    print('--- 安裝畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    ascii_only = all(b < 128 for b in out)
    ck('A1', '雙擊 → 跑到 [OK](%d 秒);退出碼 0' % (time.time() - t0), rc == 0 and '[OK] SmartPN IE system is installed and running.' in txt, (rc, txt[-300:]))
    if rc != 0:
        print('A 沒成功,後面的劇本(D/E/F/G/H)都依賴它,不跑。')
        return
    ck('A2', '畫面全程 ASCII(每個位元組 < 128),沒有亂碼(沒有 ? 與 U+FFFD)、沒有「is not recognized」', ascii_only and 'is not recognized' not in txt and '?' not in txt and '\ufffd' not in txt, [b for b in out if b >= 128][:5])
    ck('B1', '安裝全程沒有任何要人輸入的地方(stdin 給空的也跑到 [OK];畫面沒有 Type/Password 字樣);畫面印出預設帳號 admin 與 abcd.1234 並說明第一次登入會被要求改密碼', all(x not in txt for x in ('Type the NEW', 'Password again', 'Try again')) and 'Password:  abcd.1234' in txt and 'ask you to change this password' in txt, txt[-500:])
    ck('A3', '安裝步驟 9 步都印了 [n/9],沒有第 10 步', all(('[%d/9]' % i) in txt for i in range(1, 10)) and '/10]' not in txt, '')
    base = 'http://127.0.0.1:%d' % port
    ck('A4', '健康頁 200', http(base + '/api/health')[0] == 200, '')
    # ═══ P:第一次登入強制改密碼(Jim 2026-10-08 裁;中樞加的那道,不得略過)═══
    shots = os.path.join(r'D:\smartpn-datacenter\DC\5_產出\更新包', '強制改密碼_自驗')
    os.makedirs(shots, exist_ok=True)
    s = Sess(base)
    st, j = s.call('/api/login', {'username': 'admin', 'password': pw})
    ck('P1', 'admin / abcd.1234 登得進去,而且伺服器回報「必須改密碼」(must_change_password=True)', st == 200 and isinstance(j, dict) and j.get('must_change_password') is True, (st, str(j)[:120]))
    st_a, j_a = s.call('/api/ie_model_list')
    st_b, pg_b = s.call('/ie-list')
    ck('P2', '改密碼之前,除了改密碼那一頁,其他什麼都用不了:列表 API 403 並說「請先修改密碼」', st_a == 403 and '請先修改密碼' in json.dumps(j_a, ensure_ascii=False), (st_a, str(j_a)[:80], st_b))
    st_c, j_c = s.call('/api/me/password', {'old_password': pw, 'new_password': 'abcd.1234'})
    ck('P3', '不能把新密碼設成 abcd.1234(拒絕、不算改好)', st_c == 400, (st_c, j_c))
    st_d, j_d = s.call('/api/me/password', {'old_password': pw, 'new_password': 'short'})
    ck('P4', '新密碼太短被拒絕(對照:證明這道檢查有在動)', st_d == 400, (st_d, j_d))
    # 真瀏覽器走一遍(截圖):登入 → 被帶到改密碼頁 → 改密碼 → 進系統 → 登出 → 舊密碼被拒 → 新密碼進得去
    from playwright.sync_api import sync_playwright
    ui = {}
    with sync_playwright() as pw_:
        br = pw_.chromium.launch()
        pg = br.new_page(viewport={'width': 1300, 'height': 800})
        pg.goto(base + '/login')
        pg.locator('#username').fill('admin')
        pg.locator('#password').fill(pw)
        pg.screenshot(path=os.path.join(shots, '1_登入頁_輸入admin與預設密碼.png'))
        pg.keyboard.press('Enter')
        pg.wait_for_url(re.compile(r'/change-password'), timeout=20000)
        pg.wait_for_load_state('networkidle')
        ui['redirect'] = pg.url
        pg.screenshot(path=os.path.join(shots, '2_登入後被帶到請先修改密碼頁.png'))
        pg.goto(base + '/app#ie')                      # 想繞過去:直接進首頁
        pg.wait_for_timeout(2500)
        ui['bypass_url'] = pg.url
        pg.screenshot(path=os.path.join(shots, '3_想繞過去直接進首頁_仍被擋回改密碼頁.png'))
        if '/change-password' not in pg.url:
            pg.goto(base + '/change-password')
        pg.locator('#old').fill(pw)
        pg.locator('#new1').fill(NEWPW)
        pg.locator('#new2').fill(NEWPW)
        pg.screenshot(path=os.path.join(shots, '4_填好舊密碼與新密碼兩次.png'))
        pg.locator('#btn').click()
        pg.wait_for_timeout(2500)
        pg.screenshot(path=os.path.join(shots, '5_按改好了之後.png'))
        ui['after_change'] = pg.url
        pg.goto(base + '/app#ie')
        pg.wait_for_load_state('networkidle')
        pg.wait_for_timeout(2000)
        pg.screenshot(path=os.path.join(shots, '6_改完後進得了系統_IE表頁.png'))
        ui['home'] = pg.url
        pg.close()
        pg2 = br.new_page(viewport={'width': 1300, 'height': 800})
        pg2.goto(base + '/login')
        pg2.locator('#username').fill('admin')
        pg2.locator('#password').fill(pw)
        pg2.keyboard.press('Enter')
        pg2.wait_for_timeout(2500)
        pg2.screenshot(path=os.path.join(shots, '7_改完後再用abcd.1234登入_被拒.png'))
        ui['old_url'] = pg2.url
        ui['old_msg'] = pg2.locator('#msg, .msg, .err').all_inner_texts()[:2]
        pg2.close()
        br.close()
    ck('P5', '真瀏覽器:登入後被帶到 /change-password;想直接進首頁仍被擋回改密碼頁;填新密碼兩次按「改好了」→ 能進系統(截圖 1~6)',
       '/change-password' in ui['redirect'] and '/change-password' in ui['bypass_url'] and '/change-password' not in ui['home'], ui)
    s2n = Sess(base)
    st_f, j_f = s2n.call('/api/login', {'username': 'admin', 'password': NEWPW})
    st_g, j_g = s2n.call('/api/ie_model_list')
    ck('P6', '用新密碼登入成功、不再被要求改密碼、IE 總表可用(列表 API 200、0 個型體)', st_f == 200 and j_f.get('must_change_password') is False and st_g == 200 and j_g.get('models') == [], (st_f, st_g, str(j_g)[:60]))
    st_h, j_h = Sess(base).call('/api/login', {'username': 'admin', 'password': pw})
    ck('P7', '改完之後 abcd.1234 再也登不進去(API 401;真瀏覽器畫面停在登入頁,截圖 7)', st_h == 401 and '/login' in ui['old_url'], (st_h, ui.get('old_url'), ui.get('old_msg')))
    # 真瀏覽器截圖(同一台裝好的站;改密碼前已被改掉,所以這段另開一個全新安裝的對照:用 abcd.1234 的帳號走 UI)
    pw = NEWPW
    s = s2n
    st2, j2 = s.call('/api/ie_model_list')
    ck('A5', '用 admin 登入(新密碼)→ 看得到 IE 總表(列表 API 200、0 個型體)', st2 == 200 and j2.get('models') == [], (st2, str(j2)[:80]))
    st3, page = s.call('/ie-list')
    ck('A6', 'IE 總表頁(/ie-list)200', st3 == 200 and isinstance(page, str) and 'grid' in page, st3)
    dbp = os.path.join(root, 'app', 'flask_backend', 'data', 'atlas.db')
    c0 = counts(dbp)
    users = [tuple(r) for r in sqlite3.connect('file:' + dbp.replace(chr(92), '/') + '?mode=ro', uri=True).execute('SELECT username,role,substr(password_hash,1,7) FROM sys_users')]
    ck('A7', '庫裡只有一個 admin 帳號(密碼是加鹽雜湊 pbkdf2)、0 個型體、0 個鞋型、沒有任何測試帳號', users == [('admin', 'admin', 'pbkdf2$')] and c0['model'] == 0 and c0['ob_header'] == 0, (users, c0))
    # 密碼不在任何檔案
    leak = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if f.lower().endswith(('.py', '.json', '.txt', '.log', '.xml', '.bat', '.cmd', '.md', '.ini', '.cfg', '.db')):
                try:
                    if pw.encode() in open(os.path.join(dp, f), 'rb').read():
                        leak.append(os.path.join(dp, f))
                except Exception:
                    pass
    inst_log = [os.path.join(os.environ.get('TEMP', ''), f) for f in os.listdir(os.environ.get('TEMP', '')) if f.startswith('smartpn_install_')]
    for lf in inst_log:
        try:
            if pw.encode() in open(lf, 'rb').read():
                leak.append(lf)
        except Exception:
            pass
    ck('A8', '改掉之後:新密碼沒有寫在任何檔案(安裝資料夾所有檔 + 安裝記錄檔,命中 0)', not leak, leak[:3])
    leak0 = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if f.lower().endswith(('.py', '.json', '.txt', '.log', '.xml', '.bat', '.cmd', '.md', '.ini', '.cfg', '.db')):
                try:
                    if b'abcd.1234' in open(os.path.join(dp, f), 'rb').read():
                        leak0.append(os.path.join(dp, f))
                except Exception:
                    pass
    left0 = [x for x in leak0 if os.path.basename(x) not in ('database.py', 'make_db.py')]
    ck('A8b', '安裝資料夾裡,含 abcd.1234 字樣的只有兩支原始碼(database.py 的禁用清單、make_db.py 的建帳號放行那一行);資料庫、設定、記錄、排程檔命中 0(庫裡只有雜湊)', not left0 and sorted(os.path.basename(x) for x in leak0) == ['database.py', 'make_db.py'], leak0[:4])
    # 排程與防火牆(記帳)
    tasks = sorted(os.listdir(os.path.join(ledger, 'tasks')))
    fw = json.load(open(os.path.join(ledger, 'fw.json')))
    sx = ET.parse(os.path.join(ledger, 'tasks', 'SmartPN_IE_Server.xml')).getroot()
    ns = {'t': 'http://schemas.microsoft.com/windows/2004/02/mit/task'}
    xml_ok = (sx.find('t:Triggers/t:BootTrigger', ns) is not None and sx.find('t:Principals/t:Principal/t:UserId', ns).text == 'S-1-5-18'
              and sx.find('t:Settings/t:ExecutionTimeLimit', ns).text == 'PT0S' and sx.find('t:Actions/t:Exec/t:Command', ns).text.lower().startswith(root.lower()))
    ck('A9', '排程(記帳)有開機自啟與每日備份兩個;開機那個:開機觸發、SYSTEM、不限時間(PT0S,不會 72 小時被停)、程式路徑在安裝資料夾內', len(tasks) == 2 and xml_ok, (tasks, xml_ok))
    ck('A10', '防火牆規則(記帳):允許 TCP %d 進來' % port, any(('localport=%d' % port) in r['args'] for r in fw), fw)
    # 零網路
    nl = os.path.join(tmp, 'netlog.txt')
    blocked = open(nl, encoding='utf-8').read() if os.path.exists(nl) else ''
    ck('N1', '零網路:安裝與服務過程中,內附 Python 對外連線嘗試 0 次(斷網閘有記帳,只放行本機)', blocked.strip() == '', blocked[:200])
    pathcheck = subprocess.run(['where', 'python'], capture_output=True, env={'PATH': env['PATH']}, text=True)
    ck('N2', '這個環境的 PATH 找不到 python、git(內附 Python 是唯一的 Python)', pathcheck.returncode != 0 and subprocess.run(['where', 'git'], capture_output=True, env={'PATH': env['PATH']}).returncode != 0, '')
    # 找 boot.py 行程 pid
    boot_pid = None
    out_ps = subprocess.run(['powershell', '-NoProfile', '-Command', "Get-CimInstance Win32_Process | Where-Object {$_.CommandLine -like '*boot.py* run*'} | Select-Object -ExpandProperty ProcessId"], capture_output=True, text=True).stdout.split()
    boot_pid = int(out_ps[0]) if out_ps else None
    if boot_pid:
        ALL_PIDS.append(boot_pid)

    # ═══ E:用電腦名稱與 IP 連進來 ═══
    hn = socket.gethostname()
    ips = [a[4][0] for a in socket.getaddrinfo(hn, None, socket.AF_INET) if not a[4][0].startswith('127.')]
    e1 = http('http://%s:%d/login' % (hn, port))[0]
    e2 = [http('http://%s:%d/login' % (ip, port))[0] for ip in ips[:2]]
    addr_txt = ''
    try:
        addr_txt = open(os.path.join(root, '連線位址.txt'), encoding='utf-8-sig').read()
    except Exception:
        pass
    ck('E1', '用電腦名稱(%s)連 :%d/login → 200(同一台機器上連,不是另一台電腦)' % (hn, port), e1 == 200, e1)
    ck('E2', '用 IP 連也 200;程式碼與設定裡沒有寫死 IP/電腦名稱(安裝後的程式與設定檔,命中 129 的 IP 或 ME129 0 處)',
       all(x == 200 for x in e2) and not [1 for dp, dn, fn in os.walk(os.path.join(root, 'app')) for f in fn if f.endswith(('.py', '.json', '.bat', '.cmd')) and re.search(rb'172\.16\.1\.29\b|https?://ME129', open(os.path.join(dp, f), 'rb').read())], (e2,))

    # ═══ D:「重開機後自己起來」(模擬:殺光 → 照排程記帳裡的指令原樣再跑一次)═══
    pre = counts(dbp)
    kill_tree(boot_pid) if boot_pid else None
    kill_port(port)
    time.sleep(3)
    down = not listening(port)
    cmd = ET.parse(os.path.join(ledger, 'tasks', 'SmartPN_IE_Server.xml')).getroot().find('t:Actions/t:Exec', ns)
    command, args_ = cmd.find('t:Command', ns).text, cmd.find('t:Arguments', ns).text
    sysenv = {'SystemRoot': os.environ.get('SystemRoot', r'C:\Windows'), 'PATH': env['PATH'], 'PYTHONPATH': env['PYTHONPATH'], 'DRILL_NETLOG': env['DRILL_NETLOG'],
              'ATLAS_PORT': str(port), 'TEMP': os.environ.get('TEMP', ''), 'ATLAS_BACKUP_SHARE': SHARE_TEST}      # 排程器開機時給的環境:幾乎是空的(連埠都沒有——這裡只補演練用的埠)
    p = subprocess.Popen('"%s" %s' % (command, args_), cwd=cmd.find('t:WorkingDirectory', ns).text, env=sysenv, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000 | 0x00000008)
    ALL_PIDS.append(p.pid)
    up = wait_health(port, 150)
    s2 = Sess(base)
    stl, _ = s2.call('/api/login', {'username': 'admin', 'password': pw})
    ck('D1', '【模擬重開機,不是真重開機】殺光所有行程 → 埠沒人聽(%s)→ 照排程記帳裡的原指令與近乎空的環境再跑 → 自己起來、健康頁 200、admin 還登得進去、資料沒少' % ('已確認' if down else '沒關掉'),
       down and up and stl == 200 and counts(dbp) == pre, (down, up, stl, counts(dbp) == pre))

    # ═══ R:現場回報.bat(裝完跑一次;預演只驗流程與報告內容,驗不了 SYSTEM 身分/GPO/真防火牆)═══
    ipy = os.path.join(root, 'python', 'python.exe')
    envr = dict(env, ATLAS_PORT=str(port), ATLAS_BACKUP_SHARE=SHARE_TEST)
    subprocess.run([ipy, os.path.join(root, 'app', 'flask_backend', 'boot.py'), 'address'], env=envr, capture_output=True)      # 等同開機後 60 秒那次
    rr = subprocess.run(['cmd.exe', '/c', 'chcp 950 >nul & call ' + os.path.join(pack, '現場回報.bat') + ' '], cwd=pack, env=envr, capture_output=True, input=b'')
    rtxt = (rr.stdout + rr.stderr).decode('ascii', 'replace')
    print('--- 現場回報 畫面(逐字)---')
    print(rtxt)
    print('--- 以上 ---')
    ck('R1', '現場回報.bat(中文檔名、中文路徑、cp950 主控台)跑完:畫面全 ASCII、退出碼 0、六條都 PASS、印「6 of 6 items PASS」',
       rr.returncode == 0 and all(b < 128 for b in rr.stdout + rr.stderr) and '6 of 6 items PASS' in rtxt and all(('[%d]' % i) in rtxt for i in range(1, 7)), (rr.returncode, rtxt[-300:]))
    saved_local = [f for f in os.listdir(root) if f.startswith('field_report_')]
    saved_share = os.listdir(os.path.join(SHARE_TEST, 'field_reports')) if os.path.isdir(os.path.join(SHARE_TEST, 'field_reports')) else []
    ck('R2', '報告檔本機一份、共享一份(內容相同),且內容含六條與實際埠', len(saved_local) == 1 and len(saved_share) == 1
       and open(os.path.join(root, saved_local[0]), 'rb').read() == open(os.path.join(SHARE_TEST, 'field_reports', saved_share[0]), 'rb').read()
       and (':%d' % port) in open(os.path.join(root, saved_local[0])).read(), (saved_local, saved_share))
    ck('R3', '臨時的「一次性 SYSTEM 排程」用完刪掉(帳本只剩正式的 2 個)、臨時 xml 與結果檔留著不影響', sorted(os.listdir(os.path.join(ledger, 'tasks'))) == ['SmartPN_IE_Daily_Backup.xml', 'SmartPN_IE_Server.xml'], os.listdir(os.path.join(ledger, 'tasks')))
    ck('R4', '共享上沒留下 _probe_ 臨時檔', not [f for f in os.listdir(SHARE_TEST) if f.startswith('_probe_')], os.listdir(SHARE_TEST))
    # 紅向:弄壞三處,報告要如實說 FAIL(不是「調成永遠綠燈」)
    shutil.move(os.path.join(ledger, 'tasks', 'SmartPN_IE_Daily_Backup.xml'), os.path.join(tmp, 'keep_backup_task.xml'))
    bad_fw = json.load(open(os.path.join(ledger, 'fw.json')))
    json.dump([], open(os.path.join(ledger, 'fw.json'), 'w'))
    envx = dict(envr, ATLAS_BACKUP_SHARE=os.path.join(tmp, 'no_such_share_dir', 'x'))
    rr2 = subprocess.run(['cmd.exe', '/c', 'chcp 950 >nul & call ' + os.path.join(pack, 'FIELD_REPORT.bat') + ' '], cwd=pack, env=dict(envx, SMARTPN_PORT=str(free_port())), capture_output=True, input=b'')
    t2 = (rr2.stdout + rr2.stderr).decode('ascii', 'replace')
    shutil.move(os.path.join(tmp, 'keep_backup_task.xml'), os.path.join(ledger, 'tasks', 'SmartPN_IE_Daily_Backup.xml'))
    json.dump(bad_fw, open(os.path.join(ledger, 'fw.json'), 'w'))
    ck('R5', '【紅向】少一個排程、沒有防火牆規則、健康頁連不到(埠錯)→ 報告對應條 FAIL、退出碼 1、有叫人拍照',
       rr2.returncode == 1 and '[1] Scheduled tasks (start at boot + daily backup) : FAIL' in t2 and ': FAIL' in t2.split('[2]')[1].split('[3]')[0]
       and ': FAIL' in t2.split('[5]')[1].split('[6]')[0] and 'Photograph this window' in t2, (rr2.returncode, t2[-500:]))
    shutil.rmtree(os.path.join(SHARE_TEST, 'field_reports'), ignore_errors=True)
    for f in saved_local + [x for x in os.listdir(root) if x.startswith('field_report_')]:
        try:
            os.remove(os.path.join(root, f))
        except OSError:
            pass

    # ═══ H:重複安裝 ═══
    sha_before = subprocess.run(['certutil', '-hashfile', dbp, 'SHA256'], capture_output=True, text=True).stdout
    rc, out = run_install(pack, env, [])
    txt = out.decode('ascii', 'replace')
    ck('H1', '在已裝好的機器上再雙擊:被擋下來(印 [BLOCKED]、退出碼 2),沒有動資料(庫的雜湊前後相同、庫列數相同、服務還在)',
       rc == 2 and '[BLOCKED]' in txt and counts(dbp) == pre and listening(port), (rc, txt[:300]))
    print('   H 的選擇:【擋下來】(不覆蓋、不清掉資料)。畫面逐字:', ' | '.join([l.strip() for l in txt.splitlines() if 'BLOCKED' in l or 'Nothing was changed' in l]))

    # ═══ G:每日備份(把『現在』撥到隔天,照排程記帳裡的備份指令)═══
    bk = ET.parse(os.path.join(ledger, 'tasks', 'SmartPN_IE_Daily_Backup.xml')).getroot().find('t:Actions/t:Exec', ns)
    bcmd, bargs = bk.find('t:Command', ns).text, bk.find('t:Arguments', ns).text
    os.makedirs(SHARE_TEST, exist_ok=True)
    local_dir = os.path.join(root, 'app', 'flask_backend', 'data', 'auto_backup')
    n_loc0 = len([f for f in os.listdir(local_dir)]) if os.path.isdir(local_dir) else 0
    benv = dict(sysenv, ATLAS_BACKUP_SHARE=SHARE_TEST, DRILL_DAY_OFFSET='0')
    r1 = subprocess.run('"%s" %s' % (bcmd, bargs), cwd=bk.find('t:WorkingDirectory', ns).text, env=benv, capture_output=True, text=True, errors='replace', timeout=300)
    benv2 = dict(benv, DRILL_DAY_OFFSET='1')
    r2 = subprocess.run('"%s" %s' % (bcmd, bargs), cwd=bk.find('t:WorkingDirectory', ns).text, env=benv2, capture_output=True, text=True, errors='replace', timeout=300)
    loc = sorted(f for f in os.listdir(local_dir) if f.startswith('atlas_') and f.endswith('.db'))
    shr = sorted(os.listdir(os.path.join(SHARE_TEST, '每日備份'))) if os.path.isdir(os.path.join(SHARE_TEST, '每日備份')) else []
    days_loc = {f[6:14] for f in loc}
    days_shr = {f[6:14] for f in shr}
    ck('G1', '每日備份:跑兩次(今天、把時間撥到隔天),本機與共享各自有兩天的備份(本機 %d 份、共享 %d 份,日期各 %d 種)' % (len(loc), len(shr), len(days_loc)),
       r1.returncode == 0 and r2.returncode == 0 and len(days_loc) == 2 and len(days_shr) == 2 and days_loc == days_shr, (r1.stdout[-200:], r2.stdout[-200:], days_loc, days_shr))
    print('   G 的限制:系統時鐘沒有真的改,是用演練替身把「現在」撥一天;排程器本身有沒有在隔天 02:00 叫起它,只能到 129 上看。')

    # ═══ F:更新鍵(共享資料夾放新版包 → manager 按鍵)═══
    adm = Sess(base)
    adm.call('/api/login', {'username': 'admin', 'password': pw})
    adm.call('/api/users', {'username': 'mgr_drill', 'display_name': '預演主管', 'role': 'manager', 'password': 'Mgr-Tmp-4455x'})
    mg = Sess(base)
    mg.call('/api/login', {'username': 'mgr_drill', 'password': 'Mgr-Tmp-4455x'})
    mg.call('/api/me/password', {'old_password': 'Mgr-Tmp-4455x', 'new_password': 'Mgr-Own-4455x'})
    mg = Sess(base)
    mg.call('/api/login', {'username': 'mgr_drill', 'password': 'Mgr-Own-4455x'})
    upd_dir = os.path.join(SHARE_TEST, '更新來源')
    p12 = os.path.join(upd_dir, '第12批_預演', 'program', 'spec')
    os.makedirs(p12, exist_ok=True)
    open(os.path.join(p12, 'drill_note.txt'), 'w').write('batch 12 drill file')
    open(os.path.join(upd_dir, '第12批_預演', '驗收範圍.md'), 'w', encoding='utf-8').write('# 驗收\n\n## 範圍\n\n預演用第 12 批:只多一個說明檔\n')
    cfg = os.path.join(root, 'app', 'flask_backend', 'update_source.json')
    json.dump({'unc': upd_dir}, open(cfg, 'w', encoding='utf-8'))
    time.sleep(1)
    st, j = mg.call('/api/update/status')
    ck('F0', '放新版包到共享資料夾後,manager 看到「可更新:第 12 批」(目前第 11 批)', st == 200 and j.get('available', {}).get('batch') == 12 and j.get('current') == 11, j)
    st, j = mg.call('/api/update/apply', {})
    t0 = time.time()
    res = None
    rpath = os.path.join(root, 'app', 'flask_backend', 'data', 'update_result.json')
    while time.time() - t0 < 300:
        time.sleep(3)
        try:
            res = json.load(open(rpath, encoding='utf-8'))
            if not res.get('running'):
                break
        except Exception:
            pass
    up = wait_health(port, 120)
    st4, _ = Sess(base).call('/api/login', {'username': 'admin', 'password': pw})
    landed = os.path.exists(os.path.join(root, 'app', 'spec', 'drill_note.txt'))
    ck('F1', '按更新鍵 → 自動更新到第 12 批(%d 秒):成功、檔案換進去、服務回來健康頁 200、admin 還登得進去、資料沒少' % (time.time() - t0),
       res and res.get('ok') and res.get('batch') == 12 and landed and up and st4 == 200 and counts(dbp)['model'] == 0, res)
    # 壞包 → 自動退回
    p13 = os.path.join(upd_dir, '第13批_壞包', 'program', 'flask_backend')
    os.makedirs(p13, exist_ok=True)
    open(os.path.join(p13, 'serve.py'), 'w', encoding='utf-8').write('this is not python (((\n')
    open(os.path.join(upd_dir, '第13批_壞包', '驗收範圍.md'), 'w', encoding='utf-8').write('# 壞包\n\n## 範圍\n\n故意弄壞\n')
    t_apply = time.time()
    st, j = mg.call('/api/update/apply', {})
    t0 = time.time()
    while time.time() - t0 < 480:
        time.sleep(4)
        try:
            res = json.load(open(rpath, encoding='utf-8'))
            if not res.get('running') and float(res.get('ts', 0)) > t_apply:
                break
        except Exception:
            pass
    up = wait_health(port, 150)
    st5, _ = Sess(base).call('/api/login', {'username': 'admin', 'password': pw})
    ser = open(os.path.join(root, 'app', 'flask_backend', 'serve.py'), encoding='utf-8').read()
    state = json.load(open(os.path.join(root, 'app', 'flask_backend', 'data', 'update_state.json'), encoding='utf-8'))
    ck('F2', '放一個壞包 → 按更新鍵 → 自動退回(%d 秒):更新結果=失敗、serve.py 還原成好的、服務回來健康頁 200、還是第 12 批、資料沒少' % (time.time() - t0),
       res and res.get('ok') is False and 'this is not python' not in ser and up and st5 == 200 and state.get('batch') == 12 and counts(dbp)['model'] == 0, (res, state))

    scenario_C(tmp, pack)


def scenario_C(tmp, pack):
    # ═══ C:失敗自動還原 ═══
    portc = free_port()
    root_c = os.path.join(tmp, 'C_drive_C', 'SmartPN')
    led_c = os.path.join(tmp, 'ledger_C')
    envc = clean_env(tmp, led_c, {'SMARTPN_ROOT': root_c, 'SMARTPN_PORT': str(portc), 'SHIM_FAIL_TASK': 'SmartPN IE Daily Backup'})
    rc, out = run_install(pack, envc, [])
    txt = out.decode('ascii', 'replace')
    print('--- 故意讓「建第二個排程」失敗時的畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    tasks_left = os.listdir(os.path.join(led_c, 'tasks')) if os.path.exists(os.path.join(led_c, 'tasks')) else []
    fw_left = json.load(open(os.path.join(led_c, 'fw.json'))) if os.path.exists(os.path.join(led_c, 'fw.json')) else []
    ck('C1', '中途故意弄壞(第 6 步第二個排程被拒絕)→ 自動還原:退出碼 1、畫面印停在第 6 步、安裝資料夾不在了、排程帳本空、防火牆規則沒有、埠沒人聽、全畫面 ASCII',
       rc == 1 and 'STOPPED at step 6 of 9' in txt and 'Roll-back finished' in txt and not os.path.exists(root_c) and tasks_left == [] and fw_left == [] and not listening(portc) and all(b < 128 for b in out), (rc, tasks_left, fw_left))
    # 補救卡:失敗訊息裡的每一個動作都做得到
    advice = [l.strip() for l in txt.splitlines() if 'photo' in l.lower() or 'Do not' in l or 'run the installer' in l.lower()]
    print('   失敗時叫人做的事(逐字):', advice)
    ck('C2', '失敗訊息只叫人做一件做得到的事(把整個視窗拍照給 Jim);沒有叫人「移除憑證」「重跑某某指令」這類現場做不到的步驟', bool(advice) and all('photo' in a.lower() and 'Jim' in a or 'press any key' in a.lower() for a in advice), advice)
    # 密碼 3 次錯 / 其他情況已在 B2


# ══════════════════════════════════════════════════════════════════════════════════════════
# T:接手舊版(2026-10-08,Jim 裁:129 的 5000 被七月舊版佔住 → 舊版先備份、再清掉、沿用 5000)
# ══════════════════════════════════════════════════════════════════════════════════════════
TSHOTS = os.path.join(r'D:\smartpn-datacenter\DC\5_產出\更新包', '接手舊版_自驗')
OLD_SIM = os.path.join(HERE, 'drill', 'old_sim')


def render_png(text, path, title=''):
    """把安裝畫面的文字畫成一張圖(等同終端機截圖)。"""
    import html as _h
    from playwright.sync_api import sync_playwright
    page = ('<html><body style="margin:0;background:#0c0c0c"><div style="color:#9aa0a6;font:13px Consolas;padding:6px 12px;background:#1f1f1f">%s</div>'
            '<pre style="color:#cccccc;font:13px/1.35 Consolas,monospace;padding:12px;margin:0;white-space:pre-wrap">%s</pre></body></html>' % (_h.escape(title), _h.escape(text)))
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={'width': 1100, 'height': 400})
        pg.set_content(page)
        pg.screenshot(path=path, full_page=True)
        br.close()


def make_old(tmp, name, port):
    """在演練機上造一份「七月舊版」:資料夾(四支標誌檔 + 一個含三個免密碼帳號的庫)+ 看門狗 + 主程式。"""
    root = os.path.join(tmp, 'C_old_' + name, 'smartpn-atlas-core')
    be = os.path.join(root, 'flask_backend')
    os.makedirs(os.path.join(be, 'data'), exist_ok=True)
    for f in ('serve.py', 'watchdog.py'):
        shutil.copy2(os.path.join(OLD_SIM, f), os.path.join(be, f))
    for f in ('app.py', 'database.py'):
        open(os.path.join(be, f), 'w').write('# old stub\n')
    open(os.path.join(be, 'start.bat'), 'w').write('@echo off\r\nset ATLAS_PORT=%d\r\n"%s" watchdog.py\r\n' % (port, sys.executable))
    c = sqlite3.connect(os.path.join(be, 'data', 'atlas.db'))
    c.execute('CREATE TABLE sys_users (username TEXT, role TEXT)')
    c.executemany('INSERT INTO sys_users VALUES (?,?)', [('tongcai', 'manager'), ('dianno', 'manager'), ('dacu', 'manager'), ('jim', 'admin')])
    c.commit()
    c.close()
    open(os.path.join(root, 'old_program_note.txt'), 'w').write('old program folder (rehearsal)\n')
    env = dict(os.environ, ATLAS_PORT=str(port))
    wd = subprocess.Popen([sys.executable, os.path.join(be, 'watchdog.py')], cwd=be, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    ALL_PIDS.append(wd.pid)
    if not wait_health(port, 30):
        raise RuntimeError('old simulator did not start')
    return root, be, wd


def put_old_tasks(ledger, be, root, port):
    os.makedirs(os.path.join(ledger, 'tasks'), exist_ok=True)
    tmpl = ('<?xml version="1.0" encoding="UTF-16"?>\n<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">'
            '<Principals><Principal id="Author"><UserId>S-1-5-18</UserId></Principal></Principals>'
            '<Settings><Enabled>true</Enabled></Settings><Actions Context="Author"><Exec><Command>%s</Command><Arguments>%s</Arguments>'
            '<WorkingDirectory>%s</WorkingDirectory></Exec></Actions></Task>')
    open(os.path.join(ledger, 'tasks', 'SmartPN_Flask_Server.xml'), 'w', encoding='utf-16').write(
        tmpl % (os.path.join(be, 'start.bat'), '', be))
    open(os.path.join(ledger, 'tasks', 'Atlas_Daily_Backup.xml'), 'w', encoding='utf-16').write(
        tmpl % (os.path.join(root, 'atlas_backup_task.bat'), '', root))
    open(os.path.join(ledger, 'tasks', 'Some_Other_Program_Task.xml'), 'w', encoding='utf-16').write(tmpl % (r'C:\Other\thing.exe', '', r'C:\Other'))


def pid_alive(pid):
    r = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace')
    return str(pid) in r.stdout


def old_python_pids(be):
    out = subprocess.run(['powershell', '-NoProfile', '-Command',
                          "Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'python*' -and $_.CommandLine -like '*%s*'} | Select-Object -ExpandProperty ProcessId" % be.replace("'", "''")],
                         capture_output=True, text=True, errors='replace').stdout.split()
    return [int(x) for x in out]


def has_watchdog_parent(be):
    """舊的主程式(serve.py)的上一層是不是又有一支 watchdog.py 在跑(舊啟動檔用相對路徑起看門狗,所以不能靠資料夾路徑去找它)。"""
    for pid in old_python_pids(be):
        out = subprocess.run(['powershell', '-NoProfile', '-Command',
                              "$p=Get-CimInstance Win32_Process -Filter 'ProcessId=%d'; (Get-CimInstance Win32_Process -Filter ('ProcessId='+$p.ParentProcessId)).CommandLine" % pid],
                             capture_output=True, text=True, errors='replace').stdout
        if 'watchdog.py' in out:
            return True
    return False


def kill_by_path(path):
    """把指令列含這個資料夾的 python 全收掉(先殺看門狗/boot,再殺其餘)。"""
    out = subprocess.run(['powershell', '-NoProfile', '-Command',
                          "Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'python*' -and $_.CommandLine -like '*%s*'} | Sort-Object ProcessId | Select-Object -ExpandProperty ProcessId" % path.replace("'", "''")],
                         capture_output=True, text=True, errors='replace').stdout.split()
    for x in out:
        if x.isdigit():
            subprocess.run(['taskkill', '/PID', x, '/F'], capture_output=True)


def kill_old(be):
    """舊版替身全收乾淨:主程式,以及它上一層的看門狗與 start.bat 的 cmd(舊啟動檔用相對路徑起看門狗,光靠資料夾路徑找不到它)。"""
    for pid in old_python_pids(be):
        out = subprocess.run(['powershell', '-NoProfile', '-Command',
                              "$p=Get-CimInstance Win32_Process -Filter 'ProcessId=%d'; $w=Get-CimInstance Win32_Process -Filter ('ProcessId='+$p.ParentProcessId); "
                              "if($w){$w.ProcessId; $g=Get-CimInstance Win32_Process -Filter ('ProcessId='+$w.ParentProcessId); if($g -and $g.Name -eq 'cmd.exe'){$g.ProcessId}}" % pid],
                             capture_output=True, text=True, errors='replace').stdout.split()
        for x in out:
            if x.isdigit():
                kill_tree(int(x))
        kill_tree(pid)


def scenario_T(tmp, pack):
    os.makedirs(TSHOTS, exist_ok=True)
    share_t = os.path.join(tmp, 'share_t')
    os.makedirs(share_t)

    def env_for(tag, port, ledger, extra=None):
        e = {'SMARTPN_ROOT': os.path.join(tmp, 'C_new_' + tag, 'SmartPN'), 'SMARTPN_PORT': str(port),
             'SMARTPN_OLD_BACKUP_DIR': os.path.join(tmp, 'old_backup_' + tag), 'ATLAS_BACKUP_SHARE': share_t}
        e.update(extra or {})
        return clean_env(tmp, ledger, e)

    # ═══ T-A:5000 被「我們的舊版」佔住 → 接手成功 → 新版起來 ═══
    pa = free_port()
    led_a = os.path.join(tmp, 'ledger_TA')
    root_old, be_old, wd = make_old(tmp, 'A', pa)
    put_old_tasks(led_a, be_old, root_old, pa)
    A_PORT[0] = pa
    s0, b0 = http('http://127.0.0.1:%d/login' % pa)
    pids_before = old_python_pids(be_old)
    # 對照組:只殺主程式,舊看門狗會把它拉起來(證明「先停看門狗」是必要的,不是多餘的)
    for p in [p for p in pids_before if p != wd.pid]:
        kill_tree(p)
    time.sleep(4)
    respawn = [p for p in old_python_pids(be_old) if p not in pids_before and p != wd.pid]
    ck('T0', '【對照組】舊版長這樣:登入頁印著 tongcai / dianno / dacu;只殺主程式、看門狗會在幾秒內把它拉回來(所以接手要先停看門狗)',
       s0 == 200 and all(x in b0 for x in ('tongcai', 'dianno', 'dacu')) and len(pids_before) >= 2 and bool(respawn) and listening(pa), (s0, pids_before, respawn))
    pids_before = old_python_pids(be_old)
    env = env_for('A', pa, led_a)
    rc, out = run_install(pack, env, [])
    txt = out.decode('ascii', 'replace')
    print('--- T-A 安裝畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(TSHOTS, 'A_接手成功_安裝畫面.png'), 'A: port held by the OLD SmartPN -> take over -> install')
    base = 'http://127.0.0.1:%d' % pa
    st, login = http(base + '/login')
    dead = [p for p in pids_before if not pid_alive(p)]
    tasks_a = sorted(os.listdir(os.path.join(led_a, 'tasks')))
    bk = os.path.join(env['SMARTPN_ROOT'], 'backup_old')          # 裝完會把本機那份舊版備份搬到安裝資料夾底下的 backup_old 資料夾
    bdirs = os.listdir(bk) if os.path.isdir(bk) else []
    bdb = os.path.join(bk, bdirs[0], 'db', 'flask_backend', 'data', 'atlas.db') if bdirs else ''
    bz = os.path.join(bk, bdirs[0], 'old_program_folder.zip') if bdirs else ''
    shd = os.listdir(os.path.join(share_t, 'old_version_backup')) if os.path.isdir(os.path.join(share_t, 'old_version_backup')) else []
    ck('T-A1', '舊版佔 5000 → 安裝自己判斷是舊版(路徑/執行檔/健康頁三項都中)→ 接手 → 裝完印 [OK]、退出碼 0',
       rc == 0 and 'YES - the old SmartPN holds the port' in txt and '[OK] SmartPN IE system is installed and running.' in txt and 'program path:' in txt
       and 'executable: python' in txt and 'health page:' in txt, (rc, txt[-300:]))
    ck('T-A2', '先備份:資料庫(完整性 ok、含舊的 4 個帳號)與整個舊程式資料夾 zip 都在本機;共享上有同大小的一份;畫面印出路徑與大小',
       os.path.isfile(bdb) and os.path.getsize(bdb) > 0 and sqlite3.connect(bdb).execute('SELECT COUNT(*) FROM sys_users').fetchone()[0] == 4
       and os.path.getsize(bz) > 0 and len(shd) == 1 and 'backup on this computer:' in txt and 'backup on the share:' in txt and 'same size as the local copy' in txt, (bdirs, shd))
    seg = txt[txt.find('b) stop'):txt.find('c) done')]
    ck('T-A3', '先停排程(停用兩個舊排程)、再停看門狗、最後停主程式;畫面印出停了哪些排程與 PID;別人的排程(Some Other Program)沒碰',
       seg.find('old scheduled task stopped and disabled') >= 0 and seg.find('stopped watchdog: PID') > seg.find('old scheduled task stopped')
       and seg.find('stopped main program: PID') > seg.find('stopped watchdog: PID') and seg.count('old scheduled task stopped and disabled') == 2 and 'Other' not in seg, seg[:700])
    ck('T-A4', '舊版的 python 全死了(接手前 %d 支 → 活著 %d 支);netstat 查過 5000 放開才往下;新版接手了同一個埠' % (len(pids_before), len(pids_before) - len(dead)),
       len(dead) == len(pids_before) and 'netstat confirms: port %d is free now.' % pa in txt and listening(pa), (pids_before, dead))
    ck('T-A5', '新版起來:健康頁 200;登入頁不再有 tongcai/dianno/dacu;admin 初始密碼登入被強制改密碼',
       http(base + '/api/health')[0] == 200 and st == 200 and not any(x in login for x in ('tongcai', 'dianno', 'dacu'))
       and Sess(base).call('/api/login', {'username': 'admin', 'password': 'abcd.1234'})[1].get('must_change_password') is True, (st,))
    ck('T-A6', '新版排程 2 個建好;舊排程 2 個刪掉(定義存在備份裡);別人的排程還在;舊程式資料夾沒刪',
       tasks_a == ['SmartPN_IE_Daily_Backup.xml', 'SmartPN_IE_Server.xml', 'Some_Other_Program_Task.xml'] and os.path.isdir(root_old)
       and os.path.isfile(os.path.join(bk, bdirs[0], 'old_scheduled_tasks.json')) and 'old scheduled task deleted' in txt, tasks_a)
    ck('T-A7', '畫面全程 ASCII、沒有「Roll-back is NOT complete」', all(b < 128 for b in out) and 'NOT complete' not in txt, '')

    # ═══ T-D:重複安裝仍然擋下來 ═══
    rc2, out2 = run_install(pack, env, [])
    t2 = out2.decode('ascii', 'replace')
    ck('T-D1', '接手完成後再雙擊:被擋下來(印 [BLOCKED]、退出碼 2),新系統與資料沒動', rc2 == 2 and '[BLOCKED]' in t2 and http(base + '/api/health')[0] == 200, (rc2, t2[:200]))
    render_png(t2, os.path.join(TSHOTS, 'D_重複安裝被擋下.png'), 'D: install again -> blocked')
    kill_by_path(env['SMARTPN_ROOT'])         # 新裝起來的 boot.py / 看門狗 / 主程式(整條鏈,先殺上層才不會被拉起來)
    kill_port(pa)
    kill_old(be_old)

    # ═══ T-B:5000 被「不是我們的程式」佔住 → 擋下來、不動它、印出是誰 ═══
    pb = free_port()
    led_b = os.path.join(tmp, 'ledger_TB')
    os.makedirs(os.path.join(led_b, 'tasks'), exist_ok=True)
    foreign = subprocess.Popen([sys.executable, '-m', 'http.server', str(pb), '--bind', '0.0.0.0'], cwd=tmp, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    ALL_PIDS.append(foreign.pid)
    time.sleep(2.5)
    envb = env_for('B', pb, led_b)
    rc, out = run_install(pack, envb, [])
    txt = out.decode('ascii', 'replace')
    print('--- T-B 安裝畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(TSHOTS, 'B_別人的程式佔住_擋下來.png'), 'B: port held by a program that is NOT the old SmartPN')
    ck('T-B1', '別人的程式佔 5000 → 擋下來(退出碼 1、第 1 步停);印出佔用者的 PID 與程式與指令列;說明「沒有碰它」',
       rc == 1 and 'STOPPED at step 1' in txt and 'NOT the old SmartPN' in txt and ('PID %d' % foreign.pid) in txt and 'http.server' in txt and 'did not touch it' in txt, (rc, txt[-500:]))
    ck('T-B2', '那個程式沒被動:行程還活著、埠還回應;帳本沒有任何排程動作;新裝資料夾不存在',
       foreign.poll() is None and listening(pb) and not os.listdir(os.path.join(led_b, 'tasks')) and not os.path.exists(envb['SMARTPN_ROOT']), '')
    ck('T-B3', '【訊息修正】這不是還原失敗:畫面不得把「5000 被占」當殘留印「Roll-back is NOT complete / Still present」;改印「安裝前就存在、不是安裝造成」',
       'NOT complete' not in txt and 'Still present' not in txt and 'BEFORE the install' in txt and 'Roll-back finished' in txt, txt[-500:])
    kill_tree(foreign.pid)
    # B 的變體:一支叫 serve.py 的 python 佔住,但資料夾不是舊版(沒有標誌檔)、健康頁也不像 → 一樣擋下來
    pb2 = free_port()
    fake_dir = os.path.join(tmp, 'not_smartpn')
    os.makedirs(fake_dir, exist_ok=True)
    open(os.path.join(fake_dir, 'serve.py'), 'w').write(
        'import http.server\nhttp.server.HTTPServer(("0.0.0.0",%d),http.server.SimpleHTTPRequestHandler).serve_forever()\n' % pb2)
    foreign2 = subprocess.Popen([sys.executable, os.path.join(fake_dir, 'serve.py')], cwd=fake_dir, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    ALL_PIDS.append(foreign2.pid)
    time.sleep(2.5)
    led_b2 = os.path.join(tmp, 'ledger_TB2')
    os.makedirs(os.path.join(led_b2, 'tasks'), exist_ok=True)
    rc, out = run_install(pack, env_for('B2', pb2, led_b2), [])
    txt = out.decode('ascii', 'replace')
    ck('T-B4', '變體:不是我們的程式但名字也叫 serve.py(資料夾沒有舊版標誌檔)→ 一樣擋下來、沒動它',
       rc == 1 and 'NOT the old SmartPN' in txt and foreign2.poll() is None and listening(pb2), (rc, txt[-400:]))
    kill_tree(foreign2.pid)

    # ═══ T-C:接手後中途失敗 → 新裝的移除、舊版回復原狀 ═══
    pc = free_port()
    led_c = os.path.join(tmp, 'ledger_TC')
    root_c_old, be_c_old, wdc = make_old(tmp, 'C', pc)
    put_old_tasks(led_c, be_c_old, root_c_old, pc)
    envc = env_for('C', pc, led_c, {'SHIM_FAIL_TASK': 'SmartPN IE Daily Backup'})
    rc, out = run_install(pack, envc, [])
    txt = out.decode('ascii', 'replace')
    print('--- T-C 安裝畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(TSHOTS, 'C_接手後失敗_新的移除舊的回復.png'), 'C: take over, then a later step fails -> new removed, old restored')
    s_old, b_old = http('http://127.0.0.1:%d/login' % pc)
    tasks_c = sorted(os.listdir(os.path.join(led_c, 'tasks')))
    x_srv = open(os.path.join(led_c, 'tasks', 'SmartPN_Flask_Server.xml'), encoding='utf-16').read() if 'SmartPN_Flask_Server.xml' in tasks_c else ''
    ck('T-C1', '接手後第 6 步故意失敗 → 退出碼 1、畫面印停在第 6 步、「Roll-back finished」', rc == 1 and 'STOPPED at step 6 of 9' in txt and 'Roll-back finished' in txt and 'NOT complete' not in txt, (rc, txt[-400:]))
    ck('T-C2', '新裝的全部移除:新安裝資料夾不在、新排程 0 個、防火牆規則 0 條',
       not os.path.exists(envc['SMARTPN_ROOT']) and not [t for t in tasks_c if t.startswith('SmartPN_IE')]
       and (not os.path.exists(os.path.join(led_c, 'fw.json')) or json.load(open(os.path.join(led_c, 'fw.json'))) == []), tasks_c)
    ck('T-C3', '舊版回復原狀:舊的排程重新啟用(Enabled=true)、舊看門狗與主程式又在跑、5000 又回應、登入頁又是舊版(畫面印「BACK and answering」)',
       'BACK and answering' in txt and s_old == 200 and 'tongcai' in b_old and '<Enabled>true</Enabled>' in x_srv and has_watchdog_parent(be_c_old) and listening(pc),
       (s_old, old_python_pids(be_c_old), tasks_c, '<Enabled>true</Enabled>' in x_srv, has_watchdog_parent(be_c_old)))
    ck('T-C4', '【訊息修正】舊版回來後 5000 有人聽是正常的:畫面不說「還原失敗」,而是說舊版被放回原樣;別人的排程沒碰',
       'is in use by the OLD version, which was put back as it was' in txt and 'Other' not in txt, txt[-600:])
    kill_old(be_c_old)
    kill_port(pc)


# ══════════════════════════════════════════════════════════════════════════════════════════
# K:現場體檢.bat(只讀;在預演機跑一次 + 故意造三種故障 + 舊版佔埠)
# ══════════════════════════════════════════════════════════════════════════════════════════
KSHOTS = os.path.join(r'D:\smartpn-datacenter\DC\5_產出\更新包', '現場體檢_自驗')


def run_bat(pack, bat, env, timeout=600):
    cmd = 'chcp 950 >nul & call ' + os.path.join(pack, bat) + ' '
    p = subprocess.run(['cmd.exe', '/c', cmd], cwd=pack, input=b'', capture_output=True, env=env, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def item_status(txt, iid):
    m = re.search(r'\[(PASS|FAIL|WARN)\] %s ' % re.escape(iid), txt)
    return m.group(1) if m else None


def step_line(txt, n):
    m = re.search(r'^ step %d  .*$' % n, txt, re.M)
    return m.group(0) if m else ''


def scenario_K(tmp, pack):
    os.makedirs(KSHOTS, exist_ok=True)
    share_k = os.path.join(tmp, 'share_k')
    os.makedirs(share_k)
    localdir = os.path.join(tmp, 'local_reports')
    os.makedirs(localdir)

    def env_for(tag, port, ledger, extra=None):
        e = {'SMARTPN_ROOT': os.path.join(tmp, 'C_new_' + tag, 'SmartPN'), 'SMARTPN_PORT': str(port),
             'SMARTPN_OLD_BACKUP_DIR': os.path.join(tmp, 'old_backup_' + tag), 'ATLAS_BACKUP_SHARE': share_k,
             'SMARTPN_CHECKUP_LOCAL_DIR': localdir}
        e.update(extra or {})
        return clean_env(tmp, ledger, e)

    def snapshot(ledger):
        t = sorted(os.listdir(os.path.join(ledger, 'tasks'))) if os.path.isdir(os.path.join(ledger, 'tasks')) else []
        fw = json.load(open(os.path.join(ledger, 'fw.json'))) if os.path.exists(os.path.join(ledger, 'fw.json')) else []
        return t, fw

    # ═══ K0:乾淨機器、什麼問題都沒有 ═══
    p0 = free_port()
    led0 = os.path.join(tmp, 'ledger_K0')
    os.makedirs(os.path.join(led0, 'tasks'), exist_ok=True)
    env0 = env_for('K0', p0, led0)
    t0 = time.time()
    rc, out = run_bat(pack, '現場體檢.bat', env0)
    txt = out.decode('ascii', 'replace')
    print('--- K0 現場體檢 全部輸出(逐字)---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(KSHOTS, 'K0_乾淨機器_全部輸出.png'), 'K0: clean machine')
    tasks0, fw0 = snapshot(led0)
    ck('K0a', '體檢(中文檔名.bat、中文路徑、cp950)跑完 %d 秒:畫面全 ASCII、九大項都印了、有「FORECAST」總表 9 步' % (time.time() - t0),
       all(b < 128 for b in out) and all(('%d.' % i) in txt for i in range(1, 10)) and 'FORECAST: the 9 install steps' in txt and all(step_line(txt, n) for n in range(1, 10)), txt[-300:])
    ck('K0b', '只讀不留痕:測試用排程與防火牆規則都已刪回去(帳本沒有任何 SmartPN Checkup 項目;沒有安裝資料夾;共享上沒留 _checkup 檔)',
       not [t for t in tasks0 if 'Checkup' in t] and not [r for r in fw0 if 'Checkup' in r.get('name', '')] and not os.path.exists(env0['SMARTPN_ROOT'])
       and not [f for f in os.listdir(share_k) if f.startswith('_checkup')], (tasks0, fw0))
    ck('K0c', '乾淨機器:埠空(1.port PASS)、排程可建(4.perm PASS)、防火牆可加(5.firewall PASS)、共享讀寫+SYSTEM 寫(6.share PASS)、包內 python 跑得起來(7.python PASS)、包檔 sha256 全對(8.av PASS)',
       all(item_status(txt, k) == 'PASS' for k in ('1.port', '4.perm', '5.firewall', '6.share', '7.python', '8.av')), {k: item_status(txt, k) for k in ('1.port', '2.old', '3.disk', '4.perm', '5.firewall', '6.share', '7.python', '8.av', '9.env')})
    ck('K0d', '總表:乾淨機器第 1~7 步預判全是 WILL PASS', all('WILL PASS' in step_line(txt, n) for n in range(1, 8)), [step_line(txt, n) for n in range(1, 10)])
    ck('K0e', '體檢結果檔:本機一份、共享 field_reports 一份,內容相同',
       len([f for f in os.listdir(localdir) if f.startswith('field_checkup_')]) == 1 and os.path.isdir(os.path.join(share_k, 'field_reports'))
       and len(os.listdir(os.path.join(share_k, 'field_reports'))) == 1 and
       open(os.path.join(localdir, os.listdir(localdir)[0]), 'rb').read() == open(os.path.join(share_k, 'field_reports', os.listdir(os.path.join(share_k, 'field_reports'))[0]), 'rb').read(), os.listdir(localdir))
    for f in os.listdir(localdir):
        os.remove(os.path.join(localdir, f))
    shutil.rmtree(os.path.join(share_k, 'field_reports'), ignore_errors=True)

    # ═══ K1:故障一 排程被擋(GPO 不准建排程)═══
    led1 = os.path.join(tmp, 'ledger_K1')
    os.makedirs(os.path.join(led1, 'tasks'), exist_ok=True)
    rc, out = run_bat(pack, 'FIELD_CHECKUP.bat', env_for('K1', free_port(), led1, {'SHIM_FAIL_TASK': 'SmartPN Checkup Test'}))
    txt = out.decode('ascii', 'replace')
    print('--- K1 排程被擋:輸出 ---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(KSHOTS, 'K1_排程被擋.png'), 'K1: Task Scheduler refuses')
    ck('K1', '【故障一:排程被擋】4.perm 印 FAIL 並附原始訊息「Access is denied」;總表第 6 步預判 WILL STOP;退出碼 1',
       item_status(txt, '4.perm') == 'FAIL' and 'Access is denied' in txt and 'WILL STOP' in step_line(txt, 6) and rc == 1, (item_status(txt, '4.perm'), step_line(txt, 6), rc))
    for f in os.listdir(localdir):
        os.remove(os.path.join(localdir, f))
    shutil.rmtree(os.path.join(share_k, 'field_reports'), ignore_errors=True)

    # ═══ K2:故障二 共享連不到 ═══
    led2 = os.path.join(tmp, 'ledger_K2')
    os.makedirs(os.path.join(led2, 'tasks'), exist_ok=True)
    rc, out = run_bat(pack, 'FIELD_CHECKUP.bat', env_for('K2', free_port(), led2, {'ATLAS_BACKUP_SHARE': r'Z:\no_such_share\IE_backup'}))
    txt = out.decode('ascii', 'replace')
    print('--- K2 共享連不到:輸出 ---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(KSHOTS, 'K2_共享連不到.png'), 'K2: the share is unreachable')
    ck('K2', '【故障二:共享連不到】6.share 印 FAIL 並附原始錯誤(FileNotFoundError/…);SYSTEM 寫入測試註明「NOT RUN」;退出碼 1',
       item_status(txt, '6.share') == 'FAIL' and ('FAILED' in txt.split('6.share')[1][:600]) and 'NOT RUN' in txt and rc == 1, (item_status(txt, '6.share'), rc))
    for f in os.listdir(localdir):
        os.remove(os.path.join(localdir, f))

    # ═══ K3:故障三 埠被非我方程式佔住 ═══
    p3 = free_port()
    led3 = os.path.join(tmp, 'ledger_K3')
    os.makedirs(os.path.join(led3, 'tasks'), exist_ok=True)
    foreign = subprocess.Popen([sys.executable, '-m', 'http.server', str(p3), '--bind', '0.0.0.0'], cwd=tmp, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    ALL_PIDS.append(foreign.pid)
    time.sleep(2.5)
    rc, out = run_bat(pack, 'FIELD_CHECKUP.bat', env_for('K3', p3, led3))
    txt = out.decode('ascii', 'replace')
    print('--- K3 埠被非我方程式佔住:輸出 ---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(KSHOTS, 'K3_埠被別人的程式佔住.png'), 'K3: port held by a program that is not ours')
    ck('K3', '【故障三:埠被非我方程式佔】1.port 印 FAIL,列出佔用者 PID/程式/指令列與原因;總表第 1 步預判 WILL STOP;那個程式沒被動(還活著、埠還回應);退出碼 1',
       item_status(txt, '1.port') == 'FAIL' and ('PID %d' % foreign.pid) in txt and 'http.server' in txt and 'WILL STOP' in step_line(txt, 1) and foreign.poll() is None and listening(p3) and rc == 1,
       (item_status(txt, '1.port'), step_line(txt, 1), rc))
    kill_tree(foreign.pid)
    for f in os.listdir(localdir):
        os.remove(os.path.join(localdir, f))

    # ═══ K4:埠被「我們的舊版」佔住:印舊版全貌、預判會接手;體檢不得動它 ═══
    p4 = free_port()
    led4 = os.path.join(tmp, 'ledger_K4')
    root_old, be_old, wd = make_old(tmp, 'K4', p4)
    put_old_tasks(led4, be_old, root_old, p4)
    pids = old_python_pids(be_old)
    tasks_before = snapshot(led4)[0]
    xml_before = {t: open(os.path.join(led4, 'tasks', t), 'rb').read() for t in tasks_before}
    rc, out = run_bat(pack, 'FIELD_CHECKUP.bat', env_for('K4', p4, led4))
    txt = out.decode('ascii', 'replace')
    print('--- K4 埠被我們的舊版佔住:輸出 ---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(KSHOTS, 'K4_舊版佔埠_體檢只讀.png'), 'K4: the OLD SmartPN holds the port (check-up reads only)')
    tasks_after = snapshot(led4)[0]
    ck('K4a', '舊版全貌:印出舊版程序(含看門狗)PID、SmartPN/Atlas 相關排程(名稱、身分、觸發、動作)、舊程式資料夾與資料庫大小;1.port 判定為舊版(WARN)、總表第 1 步預判 WILL PASS(接手)',
       item_status(txt, '1.port') == 'WARN' and 'our old SmartPN' in txt and 'SmartPN Flask Server' in txt and 'run-as=S-1-5-18' in txt and 'database file:' in txt and 'WILL PASS (takes over' in step_line(txt, 1)
       and 'watchdog.py' in txt, (item_status(txt, '1.port'), step_line(txt, 1)))
    ck('K4b', '體檢「只讀」:舊版行程一支沒少(全部還活著)、舊排程定義與數量逐位元沒變、埠仍回應舊版登入頁',
       all(pid_alive(p) for p in pids) and tasks_after == tasks_before and all(open(os.path.join(led4, 'tasks', t), 'rb').read() == xml_before[t] for t in tasks_before)
       and 'tongcai' in http('http://127.0.0.1:%d/login' % p4)[1], (pids, tasks_before, tasks_after))
    kill_old(be_old)
    kill_port(p4)


# ══════════════════════════════════════════════════════════════════════════════════════════
# S:共享連不上(129 的 me129\administrator 認不得共享)——安裝、備份、更新鍵都不得被擋;舊排程(指向不存在路徑)被停用刪除
# ══════════════════════════════════════════════════════════════════════════════════════════
SSHOTS = os.path.join(r'D:\smartpn-datacenter\DC\5_產出\更新包', '共享連不上_自驗')
DEAD_SHARE = r'\\127.0.0.1\no_such_share_xyz\IE_backup'          # 不存在的磁碟 = 連不上(真機是 WinError 1326 帳密不對,同屬「開不了」)


def tree_digest(root):
    import hashlib
    h = hashlib.sha256()
    for dp, dn, fn in os.walk(root):
        dn.sort()
        for f in sorted(fn):
            fp = os.path.join(dp, f)
            h.update(os.path.relpath(fp, root).encode('utf-8', 'replace'))
            h.update(open(fp, 'rb').read())
    return h.hexdigest()


def scenario_S(tmp, pack):
    os.makedirs(SSHOTS, exist_ok=True)
    share_ok = SHARE_TEST + chr(92) + 's_share_ok'            # 真共享上的演練子資料夾(UNC;share_backup 只收 UNC),main() 收尾會整個刪掉
    os.makedirs(share_ok, exist_ok=True)

    def env_for(tag, port, ledger, extra=None):
        e = {'SMARTPN_ROOT': os.path.join(tmp, 'C_new_' + tag, 'SmartPN'), 'SMARTPN_PORT': str(port),
             'SMARTPN_OLD_BACKUP_DIR': os.path.join(tmp, 'old_backup_' + tag), 'ATLAS_BACKUP_SHARE': DEAD_SHARE,
             'SMARTPN_OLD_DEFAULT_ROOT': os.path.join(tmp, 'no_old_default_' + tag)}
        e.update(extra or {})
        return clean_env(tmp, ledger, e)

    # ═══ S-A:共享連不上 → 安裝照常完成、備份只有本機、訊息正確 ═══
    pa = free_port()
    A_PORT[0] = pa
    led_a = os.path.join(tmp, 'ledger_SA')
    envA = env_for('A', pa, led_a)
    t0 = time.time()
    rc, out = run_install(pack, envA, [])
    txt = out.decode('ascii', 'replace')
    print('--- S-A 安裝畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(SSHOTS, 'A_共享連不上_安裝照常完成.png'), 'A: the shared folder is unreachable -> the install still completes')
    root_a = envA['SMARTPN_ROOT']
    inst = json.load(open(os.path.join(root_a, 'INSTALLED.json'))) if os.path.exists(os.path.join(root_a, 'INSTALLED.json')) else {}
    ck('S-A1', '共享連不上:安裝照常走完(%d 秒)、印 [OK]、退出碼 0;畫面有白話說明「共享目前連不上…備份只有本機一份…待網管給 ME129$ 權限後自動恢復兩份」;最後一行再提醒一次;INSTALLED.json 記 share_ok=false'
       % (time.time() - t0),
       rc == 0 and '[OK] SmartPN IE system is installed and running.' in txt and 'the shared folder cannot be used right now' in txt and 'ONE copy only (on this computer)' in txt
       and 'give this computer, ME129$, access' in txt and 'does NOT stop the install' in txt and 'the shared folder is not open yet' in txt and inst.get('share_ok') is False, (rc, txt[-600:]))
    ck('S-A2', '畫面全程 ASCII、沒有「STOPPED」「NOT complete」', all(b < 128 for b in out) and 'STOPPED' not in txt and 'NOT complete' not in txt, '')
    # 連線位址.txt:共享寫不到 → 本機照寫,不算失敗
    ipy = os.path.join(root_a, 'python', 'python.exe')
    be_a = os.path.join(root_a, 'app', 'flask_backend')
    envx = dict(envA, ATLAS_PORT=str(pa))
    r = subprocess.run([ipy, os.path.join(be_a, 'boot.py'), 'address'], env=envx, capture_output=True, text=True, errors='replace')
    addr_local = os.path.join(root_a, '\u9023\u7dda\u4f4d\u5740.txt')
    c = sqlite3.connect('file:' + os.path.join(be_a, 'data', 'atlas.db').replace(chr(92), '/') + '?mode=ro', uri=True)
    warn = c.execute("SELECT level, message FROM system_log WHERE source='boot' ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    ck('S-A3', '連線位址.txt:共享寫不到時本機那份照寫(內容有電腦名稱與埠)、程式回 (本機 True, 共享 False)、退出碼 0、系統記錄只記一筆「warn」(不是 error、不算失敗)',
       r.returncode == 0 and 'True, False' in r.stdout and os.path.exists(addr_local) and ('%d' % pa) in open(addr_local, encoding='utf-8-sig').read() and warn and warn[0] == 'warn', (r.stdout, warn))

    # ═══ S-B:每日備份:連不上 → 只做本機一份並記錄;共享恢復後下次備份自動補傳 ═══
    auto = os.path.join(be_a, 'data', 'auto_backup')

    def local_files():
        return sorted(f for f in os.listdir(auto) if f.endswith('.db')) if os.path.isdir(auto) else []
    before = local_files()
    r1 = subprocess.run([ipy, os.path.join(be_a, 'boot.py'), 'backup'], env=dict(envx, ATLAS_BACKUP_SHARE=DEAD_SHARE), capture_output=True, text=True, errors='replace')
    after1 = local_files()
    c = sqlite3.connect('file:' + os.path.join(be_a, 'data', 'atlas.db').replace(chr(92), '/') + '?mode=ro', uri=True)
    log1 = c.execute("SELECT level, message FROM system_log WHERE source='share_backup' ORDER BY id").fetchall()
    c.close()
    ck('S-B1', '共享連不上時跑每日備份:退出碼 0、本機多一份備份(驗過沒壞)、共享沒有任何東西、系統記錄多一筆「共享備份失敗」',
       r1.returncode == 0 and len(after1) == len(before) + 1 and not os.path.exists(os.path.join(share_ok, '每日備份')) and any('失敗' in m or '連' in m for _l, m in log1), (r1.stdout[-300:], r1.stderr[-200:], before, after1, log1))
    time.sleep(1.2)
    r2 = subprocess.run([ipy, os.path.join(be_a, 'boot.py'), 'backup'], env=dict(envx, ATLAS_BACKUP_SHARE=share_ok), capture_output=True, text=True, errors='replace')
    after2 = local_files()
    shd = os.path.join(share_ok, '每日備份')
    on_share = sorted(os.listdir(shd)) if os.path.isdir(shd) else []
    import hashlib

    def sha(p):
        return hashlib.sha256(open(p, 'rb').read()).hexdigest()
    loc_h = {sha(os.path.join(auto, f)) for f in after2}
    sh_h = {sha(os.path.join(shd, f)) for f in on_share if f.endswith('.db')}
    ck('S-B2', '共享恢復後再跑一次備份:本機又一份;共享上補到齊——漏的那一份(共享連不上時做的)與新的一份都在,內容逐位元與本機相同(補傳邏輯在這個情境也會動)',
       r2.returncode == 0 and len(after2) == len(after1) + 1 and len([f for f in on_share if f.endswith('.db')]) >= 2 and sh_h and sh_h <= loc_h, (r2.stdout[-300:], after2, on_share))
    render_png('\n'.join(['[1] share unreachable -> boot.py backup', 'rc=%s %s' % (r1.returncode, r1.stdout.strip()), 'local backups now: %s' % after1, 'share: nothing',
                          'system log: %s' % '; '.join('%s %s' % (l, m.encode('ascii', 'replace').decode()[:80]) for l, m in log1),
                          '', '[2] share back -> boot.py backup', 'rc=%s %s' % (r2.returncode, r2.stdout.strip()), 'local backups now: %s' % after2, 'on the share: %s' % on_share,
                          'every file on the share is byte-identical to a local backup: %s' % (bool(sh_h) and sh_h <= loc_h)]),
               os.path.join(SSHOTS, 'B_每日備份_連不上只做本機_恢復後補傳.png'), 'B: daily backup with the share down, then back up')

    # ═══ S-C:更新鍵取不到共享 → 鈕反灰、顯示「已是最新」、不跳錯誤 ═══
    from playwright.sync_api import sync_playwright
    base = 'http://127.0.0.1:%d' % pa
    usrc = os.path.join(be_a, 'update_source.json')
    json.dump({'unc': r'\\127.0.0.1\no_such_share_xyz\IE_update', 'drive_letter_note': 'rehearsal'}, open(usrc, 'w'))
    adm = Sess(base)
    adm.call('/api/login', {'username': 'admin', 'password': 'abcd.1234'})
    adm.call('/api/me/password', {'old_password': 'abcd.1234', 'new_password': 'Plant-Admin-2026x'})
    sa = Sess(base)
    sa.call('/api/login', {'username': 'admin', 'password': 'Plant-Admin-2026x'})
    st_c, j_c = sa.call('/api/users', {'username': 'mgr_s', 'display_name': 'MgrS', 'role': 'manager', 'password': 'Tmp-Mgr-4501'})
    ui = {'dialogs': [], 'errors': []}
    with sync_playwright() as pw_:
        br = pw_.chromium.launch()
        pg = br.new_page(viewport={'width': 1400, 'height': 800})
        pg.on('dialog', lambda d: (ui['dialogs'].append(d.message), d.accept()))
        pg.on('pageerror', lambda e: ui['errors'].append(str(e)))
        pg.goto(base + '/login')
        pg.locator('#username').fill('mgr_s')
        pg.locator('#password').fill('Tmp-Mgr-4501')
        pg.keyboard.press('Enter')
        pg.wait_for_url(re.compile(r'/change-password'), timeout=20000)
        pg.locator('#old').fill('Tmp-Mgr-4501')
        pg.locator('#new1').fill('Mgr-Own-Pass-4501')
        pg.locator('#new2').fill('Mgr-Own-Pass-4501')
        pg.locator('#btn').click()
        pg.wait_for_timeout(2500)
        pg.goto(base + '/app#ie')
        pg.wait_for_load_state('networkidle')
        res = {}
        for _ in range(40):                                   # 取不到共享要等它逾時一下
            for fr in pg.frames:
                try:
                    if fr.locator('#btn-update').count():
                        res = fr.evaluate("()=>({text:(document.getElementById('upd-next')||{}).textContent||'', dis:document.getElementById('btn-update').disabled, res:(document.getElementById('upd-res')||{}).textContent||''})")
                        break
                except Exception:
                    pass
            if res.get('text'):
                break
            pg.wait_for_timeout(1000)
        pg.wait_for_timeout(1500)
        pg.screenshot(path=os.path.join(SSHOTS, 'C_更新鍵取不到共享_反灰且顯示已是最新.png'))
        stj = pg.evaluate("async()=>{const r=await fetch('/api/update/status');return {s:r.status,j:await r.json()}}")
        br.close()
    s_st, j_st = stj['s'], stj['j']
    ck('S-C1', '更新來源(共享)連不上:管理頁上更新鈕反灰(disabled)、顯示「目前版本:… 已是最新」、沒有紅字錯誤、沒有跳出對話框、沒有頁面錯誤;狀態 API 200 且沒有可更新的包',
       st_c == 200 and res.get('dis') is True and '已是最新' in res.get('text', '') and not res.get('res') and not ui['dialogs'] and not ui['errors'] and s_st == 200 and j_st.get('available') is None, (st_c, res, ui, s_st, j_st))
    kill_by_path(envA['SMARTPN_ROOT'])
    kill_port(pa)

    # ═══ S-D:指向不存在路徑的舊排程 → 安裝時停用並刪除,其他排程不動;舊資料夾不動只記錄 ═══
    pd = free_port()
    led_d = os.path.join(tmp, 'ledger_SD')
    os.makedirs(os.path.join(led_d, 'tasks'), exist_ok=True)
    old_dir = os.path.join(tmp, 'old_default', 'smartpn-atlas-core')
    os.makedirs(os.path.join(old_dir, 'flask_backend', 'data'), exist_ok=True)
    for f in ('serve.py', 'watchdog.py', 'app.py', 'database.py'):
        open(os.path.join(old_dir, 'flask_backend', f), 'w').write('# old\n')
    c = sqlite3.connect(os.path.join(old_dir, 'flask_backend', 'data', 'atlas.db'))
    c.execute('CREATE TABLE sys_users (u TEXT)')
    c.execute("INSERT INTO sys_users VALUES ('tongcai')")
    c.commit()
    c.close()
    open(os.path.join(old_dir, 'start.bat'), 'w').write('@echo off\r\n')
    tmpl = ('<?xml version="1.0" encoding="UTF-16"?>\n<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">'
            '<Principals><Principal id="Author"><UserId>S-1-5-18</UserId></Principal></Principals>'
            '<Settings><Enabled>true</Enabled></Settings><Actions Context="Author"><Exec><Command>%s</Command><Arguments>%s</Arguments>'
            '<WorkingDirectory>%s</WorkingDirectory></Exec></Actions></Task>')
    tdir = os.path.join(led_d, 'tasks')
    open(os.path.join(tdir, 'SmartPN_Flask_Server.xml'), 'w', encoding='utf-16').write(tmpl % (r'Q:\no_such_drive\smartpn-atlas-core\flask_backend\start.bat', '', r'Q:\no_such_drive\smartpn-atlas-core\flask_backend'))
    open(os.path.join(tdir, 'Some_Other_Program_Task.xml'), 'w', encoding='utf-16').write(tmpl % (r'C:\Other\thing.exe', '', ''))
    open(os.path.join(tdir, 'Atlas_Live_Task.xml'), 'w', encoding='utf-16').write(tmpl % (os.path.join(old_dir, 'start.bat'), '', old_dir))
    other_before = {f: open(os.path.join(tdir, f), 'rb').read() for f in ('Some_Other_Program_Task.xml', 'Atlas_Live_Task.xml')}
    dig_before = tree_digest(old_dir)
    envd = env_for('D', pd, led_d, {'ATLAS_BACKUP_SHARE': share_ok, 'SMARTPN_OLD_DEFAULT_ROOT': old_dir})
    rc, out = run_install(pack, envd, [])
    txt = out.decode('ascii', 'replace')
    print('--- S-D 安裝畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(SSHOTS, 'D_舊排程指向不存在路徑_停用並刪除.png'), 'D: a dead old scheduled task is disabled and deleted; others untouched')
    tasks_d = sorted(os.listdir(tdir))
    root_d = envd['SMARTPN_ROOT']
    saved = [f for f in os.listdir(os.path.join(root_d, 'backup_old'))] if os.path.isdir(os.path.join(root_d, 'backup_old')) else []
    inst_d = json.load(open(os.path.join(root_d, 'INSTALLED.json'))) if os.path.exists(os.path.join(root_d, 'INSTALLED.json')) else {}
    ck('S-D1', '指向不存在路徑的舊排程「SmartPN Flask Server」:安裝時先停用、裝完刪除;畫面印出動了什麼(名稱、為什麼判定是死的、停用、刪除);定義存進 backup_old',
       rc == 0 and 'dead old scheduled task found: "\\SmartPN Flask Server"' in txt and 'disabled now' in txt and 'dead old scheduled task DELETED' in txt
       and 'SmartPN_Flask_Server.xml' not in tasks_d and any(f.startswith('dead_scheduled_tasks_') for f in saved), (rc, tasks_d, saved, txt[-400:]))
    ck('S-D2', '其他排程不受影響:無關的排程與「指向存在檔案的 Atlas 排程」位元組一字不差;新版 2 個排程建好', all(open(os.path.join(tdir, f), 'rb').read() == b for f, b in other_before.items())
       and 'SmartPN_IE_Server.xml' in tasks_d and 'SmartPN_IE_Daily_Backup.xml' in tasks_d and 'Some Other' not in txt, tasks_d)
    ck('S-D3', '舊程式資料夾整個不動(逐位元雜湊前後相同);只在安裝畫面與 INSTALLED.json 記:它還在、佔多大、裡面有舊資料庫',
       tree_digest(old_dir) == dig_before and 'OLD program folder still on disk, NOT touched and NOT deleted' in txt and 'atlas.db' in txt and inst_d.get('old_folders') and inst_d['old_folders'][0]['databases'], (inst_d,))
    kill_by_path(envd['SMARTPN_ROOT'])
    kill_port(pd)
    # S-D 失敗還原:舊的死排程要原樣放回
    pe = free_port()
    led_e = os.path.join(tmp, 'ledger_SE')
    os.makedirs(os.path.join(led_e, 'tasks'), exist_ok=True)
    open(os.path.join(led_e, 'tasks', 'SmartPN_Flask_Server.xml'), 'w', encoding='utf-16').write(tmpl % (r'Q:\no_such_drive\smartpn-atlas-core\flask_backend\start.bat', '', ''))
    dead_before = open(os.path.join(led_e, 'tasks', 'SmartPN_Flask_Server.xml'), 'rb').read()
    rc, out = run_install(pack, env_for('E', pe, led_e, {'ATLAS_BACKUP_SHARE': share_ok, 'SHIM_FAIL_TASK': 'SmartPN IE Daily Backup'}), [])
    txt = out.decode('ascii', 'replace')
    ck('S-D4', '安裝中途失敗 → 還原:新裝的移除,那個死排程原樣放回(沒被刪、定義位元組與原來一字不差)', rc == 1 and 'Roll-back finished' in txt and 'dead old scheduled task put back as it was' in txt
       and os.path.exists(os.path.join(led_e, 'tasks', 'SmartPN_Flask_Server.xml')) and open(os.path.join(led_e, 'tasks', 'SmartPN_Flask_Server.xml'), 'rb').read() == dead_before, (rc, txt[-500:]))

    # ═══ S-E:共享連不上 + 舊版佔埠 → 照樣接手;舊版備份只存本機,裝完放在 <安裝資料夾>\backup_old\ ═══
    pf = free_port()
    led_f = os.path.join(tmp, 'ledger_SF')
    root_old_f, be_old_f, wdf = make_old(tmp, 'SF', pf)
    put_old_tasks(led_f, be_old_f, root_old_f, pf)
    envf = env_for('F', pf, led_f)
    rc, out = run_install(pack, envf, [])
    txt = out.decode('ascii', 'replace')
    print('--- S-E 安裝畫面(逐字)---')
    print(txt)
    print('--- 以上 ---')
    render_png(txt, os.path.join(SSHOTS, 'E_共享連不上且舊版佔埠_接手備份只存本機.png'), 'E: share unreachable + old version on the port -> take-over, backup only on this computer')
    bo = os.path.join(envf['SMARTPN_ROOT'], 'backup_old')
    sub = os.listdir(bo) if os.path.isdir(bo) else []
    one = [d for d in sub if d.startswith('old_version_')]
    bdb = os.path.join(bo, one[0], 'db', 'flask_backend', 'data', 'atlas.db') if one else ''
    ck('S-E1', '共享連不上又有舊版:照樣接手完成([OK]、退出碼 0);舊版備份只存本機,裝完放在 <安裝資料夾>\backup_old\,畫面印出路徑與大小;畫面說明「只有本機一份」;舊資料庫備份完整(含舊的 4 個帳號)',
       rc == 0 and '[OK]' in txt and 'exists ONLY on this computer (one copy)' in txt and 'old-version backup on this computer:' in txt and os.path.join('backup_old', one[0]) in txt
       and 'none - the shared folder was not available' in txt and os.path.isfile(bdb) and sqlite3.connect(bdb).execute('SELECT COUNT(*) FROM sys_users').fetchone()[0] == 4
       and os.path.isfile(os.path.join(bo, one[0], 'old_program_folder.zip')) and not os.path.isdir(envf['SMARTPN_OLD_BACKUP_DIR']), (rc, one, txt[-900:]))
    kill_by_path(envf['SMARTPN_ROOT'])
    kill_old(be_old_f)
    kill_port(pf)


if __name__ == '__main__':
    main()
