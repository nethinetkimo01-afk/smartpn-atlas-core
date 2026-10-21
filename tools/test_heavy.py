# -*- coding: utf-8 -*-
"""tools\\heavy.py 驗收(往來 018 第一項;暫存 DC / 鎖目錄,縮時:週期 2 秒、判死 5 秒;真預設值另由 acc_018 實跑)。
  M-1 量得到:heavy.py mem 印的可用 MB 與工作管理員同源計數器(\\Memory\\Available MBytes)相差 ≤ max(300 MB, 5%)
  M-2 低於門檻不開始:HEAVY_MIN_MB 調到高於當下可用 → 子命令沒起來、exit 75、心跳帳有「記憶體不足,延到下一輪」;
      對照組 HEAVY_MIN_MB=1 同一支子命令有起來(證明 M-2 不是因為子命令本來就起不來)
  M-3 不並行:A 跑 6 秒時起 B → B 的子命令開始時間 ≥ A 結束時間;心跳帳有「重活排隊」
  M-4 進行中有心跳:7 秒的重活,開工狀態下 00_心跳.md 時間至少前進 2 次,「現在在做」寫得出是哪一件
  M-5 不自動重開:(a) taskkill /PID <子命令> /F → heavy 回非 0、心跳帳「重活中斷」、之後子命令沒有第二次開始;
      (b) taskkill /PID <heavy 本身> /F(不加 /T)→ 子命令跟著結束(Job)、沒有第二次開始;
          過判死秒數後跑一輪門鈴 → 心跳帳有「上一輪無聲死亡」且死在那件重活
  M-6 (025 第一項)不設 HEAVY_MIN_MB 時門檻依類:類 1 / 3 = 2048、類 2 / 4 = 900
  M-7 (025 第二項)分段重活:開工中的心跳寫得出「第 N 段 / 共 M 段」,段數往前走
  M-8 (025 第三項)假重活永遠量不到門檻跑 4 輪:第 1、2 輪 exit 75 不回報;第 3 輪 exit 76、【未解】回報(三輪數字 + 行程表)、
      心跳帳「重活卡三輪已回報」;第 4 輪連續數已歸 0
  RM-1 門檻判斷拿掉 → M-2 翻紅;RM-2 允許並行(鎖拿掉)→ M-3 翻紅;RM-3 被砍後自動重開 → M-5 翻紅;
  RM-4 門檻不分類 → M-6;RM-5 心跳不寫段 → M-7;RM-6 卡三輪不回報 → M-8;過紅向框架
用法:python tools/test_heavy.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

HEAVY = os.path.join(HERE, 'heavy.py')
DOORBELL = os.path.join(HERE, 'doorbell.py')
CH = os.path.join('2_指令', '00_中樞與執行端往來')
Q_JIM = '## 現在的位置\n\n| 線 | 到哪 | 在等誰 |\n|---|---|---|\n| **C 129** | x | **Jim** |\n'

JOB = r'''# -*- coding: utf-8 -*-
import os, sys, time
ctl, tag, secs = sys.argv[1], sys.argv[2], float(sys.argv[3])
n = len([f for f in os.listdir(ctl) if f.startswith('start_%s_' % tag)])
open(os.path.join(ctl, 'start_%s_%d' % (tag, n)), 'w').write('%.3f %d' % (time.time(), os.getpid()))
end = time.time() + secs
i = 0
while time.time() < end:
    i += 1
    print('第 %d 步 %s' % (i, tag), flush=True)
    time.sleep(0.5)
open(os.path.join(ctl, 'end_%s_%d' % (tag, n)), 'w').write('%.3f' % time.time())
'''

SEGJOB = r'''# -*- coding: utf-8 -*-
import sys, time
for i in range(1, 4):
    print('第 %d 段 / 共 3 段:段名%d' % (i, i), flush=True)
    for j in range(5):
        print('段內輸出 %d-%d' % (i, j), flush=True)
        time.sleep(0.5)
'''


def mk(tmp):
    dc = os.path.join(tmp, 'DC')
    os.makedirs(os.path.join(dc, CH))
    os.makedirs(os.path.join(dc, '3_過程'))
    open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(Q_JIM)
    ctl = os.path.join(tmp, 'ctl')
    os.makedirs(ctl)
    open(os.path.join(ctl, 'job.py'), 'w', encoding='utf-8').write(JOB)
    open(os.path.join(ctl, 'segjob.py'), 'w', encoding='utf-8').write(SEGJOB)
    return dc, ctl


def env(tmp, dc, **kw):
    e = dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=os.path.join(tmp, 'lock'), DOORBELL_DISPATCH='none',
             DOORBELL_CURRENT=os.path.join(tmp, 'station', 'doorbell_current.json'),
             DOORBELL_BEAT_SEC='2', DOORBELL_DEAD_SEC='5', HEAVY_MIN_MB='1')
    for k in ('DOORBELL_NOW', 'DOORBELL_CHILD'):    # 本測試可能由門鈴派出的 claude 跑
        e.pop(k, None)
    e.update(kw)
    return e


def heavy_cmd(script, ctl, tag, secs, name=None):
    return [sys.executable, script, 'run', '1', name or ('測試重活' + tag), '--',
            sys.executable, os.path.join(ctl, 'job.py'), ctl, tag, str(secs)]


def starts(ctl, tag):
    return sorted(f for f in os.listdir(ctl) if f.startswith('start_%s_' % tag))


def hlog(dc):
    try:
        return open(os.path.join(dc, '3_過程', '心跳帳.md'), encoding='utf-8').read()
    except OSError:
        return ''


def heart_kv(dc):
    out = {}
    try:
        text = open(os.path.join(dc, '00_心跳.md'), encoding='utf-8', errors='replace').read()
    except OSError:
        return out
    for ln in text.split('\n'):
        k, sep, v = ln.partition(':')
        if sep:
            out[k] = v
    return out


def wait_for(cond, secs):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.2)
    return False


def pid_alive(pid):
    r = subprocess.run(['tasklist', '/FI', 'PID eq %s' % pid, '/NH'], capture_output=True, encoding='utf-8', errors='replace')
    return (' %s ' % pid) in r.stdout


def counter_mb():
    r = subprocess.run(['powershell', '-NoProfile', '-Command',
                        "[int](Get-Counter '\\Memory\\Available MBytes').CounterSamples[0].CookedValue"],
                       capture_output=True, encoding='utf-8', errors='replace')
    try:
        return int(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


def run(script):
    res = []
    tmp = tempfile.mkdtemp(prefix='hv_t_')
    try:
        dc, ctl = mk(tmp)
        e = env(tmp, dc)

        # M-1
        r = subprocess.run([sys.executable, script, 'mem'], env=e, capture_output=True, encoding='utf-8', errors='replace')
        c = counter_mb()
        try:
            mine = int(r.stdout.split('可用 ')[1].split(' MB')[0])
        except (IndexError, ValueError):
            mine = None
        ok1 = mine is not None and c is not None and abs(mine - c) <= max(300, c * 0.05)
        res.append(('M-1', ok1, 'heavy mem=%s MB;Available MBytes 計數器=%s MB' % (mine, c)))

        # M-2:對照組先跑(門檻 1 MB → 會開始),再把門檻調到高於可用
        rc_ctl = subprocess.run(heavy_cmd(script, ctl, 'ctl', 0.5), env=e, capture_output=True).returncode
        ctl_ok = rc_ctl == 0 and len(starts(ctl, 'ctl')) == 1
        lg0 = len(hlog(dc))
        e2 = env(tmp, dc, HEAVY_MIN_MB=str(10 ** 7))
        rc2 = subprocess.run(heavy_cmd(script, ctl, 'm2', 0.5), env=e2, capture_output=True).returncode
        new = hlog(dc)[lg0:]
        ok2 = ctl_ok and rc2 == 75 and not starts(ctl, 'm2') and '| 記憶體不足,延到下一輪 |' in new
        res.append(('M-2', ok2, '對照組開始=%s;門檻 1e7 MB:exit 75=%s、子命令開始=%s、心跳帳延到下一輪=%s' % (
            ctl_ok, rc2 == 75, bool(starts(ctl, 'm2')), '| 記憶體不足,延到下一輪 |' in new)))

        # M-3
        lg0 = len(hlog(dc))
        a = subprocess.Popen(heavy_cmd(script, ctl, 'A', 6), env=e, stdout=subprocess.DEVNULL)
        wait_for(lambda: starts(ctl, 'A'), 20)
        b = subprocess.Popen(heavy_cmd(script, ctl, 'B', 1), env=e, stdout=subprocess.DEVNULL)
        a.wait(timeout=60)
        b.wait(timeout=60)
        try:
            a_end = float(open(os.path.join(ctl, 'end_A_0')).read())
            b_start = float(open(os.path.join(ctl, 'start_B_0')).read().split()[0])
        except (OSError, ValueError):
            a_end = b_start = None
        new = hlog(dc)[lg0:]
        ok3 = a_end is not None and b_start >= a_end and '| 重活排隊 |' in new
        res.append(('M-3', ok3, 'B 開始在 A 結束之後=%s;心跳帳排隊行=%s' % (
            a_end is not None and b_start >= a_end, '| 重活排隊 |' in new)))

        # M-4
        h = subprocess.Popen(heavy_cmd(script, ctl, 'M4', 7, name='心跳測試重活'), env=e, stdout=subprocess.DEVNULL)
        wait_for(lambda: starts(ctl, 'M4'), 20)
        seen, doing = [], []
        while h.poll() is None:
            kv = heart_kv(dc)
            if kv.get('狀態') == '開工' and '心跳測試重活' in kv.get('現在在做', '') and kv.get('時間') not in seen:
                seen.append(kv.get('時間'))
                doing.append(kv.get('現在在做'))
            time.sleep(0.2)
        # 跑到哪 = 子命令最後一行輸出;子命令照系統預設編碼印中文(acc_018 實跑抓到 cp950 被解成亂碼)
        prog = any('已跑' in d and '行輸出' in d and '步 M4' in d for d in doing)
        ok4 = len(seen) - 1 >= 2 and prog
        res.append(('M-4', ok4, '開工狀態下寫出「心跳測試重活」的時間前進 %d 次;寫出跑到哪(中文不亂碼)=%s' % (
            len(seen) - 1, prog)))

        # M-5 (a) 砍子命令
        lg0 = len(hlog(dc))
        h = subprocess.Popen(heavy_cmd(script, ctl, 'K', 30), env=e, stdout=subprocess.DEVNULL)
        wait_for(lambda: starts(ctl, 'K'), 20)
        kpid = open(os.path.join(ctl, starts(ctl, 'K')[0])).read().split()[1]
        subprocess.run(['taskkill', '/PID', kpid, '/F'], capture_output=True)
        try:
            rc_a = h.wait(timeout=30)
        except subprocess.TimeoutExpired:
            rc_a = None
        time.sleep(4)
        new = hlog(dc)[lg0:]
        a_ok = rc_a not in (0, None) and '| 重活中斷 |' in new and len(starts(ctl, 'K')) == 1
        if rc_a is None:
            h.kill()
        # (b) 砍 heavy 本身
        h = subprocess.Popen(heavy_cmd(script, ctl, 'W', 60, name='被砍的重活'), env=e, stdout=subprocess.DEVNULL)
        wait_for(lambda: starts(ctl, 'W'), 20)
        time.sleep(2.5)                                  # 至少一次週期心跳
        wpid = open(os.path.join(ctl, starts(ctl, 'W')[0])).read().split()[1]
        subprocess.run(['taskkill', '/PID', str(h.pid), '/F'], capture_output=True)
        h.wait(timeout=30)
        child_dead = wait_for(lambda: not pid_alive(wpid), 10)
        time.sleep(6)                                    # > 判死 5 秒
        lg1 = len(hlog(dc))
        subprocess.run([sys.executable, DOORBELL], env=e, capture_output=True)
        new = hlog(dc)[lg1:]
        dl = [ln for ln in new.split('\n') if '| 上一輪無聲死亡 |' in ln]
        b_ok = child_dead and len(starts(ctl, 'W')) == 1 and len(dl) == 1 and '死在:重活 被砍的重活' in dl[0]
        res.append(('M-5', a_ok and b_ok, '(a) 砍子命令:heavy 非 0=%s、重活中斷行=%s、子命令開始 %d 次;'
                    '(b) 砍 heavy:子命令跟著結束=%s、開始 %d 次、無聲死亡行死在被砍的重活=%s' % (
                        rc_a not in (0, None), '| 重活中斷 |' in hlog(dc), len(starts(ctl, 'K')),
                        child_dead, len(starts(ctl, 'W')), bool(dl) and '死在:重活 被砍的重活' in dl[0])))

        # M-6(025 第一項):不設 HEAVY_MIN_MB 時門檻依類 —— 類 1 / 3 = 2048、類 2 / 4 = 900
        e6 = env(tmp, dc)
        e6.pop('HEAVY_MIN_MB')
        got6 = {}
        for k in ('1', '2', '3', '4'):
            r = subprocess.run([sys.executable, script, 'mem', k], env=e6, capture_output=True, encoding='utf-8', errors='replace')
            try:
                got6[k] = int(r.stdout.split('門檻 ')[1].split(' MB')[0])
            except (IndexError, ValueError):
                got6[k] = None
        res.append(('M-6', got6 == {'1': 2048, '2': 900, '3': 2048, '4': 900}, '各類門檻 %s(期望 1/3=2048、2/4=900)' % got6))

        # M-7(025 第二項):分段重活 ⇒ 開工中的心跳寫得出「第 N 段 / 共 3 段」,且段數往前走
        h = subprocess.Popen([sys.executable, script, 'run', '4', '分段測試重活', '--', sys.executable,
                              os.path.join(ctl, 'segjob.py')], env=e, stdout=subprocess.DEVNULL)
        segs = []
        while h.poll() is None:
            d = heart_kv(dc).get('現在在做', '')
            mm = re.search(r'第 (\d+) 段 / 共 3 段', d) if '分段測試重活' in d else None
            if mm and mm.group(1) not in segs:
                segs.append(mm.group(1))
            time.sleep(0.2)
        res.append(('M-7', len(segs) >= 2 and segs == sorted(segs), '開工中心跳寫出的段 %s(至少 2 段、往前走)' % segs))

        # M-8(025 第三項):假重活永遠量不到門檻,跑 3 輪 ⇒ 第 1、2 輪 exit 75 不回報;第 3 輪 exit 76、
        #   有【未解】回報(三輪數字 + 行程表)、心跳帳「重活卡三輪已回報」;第 4 輪連續數已歸 0(exit 75)
        e8 = env(tmp, dc, HEAVY_MIN_MB=str(10 ** 7))
        rep = os.path.join(dc, '5_產出', '重活卡三輪')
        lg0 = len(hlog(dc))
        rcs, nrep = [], []
        for i in range(4):
            rcs.append(subprocess.run(heavy_cmd(script, ctl, 'm8', 0.5, name='卡住測試重活'), env=e8,
                                      capture_output=True).returncode)
            nrep.append(len(os.listdir(rep)) if os.path.isdir(rep) else 0)
        body = ''
        if nrep[2]:
            body = open(os.path.join(rep, os.listdir(rep)[0]), encoding='utf-8').read()
        rows = [ln for ln in body.split('\n') if ln.startswith('| ') and ' MB' not in ln and ln.count('|') == 8]
        new = hlog(dc)[lg0:]
        ok8 = (rcs == [75, 75, 76, 75] and nrep[:3] == [0, 0, 1] and '【未解】' in body and body.count('| 10000000 |') == 3
               and len(rows) >= 3 and '| 重活卡三輪已回報 |' in new and not starts(ctl, 'm8'))
        res.append(('M-8', ok8, 'exit %s;回報檔數 %s;【未解】=%s;三輪數字列=%d;行程列=%d;心跳帳已回報行=%s;子命令開始=%s' % (
            rcs, nrep, '【未解】' in body, body.count('| 10000000 |'), len(rows), '| 重活卡三輪已回報 |' in new,
            bool(starts(ctl, 'm8')))))
    finally:
        time.sleep(1)
        shutil.rmtree(tmp, ignore_errors=True)
    return res


REDS = [
    ('RM-1 門檻判斷拿掉(永遠開始)', 'M-2', '    if mb is None or mb < MIN_MB:', '    if False:'),
    ('RM-2 允許並行(重活鎖拿掉)', 'M-3', 'msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)', 'pass'),
    ('RM-3 被砍後自動重開', 'M-5', '    th.join(timeout=10)\n',
     '    if rc != 0:\n        child = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)\n'
     '        rc = child.wait()\n    th.join(timeout=10)\n'),
    ('RM-4 門檻不分類(一律 2048)', 'M-6', "KIND_MIN_MB = {'1': 2048, '2': 900, '3': 2048, '4': 900}",
     "KIND_MIN_MB = {'1': 2048, '2': 2048, '3': 2048, '4': 2048}"),
    ('RM-5 心跳不寫段', 'M-7', "            seg = ('%s;' % state['seg'].replace('|', '/')) if state.get('seg') else ''",
     "            seg = ''"),
    ('RM-6 卡三輪不回報(只延)', 'M-8', 'STUCK_ROUNDS = 3', 'STUCK_ROUNDS = 10 ** 6'),
]


if __name__ == '__main__':
    base = run(HEAVY)
    for fid, ok, got in base:
        print(('✓' if ok else '✗'), fid, got)
    assert all(ok for _, ok, _ in base), '正向沒全過'
    vs = []
    for name, target, old, new in REDS:
        tmp = tempfile.mkdtemp(prefix='hv_red_')
        try:
            red = RF.replace_once(open(HEAVY, encoding='utf-8').read(), old, new)
            rs = os.path.join(tmp, 'heavy.py')
            open(rs, 'w', encoding='utf-8').write(red)
            shutil.copy(DOORBELL, os.path.join(tmp, 'doorbell.py'))
            got = run(rs)
            for fid, ok, g in got:
                if fid == target:
                    print('   紅向「%s」→ %s %s' % (name, '✗' if not ok else '✓', g))
            vs.append(RF.judge(name, target, RF.observations(base), got))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    for v in vs:
        print(' ', v.line())
    print(RF.summary(vs))
    sys.exit(0 if all(v.state == RF.VALID for v in vs) else 1)
