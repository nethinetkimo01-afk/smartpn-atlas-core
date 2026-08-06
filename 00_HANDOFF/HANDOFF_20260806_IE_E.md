# HANDOFF 2026-08-06 E（IE 線）—— 依 F-089 第 4 條九欄模板

> 接續 `HANDOFF_20260806_IE_D.md`（那份出口寫 `cfc3ec4`，本輪又推進兩顆）。
> ★**第零步（辨機＋獨佔）每次換場都要重做，不得沿用本檔。**

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **出口** | **`1005d19`**（`rev-parse HEAD` 與 `ls-remote` 逐字元一致，已複驗）|
| 入口 | `3a21e2d`（本 session 接手時當場對出來的）|
| 本 session commit | `dd8687e`（隊列2）→ `dd35060`（隊列3）→ `9813ace`（交接單C）→ `6180225`（裁定 PR-121/122/123）→ `cfc3ec4`（隊列4）→ `7177c40`（交接單D）→ **`1005d19`（隊列4b PR-125）** |

★**別信這行 sha**，接手時當場跑 `rev-parse HEAD` vs `ls-remote` 對（R25）。

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt`（主庫 `D:\smartpn-core-clean`）／機器 **B（NB-JIM）**
★`C:\smartpn-atlas-core` 停用區，全程未碰。埠只用 5010/5797/5798。

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```
★輸出擷取加 `PYTHONIOENCODING=utf-8`（R7）。★`ATLAS_ALLOW_FAULT_INJECT=1` 只在測試內設。

## ④ 跑法（本 session 實跑，全綠）

```cmd
python flask_backend\tests\test_t1_full_fill.py            :: 32 綠/0 紅
python flask_backend\tests\test_t1_seven_asserts.py        :: 50 綠/0 紅
python flask_backend\tests\test_iui_layout.py              :: 26 綠/0 紅
python flask_backend\tests\test_pr125_dynamic_post.py      :: 20 綠/0 紅（★本輪新增）
python flask_backend\tests\test_f047_editor_manual_input.py:: 88 綠/0 紅
python flask_backend\tests\test_c007c_role_journeys.py     :: 56 綠/0 紅
python flask_backend\tests\test_r11_lock_flow.py           :: 33 綠/0 紅
:: 零回歸完整清單見 TASK_BOARD；本輪 **21 支全綠**
```

## ⑤ 已完成與實得（本 session）

| 隊列 | commit | 實得 |
|---|---|---|
| **2** 幕二期望值重算 | `dd8687e` | 32 綠/0 紅。18 分區（驗收14＋凍結4）、STF 除數 18.947368、post 七組 Σ400、裁斷 **571.1／21.036666667**、守恆三式差 `0.00e+00` |
| **3** 補斷言七條 | `dd35060` | 50 綠/0 紅。七條各修掉一個真缺口；新增 `POST /ie_rows`（整批一交易）、`row_version`（內容雜湊）、鎖定/併發 **409**、整批失敗 **500＋整筆 rollback** |
| — 裁定落地 | `6180225` | PR-121（571.1 定版）／PR-122（payload 帶 `production_target`，**F-073 正式失效**）／PR-123（必填只五欄）→ 地基 **F-138** |
| **4** I-UI 介面層 | `cfc3ec4` | 26 綠/0 紅。三段結構＋兩層表頭＋post 徽章＋十一種狀態元件＋Enter/Escape/Tab。主計算區右緣 **940px ≤ 容器 1568px** |
| **4b** PR-125 動態 post | `1005d19` | 20 綠/0 紅。畫面畫出**七組**、第 7 組 `op7`『强式片皮』填得進存得回、欄數 32、分區 **436.0** 兩邊一致 |

★**本 session 修掉的真缺陷（全部是「使用者會撞到但看不出原因」那一類）**：

1. `recalc()` 沒算生産目標（F-104 復活該欄後前端沒跟上，格子畫得出來值永遠空白）
2. `_coerce_mp` 讓**全形數字靜默通過**（`float('１２３')` ＝ 123.0）
3. `ie_row` 回應的 `ie_row_derive` 沒帶分區 → 衍生欄對裁斷段一律 None（庫裡對、回應說謊）
4. 取數 API 不回版本戳 → 「兩人同時改」**結構上偵測不到**
5. 畫面「一道一個交易」→ 斷線必留半套
6. 送審**零必填檢查**；名稱欄若寫死 `process_name` 會讓**整個裁斷段永遠送不出審**
7. **固定表頭壓住資料列**（`th … intercepts pointer events`）→ 改成表頭固定在**各自分區容器內**
8. 徽章欄寬度規則只寫 `td` 沒寫 `th` → 同一欄表頭 72px、資料格 104px
9. **動態 post 只在資料層成立**，畫面畫不出第 7 組（PR-125，class-1）

## ⑥ 未完成（隊列 5〜7）

| # | 項 | 起點／備註 |
|---|---|---|
| **5** | **I-B1 越文** | 文字目前**全硬編**在 `ie_model_edit.html` 的 `COL_META`／`#legend`／狀態訊息／後端錯誤句裡。後端已備料：`get_model_ie_sheet()` 每列帶 `process_name_vi`；**`post_fields` 已帶 `label_vi`**（PR-125 順手接出來的）；`machine_type` 表有 `name_vi`。判準：**無 vi 值降級顯示 zh 並標示**（如淡色括號），不空白。持久化 `localStorage('ie_lang')` |
| 6 | I-G 全畫面截圖 | 十一種狀態各一張。★已產出並具名：`screenshots/iui_layout/` 4 張、`screenshots/pr125_dynamic_post/` 2 張、`screenshots/t1_seven_asserts/` 6 張 |
| 7 | I-H 出包 → 5010 | 重跑 pack drill ＋ bf（**不得沿用** 87/47）→ merge release → 推進 `approved_commit` → 產包 `deploy_129_<日>_<時>_<sha>` 擺桌面（附操作卡/手冊/`MODEL_SETUP_GUIDE`）→ 部署 5010。授權 ＝ **PR-114**。★README 註明「截圖未經中樞審查」＋截圖清單＋**已知限制：4 個零資料分區規格凍結** |

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| ★leak gate FAIL 一次（隊列3）| 截圖未具名 → L5 判紅 exit 1；amend 補 `BINARY_ATTESTATION.md` 後 5/5 才 push |
| ★`git checkout --` 誤用一次 | 把**尚未 commit** 的改寫倒回 HEAD 舊版。**未 commit 的工作一律用備份複本還原** |
| `test_ie_input_mother_flow` 33/4 ／ `test_c007c_newbie_3min` 20/2 | **既有**，PR-109 待裁，本 session 未動 |
| ★**本 session 未製造任何新的未解紅** | 零回歸 **21 支全綠**；origin 未被污染 |

## ⑧ 待裁 → `PENDING_RULINGS.md`

| PR | 狀態 |
|---|---|
| PR-121／122／123 | ✅ 已裁並落地（地基 **F-138**）|
| PR-124（必填以實作實際有的欄為準）／PR-125（動態 post 接畫面）| ✅ 已裁並落地（地基 **F-139**）|
| PR-109（`紅向①-b` EOLR 軸獨立 vs F-059 鏡射互相矛盾）| 🔴 **仍待裁**（既有，非本輪產生）|
| PR-114（I-H 的 release 推進 ＝ ②類）| ✅ 授權有效，隊列 7 靠它 |

`JIM_QUESTIONS` **目前無待 Jim 項目**（三題由中樞代答結案）。

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（父進程鏈判自己 PID）
:: 2) 當場對接手點（★不要用 C:\smartpn-atlas-core）
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
```

**然後做隊列第 5 項（I-B1 越文）**。
★骨架直接沿用 `test_iui_layout.py`／`test_pr125_dynamic_post.py`（隔離庫＋Playwright＋截圖），
**不重造夾具**。判準逐條照 `IE_UI_SPEC.md` §六：
涵蓋「欄位標題／按鈕／對話框／錯誤訊息／分區名／狀態文字／`process_name_vi`／`machine_type.name_vi`」；
不涵蓋「使用者輸入的文字、備註內容」；**無 vi → 降級顯示 zh 並標示，不空白**。
