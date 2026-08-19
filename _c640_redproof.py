# -*- coding: utf-8 -*-
r"""★C-640 紅向(D3):把「唯讀帳號只看得到鎖定版」拿掉 → ★V-4 必翻紅 → 還原 → sha256 逐位元相同。

★缺陷放法 = ★把 C-640 那兩個判斷關掉(★等於回到改之前那個行為),
  ★不是改成別的東西 —— ★紅向要證的是【這一段改動】真的在起作用。
★★一律二進位讀寫:★文字模式在 Windows 會把換行 LF 換成 CRLF ⇒ 還原後 sha256 對不上。
★★D6(工具先驗,★本輪第 1 次):★第一版樣板寫成 LF,★而 app.py 全檔是 CRLF(3629 行)
  ⇒ ★命中 0、腳本自己 AssertionError ——★量測工具自己對不上,★不是被測物有問題。
  ★修法:★照被測檔【真正的換行】把樣板轉一次(★不是把檔案改成 LF,那會讓還原後 sha256 對不上)。
"""
import hashlib
import io
import json
import os
import subprocess
import sys

P = r'flask_backend\app.py'
OUT = r'D:\smartpn-datacenter\DC\3_過程\劇本證據\S14_act17_20260815.json'
PAIRS = [
    # (好的, 壞的)
    ("        if _ie_locked_only():\n            _lk = _model_locked_stage(model_id, _e)",
     "        if False and _ie_locked_only():\n            _lk = _model_locked_stage(model_id, _e)"),
    ("    if _ie_locked_only():\n        _lk = _model_locked_stage(model_id, eolr)",
     "    if False and _ie_locked_only():\n        _lk = _model_locked_stage(model_id, eolr)"),
]


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def run17():
    r = subprocess.run([sys.executable, 's14_run.py', '--act', '17', '--headless'],
                       capture_output=True)
    v, actual = '(沒有輸出檔)', ''
    if os.path.exists(OUT):
        for row in json.load(io.open(OUT, encoding='utf-8')):
            if row['step'] == 'V-4':
                v, actual = row['verdict'], str(row['actual'])[:260]
    return r.returncode, v, actual


s0b = io.open(P, 'rb').read()
s0 = s0b.decode('utf-8')
h0 = sha(P)
# ★★D6:照被測檔真正的換行把樣板轉一次(CRLF ⇔ LF)
NL = chr(13) + chr(10) if s0b.count(chr(13).encode() + chr(10).encode()) else chr(10)
PAIRS = [(g.replace(chr(10), NL), b.replace(chr(10), NL)) for g, b in PAIRS]
for good, _bad in PAIRS:
    assert s0.count(good) == 1, '找不到(命中 %d):%s' % (s0.count(good), good[:40])
print('★換行 = %s;★兩個樣板各命中 1 次(★工具先驗過了)'
      % ('CRLF' if NL != chr(10) else 'LF'))
print('★還原前 sha256 %s' % h0)
rc1, v1, a1 = run17()
print('★修好的狀態:V-4 = %s(應「過」);RC=%d' % (v1, rc1))
print('   %s' % a1)

bad_src = s0
for good, bad in PAIRS:
    bad_src = bad_src.replace(good, bad, 1)
# ★★D6(本輪第 2 次,★上一圈真的被這件事咬到):★放完缺陷到還原之間若斷了
#   (context 滿、被殺、run17 丟例外),★app.py 會【停在壞的那一版】——
#   ★量測工具把被測物弄壞了且不自己收。★★還原改放 finally,★不改紅向要證的事。
io.open(P, 'wb').write(bad_src.encode('utf-8'))
try:
    rc2, v2, a2 = run17()
finally:
    io.open(P, 'wb').write(s0b)
print('★放回缺陷(關掉 C-640 那兩個判斷):V-4 = %s(★應非「過」);RC=%d' % (v2, rc2))
print('   %s' % a2)

h1 = sha(P)
print('★還原後 sha256 %s;★逐位元相同 = %s' % (h1, h1 == h0))
ok = (v1 == '過' and v2 != '過' and h1 == h0)
print('\n★★紅向 %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
