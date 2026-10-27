# -*- coding: utf-8 -*-
"""往來 059 第一項驗收(三道紅向照 059 逐字)。沙盒 D:\\smartpn-station\\沙盒\\test059_<時間>\\:
真 `00_現在狀態.md`、`3_過程\\任務歷史.md` 拷進沙盒 DC(真檔一個 byte 都不動),PROGRESS_DC / DOORBELL_DC 指沙盒。
  Q-1 跑兩輪(第一輪寫段甲、第二輪寫段乙)⇒ 第二輪後第 0 節進度段只有 1 段且是段乙;任務歷史查得到段甲逐字
  Q-2 紅向:progress_seg 複本把「先搬上一輪」拿掉,再跑一輪(寫段丙)⇒ 變成 2 段,且 doorbell.clean_growth() 報出變大;過紅向框架
  Q-3 搬走的每一段,任務歷史裡的副本與搬之前的原文逐字相同
用法:python tools/test_059_progress.py
"""
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test059_' + time.strftime('%Y%m%dT%H%M%S'))
A = '**往來 901 進度**(測試段甲):第一輪。'
B = '**往來 902 進度**(測試段乙):第二輪。'
C = '**往來 903 進度**(測試段丙):紅向那一輪。'


def mk(tag):
    d = os.path.join(BOX, tag, 'DC')
    os.makedirs(os.path.join(d, '3_過程'))
    shutil.copyfile(os.path.join(DC, '00_現在狀態.md'), os.path.join(d, '00_現在狀態.md'))
    shutil.copyfile(os.path.join(DC, '3_過程', '任務歷史.md'), os.path.join(d, '3_過程', '任務歷史.md'))
    return d


def env(d):
    return dict(os.environ, PROGRESS_DC=d, DOORBELL_DC=d, DOORBELL_LOCKDIR=os.path.join(os.path.dirname(d), 'lock'))


def write(script, d, par):
    f = os.path.join(os.path.dirname(d), 'par.txt')
    open(f, 'w', encoding='utf-8').write(par)
    r = subprocess.run([sys.executable, script, 'write', f], env=env(d), capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', errors='replace').strip()


def segs(script_dir, d):
    sys.path.insert(0, script_dir)
    import importlib
    os.environ['PROGRESS_DC'] = d
    import progress_seg as PS
    importlib.reload(PS)
    sys.path.pop(0)
    return PS.segments(open(os.path.join(d, '00_現在狀態.md'), encoding='utf-8').read())


def growth(d):
    code = 'import sys; sys.path.insert(0, %r); import doorbell as D; print(D.clean_growth())' % HERE
    r = subprocess.run([sys.executable, '-c', code], env=env(d), capture_output=True)
    return r.stdout.decode('utf-8', errors='replace').strip()


os.makedirs(BOX)
res, logs = [], []
try:
    good = os.path.join(HERE, 'progress_seg.py')
    d = mk('q1')
    before = segs(HERE, d)
    rc1, o1 = write(good, d, A)
    after1 = segs(HERE, d)
    rc2, o2 = write(good, d, B)
    after2 = segs(HERE, d)
    hist = open(os.path.join(d, '3_過程', '任務歷史.md'), encoding='utf-8').read()
    ok1 = rc1 == 0 and rc2 == 0 and len(after2) == 1 and after2[0][3] == B and ('~~~~text\n%s\n~~~~' % A) in hist
    res.append(('Q-1', ok1, '改前 %d 段 → 第一輪後 %d 段 → 第二輪後 %d 段;段甲在任務歷史:%s'
                % (len(before), len(after1), len(after2), ('~~~~text\n%s\n~~~~' % A) in hist)))
    logs += [('Q-1 第一輪', o1), ('Q-1 第二輪', o2)]
    ok3 = all(('~~~~text\n%s\n~~~~' % s[3]) in hist for s in before) and len(before) > 0
    res.append(('Q-3', ok3, '搬走的 %d 段(真檔現存那幾段)逐字都在任務歷史' % len(before)))
    # Q-2 紅向:在 Q-1 第二輪後的狀態上,用拿掉搬移的複本再跑一輪
    rd = os.path.join(BOX, 'red')
    os.makedirs(rd)
    src = open(good, encoding='utf-8').read()
    red = RF.replace_once(src, '    moved = 0\n    if segs:\n', '    moved = 0\n    if False and segs:  # 紅向:先搬上一輪拿掉\n')
    open(os.path.join(rd, 'progress_seg.py'), 'w', encoding='utf-8').write(red)
    assert '紅向:先搬上一輪拿掉' in open(os.path.join(rd, 'progress_seg.py'), encoding='utf-8').read(), '破壞沒造上去'
    g0 = growth(d)                                       # 存一份基準(clean_prev)
    rc, o = write(os.path.join(rd, 'progress_seg.py'), d, C)
    after3 = segs(HERE, d)
    g1 = growth(d)
    logs += [('Q-2 紅向那一輪', o), ('Q-2 clean_growth', g1)]
    base = [('Q-2', len(after2) == 1, len(after2))]
    v = RF.judge('先搬上一輪拿掉', 'Q-2', RF.observations(base), [('Q-2', len(after3) == 1, len(after3))])
    res.append(('Q-2', v.state == RF.VALID and len(after3) == 2 and '00_現在狀態.md' in g1,
                '拿掉後 %d 段;clean_growth:%s' % (len(after3), g1[:120] or '(空)')))
finally:
    shutil.rmtree(BOX, ignore_errors=True)
for fid, ok, got in res:
    print(('✓' if ok else '✗'), fid, got)
print(' ', v.state, getattr(v, 'why', ''))
print(RF.summary([v]))
for tag, out in logs:
    print('[%s] %s' % (tag, out))
print('沙盒已清:%s' % (not os.path.exists(BOX)))
sys.exit(0 if all(x[1] for x in res) else 1)
