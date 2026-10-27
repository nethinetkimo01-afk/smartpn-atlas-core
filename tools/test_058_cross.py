# -*- coding: utf-8 -*-
"""往來 058 第二項驗收:order_gate 跨工單比對(五道紅向照 058 逐字)。
沙盒 = D:\\smartpn-station\\沙盒\\test058_<時間>\\(真往來資料夾一個 byte 都不動;做完整個刪掉)。
  X-1 兩則假工單都寫要改 `1_規格\\00_索引.md`、都沒有取代句 ⇒ check 其中一則 exit 1,訊息印出兩則與撞到的檔名
  X-2 其中一則加「本則排在〈021〉第一項之後」⇒ 兩則 check 都 exit 0
  X-3 紅向:order_gate 複本把跨工單檢查拿掉(cc = [])⇒ X-1 翻成 exit 0;過紅向框架
  X-4 真往來資料夾:058 第二項 check ⇒ exit 0
  X-5 重現 057 落檔當時:沙盒放 053 / 055 / 056 / 057 四則中樞工單、不放回報(當時中樞以為三則還沒做完)
      ⇒ check 057 exit 1(第 35 筆改索引 ⇒ 索引一頁重產,撞到別則已讀行引的 00_索引_一頁.md)
用法:python tools/test_058_cross.py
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
REAL_CH = os.path.join(DC, '2_指令', '00_中樞與執行端往來')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test058_' + time.strftime('%Y%m%dT%H%M%S'))
A = '021_中樞_假甲_20261027.md'
B = '022_中樞_假乙_20261027.md'


def order(title, spec, body):
    return ('# 假工單\n\n## 一 · 第一項 · %s\n\n- **模組**:指揮中心\n- **規格節次**:%s\n'
            '- **依據 Jim 哪一句**:Jim 2026-10-27 逐字「測試」\n\n%s\n' % (title, spec, body))


def gate(script, nnn, frag, ch):
    e = dict(os.environ, ORDER_GATE_DC=DC)
    r = subprocess.run([sys.executable, script, 'check', nnn, frag, ch], capture_output=True, env=e)
    return r.returncode, r.stdout.decode('utf-8', errors='replace').strip()


def fake_ch(tag, b_extra=''):
    ch = os.path.join(BOX, tag)
    os.makedirs(ch)
    open(os.path.join(ch, A), 'w', encoding='utf-8').write(order('改索引甲', '`_協定.md` 四', '要改 `1_規格\\00_索引.md` 第 185 行。'))
    open(os.path.join(ch, B), 'w', encoding='utf-8').write(order('改索引乙', '`_協定.md` 六', '要改 `1_規格\\00_索引.md` C9 那一列。' + b_extra))
    return ch


def run_x1(script):
    ch = fake_ch('x1_' + os.path.basename(os.path.dirname(script)))
    rc, out = gate(script, '021', '改索引甲', ch)
    ok = rc == 1 and A in out and B in out and '00_索引.md' in out
    return [('X-1', ok, 'exit %d' % rc)], (rc, out)


os.makedirs(BOX)
res, logs = [], []
try:
    good = os.path.join(BOX, 'good', 'order_gate.py')
    os.makedirs(os.path.dirname(good))
    for f in ('order_gate.py', 'preflight.py'):
        shutil.copyfile(os.path.join(HERE, f), os.path.join(BOX, 'good', f))
    base, (rc, out) = run_x1(good)
    res += base
    logs.append(('X-1', 'python tools\\order_gate.py check 021 改索引甲 <沙盒往來>', rc, out))
    ch2 = fake_ch('x2', '\n本則排在〈021〉第一項之後。')
    rc_a, out_a = gate(good, '021', '改索引甲', ch2)
    rc_b, out_b = gate(good, '022', '改索引乙', ch2)
    res.append(('X-2', rc_a == 0 and rc_b == 0, 'exit %d / %d' % (rc_a, rc_b)))
    logs.append(('X-2 甲', 'check 021 改索引甲(乙加了順序句)', rc_a, out_a))
    logs.append(('X-2 乙', 'check 022 改索引乙', rc_b, out_b))
    # X-3 紅向
    bad_dir = os.path.join(BOX, 'red')
    os.makedirs(bad_dir)
    shutil.copyfile(os.path.join(HERE, 'preflight.py'), os.path.join(bad_dir, 'preflight.py'))
    src = open(good, encoding='utf-8').read()
    red = RF.replace_once(src, '        cc = cross_conflicts(p, t, ch)\n', '        cc = []  # 紅向:跨工單檢查拿掉\n')
    bad = os.path.join(bad_dir, 'order_gate.py')
    open(bad, 'w', encoding='utf-8').write(red)
    assert 'cc = []  # 紅向' in open(bad, encoding='utf-8').read(), '破壞沒造上去'
    redres, (rrc, rout) = run_x1(bad)
    logs.append(('X-3', 'check 021 改索引甲(order_gate 複本 cc = [])', rrc, rout))
    v = RF.judge('跨工單檢查拿掉(cc = [])', 'X-1', RF.observations(base), redres)
    # X-4 真往來資料夾 058
    rc4, out4 = gate(os.path.join(HERE, 'order_gate.py'), '058', '跨工單比對', REAL_CH)
    res.append(('X-4', rc4 == 0, 'exit %d' % rc4))
    logs.append(('X-4', 'python tools\\order_gate.py check 058 跨工單比對', rc4, out4))
    # X-5 重現 057 落檔當時
    ch5 = os.path.join(BOX, 'x5')
    os.makedirs(ch5)
    for n in os.listdir(REAL_CH):
        if n[:3] in ('053', '055', '056', '057') and '_中樞_' in n:
            shutil.copyfile(os.path.join(REAL_CH, n), os.path.join(ch5, n))
    rc5, out5 = gate(os.path.join(HERE, 'order_gate.py'), '057', '執行下列裁定', ch5)
    res.append(('X-5', rc5 == 1 and '053_中樞_' in out5, 'exit %d' % rc5))
    logs.append(('X-5', 'check 057 執行下列裁定 <沙盒:053/055/056/057 四則中樞工單,無回報>', rc5, out5))
finally:
    shutil.rmtree(BOX, ignore_errors=True)
for fid, ok, got in res:
    print(('✓' if ok else '✗'), fid, got)
print(' ', v.state, getattr(v, 'why', ''))
print(RF.summary([v]))
print('--- 逐字輸出 ---')
for tag, cmd, rc, out in logs:
    print('[%s] %s ⇒ exit %d' % (tag, cmd, rc))
    for ln in out.split('\n'):
        print('    ' + ln)
print('沙盒已清:%s' % (not os.path.exists(BOX)))
sys.exit(0 if all(x[1] for x in res) and v.state == RF.VALID else 1)
