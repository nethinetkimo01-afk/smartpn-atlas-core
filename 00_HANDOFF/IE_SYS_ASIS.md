# IE_SYS_ASIS —— IE 表【系統現況】實查（F-114 階段 0-2）

> **只查不改**。機械複驗：`git status --porcelain -- '*.py' '*.html' '*.js' '*.sql'` → **無輸出**。
> （I-B1 已寫了一半的 `atlas_lang.js` 已移出工作區到 repo 外，未進 git。）
>
> **死規則遵循**：公式一律抄**程式碼裡的實際算法**（不是註解）；分區清單**從真庫枚舉**；
> 查不到標「**未查**」——**「未查」≠「沒有」**（F-032）。每列附實查依據。

---

## ★零、三個先講的重大實得

### 0-1 `model_ie_process` 這張表**在 129 真庫不存在**

```sql
-- 對 129 真形狀庫（唯讀）
SELECT ... FROM model_ie_process ...
→ sqlite3.OperationalError: no such table: model_ie_process
```

它由 `migrate.py`（M029）建立。∴ **129 現場目前的 IE 資料全部只存在於舊表 `ie_process`**，
新 Model 層一列都沒有。新編輯頁 `/ie-edit` 讀的是 `model_ie_process`
→ **現場升級前，新頁面看到的是空的**。

### 0-2 STF 分區清單，全庫**有三份互不相同的版本**（D-42 要防的形狀）

| # | 位置 | 內容 | 個數 |
|---|---|---|---|
| ① | `database.py::ZONES_FALLBACK['stf']` | `打粗 / 貼底 / 照射 / 水洗` | **4** |
| ② | `database.py::STF_ZONES`（編制表側 `zone_actual` 用）| `打粗 / 照射` | **2** |
| ③ | 真庫 `ie_process` 實得 | `水蜘蛛 / 貼底 / 水洗 / 照射 / 打粗` | **5** |

★**②只有 2 個**——編制表算 STF 實際人數時，**貼底（99 列）與水洗（55 列）整批不算進去**。
★③比①多一個 `水蜘蛛`（149 列），而水蜘蛛依 F-105 是「只有人數、無標時」的特殊列。

### 0-3 Jim 點名要確認的三項，逐項實得

| 項 | 實得 | 依據 |
|---|---|---|
| **同材共裁** | 🔴 **0 命中** | `SELECT COUNT(*) FROM ie_process WHERE zone/process_name/process_name_vi LIKE '%同材共裁%'` → **全部 0** |
| **電腦針車** | ✅ **存在**，`stitching` 段 **23 列** | 同上查詢 `zone` 命中 23 |
| **電腦針車「21 欄結構」** | **未查** | 本輪只確認分區存在；**21 欄的欄位結構未逐欄比對** |
| **STF 四分區** | ⚠️ **三個在、第四個名稱不同** | 打粗 25 列／水洗 55 列／照射 40 列 **✅**；**`贴大底`／`貼大底` → 0 命中**，實得該分區叫 **`貼底`**（99 列） |

---

## 一、分區清單（**從真庫枚舉**，禁硬編）

`SELECT segment, zone, COUNT(*), SUM(standard_time IS NOT NULL), SUM(actual_operators IS NOT NULL) FROM ie_process GROUP BY segment, zone`

| 頁籤 | 分區 | 列數 | 有標時 | 有實際人數 | 狀態 |
|---|---|---|---|---|---|
| **裁斷 cutting** | 裁斷機 | 8,068 | 57 | 67 | 有資料 |
| | ATOM | 92 | 70 | 4 | 有資料 |
| | EMMA | 42 | 39 | 5 | 有資料 |
| | 裁斷手工 | 17 | 17 | 10 | 有資料 |
| | YINGHUI | 13 | 12 | 6 | 有資料 |
| | 水蜘蛛 | 11 | **0** | 11 | 有資料（F-105 形狀）|
| | `_summary` | 2 | 0 | 0 | ★**不是分區**，是彙總列混在同一張表 |
| | Laser | 1 | 1 | 1 | 有資料 |
| | 轉印 | 1 | 1 | 0 | 有資料 |
| | **移印** | — | — | — | 🔴 **0 列**（`CUTTING_ZONE_TYPE` 有定義，真庫無資料）|
| **針車 stitching** | 支流 | 513 | 506 | 257 | 有資料 |
| | 主流 | 212 | 204 | 151 | 有資料 |
| | 水蜘蛛 | 150 | **0** | 104 | 有資料（F-105 形狀）|
| | 電腦針車 | 23 | 23 | 6 | 有資料 |
| | **折边** | — | — | — | 🔴 **0 列但清單裡有**（`ZONES_FALLBACK`）→ **F-090 的形狀**（該有，只是還沒建資料）|
| **成型 assembly** | 成型主區 | 425 | 359 | 237 | 有資料 |
| | 水蜘蛛 | 205 | **0** | 152 | 有資料（F-105 形狀）|
| | **成型** | 120 | 105 | 76 | ⚠️ **真庫有、但不在 `ZONES_FALLBACK`**（清單裡只有 成型主區／成型UV）|
| | 成型UV | 32 | 21 | 14 | 有資料 |
| **STF stf** | 水蜘蛛 | 149 | **0** | 93 | 有資料（F-105 形狀）|
| | 貼底 | 99 | 77 | 71 | 有資料（★Jim 說的「贴大底」＝此分區）|
| | 水洗 | 55 | 20 | 2 | 有資料 |
| | 照射 | 40 | 14 | 2 | 有資料 |
| | 打粗 | 25 | 22 | 4 | 有資料 |

**`ie_process` 合計 10,295 列。**

★**硬編 vs 真庫的三處落差**（全部**只記錄不改**）：

1. `折边` 在硬編清單、真庫 **0 列** → F-090 說「該有，只是還沒建資料」，**不得因 0 列而移除**。
2. `成型` 在真庫有 **120 列**、卻**不在** `ZONES_FALLBACK['assembly']` →
   若某天走到 fallback 路徑（新機器、庫裡沒 IE 資料），**這 120 列所屬的分區在畫面上不存在**。
3. `_summary` 混在 `zone` 欄裡（2 列）——它是彙總不是分區，`get_zone_cols` 對它回 `None`。

---

## 二、逐欄清單（四個頁籤 × 各分區）

**欄位清單的唯一實作**：`database.py::get_zone_cols(segment, zone)`（前端 `ie_cell_detail.html::getZoneCols` 與 `ie_model_edit.html::COL_META` 同步）。

### 2-1 裁斷段（走 `CUTTING_ZONE_TYPE` → `_cutHead(type)` 這條路，**不是** `getZoneCols` 的精簡三欄）

`CUTTING_ZONE_TYPE = {'裁斷機':'A', '裁斷手工':'M', 'ATOM':'C', 'EMMA':'C', 'Laser':'C', 'YINGHUI':'D', '移印':'E', '轉印':'E'}`

| type | 分區 | 欄（逐欄，程式碼實得）| 欄數 |
|---|---|---|---|
| **A** | 裁斷機 | `mat_cat, part_name, interlock_cut, layers_per_cut, qty_per_pair, cut_per_hour, standard_time, production_target, theory_operators, actual_operators` | 10 |
| **C** | ATOM／EMMA／Laser | `mat_cat, part_name, layers_per_cut, qty_per_pair, standard_time, production_target, theory_operators, actual_operators` | 8 |
| **D** | YINGHUI | 同 C（8 欄）＋ post 前兩組借用改名（見 §三）| 8 |
| **M** | 裁斷手工 | `process_name, standard_time, production_target, theory_operators, actual_operators` | 5 |
| **E** | 移印／轉印 | `mat_cat, part_name, standard_time, production_target, theory_operators` | 5 |
| — | **水蜘蛛** | `process_name, actual_operators` | **2** |

### 2-2 針車／成型／STF（三段**共用同一組欄**，`get_zone_cols` 同一分支）

`process_name, equipment_type, normal_time, allowance_pct, standard_time, production_target, theory_operators, actual_operators` → **8 欄**

★**STF 段沒有另立版本**（原始碼註解逐字：「Task L：STF 段欄位組與 assembly 完全一致（不另立 STF 版本）」）。
∴ **F-100 要求的 STF 八欄（含「所用工具」）目前不成立** —— 現行是上面這 8 欄，**沒有「所用工具」欄**。

### 2-3 各欄的性質與公式（程式碼實際算法）

| 欄位名 | 手工/公式/來源 | **公式原文（程式碼實得）** | 來源參照 | 資料表欄名 |
|---|---|---|---|---|
| `process_name` | 手工 | — | 人填 | `ie_process.process_name` |
| `process_name_vi` | 手工 | — | 人填（越文）| `ie_process.process_name_vi` |
| `part_name` / `mat_cat` | 手工 | — | 人填 | 同名欄 |
| `layers_per_cut` / `qty_per_pair` / `cut_per_hour` / `interlock_cut` | 手工 | — | 人填 | 同名欄 |
| `equipment_type` | 手工（二階下拉）| — | `machine_type` 字典（63 列）；**新頁 `/ie-edit` 未接，是純文字輸入** | `ie_process.equipment_type` |
| `normal_time` / `allowance_pct` | 手工 | — | 人填 | 同名欄 |
| **`standard_time`** | **公式（三套，依分區分派）** | `row_std()`：裁斷機＝`3600 ÷ 刀數 ÷ 層數 × 片數 ÷ 連刀`；針車/成型/STF＝`正常時間 × (1 + 寬放/100)`；ATOM 等＝**手填存值** | F-022 | `ie_process.standard_time`（手填路徑）／衍生時不落庫 |
| **`production_target`** | **公式（衍生，灰底鎖死）** | `ie_row_derive()`：`3600.0 / float(st)`；**`st` 為 None 或 0 → None** | F-104 ／ F-105 | **不落庫**（讀取時算）|
| **`theory_operators`** | **公式（衍生，鎖死）** | `st / (3600.0 / _coerce_eolr(eolr))` | F-047 | **不落庫** |
| `actual_operators` | **人工判斷欄（手填）** | — | 人填 | `ie_process.actual_operators` |

★`production_target` 與 `theory_operators` **共用同一個 `st`**（`row_std()` 的結果）。

---

## 三、post 工序欄群（目前**寫死六組**）

| # | key | 中文標籤（`POST_LABEL`）| type D 借用改名（`POST_LABEL_D`）| `ie_process` 欄 | `model_ie_process` 欄 |
|---|---|---|---|---|---|
| 1 | `post_marking` | 印线/画线 | **烘鞋垫** | `post_marking_std` ✓ | `_std` + `_act`（migrate 建）|
| 2 | `post_skiving` | 削皮 | **轉印鞋垫** | `post_skiving_std` ✓ | 同上 |
| 3 | `post_attach` | 贴补强 | — | `post_attach_std` ✓ | 同上 |
| 4 | `post_edge` | 涂边/烘毛边 | — | `post_edge_std` ✓ | 同上 |
| 5 | `post_heat` | 热压 | — | `post_heat_std` ✓ | 同上 |
| 6 | `post_polish` | 磨皮 | — | `post_polish_std` ✓ | 同上 |

**組數也寫死**：`post_fields_of(zone_type)` → `A＝6 組／B＝前 5 組／D＝前 2 組／其餘 0 組`。

★**真庫實得**：`ie_process` **只有 6 個 `_std`，`_act` 一個都沒有**（`PRAGMA table_info` 實得 std 6 / act 0）。
★**用量**：非空格子合計 **324**；**已有 6 個 header 把六組用滿** → 第 7 組結構上無處可放
（詳見 `SPEC_S1_POST_DYNAMIC.md`）。

---

## 四、未查（逐項列出，**不得當成「沒有」**）

| # | 未查項 | 下一棒入口 |
|---|---|---|
| 1 | **電腦針車的「21 欄結構」** | 本輪只確認分區存在（23 列）；21 欄需對 Jim 原檔逐欄比 |
| 2 | **各欄的「真庫實得」逐欄取數** | 本輪只取了列數與「有無標時/實際人數」的統計 |
| 3 | `_summary` 這個偽分區的完整語意 | `get_zone_cols` 對它回 `None`，畫面怎麼處理未查 |
| 4 | SUM_C2B / SUM_Stock 兩張彙總頁的欄位 | `ie_cell_detail.html` 的 `sum_c2b` 分頁 |
| 5 | `machine_type` 字典在**新頁**的接線 | 已知 0 命中（見 `S1_MACHINE_MENU_SURVEY.md`），未再查 |
| 6 | 前端 `getZoneCols` 與後端是否**逐分區**一致 | 本輪只比對了針車/成型/STF 與裁斷 A 兩處 |

---

## 五、可直接進差異表的七條

1. **`model_ie_process` 在 129 真庫不存在** → 新編輯頁在現場升級前是空的。
2. **STF 分區清單有三份**（4／2／5），編制表側只算 2 個 → **貼底 99 列、水洗 55 列不進編制表**。
3. **「贴大底」在真庫叫「貼底」**；「同材共裁」**全庫 0 命中**。
4. **STF 段沒有獨立欄組**，與成型完全共用 → **F-100 的「所用工具」欄不存在**。
5. **`折边` 0 列但清單裡有**（F-090 形狀，不得移除）；**`成型` 有 120 列卻不在 fallback 清單**。
6. **post 欄群寫死六組**，已有 6 個 header 用滿；`ie_process` 只有 `_std` 沒有 `_act`。
7. **`_summary` 混在 `zone` 欄裡**（2 列），它是彙總不是分區。
