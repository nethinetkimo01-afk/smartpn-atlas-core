# -*- coding: utf-8 -*-
"""第 11 批錨點檢查(只讀):redrun_b11.py 每一個破壞要替換的原句,在 HEAD 檔裡(行尾 LF 或 CRLF)恰好出現 1 次。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_b11 as B  # noqa: E402

ROOT = os.path.dirname(HERE)
CHK = [(B.DB, B.DISS), (B.DB, B.DEL_PROC), (B.DB, B.SHIFT_DEL), (B.DB, B.CALL_DISS), (B.ED, B.MSG_UNG),
       (B.DB, B.GRP_E), (B.DB, B.SHG), (B.DB, B.OUTZ), (B.ED, B.ORDER), (B.DB, B.COERCE), (B.DB, B.DIVF), (B.DB, B.MPDIV), (B.APP, B.SHEET_CALL),
       (B.DS04, '<td class="cell-drv">${chCell}</td>'), (B.ED, B.BODY_END), (B.ED, B.DER_TD), (B.ED, B.THEAD_END),
       (B.DB, B.DIV_USE), (B.DB, B.TT_USE), (B.DB, B.NT_CUT), (B.DB, B.STD_AP), (B.ED, B.PS_IN), (B.DB, B.SCOLS)]
bad = 0
for rel, s in CHK:
    t = io.open(os.path.join(ROOT, rel), 'rb').read().decode('utf-8')
    n = t.count(s)
    n2 = t.count(s.replace('\n', '\r\n')) if '\n' in s else 0
    ok = (n == 1) or (n == 0 and n2 == 1)
    bad += not ok
    print('%s %-28s LF %d / CRLF %d  %s' % ('OK ' if ok else '不合', rel, n, n2, s[:60].replace('\n', '⏎')))
s = io.open(os.path.join(B.R.SPEC), encoding='utf-8').read()
print('A12 在 10_SPEC 出現', s.count(B.A12))
bad += s.count(B.A12) != 1
print('不合', bad)
sys.exit(1 if bad else 0)
