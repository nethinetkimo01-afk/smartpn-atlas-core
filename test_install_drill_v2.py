# -*- coding: utf-8 -*-
"""C-1492:129 安裝演練 v2 —— 無 git 機器、第二套安裝、現場沒有規格檔(工單 20261015〈安裝目標路徑與開機自啟_129實戰缺陷〉
第四項 / 四之一 / 第八項,併〈安裝主鏈去git化與無git演練條件〉第三項)。

演練環境【必須模擬現場的缺席與多餘條件】(寫成固定前提,每個劇本都先驗):
  · 沒有 git:PATH 上所有含 git 的目錄拿掉,前提斷言 shutil.which('git') is None
  · 現場目錄沒有 .git(劇本 RN 例外:刻意放一個 .git 目錄重現 129 形態)
  · 不連網:安裝鏈本身不得打任何外部網址(由 test_install_chain_no_git 靜態守門;本檔只驗跑得完)
  · 用真雙擊姿勢跑一鍵安裝:cmd /c 一鍵安裝.bat,stdin = DEVNULL(不問任何問題)
劇本:
  N  正常(無 git)→ 安裝成功;程式樹逐檔 == MANIFEST;規格檔就位且【換用 start.bat 起服務】後編輯頁仍讀得到規格;
     開機自啟(演練 seam:目前使用者、一次性)註冊並 /query 驗過;自啟點清單有印;七項指標相同;服務 200
  S  第二套安裝:另一個目錄 + 一條指向它的排程 + 一支聽同一個埠的假服務(它是正在服務的那一套)→
     必須停在第 2 步、兩套路徑都印出;現場程式碼 / DB / 假服務都沒被動
  P  現場沒有規格檔:包內不帶規格檔、環境沒有 ATLAS_IE_SPEC_XLSX → 必須停在安裝鏈的規格來源那一步並指名缺什麼,自動還原
  S2 清除舊安裝(第九項):第二套安裝(含自帶 python)+ 指向它的舊排程 + 舊安裝包資料夾 + 舊環境變數 + 三地舊備份,資料夾帶確認檔 →
     安裝成功後舊的全不見、備份一個不少、白名單雜湊不變、新套仍在服務
  A  核可狀態(第十項,Jim 2026-10-15 15:06):未核准的包 → 停在第 0 步、什麼都不動;同一包經 approve_pack 核准後 → 照常裝成功
     (其餘劇本的資料夾一律先用 approve_pack --drill 核准,否則全部會停在第 0 步)
  F  第 4 步失敗(驗七項期望值故意錯)→ 印「已還原」,三項(程式碼雜湊 / DB 指紋 / 服務存活)都回到進場前(不得出現「不明」)
紅向(舊版放回去,在該劇本下必須翻紅;放回去仍綠 = 劇本沒咬到):
  RN 舊包(5ce1ffb,git 版主鏈)在 129 形態(有 .git、沒有 git)→ 必須失敗(不得成功)
  RS 把偵測換成「永遠用預設路徑」(= 寫死)的包變體 → 劇本 S 的「停在第 2 步」必須不成立
  RP 把規格來源那一步拿掉的包變體 → 劇本 P 的「停在規格來源」必須不成立
  RA 把一鍵安裝第 0 步核可檢查拿掉 → 未核准的包必須裝得進去(= 劇本 A 咬得到)
分段(2026-10-15 中樞裁示二):ATLAS_DRILL_ONLY=前提|N|F|S|S2|P|A|RN|RS|RP|RA 只跑該劇本(一支一行程);
  依序背景跑、紅就停、收尾彙總表:python tools/run_drill_segments.py --pack <新包目錄> --tag <輪名>
需 ATLAS_DRILL=1、ATLAS_DRILL_PACK=<新包目錄>;舊包預設取 DC 的 安裝包_20261014_5ce1ffb_現場文件同步。
紅向框架(工單 20261017 第十六項第 1 件;F 組改造):RN/RS/RP/RA 一律走 tools/redframe.py ——
  每個紅向段先在同一劇本、沒破壞的情況下跑一輪正向(RN_base/RS_base/RP_base/RA_base),再跑紅向;
  機制層 RF.replace_once(錨點恰好一處;RS 要求原 decide 恰好一個;RN 要求舊包主鏈與新包不同);
  行為層 RF.judge(被測斷言在正向那一輪必須綠、紅向那一輪觀測值必須變且翻紅)。「無 git」前提不成立改成記紅照跑。
  結束印「紅向框架:」並寫 _redframe_out/test_install_drill_v2.txt 與 _report.json(分段跑時沿用他段結果)。
  只看清單、不起演練:python test_install_drill_v2.py --redframe-static
"""
import hashlib
import io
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

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True           # code_state 會載入包裡的模組:不得在受驗的包裡留 __pycache__
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import drill_ports                        # noqa: E402  演練埠快照 / 跨段清理(2026-10-15 中樞裁示:F 紅不得用推測結案)
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件;F 組改造)

# ── 紅向框架(F 組):本檔全部紅向的清單(名稱, 被測斷言 id)。每個紅向段自己先跑一輪正向(同一劇本、沒破壞),再跑紅向 ──
RF_FILE = 'test_install_drill_v2.py'
RF_CATALOG = [
    ('RN 舊包(git 版主鏈)放回去', 'RN-chain-ok'),
    ('RS 偵測寫死成預設路徑', 'S1-stop2'),
    ('RP 規格來源那一步拿掉', 'P1-stopspec'),
    ('RA 第 0 步核可檢查拿掉', 'A1-stop0'),
]
RS_ANCHOR = '\ndef decide('                     # RS:原本的 decide 改名,再接上寫死版(機制層要求原 decide 恰好一個)
RP_ANCHOR = 'self.stop_before_swap, self.bridge, self.install_spec, self.first_update,'
RA_ANCHOR = '        step0_approval(pack)\n'
# ★AF 修(2026-10-17):寫死版 decide 補上 resume 參數 —— 現行 decide 有 resume,_pack_main 第 0-0 步以 resume= 呼叫;
#   原寫死版少這個參數會 TypeError(被 except 接住),翻紅就可能是「炸出來的」不是「偵測被寫死」。整套與沙箱共用這一份。
RS_HARDCODE = ('\n\ndef decide(port, cfg=None, explicit_root=None, confirm_paths=(), tasks=None, lst=None, resume=False):\n'
               '    cfg = cfg or load_config()\n'
               '    return {"ok": True, "root": os.path.normpath(cfg["default_root"]), "lines": ["(寫死)"], "candidates": [], "serving": None,\n'
               '            "listeners": [], "default": cfg["default_root"], "confirm": None, "tasks": []}\n')
VERDICTS = []


def rf_verdict(name, target, base_rows, red_rows, mech=None):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    ck('%s:%s' % (name, v.line()), v.counted, v.why)
    return v


def rf_write_out(fname, verdicts, catalog, unrun_why, notes=None, group='F', keep_prev=False):
    """逐紅向結果寫進 _redframe_out/<檔名>.txt 與 _redframe_out/_report.json;catalog 裡沒有判決的記「未跑」。
    keep_prev:分段跑(一段一行程)時,本段沒跑到的紅向沿用上一段寫下的結果,不蓋成未跑。"""
    out_dir = os.path.join(ROOT, '_redframe_out')
    os.makedirs(out_dir, exist_ok=True)
    rp = os.path.join(out_dir, '_report.json')
    try:
        rep = json.load(open(rp, encoding='utf-8'))
    except Exception:
        rep = {'group': group, 'files': []}
    prev = {}
    if keep_prev:
        for x in rep.get('files', []):
            if x.get('file') == fname:
                prev = {r['name']: r for r in x.get('reds', []) if r.get('state') != '未跑'}
    got = {}
    for v in verdicts:
        got.setdefault(v.name, v)
    reds = []
    for name, target in catalog:
        v = got.pop(name, None)
        if v is not None:
            reds.append({'name': name, 'target': str(target), 'state': v.state, 'why': v.why})
        elif name in prev:
            reds.append(prev[name])
        else:
            reds.append({'name': name, 'target': str(target), 'state': '未跑', 'why': (notes or {}).get(name) or unrun_why})
    for v in got.values():
        reds.append({'name': v.name, 'target': str(v.target), 'state': v.state, 'why': v.why})
    n = {k: sum(1 for r in reds if r['state'] == k) for k in ('有效', '無效', '沒紅', '未跑')}
    head = '%s 紅向 %d 個:有效 %d / 無效 %d / 沒紅 %d / 未跑 %d' % (fname, len(reds), n['有效'], n['無效'], n['沒紅'], n['未跑'])
    with open(os.path.join(out_dir, fname.replace('.py', '') + '.txt'), 'w', encoding='utf-8') as f:
        f.write(head + '\n')
        for r in reds:
            f.write('[%s] %s(被測 %s):%s\n' % (r['state'], r['name'], r['target'], r['why']))
    rep['group'] = group
    rep['files'] = [x for x in rep.get('files', []) if x.get('file') != fname] + [{'file': fname, 'reds': reds}]
    with open(rp, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(head)
    return reds
DC_INST = r'D:\smartpn-datacenter\DC\5_產出\更新包\SmartPN_Install_129'
OLD_PACK = os.environ.get('ATLAS_DRILL_OLD_PACK') or os.path.join(DC_INST, '安裝包_20261014_5ce1ffb_現場文件同步')
OLD_TREE = os.path.join(OLD_PACK, 'tree')
NEW_PACK = os.environ.get('ATLAS_DRILL_PACK') or ''
PORT = int(os.environ.get('ATLAS_DRILL_PORT') or '5799')
BASE = tempfile.mkdtemp(prefix='drill_v2_')
RES = []
TASKS = ('atlas_pack_drill_backup', 'atlas_pack_drill_autostart', 'atlas_pack_drill_second_install', 'atlas_pack_drill_old_server')
OLD_ENV = 'ATLAS_DRILL_OLDVAR'            # 劇本 S2 的舊環境變數(使用者層;reset 會清)
SELF_PIDS = os.environ.get('ATLAS_DRILL_SELF_PIDS') or os.path.join(BASE, 'self_pids.jsonl')
CLEAN = {'ok': None, 'snap': None}


def mine(pid, what):
    """自記:本段自己起的行程 PID(當場寫檔,不靠事後推)。段後歸屬就沿父 PID 追到這份清單。"""
    with open(SELF_PIDS, 'a', encoding='utf-8') as f:
        f.write(json.dumps({'pid': pid, 'what': what, 't': time.strftime('%Y-%m-%d %H:%M:%S')}, ensure_ascii=False) + '\n')


def ck(n, ok, d=''):
    RES.append((n, bool(ok)))
    print('  [%s] %s%s' % ('OK' if ok else 'NG', n, '' if ok else '   ← ' + str(d)[:600]))
    sys.stdout.flush()


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def nogit_path():
    return os.pathsep.join(x for x in os.environ['PATH'].split(os.pathsep) if 'git' not in x.lower())


def alive(port=PORT):
    s = socket.socket()
    s.settimeout(1)
    try:
        s.connect(('127.0.0.1', port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def pids_on(port=PORT):
    out = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, encoding='mbcs', errors='replace').stdout
    return sorted({ln.split()[4] for ln in out.splitlines() if len(ln.split()) >= 5 and ln.split()[1].endswith(':%d' % port) and ln.split()[3] in ('LISTENING', '接聽')})


def kill_port(port=PORT):
    for pid in pids_on(port):
        subprocess.run(['taskkill', '/PID', pid, '/F'], capture_output=True)
    t0 = time.time()
    while alive(port) and time.time() - t0 < 30:
        time.sleep(1)


def kill_site_watchdogs():
    for dp, dn, fn in os.walk(BASE):
        if 'watchdog.lock' in fn and os.path.basename(dp) == 'flask_backend':
            try:
                pid = int(open(os.path.join(dp, 'watchdog.lock')).read().strip())
                subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
            except Exception:                                        # noqa: BLE001
                pass
    ps = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ?{ $_.CommandLine -like '*%s*' } | %%{ $_.ProcessId }" % BASE.replace('\\', '\\\\')
    out = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, encoding='mbcs', errors='replace').stdout
    for pid in [x.strip() for x in out.splitlines() if x.strip().isdigit()]:
        subprocess.run(['taskkill', '/PID', pid, '/F'], capture_output=True)


def del_tasks():
    for t in TASKS:
        subprocess.run(['schtasks', '/delete', '/tn', t, '/f'], capture_output=True)
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, OLD_ENV)
    except OSError:
        pass


def wait_alive(port=PORT, budget=90):
    t0 = time.time()
    while time.time() - t0 < budget:
        if alive(port):
            return True
        time.sleep(1)
    return False


def site_env(site_cfg, extra=None):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('ATLAS_', 'ONECLICK_'))}
    env.update(PATH=nogit_path(), PYTHONIOENCODING='utf-8', ATLAS_DRILL='1', ATLAS_ALLOW_NONADMIN='1', ATLAS_ENV_SCOPE='process',
               ATLAS_PORT=str(PORT), ATLAS_TARGET_CONFIG=site_cfg, ATLAS_BACKUP_TASK_NAME='atlas_pack_drill_backup',
               ATLAS_AUTOSTART_TASK_NAME='atlas_pack_drill_autostart', ATLAS_ROLLBACK_BAT=os.path.join(BASE, 'rb', 'atlas_129_rollback.bat'),
               ATLAS_BK_LOCAL=os.path.join(BASE, 'bk', 'local'), ATLAS_BK_HUB=os.path.join(BASE, 'bk', 'hub'),
               ATLAS_BK_ACER=os.path.join(BASE, 'bk', 'acer'), ATLAS_BACKUP_SHARE=os.path.join(BASE, 'bk', 'share'),
               ATLAS_SELFCHECK_WAIT='5')
    env.update(extra or {})
    return env


def make_site(name, with_git_dir=False):
    """鏡像 129 現場:舊樹(5ce1ffb 包的程式樹)+ 待搬庫快照當現場庫;沒有 .git(RN 除外)。起舊服務在演練埠。"""
    site = os.path.join(BASE, name)
    shutil.copytree(OLD_TREE, site)
    ind = json.load(open(os.path.join(DC_INST, '待搬庫_20261012_Model空', '內容指標.json'), encoding='utf-8'))
    os.makedirs(os.path.join(site, 'flask_backend', 'data'), exist_ok=True)
    shutil.copyfile(os.path.join(DC_INST, '待搬庫_20261012_Model空', ind['snapshot']), os.path.join(site, 'flask_backend', 'data', 'atlas.db'))
    if with_git_dir:
        os.makedirs(os.path.join(site, '.git'))
    cfg = os.path.join(BASE, name + '_target.json')
    json.dump({'default_root': site, 'port': PORT, 'known_roots': [site]}, open(cfg, 'w', encoding='utf-8'), ensure_ascii=False)
    return site, cfg


def start_site(site, env):
    p = subprocess.Popen(['cmd', '/c', os.path.join(site, 'flask_backend', 'start.bat')], cwd=os.path.join(site, 'flask_backend'),
                         env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=0x00000008 | 0x00000200 | 0x08000000)
    mine(p.pid, 'start.bat 起服務 %s' % site)
    return wait_alive()


def approve(folder):
    """第十項:演練資料夾用 approve_pack --drill 核准(只准暫存區)。"""
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'oneclick', 'approve_pack.py'), '--folder', folder, '--by', 'Jim(演練)',
                        '--date', time.strftime('%Y-%m-%d'), '--scope', '安裝演練 v2', '--drill'], capture_output=True, encoding='utf-8', errors='replace')
    assert r.returncode == 0, r.stdout + r.stderr


def make_folder(pack, name, confirm_root=None, approved=True, mutate_oneclick=None):
    """組一鍵安裝資料夾(用 tools/oneclick/make_folder.py;包放成 安裝包_drill;confirm_root → 一併放 安裝目標確認.json)。
    approved:預設用 approve_pack 核准(第十項);mutate_oneclick:改資料夾裡的 oneclick_install.py(紅向用)。"""
    stage = os.path.join(BASE, name + '_src', '安裝包_drill')
    shutil.copytree(pack, stage)
    out = os.path.join(BASE, name)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'oneclick', 'make_folder.py'), '--pack', stage, '--out', out]
                       + (['--confirm-root', confirm_root] if confirm_root else []),
                       capture_output=True, encoding='utf-8', errors='replace')
    assert r.returncode == 0, r.stdout + r.stderr
    if mutate_oneclick:
        mutate_oneclick(os.path.join(out, 'oneclick_install.py'))
    if approved:
        approve(out)
    return out


def click(folder, env, timeout=1800):
    t0 = time.time()
    p = subprocess.Popen(['cmd', '/c', os.path.join(folder, '一鍵安裝.bat')], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    mine(p.pid, '一鍵安裝.bat %s' % folder)
    so, _se = p.communicate(timeout=timeout)
    out = (so or b'').decode('utf-8', 'replace')
    logs = sorted(f for f in os.listdir(folder) if f.startswith('一鍵安裝紀錄_'))
    if logs:
        out = open(os.path.join(folder, logs[-1]), encoding='utf-8', errors='replace').read()
    chain = sorted(f for f in os.listdir(folder) if f.startswith('主鏈紀錄_'))
    for c in chain:
        out += '\n' + open(os.path.join(folder, c), encoding='utf-8', errors='replace').read()
    return p.returncode, out, time.time() - t0


def code_state(site, pack):
    sys.path.insert(0, pack)
    import importlib
    if '_deploy_129' in sys.modules:
        del sys.modules['_deploy_129']
    for m in ('_site_detect', '_backup_129', '_smoke_129'):
        sys.modules.pop(m, None)
    dep = importlib.import_module('_deploy_129')
    sys.path.remove(pack)
    return dep, dep.code_snapshot(site, dep.tree_paths())


def fp(db):
    c = sqlite3.connect('file:' + db.replace('\\', '/') + '?mode=ro', uri=True)
    try:
        return tuple(c.execute(q).fetchone()[0] for q in ('SELECT COUNT(*) FROM ie_process', 'SELECT COUNT(*) FROM model',
                                                          'SELECT COUNT(*) FROM model_ie_post_value', 'SELECT COUNT(*) FROM sys_users'))
    finally:
        c.close()


def pack_variant(src, name, mutate):
    """包變體:改完重算 MANIFEST.files 該檔 sha256 與 MANIFEST.sha256(讓 0-5 包完整性照樣過,只測被改的那一步)。"""
    dst = os.path.join(BASE, name)
    shutil.copytree(src, dst)
    man_p = os.path.join(dst, 'MANIFEST.json')
    man = json.load(open(man_p, encoding='utf-8'))
    mutate(dst, man)
    json.dump(man, open(man_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(os.path.join(dst, 'MANIFEST.sha256'), 'w', encoding='utf-8').write('%s  MANIFEST.json\n' % sha(man_p))
    # 第十項:approval.json 記的是建包當下 MANIFEST.json 的 sha256;變體改了 MANIFEST 就照建包的寫法同步這一格
    # (狀態照舊「未核准」;核准仍由 approve_pack 比對,不同步會在組資料夾時被它拒絕 —— 演練 v2r6 劇本 P 實得)
    ap_p = os.path.join(dst, 'approval.json')
    if os.path.isfile(ap_p):
        rec = json.load(open(ap_p, encoding='utf-8'))
        rec['MANIFEST sha256'] = sha(man_p)
        json.dump(rec, open(ap_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return dst


def fake_second(base):
    """第二套安裝:目錄 + 假 serve.py(聽演練埠,命令列帶絕對路徑)+ 指向它的排程(演練白名單名)。"""
    sec = os.path.join(base, 'second_install')
    os.makedirs(os.path.join(sec, 'flask_backend'))
    open(os.path.join(sec, 'flask_backend', 'boot.py'), 'w').write('# fake\n')
    open(os.path.join(sec, 'flask_backend', 'serve.py'), 'w', encoding='utf-8').write(
        'import http.server,socketserver,sys\nport=int(sys.argv[1])\n'
        'class H(http.server.BaseHTTPRequestHandler):\n    def do_GET(self):\n        self.send_response(200);self.end_headers();self.wfile.write(b"second")\n'
        'socketserver.TCPServer(("127.0.0.1",port),H).serve_forever()\n')
    p = subprocess.Popen([sys.executable, os.path.join(sec, 'flask_backend', 'serve.py'), str(PORT)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    mine(p.pid, '假第二套服務 %s' % sec)
    subprocess.run(['schtasks', '/create', '/tn', 'atlas_pack_drill_second_install', '/tr',
                    '"%s" "%s" run' % (sys.executable, os.path.join(sec, 'flask_backend', 'boot.py')),
                    '/sc', 'once', '/st', '23:59', '/f'], capture_output=True)
    return sec, p


def api_reads_spec(site, port=PORT):
    """在演練庫建一個臨時 manager,真 HTTP 登入後打編輯頁 API:不得回 err.spec.unreadable。回 (ok, detail)。"""
    fb = os.path.join(site, 'flask_backend')
    code = ('import os,sys;sys.path.insert(0,os.getcwd());os.environ["ATLAS_DB"]=os.path.join(os.getcwd(),"data","atlas.db");'
            'import database as d;print(d.create_user("drill_mgr","演練","manager","Drill-2026-only"))')
    subprocess.run([sys.executable, '-c', code], cwd=fb, capture_output=True)
    c = sqlite3.connect(os.path.join(fb, 'data', 'atlas.db'))
    mid = (c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(*) DESC LIMIT 1').fetchone() or [None])[0]
    c.close()
    import http.cookiejar
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        op.open(urllib.request.Request('http://127.0.0.1:%d/api/login' % port, data=json.dumps({'username': 'drill_mgr', 'password': 'Drill-2026-only'}).encode(),
                                       headers={'Content-Type': 'application/json'}), timeout=30)
        j = json.loads(op.open('http://127.0.0.1:%d/api/model/%s/ie?eolr=120&segment=cutting' % (port, mid), timeout=60).read().decode('utf-8'))
    except Exception as e:                                           # noqa: BLE001
        return False, 'HTTP 例外 %r' % (e,)
    return j.get('error_key') != 'err.spec.unreadable' and j.get('ok') is not False, 'ok=%s error_key=%s spec_error=%s' % (j.get('ok'), j.get('error_key'), j.get('spec_error'))


def reset():
    kill_site_watchdogs()                     # 先殺看門狗,否則它會把剛殺掉的服務又拉起來(演練 v2 第一輪實得)
    kill_port()
    kill_site_watchdogs()
    kill_port()
    del_tasks()
    # ★跨段:清演練埠上的任何監聽者 + 任何演練目錄的看門狗/服務(不限本段目錄),連續 3 次確認乾淨(v2r3 劇本 F 紅的教訓)
    CLEAN['ok'], CLEAN['snap'], _k = drill_ports.clean(PORT, say=lambda m: print('  ' + m))


def no_spec(dst, man):
    os.remove(os.path.join(dst, 'spec', 'IE_spec_Jim.xlsx'))
    man['files'].pop('spec/IE_spec_Jim.xlsx', None)


def scenario_s(pack, tag):
    site, cfg = make_site('%s_site' % tag)
    env = site_env(cfg)
    sec, proc = fake_second(os.path.join(BASE, tag + '_sec'))
    up = wait_alive(budget=20)
    dep, s0 = code_state(site, NEW_PACK)
    db0 = fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db'))
    rc, out, dt = click(make_folder(pack, '%s_folder' % tag), env)
    open(os.path.join(BASE, '%s_out.txt' % tag), 'w', encoding='utf-8').write(out)
    dep, s1 = code_state(site, NEW_PACK)
    stopped2 = '停在第 2 步' in out and site in out and sec in out
    untouched = dep.snapshot_diff(s0, s1) == [] and fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db')) == db0 and proc.poll() is None
    try:
        proc.kill()
    except Exception:                                        # noqa: BLE001
        pass
    reset()
    return up, stopped2, untouched, out


def scenario_p(pack, tag):
    site, cfg = make_site('%s_site' % tag)
    env = site_env(cfg)
    start_site(site, env)
    dep, s0 = code_state(site, NEW_PACK)
    db0, a0 = fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db')), alive()
    rc, out, dt = click(make_folder(pack, '%s_folder' % tag), env)
    open(os.path.join(BASE, '%s_out.txt' % tag), 'w', encoding='utf-8').write(out)
    dep, s1 = code_state(site, NEW_PACK)
    stop_spec = '停在第 3 步' in out and '5b. 規格來源' in out and 'spec/IE_spec_Jim.xlsx' in out
    restored = '已還原到按下去之前' in out and dep.snapshot_diff(s0, s1) == [] and fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db'))[:3] == db0[:3] and alive() == a0
    reset()
    return stop_spec, restored, out


def seg_pre():
    print('\n── 前提 ──')
    ck('前提 P1 無 git:去掉 git 的 PATH 上找不到 git', shutil.which('git', path=nogit_path()) is None, shutil.which('git', path=nogit_path()))
    ck('前提 P2 新包帶規格檔 spec/IE_spec_Jim.xlsx 且 MANIFEST 有記', os.path.isfile(os.path.join(NEW_PACK, 'spec', 'IE_spec_Jim.xlsx'))
       and 'spec/IE_spec_Jim.xlsx' in json.load(open(os.path.join(NEW_PACK, 'MANIFEST.json'), encoding='utf-8'))['files'])
    ck('前提 P3 舊包與舊樹存在(鏡像 129 現場的舊碼)', os.path.isdir(OLD_TREE), OLD_TREE)


def seg_n():
    print('\n── 劇本 N:正常(無 git 機器;資料夾帶中樞確認檔 = 現場正在服務的那一套,同 129 形態)──')
    site, cfg = make_site('N_site')
    env = site_env(cfg)
    ck('N0 前提:現場沒有 .git、舊服務在演練埠起得來', not os.path.exists(os.path.join(site, '.git')) and start_site(site, env))
    fold = make_folder(NEW_PACK, 'N_folder', confirm_root=site)
    ck('N0b 前提:一鍵安裝資料夾帶 安裝目標確認.json 且列在雜湊清單', os.path.isfile(os.path.join(fold, '安裝目標確認.json'))
       and '安裝目標確認.json' in open(os.path.join(fold, '雜湊清單.txt'), encoding='utf-8-sig').read())
    rc, out, dt = click(fold, env)
    open(os.path.join(BASE, 'N_out.txt'), 'w', encoding='utf-8').write(out)
    ck('N1 一鍵安裝 exit 0、印「安裝成功」(%.0f 秒)' % dt, rc == 0 and '安裝成功' in out, (rc, out[-800:]))
    ck('N1b 第 2 步採用了中樞確認檔(印「中樞確認檔」與「中樞確認檔指定」)', '中樞確認檔:' in out and '中樞確認檔指定' in out, re.findall(r'.*確認檔.*', out)[:3])
    ck('N2 全程沒有 git:輸出無 FileNotFoundError / git 呼叫字樣', 'FileNotFoundError' not in out and 'git rev-parse' not in out and 'git status' not in out, re.findall(r'.*FileNotFound.*', out)[:2])
    dep, snap = code_state(site, NEW_PACK)
    man = json.load(open(os.path.join(NEW_PACK, 'MANIFEST.json'), encoding='utf-8'))
    bad = [p for p in dep.tree_paths(man) if not dep.installed_ok(os.path.join(site, *p.split('/')), man['files']['tree/' + p])]
    ck('N3 現場程式樹逐檔 == 本包 MANIFEST(%d 檔)' % len(dep.tree_paths(man)), not bad, bad[:3])
    ck('N4 規格檔就位(<根>\\spec\\IE_spec_Jim.xlsx == 包內)且主鏈 5b-3/5b-4 兩次驗證都過',
       os.path.isfile(os.path.join(site, 'spec', 'IE_spec_Jim.xlsx')) and sha(os.path.join(site, 'spec', 'IE_spec_Jim.xlsx')) == man['files']['spec/IE_spec_Jim.xlsx']
       and '[OK] 5b-3' in out and '[OK] 5b-4' in out, re.findall(r'.*5b-[34].*', out)[:2])
    ck('N5 開機自啟已註冊並 /query 逐欄驗過(演練 seam)、本機自啟點清單有印', '[OK] B-2' in out and 'A. 本機自啟點清單' in out, re.findall(r'.*B-[12].*', out)[:3])
    ck('N6 七項內容指標(換庫後、服務起來後)逐項相同、服務 200', '七項仍逐項相同' in out and alive(), re.findall(r'.*七項.*', out)[-2:])
    # 換一個啟動器:停掉 → 用 start.bat 起(不帶規格變數)→ 編輯頁仍讀得到規格
    reset()
    env2 = {k: v for k, v in env.items() if k != 'ATLAS_IE_SPEC_XLSX'}
    ok_up = start_site(site, env2)
    okr, det = api_reads_spec(site) if ok_up else (False, '起不來')
    ck('N7 換用 start.bat 起服務(不帶 ATLAS_IE_SPEC_XLSX)→ 編輯頁讀得到規格(不是「規格來源讀不到」)', ok_up and okr, det)


def seg_f():
    print('\n── 劇本 F:第 4 步失敗必須還原(不得出現「不明」)──')
    site, cfg = make_site('F_site')
    env = site_env(cfg, {'ONECLICK_SIM_FAIL': 'swap'})
    start_site(site, env)
    dep, snap0 = code_state(site, NEW_PACK)
    db0, alive0 = fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db')), alive()
    rc, out, dt = click(make_folder(NEW_PACK, 'F_folder'), env)
    open(os.path.join(BASE, 'F_out.txt'), 'w', encoding='utf-8').write(out)
    dep, snap1 = code_state(site, NEW_PACK)
    ck('F1 停在第 4 步、印「已還原到按下去之前」、沒有「不明」', '停在第 4 步' in out and '已還原到按下去之前' in out and '不明' not in out, out[-600:])
    ck('F2 三項真的回到進場前:程式碼逐檔雜湊、DB 指紋、服務存活', dep.snapshot_diff(snap0, snap1) == []
       and fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db'))[:3] == db0[:3] and alive() == alive0,
       (len(dep.snapshot_diff(snap0, snap1)), fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db')), db0, alive(), alive0))


def seg_s():
    print('\n── 劇本 S:機器上有第二套安裝(正在服務的是它)──')
    up, stopped2, untouched, out = scenario_s(NEW_PACK, 'S')
    ck('S0 前提:假第二套在演練埠服務中(命令列帶絕對路徑)、指向它的排程已建', up)
    ck('S1 停在第 2 步、兩套路徑都印出(偵測結果與包內預設不一致 / 多套)', stopped2, out[-700:])
    ck('S2 什麼都沒動:現場程式碼逐檔雜湊、DB 指紋不變,第二套的服務仍在跑', untouched)


def seg_p():
    print('\n── 劇本 P:現場沒有規格檔(包不帶、環境沒有 ATLAS_IE_SPEC_XLSX)──')
    stop_spec, restored, out = scenario_p(pack_variant(NEW_PACK, 'pack_nospec', no_spec), 'P')
    ck('P1 停在安裝鏈的規格來源那一步(第 3 步)並指名缺 spec/IE_spec_Jim.xlsx', stop_spec, re.findall(r'.*5b.*', out)[:3] or out[-500:])
    ck('P2 自動還原:印「已還原」,程式碼 / DB / 服務回到進場前', restored, out[-500:])


def tree_files(d):
    out = {}
    for dp, dn, fn in os.walk(d):
        for f in fn:
            out[os.path.relpath(os.path.join(dp, f), d)] = sha(os.path.join(dp, f))
    return out


def seg_s2():
    print('\n── 劇本 S2:清除舊安裝(第九項;第二套安裝 + 舊排程 + 舊安裝包 + 舊環境變數 + 備份目錄)──')
    import winreg
    site, cfg = make_site('S2_site')
    old = os.path.join(BASE, 'S2_old')                               # 鏡像 C:\SmartPN:app(舊安裝)+ python(自帶直譯器)
    shutil.copytree(os.path.join(OLD_TREE, 'flask_backend'), os.path.join(old, 'app', 'flask_backend'),
                    ignore=shutil.ignore_patterns('data', '__pycache__'))
    os.makedirs(os.path.join(old, 'python'))
    shutil.copyfile(sys.executable, os.path.join(old, 'python', 'python.exe'))
    pk = os.path.join(BASE, 'S2_desktop', 'SmartPN_Install_129')
    os.makedirs(os.path.join(pk, '安裝包_old'))
    open(os.path.join(pk, '安裝包_old', 'MANIFEST.json'), 'w').write('{}')
    subprocess.run(['schtasks', '/create', '/tn', 'atlas_pack_drill_old_server', '/tr',
                    '"%s" "%s" run' % (os.path.join(old, 'python', 'python.exe'), os.path.join(old, 'app', 'flask_backend', 'boot.py')),
                    '/sc', 'once', '/st', '23:59', '/f'], capture_output=True)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, OLD_ENV, 0, winreg.REG_SZ, os.path.join(old, 'app', 'spec', 'IE_spec_Jim.xlsx'))
    c = json.load(open(cfg, encoding='utf-8'))
    c['cleanup'] = {'old_dirs': [{'path': old, 'install_root': os.path.join(old, 'app')}],
                    'old_tasks': ['atlas_pack_drill_old_server', 'atlas_pack_drill_no_such_task'],
                    'old_pack_dirs': [pk], 'old_env_names': [OLD_ENV]}
    json.dump(c, open(cfg, 'w', encoding='utf-8'), ensure_ascii=False)
    env = site_env(cfg)
    bkd = [env['ATLAS_BK_LOCAL'], env['ATLAS_BK_HUB'], env['ATLAS_BK_ACER']]
    for i, d in enumerate(bkd):                                       # 備份目錄先放舊備份(要一個不少)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'atlas_129_20261001_000000_old%d.zip' % i), 'wb').write(os.urandom(2048))
    up = start_site(site, env)
    task_ok = subprocess.run(['schtasks', '/query', '/tn', 'atlas_pack_drill_old_server'], capture_output=True).returncode == 0
    ck('S2-0 前提:新套在服務、舊安裝(含自帶 python)/ 舊排程 / 舊安裝包 / 舊環境變數 / 三地舊備份都建出來',
       up and os.path.isfile(os.path.join(old, 'app', 'flask_backend', 'serve.py')) and task_ok and os.path.isdir(pk) and all(os.listdir(d) for d in bkd))
    bk0 = {d: tree_files(d) for d in bkd}
    fold = make_folder(NEW_PACK, 'S2_folder', confirm_root=site)
    rc, out, dt = click(fold, env)
    open(os.path.join(BASE, 'S2_out.txt'), 'w', encoding='utf-8').write(out)
    ck('S2-1 一鍵安裝 exit 0、印「安裝成功」與「舊安裝已清除」(%.0f 秒)' % dt, rc == 0 and '安裝成功' in out and '舊安裝已清除' in out,
       (rc, re.findall(r'.*第 5b 步結果.*', out), out[-600:]))
    ck('S2-2 第 5b 步:備份四項都過、印出將要刪除的清單(4 項)、逐項刪、逐項複查',
       all(re.search(r'備份驗證%s .*:\[OK\]' % n, out) for n in '①②③④') and '將要刪除的清單(4 項)' in out
       and out.count('已不存在:[OK]') == 4, re.findall(r'.*(?:備份驗證|將要刪除|已不存在).*', out)[:10])
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
            winreg.QueryValueEx(k, OLD_ENV)
            env_gone = False
    except OSError:
        env_gone = True
    task_gone = subprocess.run(['schtasks', '/query', '/tn', 'atlas_pack_drill_old_server'], capture_output=True).returncode != 0
    ck('S2-3 舊的全不見:舊目錄(含自帶 python)、舊安裝包資料夾、舊排程、舊環境變數', not os.path.exists(old) and not os.path.exists(pk) and task_gone and env_gone,
       (os.path.exists(old), os.path.exists(pk), task_gone, env_gone))
    lost = [os.path.join(d, f) for d in bkd for f, h in bk0[d].items() if tree_files(d).get(f) != h]
    zips = [d for d in bkd if any(f.startswith('舊安裝清除前備份_') and f.endswith('.zip') for f in os.listdir(d))]
    ck('S2-4 備份一個不少:三地原有每個備份檔仍在且 sha256 不變,三地各多一份清除前備份', not lost and len(zips) == 3, (lost[:3], zips))
    wl = re.findall(r'.*白名單 .*仍在且雜湊不變:.*', out)
    ck('S2-5 白名單雜湊不變:第 5 步每一條白名單都是 [OK](且至少驗了備份目錄、本次安裝目標、一鍵安裝資料夾)',
       wl and all('[OK]' in x for x in wl) and any('本次安裝目標' in x for x in wl) and any('一鍵安裝資料夾' in x for x in wl)
       and sum('備份目錄' in x for x in wl) >= 3, wl[:8])
    ck('S2-6 清完之後新套仍在服務', alive())


NOT_APPROVED_MSG = '這一版尚未經 Jim 驗收,不得裝到正式機。請先完成驗收。'


def bk_files(env):
    return sorted(os.path.join(dp, f) for k in ('ATLAS_BK_LOCAL', 'ATLAS_BK_HUB', 'ATLAS_BK_ACER', 'ATLAS_BACKUP_SHARE')
                  for dp, dn, fn in os.walk(env[k]) for f in fn)


def scenario_a(tag, mutate=None):
    """未核准的資料夾按下去:回 (rc, out, 什麼都沒動?, 起始狀態, site, env, fold)。"""
    site, cfg = make_site('%s_site' % tag)
    env = site_env(cfg)
    up = start_site(site, env)
    dep, s0 = code_state(site, NEW_PACK)
    db0, bk0 = fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db')), bk_files(env)
    fold = make_folder(NEW_PACK, '%s_folder' % tag, confirm_root=site, approved=False, mutate_oneclick=mutate)
    rc, out, dt = click(fold, env)
    open(os.path.join(BASE, '%s_out.txt' % tag), 'w', encoding='utf-8').write(out)
    dep, s1 = code_state(site, NEW_PACK)
    untouched = (dep.snapshot_diff(s0, s1) == [] and fp(os.path.join(site, 'flask_backend', 'data', 'atlas.db')) == db0 and alive()
                 and bk_files(env) == bk0 and not [f for f in os.listdir(fold) if f.startswith(('主鏈紀錄_', '進場前庫備份_'))])
    stopped0 = rc == 10 and NOT_APPROVED_MSG in out and '停在第 0 步' in out and '[第 1/6 步]' not in out
    return up, rc, out, stopped0, untouched, site, env, fold


def seg_a():
    print('\n── 劇本 A:核可狀態(第十項:未核准的版本不得上正式機)──')
    up, rc, out, stopped0, untouched, site, env, fold = scenario_a('A')
    rec = json.load(open(os.path.join(fold, '安裝包_drill', 'approval.json'), encoding='utf-8'))
    ck('A0 前提:舊服務在演練埠服務中、資料夾裡的包 approval.json 狀態 = 未核准、沒有 首裝例外.txt',
       up and rec.get('狀態') == '未核准' and not os.path.exists(os.path.join(fold, '首裝例外.txt')), rec)
    ck('A1 未核准 → exit 10、停在第 0 步、印「%s」、沒進第 1 步' % NOT_APPROVED_MSG, stopped0, (rc, out[-600:]))
    ck('A2 什麼都沒動:程式碼逐檔雜湊、DB 指紋、服務存活、三地備份目錄、沒有主鏈紀錄/進場前庫備份', untouched)
    approve(fold)
    rc2, out2, dt = click(fold, env)
    open(os.path.join(BASE, 'A_approved_out.txt'), 'w', encoding='utf-8').write(out2)
    ck('A3 同一包經 approve_pack 核准(雜湊清單重算)後 → 第 0 步放行、exit 0、安裝成功(%.0f 秒)' % dt,
       rc2 == 0 and '[OK] 已核准' in out2 and '安裝成功' in out2 and alive(), (rc2, re.findall(r'.*(?:已核准|未核准|停在).*', out2)[:4], out2[-500:]))


def seg_ra():
    print('\n── 紅向 RA:一鍵安裝第 0 步核可檢查拿掉 ──')

    mech = {'err': None}

    def drop_gate(p):
        t = open(p, encoding='utf-8').read()
        try:   # 紅向框架機制層:錨點恰好一處(原本 replace + assert t2 != t 擋不住「多處」)
            t2 = RF.replace_once(t, RA_ANCHOR, '        pass                                   # 紅向 RA:核可檢查拿掉\n')
        except RF.RedInvalid as ex:
            mech['err'], t2 = str(ex), t
        open(p, 'w', encoding='utf-8').write(t2)

    def a_row(stopped0_, rc_, out_):
        return [('A1-stop0', stopped0_, [rc_, NOT_APPROVED_MSG in out_, '停在第 0 步' in out_, '[第 1/6 步]' in out_])]
    # 正向那一輪(紅向框架補):同一劇本 A、沒動一鍵安裝 → 未核准必須停在第 0 步
    _u, rc0, out0, stopped00, _un, _s, _e, _f = scenario_a('RA_base')
    reset()
    up, rc, out, stopped0, untouched, site, env, fold = scenario_a('RA', mutate=drop_gate)
    ck('RA 拿掉核可檢查 → 未核准的包裝得進去(「停在第 0 步」必須不成立,且 exit 0 安裝成功)', up and not stopped0 and rc == 0 and '安裝成功' in out,
       (rc, out[-300:]))
    rf_verdict('RA 第 0 步核可檢查拿掉', 'A1-stop0', a_row(stopped00, rc0, out0), a_row(stopped0, rc, out), mech['err'])


def seg_rn():
    print('\n── 紅向 RN:舊包(git 版主鏈)在 129 形態(有 .git、沒有 git)──')
    def chain(pack, tag):
        site, cfg = make_site('%s_site' % tag, with_git_dir=True)
        env = site_env(cfg)
        start_site(site, env)
        r = subprocess.Popen([sys.executable, os.path.join(pack, '_pack_main.py'), '--root', site, '--port', str(PORT),
                              '--log', os.path.join(BASE, '%s_chain.log' % tag)], cwd=pack, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             encoding='utf-8', errors='replace')
        mine(r.pid, '主鏈 _pack_main.py(%s)' % tag)
        r.stdout, r.stderr = r.communicate(timeout=900)
        return r

    def rn_row(r_):
        o = r_.stdout + r_.stderr
        return [('RN-chain-ok', r_.returncode == 0, [r_.returncode, 'FileNotFoundError' in o])]
    # 紅向框架機制層:「把舊版放回去」必須真的放回不同的東西 —— 舊包主鏈不在、或與新包逐位元相同 = 破壞沒下成功
    mech = None
    try:
        if open(os.path.join(OLD_PACK, '_pack_main.py'), 'rb').read() == open(os.path.join(NEW_PACK, '_pack_main.py'), 'rb').read() and \
                open(os.path.join(OLD_PACK, '_deploy_129.py'), 'rb').read() == open(os.path.join(NEW_PACK, '_deploy_129.py'), 'rb').read():
            mech = '破壞沒下成功:舊包與新包的 _pack_main.py / _deploy_129.py 逐位元相同'
    except OSError as ex:
        mech = '破壞沒下成功:舊包或新包的主鏈檔讀不到(%s)' % ex
    # 正向那一輪(紅向框架補):同一個 129 形態(有 .git、沒 git),新包主鏈必須跑得完(exit 0)
    r0 = chain(NEW_PACK, 'RN_base')
    reset()
    r = chain(OLD_PACK, 'RN') if not mech else r0
    ck('RN 舊主鏈在無 git 機器上必須失敗(exit ≠ 0,且是找不到 git 那一類)', r.returncode != 0 and ('FileNotFoundError' in (r.stdout + r.stderr) or 'git' in (r.stdout + r.stderr)),
       (r.returncode, (r.stdout + r.stderr)[-400:]))
    rf_verdict('RN 舊包(git 版主鏈)放回去', 'RN-chain-ok', rn_row(r0), [] if mech else rn_row(r), mech)


def seg_rs():
    print('\n── 紅向 RS:偵測換成「永遠用預設路徑」(寫死)──')

    mech = {'err': None}

    def hardcode(dst, man):
        p = os.path.join(dst, '_site_detect.py')
        t = open(p, encoding='utf-8').read()
        try:   # 紅向框架機制層:原本的 decide 必須恰好一個(改名讓開),寫死版才是唯一的 decide
            t = RF.replace_once(t, RS_ANCHOR, '\ndef _decide_before_rs(')
        except RF.RedInvalid as ex:
            mech['err'] = str(ex)
        open(p, 'w', encoding='utf-8').write(t + RS_HARDCODE)
        man['files']['_site_detect.py'] = sha(p)

    def s_row(stopped2_, out_):
        return [('S1-stop2', stopped2_, ['停在第 2 步' in out_, '(寫死)' in out_])]
    # 正向那一輪(紅向框架補):同一劇本 S、沒動偵測 → 必須停在第 2 步、兩套都印出
    _u0, stopped20, _un0, out0 = scenario_s(NEW_PACK, 'RS_base')
    up, stopped2, untouched, out = scenario_s(pack_variant(NEW_PACK, 'pack_hardcode', hardcode), 'RS')
    ck('RS 寫死版在劇本 S 下「停在第 2 步、兩套都印出」必須不成立(= 劇本咬得到)', up and not stopped2, out[-300:])
    rf_verdict('RS 偵測寫死成預設路徑', 'S1-stop2', s_row(stopped20, out0), s_row(stopped2, out), mech['err'])


def seg_rp():
    print('\n── 紅向 RP:規格來源那一步拿掉 ──')

    mech = {'err': None}

    def drop_spec_step(dst, man):
        no_spec(dst, man)
        p = os.path.join(dst, '_deploy_129.py')
        s = open(p, encoding='utf-8').read()
        try:   # 紅向框架機制層:錨點恰好一處(原本 replace + assert s2 != s 擋不住「多處」)
            s2 = RF.replace_once(s, RP_ANCHOR, 'self.stop_before_swap, self.bridge, self.first_update,')
        except RF.RedInvalid as ex:
            mech['err'], s2 = str(ex), s
        open(p, 'w', encoding='utf-8').write(s2)
        man['files']['_deploy_129.py'] = sha(p)

    def p_row(stop_spec_, out_):
        return [('P1-stopspec', stop_spec_, ['停在第 3 步' in out_, '5b. 規格來源' in out_, 'spec/IE_spec_Jim.xlsx' in out_])]
    # 正向那一輪(紅向框架補):同一劇本 P(包不帶規格檔)、規格來源那一步還在 → 必須停在規格來源
    stop_spec0, _r0, out0 = scenario_p(pack_variant(NEW_PACK, 'pack_nospec_rpbase', no_spec), 'RP_base')
    stop_spec, restored, out = scenario_p(pack_variant(NEW_PACK, 'pack_nospecstep', drop_spec_step), 'RP')
    ck('RP 拿掉規格來源那一步的包在劇本 P 下「停在規格來源」必須不成立(= 劇本咬得到)', not stop_spec, out[-300:])
    rf_verdict('RP 規格來源那一步拿掉', 'P1-stopspec', p_row(stop_spec0, out0), p_row(stop_spec, out), mech['err'])


# 分段跑(2026-10-15 中樞裁示二):每個劇本一支獨立行程,ATLAS_DRILL_ONLY=<劇本>;由 tools/run_drill_segments.py 依序背景啟動
SEGMENTS = [('前提', seg_pre), ('N', seg_n), ('F', seg_f), ('S', seg_s), ('S2', seg_s2), ('P', seg_p), ('A', seg_a), ('RN', seg_rn), ('RS', seg_rs),
            ('RP', seg_rp), ('RA', seg_ra)]     # 順序照夜間工單第五項:前提/N/F/S/S2/P/核可檢查(A)/RN/RS/RP,紅向 RA 殿後


# ══ AF 修(2026-10-17):沙箱紅向 RS / RA ═══════════════════════════════════════════════════════
# 整套劇本要建真排程、寫使用者層登錄檔、要新包舊包 → 本機跑不了。但:
#   RS 的被測是 _site_detect.decide() 的判定(兩套安裝、沒人在聽 → 必須停手),decide 有 tasks / lst / cfg 注入點;
#   RA 的被測是一鍵安裝 main() 第 0 步(未核准 → exit 10 停在第 0 步),第 0、1 步只讀不寫。
# 沙箱:暫存區自造兩套假安裝 / 最小一鍵安裝資料夾;RA 的雜湊清單故意只放 1 筆 → 就算核可閘被拿掉也一定停在第 1 步,
#   主鏈(_pack_main.py,內容是「被呼叫就 SystemExit」)永遠不會被叫到。不起服務、不建排程、不寫登錄檔、不寫 worktree 外。
_RS_CODE = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import _site_detect as s
a, b = sys.argv[2], sys.argv[3]
d = s.decide(5819, cfg={'default_root': a, 'known_roots': [a, b], '_path': 'AF-sandbox'}, tasks=[], lst=[])
print('RSJSON' + json.dumps({'ok': d['ok'], 'hard': any('(寫死)' in x for x in d['lines']), 'n': len(d['candidates'])}, ensure_ascii=False))
'''


def sb_rs(tmp):
    sites = []
    for nm in ('siteA', 'siteB'):
        p = os.path.join(tmp, nm)
        os.makedirs(os.path.join(p, 'flask_backend'))
        open(os.path.join(p, 'flask_backend', 'serve.py'), 'w', encoding='utf-8').write('# AF sandbox fake install\n')
        sites.append(p)

    def one(tag, mutate):
        d = os.path.join(tmp, 'sd_' + tag)
        os.makedirs(d)
        t = open(os.path.join(ROOT, 'deploy_129', '_site_detect.py'), encoding='utf-8').read()
        mech = None
        if mutate:
            try:
                t = RF.replace_once(t, RS_ANCHOR, '\ndef _decide_before_rs(') + RS_HARDCODE
            except RF.RedInvalid as ex:
                return [], str(ex)
        open(os.path.join(d, '_site_detect.py'), 'w', encoding='utf-8').write(t)
        r = subprocess.run([sys.executable, '-c', _RS_CODE, d] + sites, capture_output=True, encoding='utf-8', errors='replace', timeout=120)
        js = [ln[6:] for ln in (r.stdout or '').splitlines() if ln.startswith('RSJSON')]
        if not js:
            print('    (RS %s 中斷:%s)' % (tag, (r.stderr or '')[-300:]))
            return [], mech
        j = json.loads(js[-1])
        return [('S1-stop2', (not j['ok']) and j['n'] == 2, [j['ok'], j['hard'], j['n']])], mech
    base, _ = one('pos', False)
    red, mech = one('red', True)
    ck('沙箱 RS 正向:兩套安裝、沒人在聽 → decide 停手(ok=False、兩套都列出)', bool(base) and base[0][1], base)
    rf_verdict('RS 偵測寫死成預設路徑', 'S1-stop2', base, red, mech)


def sb_ra(tmp):
    def one(tag, mutate):
        f = os.path.join(tmp, 'ra_' + tag)
        pk = os.path.join(f, '安裝包_sb')
        os.makedirs(pk)
        src = open(os.path.join(ROOT, 'tools', 'oneclick', 'oneclick_install.py'), encoding='utf-8').read()
        mech = None
        if mutate:
            try:
                src = RF.replace_once(src, RA_ANCHOR, '        pass                                   # 紅向 RA:核可檢查拿掉\n')
            except RF.RedInvalid as ex:
                return [], str(ex)
        open(os.path.join(f, 'oneclick_install.py'), 'w', encoding='utf-8').write(src)
        open(os.path.join(pk, '_pack_main.py'), 'w', encoding='utf-8').write('raise SystemExit("AF sandbox: 主鏈不得被呼叫")\n')
        open(os.path.join(pk, 'MANIFEST.json'), 'w', encoding='utf-8').write('{"files": {}}')
        json.dump({'包名': '安裝包_sb', '狀態': '未核准'}, open(os.path.join(pk, 'approval.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        h = hashlib.sha256(open(os.path.join(pk, 'MANIFEST.json'), 'rb').read()).hexdigest()
        open(os.path.join(f, '雜湊清單.txt'), 'w', encoding='utf-8-sig').write('%s  安裝包_sb/MANIFEST.json\n' % h)   # 只 1 筆 → 第 1 步必停
        env = {k: v for k, v in os.environ.items() if not k.startswith(('ATLAS_', 'ONECLICK_'))}
        env.update(ONECLICK_NO_PAUSE='1', PYTHONIOENCODING='utf-8')
        p = subprocess.run([sys.executable, os.path.join(f, 'oneclick_install.py')], cwd=f, capture_output=True, encoding='utf-8',
                           errors='replace', timeout=180, env=env, stdin=subprocess.DEVNULL)
        out = (p.stdout or '') + (p.stderr or '')
        stopped0 = p.returncode == 10 and NOT_APPROVED_MSG in out and '停在第 0 步' in out and '[第 1/6 步]' not in out
        return [('A1-stop0', stopped0, [p.returncode, NOT_APPROVED_MSG in out, '停在第 0 步' in out, '[第 1/6 步]' in out])], mech
    base, _ = one('pos', False)
    red, mech = one('red', True)
    ck('沙箱 RA 正向:未核准 → exit 10、停在第 0 步、沒進第 1 步', bool(base) and base[0][1], base)
    ck('沙箱 RA 安全:紅向那一輪停在第 1 步(主鏈沒被叫到)', bool(red) and red[0][2][0] == 11, red)
    rf_verdict('RA 第 0 步核可檢查拿掉', 'A1-stop0', base, red, mech)


def _rf_static_notes():
    """--redframe-static 用:不起服務、不建排程、不寫登錄檔;只讀事實寫進「未跑」原因,並對 repo 的原始碼預檢錨點(只供參考)。"""
    common = ('沒有沙箱:劇本會建真的 Windows 工作排程(%s;劇本 S/S2 直接 schtasks /create,不經 sched_guard),'
              '劇本 S2 會寫使用者層登錄檔 HKCU\\Environment\\%s;另需 ATLAS_DRILL_PACK=<新包>(%s)與舊包 %s(%s)'
              % ('、'.join(TASKS), OLD_ENV, NEW_PACK or '未設', OLD_PACK, '在' if os.path.isdir(OLD_PACK) else '不在'))
    pre = {}
    for nm, fn, anc in (('RS 偵測寫死成預設路徑', os.path.join(ROOT, 'deploy_129', '_site_detect.py'), RS_ANCHOR),
                        ('RP 規格來源那一步拿掉', os.path.join(ROOT, 'deploy_129', '_deploy_129.py'), RP_ANCHOR),
                        ('RA 第 0 步核可檢查拿掉', os.path.join(ROOT, 'tools', 'oneclick', 'oneclick_install.py'), RA_ANCHOR)):
        k = open(fn, encoding='utf-8').read().count(anc)
        pre[nm] = ';機制層預檢(本 repo 的 %s):錨點出現 %d 次%s' % (os.path.relpath(fn, ROOT), k,
                                                                ('' if k == 1 else ' ★不是恰好 1 次'))
    notes = {name: common + pre.get(name, '') for name, _ in RF_CATALOG}
    notes['RS 偵測寫死成預設路徑'] += (';★寫死版 decide 的參數沒有 resume(現行 decide 有),'
                                     '_pack_main 第 0-0 步以 resume= 呼叫會 TypeError(被它的 except 接住)—— 跑的時候要看翻紅是不是因為這個')
    return notes


def main():
    if '--redframe-sandbox' in sys.argv:
        tmp = tempfile.mkdtemp(prefix='af_v2_')
        try:
            sb_rs(tmp)
            sb_ra(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            try:
                os.rmdir(BASE)
            except OSError:
                pass
        print('紅向框架:' + RF.summary(VERDICTS))
        notes = _rf_static_notes()
        notes['RN 舊包(git 版主鏈)放回去'] += (';(AF 判)被測是「整條主鏈 _pack_main.py 在 129 形態跑完 exit 0」,要真起服務、換碼、註冊排程,'
                                           '沒有只叫單一函式的 seam → 維持未跑')
        notes['RP 規格來源那一步拿掉'] += (';(AF 判)破壞是把 install_spec 從主鏈步驟清單拿掉,只有真跑主鏈才看得到「沒停在規格來源」,'
                                       '單叫 install_spec() 不受這個破壞影響(會變恆等式)→ 維持未跑')
        rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', notes)
        bad = [n for n, ok in RES if not ok]
        return 0 if VERDICTS and all(v.counted for v in VERDICTS) and not bad else 1
    if '--redframe-static' in sys.argv:
        print('紅向框架:' + RF.summary(VERDICTS))
        rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', _rf_static_notes())
        try:
            os.rmdir(BASE)               # 匯入時 mkdtemp 建的空目錄,靜態模式用不到,收掉
        except OSError:
            pass
        return 0
    rc = 2
    try:
        rc = _main_body()
    finally:
        print('紅向框架:' + RF.summary(VERDICTS))
        rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '本段沒跑到(分段跑時不是這一段,或前提不成立提早結束、中途中斷)', keep_prev=True)
    if VERDICTS and not all(v.counted for v in VERDICTS):
        rc = rc or 1
    return rc


def _main_body():
    if os.environ.get('ATLAS_DRILL') != '1' or not NEW_PACK or not os.path.isdir(NEW_PACK):
        print('[X] 需 ATLAS_DRILL=1 與 ATLAS_DRILL_PACK=<新包目錄>')
        return 2
    only = os.environ.get('ATLAS_DRILL_ONLY') or ''
    names = [n for n, _ in SEGMENTS]
    if only and only not in names:
        print('[X] ATLAS_DRILL_ONLY=%s 不是劇本名(可用:%s)' % (only, '、'.join(names)))
        return 2
    print('演練目錄:%s' % BASE)
    print('新包:%s\n舊包:%s\n劇本:%s' % (NEW_PACK, OLD_PACK, only or '全部'))
    mine(os.getpid(), '演練本體(%s)' % (only or '全部'))
    # ★啟動前:演練埠必須已經乾淨(無人聽、沒有任何演練埠看門狗/服務);不乾淨就停手、印出是誰,不得自己殺掉硬跑
    s0 = drill_ports.snapshot(PORT)
    if not s0['clean']:
        print('[X] 演練埠 %d 啟動前不乾淨 → 本劇本不跑(不殺、不硬跑):' % PORT)
        print('\n'.join(drill_ports.describe(s0)))
        return 2
    del_tasks()
    if only != '前提' and shutil.which('git', path=nogit_path()) is not None:   # 每個劇本都先守住「無 git」前提
        # 紅向框架改造:原本前提不成立就整段不跑;改成記一條紅、照跑,紅向由框架逐條判
        ck('前提 無 git:去掉 git 的 PATH 上找不到 git', False, shutil.which('git', path=nogit_path()))
    try:
        for n, fn in SEGMENTS:
            if not only or n == only:
                fn()
                reset()
    finally:
        reset()
    ck('收尾 演練埠清乾淨:無人聽、沒有任何演練埠看門狗/服務(連續 3 次確認)', CLEAN['ok'] and CLEAN['snap']['clean'],
       '\n'.join(drill_ports.describe(CLEAN['snap'])) if CLEAN['snap'] else '沒有清除結果')
    n_ok = sum(1 for _, ok in RES if ok)
    if not RES:
        print('[X] 本劇本一項都沒驗到')
        return 1
    print('\n' + '=' * 60)
    print('安裝演練 v2【%s】:共 %d 項,通過 %d,不合 %d;drill_exit=%d' % (only or '全部', len(RES), n_ok, len(RES) - n_ok, 0 if n_ok == len(RES) else 1))
    print('演練目錄(含各劇本完整輸出 *_out.txt):%s' % BASE)
    return 0 if n_ok == len(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
