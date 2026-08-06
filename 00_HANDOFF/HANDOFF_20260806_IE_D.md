# HANDOFF 2026-08-06 D（IE 線）—— 依 F-089 第 4 條九欄模板

> 接續 `HANDOFF_20260806_IE_C.md`。★**第零步（辨機＋獨佔）每次換場都要重做，不得沿用本檔。**

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **出口** | **`cfc3ec4`**（`rev-parse HEAD` 與 `ls-remote` 逐字元一致，已複驗）|
| 入口 | `3a21e2d`（本輪接手時當場對出來的）|
| 本輪 commit | `dd8687e`（隊列2）→ `dd35060`（隊列3）→ `9813ace`（交接單C）→ `6180225`（裁定落地）→ `cfc3ec4`（隊列4）|

★**別信這行 sha**，接手時當場跑 `rev-parse HEAD` vs `ls-remote` 對（R25）。

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt`（主庫 `D:\smartpn-core-clean`）／機器 **B（NB-JIM）**
★`C:\smartpn-atlas-core` 停用區（`DO_NOT_USE.md`），全程未碰。埠只用 5010/5797/5798。

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```
★輸出擷取一律加 `PYTHONIOENCODING=utf-8`（R7 cp950）。
★`ATLAS_ALLOW_FAULT_INJECT=1` 只在 `test_t1_seven_asserts.py` 內設，**正式環境不得設**。

## ④ 跑法

```cmd
python flask_backend\tests\test_t1_full_fill.py            :: 32 綠/0 紅
python flask_backend\tests\test_t1_seven_asserts.py        :: 50 綠/0 紅
python flask_backend\tests\test_iui_layout.py              :: 26 綠/0 紅（★本輪新增）
python flask_backend\tests\test_f047_editor_manual_input.py:: 88 綠/0 紅
python flask_backend\tests\test_f047_correctness_gate.py   :: 44 綠/0 紅
python flask_backend\tests\test_c007c_role_journeys.py     :: 56 綠/0 紅
python flask_backend\tests\test_f051_production_target.py  :: 27 綠/0 紅
python flask_backend\tests\test_r11_lock_flow.py           :: 33 綠/0 紅
```

## ⑤ 已完成與實得

### 中樞 2026-08-06 三條裁定已全部落地（commit `6180225`，地基 **F-138**）

| PR | 落地 |
|---|---|
| **PR-121** | 571.1／21.036666667 **定版**（563.2 作廢）。F-137 轉「已裁定」|
| **PR-122** | `get_model_ie_sheet()` 每列**帶** `production_target`（值可為 null）→ **F-073 正式失效**。三支守衛翻面：`c007c_system_flow` F-2/F-5、`f051` T-3a/b＋新增 **T-3c** |
| **PR-123** | 送審必填**只五欄**。名稱欄不再必填、水蜘蛛不驗、「整列全空 vs 填一半」判準整個移除 |

`JIM_QUESTIONS` 三題由中樞代答結案，**該檔目前無待 Jim 項目**。

### 隊列 2（`dd8687e`）· 幕二期望值重算 —— 32 綠 / 0 紅

18 分區（驗收 14 ＋ 凍結 4）；STF 除數 **18.947368**；post 七組真建（Σ400）；
裁斷 **571.1／21.036666667**、CSA MP 29.992、C2B MP 38.797555556、PPH 3.0930，守恆三式差 `0.00e+00`。

### 隊列 3（`dd35060`）· 補斷言七條 —— 50 綠 / 0 紅

七條各修掉一個真缺口：`recalc()` 沒算生産目標／全形靜默通過／`ie_row` 回應衍生欄全 None／
取數 API 不回版本戳／畫面一道一交易／送審零必填檢查／名稱欄寫死讓整個裁斷段送不出審。
新增 `POST /api/model/<id>/ie_rows`（整批一交易）、`row_version`（內容雜湊，非 `updated_at` 秒精度）、
鎖定/併發回 **409**、整批失敗回 **500 + 整筆 rollback**。

### 隊列 4（`cfc3ec4`）· I-UI 介面層 —— 26 綠 / 0 紅

| §七判準 | 實得 |
|---|---|
| 1 主計算區**不橫捲** | 最右欄右緣 **940px ≤ 容器 1568px**（整表 1892px）|
| 2 橫捲時凍結區貼左 | 捲到底後 序號 x=0／名稱 x=40 整格可見；材料類別右緣 **−477** 已捲出（前提自證）|
| 3 post 徽章 | 5 個徽章＋1 個無值佔位；點開三欄，理論人數唯讀 |
| 4 分區小計 | 畫面 296／9.866667 ＝ 後端 `zone_ie_sec`／`zone_theory` |
| 7 Tab／Enter／Escape | 20 個灰底欄 `tabindex=-1`＋disabled；Escape 還原進頁值；Enter 真的存進去 |

欄寬：序號 **40px**、數值欄**全部 72px**、名稱欄 173px 彈性。
★修掉三個版面真缺陷（見 commit 訊息），其中②「固定表頭壓住資料列」是使用者會遇到
「這一格點不動」而完全看不出原因的形狀。

## ⑥ 未完成

| # | 項 | 備註 |
|---|---|---|
| **4-殘** | **PR-125**：`post_fields` 仍是靜態六組 | D-4 動態七組**只在資料層成立**，畫面畫不出第 7 組。要改是「後端清單＋前端 key＋存檔口」**一組三步**，拆開做會安靜地對不起來 |
| **5** | **I-B1 越文** | 欄位標題/按鈕/對話框/錯誤訊息/分區名/`process_name_vi`/`machine_type.name_vi`；無 vi **降級顯示 zh 並標示**（如淡色括號），不空白 |
| 6 | I-G 全畫面截圖 | 十一種狀態各一張。★`test_iui_layout.py` 已產出 4 張版面圖並具名，狀態圖待補 |
| 7 | I-H 出包 → 5010 | 重跑 pack drill ＋ bf → merge release → 推進 `approved_commit` → 產包擺桌面 → 部署 5010。授權 ＝ PR-114 |

★**隊列 5 的起點**：`ie_model_edit.html` 的文字目前全硬編在 `COL_META`／`legend`／狀態訊息裡；
後端 `get_model_ie_sheet()` 已帶 `process_name_vi`，`post_fields` 的 `label` 只有 zh
（`model_post_op` 有 `name_vi` 欄但未帶出）。

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| ★**leak gate FAIL 一次**（隊列3）| 截圖未具名 → L5 判紅 exit 1。amend 補 `BINARY_ATTESTATION.md` 後 5/5 才 push |
| ★**`git checkout --` 誤用一次** | 把**尚未 commit** 的測試檔改寫倒回 HEAD 舊版。**未 commit 的工作一律用備份複本還原** |
| `test_ie_input_mother_flow` 33/4 ／ `test_c007c_newbie_3min` 20/2 | **既有**，PR-109 待裁，本輪未動 |
| ★**本輪未製造任何新的未解紅** | 零回歸 18 支全綠 |

## ⑧ 待裁 → `PENDING_RULINGS.md`

| PR | 題 | 狀態 |
|---|---|---|
| PR-121／122／123 | 571.1／payload 帶鍵／必填五欄 | ✅ **已裁並落地**（F-138）|
| **PR-124** | `裁斷手工` 規格說四欄、code 的 `type M` 欄組**一個都沒有** → 暫定「必填 ＝ PR-123 界線 ∩ `get_zone_cols()`」| 🔴 待裁 |
| **PR-125** | `post_fields` 要不要接上 D-4 動態清單（畫第 7 組）| 🔴 待裁 |
| PR-114 | I-H 的 release 推進 ＝ ②類，中樞明示授權 | ✅ 有效，隊列 7 靠它 |

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（父進程鏈判自己 PID）
:: 2) 當場對接手點（★不要用 C:\smartpn-atlas-core）
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
```

**然後做隊列第 5 項（I-B1 越文）**。判準：切越文後**欄位標題、按鈕、對話框、錯誤訊息、
分區名、工序名、機種名全部越文**；**無 vi 值降級顯示 zh 並標示**（不空白）。
★`test_iui_layout.py` 的骨架可直接沿用（隔離庫＋Playwright＋截圖），不重造夾具。
