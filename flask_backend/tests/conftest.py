# -*- coding: utf-8 -*-
"""C-707 · 讓 pytest 從【任何目錄】跑這一套都跑得動。

★為什麼需要這一支(★C-706 實得,★不是猜):
  · `flask_backend/tests/` 有 `__init__.py` ⇒ 它是 package
    ⇒ pytest 只把 **rootdir** 放進 sys.path,★不放這個目錄。
  · 而這一套裡有 6 支寫【裸 import】:`import _atlas_dlg_helper`
    (test_c007c_newbie_3min / test_c2c_new_model_first_art / test_edit_entry_model_only /
     test_ie_actual_operators_chain / test_ie_input_mother_flow / test_r11_lock_flow)
    而 `_atlas_dlg_helper.py` ★就在本目錄底下。
  ⇒ ★★從 repo 根跑 `python -m pytest flask_backend/tests` 時,
     那 6 支一律 `ModuleNotFoundError: No module named '_atlas_dlg_helper'`
     ⇒ `Interrupted: 6 errors during collection` ⇒ ★★一個測試都沒跑(run = 0)。
  ⇒ ★而從本目錄裡面跑就好,是因為 `python -m pytest` 會把 **cwd** 塞進 sys.path
     —— ★★∴ 【從哪個目錄下指令】決定整套測試跑不跑得動,這不該是真的。

★這一支做的事就一件:把【本目錄】放進 sys.path,讓裸 import 找得到隔壁的 helper。
★★不改那 6 支的 import 寫法 —— 它們單獨跑(`python <檔名>.py`)時本來就是對的,
  改成相對 import 反而會讓單獨跑的那條路壞掉。

★基準指令與三個數字的定義見資訊中心 `DC\1_規格\08_環境與已知限制.md` 第 7 節。
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# 2026-10-10 作廢測試(整檔)不進預設收集;斷言層級的作廢見 VOIDED_20261010.md
collect_ignore = ['test_f047_post_ops_in_zone.py', 'test_c007c_role_journeys.py']
