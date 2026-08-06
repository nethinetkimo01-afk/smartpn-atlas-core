# HANDOFF 2026-08-06 B（IE 線）—— 依 F-089 第 4 條九欄模板

> 本檔取代 `HANDOFF_20260806_IE.md`（那份第①欄寫 `dfcfe16`，**接手時實得已是 `e5775fe`，帳面落後兩顆**）。
> ★**第零步（辨機＋獨佔）每次換場都要重做，不得沿用本檔。**

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **出口** | **`33f1cb9`**（`rev-parse HEAD` 與 `ls-remote refs/heads/mp-on-model-fill` 逐字元一致，已複驗）|
| 入口 | `e5775fe`（★本輪接手時實得；**上一份交接單寫 `dfcfe16`，已腐爛**）|
| 本輪 commit | `33f1cb9`（一顆；leak gate 先 FAIL 後 amend 修掉，見⑦）|

★**別信這行 sha**，接手時當場跑 `rev-parse HEAD` vs `ls-remote` 對（R25）。

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt`（主庫 `D:\smartpn-core-clean`）／機器 **B（NB-Jim）**
★**警告**：`C:\smartpn-atlas-core` 是**已停用的舊血統工作區**（`DO_NOT_USE.md`，2026-07-16 中樞裁定），
本輪第零步差點落在那裡。**唯一有效 repo ＝ `Jimforsmartpn/smartpn-core`**。
臨時樹 `D:\smartpn-mp-bisect-wt` 仍在、未刪（2 個非本輪的未提交截圖）。埠只用 5010/5797/5798。

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```
★輸出擷取一律加 `PYTHONIOENCODING=utf-8`（R7：cp950 會把中文糊掉，本輪踩過一次）。

## ④ 跑法

```cmd
python flask_backend\tests\test_f047_correctness_gate.py     :: 44 綠/0 紅 exit 0（本輪實跑）
python flask_backend\tests\test_d1_unknown_zone_failloud.py  :: 7 綠/0 紅 exit 0（本輪實跑）
python flask_backend\tests\test_t1_full_fill.py              :: ★幕二期望值待重算（隊列第 2 項）
python flask_backend\tests\test_c007c_role_journeys.py       :: 55/0（幕三，引用不重造）
python flask_backend\tests\test_r11_lock_flow.py             :: 33/0（幕五，引用不重造）
```
★`test_d3_gongcai_zone.py` **已隨 D-3 回退移除**，不要再找它。

## ⑤ 已完成與實得

| 項 | 實得 |
|---|---|
| **F-131 回退 D-3** | 同材共裁分區整項移除：`CUTTING_ZONES_SPEC` 9→**8**、`CUTTING_ZONE_TYPE` 去 `'G'`、`get_zone_cols` type G 欄組**整段刪除**（不留死碼）、`row_std`／`row_normal_time` 分支移除。真庫實據 **0 列**（全表 20434）|
| **F-132 EMMA C→B** | ★**真缺陷**：真庫 EMMA 47 列中 **20 列 post 有值**，卻因掛 `C`（`post_fields_of('C')=[]`）**一欄都不畫且無錯誤訊息** |
| **守衛去寫死** | `f047` 的 `exp_posts` 先前寫死且把 EMMA 記成 0 組 ＝ **把真缺陷固化成期望值**；改為機械取得 `post_fields_of(CUTTING_ZONE_TYPE[zone])`，判準未放寬 |
| **回退守衛** | 同材共裁加回 `test_d1` 的 `GHOST` 名單 —— 有人把它加回分區清單，該條**當場轉紅** |
| **地基 append** | F-131〜F-134，機械複驗 **90 insertions / 0 deletions** |

## ⑥ 未完成（隊列，全部未動工）

| # | 項 | 備註 |
|---|---|---|
| 1 | 六分區凍結處置的 **CSV 部分** | `IE_SPEC.csv` 性質欄改 UNKNOWN **尚未做**（code 側已完成）|
| 2 | 幕二期望值重算 → 重跑 `test_t1_full_fill` | 563.2／STF 除數 18.947／post 七組 380／**不含同材共裁** |
| 3 | 補 7 條斷言 | 幕一 1-7／幕四改「裁斷機兩步鏈」／幕五 5-5／幕七 7-2〜7-5 |
| 4 | I-UI 介面層 | `IE_UI_SPEC.md` **已在 repo**（前一份交接單第⑧欄說它不在，**已失效**）|
| 5〜7 | I-B1 越文／I-G 截圖／I-H 出包 | 授權 ＝ PR-114；I-G 後直接產包 |

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| ★**leak gate 本輪 FAIL 一次** | 我在註解裡寫了鞋型名 → L2 判紅 **exit 1 擋 push**。依 gate 指示 **amend 改寫該 commit**（新 commit 刪除＝歷史裡還在）。重跑 **5/5 exit 0** 才 push。★**教訓：寫「誤判來源」時會很自然想引用真檔名稱，那就是洩漏** |
| `test_ie_input_mother_flow` 33/4 ／ `test_c007c_newbie_3min` 20/2 | **既有**，PR-109 待裁 |
| ★**本輪未製造任何新的未解紅。** | origin 未被污染（FAIL 那次沒推）|

## ⑧ 待裁 → `PENDING_RULINGS.md`

| PR | 題 |
|---|---|
| **新①** | ★**中樞「六個零資料分區」前提與實測不符**：真庫實得 **EMMA 47 列（20 列 post 有值）／Laser 25 列／折边 121 列** —— 這三個**有資料**，不該凍結。真正 0 列的是**同材共裁／移印／轉印／YINGHUI**。★凍結名單應改為這 4 個 |
| **新②** | **YINGHUI 術語撞號**：中樞語彙「結構 B」＝「基本欄＋post 欄群」，code 的 `type B` ＝固定 5 組。照字面改會**弄丟 F-021 明載的烘鞋垫/轉印鞋垫 2 組**。本輪**維持 `type D`** 並據實記，待裁代號歸屬 |
| **新③** | **`折邊`（繁）vs `折边`（簡）是兩個不同字串**：GHOST 名單收的是繁體那個；真庫 121 列是簡體。F-133 的「零證據」只對繁體成立 |
| **新④** | `ZONES_FALLBACK` 的 `折边` 追到 **`e84044b`「Clean baseline (history severed)」（2026-07-16）** ＝ **歷史切斷點，引入者不可考**（不是最近硬編）|
| PR-114 | I-H 的 release 推進 ＝ ②類，中樞明示授權，署名入帳 |

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（父進程鏈判自己 PID）
:: 2) 對接手點（★不要用 C:\smartpn-atlas-core，那是停用區）
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
```

**然後做隊列第 2 項（幕二期望值重算）**：`test_t1_full_fill.py` 裡有 8 處同材共裁引用要拿掉，
期望值改 **裁斷合計 563.2（不含同材共裁的 12.1）／STF 用 EOLR 190 除數 18.947／裁斷機 post 七組 ＝ 380**。
