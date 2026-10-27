# -*- coding: utf-8 -*-
"""往來 060 第一項驗收:preflight 第 23 項(數字與引用要帶出處)+ order_gate claims(動工前重量)。六道紅向照 060 逐字。
沙盒 = D:\\smartpn-station\\沙盒\\test060_<時間>\\(真往來資料夾一個 byte 都不動;做完整個刪掉)。
假工單編號 961(≥ 060 才套第 23 項);第一行已讀與中樞自驗段照抄 060 真檔,讓既有已讀閘 / 中樞自驗閘照常過。
  P-1 項內寫「共 123 筆」沒有出處 ⇒ check exit 1,訊息指出「123 筆」
  P-2 改成「共 123 筆(實得:`python tools\\x.py count` 輸出第 3 行)」⇒ exit 0
  P-3 改成「共 123 筆【未量】」⇒ exit 0
  P-4 紅向:preflight 複本把第 23 項拿掉(prov_problems 回 [])⇒ P-1 翻成 exit 0;過紅向框架
  P-5 重量:假工單寫「`DC\\00_心跳.md` 是 999 b(實得:Drive metadata)」⇒ claims exit 1、印「停手」與實際 byte 數
  P-6 真 060 本檔:preflight 第 23 項判法 0 處、order_gate check 060 exit 0
用法:python tools/test_060_prov.py
"""
import os
import re
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402
import preflight as P            # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
REAL_CH = os.path.join(DC, '2_指令', '00_中樞與執行端往來')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test060_' + time.strftime('%Y%m%dT%H%M%S'))
NAME = '961_中樞_假出處_20261027.md'
real060 = [n for n in os.listdir(REAL_CH) if n.startswith('060_中樞_')][0]
src060 = P.read(os.path.join(REAL_CH, real060))
HEAD = src060.split('\n', 1)[0]
SELF = re.search(r'(?ms)^## 中樞自驗\n.*?(?=^---|^## )', src060).group(0)


def fake(body):
    return ('%s\n\n# 961 · 假工單\n\n%s\n---\n\n## 一 · 第一項 · 假項\n\n- **模組**:指揮中心\n- **規格節次**:`_協定.md` 六\n'
            '- **依據 Jim 哪一句**:Jim 2026-10-27 逐字「測試」\n\n%s\n' % (HEAD, SELF, body))


def gate(script, sub, ch):
    e = dict(os.environ, ORDER_GATE_DC=DC)
    r = subprocess.run([sys.executable, script, sub, '961', '假項', ch], capture_output=True, env=e)
    return r.returncode, r.stdout.decode('utf-8', errors='replace').strip()


def one(script, tag, body, sub='check'):
    ch = os.path.join(BOX, tag)
    os.makedirs(ch)
    open(os.path.join(ch, NAME), 'w', encoding='utf-8').write(fake(body))
    return gate(script, sub, ch)


def run_p1(script):
    rc, out = one(script, 'p1_' + os.path.basename(os.path.dirname(script)), '本次要處理的共 123 筆。')
    return [('P-1', rc == 1 and '123 筆' in out, 'exit %d' % rc)], (rc, out)


os.makedirs(BOX)
res, logs = [], []
try:
    good = os.path.join(HERE, 'order_gate.py')
    base, (rc, out) = run_p1(good)
    res += base
    logs.append(('P-1', 'check 961 假項(「共 123 筆」沒出處)', rc, out))
    rc, out = one(good, 'p2', '本次要處理的共 123 筆(實得:`python tools\\x.py count` 輸出第 3 行)。')
    res.append(('P-2', rc == 0, 'exit %d' % rc))
    logs.append(('P-2', 'check 961 假項(實得:…)', rc, out))
    rc, out = one(good, 'p3', '本次要處理的共 123 筆【未量】。')
    res.append(('P-3', rc == 0, 'exit %d' % rc))
    logs.append(('P-3', 'check 961 假項(【未量】)', rc, out))
    red_dir = os.path.join(BOX, 'red')
    os.makedirs(red_dir)
    shutil.copyfile(good, os.path.join(red_dir, 'order_gate.py'))
    psrc = open(os.path.join(HERE, 'preflight.py'), encoding='utf-8').read()
    pred = RF.replace_once(psrc, '    sec = item_text(text, title) or \'\'\n    out, fence, dry, skip = [], False, False, False\n',
                           '    return []  # 紅向:第 23 項拿掉\n    sec = item_text(text, title) or \'\'\n    out, fence, dry, skip = [], False, False, False\n')
    open(os.path.join(red_dir, 'preflight.py'), 'w', encoding='utf-8').write(pred)
    assert '紅向:第 23 項拿掉' in open(os.path.join(red_dir, 'preflight.py'), encoding='utf-8').read(), '破壞沒造上去'
    redres, (rrc, rout) = run_p1(os.path.join(red_dir, 'order_gate.py'))
    logs.append(('P-4', 'check 961 假項(preflight 複本第 23 項拿掉)', rrc, rout))
    v = RF.judge('第 23 項拿掉(prov_problems 回 [])', 'P-1', RF.observations(base), redres)
    heart = os.path.getsize(os.path.join(DC, '00_心跳.md'))
    rc, out = one(good, 'p5', '`DC\\00_心跳.md` 是 999 b(實得:Drive metadata)。', sub='claims')
    res.append(('P-5', rc == 1 and '停手' in out and ('實際量到 %d b' % heart) in out and heart != 999, 'exit %d' % rc))
    logs.append(('P-5', 'claims 961 假項(心跳檔寫 999 b)', rc, out))
    n_prob = sum(len(P.prov_problems(src060, t)) for t, _m in P.order_items(src060))
    e = dict(os.environ)
    r = subprocess.run([sys.executable, good, 'check', '060', '第 23 項'], capture_output=True, env=e)
    o6 = r.stdout.decode('utf-8', errors='replace').strip()
    res.append(('P-6', n_prob == 0 and r.returncode == 0, '060 缺出處 %d 處、check exit %d' % (n_prob, r.returncode)))
    logs.append(('P-6', 'python tools\\order_gate.py check 060 第 23 項(真檔)', r.returncode, o6))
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
