# -*- coding: utf-8 -*-
"""tools\\doorbell.py 驗收(往來 012 第一項 D;子程序呼叫,暫存 DC / 鎖目錄,DOORBELL_DISPATCH=none 不真派 claude)。
  S1 掃描:有 NNN_中樞_ 沒有 NNN_執行端_回報_ 的編號,小到大;已回報的、作廢_ 開頭的不算
  S2 有未回報 → 心跳先「開工」(現在在做寫出編號)再「收工」,心跳帳兩行
  S3 不疊跑:另一個行程持鎖(--hold)時跑一輪 → 00_心跳.md 一個 byte 都不變、心跳帳記「疊跑」
  S4 放鎖:持鎖行程被停掉後再跑一輪 → 心跳前進(OS 放鎖,沒有殘留死鎖)
  S5 佇列空:沒有未回報、「在等誰」沒有執行端 → 心跳寫「佇列空」(不是沒心跳)
  S6 佇列有事:「在等誰」有執行端 → 收工,現在在做寫出那條線
  S7 佇列讀不懂:沒有「現在的位置」表 → 上一輪結果寫不過,不得當成佇列空
  R1 紅向:鎖拿掉(永遠拿得到)→ S3 必須翻紅;過紅向框架
用法:python tools/test_doorbell.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

DOORBELL = os.path.join(HERE, 'doorbell.py')
CH = os.path.join('2_指令', '00_中樞與執行端往來')
Q_JIM = '## 現在的位置\n\n| 線 | 到哪 | 在等誰 |\n|---|---|---|\n| **C 129** | x | **Jim** |\n| B | y | 中樞 |\n\n## 下一節\n'
Q_EXE = '## 現在的位置\n\n| 線 | 到哪 | 在等誰 |\n|---|---|---|\n| **C 129** | x | **Jim** |\n| **B 新版 IE** | y | 執行端 |\n'


def mk(tmp, files, queue):
    dc = os.path.join(tmp, 'DC')
    os.makedirs(os.path.join(dc, CH))
    os.makedirs(os.path.join(dc, '3_過程'))
    for n in files:
        open(os.path.join(dc, CH, n), 'w', encoding='utf-8').write('x\n')
    open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(queue)
    return dc


def env(tmp, dc, t):
    return dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=os.path.join(tmp, 'lock'),
                DOORBELL_DISPATCH='none', DOORBELL_NOW=t)


def go(script, e, *args):
    return subprocess.run([sys.executable, script] + list(args), env=e, capture_output=True,
                          encoding='utf-8', errors='replace', timeout=60)


def heart(dc):
    try:
        return open(os.path.join(dc, '00_心跳.md'), 'rb').read()
    except OSError:
        return b''


def hlog(dc):
    try:
        return open(os.path.join(dc, '3_過程', '心跳帳.md'), encoding='utf-8').read()
    except OSError:
        return ''


def run(script):
    res = []
    tmp = tempfile.mkdtemp(prefix='db_t_')
    try:
        # S1 / S2
        dc = mk(tmp, ['008_中樞_a.md', '008_執行端_回報_x.md', '010_中樞_c.md', '009_中樞_b.md',
                      '作廢_011_中樞_d.md', '_協定.md'], Q_JIM)
        e = env(tmp, dc, '2026-10-20T08:00:00+08:00')
        out = go(script, e, '--scan').stdout.strip()
        res.append(('S1', out == "['009', '010']", out))
        go(script, e)
        h = heart(dc).decode('utf-8')
        lg = hlog(dc)
        ok2 = ('狀態:收工' in h and '時間:2026-10-20T08:00:00+08:00' in h
               and '| 開工 | 往來 009、010' in lg and lg.count('| 收工 |') == 1)
        res.append(('S2', ok2, h.replace('\n', ' / ')))
        # S3 不疊跑
        holder = subprocess.Popen([sys.executable, script, '--hold', '測試持鎖'], env=e,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        line = holder.stdout.readline().decode('utf-8', errors='replace')
        before = heart(dc)
        go(script, env(tmp, dc, '2026-10-20T08:30:00+08:00'))
        after = heart(dc)
        lg = hlog(dc)
        res.append(('S3', ('持鎖' in line and before == after and '| 疊跑 | 持鎖者:測試持鎖' in lg and '唯讀掃到未回報:009、010' in lg),
                    '持鎖行:%s;心跳%s' % (line.strip(), '未動' if before == after else '被覆寫')))
        # S4 放鎖
        holder.kill()
        holder.wait(timeout=30)
        holder.stdout.close()
        go(script, env(tmp, dc, '2026-10-20T09:00:00+08:00'))
        h = heart(dc).decode('utf-8')
        res.append(('S4', '時間:2026-10-20T09:00:00+08:00' in h, h.split('\n')[0]))
        # S5 佇列空
        for n in ('009_執行端_回報_x.md', '010_執行端_回報_x.md'):
            open(os.path.join(dc, CH, n), 'w', encoding='utf-8').write('x\n')
        go(script, env(tmp, dc, '2026-10-20T09:30:00+08:00'))
        h = heart(dc).decode('utf-8')
        res.append(('S5', '狀態:佇列空' in h and '時間:2026-10-20T09:30:00+08:00' in h, h.replace('\n', ' / ')))
        # S6 佇列有事
        open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(Q_EXE)
        go(script, env(tmp, dc, '2026-10-20T10:00:00+08:00'))
        h = heart(dc).decode('utf-8')
        lg = hlog(dc)
        res.append(('S6', '狀態:收工' in h and '| 開工 | 佇列:B 新版 IE' in lg, h.replace('\n', ' / ')))
        # S7 佇列讀不懂
        open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write('# 沒有表\n')
        go(script, env(tmp, dc, '2026-10-20T10:30:00+08:00'))
        h = heart(dc).decode('utf-8')
        res.append(('S7', '上一輪結果:不過' in h and '佇列空' not in h, h.replace('\n', ' / ')))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return res


if __name__ == '__main__':
    base = run(DOORBELL)
    for fid, ok, got in base:
        print(('✓' if ok else '✗'), fid, got)
    assert all(ok for _, ok, _ in base), '正向沒全過'
    tmp = tempfile.mkdtemp(prefix='db_red_')
    try:
        src = open(DOORBELL, encoding='utf-8').read()
        red = RF.replace_once(src, 'msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)', 'pass')
        assert 'msvcrt.locking(' not in red
        rs = os.path.join(tmp, 'doorbell.py')
        open(rs, 'w', encoding='utf-8').write(red)
        v = RF.judge('輪鎖拿掉(永遠拿得到)', 'S3', RF.observations(base), run(rs))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(' ', v.state, getattr(v, 'why', ''))
    print(RF.summary([v]))
    sys.exit(0 if v.state == RF.VALID else 1)
