# -*- coding: utf-8 -*-
"""install_129.py -- SmartPN IE system one-time installer for ME129 (blank machine).

SCREEN OUTPUT IS ASCII ONLY (129 is a zh-TW cp950 console; non-ASCII text can be garbled or executed by cmd).
Runs with the BUNDLED python (payload\\python\\python.exe). No network, no login, no credential is used or needed.

Steps (any failure -> automatic rollback, and the failing step is printed):
  1 check machine    2 copy runtime+program    3 verify files (sha256)    4 self-test python
  5 create database (admin with the fixed first-login password, MUST change it at first login)
  6 scheduled tasks (boot start + daily backup)    7 firewall rule    8 start server    9 health check + admin login check
Environment (for rehearsal only; unset on the real machine):
  SMARTPN_ROOT   install root (default C:\\SmartPN)      SMARTPN_PORT   port (default 5000)
"""
import ctypes
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

import takeover
import sched_guard as sg          # ★排程只准逐名白名單、建/刪都留註冊紀錄(C-1458)

PACK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # folder that holds payload\ and installer\
PAYLOAD = os.path.join(PACK, 'payload')
ROOT = os.environ.get('SMARTPN_ROOT') or r'C:\SmartPN'
PORT = int(os.environ.get('SMARTPN_PORT') or 5000)
TASK_SERVER = 'SmartPN IE Server'
TASK_BACKUP = 'SmartPN IE Daily Backup'
FW_RULE = 'SmartPN IE %d' % PORT
BASE_BATCH = 11            # the install itself = batch 11; update packs must be numbered 12 and up
NO_WINDOW = 0x08000000
# Jim's ruling 2026-10-08: the administrator starts with this FIXED password; the system forces a change at the first login
# (the database is created with must_change_password=1 and step 9 REFUSES to finish unless the server confirms it).
DEFAULT_ADMIN_PW = 'abcd.1234'
STEPS = ['check machine (+ take over old version)', 'copy files', 'verify files', 'self-test python',
         'create database', 'scheduled tasks', 'firewall rule', 'start server', 'health check']

LOGF = None
LEDGER = []                # undo actions, newest last
STATE = {'root_existed': False, 'procs': [], 'tasks': [], 'fw': False}
BASELINE = {'port_busy': False}      # what was already true BEFORE the installer touched anything (pre-existing != caused by the install)
TK = {'obj': None}                    # the Takeover object when an old SmartPN is being taken over


class Fail(Exception):
    pass


def ascii_(s):
    return str(s).encode('ascii', 'replace').decode('ascii')


def say(msg=''):
    msg = ascii_(msg)
    print(msg)
    sys.stdout.flush()
    if LOGF:
        try:
            LOGF.write(msg + '\n')
            LOGF.flush()
        except Exception:
            pass


def tool(name):
    """Name of a system tool. Rehearsal only: SMARTPN_TOOL_SCHTASKS / SMARTPN_TOOL_NETSH can point to a recording stand-in so that
    a rehearsal never touches this machine's real scheduler / firewall. Unset on the real machine."""
    return os.environ.get('SMARTPN_TOOL_' + name.upper()) or name


def run(cmd, timeout=300, **kw):
    return subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW,
                          encoding=kw.pop('encoding', 'utf-8'), errors='replace', **kw)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def listening(port):
    s = socket.socket()
    s.settimeout(1)
    r = s.connect_ex(('127.0.0.1', port))
    s.close()
    return r == 0


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def step(n):
    say('')
    say('[%d/%d] %s ...' % (n, len(STEPS), STEPS[n - 1]))
    return n


# ----------------------------------------------------------------------------------------------
def share_dir():
    if os.environ.get('ATLAS_BACKUP_SHARE'):          # rehearsal only
        return os.environ['ATLAS_BACKUP_SHARE'].strip()
    try:
        with open(os.path.join(PAYLOAD, 'app', 'flask_backend', 'backup_target.json'), encoding='utf-8-sig') as f:
            return (json.load(f).get('unc') or '').strip()
    except Exception:
        return ''


def share_probe():
    """Can this computer use the shared folder (open, write, read, delete a tiny file)? Never raises; the install does NOT depend on it."""
    sh = share_dir()
    if not sh:
        return False, 'no shared folder is configured'
    host = socket.gethostname()

    def w():
        os.listdir(sh)
        f = os.path.join(sh, '_install_probe_%s.txt' % host)
        with open(f, 'w', encoding='utf-8') as fh:
            fh.write('probe')
        with open(f, encoding='utf-8') as fh:
            ok = fh.read() == 'probe'
        os.remove(f)
        return ok
    try:
        ok = takeover.Takeover._with_timeout(w, 25)
        return bool(ok), '' if ok else 'read-back did not match'
    except Exception as e:
        return False, ascii_('%s: %s' % (type(e).__name__, e))[:240]


def take_over_old(tk):
    say('')
    say('  --- Taking over the old version (its data is backed up first, then it is removed) ---')
    say('  a) backup')
    size = tk.check_space()
    tk.make_backup(size)
    LEDGER.append(('restore_old', tk))              # from here on, a failure puts the old version back (runs LAST in the roll-back)
    say('  b) stop the old version (scheduled tasks first, then watchdog, then the main program)')
    tk.stop_old()
    say('  c) done: the old version is stopped, port %d is free. Continuing with the normal install.' % PORT)


def s1_check():
    if os.name != 'nt':
        raise Fail('this installer is for Windows only')
    if not os.environ.get('SMARTPN_DRILL') and not is_admin():
        raise Fail('not running as administrator (right-click INSTALL_129.bat > Run as administrator, or click Yes on the permission prompt)')
    if not os.path.isdir(PAYLOAD) or not os.path.isfile(os.path.join(PAYLOAD, 'MANIFEST.json')):
        raise Fail('payload folder or MANIFEST.json is missing from the package (copy the WHOLE folder, not just the .bat)')
    marker = os.path.join(ROOT, 'app', 'flask_backend', 'data', 'atlas.db')
    if os.path.exists(marker) or os.path.exists(os.path.join(ROOT, 'INSTALLED.json')):
        say('[BLOCKED] SmartPN is already installed here: %s' % ROOT)
        say('Nothing was changed. Your data is safe. To update, use the Update button in the system.')
        sys.exit(2)
    if os.path.exists(ROOT) and os.listdir(ROOT):
        raise Fail('install folder %s already exists and is not empty (nothing was changed)' % ROOT)
    tk = takeover.Takeover(PORT, say, run, tool, os.environ.get('SMARTPN_OLD_BACKUP_DIR') or r'C:\SmartPN_old_backup', share_dir)
    owners = tk.port_owner_pids()
    if owners or listening(PORT):
        BASELINE['port_busy'] = True
        say('  Port %d is already in use. Checking whether it is the OLD SmartPN ...' % PORT)
        is_old, lines = tk.identify()
        if not is_old:
            who = '; '.join(tk.describe_owner(p) for p in owners) or 'unknown program'
            for l in lines:
                say('  - ' + l)
            raise Fail('port %d is in use by a program that is NOT the old SmartPN, so the installer did not touch it. Holder: %s' % (PORT, who))
        say('  YES - the old SmartPN holds the port (all three checks match):')
        for l in lines:
            say('    * ' + l)
        TK['obj'] = tk
    probe = os.path.dirname(ROOT.rstrip('\\/')) or ROOT
    while probe and not os.path.exists(probe):          # the install folder's parent may not exist yet: measure the nearest existing folder
        nxt = os.path.dirname(probe)
        if nxt == probe:
            break
        probe = nxt
    free = shutil.disk_usage(probe).free
    if free < 2 * 1024 ** 3:
        raise Fail('less than 2 GB free disk space')
    ok_share, why_share = share_probe()
    STATE['share_ok'] = ok_share
    if ok_share:
        say('  OK: the shared folder can be used (backups will keep two copies: this computer + the share).')
    else:
        say('  NOTE: the shared folder cannot be used right now. Raw message: %s' % why_share)
        say('        Backups will have ONE copy only (on this computer). Two copies come back by themselves once the share is opened')
        say('        (the network administrator must give this computer, ME129$, access to it). This does NOT stop the install.')
    if TK['obj'] is not None:
        take_over_old(TK['obj'])
    # dead old scheduled tasks (they point to a path that does not exist, so they can never start anything): disable now, delete at the end
    stale = tk.stale_tasks(skip_names=[t['name'] for t in tk.tasks])
    if stale:
        say('  Old SmartPN scheduled tasks that point to nothing:')
        tk.disable_stale(stale)
        LEDGER.append(('restore_stale', tk))
        TK['stale'] = tk
    STATE['old_folders'] = tk.note_old_folders()
    say('  OK: administrator=%s, port %d free, %.1f GB free' % (is_admin(), PORT, free / 1024 ** 3))


def s2_copy():
    STATE['root_existed'] = os.path.exists(ROOT)
    os.makedirs(ROOT, exist_ok=True)
    LEDGER.append(('rmtree', ROOT))
    n = 0
    for sub in ('python', 'app'):
        src = os.path.join(PAYLOAD, sub)
        dst = os.path.join(ROOT, sub)
        shutil.copytree(src, dst)
        n += sum(len(f) for _, _, f in os.walk(dst))
    say('  OK: copied %d files into %s' % (n, ROOT))


def s3_verify():
    with open(os.path.join(PAYLOAD, 'MANIFEST.json'), encoding='utf-8') as f:
        man = json.load(f)
    files = man['files']
    if not files:
        raise Fail('MANIFEST.json lists no files (empty list is never accepted)')
    bad = []
    for rel, h in files.items():
        p = os.path.join(ROOT, rel.replace('/', os.sep))
        if not os.path.isfile(p) or sha256(p) != h:
            bad.append(rel)
            if len(bad) >= 5:
                break
    if bad:
        raise Fail('file check failed (copy damaged?): %s' % ', '.join(bad))
    say('  OK: %d files match the manifest (sha256)' % len(files))


def pyexe():
    return os.path.join(ROOT, 'python', 'python.exe')


def s4_selftest():
    code = 'import sys,sqlite3,flask,waitress,openpyxl,werkzeug,jinja2;print("py",sys.version.split()[0],"flask",flask.__version__)'
    r = run([pyexe(), '-c', code], timeout=120, cwd=ROOT)
    if r.returncode != 0:
        raise Fail('bundled python self-test failed: %s' % (r.stderr or r.stdout)[-300:])
    say('  OK: %s' % r.stdout.strip())


def s6_database():
    app = os.path.join(ROOT, 'app')
    be = os.path.join(app, 'flask_backend')
    env = dict(os.environ, SMARTPN_ADMIN_PW=DEFAULT_ADMIN_PW, PYTHONIOENCODING='utf-8',
               ATLAS_IE_SPEC_XLSX=os.path.join(app, 'spec', 'IE_spec_Jim.xlsx'))
    env.pop('ATLAS_DB', None)
    r = run([pyexe(), os.path.join(be, 'make_db.py')], timeout=600, cwd=be, env=env)
    if r.returncode != 0:
        raise Fail('database creation failed: %s' % ascii_((r.stdout + r.stderr)[-300:]))
    say('  OK: %s' % r.stdout.strip().splitlines()[-1])
    with open(os.path.join(be, 'data', 'update_state.json'), 'w', encoding='utf-8') as f:
        json.dump({'batch': BASE_BATCH, 'at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')}, f)


def task_xml(kind):
    """Scheduled-task definition (XML so that 'stop after 72 hours' is switched OFF; SYSTEM account; runs without anyone logged in)."""
    py = pyexe()
    be = os.path.join(ROOT, 'app', 'flask_backend')
    boot = os.path.join(be, 'boot.py')
    if kind == 'server':
        trig = '<BootTrigger><Enabled>true</Enabled></BootTrigger>'
        args, limit = '"%s" run' % boot, 'PT0S'
        extra = '<RestartOnFailure><Interval>PT1M</Interval><Count>999</Count></RestartOnFailure>'
    else:
        trig = ('<CalendarTrigger><StartBoundary>2026-01-01T02:00:00</StartBoundary><Enabled>true</Enabled>'
                '<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>')
        args, limit = '"%s" backup' % boot, 'PT1H'
        extra = ''
    return ('<?xml version="1.0" encoding="UTF-16"?>\n'
            '<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
            '  <RegistrationInfo><Description>SmartPN IE system (%s)</Description></RegistrationInfo>\n'
            '  <Triggers>%s</Triggers>\n'
            '  <Principals><Principal id="Author"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>\n'
            '  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>'
            '<DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>'
            '<StartWhenAvailable>true</StartWhenAvailable><AllowStartOnDemand>true</AllowStartOnDemand><Enabled>true</Enabled>'
            '<ExecutionTimeLimit>%s</ExecutionTimeLimit>%s</Settings>\n'
            '  <Actions Context="Author"><Exec><Command>%s</Command><Arguments>%s</Arguments><WorkingDirectory>%s</WorkingDirectory></Exec></Actions>\n'
            '</Task>\n') % (kind, trig, limit, extra, py, args, be)


def s7_tasks():
    for name, kind in ((TASK_SERVER, 'server'), (TASK_BACKUP, 'backup')):
        xml = os.path.join(ROOT, 'task_%s.xml' % kind)
        with open(xml, 'w', encoding='utf-16') as f:
            f.write(task_xml(kind))
        r, _refused, _msg = sg.create_task(lambda a: run(a, timeout=60), [tool('schtasks'), '/Create', '/TN', name, '/XML', xml, '/F'], who='install_129.s7', say=say)
        if _refused:
            raise Fail(_msg)
        if r.returncode != 0:
            raise Fail('could not register scheduled task "%s": %s' % (name, ascii_((r.stdout + r.stderr).strip())[-200:]))
        STATE['tasks'].append(name)
        LEDGER.append(('task', name))
        q = run([tool('schtasks'), '/Query', '/TN', name], timeout=60)
        if q.returncode != 0:
            raise Fail('scheduled task "%s" was created but cannot be queried back' % name)
        say('  OK: task "%s" registered and found again' % name)


def s8_firewall():
    r = run([tool('netsh'), 'advfirewall', 'firewall', 'add', 'rule', 'name=%s' % FW_RULE, 'dir=in', 'action=allow',
             'protocol=TCP', 'localport=%d' % PORT, 'profile=any'], timeout=60)
    if r.returncode != 0:
        raise Fail('could not open the firewall for port %d: %s' % (PORT, ascii_((r.stdout + r.stderr).strip())[-200:]))
    STATE['fw'] = True
    LEDGER.append(('fw', FW_RULE))
    say('  OK: inbound TCP %d allowed (rule "%s")' % (PORT, FW_RULE))


def s9_start():
    be = os.path.join(ROOT, 'app', 'flask_backend')
    env = dict(os.environ, PYTHONIOENCODING='utf-8', ATLAS_PORT=str(PORT))
    env.pop('ATLAS_DB', None)
    log = open(os.path.join(be, 'data', 'boot_run.log'), 'ab')
    # the very same command the boot task runs
    p = subprocess.Popen([pyexe(), '-u', os.path.join(be, 'boot.py'), 'run'], cwd=be, env=env, stdout=log,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=0x00000008 | NO_WINDOW)
    STATE['procs'].append(p.pid)
    LEDGER.append(('kill', p.pid))
    t0 = time.time()
    while time.time() - t0 < 90:
        if listening(PORT):
            say('  OK: server is listening on port %d (started in %d s)' % (PORT, time.time() - t0))
            return
        if p.poll() is not None:
            raise Fail('the server process exited early (exit code %s); see %s' % (p.returncode, os.path.join(be, 'flask_boot.log')))
        time.sleep(1)
    raise Fail('server did not start within 90 seconds')


def http(path, data=None, method=None):
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (PORT, path), data=data,
                                 headers={'Content-Type': 'application/json'}, method=method)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, r.read().decode('utf-8', 'replace')


def s10_health():
    ok = 0
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            if http('/api/health')[0] == 200:
                ok += 1
                if ok >= 3:
                    break
        except Exception:
            ok = 0
        time.sleep(1.5)
    else:
        raise Fail('health page did not return 200')
    say('  OK: /api/health = 200 (3 times in a row)')
    s, body = http('/api/login', json.dumps({'username': 'admin', 'password': DEFAULT_ADMIN_PW}).encode('utf-8'), 'POST')
    if s != 200:
        raise Fail('administrator login check failed')
    if json.loads(body).get('must_change_password') is not True:
        raise Fail('administrator is NOT forced to change the first-login password (this must never be skipped)')
    say('  OK: administrator can log in with the first-login password, and the server forces a password change')
    s, _ = http('/login')
    if s != 200:
        raise Fail('login page is not served')
    say('  OK: login page 200')


def _force_rw(fn, path, exc):
    """rmtree helper: clear the read-only flag and retry (files copied from an install folder are often read-only)."""
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    fn(path)


def rollback():
    say('')
    say('Rolling back (restoring this machine to its state before the install) ...')
    left = []
    for kind, what in reversed(LEDGER):
        try:
            if kind == 'kill':
                run(['taskkill', '/PID', str(what), '/F', '/T'], timeout=60)
                for _ in range(20):
                    if not listening(PORT):
                        break
                    time.sleep(0.5)
            elif kind == 'restore_stale':
                for l in what.restore_stale():
                    say('  [old version] ' + l)
            elif kind == 'restore_old':
                ok_old, lines_old = what.restore_old()
                for l in lines_old:
                    say('  [old version] ' + l)
                STATE['old_restored'] = ok_old
                if what.backup:
                    say('  [old version] the old-version backup is kept at: %s' % what.backup.get('local'))
                if not ok_old:
                    left.append('the OLD version did not come back on port %d (it was removed by the take-over and could not be restored)' % PORT)
            elif kind == 'task':
                sg.delete_task(lambda a: run(a, timeout=60), what, who='install_129.rollback', say=say, schtasks=tool('schtasks'))
            elif kind == 'fw':
                run([tool('netsh'), 'advfirewall', 'firewall', 'delete', 'rule', 'name=%s' % what], timeout=60)
            elif kind == 'rmtree':
                ok = False
                last = ''
                for _ in range(30):
                    try:
                        shutil.rmtree(what, onerror=_force_rw)
                        ok = True
                        break
                    except OSError as e:
                        last = '%s %s' % (type(e).__name__, getattr(e, 'filename', ''))
                        time.sleep(1)
                if not ok and os.path.exists(what):
                    left.append('folder %s (%s)' % (what, last))
        except Exception as e:
            left.append('%s %s (%s)' % (kind, what, type(e).__name__))
    # strict check: did we really get back to the starting point?
    if listening(PORT):
        if not BASELINE['port_busy']:
            left.append('port %d still listening (it was free before the install, so this is left over from the install)' % PORT)
        elif TK['obj'] is None:
            say('  NOTE: port %d was already in use BEFORE the install (not caused by the installer, not touched). This is not a roll-back problem.' % PORT)
        elif STATE.get('old_restored'):
            say('  NOTE: port %d is in use by the OLD version, which was put back as it was. This is expected.' % PORT)

    for t in STATE['tasks']:
        if run([tool('schtasks'), '/Query', '/TN', t], timeout=60).returncode == 0:
            left.append('task %s still exists' % t)
    return left


def main():
    global LOGF
    try:
        LOGF = open(os.path.join(os.environ.get('TEMP', '.'), 'smartpn_install_%s.log' % datetime.now().strftime('%Y%m%d_%H%M%S')), 'w', encoding='ascii', errors='replace')
    except Exception:
        LOGF = None
    say('=' * 60)
    say(' SmartPN IE system - installer for ME129')
    say(' Install folder: %s   Port: %d' % (ROOT, PORT))
    say(' No internet, no login and no credential is needed.')
    say('=' * 60)
    fns = [s1_check, s2_copy, s3_verify, s4_selftest, s6_database, s7_tasks, s8_firewall, s9_start, s10_health]
    cur = 0
    try:
        for i, fn in enumerate(fns, 1):
            cur = step(i)
            fn()
    except SystemExit:
        raise
    except Exception as e:
        reason = ascii_(e if isinstance(e, Fail) else '%s: %s' % (type(e).__name__, e))
        say('')
        say('[X] STOPPED at step %d of %d: %s' % (cur, len(STEPS), STEPS[cur - 1]))
        say('    Reason: %s' % reason)
        left = rollback()
        if left:
            say('[!] Roll-back is NOT complete. Still present: %s' % '; '.join(left))
            say('    Do not run the installer again. Take a photo of this whole window and send it to Jim.')
        else:
            say('[X] Roll-back finished: this machine is back to the state before the install. Nothing was left behind.')
            say('    Take a photo of this whole window and send it to Jim.')
        return 1
    tk = TK['obj']
    if tk is not None and tk.stopped:
        say('')
        say('Removing the old version ...')
        try:
            tk.remove_old_tasks()
        except Exception as e:
            say('  NOTE: could not delete an old scheduled task (%s). It is disabled, so it cannot start. Tell Jim.' % type(e).__name__)
        say('  The old program folder was NOT deleted (it is backed up): %s' % tk.found['root'])
        tk.finalize_backup(ROOT)
        say('  old-version backup on the share: %s' % (tk.backup.get('share') or '(none - the shared folder was not available; this computer holds the only copy)'))
    st = TK.get('stale')
    if st is not None:
        say('')
        say('Removing the dead old scheduled tasks ...')
        st.delete_stale(ROOT)
    for of in STATE.get('old_folders') or []:
        say('  Old folder kept on disk (not touched): %s  (%.1f GB, %d old database file(s))' % (of['path'], of['bytes'] / 1024 ** 3, len(of['dbs'])))
    with open(os.path.join(ROOT, 'INSTALLED.json'), 'w', encoding='utf-8') as f:
        json.dump({'installed_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'batch': BASE_BATCH, 'port': PORT, 'share_ok': STATE.get('share_ok'),
                   'old_folders': [{'path': o['path'], 'bytes': o['bytes'], 'databases': o['dbs']} for o in (STATE.get('old_folders') or [])]}, f)
    name = socket.gethostname()
    say('')
    say('=' * 60)
    say('[OK] SmartPN IE system is installed and running.')
    say('     Open in a browser:  http://%s:%d' % (name, PORT))
    say('     Log in as:  admin    Password:  %s' % DEFAULT_ADMIN_PW)
    say('     The system will ask you to change this password at the first login. That is NORMAL.')
    say('     After changing it, tell Jim right away that it is done.')
    if tk is not None and tk.stopped:
        say('     The OLD version was backed up, stopped and replaced (its data is NOT carried over).')
    if STATE.get('share_ok') is False:
        say('     NOTE: the shared folder is not open yet, so backups have only ONE copy (on this computer).')
        say('           The second copy starts again by itself once the network administrator opens the share.')
    say('=' * 60)
    return 0


if __name__ == '__main__':
    sys.exit(main())
