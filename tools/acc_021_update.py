# -*- coding: utf-8 -*-
r"""往來 021 第二、三項 · 更新鍵沙盒驗收(2-18 第四節 (a)~(f)、2-24 第七節 (b)~(f)、2-18 條 15/16 的 P-1~P-4)。

沙盒:複製目前程式到臨時樹、臨時庫、臨時埠,serve 模式;更新來源 = 本機 UNC(\\127.0.0.1\D$\…\DC\9_待刪\…),
  不碰 5140、不碰 129、不碰任何共享資料夾。跑完全部刪掉(--keep 保留)。
  U1  成功路徑:(a) 畫面讀得到「下載更新檔」那一步、(b) 暫存副本雜湊 = 來源、(c) 成功後暫存刪乾淨、
      2-24 (b) 停站期間備援頁顯示「目前步驟:…」、維護旗標在換版期間存在、結束後不在
  U2  2-24 (d):沙盒看門狗(watchdog.py,間隔 3 秒)在換版期間不重啟(維護模式);更新後還活著;停掉服務它要能拉起來
  U3  2-24 (e):維護旗標過了最長時限 ⇒ 看門狗自己解除、恢復接管
  P1  預檢會擋:暫存目錄拒絕寫入(icacls deny)→ 不開始更新、E-UPD-06「需要系統管理員權限才能更新」、版本不變、沒做備份
  P2  中途被擋會回滾:換程式時一個檔被鎖住(另一個行程以只准讀的方式開著)→ 停在換程式、E-UPD-07、回滾、
      服務可用、批次是舊批次、筆數不變(2-24 (f))、畫面訊息有錯誤編號
  P3  P1、P2 的日誌有:哪一步、作業系統原始錯誤(winerror)、執行身分
  P4  更新流程檔案全掃:沒有任何提權呼叫(runas / ShellExecute runas / -Verb RunAs / UAC)、沒有「從共享執行 first_boot」那條退路
  紅向:RP1 把預檢拿掉 → P1 翻紅;RP2 換程式遇到權限錯誤改成「繼續往下做」→ P2 翻紅
用法:python tools\acc_021_update.py [--keep] [--only U1,P1,...]"""
import ctypes
import glob
import hashlib
import http.cookiejar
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
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNC_BASE = r'\\127.0.0.1\D$\smartpn-datacenter\DC\9_待刪'
LOCAL_BASE = r'D:\smartpn-datacenter\DC\9_待刪'
RES = []
OBS = {}
CUR = {'pack': None}
import secrets as _secrets
PW = 'Acc-' + _secrets.token_urlsafe(18) + '-9x'   # 沙盒臨時帳號的密碼:每次執行當場隨機產生,只在記憶體(022 第零節第 7 條:不把密碼寫進任何檔案)


def ck(fid, name, ok, got=''):
    RES.append((fid, bool(ok)))
    OBS[fid] = got
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:700]))
    sys.stdout.flush()


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def listening(port):
    s = socket.socket(); s.settimeout(0.8)
    try:
        return s.connect_ex(('127.0.0.1', port)) == 0
    finally:
        s.close()


def get(url, timeout=10):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')
    except Exception as e:
        return None, str(e)


def health(port):
    st, t = get('http://127.0.0.1:%d/api/health' % port)
    try:
        return json.loads(t) if st == 200 else None
    except Exception:
        return None


def wait_health(port, budget=90):
    t0 = time.time()
    while time.time() - t0 < budget:
        h = health(port)
        if h and h.get('ok'):
            return h
        time.sleep(1)
    return None


class Sess:
    def __init__(self, base):
        self.base = base
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, path, body=None, timeout=30):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, headers={'Content-Type': 'application/json'},
                                     method='POST' if body is not None else 'GET')
        try:
            with self.op.open(req, timeout=timeout) as r:
                t = r.read().decode('utf-8', 'replace')
                return r.status, (json.loads(t) if t[:1] in '{[' else t)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode('utf-8', 'replace')
        except Exception as e:
            return None, str(e)


def counts(dbp):
    c = sqlite3.connect(dbp, timeout=30)
    try:
        return {t: c.execute('select count(*) from "%s"' % t).fetchone()[0]
                for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall()
                # 產品 rowcount_ignore 四張 + 本腳本自己造成的兩張:account_log(每次 run_update 都重新登入)、error_log(停站期間畫面輪詢連不上)
                #   產品自己的「核對資料筆數」是在停站那一刻比,不受這兩張影響;本腳本是跨整次更新比,所以這兩張另外印出來給人看,不進判準
                if t not in ('activity_log', 'system_log', 'sessions', 'login_attempts', 'account_log', 'error_log')}
    finally:
        c.close()


def counts_all(dbp):
    c = sqlite3.connect(dbp, timeout=30)
    try:
        return {t: c.execute('select count(*) from "%s"' % t).fetchone()[0]
                for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall()}
    finally:
        c.close()


def all_diff(dbp):
    a = counts_all(dbp); b = CUR.get('all_b') or {}
    return {t: (b.get(t), a.get(t)) for t in set(a) | set(b) if a.get(t) != b.get(t)}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def kill(pid):
    subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True, creationflags=0x08000000)


def pids_with(substr):
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                        "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | ForEach-Object { '' + $_.ProcessId + '|' + $_.CommandLine }"],
                       capture_output=True, timeout=60, creationflags=0x08000000)
    out = []
    for l in (r.stdout or b'').decode('utf-8', 'replace').splitlines():
        if '|' in l and substr.lower() in l.lower():
            try:
                out.append(int(l.split('|', 1)[0]))
            except ValueError:
                pass
    return out


def lock_read_only(path):
    """以「別人只准讀」的方式開著這個檔(模擬安全軟體 / 別的程式鎖住)。回 handle;close_handle() 放掉。"""
    k = ctypes.windll.kernel32
    k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(ctypes.c_wchar_p(path), 0x80000000, 0x00000001, None, 3, 0x80, None)   # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING
    if h in (None, ctypes.c_void_p(-1).value):
        raise OSError('鎖檔失敗:%s' % path)
    return h


def close_handle(h):
    ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h))


def main():
    keep = '--keep' in sys.argv
    only = None
    if '--only' in sys.argv:
        only = set(sys.argv[sys.argv.index('--only') + 1].split(','))
    tag = 'acc021_%d' % os.getpid()
    tmp = tempfile.mkdtemp(prefix=tag + '_', dir=LOCAL_BASE)       # 00_中樞必讀:沙盒副本一律建在 DC 的 9_待刪
    tree = os.path.join(tmp, 'tree'); be = os.path.join(tree, 'flask_backend'); data = os.path.join(be, 'data')
    os.makedirs(data)
    src_be = os.path.join(ROOT, 'flask_backend')
    for f in os.listdir(src_be):
        p = os.path.join(src_be, f)
        if os.path.isfile(p) and os.path.splitext(f)[1] in ('.py', '.json', '.sql', '.txt'):
            shutil.copy2(p, be)
    for f in os.listdir(ROOT):
        p = os.path.join(ROOT, f)
        if os.path.isfile(p) and os.path.splitext(f)[1] in ('.html', '.js', '.py') and not f.startswith(('_', 'test_', 'sim', 's14', 'uat')):
            shutil.copy2(p, tree)
    dbp = os.path.join(data, 'acc.db'); port = free_port(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=dbp, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
               ATLAS_UPDATE_MODE='serve', ATLAS_BACKUP_SHARE=os.path.join(tmp, 'fake_share'),
               ATLAS_WATCHDOG_INTERVAL='3', ATLAS_WATCHDOG_MAX_FAILS='50')
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    seed = ("import os,sys,sqlite3\nsys.path.insert(0,%r)\nimport database as db, migrate\ndb.init_db()\n"
            "c=sqlite3.connect(%r); migrate.apply_all(c, verbose=False); c.commit(); c.close()\n"
            "db.create_user('mgr','經理','manager',os.environ['ACC_PW'])\nprint('SEED_OK')\n") % (be, dbp)
    r = subprocess.run([sys.executable, '-c', seed], cwd=be, env=dict(env, ACC_PW=PW), capture_output=True, timeout=300)
    ck('S0', '沙盒臨時樹與臨時庫建好', b'SEED_OK' in r.stdout, (r.stdout + r.stderr)[-400:])
    if b'SEED_OK' not in r.stdout:
        return 1
    upd_local = os.path.join(LOCAL_BASE, '更新來源_' + tag); os.makedirs(upd_local)
    upd_unc = os.path.join(UNC_BASE, '更新來源_' + tag)
    ck('S0b', '更新來源是 UNC 且讀得到(本機迴路,不是任何共享資料夾)', os.path.isdir(upd_unc), upd_unc)
    json.dump({'unc': upd_unc}, open(os.path.join(be, 'update_source.json'), 'w', encoding='utf-8'))
    sj = os.path.join(be, 'update_settings.json'); c0 = json.load(open(sj, encoding='utf-8'))
    c0['countdown_s'] = 2; c0['est_minutes'] = 1
    json.dump(c0, open(sj, 'w', encoding='utf-8'))
    svc = {'p': None}
    logf = open(os.path.join(tmp, 'svc.log'), 'ab')
    sys.path.insert(0, src_be)
    import version_info as vi
    started = []                                         # 本腳本起的行程(收尾全殺)

    def start_service():
        svc['p'] = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=be, env=env, stdout=logf, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, creationflags=0x08000000)
        started.append(svc['p'].pid)
        return wait_health(port, 90)

    def make_pack(n, name, extra=None, fill=0):
        for old in glob.glob(os.path.join(upd_local, '第*批_*')):    # 共享裡只留這一包(下一包選得唯一,不會撿到前一個情境留下的包)
            shutil.rmtree(old, ignore_errors=True)
        CUR['k'] = CUR.get('k', 0) + 1
        d = os.path.join(upd_local, '第%d批_%s%d' % (n, name, CUR['k'])); pg = os.path.join(d, 'program', 'flask_backend')
        os.makedirs(pg)
        left = [x for x in glob.glob(os.path.join(upd_local, '第%d批_*' % n)) if x != d]
        if left:
            raise SystemExit('前提失敗:同批號舊包刪不掉(Drive 同步可能鎖著):%s' % left)
        CUR['pack'] = d
        open(os.path.join(pg, '_acc_batch_%d.txt' % n), 'w').write('acc %d %s' % (n, name))
        if fill:                                              # 讓「下載更新檔」那一步久到畫面輪詢看得到(判準不變)
            os.makedirs(os.path.join(pg, '_acc_fill'))
            for i in range(fill):
                open(os.path.join(pg, '_acc_fill', 'f%03d.txt' % i), 'w').write('x' * 1024)
        for k, v in (extra or {}).items():
            open(os.path.join(pg, k), 'w', encoding='utf-8').write(v)
        pairs = {rel: sha(p) for rel, p in vi._files(tree)}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p = os.path.join(dp, f); pairs[os.path.relpath(p, os.path.join(d, 'program')).replace('\\', '/')] = sha(p)
        json.dump({'batch': n, 'fingerprint': vi.fingerprint_of(pairs)}, open(os.path.join(pg, 'BUILD.json'), 'w'))
        decl = {}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p = os.path.join(dp, f); decl[os.path.relpath(p, os.path.join(d, 'program')).replace('\\', '/')] = sha(p)
        json.dump({'batch': n, 'files': decl}, open(os.path.join(d, '包內容.json'), 'w'))
        open(os.path.join(d, '驗收範圍.md'), 'w', encoding='utf-8').write('# 沙盒\n\n## 範圍\n\n沙盒第 %d 批\n' % n)
        return d

    def login():
        s = Sess(base)
        st, j = s.call('/api/login', {'username': 'mgr', 'password': PW})
        if isinstance(j, dict) and j.get('must_change_password'):
            s.call('/api/me/password', {'old_password': PW, 'new_password': PW + 'y'})
            s = Sess(base); s.call('/api/login', {'username': 'mgr', 'password': PW + 'y'})
            globals()['PW'] = PW + 'y'
        return s

    def run_update(watch=None):
        """按更新鈕(POST /api/update/apply),一路輪詢:畫面看到的步驟、備援頁內容、維護旗標、暫存副本。回觀測 dict。"""
        mg = login()
        t0 = time.time()
        st, j = mg.call('/api/update/apply', {})
        o = {'apply': (st, j), 'steps': [], 'standby_html': [], 'maint_seen': False, 'stage_copy_ok': None, 'res': None}
        rpath = os.path.join(data, 'update_result.json'); mpath = os.path.join(data, 'update_maintenance.json')
        stage = os.path.join(data, 'update_stage')
        while time.time() - t0 < 400:
            time.sleep(0.2)
            if os.path.exists(mpath):
                o['maint_seen'] = True
            s2, t2 = mg.call('/api/update/status', timeout=5)          # 用 manager 的登入去問(畫面就是這樣問的)
            o.setdefault('status_codes', set()).add(s2)
            if s2 == 200 and isinstance(t2, dict):
                try:
                    g = (t2.get('progress') or {})
                    if g.get('step_label') and (not o['steps'] or o['steps'][-1] != g['step_label']):
                        o['steps'].append(g['step_label'])
                except Exception:
                    pass
            elif s2 == 503:
                s3, t3 = get(base + '/', timeout=5)
                if s3 == 503 and '目前步驟' in t3:
                    m = re.search(r'目前步驟:([^<]+)<', t3)
                    if m and (not o['standby_html'] or o['standby_html'][-1] != m.group(1)):
                        o['standby_html'].append(m.group(1))
            if o['stage_copy_ok'] is None and os.path.isdir(os.path.join(stage, 'program')):
                try:
                    pk = CUR['pack']
                    pairs = []
                    for dp, dn, fn in os.walk(pk):
                        for f in fn:
                            sp = os.path.join(dp, f); rel = os.path.relpath(sp, pk); dp2 = os.path.join(stage, rel)
                            if os.path.exists(dp2):
                                pairs.append(sha(sp) == sha(dp2))
                    if pairs and len(pairs) == sum(len(f) for _a, _b, f in os.walk(pk)):
                        o['stage_copy_ok'] = all(pairs)
                except Exception:
                    pass
            try:
                res = json.load(open(rpath, encoding='utf-8'))
            except Exception:
                continue
            if not res.get('running') and float(res.get('ts', 0)) > t0 - 1:
                o['res'] = res
                break
        o['maint_after'] = os.path.exists(mpath)
        o['stage_after'] = os.path.isdir(stage)
        o['elapsed'] = round(time.time() - t0, 1)
        if watch:
            watch(o)
        wait_health(port, 120)
        return o

    def runlog():
        try:
            return io.open(os.path.join(data, 'update_run.log'), encoding='utf-8', errors='replace').read()
        except Exception:
            return ''

    def want(fid):
        return only is None or fid in only

    deny_dir = None
    lock_h = None
    try:
        h0 = start_service()
        ck('S1', '沙盒服務起來', h0 is not None, h0)
        # ── U1 + U2(看門狗在跑)──
        if want('U1') or want('U2'):
            wd = subprocess.Popen([sys.executable, '-u', 'watchdog.py'], cwd=be, env=env, stdout=open(os.path.join(tmp, 'wd.out'), 'ab'),
                                  stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=0x08000000)
            started.append(wd.pid)
            time.sleep(4)
            make_pack(1, '成功', fill=200)
            c_before = counts(dbp)
            o = run_update()
            res = o['res'] or {}
            print('   U1 觀測:', {k: o[k] for k in ('steps', 'standby_html', 'maint_seen', 'maint_after', 'stage_copy_ok', 'stage_after', 'elapsed')},
                  {k: res.get(k) for k in ('ok', 'batch', 'code', 'reason')})
            ck('U1a', '2-18 (a):畫面(更新狀態)讀得到「下載更新檔」那一步;步驟依序換', '下載更新檔' in o['steps'] and len(o['steps']) >= 4, o['steps'])
            ck('U1b', '2-18 (b):本機暫存副本逐檔雜湊與來源相同', o['stage_copy_ok'] is True, o['stage_copy_ok'])
            ck('U1c', '2-18 (c):更新成功後暫存刪乾淨', res.get('ok') and not o['stage_after'] and not res.get('stage_kept'), (res.get('ok'), o['stage_after'], res.get('stage_kept')))
            ck('U1d', '2-24 (b):停站期間備援頁顯示「目前步驟:…」', len(o['standby_html']) >= 1, o['standby_html'])
            h1 = health(port)
            ck('U1e', '2-24 條 2:成功 = 埠在聽 / 健康頁 ok / 批次 = 1 / 筆數相同', res.get('ok') and listening(port) and h1 and h1.get('batch') == 1
               and counts(dbp) == c_before, (res.get('code'), res.get('reason'), h1 and h1.get('batch')))
            ck('U1f', '2-24 條 11:換版期間有維護旗標、結束後不在', o['maint_seen'] and not o['maint_after'], (o['maint_seen'], o['maint_after']))
            wlog = io.open(os.path.join(be, 'watchdog.log'), encoding='utf-8', errors='replace').read() if os.path.exists(os.path.join(be, 'watchdog.log')) else ''
            seg = wlog[wlog.rfind('取得 watchdog 控制權'):] if '取得 watchdog 控制權' in wlog else wlog
            ck('U2a', '2-24 (d):換版期間看門狗沒有重啟服務(維護模式;看門狗紀錄沒有「restarting」)', 'restarting Flask' not in seg and wd.poll() is None,
               (wd.poll(), seg[-600:]))
            st_wd = json.load(open(os.path.join(be, 'watchdog_status.json'), encoding='utf-8')) if os.path.exists(os.path.join(be, 'watchdog_status.json')) else {}
            # 停掉服務 → 看門狗要能拉起來
            lp = None
            for l in subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, errors='replace').stdout.splitlines():
                m = re.search(r':%d\s+\S+\s+LISTENING\s+(\d+)' % port, l)
                if m:
                    lp = int(m.group(1))
            if lp:
                kill(lp)
            t_k = time.time(); came = None
            while time.time() - t_k < 60:
                time.sleep(1)
                if listening(port) and health(port):
                    came = round(time.time() - t_k, 1); break
            ck('U2b', '2-24 (d):更新後看門狗還活著;停掉服務後它把服務拉起來(%s 秒)' % came, wd.poll() is None and came is not None, (wd.poll(), came, st_wd))
            kill(wd.pid)
            time.sleep(1)
            # 看門狗死了以後,lock 裡的 pid 不在;服務由看門狗起的那一隻接著用
        # ── U3:維護旗標過了最長時限自己解除 ──
        if want('U3'):
            mpath = os.path.join(data, 'update_maintenance.json')
            json.dump({'since': time.time(), 'until': time.time() + 6, 'pid': 1, 'step': 'acc'}, open(mpath, 'w'))
            lp = None
            for l in subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, errors='replace').stdout.splitlines():
                m = re.search(r':%d\s+\S+\s+LISTENING\s+(\d+)' % port, l)
                if m:
                    lp = int(m.group(1))
            if lp:
                kill(lp)
            wd2 = subprocess.Popen([sys.executable, '-u', 'watchdog.py'], cwd=be, env=env, stdout=open(os.path.join(tmp, 'wd2.out'), 'ab'),
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=0x08000000)
            started.append(wd2.pid)
            t3 = time.time(); up_during = False; came = None
            while time.time() - t3 < 60:
                time.sleep(0.5)
                up = listening(port)
                if time.time() - t3 < 5 and up:
                    up_during = True
                if up and health(port):
                    came = round(time.time() - t3, 1); break
            ck('U3', '2-24 (e):維護旗標期間(6 秒)看門狗不重啟;過了時限旗標被刪、看門狗把服務拉起來(%s 秒)' % came,
               (not up_during) and came is not None and came >= 5 and not os.path.exists(mpath), (up_during, came, os.path.exists(mpath)))
            kill(wd2.pid)
            for p in pids_with(be):
                if p not in started:
                    pass
        if not listening(port):
            start_service()
        wait_health(port, 60)

        def p1(label):
            nonlocal deny_dir
            make_pack(2, '預檢')
            stage = os.path.join(data, 'update_stage'); os.makedirs(stage, exist_ok=True)
            user = os.environ.get('USERNAME')
            r = subprocess.run(['icacls', stage, '/deny', '%s:(OI)(CI)(W)' % user], capture_output=True)
            deny_dir = stage
            denied = False
            try:
                open(os.path.join(stage, '_t.txt'), 'w').write('x')
            except PermissionError:
                denied = True
            ck('P1pre' + label, '前提:暫存目錄真的寫不進去(icacls deny %s)' % user, denied and r.returncode == 0, (r.returncode, denied))
            h_b = health(port); c_b = counts(dbp); CUR['all_b'] = counts_all(dbp)
            bk_b = set(glob.glob(os.path.join(data, 'auto_backup', '*.db')))
            _l0 = len(runlog())
            o = run_update()
            o['log'] = runlog()[_l0:]
            subprocess.run(['icacls', stage, '/remove:d', user], capture_output=True)
            deny_dir = None
            res = o['res'] or {}
            h_a = health(port)
            bk_a = set(glob.glob(os.path.join(data, 'auto_backup', '*.db')))
            print('   P1%s 觀測:' % label, {k: res.get(k) for k in ('ok', 'code', 'reason')}, o['steps'])
            return res, o, h_b, h_a, c_b, bk_b, bk_a

        if want('P1'):
            log0 = len(runlog())
            res, o, h_b, h_a, c_b, bk_b, bk_a = p1('')
            ok = (res.get('ok') is False and res.get('code') == 'E-UPD-06' and res.get('reason') == '需要系統管理員權限才能更新'
                  and h_a and h_b and h_a.get('batch') == h_b.get('batch') and h_a.get('build') == h_b.get('build')
                  and counts(dbp) == c_b and bk_a == bk_b
                  and '下載更新檔' not in o['steps'] and '包:' in o['log'] and '⓪下載更新檔到本機' not in o['log'] and '下載更新檔失敗' not in o['log'] and '①備份' not in o['log'])
            ck('P1', '預檢會擋:不開始更新(這一次的日誌有選包、沒有下載更新檔 / 備份)、E-UPD-06「需要系統管理員權限才能更新」、版本與筆數不變、沒多備份檔', ok,
               (res.get('code'), res.get('reason'), h_b and h_b.get('batch'), h_a and h_a.get('batch'), len(bk_a - bk_b), '各表筆數變動', all_diff(dbp), o['log'][-300:]))
            print('   P1 全部表筆數變動(含不進判準的):', all_diff(dbp))
            lg = runlog()[log0:]
            ck('P3a', 'P1 日誌:哪一步(權限預檢 / 暫存目錄)、作業系統原始錯誤(winerror)、執行身分', '權限預檢不過:暫存目錄' in lg and 'winerror=' in lg
               and '執行身分:' in lg and '執行身分:(' not in lg, lg[-600:])
        if want('P2'):
            make_pack(2, '鎖檔', extra={'_acc_lockme.txt': 'new content'})
            tgt = os.path.join(be, '_acc_lockme.txt')
            open(tgt, 'w', encoding='utf-8').write('old content')
            lock_h = lock_read_only(tgt)
            wr = None
            try:
                open(tgt, 'a').write('x')
                wr = True
            except PermissionError:
                wr = False
            ck('P2pre', '前提:目標檔真的被鎖住(別的行程只准讀,寫入被拒)', wr is False, wr)
            h_b = health(port); c_b = counts(dbp); CUR['all_b'] = counts_all(dbp)
            log0 = len(runlog())
            o = run_update()
            close_handle(lock_h); lock_h = None
            res = o['res'] or {}
            h_a = health(port)
            mg = login(); st, sj2 = mg.call('/api/update/status')
            lat = (sj2 or {}).get('latest') or {} if isinstance(sj2, dict) else {}
            print('   P2 觀測:', {k: res.get(k) for k in ('ok', 'code', 'reason')}, o['steps'])
            ok = (res.get('ok') is False and res.get('code') == 'E-UPD-07' and '這一步需要系統管理員權限,已回到原版本' in (res.get('reason') or '')
                  and listening(port) and h_a and h_a.get('ok') and h_b and h_a.get('batch') == h_b.get('batch') and counts(dbp) == c_b
                  and io.open(tgt, encoding='utf-8').read() == 'old content' and lat.get('code') == 'E-UPD-07')
            ck('P2', '中途被擋會回滾:停在換程式、E-UPD-07「…這一步需要系統管理員權限,已回到原版本」、服務可用、批次舊、筆數不變、被鎖的檔原樣、畫面拿得到錯誤編號', ok,
               (res.get('code'), res.get('reason'), h_b and h_b.get('batch'), h_a and h_a.get('batch'), lat.get('code'), '各表筆數變動', all_diff(dbp)))
            print('   P2 全部表筆數變動(含不進判準的):', all_diff(dbp))
            lg = runlog()[log0:]
            ck('P3b', 'P2 日誌:哪一步(換程式)、作業系統原始錯誤(winerror)、執行身分;回滾後核對批次與筆數', '權限不足:停在「換程式」' in lg and 'winerror=' in lg
               and '執行身分:' in lg and '回滾後核對' in lg, lg[-800:])
        if want('U4'):
            # 2-24 (c):故意做一個會卡住的包(升級庫睡 12 秒,沙盒把升級庫時限設 4 秒)→ 逾時中止、回滾、服務可用、畫面有錯誤編號
            mig0 = io.open(os.path.join(be, 'migrate.py'), encoding='utf-8').read()
            make_pack(2, '卡住', extra={'migrate.py': mig0 + '\n\nif __name__ == "__main__":\n    import time as _t\n    _t.sleep(12)\n'})
            s_cfg = json.load(open(sj, encoding='utf-8')); s_cfg0 = dict(s_cfg)
            s_cfg['steps_s'] = dict(s_cfg.get('steps_s') or {}); s_cfg['steps_s']['migrate'] = 4
            json.dump(s_cfg, open(sj, 'w', encoding='utf-8'))
            h_b = health(port); c_b = counts(dbp)
            o = run_update()
            json.dump(s_cfg0, open(sj, 'w', encoding='utf-8'))
            res = o['res'] or {}
            h_a = health(port)
            mg = login(); st, sj3 = mg.call('/api/update/status')
            lat = ((sj3 or {}).get('latest') or {}) if isinstance(sj3, dict) else {}
            print('   U4 觀測:', {k: res.get(k) for k in ('ok', 'code', 'reason', 'elapsed_s')})
            ck('U4', '2-24 (c):卡住的包 → 逾時 E-UPD-30、已回滾系統維持原版本、服務可用、批次舊、筆數不變、畫面拿得到錯誤編號',
               res.get('ok') is False and res.get('code') == 'E-UPD-30' and '已回滾,系統維持原版本' in (res.get('reason') or '')
               and listening(port) and h_a and h_b and h_a.get('batch') == h_b.get('batch') and counts(dbp) == c_b and lat.get('code') == 'E-UPD-30',
               (res.get('code'), res.get('reason'), h_b and h_b.get('batch'), h_a and h_a.get('batch'), lat.get('code'), all_diff(dbp)))
        if want('P4'):
            files = [os.path.join(ROOT, 'flask_backend', f) for f in ('update_key.py', 'first_boot.py', 'update_common.py', 'standby.py', 'watchdog.py', 'boot.py')]
            files += [os.path.join(ROOT, 'station_watch.py'), os.path.join(ROOT, 'atlas_upd.js'), os.path.join(ROOT, 'ie_list.html')]
            pat = re.compile(r'(?i)\brunas\b|ShellExecute|-Verb\s+RunAs|\bUAC\b|elevat|ctypes\.windll\.shell32')
            hits = []
            for f in files:
                for i, l in enumerate(io.open(f, encoding='utf-8', errors='replace'), 1):
                    s = l.strip()
                    if pat.search(l) and not s.startswith('#'):
                        hits.append('%s:%d %s' % (os.path.basename(f), i, s[:80]))
            uk = io.open(os.path.join(ROOT, 'flask_backend', 'update_key.py'), encoding='utf-8').read()
            fallback = "os.path.join(nxt[1], '..', 'first_boot.py')" in uk
            ck('P4', '更新流程 %d 個檔全掃:沒有提權呼叫、沒有「從共享執行 first_boot」那條退路' % len(files), not hits and not fallback, (hits, fallback))
        # ── 紅向 ──
        if want('RP1') or want('RP2'):
            fbp = os.path.join(be, 'first_boot.py'); fb0 = io.open(fbp, encoding='utf-8').read()
            if want('RP1'):
                a = "    if _bad:\n        fail('E-UPD-06'"
                bad = fb0.replace(a, "    if False:\n        fail('E-UPD-06'", 1)
                assert bad != fb0, 'RP1 錨點找不到'
                io.open(fbp, 'w', encoding='utf-8').write(bad)
                res, o, h_b, h_a, c_b, bk_b, bk_a = p1('(紅向)')
                io.open(fbp, 'w', encoding='utf-8').write(fb0)
                red = (res.get('ok') is False and res.get('code') == 'E-UPD-06' and res.get('reason') == '需要系統管理員權限才能更新'
                       and '⓪下載更新檔到本機' not in o['log'] and '下載更新檔失敗' not in o['log'])
                print('   RP1 日誌尾:', o['log'][-700:].replace('\n', ' / '))
                ck('RP1', '紅向:預檢拿掉 → P1 的判準翻紅(實得 %s)' % res.get('code'), not red, (res.get('code'), res.get('reason'), o['log'][-400:]))
                # 預檢拿掉時,第二道防線:寫本機暫存被拒要判成本機權限 E-UPD-07(不是「更新路徑認證被拒」E-UPD-02),版本沒換
                ck('P1c', '預檢之外:寫本機暫存被拒 ⇒ E-UPD-07(停在下載更新檔),不誤判成共享認證被拒;版本不變',
                   res.get('code') == 'E-UPD-07' and '下載更新檔' in (res.get('reason') or '') and h_a and h_b and h_a.get('batch') == h_b.get('batch'),
                   (res.get('code'), res.get('reason')))
            if want('RP2'):
                a = "        os.makedirs(os.path.dirname(tgt), exist_ok=True)\n        shutil.copy2(os.path.join(base, rel), tgt)\n"
                b = ("        os.makedirs(os.path.dirname(tgt), exist_ok=True)\n        try:\n            shutil.copy2(os.path.join(base, rel), tgt)\n"
                     "        except PermissionError:\n            continue\n")
                bad = fb0.replace(a, b, 1)
                assert bad != fb0, 'RP2 錨點找不到'
                io.open(fbp, 'w', encoding='utf-8').write(bad)
                make_pack(2, '鎖檔', extra={'_acc_lockme.txt': 'new content'})
                tgt = os.path.join(be, '_acc_lockme.txt'); open(tgt, 'w', encoding='utf-8').write('old content')
                lock_h = lock_read_only(tgt)
                h_b = health(port)
                o = run_update()
                close_handle(lock_h); lock_h = None
                io.open(fbp, 'w', encoding='utf-8').write(fb0)
                res = o['res'] or {}
                h_a = health(port)
                red = (res.get('ok') is False and res.get('code') == 'E-UPD-07' and '這一步需要系統管理員權限,已回到原版本' in (res.get('reason') or ''))
                ck('RP2', '紅向:換程式遇到權限錯誤改成「繼續往下做」→ P2 的判準翻紅(實得 %s)' % res.get('code'), not red, (res.get('code'), res.get('reason')))
    finally:
        if lock_h:
            close_handle(lock_h)
        if deny_dir:
            subprocess.run(['icacls', deny_dir, '/remove:d', os.environ.get('USERNAME')], capture_output=True)
        for p in started:
            kill(p)
        for p in pids_with(tmp):
            kill(p)
        # 更新流程自己起的服務(命令列只有 serve.py,不含沙盒路徑):以「誰在聽沙盒埠」找,絕不碰 5140
        for _i in range(3):
            for l in subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, errors='replace').stdout.splitlines():
                m = re.search(r':%d\s+\S+\s+LISTENING\s+(\d+)' % port, l)
                if m and port != 5140:
                    kill(int(m.group(1)))
            time.sleep(1)
        time.sleep(2)
        shutil.rmtree(upd_local, ignore_errors=True)
        try:
            logf.close()
        except Exception:
            pass
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
        print('暫存:%s(%s)' % (tmp, '保留' if keep else ('已刪' if not os.path.exists(tmp) else '★沒刪乾淨')))
    print('=' * 50)
    n_ok = sum(1 for _f, o in RES if o)
    print('021 沙盒驗收:共 %d 條,通過 %d,沒過 %d' % (len(RES), n_ok, len(RES) - n_ok))
    out = os.path.join(LOCAL_BASE, 'acc_021_result_%d.json' % os.getpid())
    json.dump({'res': RES, 'obs': {k: str(v)[:1500] for k, v in OBS.items()}}, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('觀測值:%s' % out)
    return 0 if n_ok == len(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
