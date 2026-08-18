# -*- coding: utf-8 -*-
r"""★C-633 紅向(S8 出口逐字的三條 + D3:弄壞 → 必翻紅 → 還原,★sha256 逐位元相同)。

★★這一支治的是「★一個從來不會紅的判準,★綠了也不代表它在量東西」——
  ★`_c633_verify.py` 全綠★不算數,★除非它在被測物被弄壞時★真的會紅。

★三條(工單 S8「★紅向」逐字):
  ① 讓匯入★覆蓋原有列 → ★前 2 筆變了 → ★必紅
  ② 讓匯入★插在前面   → ★順序不對   → ★必紅
  ③ 讓匯入★重編原有序號 → ★前 2 筆序號變了 → ★必紅
"""
import hashlib
import io
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DBPY = r'D:\smartpn-mp-model-wt\flask_backend\database.py'
BAK = DBPY + '.c633_redproof_bak'
VERIFY = r'D:\smartpn-mp-model-wt\_c633_verify.py'

# ★被弄壞的那一句 ＝ 匯入迴圈裡「新序號怎麼算」與「插入前做了什麼」。
ANCHOR = """        for i, r in enumerate(src_rows):
            new_seq = maxseq + i + 1"""

MUTANTS = [
    ('① 覆蓋原有列',
     """        conn.execute('DELETE FROM model_ie_process WHERE model_id=? AND eolr=?'
                     ' AND segment=? AND zone=? AND stage_id=?',
                     (model_id, CANON_EOLR, seg, z, sid))
        for i, r in enumerate(src_rows):
            new_seq = i + 1"""),
    ('② 插在前面',
     """        _shift_model_ie_seq(conn, model_id, [CANON_EOLR], seg, z, 0,
                            len(src_rows), stage_id=sid)
        for i, r in enumerate(src_rows):
            new_seq = i + 1"""),
    ('③ 重編原有序號',
     """        conn.execute('UPDATE model_ie_process SET seq=seq+100 WHERE model_id=? AND'
                     ' eolr=? AND segment=? AND zone=? AND stage_id=?',
                     (model_id, CANON_EOLR, seg, z, sid))
        for i, r in enumerate(src_rows):
            new_seq = maxseq + i + 1"""),
]


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def run():
    p = subprocess.run([sys.executable, VERIFY], capture_output=True)
    return p.returncode, (p.stdout or b'').decode('utf-8', 'replace')


orig = io.open(DBPY, encoding='utf-8').read()
assert orig.count(ANCHOR) == 1, '★錨點不唯一(%d)' % orig.count(ANCHOR)
shutil.copyfile(DBPY, BAK)
sha0 = sha(DBPY)
print('★原檔 sha256 = %s' % sha0)

rc0, out0 = run()
print('★★先驗:★沒弄壞的時候 RC = %d(★必須是 0,否則紅向本身沒有基準)' % rc0)
RC = 0 if rc0 == 0 else 1

for tag, body in MUTANTS:
    io.open(DBPY, 'w', encoding='utf-8', newline='').write(orig.replace(ANCHOR, body, 1))
    rc, out = run()
    bad = [l for l in out.splitlines() if l.startswith('★不過')]
    ok = (rc != 0)
    if not ok:
        RC = 1
    print('%s 紅向 %s:★弄壞後 RC = %d;★翻紅的判準 %d 條 → %s'
          % ('★過' if ok else '★不過', tag, rc, len(bad),
             [l.split('  ')[0] for l in bad][:4]))
    shutil.copyfile(BAK, DBPY)

sha1 = sha(DBPY)
same = (sha1 == sha0)
if not same:
    RC = 1
print('%s ★還原後 sha256 逐位元相同:%s(%s)'
      % ('★過' if same else '★不過', same, sha1))
rc2, _ = run()
print('%s ★還原之後再跑一次:RC = %d(★必須回到 0)'
      % ('★過' if rc2 == 0 else '★不過', rc2))
if rc2 != 0:
    RC = 1
print('\n★RC=%d' % RC)
sys.exit(RC)
