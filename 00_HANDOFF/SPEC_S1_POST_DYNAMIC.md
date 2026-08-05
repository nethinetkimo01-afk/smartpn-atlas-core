# S1-post · post 工序欄群改動態 —— **schema 方案（待中樞審，未動任何 schema）**

> Jim 2026-08-05：「★這會動 schema，**先出方案回報，中樞審過再動**。」
> ∴ 本檔是**方案**。`migrate.py` 與 `schema.sql` 本輪**一行未改**（可用 `git diff` 複驗）。

---

## 一、現況實查（附程式碼位置與實得，不寫行號依 F-088）

### 1-1 寫死在哪（三處，全部是硬編）

| # | 位置（檔名＋符號名）| 內容 |
|---|---|---|
| ① | `flask_backend/database.py` → `POST_ALL` | `['post_marking','post_skiving','post_attach','post_edge','post_heat','post_polish']` —— **固定六個 key** |
| ② | `flask_backend/database.py` → `POST_LABEL`（＋`POST_LABEL_D`）| 六個 key → 六個中文標籤的**寫死對照**；type D 借用前兩欄改叫「烘鞋垫／轉印鞋垫」 |
| ③ | `flask_backend/database.py` → `post_fields_of(zone_type)` | `A＝6 組／B＝前 5 組／D＝前 2 組／其餘 0 組` —— **組數也是寫死的** |

### 1-2 資料表怎麼存（**固定六欄，不是清單**）

| 表 | 欄 | 出處 |
|---|---|---|
| `ie_process` | `post_marking_std`／`post_skiving_std`／`post_attach_std`／`post_edge_std`／`post_heat_std`／`post_polish_std` | `migrate.py` M0xx `ALTER TABLE ie_process ADD COLUMN post_*_std REAL` ×6 |
| `model_ie_process` | 同樣六個 `_std`，**另有六個 `_act`**（M032）| `migrate.py` `ALTER TABLE model_ie_process ADD COLUMN post_*_std/_act REAL` |

★**實得的第一個意外**：129 真形狀庫的 `ie_process` **只有 6 個 `_std`，`_act` 一個都沒有**
（`PRAGMA table_info` 實得 `std 6 個、act 0 個`）。實際人數那半只存在於 `model_ie_process`。

### 1-3 真庫用量（遷移方案的事實基礎）

```
每個 post 欄的非空列數（全庫）
  post_marking_std   48      post_edge_std     60
  post_skiving_std   98      post_heat_std     56
  post_attach_std    48      post_polish_std   14
  → 非空格子合計 324 個
```

| 每個 header 用了幾組 post | header 數 |
|---|---|
| 0 組 | 180 |
| 2 組 | 2 |
| 3 組 | 1 |
| 4 組 | 5 |
| 5 組 | 4 |
| **6 組（★頂到天花板）** | **6** |
| **合計** | **198** |

★**已經有 6 個 header 把六組用滿**。中樞掃到的 **MODEL-D 需要 7 組**
（`印线画线｜磨皮｜强式片皮｜削皮｜擦膠｜贴补强｜涂边洪毛邊`）
→ **結構上無處可放**，class-1 成立，**不是理論風險**。

---

## 二、方案（三選一，本線建議【甲】）

### 【甲】長表（long format）＋ Model 層清單　★建議

```
-- 清單：每個 Model 自己一組 post 工序，可增刪排序
CREATE TABLE model_post_op (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id    INTEGER NOT NULL REFERENCES model(id) ON DELETE CASCADE,
    seq         INTEGER NOT NULL,          -- 顯示順序（可排序）
    name_zh     TEXT    NOT NULL,
    name_vi     TEXT,                      -- 越文（I-B1 要用）
    legacy_key  TEXT,                      -- 遷移用：對應舊的 post_marking… 之一；新增的為 NULL
    active      INTEGER NOT NULL DEFAULT 1,
    created_by  TEXT, created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(model_id, seq),
    UNIQUE(model_id, name_zh)
);

-- 值：每一道 IE 工序 × 每一個 post 工序 一格
CREATE TABLE model_ie_post_value (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    row_id      INTEGER NOT NULL REFERENCES model_ie_process(id) ON DELETE CASCADE,
    post_op_id  INTEGER NOT NULL REFERENCES model_post_op(id)    ON DELETE CASCADE,
    std         REAL,                      -- 標時（手填）
    act         REAL,                      -- 實際人數（手填，F-004 第三類）
    updated_by  TEXT, updated_at TEXT,
    UNIQUE(row_id, post_op_id)
);
```

**為什麼建議甲**

- **數量與順序都不寫死**：加第 7、第 8 組只是多一列 `model_post_op`，**不動 schema**。
- **每個 Model 自己一組**：`MODEL-A` 5 組、`MODEL-B` 6 組、`MODEL-D` 7 組可同時存在。
- **理論人數口徑不變**：`zone_rollup()` 只要改成「掃 `model_ie_post_value`」而不是「掃六個固定欄」，
  **F-047／M032 的含 post 口徑一字不改**。
- **稀疏友善**：真庫 198 個 header 裡 180 個一組都沒用，長表**不會為它們產生任何列**
  （現在是 198×6 個永遠是 NULL 的格子）。

**代價**：讀取要 join 一次；`get_model_ie_sheet()` 要改成先撈清單再撈值（一次查詢可解，不是 N+1）。

### 【乙】JSON 欄（`model_ie_process.post_json`）

一欄存整包。**不建議**：SQLite 對 JSON 內容無法建約束，
「第 7 組叫什麼」變成**沒有單一真相來源**，且與 D-25（源頭／衍生二分）對不起來——
JSON 裡混著源頭欄與衍生欄時，**灰底鎖死無從施加**。

### 【丙】繼續加欄（`post_7_std`、`post_8_std`…）

**不建議**：它只是把天花板從 6 抬到 8，下一個型體 9 組時同一個 class-1 再來一次
（**同型第二次出現＝流程要改**，F-093②）。

---

## 三、遷移計畫（**無損**，逐格 bit 比對）

1. **建新表**（不動舊欄）。
2. **每個 Model 種一份 `model_post_op`**：依 `POST_ALL` 六個 key 的既有順序建 6 列，
   `legacy_key` 填對應的舊 key，`name_zh` 用 `POST_LABEL`（type D 的 Model 用 `POST_LABEL_D`）。
   ★**只為「該 Model 真的有非空值」的組建列**，不替 180 個沒用到的 header 造垃圾。
3. **搬值**：對每一列 `model_ie_process`、每一個 `legacy_key`，
   非 NULL 就 `INSERT INTO model_ie_post_value(row_id, post_op_id, std, act)`。
4. **逐格 bit 比對**（驗收硬條件）：
   ```
   對每個 (row_id, legacy_key)：
       舊值 model_ie_process.<legacy_key>_std  ==  新值 model_ie_post_value.std
       舊值 model_ie_process.<legacy_key>_act  ==  新值 model_ie_post_value.act
   期望：不符 0 格；總格數 == 遷移前非 NULL 格數（真庫 std 側實得 324 格）
   ```
5. **過渡期雙寫**（F-103①：不刪既有六欄）：
   寫入時新舊都寫；讀取先切到新結構；**舊欄保留不動**，等中樞說停用才停用。

---

## 四、紅向設計（Jim 指定三條，逐條可執行）

| # | 紅向 | 做法 | 期望 |
|---|---|---|---|
| ① | **清單寫死必紅** | 把 `model_post_op` 的查詢換回 `POST_ALL` 常數 | 該 Model 的第 7 組**消失** → 逐格比對判紅 |
| ② | **第 7 個 post 工序填不進去必紅** | 建一個 7 組的 Model（照 MODEL-D 的形狀），真畫面填第 7 組 → 存 → 重開 | 值**留得住**；退回舊結構則第 7 組**存不進去** → 判紅 |
| ③ | **遷移後不一致必紅** | 遷移後故意改動一格新值 | 逐格 bit 比對**當場判紅** |

★另加一條**前提斷言**（避免空的綠燈）：
「本測試真的建出了 7 組」——組數 `== 7` 才往下驗，否則整支判紅。

---

## 五、待中樞審的四個問題

1. **採哪個方案**（本線建議【甲】長表）。
2. **`ie_process`（舊層）要不要一起改？** 本線建議**不改**：
   實得它只有 `_std` 沒有 `_act`，且新編輯頁走的是 `model_ie_process`。
   舊層維持原樣當對帳基準（與 `*_legacy` 欄同精神）。
3. **`post_fields_of` 的 zone_type 分支（A=6／B=5／D=2）怎麼收？**
   改成「該 Model 的清單」之後，這個函式的角色變成**預設種子**而非上限 —— 需確認語意。
4. **type D（YINGHUI）借用前兩欄改叫「烘鞋垫／轉印鞋垫」**這個 hack 怎麼處理？
   長表天然支援（它就是兩列不同 `name_zh`），但**遷移時要知道該 Model 是不是 type D**，
   否則會把「烘鞋垫」搬成「印线/画线」。★**這是遷移正確性的關鍵分支，不能猜。**

---

## 六、本輪已做／未做（界線講清楚）

| 項 | 狀態 |
|---|---|
| 現況實查（三處硬編＋兩表欄位＋真庫用量）| ✅ 完成，實得如上 |
| schema 方案 | ✅ 本檔 |
| **`migrate.py` / `schema.sql` 異動** | ⬜ **一行未改**（`git diff` 可複驗）|
| 遷移程式、紅向、測試 | ⬜ **未動工**，等中樞審過方案 |
