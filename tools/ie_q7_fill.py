# -*- coding: utf-8 -*-
"""Q7 步驟②③：六份真檔逐格填入系統欄位（Jim 2026-08-10 裁定：**系統為主、真檔為輔**）。

系統欄位結構不動（列＝`IE_系統欄位清單.csv`），把真檔的數據一個個填進去：
  · 性質＝手工 → 填真檔的值；填不進去（型別不符／系統無此欄）→ **FAIL** 並寫原因
  · 性質＝公式 → **不填**。用真檔同列的輸入值跑**系統公式**，與真檔該格比對 → OK／DIFF
  · 性質＝下拉/來源 → 真檔的值是否落在系統允許的選項／來源表內 → IN／NOT-IN
  · 真檔該格空白 → EMPTY（不算 FAIL）

產出（四份，皆在 `00_HANDOFF/`）：
  · `IE_真檔填入對照.csv`  分頁|分區|道序|欄位名(系統)|性質|型別|檔1..檔6
  · `IE_缺欄清單.csv`      真檔有、系統沒有（真檔表頭 `col_of()` 對不到系統欄的）
  · `IE_系統多出清單.csv`  系統有、六份都沒資料
  （`IE_系統欄位清單.csv` 由 `ie_q7_sysfields.py` 產，本檔只讀）

★**兩邊落單的都指名列出，不靜默丟棄**（F-116）。
★真值一律過 `ie_baseline_extract.Masker`（鞋名／ART 代號化，**數值一格不改**）。

跑法：
    set ATLAS_DB=C:\\Users\\jim\\AppData\\Local\\Temp\\layout_sandbox_5010.db
    python tools\\ie_q7_fill.py --files 1            :: 只填檔1（可逐份推）
    python tools\\ie_q7_fill.py                      :: 六份全填
"""
import argparse
import csv
import io
import json
import os
import re
import sqlite3
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import openpyxl                                                  # noqa: E402
import database as db                                            # noqa: E402
import ie_baseline_cover as C                                    # noqa: E402
import ie_baseline_extract as E                                  # noqa: E402

HANDOFF = os.path.join(ROOT, '00_HANDOFF')
SYSLIST = os.path.join(HANDOFF, 'IE_系統欄位清單.csv')
OUT_FILL = os.path.join(HANDOFF, 'IE_真檔填入對照.csv')
OUT_MISS = os.path.join(HANDOFF, 'IE_缺欄清單.csv')
OUT_EXTRA = os.path.join(HANDOFF, 'IE_系統多出清單.csv')
CACHE = os.path.join(os.environ.get('TEMP', '.'), 'ie_q7_extract_cache.json')
# 萃取規則一改，快取就必須作廢 —— 不然下一輪會拿舊規則的結果當新結果（安靜地錯）。
CACHE_VER = 2

# ★公式比對容差：真檔存的是**四捨五入後**的顯示值（實得多為 2 位小數），
#   用嚴格相等比會把「只差在四捨五入」全部report成 DIFF —— 那樣 DIFF 數會蓋掉真差異。
#   ∴ 預設 0.005（＝2 位小數對得上就算 OK），差額一律照實印出，容差本身寫進 meta。
DEFAULT_TOL = 0.005


def num(v):
    """能當數字用就回 float，否則 None。**不猜**：文字數字（'1.5'）也認，純文字不認。"""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(',', '')
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def is_blank(v):
    return v is None or (isinstance(v, str) and not v.strip())


# ══ 真檔萃取：值 ＋ **對不到系統欄的表頭**（後者是「缺欄清單」的來源）════════════
def extract2(path):
    """回 (data, unmapped)。

    data     ＝ {(seg,zone): [ {系統欄名: 值}, … ]}（道序＝ list 順序，同 D-2 基準）
    unmapped ＝ [ (seg, zone, 分頁名, 表頭原文) ]  —— `col_of()` 對不到系統欄的表頭。
               ★`extract()` 會把這些**靜默丟掉**，缺欄清單要的正是它們（F-116）。
    """
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    data, unmapped, dropped = {}, [], []
    for sn in wb.sheetnames:
        z, known = C.zone_of(sn)
        if not known or z is None:
            continue
        ws = wb[sn]
        hrow, cols, lang = C.header_row(ws)
        if hrow is None:
            continue
        idx = {}
        for name, i in cols.items():
            c = E.col_of(name, z[1])
            if c is None:
                if str(name).strip():
                    unmapped.append((z[0], z[1], sn, str(name).strip()))
                continue
            if c not in idx:
                idx[c] = i
        key = idx.get('process_name', idx.get('part_name'))
        if key is None:
            continue
        width = max(idx.values()) + 1
        got = []
        for row in ws.iter_rows(min_row=hrow + 1, max_col=width, values_only=True):
            if len(row) <= key or row[key] is None or not str(row[key]).strip():
                continue
            rec = {c: (row[i] if i < len(row) else None) for c, i in idx.items()}
            rec.pop('seq', None)
            got.append(rec)
        # ★★續表頭列：真檔表頭是**多語數列**（越／英／中），`header_row()` 只認得英文那列，
        #   ∴ 其下的中文表頭列會被當成「道1」吃進來（實得：`allowance_pct='寬放率%'`、
        #   `machine_type='Tên máy…机器名稱'`）。不丟掉的話，那一列的每一格都會變成
        #   「型別不符」的假 FAIL，把真的 FAIL 蓋掉。
        #   判準（機械、不看字面內容）：**表頭正下方連續、且整列沒有任何一格是數字**的列。
        #   ★只丟**表頭正下方連續**那幾列 —— 中段的群組標題列（如某欄寫著外包廠名）
        #     不在此列，留著照實判 FAIL，不靜默丟（F-116）。
        #   ★丟掉幾列、丟掉什麼，逐列回報，不靜默。
        cut = 0
        while cut < len(got) and not any(num(v) is not None for v in got[cut].values()):
            cut += 1
        for rec in got[:cut]:
            dropped.append((z[0], z[1], sn, cut,
                            '｜'.join('%s=%s' % (k, str(v).replace('\n', '⏎')[:18])
                                      for k, v in sorted(rec.items()) if v is not None)))
        data.setdefault(z, []).extend(got[cut:])
    wb.close()
    return data, unmapped, dropped


def load_all(files, use_cache=True):
    """六份真檔的萃取結果（讀 xlsx 很慢 → 快取到 TEMP，可 --no-cache 強制重讀）。"""
    if use_cache and os.path.isfile(CACHE):
        raw = json.load(io.open(CACHE, encoding='utf-8'))
        if raw.get('files') == files and raw.get('ver') == CACHE_VER:
            out = {}
            for k, v in raw['data'].items():
                out[int(k)] = ({tuple(z.split('\t')): rows for z, rows in v['data'].items()},
                               [tuple(u) for u in v['unmapped']],
                               [tuple(x) for x in v.get('dropped', [])])
            return out
    out, dump = {}, {}
    for i, fn in enumerate(files, 1):
        d, u, dr = extract2(os.path.join(C.SRC, fn))
        out[i] = (d, u, dr)
        dump[str(i)] = {'data': {'\t'.join(z): rows for z, rows in d.items()},
                        'unmapped': [list(x) for x in u],
                        'dropped': [list(x) for x in dr]}
        print('  檔%d 萃取完成：分區 %d、道 %d、對不到系統欄的表頭 %d、丟掉的續表頭列 %d'
              % (i, len(d), sum(len(r) for r in d.values()), len(u), len(dr)))
    with io.open(CACHE, 'w', encoding='utf-8') as f:
        json.dump({'files': files, 'ver': CACHE_VER, 'data': dump},
                  f, ensure_ascii=False, default=str)
    return out


# ══ 系統側 ════════════════════════════════════════════════════════════════════
def load_syslist():
    rows = list(csv.DictReader(io.open(SYSLIST, encoding='utf-8-sig')))
    by_zone = OrderedDict()
    for r in rows:
        by_zone.setdefault((r['分頁'], r['分區']), []).append(r)
    return rows, by_zone


def allowed_values(conn):
    """下拉／來源欄的**系統允許值**，全部從真庫取，不硬編。"""
    out = {}
    try:
        out['machine_type'] = {str(r[0]).strip() for r in
                               conn.execute('SELECT name_zh FROM machine_type') if r[0]}
    except sqlite3.Error:
        pass
    try:
        out['eolr'] = {str(int(r[0])) for r in
                       conn.execute('SELECT DISTINCT eolr FROM model_ie_process '
                                    'WHERE eolr IS NOT NULL')}
    except sqlite3.Error:
        pass
    return out


def implied_eolr(data):
    """從真檔自身反推 EOLR（＝3600×理論人數÷標準時間），**不從檔名猜**。

    回 (eolr, 證據字串)。反推不出來 → (None, 原因)。
    """
    cand = {}
    for (seg, zone), rows in data.items():
        for r in rows:
            st, th = num(r.get('standard_time')), num(r.get('theory_operators'))
            if st and th:
                e = 3600.0 * th / st
                for target in (60.0, 120.0):
                    if abs(e - target) <= 0.5:
                        cand[target] = cand.get(target, 0) + 1
    if not cand:
        return None, '真檔無「標準時間＋理論人數」同時有值的列 → 無法反推'
    best = max(cand.items(), key=lambda kv: kv[1])
    return int(best[0]), '反推自真檔 %s（命中列數：%s）' % (
        '／'.join('%d=%d列' % (int(k), v) for k, v in sorted(cand.items())), best[1])


def verdict(col, meta, rec, seg, zone, eolr, allow, tol):
    """回 (判定字串, 類別)。類別 ∈ {OK, DIFF, FAIL, EMPTY, IN, NOT-IN, 值}。"""
    nature = meta['性質(手工/公式/下拉/來源)']
    typ = meta['型別']
    raw = rec.get(col) if rec is not None else None

    if nature == '公式':
        # ★★`theory_operators` ＝ `st / (3600 / eolr)`，它需要 `eolr` 這個輸入，
        #   而 `eolr` 的性質是**來源**、**六份真檔都沒有這一欄**（實得：260 格全 EMPTY）。
        #   ∴ 「用真檔同列的輸入值跑系統公式」在這一欄**做不到** → 判**未查**，不判 DIFF。
        #   ★先前版本用「反推 60/120」補這個輸入 —— 那是臆測；而且 eolr 若反推自
        #     `theory` 本身，比對就成了循環論證（永遠 OK），兩種做法都不算數。
        #   ★真檔該列**隱含**的 EOLR（＝3600×真檔理論人數÷系統算得標準時間）照實附上，
        #     供裁定用；它是觀測值，不是本檔採用的輸入。
        if col == 'theory_operators':
            realv = num(raw)
            if realv is None:
                return 'EMPTY', 'EMPTY'
            st = db.row_std(rec or {}, seg, zone)
            imp = (3600.0 * realv / st) if st else None
            return ('未查(缺輸入 eolr：真檔無此欄；真檔隱含 EOLR=%s)' % _fmt(imp)), '未查'
        # ★公式欄**不填**：用真檔同列輸入跑系統公式，與真檔該格比對。
        got = db.ie_row_derive(rec or {}, eolr, seg, zone)
        key = 'standard_time_calc' if col == 'standard_time' else col
        sysv = got.get(key)
        realv = num(raw)
        if sysv is None and realv is None:
            return 'EMPTY', 'EMPTY'
        if realv is None:
            return 'EMPTY(真檔空;系統算得 %s)' % _fmt(sysv), 'EMPTY'
        if sysv is None:
            return 'DIFF(系統算得=None;真檔=%s;差額=—系統算不出)' % _fmt(realv), 'DIFF'
        d = sysv - realv
        if abs(d) <= tol:
            return 'OK', 'OK'
        return 'DIFF(系統算得=%s;真檔=%s;差額=%s)' % (_fmt(sysv), _fmt(realv), _fmt(d)), 'DIFF'

    if is_blank(raw):
        return 'EMPTY', 'EMPTY'

    if nature in ('下拉', '來源'):
        opts = allow.get(col)
        val = str(raw).strip()
        if col == 'eolr':
            n = num(raw)
            val = str(int(n)) if n is not None and float(n).is_integer() else val
        if not opts:
            return 'FAIL(系統無可比對的選項/來源表)', 'FAIL'
        return ('IN' if val in opts else 'NOT-IN(真檔值=%s)' % val), ('IN' if val in opts else 'NOT-IN')

    # 性質＝手工 → 填真檔的值；填不進去才 FAIL
    if typ.startswith('(schema 無'):
        return 'FAIL(系統 schema 兩張表皆無此欄，值填不進去)', 'FAIL'
    if typ in ('REAL', 'INTEGER') and num(raw) is None:
        return 'FAIL(型別不符：系統 %s，真檔值為文字「%s」)' % (typ, str(raw).strip()[:40]), 'FAIL'
    if typ == 'INTEGER':
        n = num(raw)
        if not float(n).is_integer():
            return 'FAIL(型別不符：系統 INTEGER，真檔值 %s 有小數)' % _fmt(n), 'FAIL'
    return str(E.MASK(raw)), '值'


def _fmt(v):
    if v is None:
        return 'None'
    if isinstance(v, float):
        return ('%.6f' % v).rstrip('0').rstrip('.')
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
    ap.add_argument('--files', default='', help='只跑這幾份（逗號分隔的 1..6），預設全跑')
    ap.add_argument('--tol', type=float, default=DEFAULT_TOL)
    ap.add_argument('--no-cache', action='store_true')
    a = ap.parse_args()
    if not a.db or not os.path.isfile(a.db):
        sys.exit('FATAL: ATLAS_DB 不存在：%r' % a.db)

    conn = sqlite3.connect('file:' + a.db.replace('\\', '/') + '?mode=ro', uri=True)
    conn.execute('PRAGMA query_only = ON')
    allow = allowed_values(conn)

    files = sorted(os.listdir(C.SRC))
    want = [int(x) for x in a.files.split(',') if x.strip()] or list(range(1, len(files) + 1))
    E.MASK = E.Masker()                       # 全域共用一份映射（跨檔代號才穩定）

    print('── 萃取六份真檔（xlsx 慢，快取於 %s）' % CACHE)
    allf = load_all(files, use_cache=not a.no_cache)

    print('\n── 丟掉的「續表頭列」（多語表頭的第二/三列，逐列指名，不靜默）─────────')
    ndrop = 0
    for i in want:
        for seg, zone, sheet, cut, sample in allf[i][2]:
            print('  檔%d %s/%s（分頁 %s）：%s' % (i, seg, zone, sheet, sample[:150]))
            ndrop += 1
    print('  合計丟棄 %d 列' % ndrop)

    eolrs = {}
    for i in want:
        e, why = implied_eolr(allf[i][0])
        eolrs[i] = e
        # ★這個值**不參與任何判定**（theory_operators 已改判「未查」）。留著只是給人看
        #   「這份檔的多數列隱含哪個 EOLR」。判定若吃它，就是拿臆測當輸入。
        print('  檔%d 隱含 EOLR（僅供參考，不參與判定）= %s ／ %s' % (i, e, why))

    syslist, by_zone = load_syslist()
    cols_out = ['檔%d' % i for i in want]

    # ── ②逐格填入 ────────────────────────────────────────────────────────────
    stats = {i: {k: 0 for k in ('OK', 'DIFF', 'FAIL', 'EMPTY', 'IN', 'NOT-IN', '值', '未查')}
             for i in want}
    diffs, fails = [], []
    rows_out = []
    has_data = {}                                  # (分頁,分區,欄) → 有沒有任何一份填得出值

    for (seg, zone), metas in by_zone.items():
        ndao = max([len(allf[i][0].get((seg, zone), [])) for i in want] + [0])
        for si in range(1, ndao + 1):
            for meta in metas:
                col = meta['欄位名(系統)']
                line = [seg, zone, si, col, meta['性質(手工/公式/下拉/來源)'], meta['型別']]
                for i in want:
                    rows = allf[i][0].get((seg, zone), [])
                    rec = rows[si - 1] if si <= len(rows) else None
                    txt, kind = verdict(col, meta, rec, seg, zone, eolrs[i], allow, a.tol)
                    stats[i][kind] += 1
                    if kind not in ('EMPTY',):
                        has_data[(seg, zone, col)] = True
                    if kind == 'DIFF':
                        diffs.append([seg, zone, si, col, '檔%d' % i, txt])
                    if kind == 'FAIL':
                        fails.append([seg, zone, si, col, '檔%d' % i, txt])
                    line.append(txt)
                rows_out.append(line)

    with io.open(OUT_FILL, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '道序', '欄位名(系統)', '性質', '型別'] + cols_out)
        w.writerows(rows_out)

    # ── ③之一：真檔有、系統沒有 ──────────────────────────────────────────────
    miss = OrderedDict()
    for i in want:
        for seg, zone, sheet, name in allf[i][1]:
            miss.setdefault((seg, zone, name), OrderedDict())[('檔%d' % i, sheet)] = True
    with io.open(OUT_MISS, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '真檔表頭原文', '出現在哪幾份', '真檔分頁名'])
        for (seg, zone, name), who in miss.items():
            w.writerow([seg, zone, name,
                        '、'.join(sorted({k[0] for k in who})),
                        '、'.join(sorted({k[1] for k in who}))])

    # ── ③之二：系統有、六份都沒資料 ──────────────────────────────────────────
    extra = [r for r in syslist
             if not has_data.get((r['分頁'], r['分區'], r['欄位名(系統)']))]
    with io.open(OUT_EXTRA, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '欄位名(系統)', '性質', '型別', '來源參照'])
        for r in extra:
            w.writerow([r['分頁'], r['分區'], r['欄位名(系統)'],
                        r['性質(手工/公式/下拉/來源)'], r['型別'], r['來源參照']])

    # ── 明細（DIFF／FAIL 逐筆，供回報「不給總數了事」）────────────────────────
    for path, data, hdr in ((os.path.join(HANDOFF, 'IE_真檔填入對照_DIFF明細.csv'), diffs,
                             ['分頁', '分區', '道序', '欄位名(系統)', '哪一份', '系統算得/真檔值/差額']),
                            (os.path.join(HANDOFF, 'IE_真檔填入對照_FAIL明細.csv'), fails,
                             ['分頁', '分區', '道序', '欄位名(系統)', '哪一份', '原因'])):
        with io.open(path, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            w.writerow(hdr)
            w.writerows(data)

    print('\n✅ 產出 4+2 份')
    print('   IE_真檔填入對照.csv       %d 列（每列 %d 份判定）' % (len(rows_out), len(want)))
    print('   IE_缺欄清單.csv           %d 筆（真檔有、系統沒有）' % len(miss))
    print('   IE_系統多出清單.csv       %d 筆（系統有、六份都沒資料）' % len(extra))
    print('   DIFF 明細 %d 筆／FAIL 明細 %d 筆' % (len(diffs), len(fails)))
    print('\n── 每份總格數 / OK / DIFF / FAIL / EMPTY / NOT-IN ──────────────')
    for i in want:
        s = stats[i]
        tot = sum(s.values())
        print('  檔%d  總格數 %5d｜值(手工填入) %4d｜OK %4d｜DIFF %4d｜FAIL %4d｜EMPTY %5d｜IN %4d｜NOT-IN %4d｜未查 %4d'
              % (i, tot, s['值'], s['OK'], s['DIFF'], s['FAIL'], s['EMPTY'],
                 s['IN'], s['NOT-IN'], s['未查']))
    print('\n公式比對容差 tol=%s（差額≤容差算 OK；差額一律照實寫進格子）' % a.tol)
    conn.close()


if __name__ == '__main__':
    main()
