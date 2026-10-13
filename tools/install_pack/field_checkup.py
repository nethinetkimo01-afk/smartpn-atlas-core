# -*- coding: utf-8 -*-
"""field_checkup.py -- ME129 pre-install CHECK-UP. Run ONCE on the real machine BEFORE installing.

It installs nothing and stops nothing. It only READS, plus these harmless, self-deleting trials:
  - a throw-away scheduled task (created, queried, deleted)        - a throw-away firewall rule (added, deleted)
  - a throw-away one-shot SYSTEM task that writes+reads+deletes a tiny file on the share (created, run, deleted)
  - a tiny temp folder under C:\\ (created, written, deleted)       - a 1-second local test web server on a random port
It walks through everything the 9 install steps will touch and prints PASS / FAIL / WARN with the RAW message, then a
forecast table: for each install step "WILL PASS" / "WILL STOP" / "UNKNOWN" and, if it will stop, why.
SCREEN AND FILE ARE ASCII ONLY (cp950 console). Standard library only (it may run with any python).
Rehearsal only: SMARTPN_DRILL, SMARTPN_PORT, ATLAS_BACKUP_SHARE, SMARTPN_TOOL_SCHTASKS / SMARTPN_TOOL_NETSH, SMARTPN_CHECKUP_LOCAL_DIR.
"""
import csv
import ctypes
import hashlib
import http.server
import io
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(HERE)
PAYLOAD = os.path.join(PACK, 'payload')
PORT = int(os.environ.get('SMARTPN_PORT') or 5000)
ROOT = os.environ.get('SMARTPN_ROOT') or r'C:\SmartPN'
DRILL = bool(os.environ.get('SMARTPN_DRILL'))
NO_WINDOW = 0x08000000
sys.path.insert(0, HERE)
import sched_guard as sg          # ★排程只准逐名白名單(C-1458)

LINES = []
R = {}                      # id -> (status, title, lines)
ORDER = []
ENV = {}                    # facts collected for the forecast


def a(s):
    return str(s).encode('ascii', 'replace').decode('ascii')


def out(s=''):
    s = a(s)
    LINES.append(s)
    print(s)
    sys.stdout.flush()


def tool(name):
    return os.environ.get('SMARTPN_TOOL_' + name.upper()) or name


def run(cmd, timeout=60, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW,
                              encoding=kw.pop('encoding', 'utf-8'), errors='replace', stdin=subprocess.DEVNULL, **kw)
    except subprocess.TimeoutExpired:
        class T:
            returncode = 'TIMEOUT'
            stdout = ''
            stderr = 'timed out after %s seconds' % timeout
        return T()
    except Exception as e:
        class E:
            returncode = 'ERROR'
            stdout = ''
            stderr = '%s: %s' % (type(e).__name__, e)
        return E()


def raw(r, n=300):
    t = ((r.stdout or '') + (r.stderr or '')).strip().replace('\r', '')
    return a(t[-n:]) if t else '(no output)'


def ps(script, timeout=60):
    win = os.environ.get('SystemRoot', r'C:\Windows')
    exe = os.path.join(win, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    if not os.path.exists(exe):
        exe = 'powershell'
    return run([exe, '-NoProfile', '-NonInteractive', '-Command', script], timeout=timeout)


def ps_json(script, timeout=60):
    r = ps(script + ' | ConvertTo-Json -Compress -Depth 4', timeout)
    try:
        d = json.loads(r.stdout) if (r.stdout or '').strip() else None
    except Exception:
        d = None
    return d if (d is None or isinstance(d, list)) else [d]


def item(iid, status, title, lines):
    R[iid] = (status, title, list(lines))
    ORDER.append(iid)
    out('')
    out('[%s] %s  %s' % (status, iid, title))
    for l in lines:
        out('        ' + l)


def worst(*statuses):
    for s in ('FAIL', 'WARN', 'PASS'):
        if s in statuses:
            return s
    return 'PASS'


def with_timeout(fn, seconds):
    box = {}

    def w():
        try:
            box['v'] = fn()
        except Exception as e:
            box['e'] = e
    t = threading.Thread(target=w, daemon=True)
    t.start()
    t.join(seconds)
    if t.is_alive():
        raise TimeoutError('no answer within %d seconds' % seconds)
    if 'e' in box:
        raise box['e']
    return box.get('v')


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def share_dir():
    if os.environ.get('ATLAS_BACKUP_SHARE'):
        return os.environ['ATLAS_BACKUP_SHARE'].strip()
    try:
        with open(os.path.join(PAYLOAD, 'app', 'flask_backend', 'backup_target.json'), encoding='utf-8-sig') as f:
            return (json.load(f).get('unc') or '').strip()
    except Exception:
        return ''


def human(n):
    return '%.1f GB' % (n / 1024 ** 3) if n >= 1024 ** 3 else '%.1f MB' % (n / 1048576.0)


# ================================================================================================ 1 + 2: port, old version
def check_port_and_old():
    import takeover
    tk = takeover.Takeover(PORT, lambda *x: None, run, tool, os.environ.get('SMARTPN_OLD_BACKUP_DIR') or r'C:\SmartPN_old_backup', share_dir)
    ENV['tk'] = tk
    owners = tk.port_owner_pids()
    lines = []
    if not owners:
        lines.append('nothing is listening on port %d' % PORT)
        item('1.port', 'PASS', 'Port %d is free' % PORT, lines)
        ENV['port'] = 'free'
    else:
        for p in owners:
            lines.append(a(tk.describe_owner(p)))
        s, body = tk._http('/api/health')
        s2, login = tk._http('/login')
        lines.append('health page GET /api/health -> %s  %s' % (s, a((body or '')[:120]).replace('\n', ' ')))
        lines.append('login page GET /login -> %s  markers found: %s; old password-less accounts shown: %s' % (
            s2, [m for m in takeover.LOGIN_MARKERS if m.lower() in (login or '').lower()],
            [m for m in ('tongcai', 'dianno', 'dacu') if m in (login or '')]))
        is_old, ev = tk.identify()
        for l in ev:
            lines.append(('  match: ' if is_old else '  why not: ') + a(l))
        if is_old:
            ENV['port'] = 'old'
            lines.append('=> it IS our old SmartPN. The installer will back it up, stop it and take over the port.')
            item('1.port', 'WARN', 'Port %d is held by our OLD SmartPN (the installer will take it over)' % PORT, lines)
        else:
            ENV['port'] = 'foreign'
            lines.append('=> it is NOT our old SmartPN. The installer will STOP at step 1 and will not touch it.')
            item('1.port', 'FAIL', 'Port %d is held by a program that is NOT our old SmartPN' % PORT, lines)
    # ---- old version overview
    lines = []
    procs = tk.python_processes()
    sm = [p for p in procs if re.search(r'serve\.py|watchdog\.py|flask_backend|smartpn|atlas', p['cmd'] or '', re.I)]
    lines.append('python processes on this machine: %d; SmartPN-looking ones: %d' % (len(procs), len(sm)))
    for p in sm:
        lines.append('  PID %d (parent %d) %s | %s' % (p['pid'], p['ppid'], a(p['name']), a((p['cmd'] or '')[:200])))
    tasks = tk.list_tasks()
    rel = []
    for t in tasks:
        x = t['xml']
        if re.search(r'smartpn|atlas|serve\.py|watchdog\.py|start\.bat|flask', x + t['name'], re.I):
            rel.append(t)
    lines.append('scheduled tasks (outside \\Microsoft\\) total: %d; SmartPN/Atlas related: %d' % (len(tasks), len(rel)))
    for t in rel:
        x = t['xml']
        uid = re.search(r'<UserId>(.*?)</UserId>', x)
        lt = re.search(r'<LogonType>(.*?)</LogonType>', x)
        trig = re.findall(r'<(BootTrigger|LogonTrigger|CalendarTrigger|TimeTrigger|IdleTrigger|EventTrigger|SessionStateChangeTrigger|RegistrationTrigger)\b', x)
        cmd = re.search(r'<Command>(.*?)</Command>', x, re.S)
        arg = re.search(r'<Arguments>(.*?)</Arguments>', x, re.S)
        en = re.search(r'<Settings>.*?<Enabled>\s*(true|false)\s*</Enabled>', x, re.S | re.I)
        lines.append('  task "%s": run-as=%s logon=%s triggers=%s enabled=%s' % (a(t['name']), a(uid.group(1)) if uid else '?', a(lt.group(1)) if lt else '?',
                                                                              ','.join(trig) or 'none', en.group(1) if en else 'true(default)'))
        lines.append('      action: %s %s' % (a((cmd.group(1) if cmd else '?').strip()), a((arg.group(1) if arg else '').strip()[:150])))
    cands = tk.candidate_dirs(sm)
    lines.append('old program folder candidates (have serve.py+watchdog.py+app.py+database.py): %s' % (', '.join(a(c) for c in cands) or 'none found'))
    for c in cands:
        root = os.path.dirname(c)
        try:
            tot = 0
            for dp, dn, fn in os.walk(root):
                for f in fn:
                    try:
                        tot += os.path.getsize(os.path.join(dp, f))
                    except OSError:
                        pass
            lines.append('  old install folder %s : %s in total' % (a(root), human(tot)))
        except Exception as e:
            lines.append('  cannot measure %s (%s)' % (a(root), type(e).__name__))
        dbs = []
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d.lower() not in ('__pycache__', '.git', 'wheels')]
            for f in fn:
                if f.lower().endswith('.db'):
                    dbs.append(os.path.join(dp, f))
        for d in sorted(dbs)[:12]:
            lines.append('  database file: %s  (%s)' % (a(os.path.relpath(d, root)), human(os.path.getsize(d))))
        if len(dbs) > 12:
            lines.append('  ... and %d more .db files' % (len(dbs) - 12))
    ENV['old_dirs'] = cands
    st = 'PASS' if (not sm and not rel and not cands) else 'WARN'
    item('2.old', st, 'Old SmartPN overview (processes, watchdog, scheduled tasks, folders, databases)', lines)


# ================================================================================================ 3: disk
def check_disk():
    lines = []
    try:
        drive = os.path.splitdrive(ROOT)[0] or 'C:'
        du = shutil.disk_usage(drive + '\\')
        lines.append('%s free %s of %s' % (drive, human(du.free), human(du.total)))
        ENV['free'] = du.free
        st = 'PASS' if du.free >= 2 * 1024 ** 3 else 'FAIL'
        if st == 'FAIL':
            lines.append('install step 1 needs at least 2.0 GB free')
        need = 0
        for c in (ENV.get('old_dirs', [])[:1] if ENV.get('port') == 'old' else []):          # only matters when the installer will take the old version over
            root = os.path.dirname(c)
            tot = sum(os.path.getsize(os.path.join(dp, f)) for dp, dn, fn in os.walk(root) for f in fn if os.path.exists(os.path.join(dp, f)))
            need = int(tot * 1.5) + 2 * 1024 ** 3
            lines.append('taking over the old version needs about %s free (1.5 x old folder + 2 GB); free is %s' % (human(need), human(du.free)))
            if du.free < need:
                st = 'FAIL'
        ENV['disk_ok'] = st != 'FAIL'
    except Exception as e:
        lines.append('cannot read disk space: %s' % a(e))
        st = 'FAIL'
        ENV['disk_ok'] = False
    exists = os.path.exists(ROOT)
    lines.append('%s exists: %s' % (a(ROOT), exists))
    if exists:
        try:
            items = os.listdir(ROOT)
        except Exception as e:
            items = []
            lines.append('cannot list it: %s' % a(e))
        lines.append('  content: %s' % (a(', '.join(items[:12])) or '(empty)'))
        if os.path.exists(os.path.join(ROOT, 'INSTALLED.json')) or os.path.exists(os.path.join(ROOT, 'app', 'flask_backend', 'data', 'atlas.db')):
            lines.append('  => a NEW SmartPN is already installed here: the installer prints [BLOCKED] and stops (nothing is changed).')
            ENV['already'] = True
            st = worst(st, 'FAIL')
        elif items:
            lines.append('  => folder exists and is not empty: the installer stops at step 1.')
            ENV['rootbusy'] = True
            st = worst(st, 'FAIL')
    item('3.disk', st, 'Disk space and the install folder %s' % ROOT, lines)


# ================================================================================================ 4: permissions
def tmp_task_xml(command, args, boot=True, system=True):
    trig = '<Triggers><BootTrigger><Enabled>true</Enabled></BootTrigger></Triggers>' if boot else ''
    return ('<?xml version="1.0" encoding="UTF-16"?>\n<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
            '<RegistrationInfo><Description>SmartPN check-up throw-away task (deleted right after)</Description></RegistrationInfo>\n'
            '%s<Principals><Principal id="Author"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>\n'
            '<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>'
            '<StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><AllowStartOnDemand>true</AllowStartOnDemand><Enabled>true</Enabled>'
            '<ExecutionTimeLimit>PT5M</ExecutionTimeLimit></Settings>\n'
            '<Actions Context="Author"><Exec><Command>%s</Command><Arguments>%s</Arguments></Exec></Actions>\n</Task>\n' % (trig, command, args))


def check_permissions():
    lines = []
    adm = is_admin()
    lines.append('running as administrator (elevated): %s' % adm)
    who = run(['whoami'])
    lines.append('whoami: %s' % raw(who, 120))
    g = run(['whoami', '/groups'], timeout=30)
    lvl = re.search(r'(High|Medium|Low|System) Mandatory Level', (g.stdout or ''))
    lines.append('integrity level: %s' % (lvl.group(0) if lvl else 'unknown'))
    lua = run(['reg', 'query', r'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System', '/v', 'EnableLUA'], timeout=20)
    cp = run(['reg', 'query', r'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System', '/v', 'ConsentPromptBehaviorAdmin'], timeout=20)
    lines.append('UAC EnableLUA: %s | ConsentPromptBehaviorAdmin: %s' % (re.sub(r'\s+', ' ', raw(lua, 160)), re.sub(r'\s+', ' ', raw(cp, 160))))
    st = 'PASS' if (adm or DRILL) else 'FAIL'
    if not adm:
        lines.append('=> NOT elevated: INSTALL_129.bat would need the UAC "Yes". If the UAC window never appears or "Yes" is refused, the install stops at step 1.')
    ENV['admin'] = adm or DRILL
    # GPO / policy hints
    pol = []
    for key, label in ((r'HKLM\SOFTWARE\Policies\Microsoft\Windows\Safer\CodeIdentifiers', 'Software Restriction Policy'),
                       (r'HKLM\SOFTWARE\Policies\Microsoft\Windows\SrpV2', 'AppLocker rules'),
                       (r'HKLM\SOFTWARE\Policies\Microsoft\Windows\TaskScheduler', 'Task Scheduler policy'),
                       (r'HKLM\SOFTWARE\Policies\Microsoft\WindowsFirewall', 'Windows Firewall policy')):
        r = run(['reg', 'query', key], timeout=20)
        if r.returncode == 0:
            pol.append(label)
    lines.append('group-policy keys present: %s' % (', '.join(pol) or 'none of the 4 checked'))
    ep = ps('Get-ExecutionPolicy -List | Out-String', 30)
    lines.append('PowerShell execution policy: %s' % re.sub(r'\s+', ' ', raw(ep, 300)))
    # throw-away scheduled task, built like the real one (BootTrigger + SYSTEM + XML)
    d = tempfile.mkdtemp(prefix='smartpn_chk_')
    xml = os.path.join(d, 'chk_task.xml')
    with open(xml, 'w', encoding='utf-16') as f:
        f.write(tmp_task_xml('cmd.exe', '/c exit 0'))
    name = 'SmartPN Checkup Test'
    cr, _refused, _msg = sg.create_task(run, [tool('schtasks'), '/Create', '/TN', name, '/XML', xml, '/F'], who='field_checkup.tmp')
    if _refused:
        raise RuntimeError(_msg)
    lines.append('throw-away task CREATE (BootTrigger, run as SYSTEM, from XML): rc=%s  %s' % (cr.returncode, raw(cr, 250)))
    ok_create = cr.returncode == 0
    if ok_create:
        q = run([tool('schtasks'), '/Query', '/TN', name])
        lines.append('  query it back: rc=%s' % q.returncode)
        dl, _rf, _m = sg.delete_task(run, name, who='field_checkup.tmp', schtasks=tool('schtasks'))
        if _rf:
            raise RuntimeError(_m)
        lines.append('  delete it: rc=%s  %s' % (dl.returncode, raw(dl, 150)))
        if dl.returncode != 0:
            lines.append('  WARNING: the throw-away task "%s" could not be deleted - delete it by hand in Task Scheduler.' % name)
    else:
        lines.append('=> Task Scheduler REFUSED. Install step 6 (scheduled tasks) will stop with this same message, and the install is rolled back.')
        st = 'FAIL'
    ENV['task_create'] = ok_create
    shutil.rmtree(d, ignore_errors=True)
    item('4.perm', st, 'Permissions: administrator / UAC / policy / can a scheduled task be created', lines)


# ================================================================================================ 5: firewall
def check_firewall():
    lines = []
    prof = run(['netsh', 'advfirewall', 'show', 'allprofiles', 'state'] if not os.environ.get('SMARTPN_TOOL_NETSH') else [tool('netsh'), 'advfirewall', 'show', 'allprofiles', 'state'])
    lines.append('firewall profiles: %s' % re.sub(r'\s+', ' ', raw(prof, 300)))
    show = run([tool('netsh'), 'advfirewall', 'firewall', 'show', 'rule', 'name=all', 'dir=in'], timeout=90)
    txt = (show.stdout or '')
    blocks = re.split(r'\n\s*\n', txt.replace('\r', ''))
    hits = []
    for b in blocks:
        if re.search(r'LocalPort:\s*.*\b%d\b' % PORT, b) or re.search(r'smartpn|atlas|flask', b, re.I):
            nm = re.search(r'Rule Name:\s*(.*)', b)
            en = re.search(r'Enabled:\s*(.*)', b)
            ac = re.search(r'Action:\s*(.*)', b)
            lp = re.search(r'LocalPort:\s*(.*)', b)
            hits.append('"%s" enabled=%s action=%s localport=%s' % (a(nm.group(1).strip()) if nm else '?', en.group(1).strip() if en else '?', ac.group(1).strip() if ac else '?', lp.group(1).strip() if lp else '?'))
    lines.append('existing inbound rules mentioning port %d or SmartPN/Atlas: %d' % (PORT, len(hits)))
    for h in hits[:15]:
        lines.append('  ' + h)
    if not hits:
        lines.append('  (none - the installer will add rule "SmartPN IE %d")' % PORT)
    nm = 'SmartPN Checkup Test'
    ad = run([tool('netsh'), 'advfirewall', 'firewall', 'add', 'rule', 'name=%s' % nm, 'dir=in', 'action=allow', 'protocol=TCP', 'localport=59871'])
    lines.append('throw-away rule ADD (inbound TCP 59871): rc=%s  %s' % (ad.returncode, raw(ad, 250)))
    st = 'PASS'
    if ad.returncode == 0:
        dl = run([tool('netsh'), 'advfirewall', 'firewall', 'delete', 'rule', 'name=%s' % nm])
        lines.append('  delete it: rc=%s  %s' % (dl.returncode, raw(dl, 150)))
        if dl.returncode != 0:
            lines.append('  WARNING: the throw-away rule "%s" could not be deleted - delete it by hand.' % nm)
            st = 'WARN'
    else:
        lines.append('=> adding a firewall rule is REFUSED. Install step 7 will stop with this message and roll back.')
        st = 'FAIL'
    ENV['fw_add'] = ad.returncode == 0
    item('5.firewall', st, 'Windows Firewall: existing rules and can a rule be added', lines)


# ================================================================================================ 6: share
def check_share():
    lines = []
    sh = share_dir()
    lines.append('share folder (from backup_target.json): %s' % a(sh))
    st = 'PASS'
    m = re.match(r'\\\\([^\\]+)\\', sh)
    if m and not DRILL:
        host = m.group(1)
        pg = run(['ping', '-n', '1', '-w', '2000', host], timeout=15)
        lines.append('ping %s: rc=%s  %s' % (host, pg.returncode, re.sub(r'\s+', ' ', raw(pg, 200))))
    ok_dir = False
    try:
        with_timeout(lambda: os.listdir(sh), 25)
        ok_dir = True
        lines.append('open the folder and list it: OK')
    except Exception as e:
        lines.append('open the folder and list it: FAILED  %s: %s' % (type(e).__name__, a(e)))
    wr = False
    if ok_dir:
        host = socket.gethostname()
        f = os.path.join(sh, '_checkup_%s.txt' % host)
        try:
            def w():
                with open(f, 'w', encoding='utf-8') as fh:
                    fh.write('checkup %s' % datetime.now())
                with open(f, encoding='utf-8') as fh:
                    ok = fh.read().startswith('checkup')
                os.remove(f)
                return ok
            wr = bool(with_timeout(w, 30))
            lines.append('write a small file, read it back, delete it (as the logged-in user): %s' % ('OK' if wr else 'FAILED'))
        except Exception as e:
            lines.append('write / read / delete as the logged-in user: FAILED  %s: %s' % (type(e).__name__, a(e)))
    ENV['share_user_ok'] = wr
    if not wr:
        st = 'FAIL'
    # SYSTEM identity (the scheduled tasks run as SYSTEM)
    sysok = None
    if not ENV.get('task_create'):
        lines.append('SYSTEM write test: NOT RUN (a throw-away task could not be created, see item 4)')
        st = worst(st, 'WARN')
    elif not wr:
        lines.append('SYSTEM write test: NOT RUN (the share is not writable even for the logged-in user)')
    else:
        d = tempfile.mkdtemp(prefix='smartpn_chk_')
        script = os.path.join(d, 'sys_probe.py')
        resf = os.path.join(d, 'sys_probe_result.txt')
        py = ENV.get('python_for_system') or sys.executable
        with open(script, 'w', encoding='utf-8') as f:
            f.write('import os, getpass, socket\nres = []\ntry:\n    res.append("user=" + os.environ.get("USERNAME", "?"))\n    p = os.path.join(%r, "_checkup_sys_" + socket.gethostname() + ".txt")\n'
                    '    open(p, "w").write("probe")\n    ok = open(p).read() == "probe"\n    os.remove(p)\n    res.append("write_ok=" + str(ok))\nexcept Exception as e:\n'
                    '    res.append("write_ok=False")\n    res.append("error=" + type(e).__name__ + ": " + str(e)[:200].encode("ascii", "replace").decode())\n'
                    'open(%r, "w").write("\\n".join(res))\n' % (sh, resf))
        os.chmod(d, 0o777)
        xml = os.path.join(d, 'sys_task.xml')
        with open(xml, 'w', encoding='utf-16') as f:
            f.write(tmp_task_xml(py, '"%s"' % script, boot=False))
        name = 'SmartPN Checkup Probe'
        cr, _refused, _msg = sg.create_task(run, [tool('schtasks'), '/Create', '/TN', name, '/XML', xml, '/F'], who='field_checkup.probe')
        if _refused:
            raise RuntimeError(_msg)
        lines.append('one-shot SYSTEM task create: rc=%s  %s' % (cr.returncode, raw(cr, 200)))
        if cr.returncode == 0:
            rr = run([tool('schtasks'), '/Run', '/TN', name])
            lines.append('  run it: rc=%s  %s' % (rr.returncode, raw(rr, 150)))
            t0 = time.time()
            while time.time() - t0 < 60 and not os.path.exists(resf):
                time.sleep(1.5)
            if os.path.exists(resf):
                time.sleep(0.5)
                body = open(resf, encoding='utf-8', errors='replace').read()
                for l in body.splitlines():
                    lines.append('  SYSTEM probe says: ' + a(l))
                sysok = 'write_ok=True' in body
            else:
                lines.append('  the SYSTEM probe did not report back within 60 seconds')
            sg.delete_task(run, name, who='field_checkup.probe', schtasks=tool('schtasks'))
        shutil.rmtree(d, ignore_errors=True)
        ENV['share_system_ok'] = sysok
        lines.append('SYSTEM identity can write to the share: %s' % ({True: 'YES', False: 'NO', None: 'UNKNOWN'}[sysok]))
        if sysok is not True:
            st = worst(st, 'FAIL' if sysok is False else 'WARN')
    if st == 'FAIL':
        lines.append('=> consequence: the daily backup second copy and the connection-address file will NOT reach the share; taking over an old version refuses to continue without the share backup.')
    item('6.share', st, 'Shared folder: reachable / read / write / delete, and can SYSTEM write', lines)


# ================================================================================================ 7: python
def check_python():
    lines = []
    st = 'PASS'
    for cmd in (['where', 'python'], ['where', 'py']):
        r = run(cmd, timeout=15)
        lines.append('%s -> %s' % (' '.join(cmd), re.sub(r'\s+', ' | ', raw(r, 400)) if r.returncode == 0 else 'not found on PATH'))
    cand = []
    for envk in ('LOCALAPPDATA', 'ProgramFiles', 'ProgramFiles(x86)'):
        base = os.environ.get(envk)
        if base:
            for sub in ('Programs\\Python', 'Python'):
                pd = os.path.join(base, sub)
                if os.path.isdir(pd):
                    for n in os.listdir(pd):
                        p = os.path.join(pd, n, 'python.exe')
                        if os.path.exists(p):
                            cand.append(p)
    for n in ('C:\\Python27', 'C:\\Python3', 'C:\\Python39', 'C:\\Python310', 'C:\\Python311', 'C:\\Python312', 'C:\\Python313', 'C:\\Python314'):
        p = os.path.join(n, 'python.exe')
        if os.path.exists(p):
            cand.append(p)
    wa = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'WindowsApps', 'python.exe')
    if os.path.exists(wa):
        lines.append('WindowsApps python.exe exists (%s): this is usually the Microsoft Store placeholder, NOT a real python' % a(wa))
    if not cand:
        lines.append('no python found in the usual install folders')
    for p in cand[:8]:
        r = run([p, '--version'], timeout=20)
        lines.append('system python: %s -> %s' % (a(p), raw(r, 80)))
    lines.append('(the installer does not use any of these: it uses the python bundled in the package)')
    # the bundled python
    bp = os.path.join(PAYLOAD, 'python', 'python.exe')
    if not os.path.exists(bp):
        lines.append('bundled python NOT FOUND at %s (copy the WHOLE package folder)' % a(bp))
        st = 'FAIL'
        ENV['bundled'] = False
    else:
        r = run([bp, '--version'], timeout=30)
        lines.append('bundled python --version: rc=%s  %s' % (r.returncode, raw(r, 120)))
        if r.returncode != 0:
            st = 'FAIL'
            ENV['bundled'] = False
            lines.append('=> the bundled python cannot even start. Install step 4 (self-test) will stop with this message.')
        else:
            ENV['bundled'] = True
            ENV['python_for_system'] = bp
            code = ('import sys,sqlite3,flask,waitress,openpyxl,werkzeug,jinja2;'
                    'c=sqlite3.connect(":memory:");c.execute("create table t(a)");c.execute("insert into t values(1)");'
                    'print("py",sys.version.split()[0],"flask",flask.__version__,"sqlite",sqlite3.sqlite_version)')
            r2 = run([bp, '-B', '-c', code], timeout=90, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
            lines.append('bundled python import test (flask, waitress, openpyxl, sqlite3 ...): rc=%s  %s' % (r2.returncode, raw(r2, 300)))
            if r2.returncode != 0:
                st = 'FAIL'
                ENV['bundled'] = False
                lines.append('=> install step 4 will stop here.')
    item('7.python', st, 'Python: which are on this machine, and does the bundled one run', lines)


# ================================================================================================ 8: anti-virus + package integrity
def check_av():
    lines = []
    st = 'PASS'
    av = ps_json("Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct | Select-Object displayName,productState")
    if av:
        for p in av:
            lines.append('security center anti-virus: %s (state %s)' % (a(p.get('displayName')), p.get('productState')))
    else:
        lines.append('security center anti-virus list: not available (server edition, or access denied)')
    mp = ps_json("Get-MpComputerStatus | Select-Object AMServiceEnabled,RealTimeProtectionEnabled,AntivirusSignatureLastUpdated,AMProductVersion")
    if mp:
        lines.append('Windows Defender: %s' % a(json.dumps(mp[0])[:300]))
    tl = run(['tasklist', '/FO', 'CSV', '/NH'], timeout=40)
    avnames = re.compile(r'msmpeng|avp|ekrn|mcshield|mfemms|sentinelagent|cylance|csfalcon|tmlisten|ntrtscan|savservice|avgsvc|avastsvc|bdagent|coreserviceshell|sophos|symantec|ccsvchst|nsservice|fsav|trapsagent|cb\.exe|carbonblack', re.I)
    found = sorted(set(row[0] for row in csv.reader(io.StringIO(tl.stdout or '')) if row and avnames.search(row[0])))
    lines.append('anti-virus processes running: %s' % (a(', '.join(found)) or 'none recognised'))
    th = ps_json("Get-MpThreatDetection | Sort-Object InitialDetectionTime -Descending | Select-Object -First 15 InitialDetectionTime,ThreatID,ActionSuccess,Resources")
    bad = []
    if th:
        for t in th:
            res = json.dumps(t.get('Resources'))
            if re.search(r'smartpn|install_129|SmartPN_Install', res, re.I):
                bad.append(a(res[:200]))
        lines.append('recent Defender detections: %d; of them involving this package / SmartPN: %d' % (len(th), len(bad)))
    else:
        lines.append('recent Defender detections: none listed (or not readable)')
    for b in bad:
        lines.append('  QUARANTINE HIT: ' + b)
    if bad:
        st = 'FAIL'
    # package integrity: every file of payload\ vs MANIFEST.json (a file removed/emptied by an anti-virus shows up here)
    mf = os.path.join(PAYLOAD, 'MANIFEST.json')
    if not os.path.exists(mf):
        lines.append('MANIFEST.json missing: the package is incomplete (copy the WHOLE folder)')
        st = 'FAIL'
        ENV['manifest_ok'] = False
    else:
        man = json.load(open(mf, encoding='utf-8'))
        files = man['files']
        miss, badh = [], []
        for rel, h in files.items():
            p = os.path.join(PAYLOAD, rel.replace('/', os.sep))
            if not os.path.isfile(p):
                miss.append(rel)
                continue
            hh = hashlib.sha256()
            try:
                with open(p, 'rb') as f:
                    for b in iter(lambda: f.read(1 << 20), b''):
                        hh.update(b)
            except Exception as e:
                badh.append('%s (%s)' % (rel, type(e).__name__))
                continue
            if hh.hexdigest() != h:
                badh.append(rel)
        lines.append('package files checked against MANIFEST.json: %d; missing %d; different/unreadable %d' % (len(files), len(miss), len(badh)))
        for x in (miss[:6] + badh[:6]):
            lines.append('  problem file: ' + a(x))
        ENV['manifest_ok'] = not miss and not badh
        if miss or badh:
            lines.append('=> files are missing or changed (an anti-virus may have quarantined them, or the copy is damaged). Install step 3 will stop.')
            st = 'FAIL'
        # longest path once copied to ROOT (Windows MAX_PATH 260)
        longest = max(len(ROOT) + 1 + len(r) for r in files)
        lines.append('longest file path after copying to %s: %d characters (Windows limit 260)' % (a(ROOT), longest))
        if longest >= 250:
            lines.append('=> path length is close to the limit')
            st = worst(st, 'WARN')
    item('8.av', st, 'Anti-virus and the integrity of the package files', lines)


# ================================================================================================ 9: environment
def check_env():
    lines = []
    st = 'PASS'
    host = socket.gethostname()
    lines.append('computer name: %s' % a(host))
    cs = ps_json("Get-CimInstance Win32_ComputerSystem | Select-Object Name,Domain,PartOfDomain,Manufacturer,Model")
    if cs:
        lines.append('domain / workgroup: %s' % a(json.dumps(cs[0])[:300]))
    osr = ps_json("Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture,OSLanguage")
    lines.append('Windows: %s' % (a(json.dumps(osr[0])[:300]) if osr else a(platform.platform())))
    ver = run(['cmd', '/c', 'ver'], timeout=15)
    lines.append('ver: %s' % raw(ver, 100))
    cp = run(['cmd', '/c', 'chcp'], timeout=15)
    lines.append('console code page: %s | python stdout encoding: %s' % (raw(cp, 80), sys.stdout.encoding))
    try:
        ips = sorted(set(ai[4][0] for ai in socket.getaddrinfo(host, None, socket.AF_INET)))
    except Exception as e:
        ips = []
        lines.append('cannot resolve own name to an address: %s' % type(e).__name__)
    lines.append('own IPv4 address(es) from the name: %s' % (', '.join(ips) or 'none'))
    nic = ps_json("Get-NetIPAddress -AddressFamily IPv4 | Select-Object InterfaceAlias,IPAddress,PrefixLength")
    for n in (nic or [])[:8]:
        lines.append('  adapter: %s' % a(json.dumps(n)))
    ns = run(['nslookup', host], timeout=25)
    lines.append('nslookup %s (what DNS says about this machine name): %s' % (a(host), re.sub(r'\s+', ' ', raw(ns, 300))))
    ic = run(['ipconfig', '/all'], timeout=25)
    suf = [l.strip() for l in (ic.stdout or '').splitlines() if re.search(r'Primary Dns Suffix|DNS Suffix Search List|Connection-specific DNS Suffix\s*\.', l)]
    lines.append('DNS suffix lines: %s' % a(' | '.join(suf[:4])))
    lines.append('NOTE: whether OTHER computers can reach this machine by NAME can only be tested from another computer.')
    lines.append('      From your own PC run:  ping %s   and open   http://%s:%d   after the install.' % (a(host), a(host), PORT))
    if not ips:
        st = 'WARN'
    # loopback web trial (what the install step 9 health check does): a 1-second server on a random free port
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'ok')
    try:
        srv = http.server.HTTPServer(('0.0.0.0', 0), H)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        for label, hn in (('127.0.0.1', '127.0.0.1'), ('computer name', host)):
            try:
                with urllib.request.urlopen('http://%s:%d/' % (hn, port), timeout=10) as r:
                    lines.append('local web trial via %s:%d -> %s' % (label, port, r.status))
            except Exception as e:
                lines.append('local web trial via %s:%d -> FAILED %s: %s' % (label, port, type(e).__name__, a(e)))
                if label == '127.0.0.1':
                    st = 'FAIL'
                    ENV['loop_ok'] = False
                else:
                    st = worst(st, 'WARN')
        srv.shutdown()
        srv.server_close()
        ENV.setdefault('loop_ok', True)
    except Exception as e:
        lines.append('could not run the local web trial: %s: %s' % (type(e).__name__, a(e)))
        st = 'WARN'
    prox = {k: v for k, v in os.environ.items() if k.lower() in ('http_proxy', 'https_proxy', 'no_proxy', 'all_proxy')}
    if prox:
        lines.append('proxy environment variables: %s (a proxy can break the 127.0.0.1 health check)' % a(prox))
        st = worst(st, 'WARN')
    item('9.env', st, 'Environment: name, domain, IP, console, Windows, name resolution, local web trial', lines)


# ================================================================================================ forecast
def forecast():
    rows = []

    def st_of(k):
        return R.get(k, ('?',))[0]

    def reason(k, n=2):
        return ' / '.join(l.strip() for l in R.get(k, ('', '', []))[2][-n:])
    # step 1
    why = []
    if not ENV.get('admin'):
        why.append('not running as administrator')
    if not os.path.isdir(PAYLOAD) or not os.path.exists(os.path.join(PAYLOAD, 'MANIFEST.json')):
        why.append('payload\\ or MANIFEST.json missing from the package folder')
    if ENV.get('already'):
        why.append('[BLOCKED] a new SmartPN is already installed (nothing will be changed)')
    if ENV.get('rootbusy'):
        why.append('%s exists and is not empty' % ROOT)
    if ENV.get('port') == 'foreign':
        why.append('port %d is held by a program that is NOT our old SmartPN: %s' % (PORT, reason('1.port', 3)))
    if not ENV.get('disk_ok', True):
        why.append('not enough disk space: ' + reason('3.disk', 3))
    if ENV.get('port') == 'old':
        if not ENV.get('share_user_ok'):
            why.append('taking over the old version needs a second backup copy on the share, and the share is not writable')
        if ENV.get('share_user_ok') is False:
            pass
    if why:
        rows.append((1, 'check machine (+ take over old version)', 'WILL STOP', '; '.join(why)))
    elif ENV.get('port') == 'old':
        rows.append((1, 'check machine (+ take over old version)', 'WILL PASS (takes over the old version)', 'old version is backed up to this PC and the share, stopped, port released'))
    else:
        rows.append((1, 'check machine (+ take over old version)', 'WILL PASS', ''))
    # step 2 copy
    if not ENV.get('disk_ok', True):
        rows.append((2, 'copy files', 'WILL STOP', 'disk space'))
    else:
        rows.append((2, 'copy files', 'WILL PASS' if ENV.get('admin') else 'UNKNOWN', 'needs write access to %s (administrator)' % ROOT))
    rows.append((3, 'verify files (sha256)', 'WILL PASS' if ENV.get('manifest_ok') else 'WILL STOP', '' if ENV.get('manifest_ok') else 'package files missing or changed: ' + reason('8.av', 4)))
    rows.append((4, 'self-test python', 'WILL PASS' if ENV.get('bundled') else 'WILL STOP', '' if ENV.get('bundled') else reason('7.python', 2)))
    rows.append((5, 'create database', 'WILL PASS' if ENV.get('bundled') and ENV.get('admin') else ('WILL STOP' if not ENV.get('bundled') else 'UNKNOWN'), 'uses the bundled python + sqlite (tested in step 4 trial)'))
    rows.append((6, 'scheduled tasks', 'WILL PASS' if ENV.get('task_create') else 'WILL STOP', '' if ENV.get('task_create') else 'Task Scheduler refused: ' + reason('4.perm', 4)))
    rows.append((7, 'firewall rule', 'WILL PASS' if ENV.get('fw_add') else 'WILL STOP', '' if ENV.get('fw_add') else 'adding a rule refused: ' + reason('5.firewall', 3)))
    if ENV.get('bundled') and ENV.get('port') != 'foreign':
        rows.append((8, 'start server', 'WILL PASS (not provable before the install)', 'server start and port binding can only be proven by the install itself'))
    else:
        rows.append((8, 'start server', 'WILL STOP' if not ENV.get('bundled') else 'UNKNOWN', 'bundled python cannot run / port problem'))
    if ENV.get('loop_ok', True):
        rows.append((9, 'health check', 'WILL PASS', 'local web trial worked'))
    else:
        rows.append((9, 'health check', 'WILL STOP', reason('9.env', 4)))
    out('')
    out('=' * 72)
    out(' FORECAST: the 9 install steps')
    out('=' * 72)
    for n, nm, v, why in rows:
        out(' step %d  %-40s %s' % (n, nm, v))
        if why:
            out('         reason: ' + a(why)[:400])
    out('')
    out(' Not covered by this check-up (only the real install shows it): the new server really starting under SYSTEM at boot;')
    out(' a reboot starting it by itself; other computers reaching it by name. See the acceptance sheet.')
    stops = [r for r in rows if 'STOP' in r[2]]
    sysbad = R.get('6.share', ('PASS',))[0] == 'FAIL'
    out('=' * 72)
    out(' RESULT: %d install step(s) WILL STOP; share problems: %s; FAIL items: %s' % (
        len(stops), 'YES' if sysbad else 'no', ', '.join(k for k in ORDER if R[k][0] == 'FAIL') or 'none'))
    out(' Nothing was installed or stopped. Throw-away task / rule / files were deleted again.')
    out(' Photograph this window (or send the saved file) to Jim. Do NOT fix anything yourself.')
    out('=' * 72)
    return rows


def main():
    out('=' * 72)
    out(' SmartPN IE system - PRE-INSTALL CHECK-UP (reads only; installs and stops nothing)')
    out(' Computer: %s   Time: %s   User: %s   Package: %s' % (socket.gethostname(), datetime.now().strftime('%Y-%m-%d %H:%M:%S'), os.environ.get('USERNAME', '?'), a(PACK)))
    out(' Python used for this check-up: %s' % a(sys.executable))
    out('=' * 72)
    steps = [check_port_and_old, check_disk, check_permissions, check_firewall, check_share, check_python, check_av, check_env]
    for fn in steps:
        try:
            fn()
        except Exception as e:
            item('X.' + fn.__name__, 'WARN', 'the check "%s" itself crashed (this is a problem of the check-up, not proof of a machine fault)' % fn.__name__,
                 ['%s: %s' % (type(e).__name__, a(e))])
    forecast()
    host = re.sub(r'[^A-Za-z0-9_-]', '_', socket.gethostname())
    name = 'field_checkup_%s_%s.txt' % (host, datetime.now().strftime('%Y%m%d_%H%M%S'))
    text = '\r\n'.join(LINES) + '\r\n'
    ld = os.environ.get('SMARTPN_CHECKUP_LOCAL_DIR') or 'C:\\'
    lp = os.path.join(ld, name)
    try:
        with open(lp, 'w', encoding='ascii', errors='replace') as f:
            f.write(text)
        print('\nSaved on this computer: %s' % a(lp))
    except Exception as e:
        print('\nCould not save on this computer (%s): %s' % (type(e).__name__, a(e)))
    sh = share_dir()
    if sh:
        try:
            def cp():
                d = os.path.join(sh, 'field_reports')
                os.makedirs(d, exist_ok=True)
                shutil.copy2(lp, os.path.join(d, name))
                return os.path.join(d, name)
            print('Also saved to the share: %s' % a(with_timeout(cp, 30)))
        except Exception as e:
            print('Could not save to the share (%s) - photograph this window instead.' % type(e).__name__)
    bad = [k for k in ORDER if R[k][0] == 'FAIL']
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
