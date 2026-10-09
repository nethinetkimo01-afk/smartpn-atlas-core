# -*- coding: utf-8 -*-
"""演練用的「系統工具替身」:schtasks / netsh。只記帳、不碰這台機器真的排程器與防火牆。
用法(由 fake_schtasks.cmd / fake_netsh.cmd 呼叫):python fake_tool.py schtasks|netsh <原本的參數…>
帳本資料夾:環境變數 SHIM_LEDGER。SHIM_FAIL_TASK=<排程名稱> → 建那個名稱時回「拒絕存取」(演練失敗還原用)。
"""
import json
import os
import shutil
import sys

L = os.environ['SHIM_LEDGER']
os.makedirs(os.path.join(L, 'tasks'), exist_ok=True)
tool, args = sys.argv[1], sys.argv[2:]


def opt(flag):
    for i, a in enumerate(args):
        if a.upper() == flag.upper() and i + 1 < len(args):
            return args[i + 1]
    return None


if tool == 'schtasks':
    cmd = args[0].upper()
    name = opt('/TN')
    safe = (name or '').lstrip('\\').replace(' ', '_')
    f = os.path.join(L, 'tasks', safe + '.xml')
    if cmd == '/CREATE':
        if os.environ.get('SHIM_FAIL_TASK') and os.environ['SHIM_FAIL_TASK'] == name:
            print('ERROR: Access is denied.')
            sys.exit(1)
        shutil.copy2(opt('/XML'), f)
        print('SUCCESS: The scheduled task "%s" has successfully been created.' % name)
    elif cmd == '/QUERY' and opt('/FO') is not None and name is None:
        for fn in sorted(os.listdir(os.path.join(L, 'tasks'))):
            if fn.endswith('.xml'):
                print('"' + chr(92) + '%s","N/A","Ready"' % fn[:-4].replace('_', ' '))
        sys.exit(0)
    elif cmd == '/END':
        print('SUCCESS: The scheduled task "%s" has been terminated.' % name)
        sys.exit(0 if os.path.exists(f) else 1)
    elif cmd == '/CHANGE':
        if not os.path.exists(f):
            sys.exit(1)
        import re as _re
        x = open(f, encoding='utf-16').read()
        flag = 'true' if any(a.upper() == '/ENABLE' for a in args) else 'false'
        if _re.search(r'<Settings>.*?<Enabled>', x, _re.S):
            x = _re.sub(r'(<Settings>.*?<Enabled>)(true|false)(</Enabled>)', lambda m: m.group(1) + flag + m.group(3), x, count=1, flags=_re.S)
        else:
            x = x.replace('<Settings>', '<Settings><Enabled>%s</Enabled>' % flag, 1)
        open(f, 'w', encoding='utf-16').write(x)
        print('SUCCESS: The parameters of scheduled task "%s" have been changed.' % name)
        sys.exit(0)
    elif cmd == '/QUERY':
        if not os.path.exists(f):
            sys.exit(1)
        if opt('/XML') is not None or '/XML' in [a.upper() for a in args]:
            print(open(f, encoding='utf-16').read())
        sys.exit(0)
    elif cmd == '/RUN':
        # 演練:用「目前這個身分」同步跑任務定義裡的動作(真機上是 SYSTEM;這裡只能驗流程,驗不了身分/GPO)
        if not os.path.exists(f):
            sys.exit(1)
        import re
        import subprocess
        x = open(f, encoding='utf-16').read()
        c = re.search(r'<Command>(.*?)</Command>', x, re.S).group(1)
        ar = re.search(r'<Arguments>(.*?)</Arguments>', x, re.S)
        wd = re.search(r'<WorkingDirectory>(.*?)</WorkingDirectory>', x, re.S)
        full = '"%s" %s' % (c, ar.group(1) if ar else '')
        if name == 'SmartPN IE Probe':
            subprocess.run(full, shell=True, cwd=wd.group(1) if wd else None)
        else:      # a real 'schtasks /Run' returns at once and the program keeps running: detach it
            subprocess.Popen(full, shell=True, cwd=wd.group(1) if wd else None, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=0x08000000 | 0x00000008)
        print('SUCCESS: Attempted to run the scheduled task "%s".' % name)
    elif cmd == '/DELETE':
        if os.path.exists(f):
            os.remove(f)
        print('SUCCESS')
    else:
        sys.exit(2)
elif tool == 'netsh':
    p = os.path.join(L, 'fw.json')
    rules = json.load(open(p)) if os.path.exists(p) else []
    joined = ' '.join(args)
    name = [a.split('=', 1)[1] for a in args if a.lower().startswith('name=')]
    if 'add' in args and 'rule' in args:
        if os.environ.get('SHIM_FAIL_FW'):
            print('The requested operation requires elevation.')
            sys.exit(1)
        rules.append({'name': name[0] if name else '', 'args': joined})
        print('Ok.')
    elif 'show' in args:
        hit = [r for r in rules if r['name'] == (name[0] if name else '')]
        if not hit:
            sys.exit(1)
        m = [a for a in hit[0]['args'].split() if a.lower().startswith('localport=')]
        print('Rule Name: %s\n%s' % (hit[0]['name'], m[0] if m else ''))
        sys.exit(0)
    elif 'delete' in args:
        rules = [r for r in rules if r['name'] != (name[0] if name else '')]
        print('Ok.')
    json.dump(rules, open(p, 'w'))
