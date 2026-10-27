# -*- coding: utf-8 -*-
"""往來 057「040 第二項」保守版驗收(唯讀,真 DC):
  C-1 第 1 項對新格式不再恆過:040 本檔〈二 · 第二項〉(規格節次只引 `_協定.md`,索引查不到)逐項判 ⇒ 被點名
  C-2 對照:舊判法(只認「## 第X項」開頭)對 040 本檔一項都不查 ⇒ 0 項被點名(證明改前是恆過)
  C-3 第 13 項照實紅:拿 040 本檔跑 c_cite ⇒ 不過,且點名 040 L84(不替自己的檔開例外)
  RC-1 紅向:preflight 複本把 C1_ITEM_FROM 改成 999(新判法關掉)⇒ C-1 翻紅;過紅向框架
用法:python tools/test_057_040.py
"""
import importlib.util
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402
import preflight as P            # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
CH = os.path.join(DC, '2_指令', P.CHANNEL)
O40 = os.path.join(CH, [n for n in os.listdir(CH) if n.startswith('040_中樞_')][0])
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test057_040_' + time.strftime('%Y%m%dT%H%M%S'))


def load(path):
    spec = importlib.util.spec_from_file_location('pf_%d' % id(path), path)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))
    spec.loader.exec_module(m)
    sys.path.pop(0)
    return m


def run(mod):
    ok, why = mod.c1(DC, [O40])
    return [('C-1', (not ok) and '第二項' in why, why[:160])]


os.makedirs(BOX)
try:
    base = run(P)
    # C-2:舊判法 = C1_ITEM_FROM 關掉(與紅向同一個複本)
    src = open(os.path.join(HERE, 'preflight.py'), encoding='utf-8').read()
    red = RF.replace_once(src, 'C1_ITEM_FROM = 40 ', 'C1_ITEM_FROM = 999 ')
    for f in os.listdir(HERE):
        if f.endswith('.py') and f != 'preflight.py':
            shutil.copyfile(os.path.join(HERE, f), os.path.join(BOX, f))
    rp = os.path.join(BOX, 'preflight.py')
    open(rp, 'w', encoding='utf-8').write(red)
    redm = load(rp)
    ok2, why2 = redm.c1(DC, [O40])
    c2 = ('C-2', ok2 and why2 == '', '舊判法:%s' % ('過(0 項被點名)' if ok2 else why2[:120]))
    ok3, why3 = P.c_cite(DC, [O40])
    c3 = ('C-3', (not ok3) and '040_' in why3 and 'L84' in why3, why3[:200])
    v = RF.judge('C1_ITEM_FROM 改 999(新判法關掉)', 'C-1', RF.observations(base), run(redm))
finally:
    shutil.rmtree(BOX, ignore_errors=True)
res = base + [c2, c3]
for fid, ok, got in res:
    print(('✓' if ok else '✗'), fid, got)
print(' ', v.state, getattr(v, 'why', ''))
print(RF.summary([v]))
print('沙盒已清:%s' % (not os.path.exists(BOX)))
sys.exit(0 if all(x[1] for x in res) and v.state == RF.VALID else 1)
