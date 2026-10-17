# -*- coding: utf-8 -*-
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2】F-073 紅向(加回生産目標欄)的前提已被 C-505 取代(歷史腳本,不再當回歸判準;不刪檔、斷言未改)
r"""F-073 紅向實證：把「生産目標」欄實體加回去 → 守衛必須轉紅 → 還原 → sha256 逐位元複驗。

★為什麼要這支：沒有紅向的綠 ＝ 假綠（HUB_PROTOCOL 第六部）。
  F-073 的守衛（`test_foundation_lock_audit.py::F-073` 與 `::F-024`）如果從來沒紅過，
  它可能根本沒在測東西 —— 例如枚舉集合是空的、或斷言寫成恆真。

四個突變點，逐一單獨施加（一次只壞一處，才知道是哪一條守衛在守）：
  MUT-1 後端 `get_zone_cols` type A（裁斷機）加回 production_target
  MUT-2 後端 `get_zone_cols` stitching/assembly/stf 加回
  MUT-3 後端 `get_zone_cols` type M（裁斷手工）加回
  MUT-4 後端 `ie_row_derive` 把 target_output 鍵塞回列裡（值鏈殘留型）

每個突變都要求：① 守衛轉紅（rc != 0）② 紅的是**指名那幾條**，不是整支爆掉
③ 還原後 sha256 與突變前**逐位元相同** ④ 還原後守衛回綠
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PY = os.path.join(ROOT, 'flask_backend', 'database.py')
GUARD = os.path.join(ROOT, 'flask_backend', 'tests', 'test_foundation_lock_audit.py')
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
    """跑守衛，回 (rc, stdout)。守衛全綠時 rc=0。"""
    r = subprocess.run([sys.executable, GUARD], cwd=os.path.dirname(GUARD),
                       capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, (r.stdout or '') + (r.stderr or '')


# (名稱, 原文, 突變文, 期望轉紅的守衛條目)
MUTS = [
    ('MUT-1 type A 裁斷機加回生産目標',
     "                    'qty_per_pair', 'cut_per_hour', 'standard_time',\n"
     "                    'theory_operators', 'actual_operators']",
     "                    'qty_per_pair', 'cut_per_hour', 'standard_time',\n"
     "                    'production_target', 'theory_operators', 'actual_operators']",
     ('F-024', 'F-073')),
    ('MUT-2 針車/成型/STF 加回生産目標',
     "        return ['process_name', 'equipment_type', 'normal_time', 'allowance_pct',\n"
     "                'standard_time', 'theory_operators', 'actual_operators']",
     "        return ['process_name', 'equipment_type', 'normal_time', 'allowance_pct',\n"
     "                'standard_time', 'production_target', 'theory_operators',\n"
     "                'actual_operators']",
     ('F-003', 'F-024', 'F-073')),
    ('MUT-3 type M 裁斷手工加回生産目標',
     "            return ['process_name', 'standard_time',\n"
     "                    'theory_operators', 'actual_operators']",
     "            return ['process_name', 'standard_time', 'production_target',\n"
     "                    'theory_operators', 'actual_operators']",
     ('F-024', 'F-073')),
]


def main():
    print('=' * 96)
    print('F-073 紅向實證：加回生産目標欄 → 守衛必紅')
    print('=' * 96)

    base_sha = sha(DB_PY)
    src0 = io.open(DB_PY, encoding='utf-8', newline='').read()
    print('  database.py 突變前 sha256 = %s' % base_sha)

    rc0, out0 = run_guard()
    ck('P0 前提自證：未突變時守衛是綠的（否則紅向沒有意義）', rc0 == 0,
       'rc=%d／紅條數 %d' % (rc0, out0.count('[紅]')))

    for name, old, new, want_red in MUTS:
        print('\n-- %s --' % name)
        if src0.count(old) != 1:
            ck('%s 錨點唯一（找到 %d 處）' % (name, src0.count(old)),
               False, '錨點不唯一 → 這個突變無法精準施加，紅向不成立')
            VERDICTS.append(RF.judge(name, want_red, RF.observations(guard_rows(out0, want_red)), [],
                                     '破壞沒下成功:錨點出現 %d 次(要恰好 1 次)' % src0.count(old)))
            continue
        ck('%s 錨點唯一' % name, True, '1 處')
        io.open(DB_PY, 'w', encoding='utf-8', newline='').write(RF.replace_once(src0, old, new))  # 機制層
        try:
            rc, out = run_guard()
            VERDICTS.append(RF.judge(name, want_red, RF.observations(guard_rows(out0, want_red)), guard_rows(out, want_red)))
            reds = [ln.strip() for ln in out.splitlines() if '[紅]' in ln]
            ck('%s ★守衛轉紅' % name, rc != 0,
               'rc=%d／紅 %d 條' % (rc, len(reds)))
            hit = [w for w in want_red if any(w in ln for ln in reds)]
            ck('%s ★紅的是指名的守衛條目 %s（不是整支爆掉）' % (name, '/'.join(want_red)),
               len(hit) > 0,
               '實得紅條目：%s' % ('；'.join(reds[:4]) if reds else '（無紅條，只有 rc）'))
        finally:
            io.open(DB_PY, 'w', encoding='utf-8', newline='').write(src0)
        ck('%s 還原後 sha256 逐位元相同' % name, sha(DB_PY) == base_sha,
           '還原後 %s' % sha(DB_PY))

    rc1, out1 = run_guard()
    ck('Z 全部還原後守衛回綠（沒有把系統改壞）', rc1 == 0,
       'rc=%d／紅條數 %d' % (rc1, out1.count('[紅]')))
    ck('Z2 database.py 與開場 sha256 逐位元相同', sha(DB_PY) == base_sha, sha(DB_PY))

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('F-073 紅向結果： %d 綠 / %d 紅' % (g, b))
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
