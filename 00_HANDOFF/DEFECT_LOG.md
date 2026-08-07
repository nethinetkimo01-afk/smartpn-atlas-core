# DEFECT_LOG — 缺陷登錄

**每個 bug 一列:編號 / 發現方式 / 根因 / 修在哪個 commit / 防再犯的測試名。**
★**同類第二次出現 → 標記「流程要改」而非「修完了事」**(見文末根因分類統計)。

---

## D-DRILL-01 ★演練場的 patch 打錯層（**同型第三次 → 流程要改，不是修完了事**）

**律（Jim 2026-08-04 令入帳）**：
> **演練場的 patch 必須打在「部署會拉到的內容」裡。
> 打在磁碟上的檔會被 `git pull --ff-only` 覆蓋。**

**三次都是同一個病：演練把服務起在 Jim 的本尊 port 5000。**

| 次 | 修在哪 | 為什麼沒守住 |
|---|---|---|
| 1（2026-08-03）| 改 `start.bat`（Q-A 第 5 項：`if not defined ATLAS_PORT set "ATLAS_PORT=5000"`）| 那是**對 129 正式機正確**的修法（正式 port 就是 5000）；在演練場反而變成預設落 5000。殘骸 PID 1488/1608。 |
| 2（2026-08-04 `979c91b`）| `build_sim_repo()` patch **安裝前**的工作樹 `start.bat`／`watchdog.py` | 部署 `git pull --ff-only origin release` **覆蓋整棵樹**，patch 被沖掉。取證：安裝後磁碟上 `start.bat` 是 release 版、`watchdog.py` fallback 回到 `'5000'`。殘骸 PID 15344/1736。 |
| 3（本次）| 原打算 patch **鏡像 origin 的 release 內容** | ★**也不行**：`build_sim_origin()` 有刻意的不變式「**不再加隔離 commit**」＋硬斷言 `rel_sha == real_rel`（包內 bundle 建自 ROOT，安裝目標就是它）。改內容 → sha 不一致 → 更新劇本整組判錯。 |

**真正的觸發者（第 2 次才查出來）**：部署鏈**自己**在步驟 8-3／8-4 觸發 D-48 每日更新排程
`atlas_pack_drill_nightly`（`<LogonType>InteractiveToken</LogonType>`）。
`schtasks` 啟動的行程拿到的是**全新環境、沒有 `ATLAS_PORT`** →
`nightly_update.bat` → `nightly_update.py --run` →（重啟服務）→ `start.bat` → fallback **5000**。
★在真 129 上這條路徑是**對的**（正式 port 就是 5000）——**只有演練場才是地雷**，
所以它一直沒被當成缺陷，連續漏了三輪。

**定案修法（第 3 次，改打在「排程會繼承的環境」）**：
排程以 `InteractiveToken` 用 Jim 的身分啟動 → **從登錄檔讀使用者層級環境變數**。
∴ 劇本開跑前把 **user 層 `ATLAS_PORT` 設成隔離 port**，跑完還原；
排程無論被誰觸發，都只會落在隔離 port。

**流程改（同型第三次的代價）**：
1. **演練隔離不得依賴「改磁碟上的檔」**——那層隨時被 `git pull` 覆蓋。
   隔離只能打在①**部署拉不到的地方**（環境變數／排程定義），或②真正的內容源（受自包裹不變式限制）。
2. **凡部署鏈會觸發排程工作的，劇本必須在觸發前後各驗一次本尊 port**，
   並在跑前停用／跑後還原該排程，**斷言前後排程狀態相同**（Jim 2026-08-04 補第 4 條）。
3. **本尊 5000 的守衛獨立於劇本**：本輪就是獨立守衛在 11:32:01 當場抓到的，
   不是等劇本跑完才發現。**守衛要跟劇本一起開。**

修在：`test_129_scenario_bf.py`（本輪）　防再犯的測試：`e-2b`／`Z-3`／`A-1`～`A-4`

---

## D-DRILL-02 ★★隔離身分沒活過「服務重啟」（**D-DRILL-01 同型第四次 → 不是修完了事**）

**症狀（2026-08-04 pack drill 66/75，9 紅）**：劇本 **C／D 全紅**，症狀一致
`status=503`／`result=None`／`途徑=''`；而劇本 **A／B 全綠且途徑=`scheduler`**（Windows 真派工成功）。
口徑總結實得：`{'A 已最新':'scheduler', 'B 有新版':'scheduler', 'C 失敗退回':'', 'D 憑證缺席':''}`

**根因（三查點逐條定因，非推測）**

| 查點 | 實得 | 結論 |
|---|---|---|
| ① 條數 73→75 是不是「本來就沒測到」 | AST 逐版點 `check()`：`db83533`=74 → `faaf6ed`=76（條目淨增 2：舊 1 條拆成 3 條）。本輪實跑 **75 ＝ 靜態 76 − 1**，少的那條是 `L903 if not sched_ok:` 底下的「退出碼 3 的唯一原因」——本場探針判**派得動**（`sched_ok=True`）故依設計跳過 | **條數變動已完全解釋，9 紅是真紅**，不是沒測到被誤判 |
| ② 劇本 C 注入炸彈時是否弄壞觸發體 | `author_version(..., break_migrate=True)` 只在**鏡像 origin 的 git 內容**上 append 一條壞 SQL 並 push；全函式**沒有一行碰 schtask／觸發體**。且 503 發生在**按鍵當下**（鏈根本還沒跑，炸彈尚未被 pull） | **注入無罪**。真正弄壞的是**劇本 B 的「成功更新」** |
| ③ `503 blocked_by=trigger` 的前置條件 | 端點唯一出口：`nightly_update.trigger_scheduled_update()` 回 False，即 `schtasks /run` **rc≠0**。實測探針（自建自刪 `atlas_qc3_probe`）：任務**執行中**再 `/run` → **rc=0**（只印資訊，不算失敗）；任務**不存在** → **rc=1** | 「B 的實例還在跑」**已被實測推翻**；503 的唯一成因是**任務不存在**＝**服務叫錯了名字** |

**A／B 有而 C／D 沒有的那一格 ＝ 服務進程的 `ATLAS_NIGHTLY_TASK_NAME`。**

```
nightly_update.py:59   NIGHTLY_TASK_NAME = os.environ.get('ATLAS_NIGHTLY_TASK_NAME')
                                            or 'SmartPN 每晚自動更新'
me129_first_update.py:177-179   env = dict(os.environ)      ← 繼承呼叫者
                                env['ATLAS_DB'] = db_path   ← 只顯式覆寫這兩個
                                env['ATLAS_PORT'] = str(port)
```

因果鏈（每一環都有實得）：
1. 演練 1 雙擊由 `sim_env()` 起 → 服務帶著 `ATLAS_NIGHTLY_TASK_NAME=atlas_pack_drill_nightly`
2. 劇本 A ＝ `no-op`（`already_current`）→ **不重啟服務** → 名字還在 → 綠
3. 劇本 B ＝ 真更新 → 由**排程進程**（`InteractiveToken`／全新環境）`stop_service` → `start_service`
   → 新服務進程 `env = dict(os.environ)` 繼承的是**排程的乾淨環境**，
   使用者層登錄檔**實測未設**該變數（`ATLAS_NIGHTLY_TASK_NAME = (未設)`）
   → 服務的 `NIGHTLY_TASK_NAME` 退回預設 `'SmartPN 每晚自動更新'`
4. 該任務在本機**不存在**（排程清單只有 `SMARTPN_AUTO_RUN`／`SMARTPN_QUEUE_RESUME`）
   → `schtasks /run` rc=1 → **503 blocked_by=trigger** → 劇本 C／D 全紅

★**在真 129 上不會犯這個病**：現場不設這些變數，重啟前後都是同一組預設名 → 一致。
**這是演練隔離的缺口，不是產品缺陷**——與 D-DRILL-01 的 `ATLAS_PORT` **完全同型**。

**為什麼第四次還是漏**：第三次只把 **`ATLAS_PORT` 一個變數**釘進使用者層，
把它當成「那個 bug 的修法」，而不是「**凡是演練隔離身分，都必須活過排程重啟**」的通則。
∴ 同一條路徑上第二個變數照樣掉。

**流程改（同型第四次的代價）**
1. **隔離身分收斂成一份清單** `PINNED_ENV`（`test_deploy_129_pack_drill.py`），
   釘進使用者層 ＋ `atexit` 還原 ＋ 收尾 `A-5` 逐項斷言。新增隔離變數只能加進這份清單，
   **不得再散落在各呼叫點**。
2. **守點釘在「會重啟服務」的那一步之後**（`A-6`／`A-6b`，劇本 B 之後、C 之前），
   不是等下游劇本紅了才回頭查。
3. **叫不動要當場印出原因**：`press_update()` 在非 200 時印 `blocked_by`／`error`／
   當下排程實況。本輪 9 條紅只看得到 `status=503`，查因得從頭反推整條鏈——
   **系統明講了原因，卻沒有人把它印出來**，這比沒有原因更浪費。
4. **D-42 收斂**：`n_listen_5000`／`user_env_get`／`user_env_set`／`task_state`
   在 `test_129_scenario_bf.py` 的本地副本（50 行）刪除，改為指向 pack drill 那一份的別名。
   兩份實作必然有一份先腐爛——**這一輪就是活例子**。

修在：本輪 commit　防再犯的測試：`A-6`／`A-6b`（劇本 B 後守隔離身分）、
`A-5`（逐變數還原）、`A-4a`／`A-4b`、`Z-3`

---

## 缺陷清單

| # | 缺陷 | 發現方式 | 根因 | 修在 | 防再犯的測試 |
|---|---|---|---|---|---|
| **D-C007c-01** | 裁斷手工弄丟「理論人數」欄(4→3);移印/轉印多塞 3 欄(4→7) | 地基對照 `test_foundation_lock_audit.py` F-024 | `get_zone_cols` 用 `MACHINE_ZONES` 集合分支,**該集合分不出 type M 與 type E** | `c284ada` | `test_foundation_lock_audit.py::F-024`(逐 type 對 `_cutHead` 原碼) |
| **D-C007c-02** | Model 層**完全沒有刪道的路** | CRUD 六件 `test_c007c_crud_six.py` P-5 | 只有 `upsert_model_ie_row`,沒有 DELETE;D-57 六件結構上缺兩腿 | `0fadc23` | `test_c007c_crud_six.py::P-5/P-6` |
| **D-C007c-03** | 取數鏈把 F-022 **三套算法共用成一條** → 整個裁斷段標時算不出(None) | CRUD 六件 P-3 | `ie_row_derive` 只實作針車那條(正常時間×(1+寬放%));裁斷機沒有 `normal_time` | `0fadc23` | `test_c007c_crud_six.py::P-3/P-4`、`test_c007c_system_flow.py::F-1~F-8b` |
| **D-C007c-04** | SPA 殼「IE表」頁簽指著**舊頁 `/ie`**,新手從正門進來到不了 `/ie-list` | 新手三分鐘 `test_c007c_newbie_3min.py` N-4 | `app_shell.html` 的 `SRC.ie = '/ie'`;先前動線測試都直接 `goto '/ie-list'` = **驗替身沒驗本尊** | `6c81e1f` | `test_c007c_newbie_3min.py::N-4`(禁 goto 內部網址) |
| **D-C007c-05** | 根路徑 `/` **直接送 DS-03 且無登入守門**,未登入看得到業務資料 | **Jim 實開 5010 撞到** | `@app.route('/')` → `send_from_directory('ds03_ob_interface.html')`;`/` 與 `/app` 皆無 session 檢查 | `de93934` | `verify_golden.py`(G0 冒煙命脈①) |
| **D-C007c-06** | `9b16424` 在 leak gate 判 **3/4 FAIL** 的情況下被 push 上去 | 下一次 leak gate 重跑 | **我把 gate 放在 push 前卻只印結果、沒檢查 exit code** | `7f859ff` | 流程改:push 前一律 `rc=$?` 判斷,非 0 不 push |
| **D-C007c-07** | 文件裡寫了撞 L1 形狀的合成料號字面,且**那一顆漏跑 leak gate** | leak gate L1 | 為說明「把 AAxxxx 改成 AA-xxxx」而把原字面寫進變更日誌 | `7f859ff` | 同上;另按類別掃全工作樹(非按點名掃,R25) |
| **D-F047-01** | **分區小計不含 post 橫向工序欄群** → 裁斷機 IE 秒實得 45.6 而非 225.6、YINGHUI 11 而非 56,**少算 80% 人力** | 中樞裁定 + `GOLDEN_DATASET_v2` §2 逐格對帳 | `get_model_ie_sheet` 逐列算出 `post_*_ops` **只餵該格顯示**,沒進 `z_theory`;前端 `recalc()` 同一漏洞。真庫佐證:裁斷機 6031 列中 4369 列有 `post_marking_std` —— 不是邊角案例 | 本輪(見下方 commit) | `test_f047_post_ops_in_zone.py`(25 條;紅向實測抽掉修復 → 5 紅 exit 1) |
| **D-129-01 【★★129 上線阻斷項·未修·需中樞裁定】** | **裝完之後 Model 層是空的 → 員工登入看到 0 個 Model、一格都輸入不了；既有 10295 筆 IE 資料在新編輯頁上完全看不到** | 129 劇本 b–f 實測 c-2（真 ME129 快照裝完後用 editor 帳號登入） | 真 129 快照**根本沒有 `model` 表**（`ob_articles` 也沒有 `model_id` 欄）。裝完 migrate 後：`model=0`／`model_ie_process=0`／`ie_process=10295`／`ob_articles=588`／`ob_header=199`。機械查證：`migrate.py` 28 支 migration **含 model 的 = 0 支**、`INSERT INTO model` **0 次**；`migrate_ob_articles.py`／`regroup_ob_articles.py` 也是 `INSERT INTO model` 0 次、`create_model` 0 次，且**部署鏈沒呼叫它們**（grep 無輸出）。∴ **整條路徑上沒有任何東西會把 Model 建出來** | **未修** —— 由 ob_header/ob_articles 推導 Model 屬**業務真相**（F-007 鞋名→Model→ART、F-008 唯一鍵），不得自行推定。見 `JIM_QUESTIONS.md` J-129-1 | `test_129_scenario_bf.py::c-2`（附真庫逐表筆數） |
| **D-129-02** | **★紅向D「移走 release.bundle → 安裝必須紅」是假綠，從來沒驗到它宣稱的事** | 修 D-129-03 後它才翻紅，回頭追才發現 | `run(['git','-C',SIM_REPO,'remote','set-url','origin',BADREMOTE])` **被環境變數蓋過去**：`sim_env()` 設 `ATLAS_REMOTE_URL=SIM_ORIGIN`（本機鏡像 bare repo，隨時可達），部署腳本走 env 不走 repo 的 origin → 移走 bundle 照樣 fetch 得到碼、exit 0。先前判綠是**炸彈版讓 migrate 炸掉才非 0**，與 bundle 在不在無關 | `faaf6ed` | `_bundle_removed_fails()` 該次安裝一併把 `ATLAS_REMOTE_URL` 指到取不到的遠端；並補印自己那次的安裝輸出（原本只寫「見上一行」，而上一行是前一次安裝的輸出） |
| **D-129-03** | 劇本 D 缺鑰匙雙擊 **exit 3**、`8-4 更新鍵鏈 result=failed`，且判準寫 `in (0, 3)` 直接放行 | 中樞紅字令點名要修 | **不是缺鑰匙造成的**（演練 1 同樣斷網無憑證卻 exit 0）。劇本 C 用 `--force` 把帶炸彈的版本推上鏡像 `main`+`release` 並改 `approved_commit`，**之後從不還原**；劇本 D 只重建工作樹不重置治理閘 → 更新鍵鏈去橋炸彈 → migrate 炸 → exit 3。重置函式 `approve_release()` **本來就在**（docstring 明寫「否則它不是演練，是抽籤」），只是沒被呼叫 | `faaf6ed` | 判準收緊為只收 `exit 0`；並把 8-2／8-4 從「安裝器自己印的字」升為本演練的斷言 |
| **D-129-04** | `e-2 服務自己回來` 是假綠 —— **什麼都沒殺過** | b–f 第一輪 e-1 紅（PID=[]）但 e-2 照樣綠 | 抓 PID 的 PowerShell `-like` 樣式把路徑反斜線**多跳脫一層**→ 一個都抓不到 → 沒殺任何進程 → 服務當然「還在」 | 本輪 | `test_129_scenario_bf.py::e-1b`（先斷言 health 真的掉下來，才准斷言它回來） |
| **D-F047-03** | **空分區每按一次儲存就長出一條鬼列** —— 只打 1 道，畫面回報「已儲存 5 道」 | editor 畫面逐格輸入實測(`test_f047_editor_manual_input.py`) | `zoneTable()` 的 `z.rows.length? z.rows : [{seq:1}]` 會在**沒有資料的分區憑空畫一列 isNew=false 的列**，該列吃到寬放%預設 10 → `saveAll` 的 `any` 判定為真 → 每個空分區各存一條只有寬放%的鬼列。原碼註解只防到 isNew 那一列，沒防到這條合成列 | 本輪 | `test_f047_editor_manual_input.py::E-4`(總列數 == 空白新增列數) |
| **D-129-05 【★★129 上線阻斷項·本輪修復】** | **manager 建好 Model、ART 也掛上了，IE 本體卻導入 0 道 —— 員工進去還是一張空表，而畫面照報「已新增 ART」** | ROUND2 真畫面實測（`_qc5_model_setup_timing.py` T-3b）。★先前 `bf::c-2c` 只斷言「畫面上看得到 ART 字樣」，**沒驗導入道數** → 同一個坑（CLAUDE.md 坑#2）漏了整輪 | **兩處，缺一都還是 0 道**：① `database.py::materialize_model_ie_from_art` 的來源查詢用**傳進來的 `header_id`**，而那是 `_ensure_model_header()` 為新 Model **當場建的空 header**，底下一列 `ie_process` 都沒有 → 永遠查不到。129 現場 `model=0`、每個 Model 都是從零建的，∴ **每一次搬 ART 都導入 0 道**。② 新 header 的 `eolr` **硬編 60**，而既有 ART 的 IE 不見得是 60（實得：某 ART 的 578 道全在 `eolr=120` 的 header 底下）→ 依 F-059「60/120 是兩份不同的 IE」不搬錯份 → 仍是 0 道 | 本輪 | `_qc5_model_setup_timing.py::T-3b`（導入 >0 道，**前提斷言**）／`T-4`（第 2 個 ART 掛上後 IE 本體 **sha256 逐格相同**）；紅向 `_qc6_redproof_d129_05.py` **5/5**：兩個突變各自都讓 T-3b 翻紅、還原後 sha256 逐位元相同 |
| **D-F047-02 【★編製表上線第一號阻斷項·F-050】** | 編製表路徑 `database.py:zone_theory()`(bianche,約 5650 行)是**另一支同名函式**,同樣**不含 post** | 修 D-F047-01 時逐處搜 `zone_theory` 發現 | 同型缺陷散在兩支同名函式;`sum(s for ...)` 只加 `standard_time` | **未修**(本輪編製表暫緩,Jim 指示) | ★**上線編製表前必修**,否則編製表需求人數會同樣少算 80% |

---

## 我自己的方法學缺陷(不是產品 bug,但同樣會造成錯誤結論)

| # | 缺陷 | 根因 | 更正 |
|---|---|---|---|
| **M-01** | 測試用 `count()` 判「唯讀看不看得到」→ 把已正確隱藏的入口誤判成缺陷(**假紅 D-8/D-10**) | `display:none` 的元素 `count()` 仍為 1 | 改 `:visible`;假紅同樣有害(CLAUDE.md 坑#3) |
| **M-02** | `R-3`/`R-5` 缺前提斷言,「數到 0 就綠」 | 無法區分「沒有可改入口」與「頁面根本沒畫出來」 | 補 `R-4a` 前提斷言(分區表 8 個/格子 151) |
| **M-03** | 紅向實證用 `git checkout` 還原,**連未 commit 的修復一起丟掉** | 修復尚未 commit | 先 commit 修復再做紅向(實得:CRUD 從 28/0 掉回 23/5) |
| **M-04** | `F-8` 是弱斷言:期望值取自同一份回應,公式整條算錯時兩邊一起錯 | oracle 不獨立 | 補 `F-8b` 帶獨立 oracle |
| **M-05** | FEATURE_INVENTORY 第一版把 **107 條標成「無守門」** | AST 只掃函式體,**看不到全域 `before_request`** | 實測推翻後改標「僅全域登入守門」 |
| **M-06** | 用 `/api/health`+`/api/login` 驗沙盒就回報「可以開了」 | **驗 API 替身,沒用瀏覽器開 `/`** | Jim 實開撞到 DS-03;改為真瀏覽器驗(D-51) |

---

## 根因分類統計(★同類第二次 = 流程要改)

| 根因類別 | 次數 | 案例 | 判定 |
|---|---|---|---|
| **驗替身沒驗本尊(D-51)** | **3** | D-C007c-04(goto 繞過殼)、D-C007c-05(Jim 實開撞到)、M-06(API 替身) | ★★**流程要改** → 已寫成 **G0 冒煙必須真瀏覽器**、**DOD 第 3 項** |
| **靜態掃描/字串判斷當證據** | **2** | M-01(count 判可見)、M-05(AST 看不到全域 hook) | ★**流程要改** → 判準一律**真點真跑**;掃不到 ≠ 沒有 |
| **斷言缺前提/oracle 不獨立** | **2** | M-02(數到 0 就綠)、M-04(F-8 弱斷言) | ★**流程要改** → 每條斷言問「它有沒有可能在錯的情況下也綠」 |
| **閘門只印結果沒擋住** | 1 | D-C007c-06 | 已改:push 前判 exit code |
| **欄位規格分支寫錯** | 1 | D-C007c-01 | 已補逐 type 對原碼的斷言 |
| **功能缺腿(CRUD 不全)** | 1 | D-C007c-02 | D-57 六件全走 |
| **公式共用(該分派卻沒分派)** | 1 | D-C007c-03 | F-022 三套算法逐套驗 |

★**三個「流程要改」已落地**:G0 冒煙(真瀏覽器五條命脈)、DOD 第 3 項(真畫面驗過)、
R-INC2(改前存基線逐格 diff)。

---

## D-R11-01（S1，2026-08-04）鎖定版完全不凍結 —— trusted source 鎖不住

**發現方式**：R11 鎖定動線完整實測（`test_r11_lock_flow.py`，**本專案從未測過這條動線**）。
先靜態查到疑點，但**以真跑為準**：首跑實得 **19 綠 / 6 紅**。

**實得（修復前，原始輸出）**
| 斷言 | 實得 |
|---|---|
| ⑤-b 鎖定後 editor 直打 `PUT /api/model/<id>/ie_row` | **HTTP 200**，`actual_operators` **2.0 → 999.0**，真的寫進去 |
| ⑤-c 逐格 bit 比對 | 漂移 **1 格**：`cutting|裁斷機|1|actual_operators=2.0` → `=999.0` |
| ⑤-d 鎖定後 editor 刪道 | **HTTP 200 `{'deleted': 1}`** |
| ⑤-e 逐格指紋 | `41b5ed32…` → **`e3b0c44298fc1c14`**（＝空字串的 sha256）＝**整張鎖定版被刪空** |
| ④-a 該 Model 底下 stages | **0 筆** —— 根本沒有東西可鎖 |

**根因**：鎖定機制（`ie_stage.is_approved` ＋ `set_stage_approved` ＋ `unlock_stage` ＋
`lock_history`）只掛在**舊的 header 版 IE 表**（`ie_cell_detail.html` → `ie_process`）。
**新的 Model 版 IE 表**（`ie_model_edit.html` → `model_ie_process`）：
① 前端**沒有鎖定入口**（全前端只有 `ie_cell_detail.html` 呼叫鎖定 API）；
② 寫入端 `upsert_model_ie_row` / `delete_model_ie_row` **鎖語彙命中 NONE**，一道閘都沒有。
∴ 送審／待審／駁回三步都在，**鎖定→凍結這一段對 Model 版整段不存在**。

**為什麼是 S1**：專案目標鏈是
`IE → 版本控制（鎖定版 ＝ trusted source）→ 編制表 → 滿載率/效率 → 決策`。
鎖定版鎖不住，「trusted source」四個字就是假的，下游每一個數字都建立在
一個可以被隨手改掉（甚至刪空）的東西上。

**修在哪**：`cb123e9` 之後本批。**不重造既有機制** ——
- `model_lock_state()` 判準 ＝ 該 Model 底下任一 header 的 `ie_stage.is_approved=1`
  （與 `submit_model_review()` 把 Model 動線接到 header 機制的既有做法同一條路，D-42 單一表述）
- `lock_model()` / `unlock_model()` 逐 header 走既有的 `set_stage_approved()` / `unlock_stage()`
  （`lock_history` 留痕也是既有那一份）
- **兩道後端閘**：`upsert_model_ie_row` 與 `delete_model_ie_row` 各一道
  （★只擋改不擋刪等於沒鎖）
- 畫面入口：`ie_list.html` manager 右鍵「鎖定／解鎖」；
  `ie_model_edit.html` 進頁即顯示鎖定橫幅並走既有唯讀路徑
  （★**進頁就看得到**，不是按存檔才被擋 —— 填了半小時才報錯等於把人的時間丟掉）

**防再犯的測試**：`flask_backend/tests/test_r11_lock_flow.py`（**33 綠 / 0 紅**）
＋ 紅向 `_qc9_redproof_r11.py`（**11 綠 / 0 紅**：抽掉「改」的閘 → ⑤-b/⑤-c 必紅；
抽掉「刪」的閘 → ⑤-d/⑤-e 必紅；還原後 `database.py` sha256 逐位元相同）。

★**凍結怎麼驗才算數**（本檔一併定為口徑）：
① **不是**「畫面變灰」就算 —— 前端灰底只是 CSS，繞過前端照樣寫得進去，
   必須**直接打 API** 看後端擋不擋；
② **不是**「總和沒變」就算 —— 總和相等可能兩邊互相抵消，
   必須**逐格取值、逐格比對 bit**（本檔用 38 格攤平後取 sha256 當指紋）；
③ 前提自證：鎖定前那一格**真的改得動**，否則「改不動」是權限問題不是鎖。

---

## D-R11-02（本輪測試自身的缺陷，據實登錄）兩角色共用 browser context

**發現方式**：中樞逐張看截圖（HUB_PROTOCOL：叫 Jim 看畫面前中樞必須先看過截圖）。
截圖 `07_editor_鎖定後看到的畫面.png` 的**頁首實得「王經理（manager）」**，
而該斷言標的是「**editor** 一進頁就看得到鎖定版」。

**根因**：`pg`（editor）與 `pg2`（manager）共用同一個 Playwright browser context ＝
共用 cookie jar，manager 一登入就把 editor 的 session 蓋掉。
∴ ⑤-f／⑤-g 兩條**標著 editor、實際是 manager 在看** ＝ 假綠。
（⑤-b／⑤-d 走 `urllib` 各自帶 cookie，不受影響，那兩條的紅→綠是真的。）

**修法**：manager 改開**獨立 context**；並加 `⑤-f0` **前提自證**斷言 ——
直接讀頁首身分，要求命中「陳員工」且**不得**命中「王經理」。
★這條本身就是防再犯：下次再有人共用 context，⑤-f0 立刻紅。

**教訓（與 Jim 第 6 項同型）**：「畫面上有東西」不等於「**是對的那個人看到對的東西**」。
角色動線的斷言，**身分本身也要驗**。

---

## D-R12-01 ★刪鞋型只刪一半 → 129 現場已留下 180 筆孤兒列

**發現方式**：R12-D1 補外鍵前，先在 129 真形狀庫快照
（`me129_atlas.db.db`，`mode=ro&immutable=1` 唯讀）逐條關聯反查孤兒數，
**不是**讀 `PRAGMA foreign_key_check`（那是被測物自己的說法）。

**實得**（全部繫在 `header_id` 42 與 85 這兩個已被刪掉的鞋型上）：

| 表 | 孤兒列數 |
|---|---|
| `allocation_item` | 116 |
| `ie_process` | 58 |
| `ie_stage` | 2（＝**孤兒鎖定版**）|
| `ie_assignments` | 2 |
| `ie_edit_log` | 2（process_id 33059）|

**根因**：`flask_backend/database.py:901 delete_ob_record()` 在刪掉最後一個 ART 後，
只刪 `ob_articles` / `ob_epph` / `ob_rows` / `ob_header`，**IE 側一個都沒刪**。
同檔 `_purge_header()`（`:1611`）本來就是完整的 —— **這條路徑就是沒用它**。
∴ 這不是「少寫了幾行」，是**同一件事在同一個檔裡有兩份清單，而其中一份腐爛了**
（與 R4「schema 單一真相來源」、D-42「帳本單一表述」是同一條定律）。

**為什麼它是安靜的**：刪完畫面上鞋型確實不見了，員工看不出任何異狀；
而下游編製表按 `header_id` 取數時，那 58 筆 `ie_process` 仍然被算進去 ——
**一個已經不存在的鞋型，繼續在報表裡貢獻人力數字**。

**修法（不重造）**：
1. `delete_ob_record()` 改呼叫既有的 `_purge_header()`；
2. `_purge_header()` 補上先前漏掉的 `allocation_item`；
3. **結構層**：`M033` 給 18 條關聯補 FK（`ON DELETE CASCADE`），
   新的孤兒**寫不進來**；既有 180 筆**原地保留**（R2 只加不改，刪掉＝抹掉證據）。

**既有 180 筆的處置屬資料決策，列給中樞裁，本批未自行清理。**

**防再犯的測試**：`test_r12_data_layer.py`（**64 綠 / 0 紅**），其中
`D1-6b` 刪父列後子列零殘留、`D1-4[…]` 逐條 18 關聯真塞孤兒列必被 FK 擋、
`D1-2` 既有孤兒逐條數量不變。紅向 `_qc11_redproof_r12.py`（**14 綠 / 0 紅**）。

---

## D-R12-02 `restore.py` 不吃 `ATLAS_DB`，且還原後零驗證

**發現方式**：R12-D3 要「實際演練還原一次」，動手前先讀那支腳本。

**實得（修前原文）**：
- `restore.py:11` `DB = os.path.join(BASE, 'data', 'atlas.db')` —— **路徑寫死**。
  而 `migrate.py:20`／`database.py:7`／`db_backup.py` 全都用
  `os.environ.get('ATLAS_DB')` 覆寫。**四支腳本，三支吃環境變數，一支不吃。**
- `restore.py:42` `shutil.copy2(src, DB)` 之後直接印 `Done`，**沒有任何驗證**。

**後果**：
1. 在沙盒／演練／隔離副本上跑還原，它會把備份蓋到**正式庫路徑**上去，而畫面印「Done」。
   ★這正是 R21「同名路徑在不同機／不同環境上是不同的東西」的形狀。
2. `copy2` 不拋例外只代表**檔案複製成功**，不代表那份檔是能用的 SQLite 庫
   —— 截斷的／半寫入的備份照樣 copy 得過去，然後正式庫就沒了。

**修法**：`ATLAS_DB` ＋ `ATLAS_BACKUP_DIR` 兩個覆寫（**預設值一字未動**，129 行為不變）；
**兩道閘**：①來源備份先驗過才動目標（驗不過 rc=3，目標零觸碰）；
②還原後再驗一次（`integrity_check` ＋ 表數 ＋ 基準四表列數），
驗不過就**自動把還原前的庫蓋回去**並 rc=4（fail-closed）。
另修 `pre_restore_` 時間戳加 `%f`（R13：秒解析度會撞名）、還原前先清 `-wal`/`-shm`
（只蓋主檔會讓舊的 WAL 把還原內容再蓋回去）。

**防再犯的測試**：`test_r12_data_layer.py` D3-3/D3-7/D3-8；
紅向 `_qc11_redproof_r12.py` M4（拿掉來源閘 → rc 由 3 變 4，證明兩道閘各自都在守）。

---

## D-R12-03（缺口，非壞損）逐列 PUT ＝ 沒有「整張表原子性」，而訊息說「沒有存進去」

**發現方式**：R12-D4 要求「存 IE 表中途拋錯必整筆 rollback」，
先定義「整筆」的邊界再驗（不先定義就測，測出來的是別的東西）。

**邊界（實查後才寫）**：
- ① **單列原子性** ＝ 一次 PUT 內部的多個寫入要嘛全進要嘛全不進 → **成立**。
  實測：在 `ie_process` 上掛 `RAISE(ABORT)` 觸發器讓 `create_ie_stage()` 在複製到一半時真炸，
  實得 `ie_stage` 1→1 列、同名版本殘留 **0** 筆、`ie_process` 28→28 列（**庫內零殘留**）。
- ② **整張表原子性** ＝ 畫面按一次「儲存」的 N 列要嘛全進要嘛全不進 → **不成立**。

**實得**：`ie_model_edit.html::saveAll()` 是 `for(const r of rows){ await api(…PUT…) }`
—— **逐列一個 request**，且 `app.py` 內**沒有任何批次端點**（機械掃過 `ie_rows`／
`ie_row_batch`／`ie_rows_bulk`／`bulk_ie_row` 四個候選路由名，命中 0）。
實測第 1 列成功、第 2 列失敗後，`model_ie_process` 實得 **1 列** ＝ 前面那列**已經進庫**。

**★而畫面訊息寫的是「沒有存進去：…」** —— 訊息與實得不符。
使用者會以為什麼都沒存，實際上前 N-1 列存進去了。

**未自行修的理由**：要做到②必須**新增批次端點**並改 `saveAll()` 的協定，
屬規格層變更（影響半徑涵蓋前後端與鎖定閘）。依交接單「回報後再決定怎麼修」，
**回報，不自行擴大範圍**。
★**可先做的最小修正（一併列給中樞裁）**：把失敗訊息改成據實
「前 N 列已存、第 N+1 列失敗」，讓訊息至少不說謊 —— 這條不需要批次端點。

**防再犯的測試**：`test_r12_data_layer.py` D4-0a/D4-0b/D4-2/D4-3/D4-4b（**已在跑，且是綠的**
—— D4-4b 綠代表「缺口確實存在」，它守的是**這個缺口不要被誤以為已修**）。

---

## D-R4-01 ★EOLR 60／120 的源頭欄**完全不連動** —— 員工每一道要填兩次

**發現方式**：Q2 補測試 R4，動手前先在隔離庫實測「在 60 填完，120 讀不讀得到」。

**實得（修前）**：
```
upsert eolr=60 ok=True
EOLR 60   有值的列 1 筆: [('針車',1,'部件A','車縫',12.0,10.0,2.0)]
EOLR 120  有值的列 0 筆: []
model_ie_process 實際列: (60,'stitching','針車',1,'部件A','車縫',12.0,10.0,2.0)   ← 只有一列
```

**為什麼是缺陷而不是設計**：地基 **F-059** 原文——
「EOLR 60 / 120 ＝ 兩份 IE，對應兩種佈線；兩份**除了實際人數之外其餘完全相同**」，
**F-076** 再強化一次「兩種佈線各配一組實際人數」。
∴「源頭欄要填兩次」直接違反地基。而且後果比「多填一次」嚴重：
**兩邊一旦填得不一樣，系統裡沒有任何地方看得出來是哪一邊對** ——
下游取哪一版就得到哪一版的答案，而兩個答案都「看起來正常」。

**修法**：新增 `database._sync_sibling_eolr()`，`upsert_model_ie_row()` 在**同一個交易**內
把源頭欄同步到另一個 EOLR（對側不存在該道就建一列）；
`actual_operators` 與 `post_*_act` **不同步**（F-076）。
`delete_model_ie_row()` 改成**兩版一起刪**（只刪一版 ＝ 兩版結構分岔，切 EOLR 才看得出來）。
`materialize_model_ie_from_art()` 導入後把源頭欄鏡到另一版（回傳新增 `mirrored_eolr` 留痕）。

**防再犯的測試**：`flask_backend/tests/test_q2_five.py` R4-0～R4-7b（含**反向**：在 120 改也要連動到 60；
以及「實際人數**不**連動」的反面斷言 —— 只驗連動會讓「全部欄都同步」也通過）。
紅向 `_qc12_redproof_q2.py` M1／M2：抽掉同步 → R4-2/R4-3/R4-6 轉紅；改回單版刪 → R4-7 轉紅。

---

## D-R5-01（口徑分岔，登錄未修）合併實際人數：畫面與編制表**不是同一欄**

**實得（隔離庫真畫面 ＋ 直接讀庫，截圖 `q2_five/02_R5_合併群_只計一次.png`）**：

| 口徑 | 存哪 | 本場實得 |
|---|---|---|
| 畫面「只計一次」 | `ie_process_group.headcount` | **5**（跨兩列的合併格，總計也是 5）|
| 明細／編制表 | `Σ ie_process.actual_operators` | **7**（兩道各 3 與 4）|

★**連欄名都不同**：畫面上那一格的欄頭是「**要求人數 / No.of Oper.**」（裁斷 type A 欄組），
而編制表 `zone_actual()` 讀的是 `actual_operators`。
∴ 這不是「同一個數字算法不同」，是**兩個不同的欄各自被當成「實際人數」**。

**未修的理由**：要統一口徑就得決定「哪一個才算數」——那是業務真相＋編制表側的事，
而 Jim 令「編製表全部 backlog，一格不動」。**本批只實查、登錄、附證據，不自行裁**。
已列入 `QUEUE_STATE.md` 待中樞裁段（該段先前記「129 真庫 149 群中 136 群兩邊不同、
Σ 畫面 293.00 vs Σ 編制表 47.03」，本則補上**機制層**的解釋：兩者根本讀不同欄）。

**守衛**：`test_q2_five.py` R5-4／R5-5／R5-6 把「兩者不相等」釘成斷言 ——
哪天有人把口徑統一了，它會轉紅提醒更新帳。

---

## D-R10-01（缺口實證，登錄未修）STF 進了滿載率分子與編制表 total_mp

**D-23 原文**：「滿載率與月度參數驅動範圍**排除 STF**，導引頁該區顯示
『未納入（待定義）』而非數字。STF 現行邏輯零觸碰。」

**實得（逐條實查，非推論）**：

| 位置 | 實得 | 判定 |
|---|---|---|
| `get_ie_sum()`（IE 表側每班產出）| `stf.operators` ＝ **None**（不是 0、不是數字）| ✅ 已排除 |
| `get_model_mp_derived()` | 分段列出 `stf`，**沒有任何 grand total** 把它併進去 | ✅ 沒有進加總 |
| `get_allocation_demand()`（滿載率分子）| ΣIE秒 的 SQL **完全沒有 segment 過濾** → STF 的標時被算進分子 | ❌ **違反 D-23** |
| 編制表 `total_mp` | `round((cut_act or 0)+(stch_act or 0)+(asm_act or 0)+**(stf_mp or 0)**, 4)` | ❌ STF 被加進去 |
| 導引頁「未納入（待定義）」| 全庫 grep **0 命中** | ❌ 未實作 |

**未修的理由**：後三項全在**編制表側**，Jim 令「編製表全部 backlog，一格不動」。
改了就是動編制表。∴ **只實查登錄，不修**。

**守衛**：`test_q2_five.py` R10-4／R10-5 是**「缺口還在」的反面斷言** ——
哪天有人修好了它們會轉紅，逼下一棒回來更新這一則帳（避免帳與碼各走各的）。

---

## 🔴 D-LEAK-01（2026-08-04）leak gate 判紅 3/4，而該 commit **已經 push 出去了** —— 程序失守，回報中樞

**這一則是回報，不是說明。程序上我做錯了，先把事實列清楚。**

### 一、發生了什麼

| 時序 | 事實 |
|---|---|
| ① | Q4 commit `787fe43`（`MODEL_SETUP_GUIDE.md` 等 4 檔）|
| ② | 我把 `data_leak_gate.py` 與 `git push` **串在同一行**（PowerShell `;`）|
| ③ | gate 實得 **`data_leak_gate: 3/4 → ❌ FAIL`、`LEAK_EXIT=1`** |
| ④ | **`;` 不看 exit code** → `git push` 照樣執行，`d7d0a81..787fe43` 已上 origin |

★**規矩原文是「commit → `data_leak_gate` 並判 exit code → `git push`」。
「並判 exit code」那五個字就是為了擋這一次，而我用一個分號把它跳過了。**

### 二、命中的是什麼（機械查證，不用宣稱的）

命中內容 ＝ `MODEL_SETUP_GUIDE.md` 三層關係表裡我**自己編的示範料號**
（**本檔刻意不逐字寫出那個字串**——理由見下面「第二次判紅」那一段；
要看原文請跑 `git show 787fe43 | grep -E '\b[A-Za-z]{2}\d{4}\b'`，**只有那一行**）。

| 查證項 | 實得 |
|---|---|
| 在 `leak_vocab.txt` / `_baseline` / `_me129` | **0 次**（三份都查過）|
| 在 129 真形狀庫 `ob_articles.art`（498 個相異 ART）| **0 筆** |
| 在 `ie_process.art` / `ds04_orders.art` | **0 筆 / 0 筆** |

∴ 觸發的是 **L1【樣式規則】**（2 碼英文＋4 碼數字），**不是 L2【真名清單】**。
**該字串不對應任何真實料號。**

★**但這不構成免責，而且我不打算把它寫成免責**：
閘門**無法分辨「編出來的」與「抄來的」**，這正是它設計成 fail-closed 的理由。
**能自行判斷「這次是誤判」的閘門，等於沒有閘門**（R17 軟版本的形狀）。
∴ 我**沒有**去改 L1 判準、**沒有**加白名單、**沒有**論證它是假紅。**改的是內容。**

### 三、已做的處置

1. **改內容**：那一格改成「（照原料號填，本手冊不舉例）」——
   手冊本來就不需要舉例料號，舉例只是我寫順手。
   複驗：`MODEL_SETUP_GUIDE.md` 全檔 L1 樣式命中 **0**。
2. **fix-forward，未改寫歷史**：`787fe43` 已在 origin。
   R1 明文「**新 commit 刪除不夠（歷史裡還在）**；未發布 → 改寫該 commit；
   **已發布 → 回報中樞**」，且 force-push 屬**分流②不得自行執行**。
   ∴ **未 force-push、未 rebase**，本則即回報。
### 三之二、★第二次判紅（同一天、同一個病，值得記下來）

寫完上面那份事故報告、commit 之後，**gate 又判 3/4**——
因為**報告本身把那個字串逐字抄了一遍**。

★這正是 R1 那句「**新 commit 刪除不夠（歷史裡還在）**」的另一面：
**連「記錄它」都會再洩一次。** 而且這次是我一邊寫著「不得為了 push 弱化閘門」，
一邊在同一份檔案裡把命中內容原樣複製。

**差別在於：這一次 gate 擋住了，因為我沒有再用分號。**
該 commit **尚未 push** → 依 R1「未發布 → **改寫該 commit**」，
以 `git commit --amend` 就地改掉（含 commit 訊息），**不留第二顆**。

∴ 本檔往後描述洩漏內容一律**描述形狀、不抄原文**。

3. **程序修正**：往後 gate 與 push **不得同行**。
   正確寫法是分兩次呼叫，**中間先看 `LEAK_EXIT`**；
   或用 `python data_leak_gate.py; if ($LASTEXITCODE -eq 0) { git push ... }`。

### 四、待中樞裁（我不自行決定）

**要不要改寫 `787fe43` 的歷史**（force-push / filter-repo 移除那一行）？

| 選項 | 代價 | 我的看法（僅供參考，不代表決定）|
|---|---|---|
| **不改寫** | origin 歷史裡永遠留著一個**編造的**假料號字串 | 內容非真資料（上表三項查證皆 0），且分支是工作分支未進 main |
| **改寫** | force-push ＝ 分流②；且本分支已被後續 commit 疊上 | 若中樞認為「樣式命中即須清除」，照辦 |

★**本項在中樞裁定前，本分支不再 push 任何含 L1 樣式的內容**，並且
**每一次 push 前的 gate 一律獨立呼叫、獨立判 exit code**。


---

## D-CUTOVER-01 ★`restore()` 固定 `stop_service()` → 還原-3 判準是「碰巧為真」（中樞 2026-08-07 裁：列 backlog 不動）

**現象（實得，pack drill 紅向 D 的輸出）**：
```
[X]  還原-3 服務存活狀態 == 進場前　— 進場前=True ／ 還原後=False
```

**根因**：`deploy_129/_deploy_129.py::restore()` **開頭固定呼叫 `stop_service(self.port)`**，
但它的第三條斷言是「服務存活狀態 **== 進場前**」。
∴ 只要**進場前服務是活的**，這條斷言就**必然**判紅 —— 與這次部署做對做錯無關。

**為什麼現在看起來是綠的**：129 現場的 port 5000 **進場前就是死的**（既有故障，見
`MACHINES.md` 機器 C）→ `pre_alive=False` → 停不停都一樣 → 斷言恆綠。
★**這就是「碰巧為真」**：它現在成立，不是因為有人守著它，而是因為現場剛好處在
唯一不會觸發它的狀態。**碰巧為真的東西沒有斷言看著它** ——
下一次 129 在「服務活著」的狀態下裝這包（例如第二次更新、或首裝成功之後的任何一次），
還原就會在**最需要它的那一刻**自報失敗，而失敗訊息會指向一個不存在的問題。

**為什麼本輪不修（中樞 2026-08-07 裁定，與 code 的判斷一致）**：
出包前動**已稽核的還原路徑**，風險大於收益。還原是最後一道防線，
在它上面加一個「失敗時要不要重新起服務」的新分支，等於在防線上開一個沒被演練過的岔路。

**下一批要做的（兩種修法，擇一，由中樞裁）**：
| 修法 | 內容 | 代價 |
|---|---|---|
| A. 讓還原真的回到進場前 | `restore()` 末尾：若 `pre_alive` 為真則重新起服務並等 health | 新增一條會失敗的路徑，要補紅向 |
| B. 改口徑 | 斷言改成「**碼與資料** == 進場前」，服務狀態另行據實記錄＋警告 | 誠實但弱化：現場會看到「還原完成但服務沒起來」 |
★**不接受第三種**：把斷言調成永遠綠（那是 A2 坑#3 的形狀）。

**防再犯的測試名**：`flask_backend/tests/test_129_pack_steps.py`（本輪新增，數的是步驟）
尚**未**涵蓋本項；修的時候要一併補「`pre_alive=True` 的還原路徑」那條。

**根因分類**：★**斷言的前提在現場恰好不成立，於是它從未被執行過** ——
與 D-DRILL 系列的「綠燈與事實脫鉤」同型。本輪同一天抓到的第二個同型：
`_pack_main.Pack` 覆寫 `run_all` 自抄步驟表 → 八步在雙擊路徑上是死碼，
而 pack drill 照樣 87/87 全綠（已修，commit `eafb4c8`）。

**非缺陷（同輪查證後排除，記在這裡免得下一棒重查）**：
包內 `atlas_129_rollback.bat` 以 **LF-only** 出貨（`deploy_129.bat` 是 CRLF）。
懷疑 cmd.exe 對 LF-only .bat 的 `goto`／標籤會出錯 → **實測推翻**：
同內容的 LF 版與 CRLF 版跑出來完全相同（`HIT-NOLABEL | REACHED-DONE`，exit 7 皆同）。
∴ **不是缺陷，不改**。
