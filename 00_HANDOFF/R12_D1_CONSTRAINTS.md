# R12-D1 約束決策表 —— 哪些補了、哪些**不補**、各自的實得憑據

**口徑（R10）**：本檔所有列數／重複組數／孤兒數，都是
`C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db`（**129 現場庫快照**）的實得，
以 `file:…?mode=ro&immutable=1` ＋ `PRAGMA query_only=ON` 唯讀開啟探得，來源零寫入。
**不是本機資料，也不是即時的正式庫。**

**驗收**：`test_r12_data_layer.py`（**64 綠 / 0 紅**）＋ 紅向 `_qc11_redproof_r12.py`（**14 綠 / 0 紅**）。
**遷移**：`M033`（跨全 remote 分支盤點實得最大 ＝ M032，M015 為空號 → 取 M033；R19）。

---

## 一、補了什麼（18 條關聯，逐條真塞孤兒列驗過）

SQLite **沒有** `ALTER TABLE ADD FOREIGN KEY` → 走官方「建新表 → 搬資料 → 換名」流程
（`migrate.rebuild_table()`）。**搬運期間 `foreign_keys=OFF`**，故既有列原樣保留。

| 子表.欄 | → 父表.欄 | ON DELETE | 遷移前該表孤兒數 |
|---|---|---|---|
| `ob_articles.header_id` | `ob_header.id` | CASCADE | 0 |
| `ob_epph.header_id` | `ob_header.id` | CASCADE | 0 |
| `ob_rows.header_id` | `ob_header.id` | CASCADE | 0 |
| `ie_stage.header_id` | `ob_header.id` | CASCADE | **2** |
| `ie_process.header_id` | `ob_header.id` | CASCADE | **58** |
| `ie_process.stage_id` | `ie_stage.id` | CASCADE | 0 |
| `ie_process_group.header_id` / `.stage_id` | `ob_header` / `ie_stage` | CASCADE | 0 / 0 |
| `ie_edit_log.process_id` / `.stage_id` | `ie_process` / `ie_stage` | CASCADE | **2** / 0 |
| `ie_review.header_id` / `.stage_id` | `ob_header` / `ie_stage` | CASCADE / SET NULL | 0 / 0 |
| `lock_history.header_id` / `.stage_id` | `ob_header` / `ie_stage` | CASCADE | 0 / 0 |
| `ie_assignments.header_id` / `.user_id` | `ob_header` / `sys_users` | CASCADE | **2** / 0 |
| `allocation_item.header_id` | `ob_header.id` | CASCADE | **116** |
| `model_ie_process.model_id` | `model.id` | CASCADE | 表在 129 尚未存在 |

**唯一鍵只加一條**：`ie_stage(header_id, stage_name)`（真形狀庫重複組 ＝ **0**；
且 `database.create_stage()` 本來就在程式裡做同名自動加序號 ＝ 把既有的應然變成結構保證）。

**另收一條既有索引進單一真相來源（R4）**：`idx_iep_unique ON ie_process(header_id, segment,
source_sheet, source_row)` —— **129 現場有這條索引，而 `schema.sql`／`MIGRATIONS` 都沒有**。
∴ 全新庫沒有它，兩條血脈分歧。收進 M033 之後只剩一個真相來源。

---

## 二、★既有 180 筆孤兒列：**保住，不刪**

| 表 | 孤兒列數 | 全部繫在 |
|---|---|---|
| `allocation_item` | 116 | header_id 42、85 |
| `ie_process` | 58 | header_id 42、85 |
| `ie_stage` | 2 | header_id 42、85 |
| `ie_assignments` | 2 | header_id 42、85 |
| `ie_edit_log` | 2 | process_id 33059 |

**根因（可歸因，不是「不明」／不是「漂移」；R22 provenance）**：
`flask_backend/database.py:901 delete_ob_record()` 刪掉最後一個 ART 時，
只刪 `ob_articles` / `ob_epph` / `ob_rows` / `ob_header`，**IE 側一個都沒刪**。
同一個檔裡的 `_purge_header()`（`:1611`）一直都是完整的 —— **這條路徑就是沒用它**。

**處置**：
1. **結構**：M033 讓新的孤兒**寫不進來**（SQLite 對既有列不回溯檢查，正是要的行為）。
2. **根因**：`delete_ob_record()` 改呼叫既有的 `_purge_header()`（**不重造第二份刪除清單**
   —— 兩份遲早再分歧一次），並在 `_purge_header()` 補上先前漏掉的 `allocation_item`。
3. **既有那 180 筆**：**原地保留**（R2 只加不改）。刪掉＝抹掉證據、對不回帳、也回不去。
   ★**這 180 筆要不要清、怎麼清，屬資料處置，列給中樞裁**，本批未自行處理。

---

## 三、★**不補**的部分（做不到 vs 不該做，兩者必須分開）

`_qc10_r12_d1_survey.py` 由 **2 綠/4 紅 → 4 綠/2 紅**。
**剩下的 2 紅我沒有動它的斷言一個字**（R17／D-32：嚴禁改斷言去遷就批次）。
那 2 紅的內容是：

### 3-1 「關鍵表都有 FK 定義」仍缺 4 張 —— **這 4 張沒有父表可指**

| 表 | 為什麼結構上不可能有 FK |
|---|---|
| `model` | 頂層實體（鞋型名 → **Model** → ART 的中間層），其上無表 |
| `ob_header` | 頂層實體（版本×ART×EOLR 的儲存鍵本體） |
| `sys_users` | 頂層實體（帳號表） |
| `ds04_orders` | 匯入來的製令。**R15 明定「對不到 IE 紅底但不擋單」** → 對 `art` 加 FK 會把這條規則整個反過來 |

要讓這條斷言轉綠，唯一辦法是**捏造一個不存在的關聯**。那不是修復，是造假。
∴ 據實記錄（R6：測不出來就不要假裝測得出來），並在 `test_r12_data_layer.py`
以 `D1-7[表]` **逐表正面斷言「FK 數 ＝ 0」＋ 附理由**，讓例外本身也被測著。

### 3-2 「關鍵表都有唯一鍵」仍缺 4 張 —— 加了會**弄壞正確的東西**

| 表 | 候選鍵 | 真形狀庫實得 | 判斷 |
|---|---|---|---|
| `ob_header` | (model_name, eolr, run) | 總 199 列，**27 組重複，最大一組 23 列** | **不加**。D-14 明定同名鞋型**永不去重**；加了就是把不同儲存鍵壓成同一列 ＝ R3 碰撞（紅線 2） |
| `ds04_orders` | (dept, lean, art, order_no) | 總 1454 列，**98 組重複** | **不加**。加了現行資料直接匯不進去 |
| `ie_review` | (header_id, stage_id) | 總 2 列，**1 組重複** | **不加**。送審**歷史**表，同一版本本來就會多次送審 |
| `lock_history` | (header_id, stage_id) | 0 列 | **不加**。鎖定變更**歷史**表，重複列就是它的正常樣貌 |

★另一條也查過了：`ie_process` 候選鍵 (header_id, art, segment, zone, stage, seq)
真形狀庫 **1957 組重複**（最大一組 12 列）→ 不加；改為把 129 現場**已經存在**的
`idx_iep_unique` 收進單一真相來源（見一節末）。

---

## 四、交接單預測與實得的差異（據實記，不粉飾）

| 交接單 QA8 寫的 | 本輪實得 |
|---|---|
| 「補完 D1 應轉 6/0」 | **做不到 6/0**，實得 4/2。上一棒寫下這句時尚未查「這 4 張有沒有父表」「那 6 張能不能加唯一鍵」 |
| 「52 張表只有 9 張有 FK 定義」 | 全新庫確實是 9 張（補完 18 張）。但**129 現場只有 3 張** —— `ob_articles`／`ob_epph`／`ob_rows` 的 FK 在 129 上**已經掉了**（DDL 實得 `CREATE TABLE "ob_articles"`，引號 ＝ 曾被 `ALTER TABLE RENAME` 重建） |
| 「ob_articles 孤兒列回 IntegrityError」 | **只在全新庫成立**。129 現場擋不住 —— R21「換環境視同未測」的教科書形狀 |
