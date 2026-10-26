# -*- coding: utf-8 -*-
"""往來 052 第一項 紅向 3:ask_review 丟例外 ⇒ 心跳帳有那一行例外記錄、收工行照樣寫、下一輪開場不判「上一輪無聲死亡」。
做法:把 tools\\doorbell.py 拷進 DC\\9_待刪\\test052_<時間>\\ 的沙盒(真檔一個 byte 都不動),
在拷本的 ask_review 第一行插一句 raise(= 故意丟的例外;只在拷本,驗完整個沙盒刪掉 = 拿掉),
用 pythonw(排程同款,sys.stdout = None)跑兩輪(DOORBELL_DISPATCH=none,不真派 claude):
  F-1 修後拷本:第 1 輪心跳帳有「收場 ask_review 例外」、00_心跳.md 狀態 = 收工;第 2 輪心跳帳沒有「上一輪無聲死亡」
  RF-1 對照組:同一份拷本但 finish() 換回修前那一行 `rows = ask_review(ctx)` ⇒ F-1 必須翻紅(收工沒寫、第 2 輪判死)
用法:python tools\\test_052_finish.py
"""
import os
import shutil
import subprocess
import sys
import time

if sys.stdout is not None:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'doorbell.py')
PYW = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
BOX = os.path.join(r'D:\smartpn-datacenter\DC\9_待刪', 'test052_' + time.strftime('%Y%m%dT%H%M%S'))
CH = os.path.join('2_指令', '00_中樞與執行端往來')
INJECT_AT = '    rows = ask_rows()\n    keep, gone = [], []\n'
INJECT = "    raise RuntimeError('往來052紅向3故意丟的例外')\n"
FIXED = ("    try:\n        rows = ask_review(ctx)\n    except Exception as e:")
QUEUE = ('## 現在的位置\n\n| 線 | 到哪 | 還剩幾步 | 下一件事 | 在等誰 |\n|---|---|---|---|---|\n'
         '| **C 129** | x | 1 | y | Jim |\n\n## 下一節\n')


def build(name, revert):
    d = os.path.join(BOX, name)
    dc = os.path.join(d, 'DC')
    os.makedirs(os.path.join(dc, CH))
    os.makedirs(os.path.join(dc, '3_過程'))
    open(os.path.join(dc, CH, '901_中樞_測試.md'), 'w', encoding='utf-8').write('x\n')
    open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(QUEUE)
    src = open(SRC, encoding='utf-8').read()
    assert src.count(INJECT_AT) == 1, '找不到 ask_review 插入點'
    src = src.replace(INJECT_AT, INJECT + INJECT_AT)
    if revert:                                     # 對照組:finish() 換回修前那一行
        i = src.index(FIXED)
        j = src.index('        rows = ask_rows()\n', i) + len('        rows = ask_rows()\n')
        src = src[:i] + '    rows = ask_review(ctx)\n' + src[j:]
        assert '收場 ask_review 例外' not in src
    else:
        assert FIXED in src
    script = os.path.join(d, 'doorbell.py')
    open(script, 'w', encoding='utf-8', newline='\n').write(src)
    env = dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=os.path.join(d, 'lock'), DOORBELL_DISPATCH='none',
               DOORBELL_CURRENT=os.path.join(d, 'station', 'doorbell_current.json'), DOORBELL_DEAD_SEC='1',
               DOORBELL_PREFLIGHT=os.path.join(HERE, 'preflight.py'))
    env.pop('DOORBELL_CHILD', None)
    env.pop('DOORBELL_NOW', None)
    return dc, script, env


def ledger(dc):
    try:
        return open(os.path.join(dc, '3_過程', '心跳帳.md'), encoding='utf-8').read()
    except OSError:
        return ''


def heart_state(dc):
    try:
        for ln in open(os.path.join(dc, '00_心跳.md'), encoding='utf-8').read().split('\n'):
            if ln.startswith('狀態:'):
                return ln[3:]
    except OSError:
        pass
    return '(無心跳)'


def one(name, revert):
    dc, script, env = build(name, revert)
    r1 = subprocess.run([PYW, script], env=env, timeout=120)
    after1 = ledger(dc)
    st1 = heart_state(dc)
    time.sleep(2.5)                                # > DOORBELL_DEAD_SEC
    r2 = subprocess.run([PYW, script], env=env, timeout=120)
    after2 = ledger(dc)
    new2 = after2[len(after1):]
    logged = '收場 ask_review 例外' in after1 and '往來052紅向3故意丟的例外' in after1
    closed = st1 == '收工'
    not_dead = '上一輪無聲死亡' not in new2
    print('[%s] 第 1 輪 rc=%s;心跳帳有例外記錄=%s;00_心跳.md 狀態=%s;第 2 輪 rc=%s;第 2 輪心跳帳有「上一輪無聲死亡」=%s'
          % (name, r1.returncode, logged, st1, r2.returncode, not not_dead))
    for ln in after2.split('\n'):
        if '例外' in ln or '無聲死亡' in ln:
            print('    心跳帳:' + ln)
    return logged and closed and not_dead


def main():
    os.makedirs(BOX)
    try:
        f1 = one('F-1_修後', False)
        rf1 = one('RF-1_對照_修前', True)
    finally:
        shutil.rmtree(BOX, ignore_errors=True)
    print('F-1 %s(期望 過)' % ('過' if f1 else '不過'))
    print('RF-1 %s(期望 F-1 判準在修前拷本翻紅)' % ('翻紅' if not rf1 else '沒翻紅'))
    ok = f1 and not rf1
    print('結果:%s' % ('2 / 2' if ok else '不過'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
