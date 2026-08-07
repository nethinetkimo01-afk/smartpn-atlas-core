# HANDOFF 2026-08-07 F（IE 線）—— 依 F-089 第 4 條九欄模板

> 接續 `HANDOFF_20260806_IE_E.md`。★**第零步（辨機＋獨佔）每次換場都要重做，不得沿用本檔。**
> ★**本檔所有 sha 都別信**，接手時當場 `rev-parse HEAD` vs `ls-remote` 對（R25）。

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **出口** | **`d550ca6`**（`rev-parse HEAD` == `ls-remote origin mp-on-model-fill`，已複驗）|
| 入口 | `ee9ab7b`（本 session 接手時當場對出來的；交接單當時記 `origin/main=fe4350c`，實得 `5cf8e43` ＝ 交接單被它自己那顆 commit 落後 1 顆）|
| 本 session commit | `789b0db`（隊列2）→ `eafb4c8`（隊列3）→ `3ae6e70`（RELEASE_GATE，在 origin/main 之上）→ **`d550ca6`（收隊）** |
| **origin/release** | **`eafb4c8`** ／ **`approved_commit`** ＝ **`eafb4c8`** ／ `last_good` ＝ `9c1e8e6`（未動）|
| ★P-3 | `dccef11` **由另一個視窗完成**，本棒 ls-remote 對出已在 origin → **未重做** |

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt`（主庫 `D:\smartpn-core-clean`）／機器 **B（NB-JIM）**
★`C:\smartpn-atlas-core` 停用區全程未碰。埠只用 5010／5797／5798。

★**本機同時有多個 claude 視窗是常態**（本輪實得三個）。編制表線在
`D:\smartpn-wt-bianzhi-spec`（分支 `bianzhi-spec`），**與本樹是同一個 repo 的不同 worktree**。

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
set PYTHONIOENCODING=utf-8
```
演練另需：`ATLAS_DRILL=1`／`ATLAS_FIXTURE_DB=D:\smartpn-secrets\sandbox\me129_sandbox.db`／
`ATLAS_OLD_TREE_REPO=C:\smartpn-atlas-core`。
★**八步化之後新增四個必注入的隔離變數**（不注入 → 演練污染正式資產）：
`ATLAS_BK_LOCAL`／`ATLAS_BK_HUB`／`ATLAS_BK_ACER`／`ATLAS_ROLLBACK_BAT`
（`test_deploy_129_pack_drill.py::sim_env` 已自動注入並有模組層 assert 擋死）。

## ④ 跑法（本 session 實跑，全綠）

```cmd
python flask_backend\tests\test_129_backup_rollback.py   :: 32 綠/0 紅
python flask_backend\tests\test_129_pack_steps.py        :: 23 綠/0 紅
python _rb129_drill.py                                   :: 11 綠/0 紅（rollback 實際演練）
python test_deploy_129_pack_drill.py                     :: 87/87（★前景獨佔，約 9 分鐘）
python test_129_scenario_bf.py                           :: 51 綠/0 紅
python _q6_walkthrough_5010.py                           :: 19 綠/0 紅（需先起 5010）
```
閘門（★需先起隔離 server；起法見 `hub_gate.py` 檔頭）：
```cmd
:: 隔離庫要先 brand kind=test，否則 breaker_gate 正確地拒跑（exit 3）
:: hub_gate 需要帳號 jim/admin123(admin)、gate_de/g123(data_entry)、tongcai/x(read_only)
python hub_gate.py            :: 83/83（HUB_GATE_BASE=http://127.0.0.1:5798）
python breaker_gate.py http://127.0.0.1:5798   :: 7 項全擋
python data_leak_gate.py      :: 5/5（★掃「待 push commit」，不是暫存區 → 先 commit 再判）
```

## ⑤ 已完成與實得（本 session）

| 隊列 | commit | 實得 |
|---|---|---|
| **2** 多地備份／八步／rollback | `789b0db` | `129_CUTOVER_PLAN` 第六部第 1／2／3 項原標「待實作」＝**動到正式機資料的保護實際上不存在**。新增 `_backup_129.py`／`_smoke_129.py`／`_rollback_129.py`＋`atlas_129_rollback.bat`。守衛 32 綠/0 紅，**四條紅向全部實測會紅**。rollback **實際演練 11 綠/0 紅**：10295 →（真的刪 500 列）9795 → 還原 10295，Σ 1836.18 一併回復 |
| **3** 重跑 pack drill＋bf | `eafb4c8` | ★**第一次重跑 87/87 全綠但綠得沒有意義** —— 鏡像區三個備份地一個檔都沒有。定因兩個真缺陷（見下）。修後 pack drill **87/87**、bf **51/0**、新守衛 `test_129_pack_steps.py` **23/0** |
| **4** 出包＋5010 | `3ae6e70`／`d550ca6` | 三閘門 5/5＋83/83＋7 項全擋；release **純 FF** `bd5c412..eafb4c8`；`approved_commit`→`eafb4c8`（只動一檔 3 增 3 刪）；包在桌面 `deploy_129_20260807_1004_eafb4c8`（`gate_aligned=True`）；5010 health `release_version=eafb4c8`，動線 19 綠/0 紅 |

★**本 session 修掉的兩個真缺陷（都是「綠燈與事實脫鉤」）**：

1. **八步接錯 `run_all`，在真正的安裝路徑上是死碼**。`_pack_main.Pack` 繼承 `Deploy` 卻
   **覆寫 `run_all` 並自己抄了一份步驟表** → ②備份／③停服務／⑦冒煙／⑧完整性
   在現場雙擊那條路上一次都不會跑，而 pack drill **照樣 87/87 全綠**
   （那 87 條驗「裝完之後對不對」，沒有一條在問「安裝走過哪幾步」）。
   修法（R25）：抽 `Deploy.core_sequence()` 為**唯一**步驟表，`Pack` 吃它。
2. **冒煙4 會讓 129 首裝被自己擋掉並自動還原**。`data_entry` 是唯一有 `ie_edit` 的角色
   （manager 只有 `audit`/`base_data`），F-032 明訂編輯者只能編輯派給自己的 →
   臨時 `_smk_ed` 沒有分派 → 必然被擋。修法：暫時分派、用完精準移除（完全可逆）。

★**中樞裁定 1（另一支 claude.exe 14816 並行一小時）已結案 ＝ 零影響**，實證非推論：
它的寫入 10 次／相異檔 7 個全在 `D:\smartpn-wt-bianzhi-spec\00_HANDOFF\` ＋ 自己 scratchpad；
對 `mp-model-wt`（3 條）與 `smartpn-secrets`（6 條）**全部唯讀**；
`atlas_psim129`／`atlas_backup`／`deploy_129`／`core-clean` 命中 **0**。
包內 12 個驅動檔正規化後 sha256 **全同**（差異純為 CRLF/LF，`內容真的不同的檔 ＝ 無`）；
origin tip vs 核可版**非文件檔差異 0**；bundle 解出 `eafb4c87da68`。

★**中樞裁定 3 已入 `DEFECT_LOG.md` 的 `D-CUTOVER-01`**（append-only 機械複驗 46 增 0 刪）。

## ⑥ 未完成 —— ★★**這一版包已被 Jim 擋下不放行**

**Jim 2026-08-07 令：一次盤完，不等他再點。兩份清單 ＋ 三項修完，才談重新出包。**

| # | 項 | ★本棒已查到的根因（**不要重考古**）|
|---|---|---|
| **一** | 逐函式能力對照（F-095 那份自標不完整，重做）| **基準已取實，中樞給的行數是錯的**：`ie_cell_detail.html` 實得 **2756 行**（非 2710）、`ie_model_edit.html` 實得 **1199 行**（非 505）。機械基準見下表 |
| **二** | 逐控件真點 → `UI_CONTROL_INVENTORY_REAL.md` | ★**必須用 129 真形狀複本**。備料有坑，見⑦ |
| **三-1** | F-077 鞋名接顯示層 | **根因已定位**，見下 |
| **三-2** | Model 管理頁 MP 改衍生鎖死 | **根因已定位**，見下 |
| **三-3** | 插入／刪除／拖拉排序工序 | **根因已定位**，見下 |

### ★一的機械基準（本棒實跑，可複跑）

| 檔 | 行 | `function` | `on*=` | `addEventListener` | `/api/` | `ctx-` |
|---|---|---|---|---|---|---|
| `ie_cell_detail.html` | 2756 | **120** | **91** | 10 | 32 | 0 |
| `ie_model_edit.html` | 1199 | **48** | **14** | 4 | 9 | 0 |
| `ie_interface.html` | 1193 | 68 | 47 | 2 | 15 | 0 |
| `ie_list.html` | 478 | 24 | 6 | 4 | 12 | **10** |

★**這張表只是基準不是結論**：數量差不等於能力差（可能改名、可能移到別處）。
逐項比對還沒做 —— **本棒查到這裡，沒有下結論**（Jim 明令：查不完就說查到哪一行）。

### ★三-1 F-077 鞋名：根因（`database.py`，本棒實讀）

```
3605-3607  models = SELECT id, model_key, display_name FROM model      ← ★讀的是 model.display_name
3652       'shoe': m['display_name'] or ''                             ← 已指派 Model 的路徑
3675-3679  SELECT h.model_name AS shoe ... WHERE a.model_id IS NULL
           'shoe': r['shoe'] or ''                                     ← 🔴 未指派路徑＝ob_header 原文
```
★**Jim 看到的就是未指派那條路**：129 實得 **588 個 ART 有 587 個未指派**
（`database.py:3668` 自己記著這件事）→ **列表頁幾乎每一列都走 `unassigned`**
→ 吃 `h.model_name` 原文（含 `Target Output: 480 Prs / 8H`），
且 `ie_list.html:214` 畫 `u.shoe` **沒有 rowspan、每個 header 各一列** → 「同鞋型三列」。
**兩處都要修，只修 3652 那條沒有用。**

### ★三-2 Model 管理頁 MP：根因（`models.html`，本棒實讀）

```
130-132  '<div class="mps"><label>MP（舊層 · 已被 IE 秒衍生取代）→</label>'
         + mpCell(...) ×3 + '<button ... onclick="saveMp('+m.id+')">存 MP</button>'
166-167  <input class="mp-e" ... placeholder="未填" disabled>          ← 六格 EOLR 版
180      querySelectorAll('.mp-e[...]').forEach(i=>{ i.disabled=!on; ...})  ← 🔴 這行把它解鎖
```
★「畫面標了已被取代卻仍可打字」的機械原因就是 **180 行的 `toggleEdit` 會把 `disabled` 拿掉**。
衍生層取數鏈**已經存在**：`model_ie_process` → `zone_rollup()`
（`database.py:3634-3646`，`list_ie_blocks` 用的就是它）→ **照 D-42 接這一份，不要再寫一份**。

### ★三-5（S1-5）post 徽章與欄位對不上：根因（`ie_model_edit.html`，本棒實讀）

```
590  tb.querySelectorAll('[data-pv=...]').forEach(e=>{ e.style.display = on?'':'none'; });
594  // ★colspan **恆為 3**（含隱藏的兩欄）：隱藏欄寬度為 0，收合時視覺上仍只蓋住徽章那一格，
596  if(h1) h1.setAttribute('colspan','3');
751  h+='<th data-ph1="..." colspan="3"'                       ← 建表時也恆 3
773  '<th class="num" data-pv="..."'+(on?'':' style="display:none"')  ← hdr2 隱藏兩欄
```

🔴 **594 行那句註解的前提是錯的**：`display:none` **不是「寬度為 0」**，
它把儲存格**整個從表格的欄格線裡拿掉**。於是收合狀態下
**hdr1 宣告跨 3 欄、hdr2 實際只剩 1 欄** → 每一個收合的 post 組都讓徽章往右**多漂 2 欄**。

★**這就是「合成三組看不出來、真形狀六組爆開」的機械原因**：漂移量 ＝ 收合組數 × 2，
三組時前兩個徽章還壓得到欄、六組時後四個徽章全被推到右側沒有對應欄
（＝Jim 實得的「貼补强／涂边烘毛边／热压／磨皮 四個擠在右側」）。

**修法方向（兩者擇一，都要先驗）**：
① 收合時把 `data-pv` 那兩欄改成 `visibility:collapse` 或 `width:0` 的**保留欄**寫法
   （欄還在、只是不可見）→ colspan 3 才對得上；
② 或讓 `colspan` **隨可見欄數動態改**（收合 1／展開 3）。
★**不論選哪個，`test_iui_layout.py` 的「欄數判準 ＝ thead th 數」（C-007b②）必須仍成立** ——
那條契約是既有斷言在守的，別為了修版面把它弄壞。
★紅向（Jim 令）：**徽章數 ≠ 欄組數 → 必紅**；★驗收要 **post 六組以上**的真形狀分區截圖。

### ★三-3 插入／刪除／拖拉：根因

`ie_model_edit.html` grep `contextmenu|draggable|dragstart|刪除|插入|ctx-` → **命中 0**。
∴ 不是壞了，是**從來沒接**。`ie_list.html` 有 `ctx-` **10 處**（右鍵選單的既有實作）→
**照它的形狀接，不要自己造第二套**。判準照 `IE_UI_SPEC.md` 第四節。

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| ★★**驗收備料有坑** | **`me129_sandbox.db` 裡沒有 `ie_version` 表**（本棒實跑：`no such table: ie_version`；`ob_header`=199）。∴ 「用 129 真形狀複本截圖」**不能直接拿這份鏡像跑** —— 要先在**隔離複本**上跑 `database.init_db()`／migrate（M016 建表）＋ F-077 backfill，才會有 `display_name` 可讀。★**這件事本身就是 S1-1 的一部分**：129 現場也要靠 migration 才會有那張表 |
| ★中樞審過的截圖照不出問題 | 先前用 `IB1-SHOE`／`P3-SHOE` 這類合成乾淨名字 → **結構上不可能照出鞋名問題**。Jim 已明令合成資料的截圖不算數 |
| ★`restore()` 還原-3「碰巧為真」 | 已入 `DEFECT_LOG.md` `D-CUTOVER-01`，中樞裁**列 backlog 不動**，下一批修（兩種修法已寫在該條，**不接受第三種：把斷言調成永遠綠**）|
| 那 5 張未追蹤截圖 | `351_f073`／`351_f104`／`352_f073`／`352_f104`／`353_f073` 仍是未追蹤檔 → ★**全程不得 `git add -A`** |
| bf／drill 會覆寫既有截圖 | bf 跑完會動 202–208、211 共 8 張（真形狀、含真鞋名、未具名）→ 照 BINARY_ATTESTATION §一 **整批 `git checkout HEAD -- 00_HANDOFF/screenshots/` 還原，不進 push** |
| `test_ie_input_mother_flow` 33/4 ／ `test_c007c_newbie_3min` 20/2 | **既有**，PR-109 待裁，本 session 未動 |
| ★本 session 未製造任何新的未解紅 | 上述全綠；origin 未被污染 |

## ⑧ 待裁 → `PENDING_RULINGS.md`

| PR | 狀態 |
|---|---|
| **`QUEUE_DONE.flag` 要不要重建** | 🔴 **待 Jim 裁**。中樞裁定 4 說「出包完成 → 重建」，但**同一輪稍後 Jim 把這一版包擋下不放行**並開了新 S1 隊列 → **前提被推翻**，本棒**未執行**（flag 目前**不存在**；沒有 relay 在跑，零成本）|
| PR-109（`紅向①-b` EOLR 軸獨立 vs F-059 鏡射矛盾）| 🔴 仍待裁（既有）|
| PR-114（I-H 的 release 推進 ＝ ②類）| ✅ 授權有效，本輪隊列 4 靠它 |
| `D-CUTOVER-01` 的兩種修法擇一 | 待裁（A：還原末尾重起服務／B：改口徑）|

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（★父進程鏈判自己 PID；本機常有多個 claude 視窗）
:: 2) 當場對接手點（★不要用 C:\smartpn-atlas-core）
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
```

**然後照 Jim 2026-08-07「一次盤完」令做，順序建議：**

1. **先解決驗收備料**（⑦第一列）——沒有帶 `ie_version` 的 129 真形狀複本，
   S1-1 的紅向與截圖**都做不出來**，其餘全部卡在這裡。
   做法：`me129_sandbox.db` → 隔離複本 → `init_db()`／migrate → F-077 backfill → 起隔離埠。
   ★來源零寫入（`mode=ro` ＋ backup API），照 `_rb129_drill.py` 的既有做法。
2. **兩份清單**（Jim 明令先出清單）：逐函式能力對照 ＋ `UI_CONTROL_INVENTORY_REAL.md`。
   ★基準表已在⑥，**不要重數**。查不完就寫「查到第 N 行」，不下結論。
3. **三項修**：S1-1（★`unassigned` 那條路才是重點）→ S1-2（接既有 `zone_rollup`，不寫第二份）
   → S1-3（照 `ie_list.html` 的 `ctx-` 形狀接，不造第二套）。
4. 每項：紅向要**真的把保護拿掉看它會不會紅**，commit → `data_leak_gate` 判 exit code
   → push → `ls-remote` 複驗。

★**出包的四項前置目前全部成立**（三 sha 對齊、閘門全綠、演練齊備），
**唯一擋住的是這四項功能缺口**。修完重跑 pack drill＋bf＋三閘門（**舊數字一律作廢**）再出包。

---

## ⑩ 驗收條件改版（Jim 2026-08-07 令）＋ 可行性探針實得

★**唯一驗收物 ＝ 一份填滿的 IE 表**（真人操作、129 真形狀、逐格對），
**取代** pytest 全綠／狀態截圖／動線截圖。先前那些不再算驗收通過。

### ★探針實得（唯讀跑在 `me129_sandbox.db`，可複跑：`_probe_fillable.py`）

**A. 這份鏡像是 migration 之前的快照 —— 現行 app 在它上面根本起不來**

| 表 | 實得 |
|---|---|
| `ie_version` / `model` / `model_ie_process` / `model_mp` / `machine_type` | 🔴 **五張全部不存在** |
| `ob_header` / `ob_articles` / `ie_process` | 199 / 588 / 10295（在） |

∴ 「用 129 真形狀複本」的備料**一定要先 migrate**，否則連建 Model、掛 ART、選機器名稱
（二層下拉吃 `machine_type`）都做不到。**這是所有 S1 項目的共同前置，不是 S1-1 專屬。**

**B. 分區數與令文對不上（令文 8/4/2/4，實得 9/4/4/5）**

| 段 | 令文 | 鏡像實得（distinct zone）|
|---|---|---|
| 裁斷 | 8 | **9**：`裁斷機8068` `ATOM92` `EMMA42` `YINGHUI13` `裁斷手工17` `水蜘蛛11` `Laser1` `轉印1` `_summary2` ★`_summary` 不像真分區、★**`移印` 根本不存在** |
| 針車 | 4 | **4** ✅：`支流513` `主流212` `水蜘蛛150` `電腦針車23` |
| 成型 | 2 | **4**：`成型主區425` `水蜘蛛205` `成型120` `成型UV32` |
| STF | 4 | **5**：`水蜘蛛149` `貼底99` `水洗55` `照射40` `打粗25` |

**C. 🔴 我出貨的包裡那份「已知限制」是錯的**

`docs/KNOWN_LIMITS.md` 寫「四個**零資料**分區凍結：裁斷手工／YINGHUI／移印／轉印」。
鏡像實得：**裁斷手工 17 列、YINGHUI 13 列、轉印 1 列 —— 都不是零**；
**`移印` 在這份 129 資料裡不存在任何一列**（連分區都沒有）。
∴ 那句「零資料」**與 129 真形狀矛盾**。要嘛口徑是別的（例如指某個 header 上為零），
要嘛那份清單本來就沒對過真資料。★**未查清前，這一版包不得放行**（與 Jim 的擋包令一致）。

**D. 候選鞋型（post 六組以上）** ★**鞋名一律不入帳**（入規27：真名只准留在 repo 外）。
要看名字自己跑：`_probe_fillable.py`（唯讀，輸出不進 git）。

| header | post 組 | 列數 | 名稱 |
|---|---|---|---|
| **161** | **6** | **324** | （真名不入帳；查法見下方指令）|
| 36 | 6 | 203 | （真名不入帳）|
| 202 | 6 | 127 | （真名不入帳；★這筆**無 Target Output 尾巴**，適合當對照）|

★**只有 `裁斷機` 這個分區有 6 組 post**（`post_attach/edge/heat/marking/polish/skiving`），
其餘 `EMMA`4／`YINGHUI`2／`ATOM`1 —— **與 Jim 實測「六個標時欄」逐項吻合**，
也證實 S1-5 只有在 `裁斷機` 分區才照得出來。
★`header=161` 值得注意：`MACHINES.md` 記 recon 基材「**無 header 161**」，這份鏡像有。

### ★下一棒的順序（前置沒解，其餘全部卡住）

1. **備料**：`me129_sandbox.db` → 隔離複本 →`init_db()`/migrate（補那五張表）→ F-077 backfill。
2. **查清 C**：`KNOWN_LIMITS.md` 的「四個零資料分區」口徑到底是什麼；對不上就改，別讓包帶著錯的限制出去。
3. **查清 B**：令文的 8/4/2/4 與實得 9/4/4/5 哪個是對的（`_summary` 是不是真分區、`移印` 在哪）。
   ★**這一條沒定案，「每個分區至少兩道都要填」就沒有可判定的完成條件。**
4. 再談修 S1-1〜S1-5 與那份填滿的表。
