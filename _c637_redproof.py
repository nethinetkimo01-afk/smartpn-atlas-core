# -*- coding: utf-8 -*-
"""★C-637 紅向(D3):把「只列真的存在的版本」弄回「寫死兩列」→ ★必翻紅 → 還原 → sha256 逐位元相同。"""
import hashlib, io, os, re, subprocess, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
P = r'flask_backend\database.py'
GOOD = "        for e in (_es or [None]):"
BAD  = "        for e in (eolrs if True else _es):"   # ★缺陷:回到寫死 60/120 兩列
TARGET = ['GD-M1 列數', 'GD-M1 那一列的 EOLR', 'GD-M2 列數', 'GD-M2 那一列的 EOLR']


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


# ★E2 修理(2026-10-17):原本吃「上一輪真畫面留在 %TEMP%\\sim7_5140.db 的隔離庫」—— 那個檔不在就整支起不來(未跑),
#   而且 %TEMP% 與別隊共用、5140 是常駐站。改成本支自己用沙箱真跑 s14 第 9 幕(C-637 那一幕)造出隔離庫
#   (tools/_sim7_sandbox.py:證據/截圖/庫全在暫存沙箱,不寫資料中心),再把它當 _c637_verify 的來源(它本來就收 argv[1])。
#   verify 的工作檔也跟著導進沙箱(子行程 TMP/TEMP)。
import _sim7_sandbox as SB                # noqa: E402
SB_TAG = 'c637_src'
_rc9, _rows9, SRC_DB, _tail9 = SB.run_s14('9', SB_TAG, os.environ.get('SIM7_PORT', '5153'))
print('★沙箱第 9 幕 rc=%s;隔離庫 %s 存在=%s' % (_rc9, SRC_DB, os.path.exists(SRC_DB)))
if not os.path.exists(SRC_DB):
    print(_tail9[-800:])
SB_TMP = os.path.dirname(SRC_DB)


def run():
    """回 (rc, 被測判準列);觀測值 = _c637_verify 印出的 list_ie_models() 實得(實得 … 應為 …)。"""
    r = subprocess.run([sys.executable, '_c637_verify.py', SRC_DB], capture_output=True,
                       encoding='utf-8', errors='replace',
                       env=dict(os.environ, PYTHONIOENCODING='utf-8', TMP=SB_TMP, TEMP=SB_TMP))
    rows = []
    for ln in (r.stdout or '').splitlines():
        m = re.match(r'(★過  |★★不過) (.*?)\s+實得 (.*?)  應為', ln)
        if m:
            for t in TARGET:
                if m.group(2).strip().startswith(t):
                    rows.append((t, m.group(1).startswith('★過'), m.group(3)))
    if r.returncode != 0 and not rows:
        print('   (verify 沒跑出判準;stderr 末段)%s' % (r.stderr or '')[-300:])
    return r.returncode, rows


s0 = io.open(P, encoding='utf-8').read()
h0 = sha(P)
print('★還原前 sha256 %s' % h0)
rc_good, rows_good = run()
print('★修好的狀態 RC=%d(應為 0)' % rc_good)

mech, rows_bad, rc_bad = None, [], -1
try:
    broken = RF.replace_once(s0, GOOD, BAD)          # 機制層:錨點恰好一處、換了要變
except RF.RedInvalid as ex:
    mech, broken = str(ex), None
if broken is not None:
    raw0 = io.open(P, 'rb').read()
    io.open(P, 'w', encoding='utf-8').write(broken)
    try:
        rc_bad, rows_bad = run()
    finally:
        io.open(P, 'wb').write(raw0)
print('★放回缺陷 RC=%d(★應非 0 ＝ 翻紅)' % rc_bad)

h1 = sha(P)
print('★還原後 sha256 %s;逐位元相同 = %s' % (h1, h1 == h0))
rc_back, _ = run()
print('★還原後 RC=%d(應為 0)' % rc_back)
V = RF.judge('C-637 寫死 60/120 兩列', TARGET, RF.observations(rows_good), rows_bad, mech)
print(V.line())
print('紅向框架:' + RF.summary([V]))
SB.cleanup(SB_TAG)
ok = (rc_good == 0 and V.counted and h1 == h0 and rc_back == 0)
print('\n★★紅向 %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
