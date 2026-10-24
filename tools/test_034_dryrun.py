# -*- coding: utf-8 -*-
"""往來 034 第一項第 5 點 · 判準乾跑閘(標記法)紅向 RG-5~RG-9。工單複本放 DC\\9_待刪\\034_dryrun\\,原檔不動。

  RG-5 拿 034 本檔餵 order_gate ⇒ 第一項 exit 0;對照:第二項(不是改判準)也 exit 0
  RG-6 把 034 第一項的「開始」標記刪掉 ⇒ exit 1
  RG-7 把 034 第一項的乾跑表整個搬到「零」節(標記一起搬)⇒ exit 1
  RG-8 把 034 第一項的乾跑表(含標記)改包進 ``` ⇒ exit 1(``` 內不算)
  RG-9 拿 028 本檔餵(dryrun 子命令,不看編號)⇒ 第一、二項都 exit 1
用法:python tools/test_034_dryrun.py
"""
import glob
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
CH = r'D:\smartpn-datacenter\DC\2_指令\00_中樞與執行端往來'
BOX = r'D:\smartpn-datacenter\DC\9_待刪\034_dryrun'
S = '<!-- 乾跑表:034第一項 開始 -->'
E = '<!-- 乾跑表:034第一項 結束 -->'


def gate(sub, order, frag, ch):
    r = subprocess.run([sys.executable, os.path.join(HERE, 'order_gate.py'), sub, order, frag, ch],
                       capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, (r.stdout or r.stderr).strip()[-200:]


def case(name, text, src):
    d = os.path.join(BOX, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    open(os.path.join(d, os.path.basename(src)), 'w', encoding='utf-8').write(text)
    return d


def main():
    os.makedirs(BOX, exist_ok=True)
    src = glob.glob(os.path.join(CH, '034_中樞_*.md'))[0]
    s28 = glob.glob(os.path.join(CH, '028_中樞_*.md'))[0]
    t = open(src, encoding='utf-8').read()
    assert t.count(S) == 1 and t.count(E) == 1, '前提:034 第一項標記各一個'
    i, j = t.index(S), t.index(E) + len(E)
    block = t[i:j]
    res = []
    # RG-5
    d = case('RG5', t, src)
    c1, o1 = gate('check', '034', '乾跑閘改用標記法', d)
    c2, o2 = gate('check', '034', '更新鍵的目標樹', d)
    res.append(('RG-5', c1 == 0 and c2 == 0, '第一項 %d / 第二項(對照)%d:%s' % (c1, c2, o1)))
    # RG-6
    d = case('RG6', t.replace(S, '', 1), src)
    c, o = gate('check', '034', '乾跑閘改用標記法', d)
    res.append(('RG-6', c == 1, '%d:%s' % (c, o)))
    # RG-7:乾跑表搬到「零」節(零節在第一項之前)
    t7 = t[:i] + t[j:]
    z = t7.index('## 零')
    znext = t7.index('\n', z) + 1
    t7 = t7[:znext] + '\n' + block + '\n' + t7[znext:]
    d = case('RG7', t7, src)
    c, o = gate('check', '034', '乾跑閘改用標記法', d)
    res.append(('RG-7', c == 1, '%d:%s' % (c, o)))
    # RG-8
    d = case('RG8', t[:i] + '```\n' + block + '\n```' + t[j:], src)
    c, o = gate('check', '034', '乾跑閘改用標記法', d)
    res.append(('RG-8', c == 1, '%d:%s' % (c, o)))
    # RG-9
    t28 = open(s28, encoding='utf-8').read()
    d = case('RG9', t28, s28)
    c1, o1 = gate('dryrun', '028', '封閉清單加第五種字面', d)
    c2, o2 = gate('dryrun', '028', '新閘「判準乾跑」', d)
    res.append(('RG-9', c1 == 1 and c2 == 1, '第一項 %d / 第二項 %d:%s | %s' % (c1, c2, o1, o2)))
    for fid, ok, got in res:
        print(('✓' if ok else '✗'), fid, got)
    print('判定 %d / %d' % (sum(ok for _, ok, _ in res), len(res)))
    shutil.rmtree(BOX, ignore_errors=True)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == '__main__':
    sys.exit(main())
