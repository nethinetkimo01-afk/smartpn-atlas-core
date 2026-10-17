# -*- coding: utf-8 -*-
r"""紅向實證：D-129-06（`materialize_model_ie_from_art` 的來源 header 排除條款）。

**修的是什麼**：`0aaeb25` 在來源查詢加了 `AND p.header_id <> ?`。
  但 `header_id` 這個參數在兩個呼叫端**意義相反**：
    · `add_art_to_model()` → `_ensure_model_header()` 當場建的**空 header**（該排除）
    · `transfer_art()`     → 該 ART **原本資料所在**的 header（該優先採用）
  於是「把既有 ART 搬進 Model」導入 **0 列**，而 API 照樣回 `ok:true`。

**紅向怎麼做（實體抽掉修復，不是用 mock）**：
  把那條 `ORDER BY (p.header_id = ?) DESC, ...` 換回 `AND p.header_id <> ?` 的舊寫法
  → `test_c2c_legacy_data_visible.py` 必須**轉紅**（①-3／②-2／②-3）
  → 還原 → **sha256 與動手前逐位元相同** → 重跑必須回綠。

★不改任何斷言、不調任何門檻（R17／D-32）：本檔只動被測物，跑的是既有那支測試。
"""
import hashlib
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF            # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
TARGETS = ['①-3', '②-2', '②-3']   # 本檔說明逐字:抽掉修復後該轉紅的三條
DB_PY = os.path.join(ROOT, 'flask_backend', 'database.py')
TEST = os.path.join(ROOT, 'flask_backend', 'tests', 'test_c2c_legacy_data_visible.py')
R = []

FIXED = ("        'GROUP BY p.header_id '\n"
         "        'ORDER BY (p.header_id = ?) DESC, n DESC, p.header_id LIMIT 1',\n")
BROKEN = ("        'AND p.header_id <> ? GROUP BY p.header_id "
          "ORDER BY n DESC, p.header_id LIMIT 1',\n")


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()


def run_test():
    """回 (exit_code, 綠數, 紅數, 被測斷言結果列)。結果列 = [(id, ok, 該斷言印出的實得)]。"""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    p = subprocess.run([sys.executable, TEST], cwd=ROOT, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace', timeout=900)
    g = b = 0
    rows = []
    for ln in p.stdout.split('\n'):
        t = ln.strip()
        if t.startswith('[綠] ') or t.startswith('[紅] '):
            body = t[4:]
            fid = body.split(' ', 1)[0]
            if fid in TARGETS:
                rows.append((fid, t.startswith('[綠]'), body.split('<-', 1)[1].strip() if '<-' in body else body))
        if '既有資料可見性：' in ln:
            try:
                seg = ln.split('：', 1)[1]
                g = int(seg.split('綠')[0].strip())
                b = int(seg.split('/')[1].split('紅')[0].strip())
            except Exception:
                pass
    if g == 0 and b == 0:   # E2:被測腳本中斷(實得過一次 0 綠 / 0 紅)→ 印末段查原因,不重跑湊綠
        print('  [診斷] 被測腳本 exit=%d,輸出末 15 行(已遮 ART):' % p.returncode)
        import re as _re
        for ln in p.stdout.split('\n')[-15:]:
            print('    | ' + _re.sub(r'\b[A-Z]{2}\d{3,}\b', '<ART>', ln))
    return p.returncode, g, b, rows


def main():
    print('=' * 96)
    print('紅向實證 D-129-06：來源 header 排除條款')
    print('=' * 96)

    with open(DB_PY, 'rb') as f:
        orig = f.read()
    sha_before = sha256(DB_PY)
    print('  動手前 database.py sha256 = %s' % sha_before)

    text = orig.decode('utf-8')
    # E2 修理(2026-10-17):錨點以 \n 寫,工作樹 database.py 是 CRLF ⇒ 換成檔案實際行尾再比(不是放寬)
    global FIXED, BROKEN
    _eol = '\r\n' if '\r\n' in text else '\n'
    FIXED, BROKEN = FIXED.replace('\n', _eol), BROKEN.replace('\n', _eol)
    ck('M-0 前提：修復後的寫法真的在檔案裡（否則本檔在測一個不存在的東西）',
       FIXED in text, '找到 %d 次' % text.count(FIXED))
    if FIXED not in text:
        print('[X] 找不到修復後的寫法，中止（不留半改狀態）')
        try:
            RF.replace_once(text, FIXED, BROKEN)
            mech = '錨點檢查不一致'
        except RF.RedInvalid as ex:
            mech = str(ex)
        v = RF.judge('抽掉修復(換回 AND p.header_id <> ?)', TARGETS, {}, [], mech)
        print(v.line())
        print('紅向框架:' + RF.summary([v]))
        return 2

    code, g, b, rows0 = run_test()
    ck('M-1 前提：修復狀態下該測試是綠的', code == 0 and b == 0,
       'exit=%d 實得 %d 綠 / %d 紅' % (code, g, b))

    rows2, mech = [], None
    try:
        broken = RF.replace_once(text, FIXED, BROKEN)    # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        broken, mech = None, str(ex)
    try:
        # ── 實體抽掉修復 ──
        if broken is None:
            raise RuntimeError(mech)
        with open(DB_PY, 'wb') as f:
            f.write(broken.encode('utf-8'))
        ck('M-2 已把修復實體抽掉（換回 `AND p.header_id <> ?`）',
           BROKEN in open(DB_PY, encoding='utf-8', newline='').read())   # E2:不轉行尾

        code2, g2, b2, rows2 = run_test()
        ck('M-3 ★★抽掉修復後該測試**真的轉紅**（否則它根本沒在測這件事）',
           code2 != 0 and b2 > 0,
           'exit=%d 實得 %d 綠 / %d 紅' % (code2, g2, b2))
    except RuntimeError:
        pass
    finally:
        # ── 還原（二進位，逐位元）──
        with open(DB_PY, 'wb') as f:
            f.write(orig)

    sha_after = sha256(DB_PY)
    ck('M-4 還原後 sha256 與動手前**逐位元相同**', sha_after == sha_before,
       '前 %s ／ 後 %s' % (sha_before[:16], sha_after[:16]))

    code3, g3, b3, _ = run_test()
    ck('M-5 還原後重跑**回綠**（證明還原是完整的）', code3 == 0 and b3 == 0,
       'exit=%d 實得 %d 綠 / %d 紅' % (code3, g3, b3))

    gg = sum(1 for _, o in R if o)
    bb = len(R) - gg
    print('\n' + '=' * 96)
    print('紅向實證 D-129-06： %d 綠 / %d 紅' % (gg, bb))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    v = RF.judge('抽掉修復(換回 AND p.header_id <> ?)', TARGETS, RF.observations(rows0), rows2, mech)
    print(v.line())
    print('紅向框架:' + RF.summary([v]))
    return 0 if (bb == 0 and v.counted) else 1


if __name__ == '__main__':
    sys.exit(main())
