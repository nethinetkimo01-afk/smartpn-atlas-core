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

if SCEN == 'poisoned':
    # 先讓 database 以受檢檔的方式就位（api_oracle_part 會設 ATLAS_DB 後才 import），
    # 故改用 hook：在 api_oracle_part 內 import 完成之後才包裝。
    import shutil
    import tempfile
    work = os.path.join(tempfile.gettempdir(), 'sumstrict_%d.db' % os.getpid())
    shutil.copyfile(SRC, work)
    os.environ['ATLAS_DB'] = work
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, T.FB)
    import database as db

    _orig = db.get_ie_sum

    def poisoned_get_ie_sum(hid, eolr, *a, **kw):
        d = _orig(hid, eolr, *a, **kw)
        try:
            v = d['stitching']['operators']
            if v is not None:
                d['stitching']['operators'] = float(v) * 3.0 + 1.0   # ★真的灌錯一格
        except Exception:
            pass
        return d

    db.get_ie_sum = poisoned_get_ie_sum
    print('[SETUP] 已把 database.get_ie_sum 的 stitching.operators 灌錯（×3+1）')

T.R = []
T.api_oracle_part()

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
