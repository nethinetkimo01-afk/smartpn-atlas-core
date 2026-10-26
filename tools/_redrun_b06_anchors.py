# -*- coding: utf-8 -*-
"""唯讀:redrun_b06 每一處原句在它要改的那一份裡恰好 1 處(HEAD 工作樹 / 3_過程\\工具 原檔 / 量表讀到的字串)。用法:python tools\\_redrun_b06_anchors.py"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_b06 as T      # noqa: E402
import redrun_common as R   # noqa: E402


def head(rel):
    return R.rd(os.path.join(R.ROOT, rel)).replace('\r\n', '\n')


def tool(fn):
    return R.rd(os.path.join(T.SRC_TOOLS, fn)).replace('\r\n', '\n')


bad = 0
rows = [(T.DB, T.F16_VER), (T.ED, T.F16_MSG), (T.DB, T.F16_WRITE), (T.ED, (T.DER_ATTR, '')), (T.ED, T.TAB_SWAP),
        (T.APP, T.F26_SID), (T.ED, T.F26_MGR), ('review_queue.html', T.F33_FILTER), ('review_queue.html', T.F33_TZ),
        (T.DB, T.UNAP_ORIG), (T.DB, T.UNAP_KEY), (T.DB, T.UNAP_NOUNLOCK), ('ie_list.html', T.AS_DROP1), (T.DB, T.DEL_EVER),
        ('backup_admin.html', T.BK_CAN), (T.APP, T.BK_GATE), ('backup_admin.html', T.BK_LOCAL), ('backup_admin.html', T.BK_OFF),
        (T.DB, T.NOTNUM), (T.DB, T.NEG), (T.ED, T.BADCLS), (T.ED, T.NOLAY), (T.DB, T.NOSTORE), (T.DB, T.POST_NULL)]
for rel, (old, new) in rows:
    n = head(rel).count(old)
    ok = n == 1
    bad += not ok
    print('%s HEAD %-28s %d 處 %s' % ('✓' if ok else '✗', rel, n, old[:50].replace('\n', '⏎')))
for fn, old, new in (T.ZERO_NULL, T.TOL_EQ, T.TOL_WIDE, T.DISP_D, T.UNSEEN_S):
    n = tool(fn).count(old)
    bad += n != 1
    print('%s 工具 %-28s %d 處 %s' % ('✓' if n == 1 else '✗', fn, n, old[:50].replace('\n', '⏎')))
for nm, s, old in (('B13.ED', T.B13.ED, T.GPOS), ('B13.DB', T.B13.DB, "k = r[1] if r[1] else (r[2] or '')"), ('B13.MIG', R.rd(T.B13.MIG), "'id': 'M046'")):
    n = s.count(old)
    bad += n < 1
    print('%s %-8s %d 處 %s' % ('✓' if n >= 1 else '✗', nm, n, old))
sp = T.B13.SP
k = sp.find('### 36-11-2 ')
n = sp[k:k + 3000].count('合併群內各道的那一格 ★★**仍在母體裡**') if k >= 0 else 0
bad += n != 1
print('%s 36-11-2 那一句 %d 處' % ('✓' if n == 1 else '✗', n))
print('不合 %d 處' % bad)
sys.exit(1 if bad else 0)
