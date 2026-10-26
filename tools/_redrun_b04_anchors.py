# -*- coding: utf-8 -*-
"""唯讀:redrun_b04.py 每個替換原句在它要下病的那一份檔裡出現幾次(要恰好 1;SPEC 節內另計)。用法:python tools\\_redrun_b04_anchors.py"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import redrun_b04 as T   # noqa: E402
import redrun_common as R   # noqa: E402


def head(rel):
    return io.open(os.path.join(ROOT, rel), encoding='utf-8', newline='').read()


def at(sha, rel):
    return subprocess.run(['git', 'show', '%s:%s' % (sha, rel)], cwd=ROOT, capture_output=True).stdout.decode('utf-8')


bad = 0
for nm, txt, old in (
        ('DBL_ED', head('ie_list.html'), T.DBL_ED[0]), ('MROW', head('ie_list.html'), T.MROW[0]), ('SEQROW', head('ie_model_edit.html'), T.SEQROW[0]),
        ('EDITBTN', head('ie_list.html'), T.EDITBTN[0]), ('UNA', head('ie_model_edit.html'), T.UNA), ('BAR', head('ie_model_edit.html'), T.BAR),
        ('RO_LINE', head('ie_model_edit.html'), T.RO_LINE), ('ENTER', head('ie_list.html'), T.ENTER[0]), ('SAVE_NOWRITE', head('flask_backend/app.py'), T.SAVE_NOWRITE[0]),
        ('PUT_GATE', head('flask_backend/app.py'), T.PUT_GATE[0]), ('HIDE3', head('ie_model_edit.html'), T.HIDE3[0]), ('NEG_A', head('ie_model_edit.html'), T.NEG_A),
        ('MSG', head('ie_model_edit.html'), T.MSG[0]), ('HC2', head('flask_backend/database.py'), T.HC2[0]),
        ('IDMAP', head('flask_backend/database.py'), "(gid_map[h['group_id']], h['eolr'], h['headcount'],"),
        ('KZ_DATA@T1', at('fc74882', T.DB), T.KZ_DATA[0]), ('KZ_OLD4@T0', at('5d6fadb', T.DB), T.KZ_OLD4[0]), ('GZ_MAIN@T1', at('fc74882', T.DB), T.GZ_MAIN[0]),
        ('IZ@T1', at('fc74882', 'flask_backend/app.py'), T.IZ[0]), ('SRC@T1', at('fc74882', T.DB), T.SRC[0]), ('SHEETZ@T1', at('fc74882', T.DB), T.SHEETZ[0]),
        ('ZB', head(T.DB), T.ZB[0]), ('screen_cols def', head(T.DB), 'def screen_cols(segment, zone):\n')):
    n = txt.replace('\r\n', '\n').count(old)
    bad += n != 1
    print('%s %-16s %d' % ('✓' if n == 1 else '✗', nm, n))
s = R.rd(R.SPEC)
for hd, old in ((T.H849,'已被 2026-09-28 取代'), (r'^#+ 22-2 ', 'L180')):
    sp = R.sec_span(s, hd)
    n = s[sp[0]:sp[1]].count(old) if sp else -1
    print('SPEC %s 「%s」%d 處(節%s)' % (hd, old, n, '在' if sp else '找不到'))
    bad += (n < 1)
print('不合 %d' % bad)
