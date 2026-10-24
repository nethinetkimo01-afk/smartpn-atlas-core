# -*- coding: utf-8 -*-
"""往來 033 第四項第 3 點 · 已讀閘紅向 RR-1~RR-3(工單複本放 DC\\9_待刪\\033_readgate\\,原檔不動;現值照真 DC 那兩個檔)。

  RR-0(對照)033 原檔 ⇒ exit 0
  RR-1 第一行的時間戳改一個數字 ⇒ exit 1
  RR-2 第一行整行刪掉 ⇒ exit 1
  RR-3 時間戳寫成日期(2026-10-20)⇒ exit 1(日期猜得到,不算證據)
另:preflight 第 20 項(c_readline)對同一份 RR-1 複本所在的假 DC 也要判不過。
用法:python tools/test_033_readgate.py
"""
import glob
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
DC = r'D:\smartpn-datacenter\DC'
CH = os.path.join(DC, '2_指令', '00_中樞與執行端往來')
BOX = r'D:\smartpn-datacenter\DC\9_待刪\033_readgate'
FRAG = '已讀閘'


def gate(d):
    r = subprocess.run([sys.executable, os.path.join(HERE, 'order_gate.py'), 'check', '033', FRAG, d],
                       capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, ORDER_GATE_DC=DC))
    return r.returncode, (r.stdout or r.stderr).strip()[-220:]


def case(name, text, src):
    d = os.path.join(BOX, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    open(os.path.join(d, os.path.basename(src)), 'w', encoding='utf-8').write(text)
    return d


def main():
    os.makedirs(BOX, exist_ok=True)
    src = glob.glob(os.path.join(CH, '033_中樞_*.md'))[0]
    t = open(src, encoding='utf-8').read()
    first, rest = t.split('\n', 1)
    assert first.startswith('已讀'), '前提:033 第一行是已讀行'
    res = []
    c, o = gate(case('RR0', t, src))
    res.append(('RR-0', c == 0, '%d:%s' % (c, o)))
    m = re.search(r'(\d)(\.\d{3}Z)', first)
    bumped = first[:m.start(1)] + str((int(m.group(1)) + 1) % 10) + first[m.end(1):]
    c, o = gate(case('RR1', bumped + '\n' + rest, src))
    res.append(('RR-1', c == 1, '%d:%s' % (c, o)))
    c, o = gate(case('RR2', rest, src))
    res.append(('RR-2', c == 1, '%d:%s' % (c, o)))
    dated = re.sub(r'(\d{4}-\d{2}-\d{2})T[\d:.]+Z', r'\1', first)
    c, o = gate(case('RR3', dated + '\n' + rest, src))
    res.append(('RR-3', c == 1, '%d:%s' % (c, o)))
    sys.path.insert(0, HERE)
    import preflight as P
    fake = os.path.join(BOX, 'fakedc')
    os.makedirs(os.path.join(fake, '2_指令', P.CHANNEL), exist_ok=True)
    os.makedirs(os.path.join(fake, '1_規格'), exist_ok=True)
    for a, b in ((os.path.join(DC, '00_中樞必讀.md'), os.path.join(fake, '00_中樞必讀.md')),
                 (os.path.join(DC, '1_規格', '00_索引_一頁.md'), os.path.join(fake, '1_規格', '00_索引_一頁.md'))):
        shutil.copy2(a, b)                                  # copy2 保留 mtime ⇒ 現值同真 DC
    open(os.path.join(fake, '2_指令', P.CHANNEL, os.path.basename(src)), 'w', encoding='utf-8').write(bumped + '\n' + rest)
    ok, why = P.c_readline(fake)
    res.append(('RR-1p', ok is False, why[:200]))
    for fid, ok, got in res:
        print(('✓' if ok else '✗'), fid, got)
    print('判定 %d / %d' % (sum(ok for _, ok, _ in res), len(res)))
    shutil.rmtree(BOX, ignore_errors=True)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == '__main__':
    sys.exit(main())
