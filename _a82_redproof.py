# -*- coding: utf-8 -*-
"""_a82_redproof.py — A8-2 舉證器：證明 `test_sum_c2b_strict.py:108` 的「紅向」半條恆真、沒在測東西。

**側算基準從哪來**：本檔不做側算，它是**對既有斷言的後設實驗**。受測標的＝
`test_sum_c2b_strict.api_oracle_part()` 內兩條斷言：
  ・(甲)「A 逐格 oracle：…多 header 全對」——真的呼叫比對器（獨立側算 vs API）。
  ・(乙)「A ★紅向：逐格比對器對『灌錯一格(+1)』判不符」——**受檢者**（原碼 108 行）。

**紅向怎麼做**：把 `database.get_ie_sum` 的回傳**真的灌錯**（stitching.operators ×3），
於是 (甲) 必須變紅（證明「灌錯」這件事真的發生了、比對器真的會抓）。
此時去看 (乙)：若 (乙) 仍綠，就證明它**根本沒碰到比對器**——它宣稱的「比對器抓得到灌錯」
在比對器實際被灌錯時**依然說沒事**。這就是「半條恆真」的實證，不是讀原碼推論的。

用法：python _a82_redproof.py <scenario>       scenario ∈ {baseline, poisoned}
      需要 SUMSTRICT_SRC 指向隔離庫複本（**絕不指本尊**）。
"""
import io
import os
import sys

# ★ 不在此包裝 sys.stdout：受檢檔 import 時自己會包一次；包兩層會把同一個 buffer 關掉
#   （實得：ValueError: I/O operation on closed file）。編碼改由 PYTHONIOENCODING=utf-8 設定。

ROOT = os.path.dirname(os.path.abspath(__file__))
SCEN = sys.argv[1] if len(sys.argv) > 1 else 'baseline'
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)


def _rf_driver():
    """紅向框架驅動(scenario = all):正向 baseline、紅向 poisoned(灌錯產品回傳)、紅向 mutant(放寬測試自己的偵測器)
    各跑一次子行程,用各情境印出的 RFROW(被測斷言 ok + get_ie_sum 實際回傳的 stitching.operators)判。"""
    import json
    import shutil
    import subprocess
    import tempfile

    def run(scen, module=None):
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        if module:
            env['A82_MODULE'] = module
        else:
            env.pop('A82_MODULE', None)
        p = subprocess.run([sys.executable, os.path.abspath(__file__), scen], cwd=ROOT, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
        out = p.stdout or ''
        rows = []
        for l in out.splitlines():
            if l.startswith('RFROW '):
                rows = [tuple(r) for r in json.loads(l[6:])]
        print('  [%s%s] rc=%d 被測列 %s' % (scen, ('/' + module) if module else '', p.returncode,
                                       [(r[0], r[1]) for r in rows]))
        return rows

    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    base = RF.observations(run('baseline'))
    V = []
    V.append(RF.judge('poisoned:灌錯 get_ie_sum stitching.operators(×3+1)', '甲(真比對器)', base, run('poisoned')))
    # 突變副本:由 _a82_mutant.py 造,跑完把副本改名移到 temp(不留在工作樹、不刪檔)
    gen = os.path.join(ROOT, '_a82_mutant_gen.py')
    pm = subprocess.run([sys.executable, os.path.join(ROOT, '_a82_mutant.py')], cwd=ROOT,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
    mech = None if (pm.returncode == 0 and os.path.isfile(gen)) else ('突變副本造不出來:%s' % (pm.stdout or '')[-300:])
    red = run('baseline', '_a82_mutant_gen') if mech is None else []
    if os.path.isfile(gen):
        shutil.move(gen, os.path.join(tempfile.gettempdir(), '_a82_mutant_gen_%d.py' % os.getpid()))
    V.append(RF.judge('mutant:偵測器 detect_mismatch 放寬成永不判不符', '乙(受檢的紅向)', base, red, mech))
    for v in V:
        print(v.line())
    print('紅向框架:' + RF.summary(V))
    sys.exit(0 if all(v.counted for v in V) else 1)


if SCEN == 'all':
    _rf_driver()

SRC = os.environ.get('SUMSTRICT_SRC')
if not SRC or not os.path.isfile(SRC):
    print('[FAIL-LOUD] 缺隔離庫複本：環境變數 SUMSTRICT_SRC = %r' % (SRC,))
    print('            指名缺什麼：一個可讀的 .db 隔離複本路徑（絕不可指 recon 本尊）。')
    sys.exit(2)

sys.path.insert(0, ROOT)
import importlib                          # noqa: E402
MOD = os.environ.get('A82_MODULE', 'test_sum_c2b_strict')
T = importlib.import_module(MOD)          # 受檢標的（預設原檔；突變實證時指到突變副本）
print('[SETUP] 受檢模組 =', MOD)

T.SRC = SRC                              # 只換來源庫（本機無 me129_sandbox.db），斷言邏輯零觸碰

# 紅向框架行為層:兩種情境都先讓 database 就位,並在 get_ie_sum 外包一層「記錄實際回傳」,
# 觀測值 = 產品 get_ie_sum 實際交給比對器的 stitching.operators(不是本檔算的常數)。
import shutil                             # noqa: E402
import tempfile                           # noqa: E402
work = os.path.join(tempfile.gettempdir(), 'sumstrict_%d.db' % os.getpid())
shutil.copyfile(SRC, work)
os.environ['ATLAS_DB'] = work
os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, T.FB)
import database as db                     # noqa: E402
_orig = db.get_ie_sum
_SEEN = []

if SCEN == 'poisoned':
    def poisoned_get_ie_sum(hid, eolr, *a, **kw):
        d = _orig(hid, eolr, *a, **kw)
        try:
            v = d['stitching']['operators']
            if v is not None:
                d['stitching']['operators'] = float(v) * 3.0 + 1.0   # ★真的灌錯一格
        except Exception:
            pass
        return d
    _inner = poisoned_get_ie_sum
    print('[SETUP] 已把 database.get_ie_sum 的 stitching.operators 灌錯（×3+1）')
else:
    _inner = _orig


def _recorded(hid, eolr, *a, **kw):
    d = _inner(hid, eolr, *a, **kw)
    try:
        _SEEN.append((hid, d.get('stitching', {}).get('operators')))
    except Exception:
        _SEEN.append((hid, None))
    return d


db.get_ie_sum = _recorded
if db.get_ie_sum is _orig:                # 機制層:屬性換掉後必須不是原物件
    raise RF.RedInvalid('get_ie_sum 沒換成功')

T.R = []
# ★E2 修理(2026-10-17):乙 是【測試自己的偵測器】的後設紅向 —— mutant 放寬的是 detect_mismatch,不是產品,
#   所以乙 的觀測值若用 get_ie_sum 的回傳(產品值),結構上一定與正向相同(框架判「觀測值不變」)。
#   被測行為 = 偵測器對「真資料 / 灌錯一格」的實際判決 ⇒ 擷取 api_oracle_part() 印出的那一行實得
#   (「真資料不符=… 注入後不符=… 其中命中 …」,由 detect_mismatch 的回傳算出),當作 乙 的觀測值。原樣轉印,不吞輸出。
import contextlib                         # noqa: E402
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    T.api_oracle_part()
_oracle_out = _buf.getvalue()
sys.stdout.write(_oracle_out)
_DET = None
for _ln in _oracle_out.splitlines():
    if ('A ★紅向：**同一支**' in _ln or 'A ★紅向：逐格比對器' in _ln) and '— ' in _ln:
        _DET = _ln.split('— ', 1)[1].strip()

print('')
print('=' * 74)
print('情境 = %s' % SCEN)
print('=' * 74)
res = {}
for name, okv in T.R:
    tag = None
    if name.startswith('A 逐格 oracle'):
        tag = '甲(真比對器)'
    elif name.startswith('A ★紅向：逐格比對器') or name.startswith('A ★紅向：**同一支**'):
        tag = '乙(受檢的紅向)'          # 修前是「逐格比對器…」、修後是「**同一支**…」，兩版都認
    elif name.startswith('A ★前提'):
        tag = '丙(前提：非空比對)'
    if tag:
        res[tag] = okv
    print('  %s  %s' % ('[OK] ' if okv else '[RED]', name))

print('')
for tag in ('甲(真比對器)', '丙(前提：非空比對)', '乙(受檢的紅向)'):
    if tag in res:
        print('  %-16s = %s' % (tag, '綠' if res[tag] else '紅'))
    else:
        print('  %-16s = （本版無此條）' % tag)
print('  判讀：poisoned「甲=紅、乙=綠」＝乙沒在測東西；'
      '突變副本「甲=綠(假綠)、乙=紅」＝乙咬得到偵測器被放寬。')

import json as _json                      # noqa: E402
_obs = sorted(set((str(h), v) for h, v in _SEEN))
print('RFROW ' + _json.dumps([[tag, bool(res[tag]), (_DET if tag == '乙(受檢的紅向)' else _obs)] for tag in res],
                             ensure_ascii=False))
