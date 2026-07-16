# -*- coding: utf-8 -*-
"""
J-04 FOB 挖掘 — 可重跑驗證腳本（稽核 A3/A4 要求）

四段，全部真跑真斷言：
  ①  R14 動手『之前』取來源指紋（sha256+size+mtime）  → 零損失基準
  ②  全域 FOB 掃描：所有原始檔 / 所有 sheet / 所有格
  ③  側算驗證：逐列獨立重算 vs 表內實得（A/B/C/D 四式）
  ④  紅向實證：故意竄改推導式 → 斷言必須變紅（證明 ③ 不是永遠綠燈）
  ⑤  R14 收工後再取指紋 → 與 ① 逐位元比對（證明本腳本零寫入）

真名安全：C1–C5 含鞋型真名 → 一律遮罩；本腳本不印任何鞋型名/料號。
唯讀保證：openpyxl read_only=True + data_only=True，不開寫連線。

用法：  python tools/j04_fob_verify.py
退出碼：0 = 全部斷言通過；1 = 任一斷言紅
"""
import sys, os, glob, hashlib

sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # R7：129 是 cp950

import openpyxl

SRC_DIRS = [
    r"C:\smartpn-atlas-core\data\source_files\廠務編制",
    r"C:\smartpn-atlas-core\data\source_files\IE編製",
]
MAIN_SRC = os.path.join(SRC_DIRS[0], "2026年6月份廠務组织編制 20260524.xlsx")

QUOTE_EOLR = 180.6   # 01.2024 R20C21 表頭「报价(EOLR : 180.6 双)」載明
TOL = 0.001

PASS, FAIL = [], []


def check(name, cond, got=""):
    (PASS if cond else FAIL).append(name)
    print(f"  {'✅' if cond else '❌'} {name}" + (f" — 實得 {got}" if got else ""))
    return cond


def fingerprint(path):
    """R14：動手之前取的指紋才算數。"""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    st = os.stat(path)
    return {'sha256': h.hexdigest(), 'size': st.st_size, 'mtime': st.st_mtime}


def num(row, ci):
    v = row[ci - 1] if ci - 1 < len(row) else None
    return v if isinstance(v, (int, float)) else None


# ── ① R14 動手之前取指紋 ───────────────────────────────────────────────
print("=" * 70)
print("① R14 零損失基準：動手『之前』取來源指紋")
print("=" * 70)
BEFORE = {}
for d in SRC_DIRS:
    for f in sorted(glob.glob(os.path.join(d, "*.xlsx"))):
        BEFORE[f] = fingerprint(f)
print(f"  取得 {len(BEFORE)} 個原始檔指紋（動手前）")
print(f"  主檔 sha256[:16] = {BEFORE[MAIN_SRC]['sha256'][:16]}  size={BEFORE[MAIN_SRC]['size']}")

# ── ② 全域 FOB 掃描 ───────────────────────────────────────────────────
print("\n" + "=" * 70)
print("② 全域 FOB 掃描（所有原始檔 / 所有 sheet / 所有格）")
print("=" * 70)
fob_hits, files_scanned, cells_scanned = [], 0, 0
for path in BEFORE:
    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except Exception as e:
        print(f"  [SKIP] {os.path.basename(path)}: {e}")
        continue
    files_scanned += 1
    for sn in wb.sheetnames:
        for ri, row in enumerate(wb[sn].iter_rows(values_only=True), start=1):
            for ci, v in enumerate(row, start=1):
                if v is None:
                    continue
                cells_scanned += 1
                if 'fob' in str(v).lower():
                    fob_hits.append((os.path.basename(path), sn, ri, ci))
    wb.close()
print(f"  掃過 {files_scanned} 檔、{cells_scanned:,} 個非空格")
check("②-1 全部原始檔中 'fob' 命中數 == 0（中樞線索被真資料推翻）",
      len(fob_hits) == 0, f"{len(fob_hits)} 命中")

wb = openpyxl.load_workbook(MAIN_SRC, data_only=True, read_only=True)
q_sheets = []
for sn in wb.sheetnames:
    hit = False
    for row in wb[sn].iter_rows(min_row=1, max_row=min(wb[sn].max_row, 60), values_only=True):
        for v in row:
            if v and ('报价' in str(v) or '報價' in str(v) or 'stitching' in str(v).lower()):
                hit = True
                break
        if hit:
            break
    if hit:
        q_sheets.append(sn)
print(f"  含報價區塊的 sheet：{q_sheets}")
check("②-2 報價區塊只在 01.2024 + 工時評估（2026 各月 sheet 皆無）",
      set(q_sheets) == {'01.2024', '工時評估'}, str(q_sheets))
check("②-3 目標 sheet 6.2026 不含報價區塊（線索指錯處）",
      '6.2026' not in q_sheets)

# ── ③ 側算驗證 ────────────────────────────────────────────────────────
print("\n" + "=" * 70)
print("③ 側算驗證：逐列獨立重算 vs 表內實得（容差 0.001）")
print("=" * 70)


def side_calc(mutate=None):
    """回傳 {式: [ok, bad]}。mutate=竄改哪一式（紅向實證用）。"""
    ws = wb["01.2024"]
    r = {k: [0, 0] for k in 'ABCD'}
    for row in ws.iter_rows(min_row=23, max_row=32, values_only=True):
        c21, c22, c23, c24 = (num(row, c) for c in (21, 22, 23, 24))
        c28 = num(row, 28)
        c29, c30, c31, c32, c33 = (num(row, c) for c in (29, 30, 31, 32, 33))
        c35, c36, c37 = (num(row, c) for c in (35, 36, 37))
        c11, c16, c17, c18 = num(row, 11), num(row, 16), num(row, 17), num(row, 18)
        if None in (c21, c22, c23, c24):
            continue

        def cmp(k, actual, calc):
            if actual is None or calc is None:
                return
            r[k][0 if abs(actual - calc) < TOL else 1] += 1

        eolr = QUOTE_EOLR * 2 if mutate == 'B' else QUOTE_EOLR   # 竄改：EOLR 基數
        off = 1.0 if mutate == 'D' else 0.0                      # 竄改：差異式偏移
        sgn = -1 if mutate == 'A' else 1                         # 竄改：合計符號

        cmp('A', c24, sgn * (c21 + c22 + c23))
        if c28:
            cmp('B', c29, c21 * (c28 / eolr))
            cmp('B', c30, c22 * (c28 / eolr))
            cmp('B', c31, c23 * (c28 / eolr))
        cmp('C', c32, (c29 or 0) + (c30 or 0) + (c31 or 0))
        cmp('D', c35, (c32 or 0) - ((c11 or 0) + (c16 or 0) + (c17 or 0)) + off)
        cmp('D', c36, (c33 or 0) - (c18 or 0) + off)
        cmp('D', c37, (c35 or 0) + (c36 or 0) + off)
    return r


base = side_calc()
tot_ok = sum(v[0] for v in base.values())
tot_bad = sum(v[1] for v in base.values())
for k, label in [('A', '报价LC_CSA = Cut+Stitching+Assembly'),
                 ('B', '換算 = 报价 × (IE_EOLR ÷ 报价EOLR)'),
                 ('C', '換算LC_CSA = 換算三段之和'),
                 ('D', '差異鏈（CSA / Stockfitting / C2B）')]:
    ok, bad = base[k]
    check(f"③-{k} {label}", bad == 0 and ok > 0, f"{ok}✅/{bad}❌")
check("③-總 側算全中、0 式不符", tot_bad == 0 and tot_ok == 80, f"{tot_ok}✅/{tot_bad}❌")

# ── ④ 紅向實證 ────────────────────────────────────────────────────────
print("\n" + "=" * 70)
print("④ 紅向實證：竄改推導式 → 斷言必須變紅（證明 ③ 不是永遠綠燈）")
print("=" * 70)
for mut, key, desc in [('A', 'A', '合計式符號翻負'),
                       ('B', 'B', 'EOLR 基數 ×2（180.6→361.2）'),
                       ('D', 'D', '差異式 +1.0 偏移')]:
    m = side_calc(mutate=mut)
    ok, bad = m[key]
    check(f"④-{mut} 竄改「{desc}」→ {key} 式變紅", bad > 0, f"{ok}✅/{bad}❌（竄改後）")
check("④-對照 未竄改時同一組斷言全綠（無假陽性）", tot_bad == 0, f"{tot_ok}✅/{tot_bad}❌")
wb.close()

# ── ⑤ R14 收工後指紋比對 ──────────────────────────────────────────────
print("\n" + "=" * 70)
print("⑤ R14 零損失：收工後再取指紋，與①動手前逐位元比對")
print("=" * 70)
changed, wal = [], []
for f, before in BEFORE.items():
    after = fingerprint(f)
    if after['sha256'] != before['sha256'] or after['mtime'] != before['mtime']:
        changed.append(os.path.basename(f))
for d in SRC_DIRS:
    wal += [os.path.basename(p) for p in glob.glob(os.path.join(d, "~$*"))]
check("⑤-1 全部原始檔 sha256 + mtime 與動手前完全相同（零寫入）",
      not changed, f"{len(BEFORE)} 檔全同" if not changed else f"變動：{changed}")
check("⑤-2 無 Excel 鎖檔 ~$ 殘留（＝真的沒開寫連線）", not wal, str(wal))
print(f"  主檔 sha256[:16] 前 {BEFORE[MAIN_SRC]['sha256'][:16]} → 後 {fingerprint(MAIN_SRC)['sha256'][:16]}")

# ── 總結 ──────────────────────────────────────────────────────────────
print("\n" + "=" * 70)
print(f"  j04_fob_verify: {len(PASS)}/{len(PASS) + len(FAIL)} → "
      + ("✅ ALL GREEN" if not FAIL else f"❌ {len(FAIL)} FAIL"))
for f in FAIL:
    print(f"    ❌ {f}")
print("=" * 70)
sys.exit(0 if not FAIL else 1)
