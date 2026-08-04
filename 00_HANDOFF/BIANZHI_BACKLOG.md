# BIANZHI_BACKLOG — 編製表待辦（Jim 令 2026-08-04：**IE 出包後才開**）

> **本檔內的每一項都已查到證據、部分已寫好修法，但一律【未套用】。**
> **編製表相關程式碼一格不動**，等 129 IE 出包完成後才開。
> 封存物：`_qb_backlog/bianzhi_merge_fix.patch`（可直接 `git apply`）、
> `_qb_backlog/test_qb_merge_coherence.py`（驗收檔，**刻意放在 tests/ 之外**，不進回歸套）。

---

## B-1 ★合併人數跨層不自洽（class-1）

### 病

合併之後**人數只寫在群組上**（`ie_process_group.headcount`），被合併各列的
`actual_operators` 是 **NULL**。

- **IE 表畫面**（`ie_cell_detail.html::calcZoneTotals` 行 1529-1553）：
  用 `seen` Set 對每個 `group_id` **只計一次**，計的是**群組 headcount**；未合併的列才用自己的 `actual_operators`。
- **編製表**（`database.py::zone_actual`）：`Σ (actual_operators or 0)`，
  **對 `ie_process_group` 的引用次數 ＝ 0** → **整個合併群組算成 0**。

### 逐筆實據（129 真庫，header=36 電腦針車）

```
pid     seq  std      act(逐列)   群組    群hc
34403   1    82.83    None       g151   9.50 ←計一次
34404   2    95.81    None       g151   (同群，不再計)
34441   3    107.36   None       g151   (同群，不再計)
                      畫面 = 9.50  ／  編製表 = 0.00
```

### 定因（三個假設逐一驗證，非推測）

| 假設 | 判定 | 實據 |
|---|---|---|
| H1 兩邊讀不同表 | ❌ **不成立** | 兩邊都讀 `ie_process`。`model_ie_process`／`model`／`ie_group_headcount` 在 129 真庫**都不存在** |
| H2 合併處理不同 | ✅ **成立，唯一成因** | 見上；歸因量化：差額 **100%** 來自這一條 |
| H3 過濾條件不同 | ⚠ 成立但**非成因** | `(std>0 OR act>0)` 對差額貢獻 **+0.00**；鎖定版過濾讓編製表只看 **124/9280 列** |

### 影響量（用 `database.py:6123-6127` 的**原文分區常數**）

| 分區集合 | 畫面口徑 | 編製表舊口徑 | 差 |
|---|---|---|---|
| `STITCH_ZONES` 電腦針車/折边 | 62.50 | 33.00 | +29.50 |
| `ASSEMBLY_ZONES` 成型主區/UV/水蜘蛛 | 641.00 | 602.00 | +39.00 |
| `STF_ZONES` 打粗/照射 | 23.00 | 9.00 | +14.00 |
| **合計** | **726.50** | **644.00** | **+82.50（1.13 倍）** |

★**更正先前回報**：早期報過「189.00 vs 29.24（6.5 倍）」——那個數字**錯了**，
它只算了「群組內的列」而且用了**我自己假設的分區分組**（主流/支流…）。
用程式碼真正的常數重算是 **1.13 倍**。**缺陷成立、歸因不變，但系統級倍數不是 6.5 倍。**
單一群組仍可能極端（如上例 9.50 vs 0.00）。

### 已寫好但未套用的修法

**中樞裁定②c：編製表取到的段人數 ＝ IE 表畫面上的段實際人數合計。下游服從上游。**

`_qb_backlog/bianzhi_merge_fix.patch`（101 行）內容：

1. 新增 `database.py::zone_actual_merged(rows, group_map)` ——
   `calcZoneTotals()` 的**逐條鏡像**（不是編製表自己另發明一套；**兩套並存正是這個病的成因**）。
   三個**必須照抄**的細節：
   - 合併群組**只計一次**，計 `headcount`，不是該群各列的 `actual_operators`
   - **群組只在它至少有一列存活時才計**（靠存活的列反查群組；直接掃 `ie_process_group` 加總會把已消失的群也算進去）
   - `headcount` 為 NULL 的群不計；未合併的列才用自己的 `actual_operators`
2. `get_bianche_data()` 內建 `ie_actual`（art → zone → 合併口徑實際人數），
   **刻意不套 `(std>0 OR act>0)`**（畫面沒有這條，而合併列的 act 正好是 NULL，套了會濾掉該計的群）。
3. `zone_actual()` 改讀 `ie_actual`。

### 驗收檔（已寫好，未跑通就被叫停）

`_qb_backlog/test_qb_merge_coherence.py` — C-0~C-7，含裁定 d 要求的
「改一筆合併 → IE 表段合計變 → 編製表同步變，逐格對 ＋ 截圖」與對照組
（C-4 舊算法必須給出不同的數，證明測得出這個病）。
**狀態：setup 的 NOT NULL 欄位剛修完，尚未成功跑過一次 → 不得當成已驗。**

---

## B-2 M032（post 補實際人數欄）對合併的影響 —— **實得：改不到**

| 判準 | 實得（命令輸出） |
|---|---|
| 舊 ART 層頁面的 `POST_ALL` | `ie_cell_detail.html:1500` ＝ **只有 6 個 `_std`**，沒有 `_act` |
| `calcZoneTotals` 怎麼處理 post | 行 1541-1543 只累加進 `post[f].std` 與 `post[f].theory`，**從不進 `actual`** |
| `_act` 在該檔出現次數 | **0 次** |
| DB 欄位 | `ie_process` **migration 後有** `post_*_act` 六欄，但**舊頁面從不讀寫**；129 真庫（未遷移）連欄位都沒有 |
| M032 動的是哪一層 | **新 Model 層** `model_ie_process`／`ie_model_edit.html`；129 真庫連 `model_ie_process` 都不存在 |

∴ **舊 ART 層的畫面與編製表都不把 post 算進實際人數，兩邊一致**，M032 結構上碰不到這條路徑。
★**但這是靜態＋schema 證據，真畫面實測尚未跑完**（被叫停）→ **不得當成已驗**，
開這條線時要補跑 `_qb_backlog/test_qb_merge_coherence.py` 的 C-1／C-6。

★**另一個要處理的不一致**：新 Model 層的段實際人數**含** post `_act`（M032／F-052），
舊 ART 層**不含**。兩層對「段實際人數」的定義不同 —— 遷移到 Model 層時必須先裁定用哪個。

---

## B-3 129 真庫只有 1 個鎖定版 → 編製表今天幾乎是空的

```
ie_stage 總數 = 196 ／ is_approved=1（鎖定版）= 1
通過鎖定版過濾的 ie_process 列數 = 124 / 9280（1.3%）
```

編製表 `_locked_stage_clause()` 只讀 `is_approved=1` 的版本。
∴ **即使 B-1 修好，編製表在 129 上仍幾乎取不到東西**，因為現場還沒有人按「鎖定版」。
這是**營運事實**，不是程式缺陷 —— 但上線溝通要講清楚，否則現場會以為系統壞了。

---

## B-4 F-050：編製表路徑的 `zone_theory()` 不含 post ops

地基檔已記（**編製表上線第一號阻斷項**）。不修就上編製表 → 需求人數會與 IE 表同樣少算
（裁斷機 45.6 vs 225.6）。**未動。**

---

## B-5 `ie_group_headcount` 子表 129 真庫不存在

`migrate.py:303` 建（B3-3：合併人數分 EOLR 落格）。129 真庫沒有這張表。
`_sync_group_headcount_cell()` 會寫它，但**編製表與畫面目前都不讀它** ——
合併人數的權威值仍是 `ie_process_group.headcount`。開這條線前要先裁定哪個是真相來源
（**兩份表述同時存在 ＝ D-42 重複即腐爛**）。
