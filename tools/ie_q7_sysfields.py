# -*- coding: utf-8 -*-
"""Q7 步驟①：產 `00_HANDOFF/IE_系統欄位清單.csv` —— 六份真檔逐格填入用的【列】。

七欄：`分頁 | 分區 | 欄位名(系統) | 性質(手工/公式/下拉/來源) | 型別 | 公式原文 | 來源參照`

★**一格都不由本檔寫死**（同 `dump_ie_sys_struct.py` 的理由）：
  - 分頁   ← `database.IE_SEGMENTS`
  - 分區   ← **真庫枚舉** `SELECT DISTINCT segment, zone FROM ie_process`（禁硬編）
             `get_zone_cols()` 回 `None` 的分區照實記進 skipped，不靜默丟（F-116）
  - 欄位   ← `database.get_zone_cols(segment, zone)`（產品碼本身）
  - 性質   ← **程式碼實際算法**，不抄註解：
             ① `ZONE_DERIVED_COLS[(seg,zone)]` 命中           → 公式
             ② `DER_CLASS`（前端衍生欄 class 反查）命中        → 公式
             ③ `eolr`：schema 有欄且值隨 EOLR 版本隨附        → 來源
             ④ 掛得到字典表的欄（`machine_type`←`machine_type` 表） → 下拉
             ⑤ `COL_META` k ∈ {src, man}                      → 手工
             以上皆不中 → `未查`（**不得當成「沒有」**，F-032）
  - 型別   ← `PRAGMA table_info(model_ie_process)`（M036 的 ADD COLUMN 都下在這張表）
             找不到再退 `ie_process`；兩張都沒有＝衍生欄不落庫（D-25）→ 記「(schema 無·衍生)」
  - 公式原文 ← `inspect.getsource()` 剝掉 docstring 與 `#` 註解後的 **return 算式**

跑法：
    set ATLAS_DB=C:\\Users\\jim\\AppData\\Local\\Temp\\layout_sandbox_5010.db
    python tools\\ie_q7_sysfields.py
"""
import argparse
import ast
import csv
import inspect
import io
import os
import re
import sqlite3
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import database as db                                            # noqa: E402

OUT = os.path.join(ROOT, '00_HANDOFF', 'IE_系統欄位清單.csv')
HTML = os.path.join(ROOT, 'ie_model_edit.html')


# ══ 唯讀開庫 ═══════════════════════════════════════════════════════════════════
def ro(path):
    c = sqlite3.connect('file:' + path.replace('\\', '/') + '?mode=ro', uri=True)
    c.execute('PRAGMA query_only = ON')
    return c


def db_zones(conn):
    """分區的唯一來源＝真庫枚舉。禁硬編（F-158 同理）。"""
    return list(conn.execute('SELECT segment, zone, COUNT(*) FROM ie_process '
                             'GROUP BY segment, zone ORDER BY segment, zone'))


def table_types(conn, table):
    try:
        return {r[1]: r[2] for r in conn.execute('PRAGMA table_info(%s)' % table)}
    except sqlite3.Error:
        return {}


# ══ 前端：性質的判準來源 ═══════════════════════════════════════════════════════
def parse_frontend(path):
    out = {'kind': {}, 'der': set()}
    if not os.path.isfile(path):
        return out
    t = io.open(path, encoding='utf-8', errors='replace').read()
    m = re.search(r'const\s+COL_META\s*=\s*\{(.*?)\n\};', t, re.S)
    if m:
        for name, k in re.findall(r'(\w+)\s*:\s*\{\s*k\s*:\s*[\'"](\w+)[\'"]', m.group(1)):
            out['kind'][name] = k
    m = re.search(r'const\s+DER_CLASS\s*=\s*\{(.*?)\};', t, re.S)
    if m:
        out['der'] = set(re.findall(r'(\w+)\s*:', m.group(1)))
    return out


# ══ 後端：公式原文的權威來源＝產品碼 ═════════════════════════════════════════════
def clean_source(fn):
    """剝 docstring 與 `#` 註解 —— 抓到的一定是算式不是註解。"""
    if fn is None:
        return ''
    try:
        src = inspect.getsource(fn)
    except Exception:
        return ''
    try:
        node = ast.parse(src).body[0]
        if (node.body and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)):
            node.body = node.body[1:]
        src = ast.unparse(node)
    except Exception:
        pass
    return '\n'.join(l for l in src.splitlines() if not l.strip().startswith('#'))


def returns_of(fn):
    """把函式裡真的 `return <算式>` 那幾行接起來（`return` 單獨一行不算）。"""
    src = clean_source(fn)
    rets = [l.strip()[len('return '):] for l in src.splitlines()
            if re.match(r'\s*return\s+\S', l)]
    return ' ／ '.join(rets)


def formula_map():
    """{欄位名: 公式原文}。抓不到的**不放進來**，上層就會落到「未查」。"""
    out = {}
    der = clean_source(getattr(db, 'ie_row_derive', None))
    if der:
        for col in ('theory_operators', 'production_target'):
            m = re.search(r"out\[['\"]%s['\"]\]\s*=\s*(.+)" % re.escape(col), der)
            if m:
                out[col] = 'ie_row_derive: %s' % m.group(1).strip()
        m = re.search(r'st\s*=\s*(row_std\([^\n]*\))', der)
        if m:
            out['standard_time'] = 'ie_row_derive: st = %s' % m.group(1).strip()
        m2 = re.search(r'st\s*=\s*(float\(nt\)[^\n]*)', der)
        if m2:
            out['standard_time'] = out.get('standard_time', '') + ' ｜ 無分區時: st = %s' % m2.group(1).strip()
    rs = returns_of(getattr(db, 'row_std', None))
    if rs:
        out['standard_time'] = (out.get('standard_time', '') + ' ｜ row_std 回傳: ' + rs).strip(' ｜')
    # M036 三個衍生欄：各有自己的 row_* 函式（D-25 衍生欄不落庫）
    for col in ('bobbin_change_time', 'total_machine_time', 'machine_efficiency'):
        r = returns_of(getattr(db, 'row_' + col, None))
        if r:
            out[col] = 'row_%s 回傳: %s' % (col, r)
    return out


# ══ 下拉：值域來自字典表才算下拉 ══════════════════════════════════════════════
def dropdown_sources(conn, html_path):
    """{欄位名: 來源參照}。判準＝**庫裡真的有那張字典表**＋前端真的接了 datalist。

    ★不靠欄名猜。`machine_type` 這一欄的值域＝`machine_type.name_zh`
      （前端 `mtDatalistHtml()` 的 `value` 就是 `name_zh`）。
    """
    out = {}
    t = io.open(html_path, encoding='utf-8', errors='replace').read() if os.path.isfile(html_path) else ''
    has_tbl = bool(list(conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='machine_type'")))
    if has_tbl and re.search(r'mtDatalistHtml\s*\(', t):
        n = conn.execute('SELECT COUNT(*) FROM machine_type').fetchone()[0]
        ref = 'machine_type.name_zh（字典表 %d 列；前端 mtDatalistHtml() 的 value＝name_zh）' % n
        # ★前端把 datalist 接在**舊名** `equipment_type` 上（`if(c==='equipment_type')`），
        #   而 `COL_META`／`get_zone_cols` 已改用 F-169 新名 `machine_type` —— 兩邊對不上。
        #   ∴ 兩個名字都登記為下拉，並把這個不一致寫進「來源參照」，不靜默。
        wired_old = bool(re.search(r"c===['\"]equipment_type['\"][^\n]*\n?[^\n]*list=", t)) or \
                    bool(re.search(r"if\(c===['\"]equipment_type['\"]\)\{\s*\n?\s*extra=' list=", t))
        note = ''
        if wired_old and 'machine_type' not in re.findall(r"c===['\"](\w+)['\"]\)\{\s*\n?\s*extra=' list=", t):
            note = ' ★實得：list= 接線寫的是舊名 equipment_type，get_zone_cols 回的是 machine_type'
        out['machine_type'] = ref + note
        out['equipment_type'] = ref + note
    return out


# ══ 性質判定 ═══════════════════════════════════════════════════════════════════
def classify(col, seg, zone, fe, fml, drop, mtypes, iptypes):
    """回 (性質, 公式原文, 來源參照)。判不出來 → 未查（**不是「沒有」**，F-032）。"""
    zderived = list(db.ZONE_DERIVED_COLS.get((seg, zone), ()))
    if col in zderived:
        return '公式', fml.get(col, '未查'), 'ZONE_DERIVED_COLS[(%s,%s)]（schema 無此欄·D-25 衍生欄不落庫）' % (seg, zone)
    if col in fe['der']:
        return '公式', fml.get(col, '未查'), 'DER_CLASS（前端衍生欄，灰底鎖死不可手改）'
    if col == 'eolr':
        return '來源', '', 'model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填）'
    if col in drop:
        return '下拉', '', drop[col]
    k = fe['kind'].get(col)
    if k in ('src', 'man'):
        src = 'model_ie_process.%s' % col if col in mtypes else (
              'ie_process.%s' % col if col in iptypes else 'COL_META k=%r（schema 兩張表皆無此欄）' % k)
        return '手工', '', src
    return '未查', '未查', 'COL_META 無此鍵（前端 rowHtml 會靜默丟棄整欄）'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--html', default=HTML)
    a = ap.parse_args()
    if not a.db or not os.path.isfile(a.db):
        sys.exit('FATAL: ATLAS_DB 不存在：%r（分區必須從真庫枚舉，不得硬編）' % a.db)

    conn = ro(a.db)
    zones = db_zones(conn)
    mtypes = table_types(conn, 'model_ie_process')
    iptypes = table_types(conn, 'ie_process')
    fe = parse_frontend(a.html)
    fml = formula_map()
    drop = dropdown_sources(conn, a.html)

    rows, skipped = [], []
    for seg, zone, n in zones:
        cols = db.get_zone_cols(seg, zone)
        if cols is None:
            skipped.append((seg, zone, n))
            continue
        for c in cols:
            nat, formula, ref = classify(c, seg, zone, fe, fml, drop, mtypes, iptypes)
            typ = mtypes.get(c) or iptypes.get(c) or '(schema 無·衍生)'
            rows.append([seg, zone, c, nat, typ, formula, ref])

    with io.open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '欄位名(系統)', '性質(手工/公式/下拉/來源)',
                    '型別', '公式原文', '來源參照'])
        w.writerows(rows)

    meta = a.out + '.meta.txt'
    with io.open(meta, 'w', encoding='utf-8') as f:
        f.write('掃描時間（本機時鐘）：%s\n' % datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        f.write('真庫（分區枚舉來源）：%s\n' % a.db)
        f.write('  size=%d bytes  mtime=%s\n' % (
            os.path.getsize(a.db),
            datetime.fromtimestamp(os.path.getmtime(a.db)).strftime('%Y-%m-%d %H:%M:%S')))
        f.write('產品碼：%s\n前端：%s\n' % (os.path.join(ROOT, 'flask_backend', 'database.py'), a.html))
        f.write('IE_SEGMENTS=%r\n' % (getattr(db, 'IE_SEGMENTS', None),))
        f.write('真庫 distinct(segment,zone)=%d 組\n' % len(zones))
        f.write('get_zone_cols 回 None（未列進清單，見 stdout 指名）：%d 組\n' % len(skipped))
        for s, z, n in skipped:
            f.write('    %s / %s（真庫 %d 列）\n' % (s, z, n))
        f.write('CSV 列數（不含表頭）：%d\n' % len(rows))

    print('[OK] 寫出 %s（%d 列）' % (a.out, len(rows)))
    print('     真庫分區 %d 組；其中 get_zone_cols 回 None %d 組（不入清單，逐筆指名）：' % (len(zones), len(skipped)))
    for s, z, n in skipped:
        print('       - %s / %s（真庫 %d 列）' % (s, z, n))
    conn.close()


if __name__ == '__main__':
    main()
