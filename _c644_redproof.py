# -*- coding: utf-8 -*-
r"""★C-644 紅向(D3):把「manager 只看到送審那一版」關掉 → ★K-1 與 K-3 都要翻紅 → 還原 → sha256 相同。

★缺陷放法 = ★讓 `_ie_submitted_only()` 回 False(★等於回到改之前那個行為),★不是改成別的東西。
★判準:★K-1 過→不過(★manager 又看到最新那一版)★且 K-3 過→不過(★指名別版不再 403)。
★★同一輪要看住 ★K-2 —— ★它是別人的判準(C-627),★不得因為本輪而變紅。
★★還原放 `finally`(★C-640 的教訓:還原沒跑到,缺陷就留在碼上出貨)。
"""
import hashlib
import io
import json
import os
import subprocess
import sys

P = 'flask_backend/app.py'
OUT = r'D:\smartpn-datacenter\DC\3_過程\劇本證據\S14_act18_20260815.json'
GOOD = ("    u = _auth_user()\n"
        "    return bool(u and u.get('role') == 'manager')")
BAD = ("    u = _auth_user()\n"
       "    return False and bool(u and u.get('role') == 'manager')")


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def run18():
    r = subprocess.run([sys.executable, 's14_run.py', '--act', '18', '--headless'],
                       capture_output=True)
    got = {}
    if os.path.exists(OUT):
        for row in json.load(io.open(OUT, encoding='utf-8')):
            if row['step'] in ('K-1', 'K-2', 'K-3'):
                got[row['step']] = (row['verdict'], str(row['actual'])[:260])
    return r.returncode, got


raw0 = io.open(P, 'rb').read()
h0 = hashlib.sha256(raw0).hexdigest()
s0 = raw0.decode('utf-8')
NL = '\r\n' if raw0.count(b'\r\n') else '\n'
g, b = GOOD.replace('\n', NL), BAD.replace('\n', NL)
n = s0.count(g)
print('★被測檔 %s sha256=%s;換行=%s;★好的樣板命中 %d 筆'
      % (P, h0[:16], 'CRLF' if NL == '\r\n' else 'LF', n))
assert n == 1, '★命中不是 1 筆 ⇒ ★先修工具,不要動被測物(D6)'

try:
    io.open(P, 'wb').write(s0.replace(g, b, 1).encode('utf-8'))
    rc, got = run18()
    print('★★弄壞之後:RC=%d' % rc)
    for k in ('K-1', 'K-2', 'K-3'):
        v, a = got.get(k, ('(沒有)', ''))
        print('   ★%s = %s' % (k, v))
        print('      %s' % a)
    red = (got.get('K-1', ('', ''))[0] == '不過' and got.get('K-3', ('', ''))[0] == '不過')
    k2_ok_broken = (got.get('K-2', ('', ''))[0] == '過')
finally:
    io.open(P, 'wb').write(raw0)
    same = sha(P) == h0
    print('★還原後 sha256 逐位元相同 = %s' % same)

rc2, got2 = run18()
print('★★還原之後重跑:RC=%d' % rc2)
for k in ('K-1', 'K-2', 'K-3'):
    print('   ★%s = %s' % (k, got2.get(k, ('(沒有)',))[0]))
ok = (red and same and all(got2.get(k, ('',))[0] == '過' for k in ('K-1', 'K-2', 'K-3')))
print('★★K-2(別人的判準)弄壞那一輪仍然是「過」= %s(★本輪不得把它弄紅)' % k2_ok_broken)
print('★★紅向 = %s' % ('PASS' if (ok and k2_ok_broken) else 'FAIL'))
sys.exit(0 if (ok and k2_ok_broken) else 1)
