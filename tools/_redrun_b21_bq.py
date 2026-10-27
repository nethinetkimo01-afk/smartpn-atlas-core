# -*- coding: utf-8 -*-
"""第 21 批:要開瀏覽器的量測件依序經 heavy.py run 4 起(一件一趟;已落檔且 HEAD 相同的不重跑)。
heavy exit 75(記憶體不足)⇒ 整串停、本輪不再開;exit 76 ⇒ 跳過那一件接下一件。
用法:python tools\\_redrun_b21_bq.py <件 ...>   件 = b07:pr102 / b07:vpages / b08:scan / b08:ahttp / b08:backup[:案] / b08:stage[:案]
      或 rp:<名稱>:<模組>:<函式>:<樹>:<落檔夾>(經 redrun_probe.py 換樹換落檔夾)
"""
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
OUTN = {'b07:pr102': 'b07_pr102.json', 'b07:vpages': 'b07_vpages.json', 'b08:scan': 'b08_scan.json', 'b08:ahttp': 'b08_ahttp.json'}


def head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=os.path.dirname(HERE), capture_output=True, encoding='utf-8').stdout.strip()


def outname(k):
    if k in OUTN:
        return os.path.join(BOX, OUTN[k])
    p = k.split(':')
    if p[0] == 'b08' and p[1] in ('backup', 'stage'):
        return os.path.join(BOX, 'b08_%s_%s.json' % (p[1], p[2] if len(p) > 2 else 'main'))
    return None


def fresh(p):
    if not p or not os.path.exists(p):
        return False
    try:
        return json.load(io.open(p, encoding='utf-8')).get('head') == head()
    except Exception:
        return False


for k in sys.argv[1:]:
    p = k.split(':')
    if p[0] == 'rp':
        name, mod, fn, tree, box = p[1], p[2], p[3], ':'.join(p[4:-1]), p[-1]
        cmd = [sys.executable, os.path.join(HERE, 'redrun_probe.py'), mod, fn, tree, box]
    else:
        if fresh(outname(k)):
            print('%s:已落檔且 HEAD 相同,不重跑' % k, flush=True)
            continue
        name = 'redrun_b21_' + k.replace(':', '_')
        mod = 'acc_032_recheck_%s_probe.py' % p[0]
        cmd = [sys.executable, os.path.join(HERE, mod), p[1]] + (['--patch', p[2]] if len(p) > 2 else [])
    print('== %s 開跑:%s' % (k, ' '.join(cmd)), flush=True)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'heavy.py'), 'run', '4', name, '--'] + cmd)
    print('== %s 結束 rc=%s' % (k, r.returncode), flush=True)
    if r.returncode == 75:
        print('記憶體不足,延到下一輪;整串停', flush=True)
        sys.exit(75)
