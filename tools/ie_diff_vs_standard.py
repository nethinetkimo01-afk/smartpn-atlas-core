# -*- coding: utf-8 -*-
r"""Q6：`IE_標準格式.csv` vs 系統，逐分區逐欄 diff。**只查不改。**

出口：**零差異**。

★★**diff 不得有映射**（F-162 第 4 條，中樞犯過的錯之一）：
  本檔**沒有任何欄名對照表**。兩邊的欄名逐字比對，不同就是不同。
  加映射等於「先喬答案」——喬完之後 diff 永遠是零，而系統跟基準其實對不上。
  F-169 收斂之後兩邊本來就同名（`note`／`machine_type`），∴ 也不需要映射。
  ★這一點可以機械驗：本檔全文不得出現 `ALIAS`／`MAPPING` 之類的字（守衛在測它）。

★系統這一側「有哪些欄」＝ 三個來源的聯集，逐一都有出處，不是憑印象湊的：
  ① `get_zone_cols()`      —— 資料欄（畫面上可填/可看的欄）
  ② `ie_row_derive()`      —— 衍生欄（讀取時算、不落庫：標時／生産目標／理論人數
                                ＋ Q5 後追加的三個機器公式欄）
  ③ `post_fields_of()`     —— post 工序欄群（每組三欄：`_std`／`_theory`／`_actual`，M037 後）
  ④ `seq`                  —— **渲染層即時算的列序**（中樞 1-3 裁），不是資料欄；
                                標準格式把它列成一欄，∴ 這裡要當成「系統有」才不會變成假差異。

用法：
  python tools/ie_diff_vs_standard.py            # 印摘要，有差異則 exit 1
  python tools/ie_diff_vs_standard.py --verbose  # 逐欄列出
"""
import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import database as db  # noqa: E402

STD = os.path.join(ROOT, '00_HANDOFF', 'IE_標準格式.csv')

# 渲染層產生、不落資料欄的欄（中樞 1-3 裁）。這是**規則**不是對照表。
#   ★**兩邊都扣掉**：系統每個分區都會畫序號欄，而標準格式只在部分分區列了它
#   （水蜘蛛／移印／折边 就沒有）。只扣一邊會憑空生出差異，而那個差異
#   不對應任何要做的事 —— 序號早已裁定「即時算、不落資料欄」，兩邊都不該算它。
RENDERED = {'seq'}

# 衍生欄 → 它需要哪些源頭欄。**源頭欄在這個分區才算這個分區有這個衍生欄。**
#   出處：`ie_row_derive()`／`machine_derive()` 的算式，逐條對應，不是猜的。
DERIVED_REQUIRES = {
    'production_target': ('standard_time',),      # 3600 ÷ 標時
    'theory_operators': ('standard_time',),       # 標時 ÷ (3600÷eolr)
    'bobbin_change_time': ('pairs_per_bobbin',),  # 32 ÷ 雙每次
    'total_machine_time': ('pairs_per_bobbin', 'clamp_change_time', 'machine_time'),
    'machine_efficiency': ('machine_cut_time',),  # ATOM；電腦針車走下面那條
}


def standard_cols():
    with open(STD, 'rb') as f:
        raw = f.read().decode('utf-8-sig')
    rows = list(csv.reader(io.StringIO(raw)))[1:]
    out = {}
    for r in rows:
        out.setdefault((r[0], r[1]), []).append(r[4])
    return out


def system_cols(seg, zone):
    """系統這一側該分區提供的欄名集合。回 (cols, 來源說明)。"""
    data = db.get_zone_cols(seg, zone)
    if data is None:
        return None, 'get_zone_cols 回 None（D-1 未知分區 fail-loud）'
    cols = set(data)
    # ② 衍生欄。★`ie_row_derive()` **一律回全部衍生鍵**（值可能是 None）——
    #   那是它對呼叫端的契約，不能改。但「這個分區的畫面上有沒有這一欄」
    #   是另一回事：判準 ＝ **它的輸入欄在不在這個分區**。
    #   第一版直接把回傳的鍵全算成「系統有」，結果每個分區都憑空多出三個機器欄
    #   （diff 實得多欄 102）—— 那是**假差異**，而且是我自己造的。
    #   ★不是把 diff 調鬆去遷就實作：判準從「函式回了什麼鍵」換成
    #     「這個分區的源頭欄有沒有」，那是更嚴的條件，也是畫面真正的行為。
    for out_col, inputs in DERIVED_REQUIRES.items():
        if all(c in cols for c in inputs):
            cols.add(out_col)
    # ③ post 欄群
    ztype = db.zone_type_of(seg, zone)
    for key in (db.post_fields_of(ztype) or []):
        for suffix in ('_std', '_theory', '_actual'):   # ★M037 後的欄名（標準格式為準）
            cols.add(f'post_{key}{suffix}' if not key.startswith('post_') else key + suffix)
    # 電腦針車的效率走總共時間那條（ATOM 走機器切割時間，已在上面）
    if 'total_machine_time' in cols:
        cols.add('machine_efficiency')
    return cols, 'get_zone_cols ∪ 衍生欄(源頭欄在才算) ∪ post_fields_of'


def main():
    verbose = '--verbose' in sys.argv
    std = standard_cols()
    print('=' * 78)
    print('Q6 · IE_標準格式.csv vs 系統  逐分區逐欄 diff（零映射）')
    print('=' * 78)
    print(f'基準：{STD}')
    print(f'分區數 {len(std)}｜基準欄數合計 {sum(len(v) for v in std.values())}')
    print()
    miss_total = extra_total = 0
    bad = []
    for key in sorted(std):
        # ★渲染欄兩邊都扣（見 RENDERED 的說明）
        want = [c for c in dict.fromkeys(std[key]) if c not in RENDERED]
        got, how = system_cols(*key)
        if got is None:
            bad.append((key, '系統沒有這個分區', want, []))
            miss_total += len(want)
            continue
        missing = [c for c in want if c not in got]      # 基準有、系統沒有
        extra = sorted(c for c in got if c not in want)  # 系統有、基準沒有
        miss_total += len(missing)
        extra_total += len(extra)
        flag = '✅' if not missing and not extra else '❌'
        if verbose or missing or extra:
            print(f'{flag} {key[0]:10s}/{key[1]:8s} 基準 {len(want):3d} 欄')
            if missing:
                print(f'      基準有、系統沒有 ({len(missing)}): {missing}')
            if extra:
                print(f'      系統有、基準沒有 ({len(extra)}): {extra}')
    print()
    print('=' * 78)
    print(f'  ★缺欄合計 {miss_total}｜多欄合計 {extra_total}'
          f'｜{"✅ 零差異" if miss_total == extra_total == 0 else "❌ 未歸零"}')
    print('=' * 78)
    return 0 if (miss_total == extra_total == 0 and not bad) else 1


if __name__ == '__main__':
    sys.exit(main())
