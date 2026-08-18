# -*- coding: utf-8 -*-
"""★C-637 紅向(D3):把「只列真的存在的版本」弄回「寫死兩列」→ ★必翻紅 → 還原 → sha256 逐位元相同。"""
import hashlib, io, subprocess, sys
P = r'flask_backend\database.py'
GOOD = "        for e in (_es or [None]):"
BAD  = "        for e in (eolrs if True else _es):"   # ★缺陷:回到寫死 60/120 兩列

def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()

def run():
    r = subprocess.run([sys.executable, '_c637_verify.py'], capture_output=True, text=True)
    return r.returncode

s0 = io.open(P, encoding='utf-8').read()
h0 = sha(P)
print('★還原前 sha256 %s' % h0)
rc_good = run()
print('★修好的狀態 RC=%d(應為 0)' % rc_good)

assert s0.count(GOOD) == 1
io.open(P, 'w', encoding='utf-8').write(s0.replace(GOOD, BAD, 1))
rc_bad = run()
print('★放回缺陷 RC=%d(★應非 0 ＝ 翻紅)' % rc_bad)

io.open(P, 'w', encoding='utf-8').write(s0)
h1 = sha(P)
print('★還原後 sha256 %s;逐位元相同 = %s' % (h1, h1 == h0))
rc_back = run()
print('★還原後 RC=%d(應為 0)' % rc_back)
ok = (rc_good == 0 and rc_bad != 0 and h1 == h0 and rc_back == 0)
print('\n★★紅向 %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
