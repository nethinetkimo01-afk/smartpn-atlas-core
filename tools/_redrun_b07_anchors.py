# -*- coding: utf-8 -*-
"""唯讀:redrun_b07 每一處原句在它要改的那一份裡恰好 1 處(HEAD 工作樹 / 3_過程\\工具 原檔 / 量表讀到的字串 / 那一刻落檔)。用法:python tools\\_redrun_b07_anchors.py"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_b07 as T      # noqa: E402
import redrun_common as R   # noqa: E402

bad = 0


def chk(label, s, old, want=1):
    global bad
    n = s.count(old)
    if n != want and '\n' in old:
        n2 = s.count(old.replace('\n', '\r\n'))
        n = n2 if n2 == want else n
    ok = n == want
    bad += not ok
    print('%s %-34s %d 處(要 %d) %s' % ('✓' if ok else '✗', label, n, want, old[:50].replace('\n', '⏎')))


def head(rel):
    return R.rd(os.path.join(R.ROOT, rel))


def tool(fn):
    return R.rd(os.path.join(T.SRC_TOOLS, fn))


for nm, rel, pair in (('MEOLR', T.DB, T.MEOLR), ('INS_BREAK', T.APP, T.INS_BREAK), ('G_OPEN/SIL/ALL/BATCH', T.DB, T.G_OPEN),
                      ('G_MSG', T.DB, T.G_MSG), ('G_STF', T.DB, T.G_STF), ('ADD_SUB / CACHEG0', T.DB, T.ADD_SUB),
                      ('CONV95', T.DB, T.CONV95), ('NOGRP', T.DB, T.NOGRP), ('IGN / CACHEG', T.DB, T.IGN)):
    chk('HEAD %s' % nm, head(rel), pair[0])
for nm, (fn, old, new) in (('NOSTOP', T.NOSTOP), ('MUDI1', T.MUDI1), ('SPECB', T.SPECB), ('NOREJ', T.NOREJ), ('RA_CONST', T.RA_CONST),
                           ('NROWS', T.NROWS), ('BOK', T.BOK), ('GLOBW', T.GLOBW), ('RND', T.RND), ('SEEDG / NOABS', T.SEEDG)):
    chk('工具 %s %s' % (nm, fn), tool(fn), old)
for f in T.PROBE_TOOLS + T.I200_TOOLS + ('_c913_duizhao.py',):
    ok = os.path.isfile(os.path.join(T.SRC_TOOLS, f))
    bad += not ok
    print('%s 工具在 %s' % ('✓' if ok else '✗', f))
chk('B14.DB ROW_EOLR_DEFAULT = 190.0', T.B14.DB, 'ROW_EOLR_DEFAULT = 190.0')
chk('B14.DB STF_EOLR', T.B14.DB, T.G_STF[0])
chk('B13.DB MEOLR', T.B13.DB, T.MEOLR[0])
sp = T.B14.SP
i3 = sp.find('\n## 3-4 ')
j3 = sp.find('\n## ', i3 + 5) if i3 >= 0 else -1
blk = sp[i3:j3] if i3 >= 0 and j3 > 0 else ''
ok = blk.count(T.Q1) >= 1
bad += not ok
print('%s 10_SPEC 3-4 節內 Q1 %d 處' % ('✓' if ok else '✗', blk.count(T.Q1)))
chk('07_GAP G-291 標題', R.rd(os.path.join(R.DC, '3_過程', '07_GAP.md')), '## `G-291`')
n16 = R.rd(os.path.join(R.DC, '1_規格', '02_確認結果.md')).count('BT-16')
bad += n16 < 1
print('%s 02_確認結果 BT-16 %d 處' % ('✓' if n16 >= 1 else '✗', n16))
L = T.B14.L1014
for nm, cond in (('量不到 A2@14', any(x.get('條') == 'A2@14' for x in L.get('量不到', []))),
                 ('判準 B2@14', any(x.get('條') == 'B2@14' for x in L.get('判準', []))),
                 ('判準 F2@14', any(x.get('條') == 'F2@14' for x in L.get('判準', []))),
                 ('判準 F2@41 開場逐格', any(x.get('條') == 'F2@41' and isinstance((x.get('實得') or {}).get('開場逐格'), list) for x in L.get('判準', [])))):
    bad += not cond
    print('%s L1014 %s' % ('✓' if cond else '✗', nm))
ok = os.path.isfile(os.path.join(T.B14.HIS, 'C1185_紅向_那把新尺_20260926.json'))
bad += not ok
print('%s 歸檔 C1185_紅向_那把新尺_20260926.json' % ('✓' if ok else '✗'))
L2 = T.B13.JA('C1014_群層合計_實得.json')
ok = '@14' in (L2.get('實得') or {})
bad += not ok
print('%s C1014 實得 @14' % ('✓' if ok else '✗'))
print('不合 %d 處' % bad)
sys.exit(1 if bad else 0)
