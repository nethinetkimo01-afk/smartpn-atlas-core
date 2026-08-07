# HANDOFF 2026-08-07 G（IE 線）—— 依 F-089 第 4 條九欄模板

> 接續 `HANDOFF_20260807_IE_F.md`。★**第零步（辨機＋獨佔）每次換場都要重做，不得沿用本檔。**
> ★**本檔所有 sha 都別信**，接手時當場 `rev-parse HEAD` vs `ls-remote` 對（R25）。

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **出口** | **`b97642b`**（`rev-parse HEAD` == `ls-remote origin mp-on-model-fill`，已複驗）|
| 入口 | `73cb523`（本 session 接手時當場對出來的，與交接單 F 記的一致）|
| 本 session commit | `bdd37e1`（段1 逐格輸入實得）→ **`b97642b`（四支 dump，已 push）** |
| origin/main | `3ae6e70`（未動）／`origin/release` `eafb4c8`（未動）|

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt` ／ 機器 **B（NB-JIM）**
★`C:\smartpn-atlas-core` 停用區全程未碰。埠只用 5010。
★**獨佔檢查結果：不獨佔**。本 session 的 `claude.exe` ＝ **10468**（父進程鏈
`powershell 664 → claude 10468 → cmd 16524 → explorer`）；同時另有 `claude.exe`
**10840**（07:45 起）與 **14816**（08:48 起）在跑。本輪只寫 `00_HANDOFF/`、`tools/`
與 repo 外的 `D:\smartpn-secrets\fill_shots\`（這是**我這一邊**的寫入範圍，可覆核）。

★**那兩個視窗動了什麼，本輪沒有查明**（F-032：「未查」≠「沒有」）。
原本要用進程後代枚舉去判，那支指令跑超過 120 秒被移到背景、最後被砍，
輸出檔 `tasks\bwo9eyycg.output` 只有 36 bytes、內容就一行
`===== claude 10840 的後代 =====`，**一筆結果都沒有**。
∴ 交接單 F ⑤那種「另一支 claude 並行一小時 ＝ 零影響」的實證，**本輪沒有重做**。
下一棒**不要假設零干擾**；要判就別用 `Get-CimInstance Win32_Process` 全表配對迴圈
（本機實測會超時），改用單次 `Get-CimInstance Win32_Process | Where-Object ParentProcessId -in …`
或直接比對 `git reflog` 與檔案 mtime。

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
set PYTHONIOENCODING=utf-8
```

## ④ 跑法（本 session 實跑）

```cmd
python tools\ie_sys_dump.py        :: 純讀，約 10 秒；產 IE_SYS_DUMP.csv 與 _三層.csv
python tools\ie_sys_dump_ui.py     :: 真點，約 5 分鐘；產 _列表頁.csv 與 _動作.csv
python data_leak_gate.py           :: 5/5 ALL GREEN（★本輪它真的擋下過一次，見⑤）
```

5010 由 `serve_sandbox_layout.py` 起（PID 14432，10:05:54 起），
庫 ＝ `%TEMP%\layout_sandbox_5010.db`（`me129_sandbox.db` 的複本 ＋ migrate），
`/api/health` 回 `{"env":"test","release_version":"eafb4c8","version":"1.6"}`。

## ⑤ 已完成與實得

### 隊列 A：四支 dump（`b97642b`，已 push）

| 檔 | 列數 | 對應規格 |
|---|---|---|
| `00_HANDOFF/IE_SYS_DUMP.csv` | 180 | `IE_SPEC.csv`（283）|
| `00_HANDOFF/IE_SYS_DUMP_三層.csv` | 27 | `SPEC_1_三層結構.csv` |
| `00_HANDOFF/IE_SYS_DUMP_列表頁.csv` | 7 | `SPEC_2_列表頁.csv` |
| `00_HANDOFF/IE_SYS_DUMP_動作.csv` | 104 | `SPEC_3_動作.csv` |

桌面副本（同內容）：`C:\Users\jim\Desktop\dump_給中樞\` ＋ `README.txt` ＋ 兩支程式。
★**差異表沒做**（令文明定由中樞跑 diff）。

**取值方式（都不是抄註解）**：分區＝真庫 `SELECT DISTINCT segment, zone FROM ie_process`；
欄＝`get_zone_cols()`；公式原文＝用 `sys.settrace` 實跑 `row_std()`／`ie_row_derive()`，
記下**真的被執行到**的那一行 return／賦值再抄原始碼；性質＝前端 `COL_META` 的 `k`
＋ `database.py` 的 `std_source` 那行運算式**直接 eval**（不重寫一份判斷）。

★**量測失準修了四個**（是我的量測有問題，不是系統行為）：
1. 點「編製表」把 iframe 導去 `/bianche`，之後每顆鈕都回報「點不到」→ 改強制 reload。
2. 語言鈕把 `ie_lang` 寫進 `localStorage`，後面每一列都變越文 → 每次重置回 `zh`。
3. 列表頁動作多半是改 **iframe** 的 location，外層 `page.url` 不變 → 改記內框換頁。
4. ★`/models` 那段**先把數字正規化成 `N` 再遮罩** → 鞋名 `1609ER` 變 `NER`，
   字串比對失效而字母部分仍是真名。**`data_leak_gate` L2 當場擋下 push（9 列全中）**，
   改成「先遮罩再正規化」後 5/5 全綠。**這一條是 gate 抓到的，不是我自己驗出來的**
   —— 我原本那份自製複驗（只擋 3 個手挑鞋名）給的是綠燈，那是 R6 的形狀。

### 隊列 B：段1 逐格輸入（`bdd37e1`，先前一版令文的任務，已收尾）

用 **header 36 的真名**（50 字、含 `Target Output` 尾巴、恰好 6 個 ART）建鞋型 →
`M1`(model_id=3)／`M2`(model_id=4) → M1 掛 3 個 ART → 分派 demo_ed。
24 格判定、紅 11 格。結果在 `00_HANDOFF/FILL_RESULT.md`
（xlsx 本體依 `.gitignore:79-81` 放 `D:\smartpn-secrets\fill_shots\`，**未用 `-f` 繞過**）。

★**兩個「真的打不進去」**（已停下記錄，未繞過）：
1. **M2 的三個 ART 掛不上**。`/models`「＋掛 ART」下拉是 `un.slice(0,500)`，
   header36 剩下三個未掛 ART 在未掛清單裡的索引是 **511／576／577**（未掛總數 585），
   下拉裡列不出來；無搜尋、無篩選、無分頁。
2. **右鍵「批次移轉 ART」是死鈕**：導向 `/models#transfer-<id>`，
   而 `models.html` 裡 `grep id="transfer"` 命中 **0**。

## ⑥ 未完成

| 項 | 狀態 |
|---|---|
| **收檔只做一半** | 令文寫的 `SmartPN_00_HANDOFF_0807_0442.zip` 在 Downloads **不存在**，實際包在 `files (8).zip` 內層。逐檔比對後**覆蓋會消失 1321 行**（`00_FOUNDATION_LOCK.md` 1183／`TASK_BOARD.md` 69／`IE_SPEC.csv` 41／`PROGRESS.md` 14／`129_CUTOVER_PLAN.md` 14）→ 只放進新檔與令文明說已更新的 `IE_SPEC.csv`，其餘四檔**未覆蓋**，等中樞裁 F-141 的 append-only 合併方式。明細見 `QUEUE_STATE.md` 末段 |
| 段2〜段5（05／06／07 表逐格填 ＋ 送審動線）| 令文中途改為「只產 dump」→ **停止**，未做 |
| S1-1〜S1-5 三項修 | 未動（令文明定只查不改）|

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| 那 5 張未追蹤截圖 | `351_f073`／`351_f104`／`352_f073`／`352_f104`／`353_f073` 仍未追蹤 → ★**全程不得 `git add -A`**（本輪未犯）|
| 含真鞋名的新截圖 | 全部留 `D:\smartpn-secrets\fill_shots\`，依 `BINARY_ATTESTATION.md` §三【反向具名】記錄，**一張未進 repo** |
| `test_ie_input_mother_flow` 33/4 ／ `test_c007c_newbie_3min` 20/2 | **既有**，PR-109 待裁，本 session 未動 |
| 本 session 未製造新的未解紅 | `data_leak_gate` 5/5；origin 未被污染 |

## ⑧ 待裁 → `PENDING_RULINGS.md`

| PR | 狀態 |
|---|---|
| **收檔的四個會掉行的檔怎麼合併** | 🔴 **待裁**（F-141 只寫了 `00_FOUNDATION_LOCK.md`，另三個沒寫）|
| `QUEUE_DONE.flag` 要不要重建 | 🔴 仍待裁（本輪開場檢查：**本來就不存在**，未重建）|
| PR-109（EOLR 軸獨立 vs F-059 鏡射矛盾）| 🔴 仍待裁（既有）|
| `D-CUTOVER-01` 的兩種修法擇一 | 待裁（既有）|

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（★父進程鏈判自己 PID；本機常有多個 claude 視窗）
:: 2) 當場對接手點（★不要用 C:\smartpn-atlas-core）
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
:: 3) 5010 還在不在（不在就重起，庫會重新複製 → 段1 建的 M1/M2 會消失）
curl http://127.0.0.1:5010/api/health
```

**然後看中樞的 diff 結果**。四支 dump 已在 repo 與桌面，中樞跑完差異表才知道要修什麼。
★**修法由中樞裁定**（令文明定），不要自己挑一條開始改。

★**5010 的庫是開機時複製的**：`SANDBOX_FRESH` 預設 1 → **重起 server 就是一份全新複本**，
段1 建的鞋型／M1／M2／掛上的 3 個 ART **會全部不見**。要保留就別重起；
真要重跑 dump，`tools/ie_sys_dump.py` 自己會再複製一份，不需要動 5010。
