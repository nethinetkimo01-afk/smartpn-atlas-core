# -*- coding: utf-8 -*-
"""往來 057 第 39 筆驗收:`--hold` 互動持鎖期間也每 BEAT_SEC 刷新心跳時間(與排程輪一致,017 第一項)。
做法:把 tools\\doorbell.py 拷進 D:\\smartpn-station\\沙盒\\test057_<時間>\\(真檔一個 byte 都不動),
DOORBELL_DC / DOORBELL_LOCKDIR 指沙盒;週期 2 秒(DOORBELL_BEAT_SEC=2),判死用真預設 5 分。
  K-1 心跳「開工」、時間是 10 分鐘前(--judge 判疑似死亡)→ 起 --hold,等 5 秒:時間前進到現在、狀態仍開工、
      現在在做一字不變、--judge 不判死
  K-2 心跳「收工」→ 起 --hold,等 5 秒:00_心跳.md 一個 byte 都不變(收工不刷)
  RK-1 紅向:hold_beat 拿掉(持鎖只睡不寫)→ K-1 必須翻紅;過紅向框架
只停自己起的 --hold 子行程(Popen.kill,不加 /T、不 pattern kill)。
用法:python tools/test_057_hold.py
"""
import datetime
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test057_' + time.strftime('%Y%m%dT%H%M%S'))
DOING = '往來 999 第一項(測試)'


def heart_body(state, t):
    return '時間:%s\n狀態:%s\n現在在做:%s\n上一輪結果:過:測試\n' % (t, state, DOING)


def case(script, tag, state, t):
    root = os.path.join(BOX, tag)
    dc = os.path.join(root, 'DC')
    os.makedirs(os.path.join(dc, '3_過程'))
    os.makedirs(os.path.join(dc, '2_指令', '00_中樞與執行端往來'))
    hp = os.path.join(dc, '00_心跳.md')
    open(hp, 'w', encoding='utf-8', newline='\n').write(heart_body(state, t))
    e = dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=os.path.join(root, 'lock'), DOORBELL_BEAT_SEC='2',
             DOORBELL_CURRENT=os.path.join(root, 'station', 'doorbell_current.json'))
    e.pop('DOORBELL_NOW', None)
    e.pop('DOORBELL_CHILD', None)
    before = open(hp, 'rb').read()
    j0 = subprocess.run([sys.executable, script, '--judge'], env=e, capture_output=True).stdout.decode('utf-8', 'replace').strip()
    h = subprocess.Popen([sys.executable, script, '--hold', '測試持鎖057'], env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        line = h.stdout.readline().decode('utf-8', errors='replace').strip()
        time.sleep(5)
    finally:
        h.kill()
        h.wait(timeout=30)
        h.stdout.close()
    after = open(hp, 'rb').read()
    j1 = subprocess.run([sys.executable, script, '--judge'], env=e, capture_output=True).stdout.decode('utf-8', 'replace').strip()
    return line, before, after, j0, j1


def run(script):
    old = (datetime.datetime.now().astimezone() - datetime.timedelta(minutes=10)).isoformat(timespec='seconds')
    res = []
    line, b, a, j0, j1 = case(script, os.path.basename(os.path.dirname(script)) + '_k1', '開工', old)
    at = a.decode('utf-8')
    t_new = at.split('\n')[0].partition(':')[2]
    try:
        fresh = (datetime.datetime.now().astimezone() - datetime.datetime.fromisoformat(t_new)).total_seconds() < 60
    except ValueError:
        fresh = False
    ok1 = ('持鎖' in line and j0.startswith('疑似死亡') and fresh and '狀態:開工' in at
           and ('現在在做:%s' % DOING) in at and j1.startswith('不判死'))
    res.append(('K-1', ok1, '改前 judge=%s;改後時間=%s;judge=%s' % (j0.split('|')[0], t_new, j1.split('|')[0])))
    line, b, a, j0, j1 = case(script, os.path.basename(os.path.dirname(script)) + '_k2', '收工', old)
    res.append(('K-2', '持鎖' in line and a == b, '00_心跳.md %s' % ('未動' if a == b else '被改')))
    return res


os.makedirs(BOX)
try:
    good = os.path.join(BOX, 'good', 'doorbell.py')
    os.makedirs(os.path.dirname(good))
    shutil.copyfile(os.path.join(HERE, 'doorbell.py'), good)
    base = run(good)
    for fid, ok, got in base:
        print(('✓' if ok else '✗'), fid, got)
    src = open(good, encoding='utf-8').read()
    bad = os.path.join(BOX, 'red', 'doorbell.py')
    os.makedirs(os.path.dirname(bad))
    red = RF.replace_once(src, "    if h.get('狀態') == '開工':\n        beat(", "    if False and h.get('狀態') == '開工':\n        beat(")
    open(bad, 'w', encoding='utf-8').write(red)
    assert "if False and h.get('狀態') == '開工'" in open(bad, encoding='utf-8').read(), '破壞沒造上去'
    v = RF.judge('hold_beat 拿掉(持鎖只睡不寫)', 'K-1', RF.observations(base), run(bad))
    print(' ', v.state, getattr(v, 'why', ''))
    print(RF.summary([v]))
    ok = all(x[1] for x in base) and v.state == RF.VALID
finally:
    shutil.rmtree(BOX, ignore_errors=True)
print('沙盒已清:%s' % (not os.path.exists(BOX)))
sys.exit(0 if ok else 1)
