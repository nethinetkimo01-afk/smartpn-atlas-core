# -*- coding: utf-8 -*-
"""往來 055 第二項 紅向四道:門鈴看門狗(輪鎖被排程輪持有超過 180 分 ⇒ 記一行、換新鎖、照常開工;不殺行程)。
做法:把 tools\\doorbell.py 拷進 D:\\smartpn-station\\沙盒\\test055_<時間>\\(真檔一個 byte 都不動),
另起一支「假的上一輪」行程真的持有沙盒裡的 round.lock(msvcrt 檔案鎖),holder.txt 寫成 N 分鐘前開始;
用 pythonw(排程同款)跑門鈴(DOORBELL_DISPATCH=none,不真派 claude):
  W-1 假鎖 181 分鐘前 ⇒ 心跳帳有「上一輪逾時收掉」一行、沒有「疊跑」、心跳狀態 = 收工、假的上一輪行程還活著(沒被殺)
  W-2 假鎖 179 分鐘前 ⇒ 心跳帳有「疊跑」、沒有「上一輪逾時收掉」、00_心跳.md 沒被寫
  W-3 拷本拿掉 180 分鐘門檻(刪掉 `if age <= STUCK_SEC: return None` 兩行)再跑 W-2 ⇒ W-2 必須翻紅
  W-4 W-1 那一輪收工心跳「現在在做」看得到「(上一輪逾時收掉,見心跳帳 HH:MM)」;假的上一輪自己結束後,
      下一輪正常收工 ⇒ 心跳裡那一句消失
用法:python tools\\test_055_watchdog.py
"""
import datetime
import os
import shutil
import subprocess
import sys
import time

if sys.stdout is not None:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'doorbell.py')
PY = sys.executable
PYW = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test055_' + time.strftime('%Y%m%dT%H%M%S'))
CH = os.path.join('2_指令', '00_中樞與執行端往來')
GATE = '    if age <= STUCK_SEC:\n        return None\n'
SUFFIX = '(上一輪逾時收掉,見心跳帳 '
QUEUE = ('## 現在的位置\n\n| 線 | 到哪 | 還剩幾步 | 下一件事 | 在等誰 |\n|---|---|---|---|---|\n'
         '| **C 129** | x | 1 | y | Jim |\n\n## 下一節\n')
HOLDER = r'''
import msvcrt, os, sys, time
fh = open(sys.argv[1], 'a+b'); fh.seek(0); msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
open(sys.argv[2], 'w').write('locked')
while not os.path.exists(sys.argv[3]):
    time.sleep(0.2)
'''


def build(name, nogate=False):
    d = os.path.join(BOX, name)
    dc = os.path.join(d, 'DC')
    lock = os.path.join(d, 'lock')
    os.makedirs(os.path.join(dc, CH))
    os.makedirs(os.path.join(dc, '3_過程'))
    os.makedirs(lock)
    open(os.path.join(dc, CH, '901_中樞_測試.md'), 'w', encoding='utf-8').write('x\n')
    open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(QUEUE)
    src = open(SRC, encoding='utf-8').read()
    assert src.count(GATE) == 1, '找不到 180 分鐘門檻那兩行'
    if nogate:
        src = src.replace(GATE, '')
    script = os.path.join(d, 'doorbell.py')
    open(script, 'w', encoding='utf-8', newline='\n').write(src)
    env = dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=lock, DOORBELL_DISPATCH='none',
               DOORBELL_CURRENT=os.path.join(d, 'station', 'doorbell_current.json'),
               DOORBELL_PREFLIGHT=os.path.join(HERE, 'preflight.py'))
    for k in ('DOORBELL_CHILD', 'DOORBELL_NOW', 'DOORBELL_STUCK_SEC', 'DOORBELL_DEAD_SEC'):
        env.pop(k, None)
    return d, dc, lock, script, env


def fake_prev(d, lock, minutes):
    """假的上一輪:真的持有 round.lock;holder.txt 寫成 minutes 分鐘前開始。回 (行程, 停止檔)。"""
    ready, stop = os.path.join(d, 'ready.txt'), os.path.join(d, 'stop.txt')
    hp = os.path.join(d, 'holder_proc.py')
    open(hp, 'w', encoding='utf-8').write(HOLDER)
    pr = subprocess.Popen([PY, hp, os.path.join(lock, 'round.lock'), ready, stop])
    for _ in range(100):
        if os.path.exists(ready):
            break
        time.sleep(0.1)
    assert os.path.exists(ready), '假的上一輪沒拿到鎖'
    t = (datetime.datetime.now().astimezone() - datetime.timedelta(minutes=minutes)).isoformat(timespec='seconds')
    open(os.path.join(lock, 'holder.txt'), 'w', encoding='utf-8', newline='\n').write(
        '排程輪 / pid %d / %s\n' % (pr.pid, t))
    return pr, stop


def read(path):
    try:
        return open(path, encoding='utf-8').read()
    except OSError:
        return ''


def heart(dc):
    out = {}
    for ln in read(os.path.join(dc, '00_心跳.md')).split('\n'):
        k, sep, v = ln.partition(':')
        if sep:
            out[k] = v
    return out


def scenario(name, minutes, nogate=False):
    d, dc, lock, script, env = build(name, nogate)
    pr, stop = fake_prev(d, lock, minutes)
    subprocess.run([PYW, script], env=env, timeout=180)
    led = read(os.path.join(dc, '3_過程', '心跳帳.md'))
    h = heart(dc)
    alive = pr.poll() is None
    return {'d': d, 'dc': dc, 'lock': lock, 'script': script, 'env': env, 'pr': pr, 'stop': stop,
            'led': led, 'heart': h, 'alive': alive,
            'took': '| 上一輪逾時收掉 |' in led, 'overlap': '| 疊跑 |' in led,
            'epoch': read(os.path.join(lock, 'round_epoch.txt')).strip()}


def release(r):
    open(r['stop'], 'w').write('stop')
    r['pr'].wait(timeout=30)


def main():
    os.makedirs(BOX)
    res = []
    # W-1
    r1 = scenario('w1', 181)
    w1 = r1['took'] and not r1['overlap'] and r1['heart'].get('狀態') == '收工' and r1['alive'] and r1['epoch'] == '1'
    line = [x for x in r1['led'].split('\n') if '| 上一輪逾時收掉 |' in x]
    print('W-1 181 分:收掉=%s 疊跑=%s 心跳狀態=%s 假上一輪還活著=%s 鎖代數=%s ⇒ %s'
          % (r1['took'], r1['overlap'], r1['heart'].get('狀態'), r1['alive'], r1['epoch'] or '0', '合' if w1 else '不合'))
    print('    心跳帳那一行逐字:%s' % (line[0] if line else '(沒有)'))
    res.append(w1)
    # W-4 前半:收掉那一輪收工心跳看得到括號
    doing1 = r1['heart'].get('現在在做', '')
    w4a = SUFFIX in doing1
    print('W-4a 收掉那一輪收工心跳「現在在做」逐字:%s ⇒ %s' % (doing1, '合' if w4a else '不合'))
    # W-4 後半:假的上一輪自己結束,下一輪正常收工 ⇒ 括號消失
    release(r1)
    subprocess.run([PYW, r1['script']], env=r1['env'], timeout=180)
    led2 = read(os.path.join(r1['dc'], '3_過程', '心跳帳.md'))
    h2 = heart(r1['dc'])
    doing2 = h2.get('現在在做', '')
    open_lines = [x for x in led2.split('\n')[len(r1['led'].split('\n')) - 1:] if '| 開工 |' in x]
    w4b = h2.get('狀態') == '收工' and SUFFIX not in doing2 and bool(open_lines) and SUFFIX in open_lines[-1] \
        and not os.path.exists(os.path.join(r1['lock'], 'timeout_note.json'))
    print('W-4b 下一輪:開工行帶括號=%s;收工心跳「現在在做」逐字:%s ⇒ %s'
          % (bool(open_lines) and SUFFIX in open_lines[-1], doing2, '合' if w4b else '不合'))
    res.append(w4a and w4b)
    # W-2
    r2 = scenario('w2', 179)
    w2 = r2['overlap'] and not r2['took'] and not r2['heart'] and r2['alive'] and not r2['epoch']
    print('W-2 179 分:收掉=%s 疊跑=%s 00_心跳.md 被寫=%s 鎖代數=%s ⇒ %s'
          % (r2['took'], r2['overlap'], bool(r2['heart']), r2['epoch'] or '0', '合' if w2 else '不合'))
    release(r2)
    res.append(w2)
    # W-3 紅向:拿掉門檻 ⇒ W-2 翻紅
    r3 = scenario('w3_nogate', 179, nogate=True)
    w2_on_r3 = r3['overlap'] and not r3['took'] and not r3['heart'] and r3['alive'] and not r3['epoch']
    w3 = not w2_on_r3
    print('W-3 拿掉門檻後跑 W-2:收掉=%s 疊跑=%s ⇒ W-2 %s ⇒ %s'
          % (r3['took'], r3['overlap'], '翻紅' if not w2_on_r3 else '仍綠', '有效' if w3 else '無效'))
    release(r3)
    res.append(w3)
    same = open(SRC, encoding='utf-8').read().count(GATE) == 1
    print('真檔門檻兩行仍在:%s' % same)
    shutil.rmtree(BOX, ignore_errors=True)
    print('沙盒已清:%s' % (not os.path.exists(BOX)))
    ok = all(res) and same
    print('總結:%s(%d / %d)' % ('全過' if ok else '不過', sum(res), len(res)))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
