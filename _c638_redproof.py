# -*- coding: utf-8 -*-
"""★C-638 紅向(D3):把 `.zt thead th` 的 sticky 拿掉 → ★1-6 必翻紅 → 還原 → sha256 逐位元相同。

★★為什麼要跑這一條:★1-6 這一輪是【第一次量到】,★而一個從來不會紅的判準,
  ★綠了也不代表它在量東西(SKILL 八節 D3)。
"""
import hashlib, io, json, os, subprocess, sys

P = 'ie_model_edit.html'
GOOD = '.zt thead th{position:sticky;top:0;z-index:5}'
# ★★缺陷要挑對:★只把 position 改 static ★不夠 —— ★第一個 `th` 同時吃到
#   `.zt th.frz{position:sticky}`(凍結欄那一條)⇒ ★它還是黏著,★判準不會紅
#   (★實得:第一版紅向【沒紅】,★那是【缺陷沒放進去】,不是判準壞)。
#   ⇒ ★連 `top` 一起拿掉:★`top:auto` = ★不做垂直吸附。
BAD = '.zt thead th{position:static;top:auto;z-index:5}'
OUT = r'D:\smartpn-datacenter\DC\3_過程\劇本證據\S14_act16_20260815.json'


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def run16():
    r = subprocess.run([sys.executable, 's14_run.py', '--act', '16', '--headless'],
                       capture_output=True)
    v = '(沒有輸出檔)'
    if os.path.exists(OUT):
        for row in json.load(io.open(OUT, encoding='utf-8')):
            if row['step'] == '1-6':
                v = row['verdict']
                print('   實得:%s' % str(row['actual'])[:300])
    return r.returncode, v


# ★★一律用【二進位】讀寫:★文字模式在 Windows 會把換行從 LF 換成 CRLF ⇒
#   ★還原後 sha256 一定對不上(★實得:第一版還原後整份 2627 行都變了)。
s0b = io.open(P, 'rb').read()
s0 = s0b.decode('utf-8')
h0 = sha(P)
assert s0.count(GOOD) == 1, '找不到那一條 CSS（先確認選擇器）'
print('★還原前 sha256 %s' % h0)
rc1, v1 = run16()
print('★修好的狀態:1-6 = %s(應「過」);RC=%d' % (v1, rc1))

io.open(P, 'wb').write(s0.replace(GOOD, BAD, 1).encode('utf-8'))
rc2, v2 = run16()
print('★放回缺陷(sticky → static):1-6 = %s(★應非「過」);RC=%d' % (v2, rc2))

io.open(P, 'wb').write(s0b)
h1 = sha(P)
print('★還原後 sha256 %s;★逐位元相同 = %s' % (h1, h1 == h0))
ok = (v1 == '過' and v2 != '過' and h1 == h0)
print('\n★★紅向 %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
