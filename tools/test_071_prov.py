# -*- coding: utf-8 -*-
"""往來 071 第一項驗收:preflight 第 23 項收窄(指派 / 禁止 / 要產生的新檔名不要出處;描述現況照擋)。
沙盒 = D:\\smartpn-station\\沙盒\\test071_<時間>\\(真往來資料夾一個 byte 都不動;做完整個刪掉)。
假工單編號 971;第一行已讀與中樞自驗段照抄 071 真檔,讓既有已讀閘 / 中樞自驗閘照常過。
舊版 = git HEAD 的 preflight.py(改之前),新版 = 工作樹。
  R-1 071 指定紅向:「現在待中樞裁共 50 筆」沒出處 ⇒ 新版 check exit 1(舊版也 exit 1)
  R-2 指派句:「把結果寫進 `5_產出\\071_往來\\結果.md`。」⇒ 新版 exit 0(舊版 exit 1 = 原本的誤擋)
  R-3 禁止句:「不得建在 `D:\\` 根目錄。」⇒ 新版 exit 0(舊版 exit 1)
  R-4 同一行指派 + 現況:「把結果寫進 `x.md`;現在待中樞裁共 50 筆。」⇒ 新版 exit 1(現況子句照擋)
  R-5 現況句帶指派字:「現在已寫進 `x.md` 共 50 筆。」⇒ 新版 exit 1(現況語在,照擋)
  R-6 紅向的紅向:新版複本把第 23 項拿掉(prov_problems 回 [])⇒ R-1 翻成 exit 0(證明 R-1 量得到東西)
用法:python tools/test_071_prov.py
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
import preflight as P            # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
REAL_CH = os.path.join(DC, '2_指令', '00_中樞與執行端往來')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test071_' + time.strftime('%Y%m%dT%H%M%S'))
NAME = '971_中樞_假出處收窄_20261030.md'
real = [n for n in os.listdir(REAL_CH) if n.startswith('071_中樞_')][0]
src = P.read(os.path.join(REAL_CH, real))
HEAD = src.split('\n', 1)[0]
SELF = re.search(r'(?ms)^## 中樞自驗\n.*?(?=^---|^## )', src).group(0)


def fake(body):
    return ('%s\n\n# 971 · 假工單\n\n%s\n---\n\n## 一 · 第一項 · 假項\n\n- **模組**:指揮中心\n- **規格節次**:`_協定.md` 四\n'
            '- **依據 Jim 哪一句**:Jim 2026-10-30 逐字「測試」\n\n%s\n' % (HEAD, SELF, body))


def tooldir(tag, psrc):
    d = os.path.join(BOX, 'tools_' + tag)
    os.makedirs(d)
    for n in os.listdir(HERE):
        if n.endswith('.py') and n != 'preflight.py':
            shutil.copyfile(os.path.join(HERE, n), os.path.join(d, n))
    open(os.path.join(d, 'preflight.py'), 'w', encoding='utf-8').write(psrc)
    return os.path.join(d, 'order_gate.py')


def one(script, tag, body):
    ch = os.path.join(BOX, 'ch_' + tag)
    os.makedirs(ch)
    open(os.path.join(ch, NAME), 'w', encoding='utf-8').write(fake(body))
    e = dict(os.environ, ORDER_GATE_DC=DC)
    r = subprocess.run([sys.executable, script, 'check', '971', '假項', ch], capture_output=True, env=e)
    return r.returncode, r.stdout.decode('utf-8', errors='replace').strip()


new_src = open(os.path.join(HERE, 'preflight.py'), encoding='utf-8').read()
old_src = subprocess.run(['git', '-C', HERE, 'show', 'HEAD:tools/preflight.py'], capture_output=True).stdout.decode('utf-8')
anchor = "    sec = item_text(text, title) or ''\n"
CASES = [('R-1', '現在待中樞裁共 50 筆', 1, 1),
         ('R-2', '把結果寫進 `5_產出\\071_往來\\結果.md`。', 0, 1),
         ('R-3', '不得建在 `D:\\` 根目錄。', 0, 1),
         ('R-4', '把結果寫進 `x.md`;現在待中樞裁共 50 筆。', 1, 1),
         ('R-5', '現在已寫進 `x.md` 共 50 筆。', 1, 1)]
os.makedirs(BOX)
res, logs = [], []
try:
    assert old_src and anchor in old_src and anchor in new_src, '舊版讀不到或錨點不在'
    assert 'PROV_ACT' not in old_src and 'PROV_ACT' in new_src, '新舊版沒有差別'
    g_new = tooldir('new', new_src)
    g_old = tooldir('old', old_src)
    red_src = new_src.replace(anchor, "    return []  # 紅向:第 23 項拿掉\n" + anchor, 1)
    assert '紅向:第 23 項拿掉' in red_src, '破壞沒造上去'
    g_red = tooldir('red', red_src)
    for fid, body, want_new, want_old in CASES:
        rn, on = one(g_new, fid + '_new', body)
        ro, oo = one(g_old, fid + '_old', body)
        ok = rn == want_new and ro == want_old and (rn == 0 or '沒有出處' in on)
        res.append((fid, ok, '新版 exit %d(要 %d)/ 舊版 exit %d(要 %d)' % (rn, want_new, ro, want_old)))
        logs.append((fid + ' 新版', body, rn, on))
        logs.append((fid + ' 舊版', body, ro, oo))
    rr, orr = one(g_red, 'R-6', CASES[0][1])
    res.append(('R-6', rr == 0, '第 23 項拿掉的複本 exit %d(要 0)' % rr))
    logs.append(('R-6 拿掉第 23 項', CASES[0][1], rr, orr))
finally:
    shutil.rmtree(BOX, ignore_errors=True)
for fid, ok, got in res:
    print(('✓' if ok else '✗'), fid, got)
print('--- 逐字輸出 ---')
for tag, body, rc, out in logs:
    print('[%s] 項內寫「%s」⇒ exit %d' % (tag, body, rc))
    for ln in out.split('\n'):
        print('    ' + ln)
print('沙盒已清:%s' % (not os.path.exists(BOX)))
sys.exit(0 if res and all(x[1] for x in res) else 1)
