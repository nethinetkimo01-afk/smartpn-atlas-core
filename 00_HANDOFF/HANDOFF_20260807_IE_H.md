# HANDOFF 2026-08-07 H（IE 線）—— 48 小時長跑可行性探測

> 接續 `HANDOFF_20260807_IE_G.md`。★**第零步（辨機＋獨佔）每次換場都要重做。**
> ★**本檔所有 sha 都別信**，接手時當場 `rev-parse HEAD` vs `ls-remote` 對（R25）。
> **本輪只做唯讀探測，未改任何碼。**

## ① 接手點 sha

| 項 | 值 |
|---|---|
| 入口＝出口（未動碼）| **`2804a44`**（`rev-parse HEAD` == `ls-remote origin/mp-on-model-fill`）|
| `git status --porcelain` | 進場 5 行、出場 5 行（**全是進場就有的未追蹤截圖**，非本棒造成）|
| `git status -- '*.py' '*.html' '*.js' '*.csv' '*.md'` | **無輸出** |

## ② 分支與 worktree ／ 獨佔

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt` ／ 機器 **B（NB-JIM）**。
`C:\smartpn-atlas-core\DO_NOT_USE.md`（1504 B）存在 → **全程未碰**。
我的 `claude.exe` ＝ **10840**（父鏈 `powershell 9708 → claude 10840 → cmd 18524 → explorer 19308`）。
同時另有 **14816**（08:48 起）與 **10468**（11:20 起），無鎖無子進程；
二次取樣 15:37:48 → 15:42:34：`14816` 恆 14:48:18（靜默 54 分）、`10468` 恆 15:20:39（靜默 22 分）。
★**未碰它們**（R26 禁止自行裁）。

## ③ 探測庫（R21：標明環境）

| 用途 | 庫 |
|---|---|
| schema（**已 migrate**）| `C:\Users\jim\AppData\Local\Temp\layout_sandbox_5010.db` 90,984,448 B，56 表 |
| 5010 服務 | 活著，PID 14432，`release_version=eafb4c8`／`env=test` |

---

# 【一】補 80 欄

## 1-1 要動幾張表 —— ★**問題可能問錯層**

`PRAGMA table_info` 實得：

| 表 | 欄 | 列 | 角色 |
|---|---|---|---|
| `ie_process` | **51** | 10,295 | **匯入／來源層**（含 `source_sheet`／`source_row`／`stage_id`）|
| `model_ie_process` | **43** | 408 | **編輯頁寫入層**（IE 編輯頁存的是這張）|

兩層欄位差（實得）：
- 只在 `ie_process`：`art, flag, formula, group_info, header_id, is_locked, source_row, source_sheet, stage, stage_id, tct, tct_seconds, theory_operators, value_type`
- 只在 `model_ie_process`：**`eolr, machine_qty, model_id, remark, updated_at, updated_by`**

★**`model_ie_process` 早就有 `remark`／`machine_qty`／`equipment_type`／`interlock_cut`。**
∴ 「17 分區缺備註」「9 分區缺設備種類」**在 schema 上不缺**——
缺的是 **`get_zone_cols()` 沒把它們列進那個分區的欄清單**。

**→ 做得到，但需中樞先裁**：「缺 80 欄」是指
**(a) schema 加欄** 還是 **(b) `get_zone_cols` 的分區欄清單加項**？
兩者工作量與風險完全不同（(b) 不需 migration、不動資料）。

## 1-2 migration 會不會超時／鎖表 —— **做得到，風險低**

SQLite 的 `ALTER TABLE ... ADD COLUMN` 是**改 schema 標頭、不重寫資料頁**，
與列數無關 → 10,295 列不受影響。★**但本輪未實測**（只查不改），
排隊列時請把「在隔離複本上實測 80 次 ADD COLUMN 的耗時」列為第一步。
★真正的風險不是耗時，是 **`SELECT *` 的呼叫端**：`ie_process` 已有 51 欄，
`database.py:3634` 就是 `SELECT * FROM model_ie_process`，加欄會改變欄序假設。

## 1-3 序號：存欄位還是即時算 —— 🔴 **必須先裁，且現況已經壞了**

`seq` **兩張表都已存在**。但實得：

| 表 | 列數 | 相異 seq | min/max | ★同 (鍵, segment, zone) 內 **seq 重複的組數** |
|---|---|---|---|---|
| `ie_process` | 10,295 | 62 | 1 / 9999 | **1,957** |
| `model_ie_process` | 408 | 93 | 1 / 93 | **20** |

★**`seq` 目前不是唯一排序鍵** —— 同一分區內有 1,957 組重複。
∴ 「序號＝列序自動」若**存成欄位**，會與這 1,957 組現況正面衝突；
若**即時算**（依既有排序輸出列序），則不動資料、不會弄壞既有排序。
**→ 需中樞裁；本棒不下判定。**

## 1-4 目標產能(EOLR) 存在哪一層 —— 🔴 **三張候選表都是空的**

實得含 `eolr` 的表共 **9 張**。段層候選三張**全部 0 列**：

| 表 | 欄 | 列 |
|---|---|---|
| `lean_eolr_settings` | `id, lean, month, eolr, updated_by, updated_at` | **0** |
| `ie_eolr_confirm` | `id, header_id, assigned_eolr, eolr_column, eolr_title, ruling, status, note, created_at` | **0** |
| `ie_group_headcount` | `id, group_id, eolr, headcount, updated_at` | **0** |

而 `model_ie_process.eolr` 是**列層**（每列一份）、`ob_header.eolr` 是 header 層。
**→ 「段層一筆還是每列一份」需中樞裁**：三張現成的段層表都沒被用過，
選哪一張（或新建）會決定編制表線 W2 取數鏈要不要跟著改。

## 1-5 設備種類二層下拉 —— 🔴 **兩個硬阻礙**

`machine_type` 實得 **63 列**，欄 `id, segment, seq, name_zh, name_vi`。

| 阻礙 | 實得 |
|---|---|
| ★**沒有 Cutting 段** | `SELECT DISTINCT segment` → `'Assembly'`(29)／`'Stitching'`(20)／`'Stockfitting'`(14)。**裁斷段的分區在字典裡沒有可篩的段。** 且大小寫與 `IE_SEGMENTS`（小寫 `cutting/stitching/assembly/stf`）**不一致**，`stf` vs `Stockfitting` 名稱也不同 |
| ★**(段, name_zh) 不唯一** | 重複 1 組：`segment='Assembly'`、`name_zh='打磨机'`、**n=2** |
| 名稱唯一性 | `name_zh` 63 列 / 相異 **52**；`name_vi` 63 / 相異 **48** |

**→ 需中樞裁**：①裁斷段的設備種類字典從哪來（要不要補 Cutting 段）
②`Assembly/打磨机` 那兩筆是要合併還是要加辨識欄 ③段名對應表（`stf` ↔ `Stockfitting`）。

## 1-6 前後端要改幾處 —— **可數，做得到**

**後端** `get_zone_cols()` 內 **7 處寫死的 return 清單**（欄數 2／10／8／5／5／8／5）：

| # | 欄數 | 內容 |
|---|---|---|
| 1 | 2 | `process_name, actual_operators`（水蜘蛛）|
| 2 | 10 | `mat_cat, part_name, interlock_cut, layers_per_cut, qty_per_pair, cut_per_hour, standard_time, production_target, theory_operators, actual_operators` |
| 3 | 8 | 同上去掉 `interlock_cut`／`cut_per_hour` |
| 4 | 5 | `process_name, standard_time, production_target, theory_operators, actual_operators` |
| 5 | 5 | `mat_cat, part_name, standard_time, production_target, theory_operators` |
| 6 | 8 | `process_name, equipment_type, normal_time, allowance_pct, …`（針車型）|
| 7 | 5 | 同 #4 |

**前端** `COL_META` **17 個成員**：`process_name, part_name, mat_cat, layers_per_cut,
qty_per_pair, cut_per_hour, interlock_cut, equipment_type, normal_time, allowance_pct,
machine, machine_qty, remark, standard_time, production_target, theory_operators, actual_operators`。

★**加欄會爆掉的寫死點（實得行號，`ie_model_edit.html`）**：

| 行 | 內容 | 為什麼會爆 |
|---|---|---|
| **740** | `const total=1+cols.length+posts.length*3;` | 總欄數算式；post 若不再固定 3 欄就錯 |
| **754** | `'<td colspan="'+Math.max(1,total-2)+'">'` | 分區標題列跨欄；與 740 連動 |
| **596** | `h1.setAttribute('colspan','3')` | post colspan **恆 3**（★已知缺陷 S1-5）|
| 887／888／1053／1128 | `className.slice(3)` | 以 class 名前 3 碼反查欄名；**新欄的 class 前綴若非 3 碼會靜默取錯** |

---

# 【二】六份真檔自動導入

## 2-1 有沒有現成匯入程式 —— **有，12 支，不必從零新寫**

`flask_backend\ie_bulk_import.py`(17,408)／`ie_import_cutting.py`(14,323)／
`ie_import_header_full.py`(22,873)／`ie_import_header_multi_eolr.py`(17,530)／
`ie_reimport_cutting.py`(13,391)／`import_ds01.py`／`import_ds02.py`／
`import_ds03_batch.py`(20,918)／`import_ie_full_sheet.py`／`import_jun_ie.py`／
`import_ds04.py`／`spec_gate_import.py`。
API：`/api/ie/import/search`(985)／`/api/ie/import/zones`(995)／`/api/ie/import/apply`(1004)。
★**未驗它們能不能吃那六份**（本輪只查不改）。

## 2-2 六份檔在不在 `JIM_SOURCE_FILES` —— 🔴 **不在（找不到「六份真檔」）**

該目錄實得 **14 個檔**，內容是**編制表**與 **IE 規格文件**，不是六份 IE 真檔：
`1A單位_完整編製表模擬.xlsx`／`2026年8月份廠務组织編制.xlsx`／`GOLDEN_DATASET.xlsx`／
`IE表_完整模擬_12分頁.xlsx`（**模擬**不是真檔）／`廠務編制表_2026-06.xlsx`／
`編制表_14區塊完整模擬.xlsx`／`黃金模擬數據_整套跑通.xlsx`／
`*_原檔_含真名_20260806.md` 六份（`BIANZHI_SPEC`／`BIANZHI_BLOCKS`／`IE_SPEC`／
`IE_SPEC_FINAL`／`IE_COLUMN_SPEC`／`IE_COLUMN_FINAL`）。

★`00_FOUNDATION_LOCK.md` 多處引用「六份真檔」（F-107 電腦針車 19 欄定版、
F-104 生産目標、`IE_COLUMN_FINAL.md` 開頭「六份真檔全欄對比·多數決」），
但**檔案本體在哪，帳上沒有**。
**→ 需中樞指明六份真檔的實體路徑，否則第二項無法開工。**

## 2-3 Model／ART 怎麼建、鞋名從哪取 —— **需中樞裁**（規格未定）

## 2-4 「能導就導、跳過並列清單」—— **做得到**（既有匯入程式已有逐列處理結構），
但**未實測**其跳過清單的輸出格式。

---

# 【三】272 欄逐格驗收

| 問 | 實得 |
|---|---|
| 3-1 框架夠不夠 | **夠，不必新寫**：`flask_backend\tests\` **51 支** ＋ 根目錄 **58 支**；**57 處** `from playwright`；已有逐格走訪骨架（`test_c007c_system_flow.py`／`test_c007c_crud_six.py`／`run_ie_tests.py`）|
| 3-2 用哪個庫 | **129 真形狀複本**：`layout_sandbox_5010.db`（已 migrate，56 表，`ie_process` 10,295 列）|
| 3-3 一輪跑得完幾區／context 會不會爆 | 🔴 **會爆**。實得單輪 relay round 最長 **1 小時 45 分**（`2026-08-06T18:33:50 → 20:18:49`），而 272 欄逐格需**逐格記錄**。**→ 必須切批**，每批一段（cutting／stitching／assembly／stf）並各自寫 `FILL_RESULT` 分片 |

---

# 【四】權限操作

| 問 | 實得 |
|---|---|
| 4-1 manager CRUD | `app.py` 內 `_require_manager()` 守門 **6 處以上**（512／535／559／574／580／699）＋ `_can_edit_ie(header_id)`(233) ＋ `/api/ie/<id>/can_edit`(742)。★**逐端點對照「新增/編輯/刪除」缺哪些，本輪未做**（需逐端點列，屬第三項的工作量）|
| 4-2 「存」與「備份」 | 備份程式 **6 支**（`db_backup.py` 24,719／`daily_backup.py`／`bootstrap_backup.py`／`backup.py`／`pre_update_backup.py`／`atlas_backup_task.bat`）＋ 畫面 `/backup-admin`(1606) ＋ `/api/recalc/cutting/backups`(953)、`recalc_cutting_rollback`(964)。**存**走 `/api/model/<id>/ie_row`（PUT）與 `POST /ie_rows`（整批一交易）|

---

# 【五】48 小時長跑的機制 —— ★**這一節是最大風險**

## 5-1 排程現況

```
SMARTPN_QUEUE_RESUME   Status=Ready  Schedule=Daily, Repeat every 2h, duration 24h
                       Last Run Time = 2026/8/7 13:59:35   Last Result = 0
                       Next Run Time = 2026/8/7 15:45:00
                       Task To Run   = D:\smartpn-secrets\runner\queue_resume_daily.bat
SMARTPN_AUTO_RUN       Last Run = 2026/8/7 07:30:01  Result = 0  （只重生 CURRENT_STATE，不讀隊列）
```

## 5-2 quota

自癒機制**已實作**（`auto_resume.bat`）：quota marker（`quota`／`usage limit`／
`rate limit`／`limit reached`／`insufficient`）→ **不計入 round** → 先降級模型層級 →
全部被擋則 `R00_QUOTA_SLEEP_SEC=900`（15 分）後重試，**forever**。
實得 log 中 **quota marker 觸發 0 次**（只有 START 行印出設定值）。
★真正停過的一次是 **`R00_MAX_ROUNDS=24` 觸頂**：
`[2026-08-01T04:45:31] STOP: max progress rounds reached (24); queue NOT done`。
**→ 48 小時要跑，`R00_MAX_ROUNDS=24` 必須先調高，否則會在中途停死。**

## 5-3 QUEUE_STATE 續跑可靠嗎 —— 🔴 **實得：31 次只成功 2 次**

```
queue_resume_log.txt：QUEUE_RESUME START 31 次
  exit=0  2 次   （queue already done, OR relay launched）
  exit=1  0 次
  exit=2  0 次
  exit=3  28 次  ← 「skipped: a claude.exe is already working this worktree」
```

★★**這是 48 小時無人長跑的頭號阻礙**：排程每 2 小時觸發一次，
但**只要工作區上有任何一支 claude.exe 在跑，它就跳過**（防雙寫，設計正確）。
本機**常態同時開 2〜3 個 claude 視窗**（本輪實得 3 個）→ 排程實際上幾乎永遠不接手。

**其餘已知失效（帳上有，未修）**：
- **F-150**：relay 的 `:loop` **只認 `QUEUE_DONE.flag`，根本不讀 `QUEUE_STATE.md`**；
  讀那個檔的 `queue_resume.py` **只在啟動時判一次**。
- **F-151**：relay 的桌面匯出 leak 探針 `print('hits=len(h))` —— `%` 在 .bat 未跳脫 →
  `SyntaxError: unterminated string literal` → 被當成「leak 沒過」。
  ★**至今未修**，log 末尾仍看得到這個 traceback，`EXPORT SKIP` 照樣發生。

**現值**：`QUEUE_STATE=QUEUE_DONE`（P 隊列已收）、`D:\smartpn-secrets\QUEUE_DONE.flag` **不存在**。
→ 現在啟動 relay 會**讀到 QUEUE_DONE 而不啟動**；要開新隊列必須先把 `QUEUE_STATE` 改回 `RUNNING`。

## 5-4 ★哪些工作「一定會停下來等人」（中樞先裁掉才跑得動 48 小時）

| # | 會停的點 | 為什麼 |
|---|---|---|
| 1 | **中樞審圖／審清單** | 先前每一批都要「截圖送中樞審過才執行下一項」 |
| 2 | **②類動作**：merge release／推 `approved_commit`／碰真 129 | 需署名放行（如 PR-114）|
| 3 | **獨佔驗證撞到活的 claude.exe** | R26 禁止自行裁「可以殺」→ 必停下回報（且排程本身也會 exit=3 跳過）|
| 4 | **`QUEUE_STATE` 與 `QUEUE_DONE.flag` 不一致** | F-150：兩個真相源，relay 只認 flag |
| 5 | **leak gate L5**：新增未具名二進位（截圖）| fail-closed，必須人來具名切結 |
| 6 | **規格未定版的格子** | 本檔【一】列出的 1-3／1-4／1-5 三項、【二】2-2／2-3 —— 沒裁就沒有完成條件 |
| 7 | **`R00_MAX_ROUNDS=24` 觸頂** | 實得 2026-08-01 停過一次 |

---

## ⑥ 未完成

本輪只做探測，**未動任何碼**，亦未動 `HANDOFF_20260807_F/G` 所列的 S1-1〜S1-5
與「填滿的 IE 表」。

## ⑦ 待裁清單（★開 48 小時隊列前必須全部裁掉）

1. 「缺 80 欄」＝ schema 加欄 還是 `get_zone_cols` 清單加項（1-1）
2. 序號 存欄位 還是 即時算（1-3；現況同分區 seq 重複 1,957 組）
3. 目標產能(EOLR) 放哪一張段層表（1-4；三張候選全空）
4. 裁斷段設備種類字典從哪來 ＋ `Assembly/打磨机` 重複 ＋ 段名對應（1-5）
5. 六份真檔的實體路徑（2-2）
6. 匯入時 Model／ART 建法與鞋名取法（2-3）
7. `R00_MAX_ROUNDS` 要調到多少（5-2）
8. **人機共用工作區的獨佔策略**（5-3：exit=3 佔 28/31）
9. `QUEUE_DONE.flag` 與 `QUEUE_STATE` 誰是唯一真相源（F-150）
10. F-151 要不要在開跑前修（否則 48 小時的 STATUS 匯出全程無效）

## ⑧ 下一棒第一件事

```cmd
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
```
**然後看本檔⑦的 10 項待裁** —— 全部裁完才開隊列，否則會停在第 6 條。
