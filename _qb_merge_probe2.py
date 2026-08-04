# -*- coding: utf-8 -*-
r"""Q-B 實查（續）：合併後的加總口徑，以及**編製表取的是合併後還是合併前**。只查不改。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')


def head(t):
    print('\n' + '=' * 92); print(t); print('=' * 92)


def grep(path, pat, limit=25, width=150, label=None):
    if not os.path.exists(path):
        print('   %s 不存在' % path); return
    rx = re.compile(pat)
    L = io.open(path, encoding='utf-8', errors='replace').read().split('\n')
    n = 0
    for i, l in enumerate(L, 1):
        if rx.search(l):
            print('%-26s %5d: %s' % (label or os.path.basename(path), i, l.strip()[:width]))
            n += 1
            if n >= limit:
                print('   …（截斷）'); break
    if not n:
        print('   %s：0 命中' % (label or os.path.basename(path)))


head('Q3-a 前端：合併群組怎麼加總（ie_cell_detail.html 的區塊小計）')
grep(os.path.join(ROOT, 'ie_cell_detail.html'),
     r'只計一次|groupSeen|gi\.headcount|function sumBlock|加總一個區塊|theory', limit=22)

head('Q3-b 合併格怎麼渲染（rowspan / 理論人數那一欄有沒有被動到）')
grep(os.path.join(ROOT, 'ie_cell_detail.html'),
     r'rowspan|theory_operators|理論', limit=22)

head('Q4-a 編製表主路徑：bianche 相關檔裡有沒有讀 ie_process_group / headcount')
for f in ('flask_backend/generate_bianche.py', 'flask_backend/build_result_table.py',
          'flask_backend/database.py'):
    grep(os.path.join(ROOT, f.replace('/', os.sep)),
         r'ie_process_group|ie_group_headcount|group_map|gr\[.headcount.\]', limit=14,
         label=os.path.basename(f))

head('Q4-b 編製表 zone_theory()（F-050 那一支）取哪些欄')
p = os.path.join(FB, 'database.py')
L = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
for i, l in enumerate(L, 1):
    if 'def zone_theory' in l:
        print('   ── database.py:%d ──' % i)
        for j in range(i - 1, min(i + 26, len(L))):
            print('%5d: %s' % (j + 1, L[j][:150]))

head('Q5 合併狀態的 schema 定義（CREATE TABLE 原文）')
grep(os.path.join(FB, 'migrate.py'),
     r'ie_process_group|ie_group_headcount|CREATE TABLE', limit=25)
grep(p, r'CREATE TABLE IF NOT EXISTS ie_process_group|CREATE TABLE IF NOT EXISTS ie_group_headcount',
     limit=6)

head('Q6 新 Model 層（model_ie_process）有沒有任何合併概念')
for f, pat in ((os.path.join(ROOT, 'ie_model_edit.html'), r'合併|merge|rowspan|group'),
               (p, r'model_ie_process.*group|group.*model_ie_process')):
    grep(f, pat, limit=14)
