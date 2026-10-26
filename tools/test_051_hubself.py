# -*- coding: utf-8 -*-
"""往來 051 第一項 驗收:preflight 第 22 項(工單缺「## 中樞自驗」段即紅)。
紅向五條照 051〈紅向〉逐條實跑(指令與輸出逐字印出),另加對照組與兩條邊界;乾跑表三格量實數。
副本放 DC\\9_待刪\\gate051_probe\\(檔名保留 051_中樞_ 前綴,order_gate 才會套 051 起的閘)。
用法:python tools\\test_051_hubself.py"""
import glob
import io
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preflight as P   # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
CH = os.path.join(DC, '2_指令', P.CHANNEL)
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'gate051_probe')
SRC = glob.glob(os.path.join(CH, '051_中樞_*.md'))[0]
REP = sorted(glob.glob(os.path.join(CH, '0[0-9][0-9]_執行端_回報_*.md')))[-1]
FRAG = 'preflight 加第 22 項'
res = []


def sh(args):
    r = subprocess.run([sys.executable] + args, cwd=os.path.dirname(HERE), capture_output=True, encoding='utf-8', errors='replace')
    out = (r.stdout + r.stderr).strip()
    print('   $ python ' + ' '.join('"%s"' % a if ' ' in a else a for a in args))
    print('   exit %d ⇐ %s' % (r.returncode, out))
    return r.returncode, out


def put(name, text):
    p = os.path.join(BOX, os.path.basename(SRC).replace('.md', '_%s.md' % name))
    io.open(p, 'w', encoding='utf-8', newline='').write(text)
    return p


def judge(tag, want, got):
    ok = want == got
    res.append((tag, ok))
    print('%s ⇒ 預期 %s、實得 %s:%s\n' % (tag, want, got, '合' if ok else '★不合'))


def main():
    if os.path.isdir(BOX):
        shutil.rmtree(BOX)
    os.makedirs(BOX)
    src = P.read(SRC)
    m = P.HUBSELF_HEAD.search(src)
    assert m, '051 本檔沒有自驗段標題 —— 紅向無從做起'
    nx = P.HUBSELF_NEXT.search(src, m.end())
    sec = src[m.start():nx.start()]
    print('051 本檔自驗段:第 %d 行起,%d 字\n' % (src[:m.start()].count('\n') + 1, len(sec)))

    print('紅向 1 · 051 本檔跑第 22 項 ⇒ 綠')
    rc, _ = sh(['tools/order_gate.py', 'hubself', SRC])
    pre = P.c_hubself(DC)
    print('   preflight 第 22 項(真 DC):%s' % (pre,))
    judge('紅向 1', ('綠', True), ('綠' if rc == 0 else '紅', pre[0]))

    print('紅向 2 · 副本刪掉「## 中樞自驗」整段 ⇒ 紅,且 order_gate 對該副本回 exit 1')
    p2 = put('紅向2_刪自驗段', src.replace(sec, '', 1))
    assert P.HUBSELF_HEAD.search(P.read(p2)) is None, '副本仍有自驗段標題 —— 病沒造上去'
    rc_h, _ = sh(['tools/order_gate.py', 'hubself', p2])
    rc_g, out_g = sh(['tools/order_gate.py', 'check', p2, FRAG])
    judge('紅向 2', ('紅', 1, True), ('紅' if rc_h else '綠', rc_g, '中樞自驗閘不過' in out_g))

    print('對照組 · 副本原樣(只換檔名)⇒ order_gate exit 0(證明紅向 2 的 exit 1 來自自驗閘,不是副本本身)')
    p0 = put('對照組_原樣', src)
    rc0, _ = sh(['tools/order_gate.py', 'check', p0, FRAG])
    judge('對照組', 0, rc0)

    print('紅向 3 · 副本四條留著、第 3 條清空 ⇒ 紅')
    lines = sec.split('\n')
    k = next(i for i, ln in enumerate(lines) if re.match(r'\s*3\.(\s|$)', ln))
    lines[k] = re.match(r'(\s*3\.)', lines[k]).group(1)
    p3 = put('紅向3_第3條清空', src.replace(sec, '\n'.join(lines), 1))
    print('   造上去:第 3 條那一行 → %r' % lines[k])
    rc3, out3 = sh(['tools/order_gate.py', 'hubself', p3])
    judge('紅向 3', ('紅', True), ('紅' if rc3 else '綠', '第 3 條空白' in out3))

    print('紅向 4 · 拿一份 NNN_執行端_回報_*.md 跑第 22 項 ⇒ 綠(回報不適用)')
    rc4, _ = sh(['tools/order_gate.py', 'hubself', REP])
    judge('紅向 4', '綠', '綠' if rc4 == 0 else '紅')

    print('邊界 a · 只剩 3 條 ⇒ 紅')
    lines = sec.split('\n')
    k4 = next(i for i, ln in enumerate(lines) if re.match(r'\s*4\.(\s|$)', ln))
    pa = put('邊界a_只剩3條', src.replace(sec, '\n'.join(lines[:k4]) + '\n\n---\n', 1))
    rca, outa = sh(['tools/order_gate.py', 'hubself', pa])
    judge('邊界 a', ('紅', True), ('紅' if rca else '綠', '只有 3 條' in outa))

    print('邊界 b · 標題改成「## 中樞自驗段」(不是逐字)⇒ 紅')
    pb = put('邊界b_標題不逐字', src.replace(src[m.start():m.end()], '## 中樞自驗段', 1))
    rcb, _ = sh(['tools/order_gate.py', 'hubself', pb])
    judge('邊界 b', '紅', '紅' if rcb else '綠')

    print('邊界 c · 整段包進 ``` ⇒ 紅(抄錄不算)')
    pc = put('邊界c_包進程式碼區塊', src.replace(sec, '```\n' + sec + '```\n', 1))
    rcc, _ = sh(['tools/order_gate.py', 'hubself', pc])
    judge('邊界 c', '紅', '紅' if rcc else '綠')

    print('乾跑表 · 往來現存每一份 NNN_中樞_*.md 套「缺中樞自驗段」(不看編號)')
    hit, tot = [], 0
    for p in sorted(glob.glob(os.path.join(CH, '[0-9][0-9][0-9]_中樞_*.md'))):
        tot += 1
        why = P.hubself_problem(p)
        print('   %s:%s' % (os.path.basename(p)[:3], why or '有'))
        if why:
            hit.append(os.path.basename(p)[:3])
    print('   ⇒ %d 份中命中(缺 / 不齊)%d 份:%s' % (tot, len(hit), hit))
    print('   preflight 第 22 項實際套的範圍(未回報、051 起):%s' % (P.c_hubself(DC),))
    print('\n判定 %d / %d 合' % (sum(ok for _, ok in res), len(res)))
    return 0 if all(ok for _, ok in res) else 1


if __name__ == '__main__':
    sys.exit(main())
