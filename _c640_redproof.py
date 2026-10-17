# -*- coding: utf-8 -*-
r"""★C-640 紅向(D3):把「唯讀帳號只看得到鎖定版」拿掉 → ★V-4 必翻紅 → 還原 → sha256 逐位元相同。

★缺陷放法 = ★把 C-640 那兩個判斷關掉(★等於回到改之前那個行為),
  ★不是改成別的東西 —— ★紅向要證的是【這一段改動】真的在起作用。
★★一律二進位讀寫:★文字模式在 Windows 會把換行 LF 換成 CRLF ⇒ 還原後 sha256 對不上。
★★D6(工具先驗,★本輪第 1 次):★第一版樣板寫成 LF,★而 app.py 全檔是 CRLF(3629 行)
  ⇒ ★命中 0、腳本自己 AssertionError ——★量測工具自己對不上,★不是被測物有問題。
  ★修法:★照被測檔【真正的換行】把樣板轉一次(★不是把檔案改成 LF,那會讓還原後 sha256 對不上)。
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


P = r'flask_backend\app.py'
STEP = 'V-4'
PAIRS = [
    # (好的, 壞的)
    ("        if _ie_locked_only():\n            _lk = _model_locked_stage(model_id, _e)",
     "        if False and _ie_locked_only():\n            _lk = _model_locked_stage(model_id, _e)"),
    ("    if _ie_locked_only():\n        _lk = _model_locked_stage(model_id, eolr)",
     "    if False and _ie_locked_only():\n        _lk = _model_locked_stage(model_id, eolr)"),
]


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


s0b = io.open(P, 'rb').read()
s0 = s0b.decode('utf-8')
h0 = sha(P)
# ★★D6:照被測檔真正的換行把樣板轉一次(CRLF ⇔ LF)
NL = chr(13) + chr(10) if s0b.count(chr(13).encode() + chr(10).encode()) else chr(10)
PAIRS = [(g.replace(chr(10), NL), b.replace(chr(10), NL)) for g, b in PAIRS]
print('★換行 = %s' % ('CRLF' if NL != chr(10) else 'LF'))
print('★還原前 sha256 %s' % h0)
rc1, rows1 = s14_rows('17', [STEP], 'c640_good')
v1, a1 = verdict_of(rows1, STEP)
print('★修好的狀態:V-4 = %s(應「過」);RC=%d' % (v1, rc1))
print('   %s' % a1)

mech, bad_src = None, s0
try:
    for good, bad in PAIRS:
        bad_src = RF.replace_once(bad_src, good, bad)     # 機制層:錨點恰好一處、換了要變
except RF.RedInvalid as ex:
    mech = str(ex)
rc2, rows2 = -1, []
if mech is None:
    # ★★還原放 finally(C-640 那一輪的教訓),★不改紅向要證的事。
    io.open(P, 'wb').write(bad_src.encode('utf-8'))
    try:
        rc2, rows2 = s14_rows('17', [STEP], 'c640_bad')
    finally:
        io.open(P, 'wb').write(s0b)
v2, a2 = verdict_of(rows2, STEP)
print('★放回缺陷(關掉 C-640 那兩個判斷):V-4 = %s(★應非「過」);RC=%d' % (v2, rc2))
print('   %s' % a2)

h1 = sha(P)
print('★還原後 sha256 %s;★逐位元相同 = %s' % (h1, h1 == h0))
V = RF.judge('C-640 關掉唯讀只看鎖定版的兩個判斷', STEP, RF.observations(rows1), rows2, mech)
print(V.line())
print('紅向框架:' + RF.summary([V]))
ok = (v1 == '過' and V.counted and h1 == h0)
print('\n★★紅向 %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
