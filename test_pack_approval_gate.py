# -*- coding: utf-8 -*-
"""正式出包核可閘(中樞裁示 20261012 條 5;C-1397):不依賴任何遠端,改讀本機簽核檔 出包核可_<批次>.md。

四項齊備才准出包:①批次號+commit 短雜湊+建包時間 ②中樞裁示依據 ③Jim 核可記錄(逐字、日期) ④本次層 leak gate 0 命中證據。
缺任一項 → exit 1。不得改回讀遠端、不得無條件放行。

每一項都做『紅向』:拿掉那一項,閘必須擋;沒這個對照,綠只是碰巧。
  python test_pack_approval_gate.py
"""
import os
import re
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

RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))


HEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
FULL = {
    '批次號': 'T-20261012',
    'commit': HEAD,
    '建包時間': '2026-10-12 21:00',
    '中樞裁示依據': '中樞裁示_20261012_夜間工單六處停手 條 5',
    'Jim核可': '「可以出包」 2026-10-12',
    'leak_gate': '本次層 0 命中(data_leak_gate.py 輸出 exit 0)',
}


def write(d, fields, batch='T-20261012'):
    p = os.path.join(d, '出包核可_%s.md' % batch)
    with open(p, 'w', encoding='utf-8') as f:
        f.write('# 出包核可\n\n')
        for k, v in fields.items():
            f.write('- %s:%s\n' % ({'Jim核可': 'Jim 核可', 'leak_gate': 'leak gate'}.get(k, k), v))
    return p


d = tempfile.mkdtemp(prefix='appr_')
write(d, FULL)
ok, probs, info = B.read_approval('T-20261012', d)
ck('四項齊備 → 通過', ok and info['commit'] == HEAD, (probs, info))

# 紅向:逐項拿掉
for k in FULL:
    f2 = {x: y for x, y in FULL.items() if x != k}
    write(d, f2)
    ok, probs, _ = B.read_approval('T-20261012', d)
    ck('紅向:缺『%s』 → 擋(不通過)' % k, (not ok) and probs, (ok, probs))
# 形式不合
for k, bad, why in (('Jim核可', '「可以」', '缺日期'), ('leak_gate', '應該沒問題', '沒寫 0 命中'),
                    ('中樞裁示依據', '<待填>', '佔位符'), ('commit', 'zzzz', '非十六進位'), ('批次號', 'OTHER', '批次號不符')):
    f2 = dict(FULL); f2[k] = bad
    write(d, f2)
    ok, probs, _ = B.read_approval('T-20261012', d)
    ck('紅向:%s(%s) → 擋' % (k, why), not ok, probs)
os.remove(os.path.join(d, '出包核可_T-20261012.md'))
ok, probs, _ = B.read_approval('T-20261012', d)
ck('紅向:簽核檔不存在 → 擋', not ok, probs)
ok, probs, _ = B.read_approval('', d)
ck('紅向:沒給 --batch → 擋', not ok, probs)

# 端到端(只走到擋下的那幾條,不會真的建包):exit 1,且不讀遠端
env = dict(os.environ); env.pop('PACK_RELEASE_REF', None); env['PACK_APPROVAL_DIR'] = d
r = subprocess.run([sys.executable, os.path.join(ROOT, 'build_129_pack.py'), '--out', os.path.join(d, 'out')],
                   cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=120)
ck('端到端:沒給 --batch → exit 1、未建包', r.returncode == 1 and not os.path.isdir(os.path.join(d, 'out')), (r.returncode, r.stdout[-200:]))
write(d, {x: y for x, y in FULL.items() if x != 'Jim核可'})
r = subprocess.run([sys.executable, os.path.join(ROOT, 'build_129_pack.py'), '--batch', 'T-20261012', '--out', os.path.join(d, 'out')],
                   cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=120)
ck('端到端:簽核缺 Jim 核可 → exit 1、未建包、訊息指名缺項',
   r.returncode == 1 and 'Jim' in r.stdout and not os.path.isdir(os.path.join(d, 'out')), (r.returncode, r.stdout[-300:]))

# 不依賴任何遠端:程式碼不再 fetch / 讀 origin(註解與說明字串除外)
src = open(os.path.join(ROOT, 'build_129_pack.py'), encoding='utf-8').read()
code_calls = re.findall(r"run\(\[([^\]]*)\]", src)
bad = [c for c in code_calls if 'origin' in c or ("'fetch'" in c and 'bundle_path' not in c)]   # 對本機 bundle 檔 fetch(自證取碼)不是遠端
ck('不依賴遠端:run([...]) 呼叫裡沒有 git fetch origin / origin/ 之類的遠端讀取', not bad, bad)

print('=' * 50)
print('出包核可閘:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
