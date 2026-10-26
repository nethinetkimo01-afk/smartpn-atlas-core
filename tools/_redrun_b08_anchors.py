# -*- coding: utf-8 -*-
"""第 8 批跑前錨點檢查:redrun_b08 每一道要改的原句,在 HEAD 檔 / 量表原檔 / 規格節內各恰好 1 處(只讀)。不合 ⇒ exit 1。"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_b08 as T   # noqa: E402

bad = 0


def head(rel):
    r = subprocess.run(['git', 'show', 'HEAD:' + rel], cwd=T.R.ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def one(name, text, old, want=1):
    global bad
    n = text.replace('\r\n', '\n').count(old.replace('\r\n', '\n'))
    ok = n == want
    bad += not ok
    print('%s %-44s %d 處' % ('✓' if ok else '✗', name, n))


EDS, DBS = head(T.ED), head(T.DB)
for i, (rel, old, new) in enumerate(T.FULL2DISP):
    one('71① FULL2DISP %d' % i, EDS, old)
one('71② ROUND1', DBS, T.ROUND1[1])
one('72③ SLICE20', EDS, T.SLICE20[1])
one('73① NOZACT', DBS, T.NOZACT[1])
for i, x in enumerate(T.SEGR2):
    one('73② SEGR2 %d' % i, DBS, x[1])
one('73③ MPR2', DBS, T.MPR2[1])
one('77 css 錨', EDS, '#grid input[data-i18n-fb="1"]{border-style:dashed !important}\n</style>')
one('77⑤ NOCLICK', EDS, T.NOCLICK[1])
st = head('station.py')
one('75② SEED 錨', st, "c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()\nprint('SEED_OK')")
tool = io.open(os.path.join(T.SRC_TOOLS, T.TOOL), encoding='utf-8', newline='').read()
one('76① chk 6e', tool, "    chk('6e', ")
one('76② OFFDIR', tool, "OFFDIR = r'D:\\smartpn-station\\bk_c991_mgr_' + _RUNTAG")
one('76② 個檔', tool, '開場就已經有 %d 個檔')
one('76③ ASSERT', tool, T.ASSERT[0])
for nm, f in (('71③ 32-5', lambda: T.sp_sec(T.B14.SP, '## 32-5 ', '## 32-6 ', '相對誤差 <= 1e-9 才算相同', 'x')),
              ('74① 43-A', lambda: T.sp_sec(T.B15.SP, '### ★★43-A ', '### ★★43-2 ', '| 4 | 不插隊,照原訂 | ★★已落地 · 測試站規格.md |', 'x')),
              ('79① 127', lambda: T.sp_sec(T.B17.SP, '### 49-11 ', '### 49-12 ', '**127**', 'x'))):
    try:
        f()
        print('✓ %-44s 1 處' % nm)
    except AssertionError as e:
        bad += 1
        print('✗ %-44s %s' % (nm, e))
for p in (os.path.join(T.SHOTS, T.A02), os.path.join(T.SHOTS, T.A02F), T.OLD44,
          os.path.join(T.SHOTS, T.D3, T.V44), os.path.join(T.SHOTS, T.D3, T.V51), os.path.join(T.SHOTS, T.D3, T.F51),
          os.path.join(T.SHOTS, T.D3, T.TV), os.path.join(T.SHOTS, T.D3, T.TF)):
    ok = os.path.exists(p)
    bad += not ok
    print('%s 檔在 %s' % ('✓' if ok else '✗', p[-70:]))
print('不合 %d 處' % bad)
sys.exit(1 if bad else 0)
