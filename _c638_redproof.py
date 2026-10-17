# -*- coding: utf-8 -*-
"""★C-638 紅向(D3):把 `.zt thead th` 的 sticky 拿掉 → ★1-6 必翻紅 → 還原 → sha256 逐位元相同。

★★為什麼要跑這一條:★1-6 這一輪是【第一次量到】,★而一個從來不會紅的判準,
  ★綠了也不代表它在量東西(SKILL 八節 D3)。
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


P = 'ie_model_edit.html'
GOOD = '.zt thead th{position:sticky;top:0;z-index:5}'
# ★★缺陷要挑對:★只把 position 改 static ★不夠 —— ★第一個 `th` 同時吃到
#   `.zt th.frz{position:sticky}`(凍結欄那一條)⇒ ★它還是黏著,★判準不會紅
#   (★實得:第一版紅向【沒紅】,★那是【缺陷沒放進去】,不是判準壞)。
#   ⇒ ★連 `top` 一起拿掉:★`top:auto` = ★不做垂直吸附。
BAD = '.zt thead th{position:static;top:auto;z-index:5}'
STEP = '1-6'


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


# ★★一律用【二進位】讀寫:★文字模式在 Windows 會把換行從 LF 換成 CRLF ⇒
#   ★還原後 sha256 一定對不上(★實得:第一版還原後整份 2627 行都變了)。
s0b = io.open(P, 'rb').read()
s0 = s0b.decode('utf-8')
h0 = sha(P)
print('★還原前 sha256 %s' % h0)
rc1, rows1 = s14_rows('16', [STEP], 'c638_good')
v1, a1 = verdict_of(rows1, STEP)
print('★修好的狀態:1-6 = %s(應「過」);RC=%d' % (v1, rc1))
print('   實得:%s' % a1)

mech, rows2, rc2 = None, [], -1
try:
    bad_src = RF.replace_once(s0, GOOD, BAD)      # 機制層:錨點恰好一處、換了要變
except RF.RedInvalid as ex:
    mech, bad_src = str(ex), None
if bad_src is not None:
    io.open(P, 'wb').write(bad_src.encode('utf-8'))
    try:
        rc2, rows2 = s14_rows('16', [STEP], 'c638_bad')
    finally:
        io.open(P, 'wb').write(s0b)
v2, a2 = verdict_of(rows2, STEP)
print('★放回缺陷(sticky → static):1-6 = %s(★應非「過」);RC=%d' % (v2, rc2))
print('   實得:%s' % a2)

h1 = sha(P)
print('★還原後 sha256 %s;★逐位元相同 = %s' % (h1, h1 == h0))
V = RF.judge('C-638 表頭 sticky → static', STEP, RF.observations(rows1), rows2, mech)
print(V.line())
print('紅向框架:' + RF.summary([V]))
ok = (v1 == '過' and V.counted and h1 == h0)
print('\n★★紅向 %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
