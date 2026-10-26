# -*- coding: utf-8 -*-
"""第 9 批錨點檢查:redrun_b09.py 每一處要改的原句,在 HEAD(git show)/ 更新包 first_boot.py / 10_SPEC 裡恰好 1 處。
不合的列出來、exit 1。用法:python tools\\_redrun_b09_anchors.py
"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_b09 as T   # noqa: E402
import redrun_common as R   # noqa: E402


def head_txt(rel):
    r = subprocess.run(['git', 'show', 'HEAD:' + rel], cwd=R.ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace')


def cnt(s, old):
    n = s.count(old)
    if n == 0 and '\n' in old:
        n = s.count(old.replace('\n', '\r\n'))
    return n


bad = 0
EDITS = {k: getattr(T, k) for k in ('WHO_BACK', 'LIST_WHO_EMPTY', 'NO_R95A', 'LOCKBTN', 'LOCKBTN_HID', 'NOLOCKVIEW', 'NOUNLOCK', 'TABBZ',
                                    'SHELLTXT', 'IFRAME0', 'DROP1', 'NOTA1', 'MINEMSG', 'VIEW1', 'EDVIEWMSG', 'UNASSIGN_EDIT', 'BE_ALLOW',
                                    'SLICE20', 'NOMSEG', 'RENAME_OK', 'INACT_IN', 'DEL_OK', 'ADMINBTN')}
EDITS['CSS'] = (T.ED, '#grid input[data-i18n-fb="1"]{border-style:dashed !important}\n</style>', '')
for k, (rel, old, new) in EDITS.items():
    n = cnt(head_txt(rel), old)
    ok = n == 1
    bad += not ok
    print('%s %-14s %s:%d 處 「%s」' % ('✓' if ok else '✗', k, rel, n, old.strip()[:50]))
fb = R.rd(os.path.join(T.PACKS, 'first_boot.py'))
for k in ('NOBK', 'BANG'):
    n = cnt(fb, getattr(T, k)[0])
    bad += n != 1
    print('%s %-14s 更新包 first_boot.py:%d 處' % ('✓' if n == 1 else '✗', k, n))
db = head_txt(T.DB)
n = db.count('def machine_types_grouped():')
bad += n != 1
print('%s MTG_CACHE      database.py def machine_types_grouped(): %d 處' % ('✓' if n == 1 else '✗', n))
sp = T.B17.SP
for head, nxt, s in (('### 51-2a ', '### 51-2b ', '不搬、不複製'),):
    i = sp.index(head)
    blk = sp[i:sp.index(nxt, i + len(head))]
    n = blk.count(s)
    bad += n != 1
    print('%s 51-2a 引文「%s」%d 處' % ('✓' if n == 1 else '✗', s, n))
for head, nxt, st in (('### 51-2a ', '### 51-2b ', '> - 「已有鎖定版」提示'), ('### 51-2 ', '### 51-2a ', '> 唯一值 = IE 總表的一行'), ('### 51-2b ', '### 51-3 ', '### 51-2c ')):
    i = sp.index(head)
    blk = sp[i:sp.index(nxt, i + len(head))]
    n = sum(1 for ln in blk.split('\n') if ln.startswith(st))
    bad += n != 1
    print('%s %s 節以「%s」開頭的行 %d 行' % ('✓' if n == 1 else '✗', head.strip(), st, n))
print('不合 %d' % bad)
sys.exit(1 if bad else 0)
