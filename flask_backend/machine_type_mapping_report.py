#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
機種映射報告（R-129 machine-type 批）——既有 ie_process.machine 值 vs 新字典 machine_type。

用途：機種改二階字典(M020)後，把現場舊的「機器」自由文字欄(ie_process.machine)
逐一比對新字典，產出 matched / unmatched 兩清單，供 Jim 決定舊值如何歸位。

★鐵律：
  1. **唯讀**開啟 DB（sqlite `mode=ro`）——本報告只讀、絕不寫任何一格。
  2. **未命中不臆測對應**（工單明令）：unmatched 原樣列出，交 Jim 一次決定（JIM_QUESTIONS）。
  3. 只比對 distinct 值（省得逐列重覆）；同時比對 name_zh / name_vi / 「zh 含於值」/「vi 含於值」，
     並回報命中依據（match_basis），讓 Jim 能複核比對邏輯本身。

DB 來源：環境變數 ATLAS_DB（預設 flask_backend/data/atlas.db）。
  跑法：  set ATLAS_DB=<某個 DB 副本>  &  python flask_backend/machine_type_mapping_report.py
  隔離：  絕不碰 port 5000／正式庫；請指到**副本**。本腳本以唯讀開啟，額外一層保險。

cp950 坑：所有輸出 errors='replace'；本檔不呼叫 subprocess。
"""
import io
import os
import re
import sqlite3
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get('ATLAS_DB') or os.path.join(BASE, 'data', 'atlas.db')

# ie_process 製程段 → machine_type.segment（與 UI SEG_TO_MTSEG 一致；cutting 無機種字典）
SEG_TO_MTSEG = {'stitching': 'Stitching', 'assembly': 'Assembly', 'stf': 'Stockfitting'}


def _norm(s):
    """正規化：去頭尾、將換行/多重空白收斂成單一空白、小寫（拉丁字母用；中文不受影響）。"""
    if s is None:
        return ''
    return re.sub(r'\s+', ' ', str(s)).strip().lower()


def _ro_conn(path):
    """唯讀開啟——即使誤下 UPDATE 也會被 SQLite 擋掉（額外保險）。"""
    uri = 'file:' + path.replace('\\', '/') + '?mode=ro'
    return sqlite3.connect(uri, uri=True)


def load_dictionary(conn):
    """回傳 machine_type 全表 + 幾個正規化索引，供比對。"""
    rows = conn.execute(
        'SELECT segment, seq, name_zh, name_vi FROM machine_type ORDER BY segment, seq'
    ).fetchall()
    dic = []
    for seg, seq, zh, vi in rows:
        dic.append({'segment': seg, 'seq': seq, 'name_zh': zh, 'name_vi': vi,
                    'nzh': _norm(zh), 'nvi': _norm(vi)})
    return dic


def candidates_for(value, dic, seg_hint=None):
    """回傳 (basis_str, [候選 dict 列])。無命中 → (None, [])。

    比對順序（保守，第一個有命中的 basis 即定案）：
      1. 正規化後 == name_vi
      2. 正規化後 == name_zh
      3. name_vi 正規化後為值的子字串（處理「Máy X\\n中文」混語值）
      4. name_zh 出現在原值中（中文子字串）
    seg_hint 提供且該 basis 有同段候選時 → 只取同段候選（避免跨段誤配）；否則回全部候選。
    ★不在此處挑「贏家」：把全部候選原樣帶出，由呼叫端判斷唯一/歧義（1-to-many 不臆測）。
    """
    nv = _norm(value)
    raw = str(value or '')
    for basis, pred in (
        ('name_vi=', lambda d: d['nvi'] and d['nvi'] == nv),
        ('name_zh=', lambda d: d['nzh'] and d['nzh'] == nv),
        ('name_vi⊂value', lambda d: d['nvi'] and d['nvi'] in nv),
        ('name_zh⊂value', lambda d: d['name_zh'] and d['name_zh'] in raw),
    ):
        hits = [d for d in dic if pred(d)]
        if hits:
            if seg_hint:
                same = [d for d in hits if d['segment'] == seg_hint]
                if same:
                    return basis, same
                return basis + ' (cross-seg!)', hits
            return basis, hits
    return None, []


def _fmt(d):
    return f"{d['segment']}#{d['seq']} {d['name_zh']}｜{d['name_vi']}"


def build_report(conn):
    dic = load_dictionary(conn)
    # 每個 distinct machine 值 → 出現列數 + 其所屬 segment 集合（給 seg_hint）
    rows = conn.execute(
        "SELECT machine, segment, COUNT(*) FROM ie_process "
        "WHERE machine IS NOT NULL AND TRIM(machine)!='' "
        "GROUP BY machine, segment"
    ).fetchall()
    agg = {}  # value -> {'count':int, 'segs':set}
    for mac, seg, n in rows:
        d = agg.setdefault(mac, {'count': 0, 'segs': set()})
        d['count'] += n
        d['segs'].add(seg)

    matched, ambiguous, unmatched = [], [], []
    for value, info in sorted(agg.items(), key=lambda kv: -kv[1]['count']):
        seg_hint = None
        if len(info['segs']) == 1:  # 只出現在單一段 → 用該段當 hint
            seg_hint = SEG_TO_MTSEG.get(next(iter(info['segs'])))
        basis, hits = candidates_for(value, dic, seg_hint)
        rec = {'value': value, 'count': info['count'], 'segs': sorted(info['segs'])}
        if not hits:
            unmatched.append(rec)
            continue
        # 歧義判準＝候選的 distinct name_zh 數：>1 個不同中文機種 → 1-to-many，交 Jim，不臆測挑一個
        distinct_zh = {d['name_zh'] for d in hits}
        rec['basis'] = basis
        if len(distinct_zh) == 1:
            rec['mapped_to'] = _fmt(hits[0])
            matched.append(rec)
        else:
            rec['candidates'] = [_fmt(d) for d in hits]
            ambiguous.append(rec)
    return dic, matched, ambiguous, unmatched


def main():
    if not os.path.exists(DB):
        print(f"[report] DB 不存在：{DB}")
        print("[report] 請以 ATLAS_DB 指到一個 DB 副本後重跑。")
        return 2
    conn = _ro_conn(DB)
    try:
        # 前置斷言：字典表真的在（否則報告無意義）
        has = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='machine_type'").fetchone()
        if not has:
            print(f"[report] 此 DB 尚無 machine_type 表（未跑 M020）：{DB}")
            return 3
        dic, matched, ambiguous, unmatched = build_report(conn)
    finally:
        conn.close()

    total = len(matched) + len(ambiguous) + len(unmatched)
    print("=" * 72)
    print(f"機種映射報告   DB={DB}")
    print(f"字典 machine_type 列數 = {len(dic)}（Stitching/Assembly/Stockfitting）")
    print(f"既有 ie_process.machine distinct 值 = {total}  → "
          f"matched={len(matched)}  ambiguous={len(ambiguous)}  unmatched={len(unmatched)}")
    print("=" * 72)
    print("\n── MATCHED（唯一命中：候選僅 1 個中文機種；命中依據附後供複核）──")
    if not matched:
        print("  （無）")
    for r in matched:
        print(f"  [{r['count']:>4}列] {r['value']!r}  →  {r['mapped_to']}   〔{r['basis']}〕")
    print("\n── AMBIGUOUS（1-to-many：同名對到多個不同中文機種 → ★不臆測，交 Jim 挑）──")
    if not ambiguous:
        print("  （無）")
    for r in ambiguous:
        print(f"  [{r['count']:>4}列] {r['value']!r}   段={r['segs']}   〔{r['basis']}〕")
        for c in r['candidates']:
            print(f"           候選→ {c}")
    print("\n── UNMATCHED（未對到；★不臆測對應，列入 JIM_QUESTIONS 一次問完）──")
    if not unmatched:
        print("  （無）")
    for r in unmatched:
        print(f"  [{r['count']:>4}列] {r['value']!r}   段={r['segs']}")
    print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
