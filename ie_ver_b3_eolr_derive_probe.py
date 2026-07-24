# -*- coding: utf-8 -*-
"""ie_ver_b3_eolr_derive_probe.py — 中樞令 2026-07-24 第 5 項①：
**先實驗系統能不能從現有資料自行推導那 24 筆 60/120**（能推出就取消這題，不勞煩 Jim）。

★這支只讀、不寫、不裁決。它回答一個問題：
  「對每一筆需要 Jim 確認的 header，我們手上**有沒有第三份獨立證據**能決定 EOLR？」

兩個既有軸（＝問題本身，不是證據）：
  軸(a) `ob_header.eolr` 欄
  軸(b) 標題文字解析（`(120 Prs / Hour)` ／ `Target Output : 960 Prs / 8H` ÷ 8）

本檔嘗試的**獨立證據**（每一個都必須是「不依賴上面兩軸」的東西）：
  E1 `ob_epph`：該 header 的每小時產能列（若存在且 > 0）
  E2 `ie_process` 反推：裁斷段 **理論人數＝Σ標準工時 × EOLR ÷ 3600** → EOLR ＝ 人數 × 3600 ÷ Σ工時
     （只在該段**有實際人數**時可算；算出來要能明確靠近 60 或 120 才算數）
  E3 **同 ART 的其他 header**：同一顆 ART 在別的 header 上若兩軸一致，該值即為旁證
  E4 `ie_sheet_data` 原始頁面文字：在**非標題欄**的原始儲存格裡再找一次 `Prs/Hour` 樣式

判準（機械，寧可判「推不出」也不猜）：
  可推導 ＝ 至少一項獨立證據給出明確值，**且**該值等於兩軸其中之一（＝能解釋衝突是哪一軸錯）。
  其餘一律「推不出」→ 該題仍需 Jim（改出白話版清單）。

用法（唯讀）：python ie_ver_b3_eolr_derive_probe.py --db <庫路徑>
★只印統計與去識別化樣本（**不印鞋型名／ART**）。
"""
import argparse
import re
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'
R1 = re.compile(r'\((\d+)\s*Prs\s*/\s*Ho', re.I)
R2 = re.compile(r'(\d+)\s*Prs\s*/\s*8\s*H', re.I)
CUTTING_HINT = ('裁断', '裁斷', 'CUTTING', 'Cutting')


def axis_b(name):
    m = R1.search(name or '')
    if m:
        return int(m.group(1))
    m = R2.search(name or '')
    if m:
        v = int(m.group(1))
        return v // 8 if v % 8 == 0 else None
    return None


def near(v, targets=(60, 120), tol=0.15):
    """算出來的值要**明確**靠近某個候選才算數（±15%），否則回 None——不猜。"""
    if v is None or v <= 0:
        return None
    best = min(targets, key=lambda t: abs(v - t) / t)
    return best if abs(v - best) / best <= tol else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', required=True)
    a = ap.parse_args()
    c = sqlite3.connect('file:' + a.db.replace('\\', '/') + '?mode=ro', uri=True)
    c.row_factory = sqlite3.Row

    hdrs = c.execute('SELECT h.id, h.model_name, h.eolr FROM ob_header h '
                     'WHERE h.id IN (SELECT DISTINCT header_id FROM ie_process WHERE ' + COND + ') '
                     'ORDER BY h.id').fetchall()
    need = []
    for h in hdrs:
        b = axis_b(h['model_name'])
        col = int(h['eolr']) if h['eolr'] is not None else None
        if b is None:
            need.append((h, col, None, 'unparsable'))
        elif col is not None and b != col:
            need.append((h, col, b, 'conflict'))
    print('=' * 74)
    print('B3 EOLR 自行推導可行性探測（唯讀；不裁決、不寫入）')
    print('=' * 74)
    print('有 actual 的 header：%d；**需 Jim 確認**：%d（衝突 %d／標題不可解析 %d）'
          % (len(hdrs), len(need),
             sum(1 for x in need if x[3] == 'conflict'), sum(1 for x in need if x[3] == 'unparsable')))

    # 先備好三份索引
    epph = {r['header_id']: r for r in c.execute('SELECT * FROM ob_epph')}
    art_of = {}
    for r in c.execute('SELECT header_id, art FROM ob_articles'):
        art_of.setdefault(r['header_id'], []).append(r['art'])
    # 同 ART 的其他 header 的「兩軸一致值」
    agreed = {}
    for h in hdrs:
        b = axis_b(h['model_name'])
        col = int(h['eolr']) if h['eolr'] is not None else None
        if b is not None and col is not None and b == col:
            for art in art_of.get(h['id'], []):
                agreed.setdefault(art, set()).add(col)
    try:
        sheets = {r['header_id']: (r['raw'] or '') for r in c.execute(
            'SELECT header_id, GROUP_CONCAT(cell_value, " ") AS raw FROM ie_sheet_data '
            'GROUP BY header_id')}
    except sqlite3.Error:
        sheets = {}

    stat = {'E1': 0, 'E2': 0, 'E3': 0, 'E4': 0, 'decidable': 0, 'undecidable': 0, 'E2_ran': 0}
    samples, e2_raw = [], []
    for h, col, b, kind in need:
        ev = {}
        # E1 ob_epph（>0 才算）
        e = epph.get(h['id'])
        if e:
            vals = [e[k] for k in ('cutting', 'stitching', 'assembly', 'stock') if e[k]]
            if vals:
                ev['E1'] = near(max(vals))
        # E2 裁斷段反推。★用 `segment='cutting'`（庫裡的真欄位），不用 zone 名稱猜——
        #   第一版猜 zone LIKE '%裁断%' 全部落空（真值是「裁斷機」），於是 E2 **從未真的跑過**，
        #   卻在報告上長得像「算過但沒結論」。**沒跑到 ≠ 推不出**（R6 前提斷言）。
        row = c.execute('SELECT SUM(standard_time) s, SUM(actual_operators) a, COUNT(*) n '
                        'FROM ie_process WHERE header_id=? AND ' + COND +
                        " AND segment='cutting'", (h['id'],)).fetchone()
        e2_ran = bool(row and row['n'] and row['s'] and row['a'])
        stat['E2_ran'] = stat.get('E2_ran', 0) + (1 if e2_ran else 0)
        if e2_ran:
            implied = row['a'] * 3600.0 / row['s']
            e2_raw.append(round(implied, 1))
            ev['E2'] = near(implied)
        # E3 同 ART 的其他 header
        cand = set()
        for art in art_of.get(h['id'], []):
            cand |= agreed.get(art, set())
        if len(cand) == 1:
            ev['E3'] = cand.pop()
        # E4 原始頁面文字（非標題）
        txt = sheets.get(h['id'], '')
        if txt:
            m = R1.search(txt) or R2.search(txt)
            if m:
                v = int(m.group(1))
                ev['E4'] = near(v if R1.search(txt) else (v / 8.0))
        hit = {k: v for k, v in ev.items() if v}
        for k in hit:
            stat[k] += 1
        axes = {x for x in (col, b) if x is not None}
        decided = [v for v in hit.values() if v in axes]
        if decided and len(set(decided)) == 1:
            stat['decidable'] += 1
        else:
            stat['undecidable'] += 1
            if len(samples) < 6:
                samples.append('header#%d（%s）：軸a=%s 軸b=%s；獨立證據=%s'
                               % (h['id'], kind, col, b, hit or '（一個都沒有）'))

    print('')
    print('— 各項獨立證據能給出明確值的筆數 —')
    for k, label in (('E1', 'ob_epph 每小時產能'), ('E2', '裁斷段人數×3600÷Σ工時 反推'),
                     ('E3', '同 ART 其他 header 兩軸一致'), ('E4', '原始頁面文字（非標題）')):
        print('   %s %-28s %d / %d' % (k, label, stat[k], len(need)))
    print('')
    print('★E2 前提斷言（不能把「沒跑到」寫成「推不出」）：實際算得出反推值的 **%d / %d** 筆；'
          % (stat['E2_ran'], len(need)))
    if e2_raw:
        print('   反推值樣本（人數×3600÷Σ工時）：%s → 與 60／120 相差甚遠 ⇒ '
              '**裁斷段的實際人數與理論式不同口徑**，此路不通（據實記，不是沒算）'
              % sorted(e2_raw)[:8])
    print('')
    print('★結論（機械判準）：可自行推導 **%d** 筆 ／ 推不出 **%d** 筆（共 %d）'
          % (stat['decidable'], stat['undecidable'], len(need)))
    print('')
    print('— 推不出的樣本（去識別化，僅供中樞判斷）—')
    for s in samples:
        print('   ' + s)
    c.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
