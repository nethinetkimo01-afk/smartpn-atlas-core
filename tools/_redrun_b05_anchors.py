# -*- coding: utf-8 -*-
"""唯讀:redrun_b05 每一處原句在它要改的那一份裡恰好 1 處(HEAD 工作樹 / git show dbffc22 / 3ff51ef);27-4 節在。用法:python tools\\_redrun_b05_anchors.py"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_b05 as T   # noqa: E402
import redrun_common as R   # noqa: E402

ROOT = R.ROOT


def head(rel):
    return R.rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


bad = 0
rows = [('HEAD', 'atlas_i18n.js', T.ZH_UNR), ('HEAD', 'atlas_i18n.js', T.EN_UNR), ('HEAD', 'atlas_i18n.js', T.VI_UNR),
        ('HEAD', 'flask_backend/ie_excel_source.py', T.SPECERR), ('HEAD', 'ie_model_edit.html', T.EXPR7),
        ('dbffc22', 'atlas_i18n.js', T.I18N_ADD), ('dbffc22', 'atlas_i18n.js', T.I18N_NOEN), ('dbffc22', 'review_queue.html', T.RQ_REL),
        ('dbffc22', 'review_queue.html', T.RQ_WARN), ('dbffc22', 'flask_backend/database.py', T.LOCK_NOTICE),
        ('HEAD', 'ie_list.html', T.CMT), ('3ff51ef', 'flask_backend/app.py', T.ROUTE),
        ('HEAD', T.DB, T.CM_COMMIT), ('HEAD', T.DB, T.CM_UNIQ), ('HEAD', T.DB, T.ART_NULL), ('HEAD', T.DB, T.ART_NOWRITE), ('HEAD', T.DB, T.ART_NOCHK),
        ('HEAD', 'ie_list.html', T.AS_LIST), ('HEAD', 'ie_list.html', T.AS_VALID), ('HEAD', 'ie_list.html', T.AS_MSG), ('HEAD', T.DB, T.AS_NOWRITE),
        ('HEAD', T.DB, T.UM_NOWRITE), ('HEAD', T.DB, T.UM_MIP)]
for where, rel, (old, new) in rows:
    s = head(rel) if where == 'HEAD' else T.B10.show(where, rel)
    n = s.count(old)
    ok = n == 1 and old != new
    bad += not ok
    print('%s %-8s %-36s %d 處 %s' % ('✓' if ok else '✗', where, rel, n, old[:50].replace('\n', '⏎')))
s = R.rd(R.SPEC)
sp = R.sec_span(s, r'^#+ 27-4 ')
n = s[sp[0]:sp[1]].count('沒有這一節的話') if sp else 0
print('%s 27-4 節在 %s、【沒有這一節的話】%d 處' % ('✓' if sp and n else '✗', bool(sp), n))
bad += not (sp and n)
print('不合 %d 處' % bad)
sys.exit(1 if bad else 0)
