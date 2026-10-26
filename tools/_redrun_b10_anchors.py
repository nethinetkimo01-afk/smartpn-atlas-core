# -*- coding: utf-8 -*-
"""第 10 批每一刀的錨點在 HEAD(git archive 那一份,含 CRLF)裡恰好出現 1 次嗎;不合的列出來(不造任何破壞)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_b10 as T  # noqa: E402

ROOT = os.path.dirname(HERE)


def head_text(rel):
    r = subprocess.run(['git', 'show', 'HEAD:' + rel], cwd=ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace')


FILES = {T.DB, T.XS, T.SVS, T.ED, T.LS, T.I18N}
cuts = {k: v for k, v in vars(T).items() if isinstance(v, tuple) and len(v) == 3 and v[0] in FILES}
for s in T.SEGS4:
    for f in (T.m_act, T.m_ie, T.m_th):
        cuts['%s(%s)' % (f.__name__, s)] = f(s)
for seg, tag, mt, nm, how in T.COL4:
    cuts['COL4 %s' % tag] = mt
for tag, pre, how in T.DEL3:
    cuts['DEL3 %s' % tag] = T.m_del(pre)
for nm, rule in (('WRAP_A', T.WRAP_A), ('NOWRAP_B', T.NOWRAP_B), ('FONT_C', T.FONT_C)):
    cuts['lcss %s' % nm] = (T.LS, T.KF, T.KF + rule)
bad = 0
for k, (rel, old, new) in sorted(cuts.items()):
    s = head_text(rel)
    n = s.count(old)
    if n != 1 and '\n' in old:
        n2 = s.replace('\r\n', '\n').count(old)
        n = n2 if n2 == 1 else n
    print('%-28s %-34s %d' % (k, rel, n))
    bad += n != 1
print('不合 %d' % bad)
sys.exit(1 if bad else 0)
