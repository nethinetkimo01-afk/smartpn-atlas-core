# -*- coding: utf-8 -*-
"""dump 系統現有 IE 結構的完整清單 → `00_HANDOFF/IE_SYS_STRUCT.csv`（六欄）。

**只查不改**：全程唯讀。DB 一律 `mode=ro` ＋ `PRAGMA query_only=ON`；
產品碼只被 import 與呼叫，不修改任何檔。

六欄：`分頁,分區,欄序,欄位名,性質,來源或公式`

★**設計原則：一格都不由本檔寫死。**
  - 分頁 ← `database.IE_SEGMENTS`
  - 分區 ← ①真庫 `SELECT DISTINCT segment,zone FROM ie_process`
           ②硬編清單 `CUTTING_ZONES_SPEC`／`CUTTING_ZONE_TYPE`／`ZONES_FALLBACK`／`WATER_SPIDER`
           **兩個來源都列**，在「來源或公式」欄標明這一列是哪個來源。
  - 欄位 ← 呼叫 `database.get_zone_cols(segment, zone)`（產品碼本身）
  - post 欄群 ← `post_fields_of(CUTTING_ZONE_TYPE[zone])` 展開
  - 性質 ← 解析 `ie_model_edit.html` 的 `COL_META` / `DER_CLASS` / datalist 接線
  - 公式 ← `inspect.getsource()` 取 `ie_row_derive`／`row_std`／`zone_rollup` 的
           **實際算式**（先剝掉 docstring 與 `#` 註解，∴ 抓到的一定是程式碼不是註解）

★**抓不到的留空**。本檔不做任何「判定」、不寫任何推論；抓不到就是空字串。

跑法：
    set ATLAS_DB=<129 真形狀隔離複本>
    python tools\\dump_ie_sys_struct.py --out 00_HANDOFF\\IE_SYS_STRUCT.csv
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
FB = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, FB)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import database as db          # noqa: E402


# ══ 前端解析：性質的權威來源是 ie_model_edit.html，不是本檔 ═══════════════════

def parse_frontend(html_path):
    """從 `ie_model_edit.html` 機械抓三件事：COL_META 的 k、DER_CLASS 成員、datalist 接線。

    ★不用 JS 引擎，也不猜：只認**字面結構**，抓不到就留空讓上層照實留空。
    """
    out = {'kind': {}, 'der': set(), 'datalist': {}, 'src_class': {}}
    if not os.path.isfile(html_path):
        return out
    with io.open(html_path, encoding='utf-8', errors='replace', newline='') as f:
        t = f.read()

    m = re.search(r'const\s+COL_META\s*=\s*\{(.*?)\n\};', t, re.S)
    if m:
        for name, k in re.findall(r'(\w+)\s*:\s*\{\s*k\s*:\s*[\'"](\w+)[\'"]', m.group(1)):
            out['kind'][name] = k

    m = re.search(r'const\s+DER_CLASS\s*=\s*\{(.*?)\};', t, re.S)
    if m:
        out['der'] = set(re.findall(r'(\w+)\s*:', m.group(1)))

    m = re.search(r'const\s+SRC_CLASS\s*=\s*\{(.*?)\};', t, re.S)
    if m:
        for name, cls in re.findall(r'(\w+)\s*:\s*[\'"]([\w-]+)[\'"]', m.group(1)):
            out['src_class'][name] = cls

    # datalist／二層下拉的接線：哪一欄真的掛了 `list=`。
    # 實得形狀 ＝ `mtDatalistHtml()` ＋ `/api/machine_types`（machine_type.name_zh）。
    # ★★C-741（2026-08-21，E8／G-32）：★機種與連刀**已經是真的 `<select>`** ——
    #   `mtDatalistHtml()` 改名成 `mtOptions()`、`<datalist>` 不再輸出。
    #   ★這一支原本靠 `mtDatalistHtml` 這個**函式名**認人 ⇒ ★改名之後它會安靜地
    #     回「一個下拉欄都沒有」（★不報錯，只是說了一句過期的話）。
    #   ★∴ 認人的判準改成**畫面上真的設了 `opts=`** 的那幾欄（＝真的吐 `<select>`），
    #     ★`list=`（datalist）那條路留著：哪天有欄回頭用它，這一支仍認得出來。
    if re.search(r'(mtOptions|mtDatalistHtml)\s*\(', t):
        api = re.search(r"api\(\s*['\"](/api/machine_types)['\"]", t)
        fld = re.search(r"MACHINE_TYPES\s*=\s*\(j\.options[^\n]*?m\.(\w+)\)", t)
        src = 'machine_type.%s（%s）' % (fld.group(1) if fld else '', api.group(1) if api else '')
        selcols = set()
        for m2 in re.finditer(r"if\(c==='(\w+)'(?:\|\|c==='(\w+)')?\)\{[^}]*?opts=\w+Options\(",
                              t, re.S):
            selcols.update(g for g in m2.groups() if g)
        for col in out['kind']:
            cls = out['src_class'].get(col)
            if col in selcols:
                out['datalist'][col] = src
                continue
            if not cls:
                continue
            if re.search(r"srcInput\(\s*['\"]%s['\"][^\n]*?(mtList|list=)" % re.escape(cls), t) \
               or re.search(r"%s[^\n]{0,120}mtDatalistHtml" % re.escape(cls), t):
                out['datalist'][col] = src
    return out


# ══ 後端解析：公式的權威來源是產品碼本身 ═══════════════════════════════════════

def _clean_source(fn):
    """取函式原始碼並**剝掉 docstring 與 `#` 註解** —— 抓到的一定是算式不是註解。"""
    try:
        src = inspect.getsource(fn)
    except Exception:
        return ''
    try:
        mod = ast.parse(src)
        node = mod.body[0]
        if (node.body and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)):
            node.body = node.body[1:]
        src = ast.unparse(node)
    except Exception:
        pass
    return '\n'.join(l for l in src.splitlines() if not l.strip().startswith('#'))


def formulas():
    """回 {欄位名: 實際算式字串}。抓不到的**不放進來**（上層就會留空）。"""
    out = {}
    der = _clean_source(getattr(db, 'ie_row_derive', None)) if hasattr(db, 'ie_row_derive') else ''
    if der:
        for col in ('theory_operators', 'production_target'):
            m = re.search(r"out\[['\"]%s['\"]\]\s*=\s*(.+)" % re.escape(col), der)
            if m:
                out[col] = 'ie_row_derive: %s' % m.group(1).strip()
        # standard_time 走 row_std 分派；把分派那一行也照實記下來
        m = re.search(r'st\s*=\s*(row_std\([^\n]*\))', der)
        if m:
            out['standard_time'] = 'ie_row_derive: st = %s' % m.group(1).strip()
        m2 = re.search(r'st\s*=\s*(float\(nt\)[^\n]*)', der)
        if m2:
            out['standard_time'] = (out.get('standard_time', '')
                                    + ' ｜ 無分區時: st = %s' % m2.group(1).strip()).strip(' ｜')
    rs = _clean_source(getattr(db, 'row_std', None)) if hasattr(db, 'row_std') else ''
    if rs:
        rets = [l.strip() for l in rs.splitlines() if re.match(r'\s*return\s+\S', l)]
        if rets:
            out['standard_time'] = ((out.get('standard_time', '') + ' ｜ row_std: ')
                                    + ' ／ '.join(r.replace('return ', '') for r in rets))
    return out


def zone_rollup_expr():
    zr = _clean_source(getattr(db, 'zone_rollup', None)) if hasattr(db, 'zone_rollup') else ''
    if not zr:
        return ''
    keys = []
    for m in re.finditer(r"['\"](theory|actual|has_theory|has_actual)['\"]\s*:\s*([^,\n}]+)", zr):
        keys.append('%s=%s' % (m.group(1), m.group(2).strip()))
    return 'zone_rollup: ' + '；'.join(keys) if keys else ''


# ══ 真庫來源 ═══════════════════════════════════════════════════════════════════

def db_zones(db_path):
    """①真庫 `SELECT DISTINCT segment, zone FROM ie_process`（唯讀）。"""
    rows = []
    if not db_path or not os.path.isfile(db_path):
        return rows, 'DB 不存在：%s' % db_path
    try:
        c = sqlite3.connect('file:' + db_path.replace('\\', '/') + '?mode=ro', uri=True)
    except sqlite3.Error as e:
        return rows, repr(e)
    try:
        c.execute('PRAGMA query_only = ON')
        for seg, zone, n in c.execute(
                'SELECT segment, zone, COUNT(*) FROM ie_process '
                'GROUP BY segment, zone ORDER BY segment, zone'):
            rows.append((seg, zone, n))
    except sqlite3.Error as e:
        return rows, repr(e)
    finally:
        c.close()
    return rows, ''


def main():
    ap = argparse.ArgumentParser(description='dump IE 系統結構（只查不改）')
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
    ap.add_argument('--out', default=os.path.join(ROOT, '00_HANDOFF', 'IE_SYS_STRUCT.csv'))
    ap.add_argument('--html', default=os.path.join(ROOT, 'ie_model_edit.html'))
    a = ap.parse_args()

    fe = parse_frontend(a.html)
    fx = formulas()
    zr = zone_rollup_expr()
    real, db_err = db_zones(a.db)

    segments = list(getattr(db, 'IE_SEGMENTS', ()) or ())
    hard = {}
    for seg in segments:
        zs = []
        if seg == 'cutting':
            zs += list(getattr(db, 'CUTTING_ZONES_SPEC', []) or [])
            for z in (getattr(db, 'CUTTING_ZONE_TYPE', {}) or {}):
                if z not in zs:
                    zs.append(z)
        zs += [z for z in (getattr(db, 'ZONES_FALLBACK', {}).get(seg) or []) if z not in zs]
        ws = getattr(db, 'WATER_SPIDER', None)
        if ws and ws not in zs:
            zs.append(ws)
        hard[seg] = zs

    real_by_seg = {}
    for seg, zone, n in real:
        real_by_seg.setdefault(seg, []).append((zone, n))

    def nature(col):
        if col in fe['der']:
            return '公式'
        if col in fe['datalist']:
            return '下拉'
        k = fe['kind'].get(col)
        if k == 'der':
            return '公式'
        if k in ('src', 'man'):
            return '手工'
        return ''            # ★抓不到就留空，不猜

    def source_of(col):
        if col in fe['datalist']:
            return fe['datalist'][col]
        if nature(col) == '公式':
            return fx.get(col, '')
        return ''

    rows_out = []

    def emit(page, zone, idx, col, nat, src):
        rows_out.append([page, zone, idx, col, nat, src])

    for seg in segments:
        seen = []
        # ── ① 真庫來源 ──
        for zone, n in real_by_seg.get(seg, []):
            seen.append(zone)
            cols = None
            try:
                cols = db.get_zone_cols(seg, zone)
            except Exception as e:
                emit(seg, zone, '', '', '', '來源①真庫(ie_process %d 列)；get_zone_cols 例外 %r' % (n, e))
                continue
            if not cols:
                emit(seg, zone, '', '', '', '來源①真庫(ie_process %d 列)；get_zone_cols 回 %r' % (n, cols))
                continue
            for i, col in enumerate(cols, 1):
                s = source_of(col)
                emit(seg, zone, i, col, nature(col),
                     ('來源①真庫(ie_process %d 列)' % n) + (('；' + s) if s else ''))
            # post 欄群展開
            zt = (getattr(db, 'CUTTING_ZONE_TYPE', {}) or {}).get(zone)
            pf = db.post_fields_of(zt) if zt else []
            lbl = (getattr(db, 'POST_LABEL_D', {}) if zt == 'D' else getattr(db, 'POST_LABEL', {})) or {}
            i = len(cols)
            for k in (pf or []):
                for suf, meta in (('_std', 'post 標時'), ('_theory', 'post 理論人數'),
                                  ('_actual', 'post 實際人數')):
                    i += 1
                    nm = k + suf
                    nat = '公式' if suf == '_theory' else ('手工' if suf in ('_std', '_actual') else '')
                    ex = (fx.get('theory_operators', '') if suf == '_theory' else '')
                    emit(seg, zone, i, nm, nat,
                         'post 欄群展開 post_fields_of(%r)；組名=%s%s'
                         % (zt, lbl.get(k) or k, ('；' + ex) if ex else ''))
        # ── ② 硬編清單來源 ──
        for zone in hard.get(seg, []):
            tag = '來源②硬編清單'
            if zone in getattr(db, 'CUTTING_ZONES_SPEC', []):
                tag += '(CUTTING_ZONES_SPEC)'
            elif zone in (getattr(db, 'CUTTING_ZONE_TYPE', {}) or {}):
                tag += '(CUTTING_ZONE_TYPE)'
            elif zone == getattr(db, 'WATER_SPIDER', None):
                tag += '(WATER_SPIDER)'
            else:
                tag += '(ZONES_FALLBACK)'
            if zone in seen:
                tag += '；★同名亦見於真庫'
            try:
                cols = db.get_zone_cols(seg, zone)
            except Exception as e:
                emit(seg, zone, '', '', '', tag + '；get_zone_cols 例外 %r' % (e,))
                continue
            if not cols:
                emit(seg, zone, '', '', '', tag + '；get_zone_cols 回 %r' % (cols,))
                continue
            for i, col in enumerate(cols, 1):
                s = source_of(col)
                emit(seg, zone, i, col, nature(col), tag + (('；' + s) if s else ''))
            zt = (getattr(db, 'CUTTING_ZONE_TYPE', {}) or {}).get(zone)
            pf = db.post_fields_of(zt) if zt else []
            lbl = (getattr(db, 'POST_LABEL_D', {}) if zt == 'D' else getattr(db, 'POST_LABEL', {})) or {}
            i = len(cols)
            for k in (pf or []):
                for suf in ('_std', '_theory', '_actual'):
                    i += 1
                    nat = '公式' if suf == '_theory' else '手工'
                    emit(seg, zone, i, k + suf, nat,
                         tag + '；post 欄群展開 post_fields_of(%r)；組名=%s' % (zt, lbl.get(k) or k))

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with io.open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '欄序', '欄位名', '性質', '來源或公式'])
        w.writerows(rows_out)

    # 掃描來源（死規則 2）：哪個庫、什麼時間點 —— 寫成同名 .meta.txt，不混進 CSV
    meta = a.out + '.meta.txt'
    with io.open(meta, 'w', encoding='utf-8', newline='') as f:
        f.write('掃描時間（本機時鐘）：%s\n' % datetime.now().strftime('%Y-%m-%d %H:%M:%S %z'))
        f.write('掃描庫：%s\n' % (a.db or '(未指定 ATLAS_DB)'))
        if a.db and os.path.isfile(a.db):
            st = os.stat(a.db)
            f.write('  size=%d bytes　mtime=%s\n'
                    % (st.st_size, datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M:%S')))
        f.write('DB 讀取錯誤：%s\n' % (db_err or '(無)'))
        f.write('前端來源：%s\n' % a.html)
        f.write('產品碼：%s\n' % os.path.join(FB, 'database.py'))
        f.write('IE_SEGMENTS=%r\n' % (segments,))
        f.write('真庫 distinct(segment,zone) 共 %d 組\n' % len(real))
        f.write('zone_rollup 算式：%s\n' % (zr or '(抓不到)'))
        f.write('CSV 列數（不含表頭）：%d\n' % len(rows_out))

    print('[OK] 寫出 %s（%d 列）' % (a.out, len(rows_out)))
    print('[OK] 掃描來源 %s' % meta)
    print('    真庫 distinct(segment,zone)=%d 組；DB 錯誤=%s' % (len(real), db_err or '無'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
