# -*- coding: utf-8 -*-
r"""★J① 之二 · 掃 `atlas_i18n.js` 的【使用者可見字串】(★不是掃 JS 註解)。

★為什麼這一份可以算證據,而 C-676 那個 1207 不算:
  ★`atlas_i18n.js` 的 `zh:` / `en:` / `vi:` ★依定義就是【要顯示給使用者看的字】——
  ★對話框、提示、狀態列的字都從這裡取。★它不是註解,★也不是內部常數。
  ★★而真畫面掃(`j1_scan.py`)只掃得到【當下畫出來的節點】,★對話框要點開才有
  ⇒ ★這一份補的正是那個缺口。★★兩份都要 0。
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TERMS = ['★', '備註', '刻意', 'datalist', '模擬網頁版', '含水蜘蛛', '規格', '判準',
         '出處', '說明', '注意', '提示:', 'UNKNOWN', 'TODO', '待補', '已列',
         'C-', 'F-', 'BT-']
SRC = 'atlas_i18n.js'

s = io.open(SRC, encoding='utf-8', errors='replace').read()
# ★只取【值】:`zh: '…'` / `en: "…"` / `vi: '…'` —— ★key 與註解不取
pat = re.compile(r"""\b(zh|en|vi)\s*:\s*(['"])((?:\\.|(?!\2).)*)\2""", re.S)
hits, n = [], 0
for m in pat.finditer(s):
    n += 1
    val = m.group(3)
    t = [x for x in TERMS if x in val]
    if t:
        line = s.count('\n', 0, m.start()) + 1
        hits.append((line, m.group(1), t, val))
print('★可見字串共 %d 條;★命中 %d 條(★必須 0)' % (n, len(hits)))
for line, lang, t, val in hits:
    print('  L%-5d %s %-10s %s' % (line, lang, '/'.join(t), val[:110]))
sys.exit(0 if not hits else 1)
