# -*- coding: utf-8 -*-
r"""F-074／F-075 紅向實證：實體製造那兩個缺陷 → 守衛必須轉紅 → 還原 → sha256 逐位元複驗。

★這兩條的守衛是本輪才建的（先前只有實查結論，沒有任何測試在守）。
  一條**從未紅過**的守衛，可能根本沒在測東西 —— 所以它必須先紅給人看。

突變點（一次只壞一處）：
  MUT-74  讓滿載率的分母去讀 IE 表的 `machine_qty`（＝F-074 明令禁止的「同一欄餵兩處」）
  MUT-75a 讓 `zone_rollup()` 減掉移出（＝F-075 明令禁止的「IE 側減移出」）
  MUT-75b 讓 `list_ie_models()` 直接查 `allocation_item`（另一種同型壞法）

每個突變都要求：① 守衛轉紅 ② 紅的是指名那一條 ③ 還原後 sha256 逐位元相同
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PY = os.path.join(ROOT, 'flask_backend', 'database.py')
GUARD = os.path.join(ROOT, 'flask_backend', 'tests', 'test_f074_f075_guards.py')
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []


def guard_rows(out, wants):
    """紅向框架行為層:守衛輸出中含被測條目 id 的整行 → [(id, ok, 整行)](綠紅以該行標記為準)。"""
    wants = [wants] if isinstance(wants, str) else list(wants)
    res = []
    for w in wants:
        for ln in (out or '').splitlines():
            t = ln.strip()
            if w in t and (t.startswith('[綠]') or t.startswith('[紅]')):
                res.append((w, t.startswith('[綠]'), t))
    return res


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def run_guard():
    r = subprocess.run([sys.executable, GUARD], cwd=os.path.dirname(GUARD),
                       capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, (r.stdout or '') + (r.stderr or '')


MUTS = [
    ('MUT-74 滿載率分母改讀 IE 表的 machine_qty',
     "        denom = mp.get('monthly_hours')      # 工作天 × 日工時；None＝缺項",
     "        denom = mp.get('monthly_hours')      # 工作天 × 日工時；None＝缺項\n"
     "        _bad = conn.execute('SELECT SUM(machine_qty) FROM model_ie_process').fetchone()",
     'F-074-b'),
    ('MUT-75a zone_rollup 減掉移出',
     "def zone_rollup(rows, eolr, segment, zone, groups=None):",   # E2:錨點跟著產品碼走(C-103 起多 groups=)
     "def zone_rollup(rows, eolr, segment, zone, groups=None):\n"
     "    moved = 0.0   # ← F-075 禁止：IE 側不得有移出扣減",
     'F-075-b[zone_rollup]'),
    ('MUT-75b list_ie_models 直接查 allocation_item',
     "def list_ie_models(eolrs=(60, 120)):",
     "def list_ie_models(eolrs=(60, 120)):\n"
     "    _q = 'SELECT theory_mp FROM allocation_item WHERE is_checked=1'",
     'F-075-b[list_ie_models]'),
]


def main():
    print('=' * 96)
    print('F-074／F-075 紅向實證：製造缺陷 → 守衛必紅')
    print('=' * 96)

    base_sha = sha(DB_PY)
    src0 = io.open(DB_PY, encoding='utf-8', newline='').read()
    print('  database.py 突變前 sha256 = %s' % base_sha)

    rc0, out0 = run_guard()
    ck('P0 前提自證：未突變時守衛是綠的（否則紅向沒有意義）', rc0 == 0,
       'rc=%d／紅條數 %d' % (rc0, out0.count('[紅]')))

    for name, old, new, want in MUTS:
        print('\n-- %s --' % name)
        cnt = src0.count(old)
        if cnt != 1:
            ck('%s 錨點唯一（找到 %d 處）' % (name, cnt), False,
               '錨點不唯一 → 突變無法精準施加')
            VERDICTS.append(RF.judge(name, want, RF.observations(guard_rows(out0, want)), [],
                                     '破壞沒下成功:錨點出現 %d 次(要恰好 1 次)' % src0.count(old)))
            continue
        ck('%s 錨點唯一' % name, True, '1 處')
        io.open(DB_PY, 'w', encoding='utf-8', newline='').write(RF.replace_once(src0, old, new))  # 機制層
        try:
            rc, out = run_guard()
            VERDICTS.append(RF.judge(name, want, RF.observations(guard_rows(out0, want)), guard_rows(out, want)))
            reds = [ln.strip() for ln in out.splitlines() if '[紅]' in ln]
            ck('%s ★守衛轉紅' % name, rc != 0, 'rc=%d／紅 %d 條' % (rc, len(reds)))
            ck('%s ★紅的是指名的守衛條目 %s' % (name, want),
               any(want in ln for ln in reds),
               '實得紅條目：%s' % ('；'.join(reds[:3]) if reds else '（無紅條）'))
        finally:
            io.open(DB_PY, 'w', encoding='utf-8', newline='').write(src0)
        ck('%s 還原後 sha256 逐位元相同' % name, sha(DB_PY) == base_sha, sha(DB_PY))

    rc1, out1 = run_guard()
    ck('Z 全部還原後守衛回綠', rc1 == 0, 'rc=%d／紅條數 %d' % (rc1, out1.count('[紅]')))
    ck('Z2 database.py 與開場 sha256 逐位元相同', sha(DB_PY) == base_sha, sha(DB_PY))

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('F-074／F-075 紅向結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
