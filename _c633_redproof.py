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

# ★紅向框架改造:原本寫死 D:\smartpn-mp-model-wt(主控工作樹)⇒ 改成本檔所在工作樹,只動自己的檔
import os                                 # noqa: E402
import re                                 # noqa: E402
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
DBPY = os.path.join(ROOT, 'flask_backend', 'database.py')
BAK = DBPY + '.c633_redproof_bak'
VERIFY = os.path.join(ROOT, '_c633_verify.py')


def rows_of(out):
    """觀測值:_c633_verify 每條判準印的那一行(★過/★不過 + tag + 實得訊息);被測 = ①②③ 三條。"""
    res = []
    for ln in (out or '').splitlines():
        m = re.match(r'(★過|★不過) (\S+)\s+(.*)$', ln)
        if m:
            res.append((m.group(2), m.group(1) == '★過', m.group(3)))
    return res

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


# ★E2 修理(2026-10-17):兩個環境問題讓本支「未跑」/ 量錯對象:
#   ① _c633_verify 吃 %TEMP%\\sim7_5140.db(上一輪真畫面留下的隔離庫),檔不在就起不來;
#      ⇒ 本支自己用沙箱真跑 s14 第 8 幕(C-633 那一幕)造庫(tools/_sim7_sandbox.py,不寫資料中心),
#        再放進一個私有暫存目錄、檔名照 verify 要的 sim7_5140.db,子行程 TMP/TEMP 指過去(不碰共用 %TEMP%)。
#   ② _c633_verify 第 27 行 sys.path.insert 寫死主控工作樹 D:\\smartpn-mp-model-wt\\flask_backend ⇒
#      在別的工作樹跑時,被弄壞的是本工作樹的 database.py、被量的卻是主控那份(觀測值當然不變)。
#      ⇒ 不改 verify 檔:執行時把那個字串換成本工作樹的 flask_backend 再 exec(只換這一處,換不到就中斷)。
import _sim7_sandbox as SB                # noqa: E402
SB_TAG = 'c633_src'
_rc8, _rows8, _db8, _tail8 = SB.run_s14('8', SB_TAG, os.environ.get('SIM7_PORT', '5153'))
print('★沙箱第 8 幕 rc=%s;隔離庫存在=%s' % (_rc8, os.path.exists(_db8)))
PRIV_TMP = os.path.join(SB.sbx_dir(SB_TAG), 'verify_tmp')
os.makedirs(PRIV_TMP, exist_ok=True)
if os.path.exists(_db8):
    shutil.copyfile(_db8, os.path.join(PRIV_TMP, 'sim7_5140.db'))
else:
    print(_tail8[-800:])
_VSRC = io.open(VERIFY, encoding='utf-8').read()
_MAIN_FB = 'D:\\smartpn-mp-model-wt\\flask_backend'
assert _VSRC.count(_MAIN_FB) == 1, '_c633_verify 寫死路徑不再是恰好 1 處,換不了'
_VSRC = _VSRC.replace(_MAIN_FB, os.path.join(ROOT, 'flask_backend'))
_WRAP = ('import sys\nsrc = open(sys.argv[1], encoding="utf-8").read()\n'
         'exec(compile(src, %r, "exec"), {"__name__": "__main__", "__file__": %r})\n' % (VERIFY, VERIFY))
_VFILE = os.path.join(PRIV_TMP, '_c633_verify_thiswt.py')
io.open(_VFILE, 'w', encoding='utf-8').write(_VSRC)


def run():
    p = subprocess.run([sys.executable, '-c', _WRAP, _VFILE], capture_output=True, cwd=ROOT,
                       env=dict(os.environ, TMP=PRIV_TMP, TEMP=PRIV_TMP, PYTHONIOENCODING='utf-8'))
    return p.returncode, (p.stdout or b'').decode('utf-8', 'replace')


orig = io.open(DBPY, encoding='utf-8').read()
shutil.copyfile(DBPY, BAK)
sha0 = sha(DBPY)
print('★原檔 sha256 = %s' % sha0)

rc0, out0 = run()
BASE = RF.observations(rows_of(out0))
VERDICTS = []
print('★★先驗:★沒弄壞的時候 RC = %d(★必須是 0,否則紅向本身沒有基準)' % rc0)
RC = 0 if rc0 == 0 else 1

for tag, body in MUTANTS:
    try:
        broken = RF.replace_once(orig, ANCHOR, body)    # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        print('★不過 紅向 %s:機制層無效 %s' % (tag, ex))
        VERDICTS.append(RF.judge(tag, ['②', '③'], BASE, [], str(ex)))
        RC = 1
        continue
    io.open(DBPY, 'w', encoding='utf-8', newline='').write(broken)
    rc, out = run()
    # 被測判準照本檔說明逐字:①覆蓋→前 2 筆變了(②);②插在前面→順序不對(③);③重編→前 2 筆序號變了(②)
    _tg = {'①': ['②'], '②': ['③'], '③': ['②']}[tag[0]]
    VERDICTS.append(RF.judge(tag, _tg, BASE, rows_of(out)))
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
if same:
    os.remove(BAK)          # E2:還原確認後刪掉本支自己產的備份檔(原本留在 flask_backend/ 底下)
if not same:
    RC = 1
print('%s ★還原後 sha256 逐位元相同:%s(%s)'
      % ('★過' if same else '★不過', same, sha1))
rc2, _ = run()
print('%s ★還原之後再跑一次:RC = %d(★必須回到 0)'
      % ('★過' if rc2 == 0 else '★不過', rc2))
if rc2 != 0:
    RC = 1
for v in VERDICTS:
    print(v.line())
print('紅向框架:' + RF.summary(VERDICTS))
SB.cleanup(SB_TAG)
if not all(v.counted for v in VERDICTS):
    RC = 1
print('\n★RC=%d' % RC)
sys.exit(RC)
