# -*- coding: utf-8 -*-
"""takeover.py -- "take over the OLD SmartPN" (installer step 1, only when the port is busy).

Why: on ME129 the port (5000) can already be held by the July version of SmartPN (python main program + watchdog, login page
printing three password-less accounts). Jim's ruling 2026-10-08: remove the old version, keep port 5000.
Rules (all printed on screen, ASCII only):
  1. Decide whether the port owner is OUR old version: program path (marker files on disk), executable (python), health page
     (/api/health 200 + login page markers). ALL THREE must match. Anything else => refuse, never touch it, say who holds the port.
  2. Back up the old database(s) and the whole old program folder to this computer AND to the share (print path + size).
  3. Stop the old scheduled tasks FIRST (disable, so they cannot start it again), then the watchdog, then the main program.
  4. netstat must show the port released; otherwise restore the old version and stop (no brute force).
  5. restore_old() puts the old tasks/processes back exactly as they were (used by the installer's roll-back).
Nothing in here deletes old program files. After a successful install the installer deletes the OLD scheduled tasks only
(their XML is saved in the backup); the old folder stays on disk (it is backed up) - Jim may delete it later.
"""
import csv
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
import urllib.request
import zipfile
from datetime import datetime

import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sched_guard as sg        # ★排程只准逐名白名單(C-1458);build_install_pack 會把 flask_backend/sched_guard.py 複製進安裝包資料夾(同一份,不手寫第二份)

NO_WINDOW = 0x08000000
MARKER_FILES = ('serve.py', 'watchdog.py', 'app.py', 'database.py')          # an old flask_backend folder has all four
LOGIN_MARKERS = ('IE Management', 'SmartPN', 'Atlas', 'tongcai', 'dianno', 'dacu')
SCRIPT_RE = re.compile(r'(serve|watchdog)\.py', re.I)
OUR_TASK_PREFIX = 'SmartPN IE '                                              # the NEW system's tasks: never treated as old   (只用來【跳過】,不用來刪/停任何東西)


class Takeover:
    def __init__(self, port, say, run, tool, backup_base, share_dir_fn):
        self.port, self.say, self.run, self.tool = port, say, run, tool
        self.backup_base = backup_base
        self.share_dir_fn = share_dir_fn
        self.found = None          # dict describing the old version (set by identify)
        self.tasks = []            # [{'name','xml','enabled','is_server'}]
        self.procs = []            # [{'pid','name','cmd','exe','role'}]
        self.backup = {}           # {'local':..., 'share':..., 'bytes':...}
        self.stopped = False
        self.tasks_deleted = False

    # ---------------------------------------------------------------- system queries
    def _ps(self, script, timeout=90):
        win = os.environ.get('SystemRoot', r'C:\Windows')
        exe = os.path.join(win, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
        r = self.run([exe, '-NoProfile', '-NonInteractive', '-Command', script], timeout=timeout)
        return r.stdout if r.returncode == 0 else ''

    @staticmethod
    def default_old_root():
        """Where the July version was installed on ME129. Rehearsal only: SMARTPN_OLD_DEFAULT_ROOT."""
        return os.environ.get('SMARTPN_OLD_DEFAULT_ROOT') or r'C:\smartpn-atlas-core'

    def python_processes(self):
        """All python processes with command line (PowerShell CIM; falls back to wmic)."""
        out = self._ps("Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' } | "
                       "Select-Object ProcessId,ParentProcessId,Name,ExecutablePath,CommandLine | ConvertTo-Json -Compress")
        rows = []
        try:
            d = json.loads(out) if out.strip() else []
            rows = d if isinstance(d, list) else [d]
        except Exception:
            rows = []
        res = [{'pid': int(r['ProcessId']), 'ppid': int(r.get('ParentProcessId') or 0), 'name': r.get('Name') or '',
                'exe': r.get('ExecutablePath') or '', 'cmd': r.get('CommandLine') or ''} for r in rows if r.get('ProcessId')]
        return res

    def process_info(self, pid):
        out = self._ps("Get-CimInstance Win32_Process -Filter \"ProcessId=%d\" | "
                       "Select-Object ProcessId,ParentProcessId,Name,ExecutablePath,CommandLine | ConvertTo-Json -Compress" % pid)
        try:
            r = json.loads(out)
            return {'pid': pid, 'ppid': int(r.get('ParentProcessId') or 0), 'name': r.get('Name') or '?',
                    'exe': r.get('ExecutablePath') or '', 'cmd': r.get('CommandLine') or ''}
        except Exception:
            return {'pid': pid, 'ppid': 0, 'name': '?', 'exe': '', 'cmd': ''}

    def port_owner_pids(self):
        r = self.run(['netstat', '-ano', '-p', 'TCP'], timeout=60)
        pids = []
        for line in r.stdout.splitlines():
            m = re.search(r'^\s*TCP\s+\S+:%d\s+\S+\s+LISTENING\s+(\d+)' % self.port, line)
            if m and int(m.group(1)) not in pids:
                pids.append(int(m.group(1)))
        return pids

    def port_free(self):
        return not self.port_owner_pids()

    def _http(self, path, timeout=8):
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d%s' % (self.port, path), timeout=timeout) as r:
                return r.status, r.read(200000).decode('utf-8', 'replace')
        except Exception as e:
            return None, '%s' % type(e).__name__

    # ---------------------------------------------------------------- 1. identify
    def describe_owner(self, pid):
        i = self.process_info(pid)
        return 'PID %d, program "%s", file "%s", command line "%s"' % (pid, i['name'], i['exe'] or '?', (i['cmd'] or '?')[:200])

    def candidate_dirs(self, procs):
        """Folders that could be the old flask_backend: absolute paths in python command lines, scheduled-task actions, the usual place."""
        c = []

        def add(p):
            p = os.path.normpath(p)
            if p and p not in c:
                c.append(p)
        for p in procs:
            for m in re.finditer(r'([A-Za-z]:[\\/][^"\s]*?)[\\/](serve|watchdog|app)\.py', p['cmd']):
                add(m.group(1))
        for t in self.list_tasks():
            for m in re.finditer(r'([A-Za-z]:[\\/][^"<>|]*?)[\\/](start\.bat|serve\.py|watchdog\.py|nightly_update[^\\/<>"]*|atlas_backup[^\\/<>"]*)', t['xml'], re.I):
                add(m.group(1))
        add(os.path.join(self.default_old_root(), 'flask_backend'))
        out = []
        for d in c:
            for cand in (d, os.path.join(d, 'flask_backend')):
                if os.path.isdir(cand) and all(os.path.isfile(os.path.join(cand, f)) for f in MARKER_FILES) and cand not in out:
                    out.append(cand)
        return out

    def identify(self):
        """Return (True, evidence_lines) when the port owner is our old SmartPN; (False, reason_lines) otherwise."""
        pids = self.port_owner_pids()
        if not pids:
            return False, ['nothing is listening on the port']
        owners = [self.process_info(p) for p in pids]
        procs = self.python_processes()
        by_pid = {p['pid']: p for p in procs}
        ev, why = [], []
        # (2) executable: the port owner must be a python program
        py_owner = [o for o in owners if re.match(r'python', o['name'], re.I)]
        if not py_owner:
            why.append('the program holding the port is not python: %s' % '; '.join(self.describe_owner(o['pid']) for o in owners))
            return False, why
        ev.append('executable: python (%s)' % ', '.join('PID %d %s' % (o['pid'], o['name']) for o in py_owner))
        # (1) program path: serve.py / watchdog.py in the command line of the owner or its watchdog parent chain, folder with marker files
        chain = []
        for o in py_owner:
            cur = by_pid.get(o['pid']) or o
            seen = set()
            while cur and cur['pid'] not in seen:
                seen.add(cur['pid'])
                chain.append(cur)
                cur = by_pid.get(cur.get('ppid'))
        scripted = [p for p in chain if SCRIPT_RE.search(p['cmd'] or '')]
        if not scripted:
            why.append('python holds the port but neither it nor its parent is running serve.py / watchdog.py: %s' % '; '.join(self.describe_owner(o['pid']) for o in py_owner))
            return False, why
        cands = self.candidate_dirs(procs)
        if not cands:
            why.append('serve.py / watchdog.py is running but no old SmartPN program folder (serve.py + watchdog.py + app.py + database.py together) was found')
            return False, why
        abs_dirs = []
        for p in scripted:
            for m in re.finditer(r'([A-Za-z]:[\\/][^"\s]*?)[\\/](serve|watchdog)\.py', p['cmd']):
                abs_dirs.append(os.path.normpath(m.group(1)).lower())
        be = None
        for d in cands:
            if not abs_dirs or d.lower() in abs_dirs:
                be = d
                break
        if be is None:
            why.append('the command line points to %s, which is not an old SmartPN folder' % ', '.join(sorted(set(abs_dirs))))
            return False, why
        ev.append('program path: %s (has serve.py, watchdog.py, app.py, database.py)' % be)
        # (3) health page features
        s, body = self._http('/api/health')
        s2, login = self._http('/login')
        marks = [m for m in LOGIN_MARKERS if m.lower() in (login or '').lower()]
        if s != 200 or s2 != 200 or not marks:
            why.append('the health page / login page do not look like SmartPN (health=%s, login=%s, markers=%s)' % (s, s2, marks))
            return False, why
        ev.append('health page: /api/health = 200; login page markers: %s' % ', '.join(marks))
        legacy = [m for m in ('tongcai', 'dianno', 'dacu') if m in (login or '')]
        if legacy:
            ev.append('login page still shows the old password-less accounts: %s' % ', '.join(legacy))
        self.found = {'be': be, 'root': os.path.dirname(be), 'owner_pids': [o['pid'] for o in py_owner]}
        return True, ev

    # ---------------------------------------------------------------- scheduled tasks
    def list_tasks(self):
        if getattr(self, '_tasks_cache', None) is not None:
            return self._tasks_cache
        r = self.run([self.tool('schtasks'), '/Query', '/FO', 'CSV', '/NH'], timeout=120)
        names = []
        for row in csv.reader(io.StringIO(r.stdout)):
            if row and row[0].strip() and not row[0].lower().startswith(('\\microsoft\\', 'info:')):
                n = row[0].strip()
                if n not in names:
                    names.append(n)
        res = []
        for n in names:
            short = n.lstrip('\\')
            if short.startswith(OUR_TASK_PREFIX):
                continue
            q = self.run([self.tool('schtasks'), '/Query', '/TN', n, '/XML'], timeout=60)
            if q.returncode != 0 or '<' not in q.stdout:
                continue
            res.append({'name': n, 'xml': q.stdout[q.stdout.index('<'):]})
        self._tasks_cache = res
        return res

    def old_tasks(self):
        """Scheduled tasks whose action runs something inside the old program folder."""
        root = self.found['root'].lower().replace('/', '\\')
        res = []
        for t in self.list_tasks():
            x = t['xml'].lower().replace('/', '\\')
            if root in x:
                is_server = bool(re.search(r'start\.bat|serve\.py|watchdog\.py', x))
                enabled = True
                m = re.search(r'<settings>.*?<enabled>\s*(true|false)\s*</enabled>', t['xml'], re.I | re.S)
                if m:
                    enabled = m.group(1).lower() == 'true'
                res.append({'name': t['name'], 'xml': t['xml'], 'enabled': enabled, 'is_server': is_server})
        return self._allow_only(res, 'old')

    def _allow_only(self, res, kind):
        """★C-1458 裁定二:要停/刪的舊排程只准【逐名白名單】(sg.OLD_SYSTEM_TASKS)。內容看起來像舊版、但名字不在白名單的 ⇒ 【不動】並報出來
        (不得「列出全部再用字串/正則判斷」就去停去刪——那會連 Jim 自己的 SMARTPN_* 排程一起刪)。"""
        allowed, refused = [], []
        for t in res:
            (allowed if sg.in_whitelist(t['name'], sg.OLD_SYSTEM_TASKS) else refused).append(t)
        self.refused_tasks = getattr(self, 'refused_tasks', [])
        for t in refused:
            if t['name'] not in [x['name'] for x in self.refused_tasks]:
                self.refused_tasks.append({'name': t['name'], 'kind': kind})
            self.say('  NOTE: scheduled task "%s" looks related to the old version (%s) but its NAME is not in the old-version allow-list %s - it was NOT touched. Handle it by hand if it matters.'
                     % (t['name'], kind, list(sg.OLD_SYSTEM_TASKS)))
            if t.get('is_server'):
                raise RuntimeError('an old scheduled task that starts the old server is not in the allow-list: "%s" (nothing was touched; stop it by hand, then run the installer again)' % t['name'])
        return allowed

    # ---------------------------------------------------------------- 2. backup
    @staticmethod
    def _tree_size(root, skip_dirs=('__pycache__',)):
        n = 0
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in skip_dirs]
            for f in fn:
                try:
                    n += os.path.getsize(os.path.join(dp, f))
                except OSError:
                    pass
        return n

    @staticmethod
    def _human(n):
        return '%.1f MB' % (n / 1048576.0) if n >= 1048576 else '%d KB' % max(1, n // 1024) if n else '0 bytes'

    def check_space(self):
        size = self._tree_size(self.found['root'])
        probe = self.backup_base
        while probe and not os.path.exists(probe):
            nxt = os.path.dirname(probe)
            if nxt == probe:
                break
            probe = nxt
        free = shutil.disk_usage(probe).free
        need = int(size * 1.5) + 2 * 1024 ** 3
        if free < need:
            raise RuntimeError('not enough disk space to back up the old version (old folder %s, free %s, need %s)'
                               % (self._human(size), self._human(free), self._human(need)))
        return size

    def make_backup(self, size_hint):
        be, root = self.found['be'], self.found['root']
        host = os.environ.get('COMPUTERNAME', 'host')
        tag = datetime.now().strftime('%Y%m%d_%H%M%S')
        local = os.path.join(self.backup_base, 'old_version_%s' % tag)
        os.makedirs(os.path.join(local, 'db'), exist_ok=True)
        # databases: consistent copy through sqlite's own backup API (the old server is still running)
        dbs = []
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d.lower() not in ('__pycache__', 'auto_backup', 'backup', 'backups', '.git', 'wheels')]
            for f in fn:
                if f.lower().endswith('.db'):
                    dbs.append(os.path.join(dp, f))
        if not dbs:
            self.say('  NOTE: no database file was found in the old folder (nothing to back up there).')
        for i, p in enumerate(dbs, 1):
            rel = os.path.relpath(p, root)
            dst = os.path.join(local, 'db', rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                s = sqlite3.connect('file:' + p.replace('\\', '/') + '?mode=ro', uri=True, timeout=30)
                d = sqlite3.connect(dst)
                s.backup(d)
                chk = d.execute('PRAGMA integrity_check').fetchone()[0]
                d.close()
                s.close()
                if chk != 'ok':
                    raise RuntimeError('integrity_check says %s' % chk)
            except Exception as e:
                raise RuntimeError('could not make a good copy of database %s (%s)' % (rel, type(e).__name__))
            self.say('  database copy: %s  (%s, integrity ok)' % (rel, self._human(os.path.getsize(dst))))
        # whole program folder -> one zip (databases are in db\ above; their live files are skipped)
        zpath = os.path.join(local, 'old_program_folder.zip')
        n = 0
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            for dp, dn, fn in os.walk(root):
                dn[:] = [d for d in dn if d not in ('__pycache__', '.git')]
                for f in fn:
                    if f.lower().endswith(('.db', '.db-wal', '.db-shm', '.pyc')):
                        continue
                    fp = os.path.join(dp, f)
                    try:
                        z.write(fp, os.path.relpath(fp, os.path.dirname(root)))
                        n += 1
                    except (OSError, PermissionError):
                        self.say('  NOTE: could not read %s (skipped)' % os.path.relpath(fp, root))
        with zipfile.ZipFile(zpath) as z:
            if z.testzip() is not None:
                raise RuntimeError('the program-folder zip is damaged')
        # list of the old scheduled tasks (their definitions), for a later manual look
        with open(os.path.join(local, 'old_scheduled_tasks.json'), 'w', encoding='utf-8') as f:
            json.dump([{'name': t['name'], 'enabled': t['enabled'], 'xml': t['xml']} for t in self.old_tasks()], f)
        total = sum(os.path.getsize(os.path.join(dp, f)) for dp, dn, fn in os.walk(local) for f in fn)
        self.say('  backup on this computer: %s   (%d files zipped; %s in total)' % (local, n, self._human(total)))
        share = (self.share_dir_fn() or '').strip()
        sdst = None
        if not share:
            self.say('  NOTE: no shared folder is configured; the backup exists only on this computer.')
        else:
            sdst = os.path.join(share, 'old_version_backup', '%s_%s' % (host, tag))
            try:
                def cp():
                    os.makedirs(os.path.dirname(sdst), exist_ok=True)
                    shutil.copytree(local, sdst)
                    return sum(os.path.getsize(os.path.join(dp, f)) for dp, dn, fn in os.walk(sdst) for f in fn)
                stotal = self._with_timeout(cp, 600)
                if stotal != total:
                    raise RuntimeError('the share copy is not the same size as the local copy (%d vs %d bytes)' % (stotal, total))
                self.say('  backup on the share:     %s   (%s, same size as the local copy)' % (sdst, self._human(stotal)))
            except Exception as e:
                self.say('  NOTE: the shared folder cannot be used right now (%s: %s).' % (type(e).__name__, str(e)[:160].encode('ascii', 'replace').decode()))
                self.say('        The old-version backup exists ONLY on this computer (one copy). This does not stop the install.')
                sdst = None
        self.say('  (This backup is only insurance. The new system does NOT reuse the old data.)')
        self.backup = {'local': local, 'share': sdst, 'bytes': total, 'tag': tag}
        return self.backup

    @staticmethod
    def _with_timeout(fn, seconds):
        import threading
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

    def finalize_backup(self, dest_root):
        """After a successful install: move the local backup into the backup_old folder under dest_root (same disk = instant); print path + size."""
        b = self.backup
        if not b or not b.get('local') or not os.path.isdir(b['local']):
            return
        dest = os.path.join(dest_root, 'backup_old', os.path.basename(b['local']))
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.move(b['local'], dest)
            b['local'] = dest
            try:
                os.rmdir(self.backup_base)
            except OSError:
                pass
        except Exception as e:
            self.say('  NOTE: could not move the old-version backup into %s (%s); it stays at %s' % (dest_root, type(e).__name__, b['local']))
        self.say('  old-version backup on this computer: %s   (%s)' % (b['local'], self._human(self._tree_size(b['local']))))

    # ---------------------------------------------------------------- 3/4. stop
    def process_group(self):
        """Old version processes: the port owner(s), their watchdog parents, children of those, and python programs whose command line is inside the old folder."""
        procs = self.python_processes()
        by_pid = {p['pid']: p for p in procs}
        root = self.found['root'].lower().replace('/', '\\')
        group = {}
        for pid in self.found['owner_pids']:
            cur = by_pid.get(pid)
            seen = set()
            while cur and cur['pid'] not in seen:
                seen.add(cur['pid'])
                if cur['pid'] == pid or SCRIPT_RE.search(cur['cmd'] or ''):
                    group[cur['pid']] = cur
                cur = by_pid.get(cur.get('ppid'))
        for p in procs:
            if root in (p['cmd'] or '').lower().replace('/', '\\') and SCRIPT_RE.search(p['cmd']):
                group[p['pid']] = p
        changed = True
        while changed:
            changed = False
            for p in procs:
                if p['pid'] not in group and p.get('ppid') in group:
                    group[p['pid']] = p
                    changed = True
        for g in group.values():
            g['role'] = 'watchdog' if re.search(r'watchdog\.py', g['cmd'] or '', re.I) else 'main program'
        return sorted(group.values(), key=lambda g: (0 if g['role'] == 'watchdog' else 1, g['pid']))

    def stop_old(self):
        self.tasks = self.old_tasks()
        group = self.process_group()
        self.procs = [dict(g) for g in group]
        # (a) scheduled tasks first: end + disable, so nothing can start the old version again
        if self.tasks:
            for t in self.tasks:
                self.run([self.tool('schtasks'), '/End', '/TN', t['name']], timeout=60)
                r, refused, msg = sg.disable_task(lambda a: self.run(a, timeout=60), t['name'], who='takeover.stop_old', say=self.say,
                                                  schtasks=self.tool('schtasks'), names=sg.OLD_SYSTEM_TASKS, require_ledger=False)
                if refused:
                    raise RuntimeError(msg)
                if r.returncode != 0:
                    raise RuntimeError('could not disable the old scheduled task "%s": %s' % (t['name'], (r.stdout + r.stderr).strip()[-120:]))
                self.say('  old scheduled task stopped and disabled: "%s"  (was %s)' % (t['name'], 'enabled' if t['enabled'] else 'already disabled'))
        else:
            self.say('  no scheduled task of the old version was found (nothing to disable).')
        # (b) watchdog, then main program
        for g in group:
            self.run(['taskkill', '/PID', str(g['pid']), '/F'], timeout=60)      # no /T on purpose: one process at a time, in order
            self.say('  stopped %s: PID %d (%s)' % (g['role'], g['pid'], g['name']))
            time.sleep(1.0)
        self.stopped = True
        # (c) the port must really be free
        for _ in range(30):
            if self.port_free():
                break
            time.sleep(0.5)
        if not self.port_free():
            raise RuntimeError('port %d is still in use after stopping the old version: %s'
                               % (self.port, '; '.join(self.describe_owner(p) for p in self.port_owner_pids())))
        self.say('  netstat confirms: port %d is free now.' % self.port)

    # ---------------------------------------------------------------- restore (roll-back)
    def restore_old(self):
        """Put the old version back the way it was. Returns (ok, lines)."""
        lines = []
        if not self.stopped and not self.tasks:
            return True, ['old version was not touched (nothing to restore)']
        if not self.port_free():
            # something (the half-installed new server) still holds the port: kill it by port first
            for pid in self.port_owner_pids():
                self.run(['taskkill', '/PID', str(pid), '/F', '/T'], timeout=60)
            for _ in range(20):
                if self.port_free():
                    break
                time.sleep(0.5)
        started = False
        for t in self.tasks:
            if t['enabled']:
                self.run([self.tool('schtasks'), '/Change', '/TN', t['name'], '/ENABLE'], timeout=60)
                lines.append('old scheduled task re-enabled: "%s"' % t['name'])
            else:
                lines.append('old scheduled task left disabled (it was disabled before): "%s"' % t['name'])
        for t in self.tasks:
            if t['enabled'] and t['is_server']:
                self.run([self.tool('schtasks'), '/Run', '/TN', t['name']], timeout=60)
                lines.append('old start task launched: "%s"' % t['name'])
                started = True
        if not started and self.procs:
            top = [p for p in self.procs if p['role'] == 'watchdog'] or self.procs[:1]
            for p in top:
                try:
                    env = dict(os.environ, ATLAS_PORT=str(self.port))
                    subprocess.Popen(p['cmd'], cwd=self.found['be'], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=NO_WINDOW | 0x00000008)
                    lines.append('old %s started again from its recorded command line' % p['role'])
                    started = True
                except Exception as e:
                    lines.append('could not start the old %s again (%s)' % (p['role'], type(e).__name__))
        ok = False
        for _ in range(60):
            s, _b = self._http('/api/health', timeout=4)
            if s == 200:
                ok = True
                break
            time.sleep(1.0)
        pids = self.port_owner_pids()
        lines.append('old version is %s on port %d%s' % ('BACK and answering' if ok else 'NOT answering', self.port,
                                                         (' (PID %s)' % ', '.join(str(p) for p in pids)) if pids else ''))
        return ok, lines

    # ---------------------------------------------------------------- dead old tasks (point to a path that does not exist)
    ABS_RE = re.compile(r'[A-Za-z]:\\[^"<>|\r\n]*?\.(?:bat|cmd|py|exe|ps1)\b', re.I)

    def stale_tasks(self, skip_names=()):
        """Old SmartPN/Atlas scheduled tasks whose action points to a file/folder that does NOT exist (they can never start anything)."""
        res = []
        skip = set(n.lstrip('\\') for n in skip_names)
        for t in self.list_tasks():
            x = t['xml']
            if t['name'].lstrip('\\') in skip:
                continue
            if not re.search(r'smartpn|atlas|flask_backend', t['name'] + x, re.I):
                continue
            cmd = re.search(r'<Command>(.*?)</Command>', x, re.S)
            arg = re.search(r'<Arguments>(.*?)</Arguments>', x, re.S)
            wd = re.search(r'<WorkingDirectory>(.*?)</WorkingDirectory>', x, re.S)
            c = (cmd.group(1).strip().strip('"') if cmd else '')
            reason = None
            if re.match(r'^[A-Za-z]:\\', c) and not os.path.exists(c):
                reason = 'program "%s" does not exist' % c
            else:
                for m in self.ABS_RE.finditer(arg.group(1) if arg else ''):
                    if not os.path.exists(m.group(0)):
                        reason = 'file "%s" does not exist' % m.group(0)
                        break
                if not reason and wd and re.match(r'^[A-Za-z]:\\', wd.group(1).strip()) and not os.path.isdir(wd.group(1).strip()):
                    reason = 'folder "%s" does not exist' % wd.group(1).strip()
            if reason:
                en = re.search(r'<Settings>.*?<Enabled>\s*(true|false)\s*</Enabled>', x, re.I | re.S)
                res.append({'name': t['name'], 'xml': x, 'enabled': (en.group(1).lower() == 'true') if en else True, 'reason': reason,
                            'command': c})
        return self._allow_only(res, 'dead')

    def disable_stale(self, stale):
        self.stale = stale
        for t in stale:
            self.run([self.tool('schtasks'), '/End', '/TN', t['name']], timeout=60)
            r, refused, msg = sg.disable_task(lambda a: self.run(a, timeout=60), t['name'], who='takeover.disable_stale', say=self.say,
                                              schtasks=self.tool('schtasks'), names=sg.OLD_SYSTEM_TASKS, require_ledger=False)
            if refused:
                raise RuntimeError(msg)
            self.say('  dead old scheduled task found: "%s" -> %s' % (t['name'], t['reason'].encode('ascii', 'replace').decode()))
            self.say('    action taken: disabled now (rc=%s); it will be DELETED when the install finishes. Nothing else was touched.' % r.returncode)
        if stale:
            base = self.backup_base
            os.makedirs(base, exist_ok=True)
            self.stale_file = os.path.join(base, 'dead_scheduled_tasks_%s.json' % datetime.now().strftime('%Y%m%d_%H%M%S'))
            with open(self.stale_file, 'w', encoding='utf-8') as f:
                json.dump([{'name': t['name'], 'enabled': t['enabled'], 'xml': t['xml']} for t in stale], f)

    def restore_stale(self):
        lines = []
        for t in getattr(self, 'stale', []):
            if t['enabled']:
                self.run([self.tool('schtasks'), '/Change', '/TN', t['name'], '/ENABLE'], timeout=60)
                lines.append('dead old scheduled task put back as it was (enabled): "%s"' % t['name'])
            else:
                lines.append('dead old scheduled task left as it was (disabled): "%s"' % t['name'])
        return lines

    def delete_stale(self, dest_root):
        for t in getattr(self, 'stale', []):
            _r, _refused, _msg = sg.delete_task(lambda a: self.run(a, timeout=60), t['name'], who='takeover.delete_stale', say=self.say,
                                                schtasks=self.tool('schtasks'), names=sg.OLD_SYSTEM_TASKS, require_ledger=False)
            if _refused:
                continue
            self.say('  dead old scheduled task DELETED: "%s" (its definition is saved in the file below)' % t['name'])
        f = getattr(self, 'stale_file', None)
        if f and os.path.exists(f):
            try:
                d = os.path.join(dest_root, 'backup_old')
                os.makedirs(d, exist_ok=True)
                shutil.move(f, os.path.join(d, os.path.basename(f)))
                self.say('  saved definition: %s' % os.path.join(d, os.path.basename(f)))
                try:
                    os.rmdir(self.backup_base)
                except OSError:
                    pass
            except Exception as e:
                self.say('  NOTE: could not move %s (%s)' % (f, type(e).__name__))

    def note_old_folders(self):
        """Old program folders that are still on disk. Never touched; only reported (install log + screen)."""
        found = []
        roots = []
        for d in self.candidate_dirs([]):
            r = os.path.dirname(d)
            if r not in roots:
                roots.append(r)
        dr = self.default_old_root()
        if os.path.isdir(dr) and dr not in roots:
            roots.append(dr)
        for r in roots:
            dbs = []
            tot = 0
            for dp, dn, fn in os.walk(r):
                dn[:] = [d for d in dn if d.lower() not in ('__pycache__', '.git')]
                for f in fn:
                    fp = os.path.join(dp, f)
                    try:
                        tot += os.path.getsize(fp)
                    except OSError:
                        pass
                    if f.lower().endswith('.db'):
                        dbs.append(os.path.relpath(fp, r))
            found.append({'path': r, 'bytes': tot, 'dbs': dbs})
            self.say('  OLD program folder still on disk, NOT touched and NOT deleted (kept as insurance): %s  (%s)' % (r, self._human(tot)))
            self.say('    it holds %d old database file(s)%s' % (len(dbs), (': ' + ', '.join(dbs[:6]) + (' ...' if len(dbs) > 6 else '')) if dbs else ''))
        return found

    # ---------------------------------------------------------------- after a successful install
    def remove_old_tasks(self):
        for t in self.tasks:
            _r, _refused, _msg = sg.delete_task(lambda a: self.run(a, timeout=60), t['name'], who='takeover.remove_old_tasks', say=self.say,
                                                schtasks=self.tool('schtasks'), names=sg.OLD_SYSTEM_TASKS, require_ledger=False)
            if _refused:
                continue
            self.say('  old scheduled task deleted: "%s" (its definition is saved in the backup)' % t['name'])
        self.tasks_deleted = True
