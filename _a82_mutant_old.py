# -*- coding: utf-8 -*-
"""_a82_mutant_old.py — A8-2 對照組：把**修前**版本（git HEAD）施以**同語意**的突變。

突變語意（兩版一致）＝「**比對器永不判不符**」：
  ・修前版：`mism` 換成聾子 list（append 被吃掉）→ 逐格比對再也報不出不符。**單點**。
  ・修後版：`detect_mismatch` 內兩個值比較關掉（見 `_a82_mutant.py`）。

對照要證的事：同一種「有人把比對器放寬」的破壞下——
  ・修前的 `abs(api_v - api_v)` 那條紅向 **不會紅**（它根本沒碰比對器）
  ・修後的新紅向 **會紅**
兩格湊起來才叫「修的是真問題，而且修出來的斷言有牙」。

用法：python _a82_mutant_old.py   → 從 git HEAD 取修前原檔，產生 _a82_mutant_old_gen.py
"""
import io
import os
import subprocess
import sys

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, '_a82_mutant_old_gen.py')

# ★ cp950 坑：subprocess 一律指定 encoding='utf-8'，不可用 text=True 的系統預設
p = subprocess.run(['git', 'show', 'HEAD:test_sum_c2b_strict.py'], cwd=ROOT,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                   encoding='utf-8', errors='replace')
if p.returncode != 0 or not p.stdout.strip():
    print('[FAIL-LOUD] 取不到修前原檔（git show HEAD:test_sum_c2b_strict.py）：rc=%s err=%s'
          % (p.returncode, p.stderr[:200]))
    sys.exit(2)
text = p.stdout.replace('\r\n', '\n')

OLD = "    mism = []; cells = 0\n"
NEW = ("    class _DeafList(list):\n"
       "        def append(self, x): pass       # ★MUT-A8-2：比對器被放寬成永不判不符\n"
       "    mism = _DeafList(); cells = 0\n")
if OLD not in text:
    print('[FAIL-LOUD] 修前原檔找不到突變點，指名缺的片段：%r' % OLD)
    sys.exit(2)
text = text.replace(OLD, NEW, 1)

# 修前版把 SRC 寫死在 me129_sandbox.db；本機無該資產，harness 會覆寫 T.SRC，此處不動原邏輯。
open(OUT, 'w', encoding='utf-8', newline='').write(text)
print('修前原檔取自 git HEAD；突變點 1 處（mism → 聾子 list）')
print('突變副本 =', OUT)
