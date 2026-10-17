# -*- coding: utf-8 -*-
r"""R11 紅向實證：實體抽掉鎖閘 → 鎖定動線必須轉紅 → 還原 → sha256 逐位元複驗。

★這條的紅向特別重要：R11 的守衛是本輪才建的，而**它上一次跑就是紅的**
  （修復前 19 綠 / 6 紅，實得：鎖定後 editor 直打 API 把 2.0 改成 999.0、
   刪道回 `{'deleted': 1}`、逐格指紋變成空字串的 sha256 ＝ 整張鎖定版被刪空）。
  所以「它會紅」已經有一次真實紀錄；本檔把它變成**可重跑的機械證明**。

突變點（一次只抽一道閘，才知道是哪一條在守）：
  MUT-R11a 抽掉 `upsert_model_ie_row` 的鎖閘 → ⑤-b／⑤-c 必紅（改得動、格子漂）
  MUT-R11b 抽掉 `delete_model_ie_row` 的鎖閘 → ⑤-d／⑤-e 必紅（刪得掉、整張被刪空）
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PY = os.path.join(ROOT, 'flask_backend', 'database.py')
GUARD = os.path.join(ROOT, 'flask_backend', 'tests', 'test_r11_lock_flow.py')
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

# E2 修理(2026-10-17):錨點跟著產品碼走 —— 鎖閘在 C-1xx 合成 `_model_frozen_error()`(鎖定 ＋ 待審同一個入口,
#   database.py 該函式 docstring:「R11 那次就是只擋改不擋刪」),upsert / delete 兩條路各一處;
#   同一行在檔內共 5 處(改一格 / 整批存 / 刪道 / 插道 / 搬移),所以錨點帶上下一行的註解才唯一。
#   錨點用 \n 寫,施加前換成 database.py 實際行尾(工作樹 CRLF / 主控 LF)。
GATE_UPSERT = """        _lk = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _lk:
            return _lk
        # ★G2-3：先把「寫到哪一版」定下來。"""
GATE_DELETE = """        _lk = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _lk:
            return _lk
        # ★F-059：刪道要**兩個 EOLR 一起刪**。"""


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
    ('MUT-R11a 抽掉「改」的鎖閘', GATE_UPSERT,
     """        # ★G2-3：先把「寫到哪一版」定下來。""",
     ('⑤-b', '⑤-c')),
    ('MUT-R11b 抽掉「刪」的鎖閘', GATE_DELETE,
     """        # ★F-059：刪道要**兩個 EOLR 一起刪**。""",
     ('⑤-d', '⑤-e')),
]


def main():
    print('=' * 96)
    print('R11 紅向實證：抽掉鎖閘 → 鎖定動線必紅')
    print('=' * 96)
    base_sha = sha(DB_PY)
    src0 = io.open(DB_PY, encoding='utf-8', newline='').read()
    print('  database.py 突變前 sha256 = %s' % base_sha)

    rc0, out0 = run_guard()
    ck('P0 前提自證：未突變時 R11 全綠（否則紅向沒有意義）', rc0 == 0,
       'rc=%d／紅條數 %d' % (rc0, out0.count('[紅]')))

    eol = '\r\n' if '\r\n' in src0 else '\n'
    for name, old, new, want in MUTS:
        old, new = old.replace('\n', eol), new.replace('\n', eol)
        print('\n-- %s --' % name)
        cnt = src0.count(old)
        if cnt != 1:
            ck('%s 錨點唯一（找到 %d 處）' % (name, cnt), False, '無法精準施加')
            VERDICTS.append(RF.judge(name, want, RF.observations(guard_rows(out0, want)), [],
                                     '破壞沒下成功:錨點出現 %d 次(要恰好 1 次)' % src0.count(old)))
            continue
        ck('%s 錨點唯一' % name, True, '1 處')
        io.open(DB_PY, 'w', encoding='utf-8', newline='').write(RF.replace_once(src0, old, new))  # 機制層
        try:
            rc, out = run_guard()
            VERDICTS.append(RF.judge(name, want, RF.observations(guard_rows(out0, want)), guard_rows(out, want)))
            reds = [ln.strip() for ln in out.splitlines() if '[紅]' in ln]
            ck('%s ★R11 轉紅' % name, rc != 0, 'rc=%d／紅 %d 條' % (rc, len(reds)))
            hit = [w for w in want if any(w in ln for ln in reds)]
            ck('%s ★紅的是指名的凍結斷言 %s' % (name, '/'.join(want)),
               len(hit) == len(want),
               '命中 %s／實得紅條：%s' % (hit, ' ｜ '.join(r[:70] for r in reds[:4])))
        finally:
            io.open(DB_PY, 'w', encoding='utf-8', newline='').write(src0)
        ck('%s 還原後 sha256 逐位元相同' % name, sha(DB_PY) == base_sha, sha(DB_PY))

    rc1, out1 = run_guard()
    ck('Z 全部還原後 R11 回綠', rc1 == 0, 'rc=%d／紅條數 %d' % (rc1, out1.count('[紅]')))
    ck('Z2 database.py 與開場 sha256 逐位元相同', sha(DB_PY) == base_sha, sha(DB_PY))

    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('R11 紅向結果： %d 綠 / %d 紅' % (g, b))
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
