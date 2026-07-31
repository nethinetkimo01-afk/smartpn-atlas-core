# -*- coding: utf-8 -*-
"""_a82_mutant.py — A8-2 突變注入器：造一份「偵測器被放寬成永不判不符」的 test_sum_c2b_strict 副本。

**為什麼要這一支**：修完之後必須證明「修出來的斷言真的會紅」，不是調成永遠綠燈（CLAUDE.md 坑#3）。
作法＝**單點突變**：把 `detect_mismatch` 判不符的兩個 `bad.append(...)` 值比較分支關掉，
其餘一字不動。若修對了，這時：
  ・甲（逐格 oracle）會**假綠**（偵測器不再判不符，本來就是這個突變的用意）
  ・乙（新紅向）必須**變紅**——因為它要求「注入後必須抓到且指名該格」。
乙 變紅 ＝ 它咬得到「有人把偵測器放寬」這件事。修前那條 `abs(x-x)` 在同一突變下**不會紅**。

★ 突變只寫在本副本，**原檔一個位元都不動**（跑完會印原檔 sha 供對照）。
用法：python _a82_mutant.py            → 產生 _a82_mutant_gen.py 並印 diff
"""
import hashlib
import io
import os
import sys

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'test_sum_c2b_strict.py')
OUT = os.path.join(ROOT, '_a82_mutant_gen.py')

raw = open(SRC, 'rb').read()
print('原檔 sha256（突變前）=', hashlib.sha256(raw).hexdigest()[:16])

text = raw.decode('utf-8')
# 原檔行尾是 CRLF；比對片段寫成 LF，故先正規化再突變（突變副本用 LF，拋棄式，不影響原檔）
if '\r\n' in text:
    text = text.replace('\r\n', '\n')
    print('（原檔行尾 = CRLF，突變副本正規化為 LF）')

# 單點突變：把「值比較超出容差 → 判不符」關掉（null 政策那半保持原樣，突變越小越可信）
MUT = [
    ("                if api is not None and abs(api - ora) > tol:\n"
     "                    bad.append((h, k, api, ora))\n",
     "                if False:   # ★MUT-A8-2：偵測器被放寬成永不判不符\n"
     "                    bad.append((h, k, api, ora))\n"),
    ("                if api is None or abs(api - ora) > tol:\n"
     "                    bad.append((h, k, api, ora))\n",
     "                if False:   # ★MUT-A8-2：偵測器被放寬成永不判不符\n"
     "                    bad.append((h, k, api, ora))\n"),
]
n = 0
for old, new in MUT:
    if old not in text:
        print('[FAIL-LOUD] 找不到要突變的原文，指名缺的片段：\n%s' % old)
        sys.exit(2)
    text = text.replace(old, new, 1)
    n += 1

open(OUT, 'w', encoding='utf-8', newline='').write(text)
print('突變處數 =', n, '（只關掉值比較，其餘一字未動）')
print('突變副本 =', OUT)
print('原檔 sha256（突變後，應與突變前相同）=', hashlib.sha256(open(SRC, 'rb').read()).hexdigest()[:16])
