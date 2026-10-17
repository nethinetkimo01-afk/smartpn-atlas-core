# -*- coding: utf-8 -*-
r"""守衛：`MIP_ROLLUP_COLS` 必須涵蓋分區小計鏈**實際會讀到**的每一個欄。

★中樞 2026-08-07 裁定：`list_ie_models()` 的 `SELECT * FROM model_ie_process`
  改具名欄位。**但具名的代價是「列漏一欄就安靜地算錯」** ——
  漏掉的欄 `row.get(k)` 會回 None，公式就少一項，而畫面照樣出得來、沒有錯誤訊息。
  ∴ 這份清單不能靠人背，要被斷言守著。

判準（機械，不靠人判斷）：
  ① 用 `ast` 掃 `ie_row_derive`／`row_std`／`zone_rollup` 三支實際讀了哪些字串鍵
  ② 與 `PRAGMA table_info(model_ie_process)` 的真實欄名取**交集**
     （它們也讀衍生鍵如 `standard_time_calc`／`_post_dyn`，那些不是欄，不該要求 SELECT）
  ③ 斷言 `MIP_ROLLUP_COLS` ⊇ 該交集
  ④ 斷言清單裡沒有**表上不存在**的欄（否則 SQL 會直接炸）

環境（R21）：機器 B `NB-JIM`／python 3.14.6／DB 唯讀（`mode=ro` ＋ `query_only=ON`）。
"""
import ast
import io
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.dirname(HERE)
ROOT = os.path.dirname(FB)
sys.path.insert(0, FB)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import database as db          # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF          # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []

DB = (os.environ.get('MIP_PROBE_DB')
      or r'C:\Users\jim\AppData\Local\Temp\layout_sandbox_5010.db')
CHAIN = ('ie_row_derive', 'row_std', 'zone_rollup')


def ensure_probe_db():
    """探測庫不在 → 在暫存目錄用 database.init_db() 自己造一份空庫(只要 PRAGMA 欄名,不需要資料)。
    紅向修理隊 C(2026-10-17):上一輪的探測庫在 scratchpad 被清掉後本測試就跑不起來;fixture 改自己造。"""
    global DB
    if os.path.isfile(DB):
        return DB
    import tempfile
    d = tempfile.mkdtemp(prefix='mip_probe_')
    path = os.path.join(d, 'probe.db')
    old = db.DB_PATH
    try:
        db.DB_PATH = path
        db.init_db()
    finally:
        db.DB_PATH = old
    DB = path
    print('      (探測庫不在,已在暫存區自造:%s)' % path)
    return DB


def rollup_cols_from_source(src):
    """從 database.py 原始碼取出 MIP_ROLLUP_COLS 的值(ast.literal_eval;讀產品碼本身,不是測試自抄)。"""
    for n in ast.parse(src).body:
        if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id == 'MIP_ROLLUP_COLS'):
            return tuple(ast.literal_eval(n.value))
    return None


def check_b1(need, cols):
    """B-1 判準(正向 / 紅向共用同一支):回 (ok, 漏掉清單)。"""
    missing = sorted(need - set(cols or ()))
    return (not missing and cols is not None), missing

OK = [0]
NG = [0]


def ck(name, cond, detail=''):
    (OK if cond else NG)[0] += 1
    print('  %s %s%s' % ('[OK]' if cond else '[X] ', name, ('　— %s' % detail) if detail else ''))
    return bool(cond)


def keys_read_by(src, names):
    r"""AST 掃出這幾支函式**提到的每一個字串常數**。

    ★**第一版只掃 `row['k']` 與 `row.get('k')`，那是錯的**（2026-08-07 實得，本測試自己抓到）：
      `row_std()` 是透過**巢狀 helper** 取值 ——
      ```
      def f(k):
          v = row.get(k)          # ← 這裡的 k 是變數，不是字串常數
      ...
      lay, qty, cph = f('layers_per_cut'), f('qty_per_pair'), f('cut_per_hour')
      ```
      → 只掃 `.get('字面')` 會把 `layers_per_cut`／`qty_per_pair`／`cut_per_hour`／
      `interlock_cut` **整組漏掉**，而 `row_std` 正是裁斷機公式的核心。
      實得：第一版 `row_std 讀到 0 個鍵`，B-1 照樣綠 —— **綠得沒有意義**。
    ★∴ 改成「**收集函式體內所有字串常數**，再與 `PRAGMA` 的真實欄名取交集」。
      交集會自動濾掉訊息字串、字典鍵等雜訊，而**不會漏掉任何一種取值寫法**
      （不管是 `row['k']`、`row.get('k')`、`f('k')` 還是往後有人再包一層）。
      寧可多掃再交集，不要為了精準而漏 —— 漏掉的代價是安靜地算錯。
    """
    tree = ast.parse(src)
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name in names:
            ks = set()
            for s in ast.walk(n):
                if isinstance(s, ast.Constant) and isinstance(s.value, str):
                    ks.add(s.value)
                if (isinstance(s, ast.Subscript) and isinstance(s.slice, ast.Constant)
                        and isinstance(s.slice.value, str)):
                    ks.add(s.slice.value)
            out[n.name] = ks
    return out


def main():
    src = io.open(os.path.join(FB, 'database.py'), encoding='utf-8', errors='replace').read()
    read = keys_read_by(src, CHAIN)
    ck('A-1 ★前提：三支函式都掃得到（否則下面是空測）',
       set(read) == set(CHAIN), '掃到：%s' % sorted(read))
    allread = set().union(*read.values()) if read else set()
    for fn in CHAIN:
        print('      %-16s 讀到 %d 個鍵' % (fn, len(read.get(fn, ()))))

    ensure_probe_db()
    if not os.path.isfile(DB):
        ck('A-2 探測庫存在', False, DB)
        return 2
    c = sqlite3.connect('file:' + DB.replace('\\', '/') + '?mode=ro', uri=True)
    c.execute('PRAGMA query_only = ON')
    real = {r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')}
    c.close()
    ck('A-2 ★前提：讀得到 model_ie_process 的真實欄（%d 欄）' % len(real), len(real) > 0, DB)

    need = allread & real                     # 只有「真的是欄」的才該進 SELECT
    derived = sorted(allread - real)          # 衍生鍵，不該要求 SELECT
    print('\n── 三支函式讀到、且**真的是欄**的：%d 個 ──' % len(need))
    print('   %s' % ', '.join(sorted(need)))
    print('── 讀到但**不是欄**（衍生鍵，正確地不進 SELECT）：%s' % (', '.join(derived) or '無'))

    named = set(db.MIP_ROLLUP_COLS)
    print('\n── MIP_ROLLUP_COLS：%d 欄 ──' % len(named))
    src_cols = rollup_cols_from_source(src)
    ck('B-0 ★前提：從 database.py 原始碼解析出的 MIP_ROLLUP_COLS 與 import 進來的相同（紅向下在原始碼上才有意義）',
       src_cols is not None and set(src_cols) == named, '原始碼解析 %s 欄' % (len(src_cols) if src_cols else None))

    b1_ok, missing = check_b1(need, src_cols)
    ck('B-1 ★★具名清單**涵蓋**小計鏈會讀到的每一個欄', b1_ok,
       '漏掉：%s' % (', '.join(missing) if missing else '無'))
    res_pos = [('B-1', b1_ok, missing)]

    ghost = sorted(named - real)
    ck('B-2 ★具名清單裡沒有表上不存在的欄（否則 SQL 直接炸）', not ghost,
       '幽靈欄：%s' % (', '.join(ghost) if ghost else '無'))

    for k in ('model_id', 'eolr', 'segment', 'zone'):
        ck('B-3 分組鍵 %s 在清單裡' % k, k in named)

    ck('B-4 ★確實有瘦身（%d → %d 欄）' % (len(real), len(named)), len(named) < len(real),
       '省下 %d 欄 × 10,295 列' % (len(real) - len(named)))

    print('\n══ C. ★紅向：在 database.py 原始碼上把 cut_per_hour 從 MIP_ROLLUP_COLS 拿掉 → 重解析 → B-1 必紅 ══')
    victim = 'cut_per_hour'
    ck('C-0 ★前提：%s 真的被小計鏈讀到' % victim, victim in need)
    # 紅向修理隊 C(2026-10-17):舊版只在測試裡重算 need - shrunk(恆等式)。改為:破壞下在產品原始碼
    # (RF.replace_once 錨點恰好一次)→ 從破壞後的原始碼重新解析 MIP_ROLLUP_COLS → 用同一支 check_b1 重跑 B-1。
    anchor = "'layers_per_cut', 'qty_per_pair', 'cut_per_hour', 'interlock_cut',"
    mech, res_red = None, []
    try:
        bad_src = RF.replace_once(src, anchor, "'layers_per_cut', 'qty_per_pair', 'interlock_cut',")
        bad_cols = rollup_cols_from_source(bad_src)
        r_ok, r_missing = check_b1(need, bad_cols)
        res_red = [('B-1', r_ok, r_missing)]
        print('      紅向那一輪 B-1:%s 漏掉 %s' % ('綠' if r_ok else '紅', r_missing))
    except RF.RedInvalid as ex:
        mech = str(ex)
    v = RF.judge('C-1 原始碼拿掉 %s' % victim, 'B-1', RF.observations(res_pos), res_red, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('C-1 紅向框架判有效（破壞真的改變被測行為且 B-1 翻紅）', v.counted, v.why)
    ck('C-2 ★放回去（原始碼原樣）又回綠', check_b1(need, rollup_cols_from_source(src))[0])

    print('\n' + '=' * 70)
    print('%s  %d 綠 / %d 紅' % ('[OK]' if NG[0] == 0 else '[X] ', OK[0], NG[0]))
    print('紅向框架:' + RF.summary(VERDICTS))
    print('環境：機器 B NB-JIM／python %s／DB 唯讀 %s'
          % ('.'.join(str(x) for x in sys.version_info[:3]), os.path.basename(DB)))
    return 0 if NG[0] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
