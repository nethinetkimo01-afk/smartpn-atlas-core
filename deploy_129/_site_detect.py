# -*- coding: utf-8 -*-
"""_site_detect.py — 安裝目標「偵測 + 確認」(工單 20261015〈安裝目標路徑與開機自啟_129實戰缺陷〉第一項;第二項的排程列舉也在這裡)。

★為什麼要有這支(129 實戰,2026-10-15):129 上有【兩份完全獨立的安裝】—— 員工在用的 `C:\\SmartPN\\app`(排程
  `SmartPN IE Server` SYSTEM/開機自啟起 boot.py)與安裝包作用的 `C:\\smartpn-atlas-core`。安裝包把路徑寫死成後者,
  三次都裝到一台沒人在用的影子安裝上;重開機後開機排程起的是舊套。
★規則(逐條照工單第一項):
  1 先偵測【現場真正在服務的那一套】:誰在聽服務埠 → 該行程的 ExecutablePath / CommandLine → 反推程式根目錄
    (命令列是相對路徑時,拿 /api/health 的 build 指紋去比各候選安裝的程式樹指紋);
    同時列出機器上【所有】候選安裝(設定檔列的已知路徑 + 所有動作指向 flask_backend 的排程)。
  2 偵測結果與包內預設不一致 → 停手,印「現場在服務的是 A,包預設是 B,兩者不一致。請中樞裁定要裝哪一套。」
  3 沒有任何服務在聽、也沒有其他安裝(全新機器)→ 用包內預設路徑,並印出用的是哪一個。
  4 偵測到多於一套安裝 → 全部列出,停手。
  5 路徑一律從偵測結果或設定檔來;★程式裡不寫死安裝路徑(預設與已知路徑放在 install_target.json)。
★「確認」= 中樞裁定後放一個 `安裝目標確認.json`({"root": ...})在一鍵安裝資料夾;它【只在與現場正在服務的那一套
  相同時】才被採用 —— 確認檔不能拿來壓過現場事實。
本檔只用標準庫(在 129 上由隨便哪一支 python 跑都可以)。所有子行程輸出以系統 ANSI 碼頁解(129 = cp950)。
"""
import csv
import io
import json
import os
import re
import subprocess
import sys
import urllib.request

PACK = os.path.dirname(os.path.abspath(__file__))
CONFIG_NAME = 'install_target.json'
CONFIRM_NAME = '安裝目標確認.json'
SERVER_ACTION = re.compile(r'flask_backend[\\/](?:start\.bat|serve\.py|boot\.py|watchdog\.py)', re.I)
_ENC = 'mbcs' if os.name == 'nt' else 'utf-8'


def _run(cmd, timeout=120):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=0x08000000 if os.name == 'nt' else 0)
    except Exception as e:                                           # noqa: BLE001
        return 1, '', repr(e)
    def dec(b):
        for enc in ('utf-8', _ENC):
            try:
                return b.decode(enc)
            except Exception:                                        # noqa: BLE001
                continue
        return b.decode(_ENC, 'replace')
    return p.returncode, dec(p.stdout or b''), dec(p.stderr or b'')


def load_config(path=None):
    """設定檔(包內)。演練可用環境變數 ATLAS_TARGET_CONFIG 指另一份(seam)。"""
    p = path or os.environ.get('ATLAS_TARGET_CONFIG') or os.path.join(PACK, CONFIG_NAME)
    with io.open(p, encoding='utf-8') as f:
        cfg = json.load(f)
    cfg['_path'] = p
    return cfg


def norm(p):
    return os.path.normcase(os.path.normpath(p)) if p else p


def is_install(root):
    return bool(root) and os.path.isfile(os.path.join(root, 'flask_backend', 'serve.py'))


def root_from_text(txt):
    """從命令列 / 排程動作字串裡找 `<X>\\flask_backend\\(start.bat|serve.py|boot.py|watchdog.py)` 的絕對路徑 → X。"""
    # ★路徑不得跨過另一個「X:\」:看門狗重起服務的命令列是【不加引號】的「C:\…\python.exe C:\…\flask_backend\serve.py」,
    #   舊寫法從第一個磁碟機代號懶惰比對,會把「python.exe C:\…」整段當成根目錄(2026-10-15 演練 v2 實得)。
    for m in re.finditer(r'([A-Za-z]:[\\/](?:(?![A-Za-z]:[\\/])[^"\r\n])*?)[\\/]flask_backend[\\/](?:start\.bat|serve\.py|boot\.py|watchdog\.py)', txt or '', re.I):
        return os.path.normpath(m.group(1).strip().strip('"'))
    return None


# ── 誰在聽服務埠 ────────────────────────────────────────────────────────────
def listeners(port):
    rc, out, _ = _run(['netstat', '-ano', '-p', 'TCP'], timeout=60)
    pids = []
    for ln in out.splitlines():
        t = ln.split()
        if len(t) >= 5 and t[0].upper() == 'TCP' and t[1].endswith(':%d' % port) and t[3].upper() in ('LISTENING', '接聽'):
            if t[4] not in pids:
                pids.append(t[4])
    res = []
    for pid in pids:
        ps = ("$p=Get-CimInstance Win32_Process -Filter 'ProcessId=%s'; if($p){[pscustomobject]@{exe=$p.ExecutablePath;cmd=$p.CommandLine;ppid=$p.ParentProcessId}|ConvertTo-Json -Compress}" % int(pid))
        rc2, o2, _ = _run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], timeout=60)
        info = {}
        try:
            info = json.loads(o2.strip() or '{}')
        except Exception:                                            # noqa: BLE001
            info = {}
        res.append({'pid': int(pid), 'exe': info.get('exe'), 'cmd': info.get('cmd'), 'ppid': info.get('ppid')})
    return res


def health_build(port):
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % port, timeout=10) as r:
            return (json.loads(r.read().decode('utf-8', 'replace')) or {}).get('build')
    except Exception:                                                # noqa: BLE001
        return None


def tree_build(root, python=None):
    """候選安裝的程式樹指紋(用它自己的 version_info 算;沒有 version_info → None)。"""
    fb = os.path.join(root, 'flask_backend')
    if not os.path.isfile(os.path.join(fb, 'version_info.py')):
        return None
    code = 'import sys;sys.path.insert(0,%r);import version_info as v;print(v.current()["build"])' % fb
    rc, out, _ = _run([python or sys.executable, '-c', code], timeout=120)
    lines = [x.strip() for x in out.splitlines() if x.strip()]
    return lines[-1] if rc == 0 and lines else None


# ── 排程(XML,與語系無關)────────────────────────────────────────────────────
def list_tasks():
    rc, out, _ = _run(['schtasks', '/Query', '/FO', 'CSV', '/NH'], timeout=180)
    names = []
    for row in csv.reader(io.StringIO(out)):
        if row and row[0].strip() and not row[0].lower().startswith(('\\microsoft\\', 'info:', '資訊:')):
            if row[0].strip() not in names:
                names.append(row[0].strip())
    res = []
    for n in names:
        rc2, x, _ = _run(['schtasks', '/Query', '/TN', n, '/XML'], timeout=60)
        if rc2 != 0 or '<' not in x:
            continue
        x = x[x.index('<'):]
        def tag(t):
            m = re.search(r'<%s>(.*?)</%s>' % (t, t), x, re.S | re.I)
            return m.group(1).strip() if m else ''
        trig = []
        for tname, lab in (('BootTrigger', 'boot'), ('LogonTrigger', 'logon'), ('CalendarTrigger', 'calendar'),
                           ('TimeTrigger', 'time'), ('IdleTrigger', 'idle'), ('EventTrigger', 'event')):
            if re.search(r'<%s\b' % tname, x):
                trig.append(lab)
        m = re.search(r'<Settings>.*?<Enabled>\s*(true|false)\s*</Enabled>', x, re.I | re.S)
        en = (m.group(1).lower() == 'true') if m else True
        res.append({'name': n, 'enabled': en, 'triggers': trig, 'command': tag('Command'),
                    'arguments': tag('Arguments'), 'workdir': tag('WorkingDirectory'),
                    'user': tag('UserId'), 'runlevel': tag('RunLevel')})
    return res


def task_target(t):
    """排程指向哪一個安裝根(找不到 → None)。"""
    whole = ' '.join([t.get('command') or '', t.get('arguments') or '', t.get('workdir') or ''])
    r = root_from_text(whole)
    if r:
        return r
    wd = (t.get('workdir') or '').strip().strip('"')
    if wd and re.search(r'[\\/]flask_backend[\\/]?$', wd, re.I) and SERVER_ACTION.search('flask_backend\\' + os.path.basename((t.get('arguments') or '').strip().strip('"'))):
        return os.path.dirname(wd.rstrip('\\/'))
    return None


# ── 判定 ────────────────────────────────────────────────────────────────────
def candidates(cfg, extra=(), tasks=None):
    found = {}
    for p in list(cfg.get('known_roots') or []) + [x for x in extra if x]:
        if is_install(p):
            found.setdefault(norm(p), {'root': os.path.normpath(p), 'why': ['已知路徑/指定路徑']})
    for t in (tasks if tasks is not None else list_tasks()):
        r = task_target(t)
        if r and is_install(r):
            found.setdefault(norm(r), {'root': os.path.normpath(r), 'why': []})['why'].append(
                '排程「%s」(%s,%s)' % (t['name'], '/'.join(t['triggers']) or '無觸發', '啟用' if t['enabled'] else '停用'))
    return list(found.values())


def serving_root(port, cands, lst=None):
    """回 (root or None, 說明, listeners)。"""
    lst = lst if lst is not None else listeners(port)
    if not lst:
        return None, 'port %d 沒有人在聽' % port, lst
    for L in lst:
        r = root_from_text(L.get('cmd') or '')
        if r:
            return os.path.normpath(r), 'PID %s 命令列含絕對路徑:%s' % (L['pid'], (L.get('cmd') or '')[:160]), lst
    hb = health_build(port)
    if hb:
        hit = [c['root'] for c in cands if tree_build(c['root']) == hb]
        if len(hit) == 1:
            return hit[0], 'PID %s 命令列是相對路徑(%s);健康頁 build %s == 候選 %s 的程式樹指紋' % (
                lst[0]['pid'], (lst[0].get('cmd') or '')[:80], hb, hit[0]), lst
        return None, '命令列是相對路徑(%s),健康頁 build %s 對上 %d 個候選 → 判不出' % ((lst[0].get('cmd') or '')[:80], hb, len(hit)), lst
    return None, 'port %d 有人聽(PID %s)但命令列沒有絕對路徑、健康頁也讀不到 build → 判不出' % (
        port, ','.join(str(x['pid']) for x in lst)), lst


def read_confirm(paths):
    for p in paths:
        if p and os.path.isfile(p):
            try:
                with io.open(p, encoding='utf-8-sig') as f:
                    j = json.load(f)
                if j.get('root'):
                    return os.path.normpath(j['root']), p
            except Exception:                                        # noqa: BLE001
                continue
    return None, None


def decide(port, cfg=None, explicit_root=None, confirm_paths=(), tasks=None, lst=None, resume=False):
    """回 dict:ok(可裝?)、root、lines(要印的每一行)、candidates、serving、listeners、tasks。
    resume=True:一鍵安裝第 4 步續裝(服務是第 4 步自己停的;目標已在第 2 步、服務在聽時定案)。只放寬「沒有服務在聽」這一支,
    且必須 有中樞確認檔 + 確認檔 == explicit_root;否則照舊停手(2026-10-15 演練 v2r4 劇本 S2 實得:不放寬就在 129 形態停在第 4 步)。"""
    cfg = cfg or load_config()
    default = os.path.normpath(cfg['default_root'])
    tasks = tasks if tasks is not None else list_tasks()
    cands = candidates(cfg, extra=[explicit_root] if explicit_root else [], tasks=tasks)
    serving, why, lst = serving_root(port, cands, lst=lst)
    if serving and norm(serving) not in {norm(c['root']) for c in cands} and is_install(serving):
        cands.append({'root': serving, 'why': ['正在服務']})
    conf, conf_path = read_confirm(confirm_paths)
    lines = ['  服務埠 %d:%s' % (port, why), '  包內預設安裝路徑:%s(來自 %s)' % (default, os.path.basename(cfg['_path']))]
    lines.append('  機器上的候選安裝 %d 套:' % len(cands))
    for c in cands:
        lines.append('    - %s  ← %s%s' % (c['root'], '、'.join(c['why']) or '-', '  <-- 正在服務' if serving and norm(c['root']) == norm(serving) else ''))
    if conf:
        lines.append('  中樞確認檔:%s → %s' % (conf_path, conf))
    r = {'ok': False, 'root': None, 'lines': lines, 'candidates': cands, 'serving': serving, 'listeners': lst,
         'default': default, 'confirm': conf, 'tasks': tasks}
    target = explicit_root and os.path.normpath(explicit_root)
    if lst and not serving:
        lines.append('  [X] 有服務在聽但判不出是哪一套 → 停手回報,不往下裝。')
        return r
    if serving:
        want = conf or target or default
        if norm(serving) != norm(want):
            lines.append('  [X] 現場在服務的是 %s,包預設是 %s,兩者不一致。請中樞裁定要裝哪一套。' % (serving, want))
            return r
        if len(cands) > 1 and not (conf and norm(conf) == norm(serving)):
            lines.append('  [X] 偵測到 %d 套安裝(上列)→ 停手回報,請中樞裁定要裝哪一套(裁定後放 %s)。' % (len(cands), CONFIRM_NAME))
            return r
        r.update(ok=True, root=serving)
        lines.append('  [OK] 安裝目標 = 現場正在服務的 %s%s' % (serving, '(中樞確認檔指定)' if conf else ''))
        return r
    # 沒有人在聽
    if len(cands) > 1 and not conf:
        lines.append('  [X] 沒有服務在聽,但機器上有 %d 套安裝 → 停手回報,請中樞裁定(裁定後放 %s)。' % (len(cands), CONFIRM_NAME))
        return r
    pick = conf or target or default
    others = [c['root'] for c in cands if norm(c['root']) != norm(pick)]
    if others and resume and conf and target and norm(conf) == norm(target) and is_install(target):
        r.update(ok=True, root=target)
        lines.append('  [OK] 第 4 步續裝:沿用第 2 步(服務在聽時)由中樞確認檔定案的 %s;服務是本次安裝自己停的。'
                     '另有 %s(不是本次目標,不動;安裝全綠後由第 5b 步處理)' % (target, '、'.join(others)))
        return r
    if others:
        lines.append('  [X] 沒有服務在聽;要裝 %s,但機器上另有 %s → 不一致,停手回報。' % (pick, '、'.join(others)))
        return r
    r.update(ok=True, root=pick)
    lines.append('  [OK] 沒有服務在聽、沒有其他安裝 → 用%s:%s' % ('中樞確認檔' if conf else ('指定路徑' if target else '包內預設路徑'), pick))
    return r


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(errors='replace')
    except Exception:                                                # noqa: BLE001
        pass
    import argparse
    ap = argparse.ArgumentParser(description='只讀:偵測安裝目標(不動任何東西)')
    ap.add_argument('--port', type=int, default=None)
    a = ap.parse_args()
    c = load_config()
    d = decide(a.port or int(c.get('port') or 5000), cfg=c)
    for ln in d['lines']:
        print(ln)
    sys.exit(0 if d['ok'] else 1)
