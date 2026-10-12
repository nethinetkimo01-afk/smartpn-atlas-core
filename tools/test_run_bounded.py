# -*- coding: utf-8 -*-
"""run_bounded 驗證(中樞 20261012_0940 條 2):結束標記必寫、逾時=TIMEOUT 且只殺自己的子行程 pid。"""
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run_bounded import run_bounded  # noqa: E402

RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))


def last(path):
    return [x for x in open(path, encoding='utf-8').read().splitlines() if x.strip()][-1]


t = tempfile.mkdtemp(prefix='rb_')
o1 = os.path.join(t, 'a.txt')
m, rc = run_bounded(30, o1, [sys.executable, '-c', 'print("hello")'])
ck('正常結束 → 最後一行 drill_exit=0、exit 0', last(o1) == 'drill_exit=0' and rc == 0 and 'hello' in open(o1, encoding='utf-8').read(), last(o1))
o2 = os.path.join(t, 'b.txt')
m, rc = run_bounded(30, o2, [sys.executable, '-c', 'import sys; sys.exit(3)'])
ck('子行程 exit 3 → 最後一行 drill_exit=3、exit 3(不吞)', last(o2) == 'drill_exit=3' and rc == 3, last(o2))
o3 = os.path.join(t, 'c.txt')
child = [sys.executable, '-c', 'import time; print("sleeping", flush=True); time.sleep(120)']
m, rc = run_bounded(3, o3, child)
txt = open(o3, encoding='utf-8').read()
import re
pid = int(re.search(r'子行程 pid=(\d+)', txt).group(1))
alive = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid], capture_output=True, encoding='utf-8', errors='replace').stdout
ck('逾時 → 最後一行 drill_exit=TIMEOUT、exit 124、不算通過也不算失敗(標記就是 TIMEOUT)', last(o3) == 'drill_exit=TIMEOUT' and rc == 124, (last(o3), rc))
ck('逾時 → 只終止了自己啟動的子行程 pid(該 pid 已不在)、並唯讀列出仍在的 python 行程', str(pid) not in alive and '唯讀列出' in txt, alive[-200:])
o4 = os.path.join(t, 'd.txt')
m, rc = run_bounded(30, o4, ['no_such_executable_xyz'])
ck('指令根本起不來 → 仍寫 drill_exit=WRAPPER_ERROR(不是沒有標記)', last(o4) == 'drill_exit=WRAPPER_ERROR' and rc == 1, last(o4))
print('=' * 40)
print('run_bounded:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
