#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ie_sys_dump.py —— 把「系統實際有哪些欄／哪些性質／哪條公式」機械地吐成 CSV。

**這支程式不做判定、不寫報告**：它只把產品碼與真庫裡already 存在的事實抄出來。
抓不到的欄位一律留空（不寫「未查」、不猜）。

★資料來源與掃描時點都印在 stdout，並寫進每個 CSV 的檔頭註解行之外的 stderr —— CSV 本體
  維持與規格檔逐字相同的表頭，方便中樞直接 diff。

★公式原文怎麼來的：**不抄註解**。用 `sys.settrace` 實際呼叫 `row_std()` /
  `ie_row_derive()`，記錄哪一行 `return` / 賦值真的被執行到，再把那一行的原始碼抄出來。
  分區換了、程式改了，抓到的就是新的那一行；抓不到就留空。

用法：
    set ATLAS_SANDBOX_DB=C:\\Users\\jim\\AppData\\Local\\Temp\\layout_sandbox_5010.db
    python tools/ie_sys_dump.py            :: 產 IE_SYS_DUMP.csv 與 IE_SYS_DUMP_三層.csv
"""
import ast
import csv
import inspect
import io
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BACKEND = os.path.join(ROOT, "flask_backend")
OUT_DIR = os.path.join(ROOT, "00_HANDOFF")

# 129 真形狀複本（5010 正在服務的那一份）。★複製一份再讀，來源零寫入。
SRC_DB = os.environ.get(
    "ATLAS_SANDBOX_DB",
    os.path.join(tempfile.gettempdir(), "layout_sandbox_5010.db"))


def log(*a):
    sys.stderr.write(" ".join(str(x) for x in a) + "\n")
    sys.stderr.flush()


# ══════════════════════════════════════════════════════════════════════════════
# 0. 備妥唯讀複本並載入產品碼
# ══════════════════════════════════════════════════════════════════════════════
def prepare_db():
    if not os.path.isfile(SRC_DB):
        log("ERROR: 找不到真形狀複本 %s" % SRC_DB)
        sys.exit(2)
    dst = os.path.join(tempfile.gettempdir(), "ie_sys_dump_%d.db" % os.getpid())
    shutil.copy2(SRC_DB, dst)
    return dst


DB = prepare_db()
os.environ["ATLAS_DB"] = DB
os.environ["ATLAS_DB_KIND"] = "test"
os.environ.setdefault("ATLAS_ENV", "test")
sys.path.insert(0, BACKEND)
import database as db                                          # noqa: E402

DB_SRC_PATH = os.path.join(BACKEND, "database.py")
EDIT_HTML = os.path.join(ROOT, "ie_model_edit.html")
I18N_JS = os.path.join(ROOT, "atlas_i18n.js")


def read(p):
    with io.open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


DB_SRC = read(DB_SRC_PATH)
EDIT_SRC = read(EDIT_HTML)
I18N_SRC = read(I18N_JS)


# ══════════════════════════════════════════════════════════════════════════════
# 1. 從產品碼機械抽出「性質」判準
# ══════════════════════════════════════════════════════════════════════════════
def parse_col_meta():
    """ie_model_edit.html 的 COL_META → {col: 'src'|'der'|'man'}（含出現行號）。"""
    body = EDIT_SRC[EDIT_SRC.find("const COL_META = {"):]
    body = body[:body.find("\n};")]
    out = {}
    for m in re.finditer(r"^\s*(\w+):\s*\{k:'(\w+)'", body, re.M):
        out[m.group(1)] = m.group(2)
    return out


def parse_datalist_cols():
    """哪些欄在畫面上帶 list="..."（datalist 建議清單）或 <select>。

    ★★C-741（2026-08-21，E8／G-32）：連刀與機種**已經是真的 `<select>`** ——
      畫面改成在 `rowHtml()` 裡把 `opts` 設起來（`ilOptions()`／`mtOptions()`），
      再由 `srcSelect()` 吐 `<select>`；`extra=' list="'` 與 `<datalist>` 都不再存在。
    ★∴ 這一支原本的兩條 regex **兩條都會抓到空的** —— 而它不會報錯，
      只會安靜地說「這個系統一個下拉欄都沒有」（★正是它要防的那種過期表述）。
    ★兩條路都留著：`list=`（若哪天有欄回頭用 datalist）＋ `opts=`（現行 select）。
    """
    dl = set(re.findall(r"if\(c==='(\w+)'\)\{[^}]*extra=' list=\"", EDIT_SRC))
    sel = set()
    for m in re.finditer(r"if\(c==='(\w+)'(?:\|\|c==='(\w+)')?\)\{[^}]*?opts=\w+Options\(",
                         EDIT_SRC, re.S):
        sel.update(g for g in m.groups() if g)
    sel |= set(re.findall(r"<select[^>]*data-col=\"(\w+)\"", EDIT_SRC))
    return dl, sel


def parse_text_cols():
    """rowHtml 裡被當成文字欄（txt=true）的那一組。"""
    m = re.search(r"const txt=\[([^\]]*)\]\.includes\(c\)", EDIT_SRC)
    return set(re.findall(r"'(\w+)'", m.group(1))) if m else set()


def parse_std_source_expr():
    """database.py 的 std_source 三分支運算式（原樣取出，之後用 eval 執行）。"""
    m = re.search(r"'std_source':\s*\((.*?)\),\n", DB_SRC, re.S)
    if not m:
        return None
    return " ".join(x.strip() for x in m.group(1).split("\n"))


COL_META = parse_col_meta()
DATALIST_COLS, SELECT_COLS = parse_datalist_cols()
TEXT_COLS = parse_text_cols()
STD_SOURCE_EXPR = parse_std_source_expr()


def std_source_of(seg, zone):
    """直接執行產品碼那一行運算式，不重寫一份。"""
    if not STD_SOURCE_EXPR:
        return ""
    try:
        return eval(STD_SOURCE_EXPR, {}, {"seg": seg, "z": zone})    # noqa: S307
    except Exception:
        return ""


def col_title(col):
    """畫面實際顯示的欄名（atlas_i18n.js 的 col.<name> 繁中）。"""
    m = re.search(r"'col\.%s':\s*\{\s*zh:\s*'([^']*)'" % re.escape(col), I18N_SRC)
    return m.group(1) if m else ""


# ══════════════════════════════════════════════════════════════════════════════
# 2. 公式原文 —— 實跑取樣列，用 settrace 記下真的被執行到的那一行
# ══════════════════════════════════════════════════════════════════════════════
PROBE = {"layers_per_cut": 2, "qty_per_pair": 3, "cut_per_hour": 300,
         "interlock_cut": 2, "normal_time": 10, "allowance_pct": 10,
         "standard_time": 7, "actual_operators": 1}

_SRC_LINES = {}


def src_line(filename, lineno):
    if filename not in _SRC_LINES:
        try:
            _SRC_LINES[filename] = read(filename).split("\n")
        except Exception:
            _SRC_LINES[filename] = []
    lines = _SRC_LINES[filename]
    return lines[lineno - 1].strip() if 0 < lineno <= len(lines) else ""


def trace_exec(fn, *args, **kw):
    """跑一次 fn，回傳實際執行過的 (函式名, 行號)。

    ★要帶函式名：`row_std` 內層有個 helper `f()`，它的 `return` 會排在最後被執行到，
      不過濾就會把「取值」當成「算式」抄出來。
    """
    hit = []

    def tracer(frame, event, arg):
        if event == "line" and frame.f_code.co_filename == DB_SRC_PATH:
            hit.append((frame.f_code.co_name, frame.f_lineno))
        return tracer

    old = sys.gettrace()
    sys.settrace(tracer)
    try:
        fn(*args, **kw)
    except Exception:
        pass
    finally:
        sys.settrace(old)
    return hit


def strip_code(s):
    """把一行原始碼化成算式：去掉 return/賦值左邊與行末註解。"""
    s = re.sub(r"\s*#.*$", "", s).strip()
    s = re.sub(r"^return\s+", "", s)
    s = re.sub(r"^out\[[^\]]+\]\s*=\s*", "", s)
    s = re.sub(r"^\w+\s*=\s*", "", s)
    return s.strip()


def formula_std(seg, zone):
    """標準時間的實際算式：跑 row_std，取 row_std 本身真的執行到的那個 return。

    ★手填分區走的是 `return f('standard_time')`（只是把存值讀出來，不是算式）→ 留空。
    """
    for name, ln in reversed(trace_exec(db.row_std, dict(PROBE), seg, zone)):
        if name != "row_std":
            continue
        txt = src_line(DB_SRC_PATH, ln)
        if txt.startswith("return "):
            expr = strip_code(txt)
            return "" if re.fullmatch(r"f\('standard_time'\)", expr) else expr
    return ""


def formula_derive(seg, zone, key):
    """生産目標／理論人數的實際算式：跑 ie_row_derive，取那一行賦值。"""
    for name, ln in reversed(trace_exec(db.ie_row_derive, dict(PROBE), 60, seg, zone)):
        if name != "ie_row_derive":
            continue
        txt = src_line(DB_SRC_PATH, ln)
        if ("out['%s']" % key) in txt and "=" in txt and "None" not in txt:
            return strip_code(txt)
    return ""


def formula_post_theory():
    """post 理論人數的實際算式：從畫面那一行抓（`(v/div)`，div=3600/eolr）。"""
    m = re.search(r"out\.value = \(v===null\)\?'—':\(Math\.round\(\((v/div)\)", EDIT_SRC)
    if not m:
        return ""
    d = re.search(r"const div\s*=\s*([^;]+);", EDIT_SRC)
    return "%s   其中 div = %s" % (m.group(1), d.group(1).strip()) if d else m.group(1)


POST_THEORY = formula_post_theory()


# ══════════════════════════════════════════════════════════════════════════════
# 3. IE_SYS_DUMP.csv —— 九欄，表頭與 IE_SPEC.csv 逐字相同
# ══════════════════════════════════════════════════════════════════════════════
SEG_ZH = {"cutting": "裁斷", "stitching": "針車", "assembly": "成型", "stf": "STF"}
HEAD9 = ["頁籤", "分區", "欄序", "欄位名", "性質", "公式原文", "來源參照", "精度", "備註"]

DER_PRECISION = "Math.round(v*1e6)/1e6"


def zones_from_db():
    """分區清單 ＝ 真庫 SELECT DISTINCT segment, zone FROM ie_process。"""
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = c.execute(
        "SELECT DISTINCT segment, zone FROM ie_process "
        "WHERE segment IS NOT NULL AND TRIM(segment)<>'' "
        "AND zone IS NOT NULL AND TRIM(zone)<>'' "
        "ORDER BY segment, zone").fetchall()
    c.close()
    return rows


def nature_of(col, seg, zone):
    k = COL_META.get(col, "")
    if col == "standard_time":
        return "手工" if std_source_of(seg, zone) == "manual" else "公式"
    if k == "der":
        return "公式"
    if col in SELECT_COLS:
        return "下拉"
    if col in DATALIST_COLS:
        return "下拉"
    if k in ("src", "man"):
        return "手工"
    return ""


def precision_of(col, nature):
    if col in TEXT_COLS:
        return "文字"
    if nature == "公式":
        return DER_PRECISION
    return ""


def ref_of(col):
    if col == "equipment_type":
        m = re.search(r"`equipment_type` 這一欄存的是 `(machine_type\.\w+)`", EDIT_SRC)
        return m.group(1) if m else ""
    return ""


def dump_cols():
    rows = []
    for seg, zone in zones_from_db():
        seg_zh = SEG_ZH.get(seg, seg)
        cols = db.get_zone_cols(seg, zone)
        if cols is None:
            rows.append([seg_zh, zone, "", "", "", "", "", "",
                         "get_zone_cols(%r,%r) 回 None" % (seg, zone)])
            continue
        seq = 0
        for col in cols:
            seq += 1
            nat = nature_of(col, seg, zone)
            if col == "standard_time":
                f = formula_std(seg, zone)
            elif col in ("production_target", "theory_operators"):
                f = formula_derive(seg, zone, col)
            else:
                f = ""
            rows.append([seg_zh, zone, seq, col_title(col), nat, f,
                         ref_of(col), precision_of(col, nat),
                         "ie_process.%s" % col])
        # post 欄群（只有 zone_type 有 post 的分區才有）
        zt = db.zone_type_of(seg, zone)
        for pk in (db.post_fields_of(zt) if zt else []):
            label = (db.POST_LABEL_D if zt == "D" else db.POST_LABEL).get(pk, pk)
            for suffix, name, nat, f in (
                    ("_std", "標時", "手工", ""),
                    ("_ops", "理論人數", "公式", POST_THEORY),
                    ("_act", "實際人數", "手工", "")):
                seq += 1
                rows.append([seg_zh, zone, seq, "%s_%s" % (label, name), nat, f,
                             "model_post_op.name_zh",
                             DER_PRECISION if nat == "公式" else "",
                             "ie_process.%s%s（post_fields_of(%r)）" % (pk, suffix, zt)])
    return rows


# ══════════════════════════════════════════════════════════════════════════════
# 4. IE_SYS_DUMP_三層.csv —— PRAGMA table_info ＋ 讀取路徑
# ══════════════════════════════════════════════════════════════════════════════
HEAD3 = ["層", "欄位名", "性質", "存哪(表.欄)", "值從哪來", "顯示在哪", "規則"]
LAYER_TABLES = [("鞋名", "ie_version"), ("Model", "model"),
                ("ART", "ob_articles"), ("段", "ie_stage")]

HTML_FILES = [f for f in os.listdir(ROOT) if f.endswith(".html")]


def where_written(table, col):
    """哪個 SQL 寫這一欄（INSERT/UPDATE 命中的函式名）。抓不到留空。"""
    hits = []
    for m in re.finditer(r"(INSERT INTO %s|UPDATE %s)\b" % (table, table), DB_SRC):
        seg = DB_SRC[m.start():m.start() + 900]
        if re.search(r"\b%s\b" % re.escape(col), seg):
            fn = None
            for fm in re.finditer(r"^def (\w+)\(", DB_SRC[:m.start()], re.M):
                fn = fm.group(1)
            if fn and fn not in hits:
                hits.append(fn)
    return "database.py::" + "／".join(hits) if hits else ""


def where_shown(col):
    """哪個畫面檔提到這一欄。抓不到留空。"""
    # ★只認「當成欄位取用」的形狀（`.col` / 'col' / "col"），不認任意字串命中 ——
    #   否則 `id` 這種名字會命中每一支 html，清單就沒有可比性了。
    pat = re.compile(r"[.'\"]%s\b" % re.escape(col))
    out = []
    for f in HTML_FILES:
        try:
            if pat.search(read(os.path.join(ROOT, f))):
                out.append(f)
        except Exception:
            pass
    return "／".join(out)


def dump_layers():
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = []
    for layer, table in LAYER_TABLES:
        try:
            info = c.execute("PRAGMA table_info(%s)" % table).fetchall()
        except Exception:
            info = []
        if not info:
            rows.append([layer, "", "", "%s（表不存在）" % table, "", "", ""])
            continue
        for cid, name, ctype, notnull, dflt, pk in info:
            rule = []
            if notnull:
                rule.append("NOT NULL")
            if pk:
                rule.append("PK")
            if dflt is not None:
                rule.append("預設 %s" % dflt)
            rows.append([layer, name, "", "%s.%s" % (table, name),
                         where_written(table, name), where_shown(name),
                         "；".join(rule)])
    c.close()
    return rows


# ══════════════════════════════════════════════════════════════════════════════
def write_csv(path, head, rows):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    log("寫出 %s（%d 列）" % (path, len(rows)))


def main():
    log("── 掃描來源 ──")
    log("  真庫（唯讀複本）: %s" % SRC_DB)
    log("  複本            : %s" % DB)
    log("  掃描時點        : %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    log("  產品碼          : %s / %s / %s" % (DB_SRC_PATH, EDIT_HTML, I18N_JS))
    log("  COL_META 欄數   : %d；datalist 欄: %s；select 欄: %s"
        % (len(COL_META), sorted(DATALIST_COLS), sorted(SELECT_COLS)))
    log("  std_source 運算式: %s" % STD_SOURCE_EXPR)
    log("  post 理論人數算式: %s" % POST_THEORY)

    write_csv(os.path.join(OUT_DIR, "IE_SYS_DUMP.csv"), HEAD9, dump_cols())
    write_csv(os.path.join(OUT_DIR, "IE_SYS_DUMP_三層.csv"), HEAD3, dump_layers())
    try:
        os.remove(DB)
    except Exception:
        pass


if __name__ == "__main__":
    main()
