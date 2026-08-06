# HANDOFF 2026-08-06 C（IE 線）—— 依 F-089 第 4 條九欄模板

> 本檔接續 `HANDOFF_20260806_IE_B.md`（那份出口寫 `33f1cb9`，**本輪接手實得已是 `3a21e2d`，帳面落後兩顆**）。
> ★**第零步（辨機＋獨佔）每次換場都要重做，不得沿用本檔。**

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **出口** | **`dd35060`**（`rev-parse HEAD` 與 `ls-remote refs/heads/mp-on-model-fill` **逐字元一致**，已複驗）|
| 入口 | `3a21e2d`（★本輪接手時當場對出來的；交接單 B 寫 `33f1cb9`，已腐爛）|
| 本輪 commit | `dd8687e`（隊列 2）→ `dd35060`（隊列 3，leak gate 先 FAIL 後 amend 補具名）|

★**別信這行 sha**，接手時當場跑 `rev-parse HEAD` vs `ls-remote` 對（R25）。

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt`（主庫 `D:\smartpn-core-clean`）／機器 **B（NB-JIM）**
★`C:\smartpn-atlas-core` 是**停用舊血統區**（`DO_NOT_USE.md`），本輪未碰。埠只用 5010/5797/5798。
★獨佔檢查實得：`claude.exe` 僅 PID 13600（本 session 自己，父進程鏈 cmd→explorer），`node.exe` 0 顆。

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```

★輸出擷取一律加 `PYTHONIOENCODING=utf-8`（R7 cp950）。
★`ATLAS_ALLOW_FAULT_INJECT=1` 只在 `test_t1_seven_asserts.py` 內設，**正式環境不得設**
（設了外面就打得進「讓存檔故意失敗」的參數）。

## ④ 跑法

```cmd
python flask_backend\tests\test_t1_full_fill.py            :: 32 綠/0 紅 exit 0（本輪重寫）
python flask_backend\tests\test_t1_seven_asserts.py        :: 46 綠/0 紅 exit 0（本輪新增）
python flask_backend\tests\test_f047_editor_manual_input.py:: 88 綠/0 紅（TGT-* 九條翻面，79→88）
python flask_backend\tests\test_r11_lock_flow.py           :: 33 綠/0 紅
python flask_backend\tests\test_c007c_system_flow.py       :: 25 綠/0 紅
python flask_backend\tests\test_f051_production_target.py  :: 26 綠/0 紅
```

★`test_d3_gongcai_zone.py` 已隨 D-3 回退移除，不要再找它。

## ⑤ 已完成與實得

### 隊列 2 · 幕二期望值重算（commit `dd8687e`）

`test_t1_full_fill.py` 由「湊段合計」改成**逐道照劇本原輸入建**，**32 綠 / 0 紅 exit 0**
（改前 13 綠 / 8 紅 exit 1）。

| 項 | 實得 |
|---|---|
| 分區 | 19 → **18**（F-131 移除同材共裁），驗收 **14** ＋ 凍結 **4**（F-135/F-136）|
| STF 除數 | 30 → **3600÷190 ＝ 18.947368**（F-130 五；先前用錯除數）|
| post 七組 | **真的建 7 列 `model_post_op` ＋ 值**（走 D-4 長表），Σ ＝ **400** |
| 四段 | 裁斷 **571.1／21.036666667**・針車 99.16／5.305333333・成型 49.5／3.65・STF 110.0／8.805555556 |
| 守恆 | CSA MP **29.992**・C2B MP **38.797555556**・PPH **3.0930**，三式差 **0.00e+00** |
| 總標時 | **不列驗收**（F-130 裁定 3），實得四段 Σ ＝ 829.76 |

★**裁斷合計採 571.1，不是交接指令口述的 563.2** —— 算術上兩者不可能同時成立，
根因見 **F-137 ／ PR-121**（劇本 `:45` 的「380(post七組)」是**六組**加總，漏第七組 `涂边` 20 秒；
F-124 掛著的「差 7.9」＝ `20 − 12.1`，同一件事）。**待中樞複核**。

### 隊列 3 · 補斷言七條（commit `dd35060`）

`test_t1_seven_asserts.py` **46 綠 / 0 紅 exit 0**。★**七條都不是「寫個斷言」就結束 ——
每一條底下都有一個真缺口要修**：

| # | 斷言 | 修掉的真缺口 |
|---|---|---|
| A-1 幕一 1-7 | 唯讀零可改入口 | （無缺口）唯讀頁**逐格枚舉 0 個可改格**、存檔鈕不顯示；前提自證：同頁 editor 開有 **85 格** |
| A-2 幕四 4-1 | 裁斷機兩步鏈真點 | ★`recalc()` 停在已作廢的 **F-073**、**沒在算生産目標** —— F-104 復活該欄後前端沒跟上，格子畫得出來值永遠空白 |
| A-3 幕五 5-5 | 直打 API 改鎖定版 | ★回的是 **HTTP 200 ＋ ok:false**，劇本逐字要求 **4xx**。改 **409**；整批口同樣被擋 |
| A-4 幕七 7-2 | 必填未填指名 | ★送審**零必填檢查**。新增 `model_review_precheck()`，指名到「段／分區／第幾道／哪一欄」|
| A-5 幕七 7-3 | 負數／文字／全形 | ★**全形靜默通過**：`float('１２３')` 實得 `123.0`，畫面顯示與存入值不同 |
| A-6 幕七 7-4 | 兩人同時改 | ★取數 API 不回版本戳 → 併發**結構上偵測不到**。新增 `row_version`（內容 sha256）|
| A-7 幕七 7-5 | 斷線整筆 rollback | ★畫面「一道一個交易」→ 斷線必留半套。新增 `POST /ie_rows` 整批端點 |
| A-8 | ★接線守衛 | 畫面存檔實測 **POST /ie_rows 1 次、PUT /ie_row 0 次**，body 每道都帶 `base_row_version` |

★**A-6 為什麼不用 `updated_at`**：它是 `datetime('now')`，**只有秒精度**。
兩人在同一秒內先後存同一道 → 兩次的 `updated_at` 字串完全相同 → 偵測失效，而且是安靜的。
本輪先用 `updated_at` 實作、**實測當場紅**，才改成內容雜湊。

★**A-4 的必填界線是業務真相**（`JIM_QUESTIONS` J-7-2-1）。真庫唯讀掃決定鬆緊，不憑感覺：

```
工序名稱空白  0 / 20434
裁斷機  三欄齊全 3403 ／整列全空 1117 ／填一半 1511   （共 6031）
針車/成型/STF  有值 11235 ／兩者皆空 2903            （共 14138）
```

一律要求「算得出標時」→ **四成裁斷道送不出審**。∴ 保守預設：**填一半才擋、整列全空只提醒**。
★另修掉：名稱欄若寫死 `process_name`，**整個裁斷段永遠送不出審**（機台分區畫面上是「部件名稱」）
→ 改為由 `get_zone_cols()` **資料驅動**。

## ⑥ 未完成（隊列 4〜7，全部未動工）

| # | 項 | 備註 |
|---|---|---|
| **4** | **I-UI 介面層**（`IE_UI_SPEC.md`）| 三段結構（凍結區/主計算區/post 可收合）、post 收合成徽章、兩層表頭＋表頭固定、數值欄 72px、分區小計在標題列右側、十一種狀態畫面、Enter/Escape/Tab。★判準：**裁斷機 post 七組時主計算區不橫捲** |
| 5 | I-B1 越文 | 欄位標題/按鈕/對話框/錯誤訊息/分區名/`process_name_vi`/`machine_type.name_vi`；無 vi 降級顯示 zh 並標示 |
| 6 | I-G 全畫面截圖 | 十一種狀態各一張，存 `screenshots/<批號>/` |
| 7 | I-H 出包 → 5010 | 重跑 pack drill ＋ bf → merge release → 推進 `approved_commit` → 產包擺桌面 → 部署 5010。授權 ＝ PR-114；★I-G 後**直接產包不停等**，README 註明「截圖未經中樞審查」＋截圖清單＋4 個零資料分區規格凍結 |

★**隊列 4 有現成的起點**：`ie_model_edit.html` 本輪已動過三處
（`recalc()` 補生産目標、`load()` 建 `ROW_VER`、`saveAll()` 改整批），**接著改版面即可**。

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| ★**leak gate 本輪 FAIL 一次** | 6 張新截圖**未具名為合成資料** → L5 判紅 exit 1 擋 push。**amend** 補進 `BINARY_ATTESTATION.md`（隔離庫、鞋名 `T7-SHOE`、ART `T7-ART-1` 全是測試自造）後 **5/5 exit 0** 才 push |
| ★**`git checkout --` 誤用一次** | 用它「還原紅向注入」時，把**尚未 commit 的測試檔改寫整個倒回 HEAD 舊版**。已重寫回來並複驗。**教訓：未 commit 的工作一律用備份複本還原，不要用 `git checkout --`** |
| `test_ie_input_mother_flow` 33/4 ／ `test_c007c_newbie_3min` 20/2 | **既有**，PR-109 待裁，本輪未動 |
| ★**本輪未製造任何新的未解紅** | 零回歸 16 支全綠；origin 未被污染（FAIL 那次沒推）|

## ⑧ 待裁 → `PENDING_RULINGS.md`

| PR | 題 |
|---|---|
| **PR-121** | ★**裁斷合計 571.1 vs 563.2**：劇本 `:45` 的「380(post七組)」是六組加總（漏 `涂边` 20）。F-124「差 7.9」根因結案。**口述的「563.2 且不含 12.1」在算術上不可能同時成立** |
| **PR-122** | `F-104` 復活生産目標後，`get_model_ie_sheet()` 的 **payload 欄鍵**要不要一起帶？三支既有守衛（`c007c_system_flow` F-2/F-5、`f051` T-3b）逐列掃這個鍵，加回去當場轉紅 → 本輪**維持不帶**、一條守衛都沒動 |
| **PR-123** | 送審必填的界線（填一半 vs 整列全空）＝ 業務真相，附真庫計數 |
| PR-114 | I-H 的 release 推進 ＝ ②類，中樞明示授權，署名入帳（**仍有效，隊列 7 靠它**）|

`JIM_QUESTIONS` 新增 **J-7-2-1**（必填界線）／**J-7-3-1**（全形擋下還是自動轉半形）／
**J-7-4-1**（併發要擋下還是給強制覆蓋鈕）。

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（父進程鏈判自己 PID）
:: 2) 當場對接手點（★不要用 C:\smartpn-atlas-core，那是停用區）
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
```

**然後做隊列第 4 項（I-UI 介面層）**，判準逐條照 `IE_UI_SPEC.md` §七的七條，
第一條就是**裁斷機 post 七組時主計算區不橫捲** —— 那是整個版面難題的本體。
★`test_t1_seven_asserts.py` 已經建得出「post 七組」的資料形狀，**版面驗收直接接它，不重造夾具**。
