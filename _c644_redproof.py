# -*- coding: utf-8 -*-
r"""★C-644 紅向(D3):把「manager 只看到送審那一版」關掉 → ★K-1 與 K-3 都要翻紅 → 還原 → sha256 相同。

★缺陷放法 = ★讓 `_ie_submitted_only()` 回 False(★等於回到改之前那個行為),★不是改成別的東西。
★判準:★K-1 過→不過(★manager 又看到最新那一版)★且 K-3 過→不過(★指名別版不再 403)。
★★同一輪要看住 ★K-2 —— ★它是別人的判準(C-627),★不得因為本輪而變紅。
★★還原放 `finally`(★C-640 的教訓:還原沒跑到,缺陷就留在碼上出貨)。
"""
import hashlib, io, json, os, subprocess, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ── 紅向框架(工單 20261017 第十六項第 1 件)共用:跑 s14_run 一幕、取被測步驟的觀測值 ──
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402
ORD = r'D:\smartpn-datacenter\DC\3_過程\劇本證據'
# ★量測站埠與證據日期改由環境帶(預設 5153 / rfE_<tag>):不撞別人的 5141、不覆蓋 20260815 那份舊證據,
#   而且每輪先刪自己的輸出檔 ⇒ 沒跑出來就是「取不到」,不會讀到上一輪留下的舊檔。
RF_PORT = os.environ.get('SIM7_PORT', '5153')


def s14_rows(act, steps, tag):
    """跑 `s14_run.py --act <act>`,回 (rc, [(step, ok, actual)]);actual = 該步驟的畫面/庫實得(產品行為)。"""
    date = 'rfE_%s' % tag
    out = os.path.join(ORD, 'S14_act%s_%s.json' % (act, date))
    if os.path.exists(out):
        os.remove(out)
    env = dict(os.environ, SIM7_PORT=RF_PORT, SIM7_DATE=date, PYTHONIOENCODING='utf-8')
    r = subprocess.run([sys.executable, 's14_run.py', '--act', act, '--headless'], cwd=ROOT,
                       capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=3600)
    rows = []
    if not os.path.exists(out):
        print('   (s14_run 沒寫出證據檔 rc=%s;輸出末段)%s' % (r.returncode, ((r.stdout or '') + (r.stderr or ''))[-600:]))
    if os.path.exists(out):
        for row in json.load(io.open(out, encoding='utf-8')):
            if row['step'] in steps and row.get('act') != '一':
                rows.append((row['step'], row['verdict'] == '過', str(row['actual'])))
    return r.returncode, rows


def verdict_of(rows, step):
    for s, ok, a in rows:
        if s == step:
            return ('過' if ok else '不過'), a[:300]
    return '(沒有輸出檔或沒跑到)', ''


P = 'flask_backend/app.py'
GOOD = ("    u = _auth_user()\n"
        "    return bool(u and u.get('role') == 'manager')")
BAD = ("    u = _auth_user()\n"
       "    return False and bool(u and u.get('role') == 'manager')")
STEPS = ['K-1', 'K-2', 'K-3']


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def got_of(rows):
    return {k: verdict_of(rows, k) for k in STEPS}


raw0 = io.open(P, 'rb').read()
h0 = hashlib.sha256(raw0).hexdigest()
s0 = raw0.decode('utf-8')
NL = '\r\n' if raw0.count(b'\r\n') else '\n'
g, b = GOOD.replace('\n', NL), BAD.replace('\n', NL)
print('★被測檔 %s sha256=%s;換行=%s' % (P, h0[:16], 'CRLF' if NL == '\r\n' else 'LF'))
rc0, rows0 = s14_rows('18', STEPS, 'c644_good')
print('★★正向:RC=%d %s' % (rc0, {k: v[0] for k, v in got_of(rows0).items()}))
mech, rows = None, []
try:
    broken = RF.replace_once(s0, g, b)              # 機制層:錨點恰好一處、換了要變
except RF.RedInvalid as ex:
    mech, broken = str(ex), None
try:
    if broken is not None:
        io.open(P, 'wb').write(broken.encode('utf-8'))
        rc, rows = s14_rows('18', STEPS, 'c644_bad')
        print('★★弄壞之後:RC=%d' % rc)
    got = got_of(rows)
    for k in STEPS:
        v, a = got[k]
        print('   ★%s = %s' % (k, v))
        print('      %s' % a)
    k2_ok_broken = (got['K-2'][0] == '過')
finally:
    io.open(P, 'wb').write(raw0)
    same = sha(P) == h0
    print('★還原後 sha256 逐位元相同 = %s' % same)
rc2, rows2 = s14_rows('18', STEPS, 'c644_back')
got2 = got_of(rows2)
print('★★還原之後重跑:RC=%d' % rc2)
for k in STEPS:
    print('   ★%s = %s' % (k, got2[k][0]))
# 被測斷言 = K-1 與 K-3(本檔說明逐字);K-2 是別人的判準,照舊只看「弄壞那一輪仍是過」
V = RF.judge('C-644 _ie_submitted_only() 恆回 False', ['K-1', 'K-3'], RF.observations(rows0), rows, mech)
print(V.line())
print('紅向框架:' + RF.summary([V]))
ok = (V.counted and same and all(got2[k][0] == '過' for k in STEPS))
print('★★K-2(別人的判準)弄壞那一輪仍然是「過」= %s(★本輪不得把它弄紅)' % k2_ok_broken)
print('★★紅向 = %s' % ('PASS' if (ok and k2_ok_broken) else 'FAIL'))
sys.exit(0 if (ok and k2_ok_broken) else 1)
