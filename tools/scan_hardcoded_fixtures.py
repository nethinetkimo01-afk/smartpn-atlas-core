# -*- coding: utf-8 -*-
"""scan_hardcoded_fixtures.py —— 全面掃:哪些測試寫死 Model id / 鞋型測試名 / 組數,而且測的是 5140 庫(或其複本)的資料。
工單 20261012_上線前修正與129安裝 第四項(同「分區不得寫死」形狀)。只讀、不改任何檔。
判準:檔案讀 5140 庫/複本(station.db / 5140 / rehearsal / SRC_DB)且含下列任一寫死樣式 ⇒ 列入『依賴 5140 資料』。
  樣式:model_id=<數字>、model_id=<數字>&、view(<數字>)、mid == <數字>、--models 預設數字清單、GD-<名>(舊測試鞋型)、「N 組」。
輸出:逐檔逐行命中。  python tools/scan_hardcoded_fixtures.py [輸出.md]"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PAT = [('model_id=數字', re.compile(r'model_id=\d+')), ('mid==數字', re.compile(r'\bm(?:od)?id\s*==\s*\d+')), ('view(數字)', re.compile(r'\bview\(\d+\)')),
       ('--models 預設', re.compile(r"'--models',\s*default='[\d,]+'")), ('GD-測試鞋型', re.compile(r'GD-[A-Z0-9]+(?:-[A-Z0-9]+)*')),
       ('寫死 N 組', re.compile(r'(?:原本|剛好|共)\s*\d+\s*組'))]
USES5140 = re.compile(r"station\.db|127\.0\.0\.1:5140|rehearsal|SRC_DB|Rehearsal\(")
out = []
files = []
for d in ('tools', '.'):
    for fn in sorted(os.listdir(os.path.join(ROOT, d))):
        if (fn.startswith('test_') or fn.startswith('verify_') or fn.endswith('_check.py') or fn.startswith('check_')) and fn.endswith('.py') and fn not in ('scan_hardcoded_fixtures.py',):
            files.append(os.path.join(d, fn))
dep = 0
for rel in files:
    txt = open(os.path.join(ROOT, rel), encoding='utf-8', errors='replace').read()
    hits = []
    for i, ln in enumerate(txt.splitlines(), 1):
        if ln.strip().startswith('#'):
            continue
        for nm, rx in PAT:
            if rx.search(ln):
                hits.append((i, nm, ln.strip()[:110]))
    if not hits:
        continue
    reads = bool(USES5140.search(txt))
    if reads:
        dep += 1
    out.append((rel, reads, hits))
L = ['# 測試寫死資料掃描(讀 5140 庫/複本 + 寫死 Model id/測試鞋型/組數)', '', '掃 %d 支測試/驗收腳本;有寫死樣式 %d 支;其中讀 5140 庫或其複本 **%d 支**(清空重匯後這些最可能因資料換了而誤紅)。' % (len(files), len(out), dep), '']
for rel, reads, hits in sorted(out, key=lambda x: (not x[1], x[0])):
    L.append('## %s %s' % (rel.replace(chr(92), '/'), '【讀 5140 庫/複本】' if reads else '(自建臨時庫,id 由自己建)'))
    for i, nm, ln in hits[:12]:
        L.append('- L%d [%s] `%s`' % (i, nm, ln.replace('`', "'")))
    if len(hits) > 12:
        L.append('- …另 %d 處' % (len(hits) - 12))
    L.append('')
txt = '\n'.join(L) + '\n'
if len(sys.argv) > 1:
    open(sys.argv[1], 'w', encoding='utf-8').write(txt)
print(txt[:3000])
