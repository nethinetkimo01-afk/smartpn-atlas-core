# -*- coding: utf-8 -*-
"""field_report.py -- run ONCE after installing on ME129. Collects the facts that only the real machine can show and
writes them into one ASCII text file, saved locally and copied to the shared folder.

Items: scheduled tasks registered / firewall rule created / SYSTEM identity can write to the share /
       connection-address file created / health page code / number of accounts in the database.
SCREEN AND FILE ARE ASCII ONLY (cp950 console).  Uses the INSTALLED python (C:\\SmartPN\\python\\python.exe).
Rehearsal only: SMARTPN_ROOT, SMARTPN_PORT, SMARTPN_DRILL, SMARTPN_TOOL_SCHTASKS / SMARTPN_TOOL_NETSH.
"""
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sched_guard as sg          # ★排程只准逐名白名單(C-1458)

ROOT = os.environ.get('SMARTPN_ROOT') or r'C:\SmartPN'
PORT = int(os.environ.get('SMARTPN_PORT') or 5000)
DRILL = bool(os.environ.get('SMARTPN_DRILL'))
TASK_SERVER = 'SmartPN IE Server'
TASK_BACKUP = 'SmartPN IE Daily Backup'
TASK_PROBE = 'SmartPN IE Probe'
FW_RULE = 'SmartPN IE %d' % PORT
NS = {'t': 'http://schemas.microsoft.com/windows/2004/02/mit/task'}
NO_WINDOW = 0x08000000
LINES = []
ITEMS = []


def a(s):
    return str(s).encode('ascii', 'replace').decode('ascii')


def out(s=''):
    s = a(s)
    LINES.append(s)
    print(s)
    sys.stdout.flush()


def tool(name):
    return os.environ.get('SMARTPN_TOOL_' + name.upper()) or name


def run(cmd, timeout=90):
    return subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW, encoding='utf-8', errors='replace')


def item(n, title, ok, detail):
    ITEMS.append((n, title, ok, detail))
    out('')
    out('[%d] %s : %s' % (n, title, 'PASS' if ok else 'FAIL'))
    for d in detail:
        out('      ' + d)


def be_dir():
    return os.path.join(ROOT, 'app', 'flask_backend')


def share_dir():
    if os.environ.get('ATLAS_BACKUP_SHARE'):          # rehearsal only
        return os.environ['ATLAS_BACKUP_SHARE'].strip()
    try:
        with open(os.path.join(be_dir(), 'backup_target.json'), encoding='utf-8-sig') as f:
            return (json.load(f).get('unc') or '').strip()
    except Exception:
        return ''


def ps_json(cmd):
    r = run(['powershell', '-NoProfile', '-NonInteractive', '-Command', cmd + ' | ConvertTo-Json -Compress'], timeout=60)
    try:
        return json.loads(r.stdout) if r.stdout.strip() else None
    except Exception:
        return None


# ----------------------------------------------------------------------------------------------
def check_tasks():
    det = []
    ok_all = True
    for name, want_boot in ((TASK_SERVER, True), (TASK_BACKUP, False)):
        q = run([tool('schtasks'), '/Query', '/TN', name, '/XML'])
        if q.returncode != 0:
            det.append('task "%s": NOT FOUND (query failed)' % name)
            ok_all = False
            continue
        try:
            xml = q.stdout[q.stdout.index('<'):]
            root = ET.fromstring(re.sub(r'^<\?xml[^>]*\?>', '', xml.strip()).encode('utf-8'))
        except Exception as e:
            det.append('task "%s": registered but its definition could not be read (%s)' % (name, type(e).__name__))
            ok_all = False
            continue
        uid = (root.findtext('t:Principals/t:Principal/t:UserId', default='?', namespaces=NS) or '?')
        boot = root.find('t:Triggers/t:BootTrigger', NS) is not None
        limit = root.findtext('t:Settings/t:ExecutionTimeLimit', default='?', namespaces=NS)
        enabled = (root.findtext('t:Settings/t:Enabled', default='true', namespaces=NS) or 'true').lower() == 'true'
        cmd = root.findtext('t:Actions/t:Exec/t:Command', default='?', namespaces=NS)
        good = enabled and uid in ('S-1-5-18', 'SYSTEM') and ((boot and limit == 'PT0S') if want_boot else True) and os.path.exists(cmd)
        extra = ''
        if not DRILL:
            info = ps_json("Get-ScheduledTask -TaskName '%s' | Get-ScheduledTaskInfo | Select-Object LastTaskResult,@{n='Last';e={$_.LastRunTime.ToString('s')}},@{n='Next';e={$_.NextRunTime.ToString('s')}}" % name)
            st = ps_json("(Get-ScheduledTask -TaskName '%s').State.ToString()" % name)
            if info:
                extra = ' state=%s last_result=%s last_run=%s next_run=%s' % (st, info.get('LastTaskResult'), info.get('Last'), info.get('Next'))
        det.append('task "%s": %s | run-as=%s | boot-trigger=%s | time-limit=%s | program-exists=%s%s' % (
            name, 'registered' if good else 'REGISTERED BUT WRONG', uid, boot, limit, os.path.exists(cmd), extra))
        ok_all = ok_all and good
    item(1, 'Scheduled tasks (start at boot + daily backup)', ok_all, det)
    return ok_all


def check_firewall():
    det = []
    ok = False
    if DRILL:
        r = run([tool('netsh'), 'advfirewall', 'firewall', 'show', 'rule', 'name=%s' % FW_RULE])
        ok = r.returncode == 0 and ('localport=%d' % PORT) in (r.stdout or '')
        det.append('rule "%s": %s' % (FW_RULE, 'found' if ok else 'NOT FOUND'))
    else:
        rule = ps_json("Get-NetFirewallRule -DisplayName '%s' | Select-Object DisplayName,Enabled,Direction,Action" % FW_RULE)
        pf = ps_json("Get-NetFirewallRule -DisplayName '%s' | Get-NetFirewallPortFilter | Select-Object Protocol,LocalPort" % FW_RULE)
        if isinstance(rule, list):
            rule = rule[0] if rule else None
        if isinstance(pf, list):
            pf = pf[0] if pf else None
        if not rule:
            det.append('rule "%s": NOT FOUND' % FW_RULE)
        else:
            # Enabled: 1/True, Direction: 1 = Inbound, Action: 2 = Allow
            ok = bool(rule.get('Enabled') in (1, True, 'True')) and rule.get('Direction') in (1, 'Inbound') and rule.get('Action') in (2, 'Allow') \
                and pf is not None and str(pf.get('LocalPort')) == str(PORT) and str(pf.get('Protocol')) in ('TCP', '6')
            det.append('rule "%s": enabled=%s direction=%s action=%s protocol=%s port=%s' % (
                FW_RULE, rule.get('Enabled'), rule.get('Direction'), rule.get('Action'), (pf or {}).get('Protocol'), (pf or {}).get('LocalPort')))
    item(2, 'Firewall rule (inbound TCP %d)' % PORT, ok, det)
    return ok


def check_system_share():
    """Run a one-shot task AS SYSTEM (the same identity the boot/backup tasks use) that writes a probe file to the share."""
    det = []
    be = be_dir()
    py = os.path.join(ROOT, 'python', 'python.exe')
    res_file = os.path.join(ROOT, 'field_probe_result.json')
    try:
        os.remove(res_file)
    except OSError:
        pass
    xml = os.path.join(ROOT, 'task_probe.xml')
    with open(xml, 'w', encoding='utf-16') as f:
        f.write('<?xml version="1.0" encoding="UTF-16"?>\n<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
                '<RegistrationInfo><Description>SmartPN IE one-shot probe (deleted right after use)</Description></RegistrationInfo>\n'
                '<Principals><Principal id="Author"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>\n'
                '<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>'
                '<StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><AllowStartOnDemand>true</AllowStartOnDemand><Enabled>true</Enabled>'
                '<ExecutionTimeLimit>PT5M</ExecutionTimeLimit></Settings>\n'
                '<Actions Context="Author"><Exec><Command>%s</Command><Arguments>"%s" probe</Arguments><WorkingDirectory>%s</WorkingDirectory></Exec></Actions>\n</Task>\n'
                % (py, os.path.join(be, 'boot.py'), be))
    ok = False
    try:
        r, _refused, _msg = sg.create_task(run, [tool('schtasks'), '/Create', '/TN', TASK_PROBE, '/XML', xml, '/F'], who='field_report.probe')
        if _refused:
            raise RuntimeError(_msg)
        if r.returncode != 0:
            det.append('could not create the one-shot probe task (needs administrator): %s' % a((r.stdout + r.stderr).strip())[-150:])
        else:
            run([tool('schtasks'), '/Run', '/TN', TASK_PROBE])
            t0 = time.time()
            while time.time() - t0 < 90 and not os.path.exists(res_file):
                time.sleep(1.5)
            if os.path.exists(res_file):
                time.sleep(0.5)
                with open(res_file, encoding='utf-8') as f:
                    res = json.load(f)
                ok = bool(res.get('write_ok'))
                det.append('probe ran as user "%s" on %s' % (a(res.get('user')), a(res.get('host'))))
                det.append('write a file into the share, read it back, delete it: %s' % ('WORKED' if ok else 'FAILED'))
                if not ok:
                    det.append('error: %s' % a(res.get('error')))
            else:
                det.append('the probe task did not report back within 90 seconds')
    finally:
        sg.delete_task(run, TASK_PROBE, who='field_report.probe', schtasks=tool('schtasks'))
        for f in (xml,):
            try:
                os.remove(f)
            except OSError:
                pass
    det.append('share: %s' % a(share_dir()))
    item(3, 'SYSTEM identity can write to the share', ok, det)
    return ok


def check_address():
    det = []
    fname = '連線位址.txt'          # the Chinese file name (written by boot.py)

    def load(p):
        try:
            return (p, open(p, encoding='utf-8-sig').read())
        except Exception:
            return None
    found_local = load(os.path.join(ROOT, fname))
    sh = share_dir()
    found_share = None
    try:
        if sh.startswith('\\\\') or DRILL:
            found_share = load(os.path.join(sh, fname))
    except Exception as e:
        det.append('share not readable from here: %s' % type(e).__name__)
    for label, f in (('local copy', found_local), ('share copy', found_share)):
        if f:
            urls = re.findall(r'http://\S+', f[1])
            age = int(time.time() - os.path.getmtime(f[0]))
            det.append('%s: present (%d s old) %s' % (label, age, ' '.join(a(u) for u in urls[:2])))
        else:
            det.append('%s: NOT FOUND' % label)
    if not (found_local or found_share):
        det.append('hint: the file is written about 1 minute after the computer starts the system, and every 6 hours. If you just installed, wait 2 minutes and run this report again.')
    ok = bool(found_local)          # the local copy must exist; the share copy depends on item 3
    item(4, 'Connection-address file (connect address .txt) created', ok, det)
    return ok


def check_health():
    det = []
    ok = True
    for label, host in (('127.0.0.1', '127.0.0.1'), ('computer name', socket.gethostname())):
        try:
            with urllib.request.urlopen('http://%s:%d/api/health' % (host, PORT), timeout=15) as r:
                code = r.status
        except Exception as e:
            code = '%s' % type(e).__name__
        det.append('GET /api/health via %s -> %s' % (label, code))
        ok = ok and code == 200
    item(5, 'Health page', ok, det)
    return ok


def check_accounts():
    det = []
    ok = False
    dbp = os.path.join(be_dir(), 'data', 'atlas.db')
    try:
        c = sqlite3.connect('file:' + dbp.replace('\\', '/') + '?mode=ro', uri=True)
        rows = c.execute('SELECT username, role, active FROM sys_users').fetchall()
        n_models = c.execute('SELECT COUNT(*) FROM model').fetchone()[0]
        c.close()
        det.append('accounts in the database: %d -> %s' % (len(rows), ', '.join('%s(%s)' % (a(r[0]), r[1]) for r in rows)))
        det.append('models in the database: %d' % n_models)
        # 2026-10-14 (C1 closed): a fresh install has NO account and no default password; after Jim moves the database in, the jim account exists.
        names = [str(r[0]).lower() for r in rows]
        ok = (len(rows) == 0 and n_models == 0) or ('jim' in names)
    except Exception as e:
        det.append('cannot read the database: %s' % type(e).__name__)
    item(6, 'Database has NO account yet (fresh install) or the jim account (after the database move); no default password', ok, det)
    return ok


def main():
    if not os.path.isdir(ROOT):
        print('[X] SmartPN is not installed on this machine (%s not found). Nothing to report.' % ROOT)
        return 2
    out('=' * 64)
    out(' SmartPN IE system - FIELD REPORT (ME129)')
    out(' Computer: %s    Time: %s    Install folder: %s' % (socket.gethostname(), datetime.now().strftime('%Y-%m-%d %H:%M:%S'), ROOT))
    out('=' * 64)
    results = [check_tasks(), check_firewall(), check_system_share(), check_address(), check_health(), check_accounts()]
    out('')
    out('=' * 64)
    out(' RESULT: %d of %d items PASS' % (sum(1 for r in results if r), len(results)))
    if all(results):
        out(' ALL PASS. Tell Jim "field report all pass".')
    else:
        out(' Some items FAILED. Do NOT try to fix anything. Photograph this window (or send the saved file) to Jim.')
    out('=' * 64)
    name = 'field_report_%s_%s.txt' % (re.sub(r'[^A-Za-z0-9_-]', '_', socket.gethostname()), datetime.now().strftime('%Y%m%d_%H%M%S'))
    text = '\r\n'.join(LINES) + '\r\n'
    p = os.path.join(ROOT, name)
    with open(p, 'w', encoding='ascii', errors='replace') as f:
        f.write(text)
    print('')
    print('Saved on this computer: %s' % a(p))
    sh = share_dir()
    if sh.startswith('\\\\') or DRILL:
        try:
            d =os.path.join(sh, 'field_reports')
            os.makedirs(d, exist_ok=True)
            shutil.copy2(p, os.path.join(d, name))
            print('Also saved to the share: %s' % a(os.path.join(d, name)))
        except Exception as e:
            print('Could not save to the share (%s) - photograph this window instead.' % type(e).__name__)
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
