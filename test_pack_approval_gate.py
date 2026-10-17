# -*- coding: utf-8 -*-
"""正式出包三項技術驗證(2026-10-12 工單第零項;取代中樞 1620 條 5 的簽核檔閘,簽核檔已作廢):
  一 本次層 leak gate 0 命中  二 MANIFEST 逐檔 sha256 與磁碟(含 tree/)相符  三 指定測試集全綠
缺任一項 → exit 1。★不需要任何人簽名、不讀 出包核可_*.md、不讀任何遠端。

每一項都做『紅向』:弄壞那一項,閘必須擋;沒這個對照,綠只是碰巧。
  python test_pack_approval_gate.py
(檔名沿用 test_pack_approval_gate,內容已改為三項技術驗證)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import build_129_pack as B  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402

RES = []
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件);壞輸入式:觀測值 = 閘對好輸入 / 壞輸入的實際回傳


def verdict(name, target, base_row, red_row):
    v = RF.judge(name, target, RF.observations([base_row]), [red_row])
    VERDICTS.append(v)
    print('  ' + v.line())


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))


PY = sys.executable
tmp = tempfile.mkdtemp(prefix='gate3_')

# ── 簽核檔機制已拆除 ──
src = open(os.path.join(ROOT, 'build_129_pack.py'), encoding='utf-8').read()
ck('簽核檔機制已拆:沒有 read_approval / APPROVAL_DIR_DEFAULT / PACK_APPROVAL_DIR', not hasattr(B, 'read_approval')
   and 'APPROVAL_DIR_DEFAULT' not in src and 'PACK_APPROVAL_DIR' not in src)
code_lines = [l for l in src.splitlines() if not l.strip().startswith('#')]
ck('程式碼不再讀 出包核可_<批次>.md 檔', not any("出包核可_" in l and ('open' in l or 'join' in l or 'isfile' in l) for l in code_lines))

# ── 一 leak gate ──
ok, d = B.gate_leak([PY, '-c', 'import sys; sys.exit(0)'])
ck('一 leak gate exit 0 → 過', ok, d)
leak_base = ('leak', ok, (ok, d))
for rc in (1, 2):
    ok, d = B.gate_leak([PY, '-c', 'import sys; sys.exit(%d)' % rc])
    ck('一 紅向:leak gate exit %d → 擋' % rc, not ok, d)
    verdict('一 紅向:leak gate exit %d' % rc, 'leak', leak_base, ('leak', ok, (ok, d)))
ok, d = B.gate_leak([os.path.join(tmp, 'no_such_exe.exe')])
ck('一 紅向:閘本身跑不起來 → 擋(不當綠)', not ok, d)
verdict('一 紅向:閘本身跑不起來', 'leak', leak_base, ('leak', ok, (ok, d)))
ok, d = B.gate_leak()
ck('一 真閘(本機工作樹,本次層)目前 0 命中', ok, d)
real_base = ('leak_real', ok, (ok, d))
fn = '_gate3_tmp_probe.txt'
fp = os.path.join(ROOT, fn)
try:
    with open(fp, 'w', encoding='utf-8') as f:
        f.write('probe ' + 'AB' + '1234' + '\n')
    subprocess.run(['git', 'add', '-f', '--', fn], cwd=ROOT, capture_output=True)
    ok, d = B.gate_leak()
    ck('一 紅向(真閘):staged 一個 ART 料號形狀 → 擋', not ok, d)
    verdict('一 紅向(真閘):staged 一個 ART 料號形狀', 'leak_real', real_base, ('leak_real', ok, (ok, d)))
finally:
    subprocess.run(['git', 'rm', '--cached', '-q', '-f', '--', fn], cwd=ROOT, capture_output=True)
    if os.path.exists(fp):
        os.remove(fp)
ok, d = B.gate_leak()
ck('一 移除後回到 0 命中(紅向有清乾淨)', ok, d)

# ── 二 MANIFEST ──
out = os.path.join(tmp, 'pack')
env = dict(os.environ, PACK_RELEASE_REF='HEAD', PYTHONIOENCODING='utf-8')
b = subprocess.run([PY, os.path.join(ROOT, 'build_129_pack.py'), '--out', out], cwd=ROOT, env=env, capture_output=True,
                   encoding='utf-8', errors='replace', timeout=600)
ck('二 前提:驗收模式建包成功且自驗 [OK] 二', b.returncode == 0 and '二 MANIFEST 逐檔 sha256' in b.stdout and '[OK] 二' in b.stdout, (b.returncode, b.stdout[-300:]))
ok, pr = B.gate_manifest(out)
ck('二 建好的包 → 過', ok, pr)
man_base = ('manifest', ok, (ok, pr))
tree_files = [os.path.join(dp, f) for dp, _d, fs in os.walk(os.path.join(out, 'tree')) for f in fs]
victim = tree_files[0]
data = open(victim, 'rb').read()
with open(victim, 'wb') as f:
    f.write(data + b'x')
ok, pr = B.gate_manifest(out)
ck('二 紅向:tree/ 內一檔多一個位元組 → 擋', not ok and any('雜湊不符' in x for x in pr), pr)
verdict('二 紅向:tree/ 內一檔多一個位元組', 'manifest', man_base, ('manifest', ok, (ok, pr)))
with open(victim, 'wb') as f:
    f.write(data)
os.remove(victim)
ok, pr = B.gate_manifest(out)
ck('二 紅向:tree/ 內一檔被刪 → 擋', not ok and any('磁碟沒有' in x for x in pr), pr)
verdict('二 紅向:tree/ 內一檔被刪', 'manifest', man_base, ('manifest', ok, (ok, pr)))
with open(victim, 'wb') as f:
    f.write(data)
extra = os.path.join(out, 'tree', '_extra_unlisted.txt')
open(extra, 'w').write('x')
ok, pr = B.gate_manifest(out)
ck('二 紅向:tree/ 多一個清單沒有的檔 → 擋', not ok and any('清單沒有' in x for x in pr), pr)
verdict('二 紅向:tree/ 多一個清單沒有的檔', 'manifest', man_base, ('manifest', ok, (ok, pr)))
os.remove(extra)
sp = os.path.join(out, 'MANIFEST.sha256')
good = open(sp, encoding='ascii').read()
open(sp, 'w', encoding='ascii').write('0' * 64 + ' *MANIFEST.json\n')
ok, pr = B.gate_manifest(out)
ck('二 紅向:MANIFEST.sha256 被改 → 擋', not ok, pr)
verdict('二 紅向:MANIFEST.sha256 被改', 'manifest', man_base, ('manifest', ok, (ok, pr)))
open(sp, 'w', encoding='ascii').write(good)
ok, pr = B.gate_manifest(out)
ck('二 還原後回到過(紅向有清乾淨)', ok, pr)
ok, pr = B.gate_manifest(os.path.join(tmp, 'nope'))
ck('二 紅向:沒有 MANIFEST.json → 擋', not ok, pr)
verdict('二 紅向:沒有 MANIFEST.json', 'manifest', man_base, ('manifest', ok, (ok, pr)))

# ── 三 測試集 ──
mk = lambda n, body: (open(os.path.join(tmp, n), 'w').write(body), os.path.join(tmp, n))[1]
t_ok = mk('t_ok.py', 'import sys; sys.exit(0)\n')
t_bad = mk('t_bad.py', 'import sys; sys.exit(1)\n')
t_slow = mk('t_slow.py', 'import time; time.sleep(30)\n')
ok, r = B.gate_tests([t_ok, t_ok])
ck('三 全綠 → 過', ok, r)
tests_base = ('tests', ok, (ok, r))
ok, r = B.gate_tests([t_ok, t_bad, t_ok])
ck('三 紅向:其中一支 exit 1 → 擋,且指名是哪一支', (not ok) and [x for x in r if x[1] == 1][0][0] == t_bad, r)
verdict('三 紅向:其中一支 exit 1', 'tests', tests_base, ('tests', ok, (ok, r)))
ok, r = B.gate_tests([t_slow], timeout=2)
ck('三 紅向:逾時 → 擋(逾時不是通過)', (not ok) and r[0][1] == 'TIMEOUT', r)
verdict('三 紅向:逾時', 'tests', tests_base, ('tests', ok, (ok, r)))
ok, r = B.gate_tests([os.path.join(tmp, 'missing_test.py')])
ck('三 紅向:測試檔不存在 → 擋(不當綠)', not ok, r)
verdict('三 紅向:測試檔不存在', 'tests', tests_base, ('tests', ok, (ok, r)))
ck('三 指定測試集:全部真的存在、且不含會遞迴的 test_pack_approval_gate',
   all(os.path.isfile(os.path.join(ROOT, t)) for t in B.PACK_TESTSET) and 'test_pack_approval_gate.py' not in B.PACK_TESTSET, B.PACK_TESTSET)

# ── 端到端:不需任何簽核檔;目標 commit 解不出來 → exit 1 且未建包 ──
env2 = dict(os.environ); env2.pop('PACK_RELEASE_REF', None)
r = subprocess.run([PY, os.path.join(ROOT, 'build_129_pack.py'), '--commit', 'no_such_ref_zz', '--out', os.path.join(tmp, 'out2')],
                   cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=env2, timeout=120)
ck('端到端:目標 commit 不存在 → exit 1、未建包', r.returncode == 1 and not os.path.isdir(os.path.join(tmp, 'out2')), (r.returncode, r.stdout[-200:]))
# 壞輸入式:被測 = build_129_pack.py 的離開碼與有沒有建出包;好輸入 = 上面「二 前提」那次建包(PACK_RELEASE_REF=HEAD)
verdict('端到端紅向:目標 commit 不存在', 'build', ('build', b.returncode == 0, (b.returncode, os.path.isdir(out))),
        ('build', r.returncode == 0, (r.returncode, os.path.isdir(os.path.join(tmp, 'out2')))))
ck('端到端:輸出不再要求簽核檔/簽名', '簽核' not in r.stdout and '簽名' not in r.stdout, r.stdout[-300:])

# 不依賴任何遠端
code_calls = re.findall(r"run\(\[([^\]]*)\]", src)
bad = [c for c in code_calls if 'origin' in c or ("'fetch'" in c and 'bundle_path' not in c)]
ck('不依賴遠端:run([...]) 呼叫裡沒有 git fetch origin / origin/', not bad, bad)

shutil.rmtree(tmp, ignore_errors=True)
print('=' * 50)
print('出包三項技術驗證閘:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if all(RES) else 1)
