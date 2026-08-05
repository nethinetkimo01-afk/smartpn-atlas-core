# BIANZHI_SYS_ASIS —— 編制表【系統現況】實查（F-112 第②步）

> **主** ＝ `00_HANDOFF/BIANZHI_BLOCKS.md`（Jim 定的 14 區塊結構）
> **輔** ＝ Jim 原檔（**只用來檢查有無遺漏，不得拿來改結構**）
> **本檔 ＝ 系統現況**。中樞據此產差異表，Jim 確認後才寫規格書、才恢復開發。
>
> ★**只查不改**：本輪程式碼**零變更**，機械複驗
> `git status --porcelain -- '*.py' '*.html' '*.js' '*.sql'` → **無輸出**。
> （手上未完成的 F-104-b 已 `git stash` 保留，不在工作區。）
>
> ★**死規則遵循聲明**：公式欄一律抄**程式碼裡的實際算法**（不是註解）；
> 取值欄寫**來源參照**；查不到的標「**未查**」——
> **「未查」不等於「沒有」**（F-032），本檔不把任何一列寫成「系統沒有」除非附了搜尋輸出。

---

## 零、實查方法與覆蓋率（先講清楚，避免把「未查」讀成「沒有」）

| 項 | 內容 |
|---|---|
| 查法 | `git grep` 定位 → 讀該函式**實際運算式** → 需要真庫數字時對 129 真形狀複本**唯讀**查詢 |
| 已覆蓋 | **區塊 0（上區塊左/右）**、**區塊 1（CSA 主表）** 的欄位鏈，以及單位清單、月度參數的來源 |
| **未覆蓋（標未查）** | **區塊 2–11（10 個單位）的逐欄**、**勾選表逐欄**、**DS-04 明細逐欄** —— 見 §五，附未覆蓋的理由與下一棒的入口 |
| 為什麼沒做完 | 本輪 context 已近上限。**寧可標未查，不憑註解或印象填**（F-093③／死規則 4）|

---

## 一、區塊 1 · CSA 主表（**唯一從 IE 表算出來的區塊**）

**入口**：`flask_backend/database.py::get_bianzhi_detail(month)`
**畫面**：`bianche.html`（渲染 `r.cutting` / `r.stitching` / `r.assembly` …）

| Jim 欄 | 欄位名 | 手工/公式/來源 | **公式原文（程式碼實際算法）** | 來源參照 | 資料表欄名 | 真庫實得 |
|---|---|---|---|---|---|---|
| A | LEAN | 取值 | 由 `lean` 分組；`lean_major = _lean_major(lean)` | `lean_eolr_settings.lean`（`WHERE month=?`）| `lean_eolr_settings` | 未查（筆數）|
| B | 鞋型(含 ART) | 取值 | `'model_name': model, 'arts': ','.join(arts)` | Model 層合併群組（`model_merge_groups`）| `model.display_name` / `ob_articles.art` | 未查 |
| — | EOLR | 取值 | `eolr_map.get(lean, 120)` | `lean_eolr_settings.eolr` | 同上 | **預設 120** |
| F | 訂單 | **未查** | 本輪未定位到「組層 SUM(G)」的實作 | — | — | **未查** |
| G | 數量 | 取值 | `qty = g['qty']` | DS-04 orders（**取數鍵已改 Model**，中樞令 2026-07-24）| `ds04_orders` | 未查 |
| **H** | **裁斷** | **取值** | `cut, stch, asm = mvals['cutting'], mvals['stitching'], mvals['assembly']`　`mvals ← _model_mp_for(mp_map, art)`　`mp_map ← _model_mp_map(conn)` | ★**`model.cutting_mp`（M026/M027 層，manager 人填）** | `model.cutting_mp` | ★見下「重大實得」|
| **I** | **針車** | 同上 | 同上 | `model.stitching_mp` | 同上 | 同上 |
| **J** | **成型** | 同上 | 同上 | `model.assembly_mp` | 同上 | 同上 |
| — | 外包歸零 | 公式 | `if is_outsource: cut = 0.0 if cut is not None else None`（stch 同）| — | `ds04_orders.is_outsource` | 未查 |
| K | 协理给 | **手工** | `xie = (xie_map.get(legacy_key, 0) or 0) if legacy_key else 0` | 手填表 | `bianzhi_*_manual`（欄名未查）| 未查 |
| **L** | **合計** | **公式** | `k = round(cut + stch + asm + (xie or 0), 1)` | 本列 H+I+J+K | — | — |
| M | 編制 | **手工** | `bz = manual_map.get(legacy_key)`；**未填時** `bz = k`（預設帶入計算值）| 手填表 | 同上 | 未查 |
| N | 組計 | **未查** | 本輪未定位到 LEAN 層 `SUM(M)` 的實作 | — | — | **未查** |
| O | 上月實際 | **未查** | 未定位 | — | — | **未查** |
| P | LEAN 上月合計 | **未查** | 未定位 | — | — | **未查** |
| **Q** | 同材共裁·自动裁断·折边 | **取值** | `p_ext = round(sum(moved_p.get(a, 0) for a in arts), 1)` | `_moved_actual_by_art_zone(conn, month)` ＝ **勾選表外移** | `allocation_item`（欄名未查）| 未查 |
| **R** | 电脑针车 | 取值 | `q_ext = round(sum(moved_q.get(a, 0) for a in arts), 1)` | 同上 | 同上 | 未查 |
| **S** | 大底课 | 取值 | `r_ext = round(sum(moved_r.get(a, 0) for a in arts), 1)` | 同上 | 同上 | 未查 |
| **T** | **C2B** | **公式** | `c2b = round((k or 0) + p_ext + q_ext + r_ext, 1) if k is not None else None`　（原始碼註解逐字：`# T=L+Q+R+S`）| 本列 L+Q+R+S | — | — |

★**欄位名對照的注意**：程式碼的 `p_ext / q_ext / r_ext` 對應 Jim 的 **Q / R / S** 三欄
（命名偏移一格），**不是** Jim 的 P 欄。逐欄對帳時容易誤讀。

### ★★區塊 1 的重大實得：**H/I/J 三欄與 IE 表【零連動】**

取數鏈逐層實得（`grep` 逐跳，非推測）：

```
bianche.html 渲染 r.cutting
  ← get_bianzhi_detail 的 'cutting': cut
  ← mvals['cutting']  ←  _model_mp_for(mp_map, art)
  ← mp_map = _model_mp_map(conn)
  ← SQL: SELECT … m.cutting_mp … FROM ob_articles oa JOIN model m ON m.id = oa.model_id
```

而 `set_model_mp()` 的 docstring 逐字：「設 Model 的**四段** MP（**源頭欄，manager 人填**）」。

∴ **編制表主表的裁斷／針車／成型三欄讀的是「人填的數字」，不是 IE 算出來的。**
`grep -n "UPDATE model SET\|INSERT INTO model ("` 實得：寫這三欄的路徑只有
`create_model()` 與 `set_model_mp()`，**兩者都是 manager 手填**，
**沒有任何路徑把 IE 的結果自動寫進去**。

★這與編制表線 `PENDING_RULINGS.md` 的 **PR-004** 是同一件事（該線已回報、中樞令「先不要改」）。
本檔**只記錄現況**，未改一行。

★另有 `cutting_legacy / stitching_legacy / assembly_legacy` 三個對帳欄
（原始碼註解逐字：「舊算法（從 ie_process 推）——保留對帳用，**不再是顯示值**」）。

---

## 二、區塊 0 · 上區塊

**入口**：`flask_backend/database.py::get_bianzhi_summary(month)`

### 2-1 左區（單位別直間工）

| Jim 欄 | 欄位名 | 手工/公式/來源 | 程式碼實際鍵 | 來源參照 | 真庫實得 |
|---|---|---|---|---|---|
| A | 單位 | 取值 | `unit` | ★**硬編清單**，見 §四 | 12 個 |
| C | 直工 上月 | 未查（公式未定位）| `direct_last` | — | 未查 |
| D | 直工 本月 | 未查 | `direct_this` | — | 未查 |
| E | 間工 上月 | 手工 | `indirect_last` | `bianzhi_unit_manual`（`SELECT unit, field, value … WHERE month=?`）| 未查 |
| F | 間工 本月 | 手工 | `indirect_this` | 同上 | 未查 |
| G | 直間比 上月 | 公式 | `ratio_last` | — | 未查 |
| H | 直間比 本月 | 公式 | `ratio_this` | — | 未查 |
| — | C2B 合計列 | 公式 | `is_subtotal: True` 的那一列 | — | 未查 |
| — | 總合計列 | 公式 | `is_total: True` 的那一列（`ratio_last/this` 皆 `None`）| — | 未查 |

### 2-2 右區（效率 11 欄）

**實得的鍵**：`direct_planned`、`working_hours`、`unit_status`、
`units_total = len(TRACKED_UNITS)`、`units_with_data`、`units_missing`。

★**與 Jim 的 11 欄對不上**：本輪只在 `get_bianzhi_summary` 找到上列六個鍵，
**未定位到**「本月進度表總量／平均 LC／预计总工时／预计效率／实际效率」等運算式。
∴ 效率 11 欄**逐欄標「未查」**，不宣稱系統沒有（F-032）。
**下一棒入口**：`get_bianzhi_summary` 的後半段與 `bianche.html` 的 `MONTH_LABELS`。

★**已知常數爭議**：效率公式裡的 `233`（`LC÷233×總量`）在帳上仍是 `J-F070-1` **待 Jim 答**。

---

## 三、區塊 2–11（10 個單位）—— **本輪未查，逐塊列出入口**

| # | 區塊 | 狀態 | 下一棒入口 |
|---|---|---|---|
| 2 | 大底課 | **未查** | `get_bianche_dept(dept, month)` |
| 3 | 自動化 | **未查** | 同上 |
| 4 | 電腦針車 | **未查** | 同上 |
| 5 | 印刷高周波 | **未查** | 同上 |
| 6 | RB | **未查** | 同上 |
| 7 | QC／品管 | **未查** | 同上 |
| 8 | 品包 | **未查** | 同上 |
| 9 | 設備工程 | **未查** | 同上 |
| 10 | 副總室 | **未查** | 同上 |
| 11 | 現場技轉/KTHT | **未查** | 同上 |

★Jim 標「未查清」的 **K 欄**（自動化 70/63/26、電腦針車 18/150）與 **L 欄**（大底課 27/25/32）
—— **系統側本輪同樣未查**，不猜。

---

## 四、★單位清單：**硬編，且同一份清單有兩個版本**（死規則 3 的違反實例）

```
database.py:7091  BIANZHI_UNITS = ['CSA','大底課','自動化','電腦針車','品包','C2B合計',
                                   '品管','RB','印刷高周波','設備工程部','副總室','現場技轉/KTHT']   ← 12 個
database.py:7515  TRACKED_UNITS = ['CSA','大底課','自動化','電腦針車','品包',
                                   '品管','RB','印刷高周波','設備工程部','副總室','現場技轉/KTHT']   ← 11 個（少 'C2B合計'）
```

- **兩份都是硬編**，`grep` 全庫**找不到任何「從真庫枚舉單位」的查詢**
  （只有 `SELECT unit, field, value FROM bianzhi_unit_manual WHERE month=?` 是**讀手填值**，不是枚舉清單）。
- **`units_total` 用的是 11 那份**（`len(TRACKED_UNITS)`）。
- ∴ 畫面上的「共幾個單位」與 `BIANZHI_UNITS` 的 12 個**對不起來**，差在 `C2B合計`
  —— 它在 Jim 的結構裡是**合計列**不是單位，放進 12 那份清單是**混層**。

★這正是 **D-42（帳本單一表述律）** 要防的形狀：同一份清單、同一個檔、**兩個版本**。
**未改**（死規則 6）。

---

## 五、勾選表／DS-04 明細／月度參數

| 項 | 狀態 | 已確認的線索 | 下一棒入口 |
|---|---|---|---|
| 勾選表逐欄 | **未查** | 外移三欄經 `_moved_actual_by_art_zone(conn, month)` 取自勾選表 | `allocation.html` ＋ `allocation_item` 表 |
| DS-04 明細逐欄 | **未查** | 數量 `qty` 來自 `ds04_orders` | `ds04.html` ＋ `ds04_orders` 表 |
| 月度參數 | **部分確認** | 只有 **`working_days` / `daily_hours` 兩個持久欄**（Q7 實得，本輪未重驗）| `ds04_versions` |

---

## 六、本輪確立、可直接進差異表的五條

1. **CSA 主表 H/I/J 讀 `model.<seg>_mp`（人填），與 IE 表零連動** —— 取數鏈逐跳實得。
2. **C2B 的實際算法** ＝ `round((k or 0) + p_ext + q_ext + r_ext, 1)`，
   而 `k = round(cut + stch + asm + (xie or 0), 1)` —— **與 Jim 的 `T=L+Q+R+S` 一致**。
3. **編制欄 M 未填時預設帶入計算值 `k`** —— 這是「手工欄有自動預設」，需 Jim 確認是否符合原意。
4. **外包歸零**發生在 `cut/stch` 上（`asm` 是否同樣歸零，本輪未逐行確認 → 標未查）。
5. **單位清單硬編且有兩份**（§四）。

---

## 七、本檔沒做到什麼（不粉飾）

- 區塊 2–11 逐欄、勾選表逐欄、DS-04 明細逐欄、效率 11 欄的運算式：**全部未查**。
- 「真庫實得」欄大量為**未查**：本輪只對真庫做了**單位清單與 post 欄群**相關查詢，
  未對編制表各欄逐欄取數。
- ∴ **本檔尚不足以支撐差異表的全部 14 區塊**，只夠支撐**區塊 0 左區、區塊 1、單位清單**三塊。
  其餘需下一棒續查 —— **入口都已寫在上面，不必重新考古**。
