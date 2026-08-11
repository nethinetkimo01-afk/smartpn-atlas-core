# SmartPN 資料中心 · 唯一入口

## ★ 架構（2026-08-11 改建，Jim 指令）：本機與 GitHub **是同一份**

| 位置 | 角色 |
|---|---|
| `D:\smartpn-datacenter\` | 本機資料中心，可讀可寫。**它就是 `smartpn-status` 的工作樹** |
| GitHub `Jimforsmartpn/smartpn-status` | 遠端資料中心，新視窗用 raw URL 讀 |
| 兩者 | ★**同一個 git repo**。推 ＝ `git push`，拉 ＝ `git pull`。**沒有複製、沒有方向、不會有兩份不同步** |

★**改建前的病根**：舊流程是 `00_HANDOFF/` →（`status_push.py` 複製）→ status repo。
**複製有方向，而方向錯是靜默的**——2026-08-11 實得：本機 `中樞快問亂答紀錄_投訴用.md`
停在 7712 bytes、repo 上是中樞直推的 12665 bytes，複製方向 `00_HANDOFF → repo`
**差一步就把第 12~14 次整段抹掉，且不會有任何一條紅**。改成同一個 repo 之後，
「兩份不同步」在結構上不可能發生。

★**閘門改掛 `pre-commit` hook**（`.git/hooks/`，非 repo 內容，不違反「只放狀態不含程式碼」）。
理由：閘門長在推送腳本裡，**繞過腳本就等於繞過閘門**——本 repo 上曾有 12 個檔是直推進來的，
其中 `MAP_真檔原始表頭.csv` 含 7 個真 ART、3 個真鞋名、1967 行命中（佔全檔 52.7%），
而閘門**一次都沒跑過它**（已於 2026-08-11 移除）。hook 掛在 repo 上，`git commit` 是唯一入口。

★`00_HANDOFF/` 自此為**非權威副本**（見該目錄的 `README_非權威.md`）。
`tools/status_push.py` 已縮成**只推 `STATUS.md`**，不再複製任何其他檔。

---

新視窗第一個讀的就是本檔。下面每一行是一個 **raw 檔案網址**（不是資料夾網址）。

★**不得寫成資料夾網址**：`raw.githubusercontent.com` 不供目錄列表，
給資料夾網址會拿到 **404**（本輪實得）。每一份都要寫出完整檔名。

| 檔 | 一句話 | 網址 |
|---|---|---|
| `STATUS.md` | 現在在跑哪一項（七行現況板） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/STATUS.md |
| `QUEUE_48H.md` | 任務列表，跑到 `QUEUE_DONE` 為止 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/QUEUE_48H.md |
| `00_FOUNDATION_LOCK.md` | 地基，append-only，唯一權威 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/00_FOUNDATION_LOCK.md |
| `IE_標準格式.csv` | 欄位基準，紅向判準的來源 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_%E6%A8%99%E6%BA%96%E6%A0%BC%E5%BC%8F.csv |
| `INDEX.md` | 本檔。**任何新檔上架必須同輪加一行** | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/INDEX.md |

★`IE_標準格式.csv` 那一行**刻意不寫欄數**。原文寫的是「272 欄基準」——
Q6 合併重複欄列與重複分區之後實得 **251 列 / 22 分區**，而且它還會再變。
欄數一律去檔案裡算（F-158：紅向不准寫死欄數；寫進說明文字同理，
而且說明文字過期時**沒有任何測試會發現**）。

★網址裡的 `IE_%E6%A8%99%E6%BA%96%E6%A0%BC%E5%BC%8F.csv` 是 `IE_標準格式.csv`
的 URL 編碼。中文檔名直接貼進某些工具會被截斷，編碼版一律可用。

---

## 其餘已上架的檔（不在上面五行，但同一個目錄下）

上面五行是**開場必讀**。以下是備查，網址規則相同 ——
把檔名接在上表任一條網址的 `main/` 後面即可（★**不要單獨貼那個 `main/` 目錄**，
raw 不供目錄列表，會 404；本檔的守衛就在擋這件事）：

`IE_開發流程_JIM定版.md`／`PENDING_RULINGS.md`／`CURRENT_STATE.md`／`IE_任務列表.md`／`IE_進度總表.md`／
`欄位字典.csv`／`BIANZHI_開發流程.md`／`BIANZHI_BLOCKS.md`／`BIANZHI_SPEC.csv`／
`BIANZHI_GAP.csv`／`BIANZHI_GAP_RULING.csv`／`BIANZHI_TEST_SCENARIO.md`／`SHARED_SPEC.md`／
`IE_對帳基準_原始值.csv`／`IE_對帳基準_彙總錨點.csv`／
`DC_任務列表.md`／`中樞快問亂答紀錄_投訴用.md`／`B-4_書面測試計畫.md`／`GATES.json`／
`IE_規格書_初稿.md`／`1-2_三角色動線.md`／`3-1_版面規格.md`／`D-2_IE對帳基準.md`／
`2-1_模擬資料集.csv`／`2-2_期望值與判準.md`／`1-3_衝擊面.md`／`B-2_權限矩陣.md`／`長跑前置確認.md`／
`IE_系統欄位清單.csv`／`IE_真檔填入對照.csv`／`IE_缺欄清單.csv`／`IE_系統多出清單.csv`／
`IE_電腦針車九欄_多數決.csv`／
`SIM_完整IE表.csv`／`SIM_分區小計期望.csv`／`SIM_輸入判準.md`／
`IE_差異表_真檔vs系統.csv`／`IE_規格書_v2.md`／`PROTO_IE編輯頁.html`／
`IE_規格書_v3_標準格式為準.csv`／`IE_缺口清單_動工前必補.md`／`IE_規格書_v4.md`

★**規格書四份的關係，別拿錯**（2026-08-11）：
- `IE_規格書_v3_標準格式為準.csv` —— **251 欄規格本體**，每欄有性質/型別/精度/值域/公式/來源。
- `IE_規格書_v4.md` —— **F-114 階段 1-1 的產出**，v3 CSV 的**驗證與判準層**。
  逐欄對 `get_zone_cols` ＋ post 種子驗過，實得 **真缺口 0 欄**。
  `IE_規格書_v2.md` 的**缺口段作廢**（它以系統現況為基準，把「缺 54 欄」寫成事實）。
- `IE_缺口清單_動工前必補.md` —— ★**它的「缺 54 欄 / 21.5%」已證明為假缺口**，
  留檔備查、不刪（見 v4 §五）。39 欄 post_* 早已由 F-127 動態長表實作；
  另 15 欄（折边 9、移印 6）`get_zone_cols` 逐字都在。
  病根：該清單比對的 `IE_系統欄位清單.csv` 是**真庫枚舉**產的，
  **0 列的分區不會被枚舉出來** → 「有欄但沒資料」被讀成「沒有欄」。
★取回這三份時**釘 sha 一律用 `git hash-object --no-filters`** ——
  本機 `core.autocrlf=true`，不加旗標會先把 CRLF 正規化，算出來與 API 的 sha 不符
  （v3 CSV 實得 `daef41a5…` vs API `820243a4…`，同樣 38355 bytes）。

**Q7 六份真檔逐格填入（Jim 2026-08-10：系統為主、真檔為輔）**：這四份要一起讀。
- `IE_系統欄位清單.csv` —— **列**的來源。`分頁|分區|欄位名(系統)|性質|型別|公式原文|來源參照`，
  189 列／21 分區。★分區由**真庫枚舉**（禁硬編）、性質與公式原文取自**產品碼實際算法**（非註解）。
- `IE_真檔填入對照.csv` —— 4326 列 × 六份。手工欄填值；公式欄不填，改用真檔同列輸入
  跑系統公式比對（OK／DIFF 附系統算得、真檔值、差額）；下拉/來源判 IN／NOT-IN；空白 EMPTY。
  ★`theory_operators` 一律 **未查**：它要 `eolr`，而 `eolr` 性質＝來源、六份真檔都沒有這一欄。
- `IE_缺欄清單.csv`／`IE_系統多出清單.csv` —— 兩邊落單都指名，不靜默丟棄（F-116）。
- 四份可由 `tools/ie_q7_{sysfields,fill}.py` 重跑產生。

**對帳基準（D-2 前置，Jim 2026-08-10）**：中樞算對帳基準時讀這兩份。
- `IE_對帳基準_原始值.csv` —— 六份真檔中**覆蓋最廣**那一份（檔4）的逐格原始值。
  `分頁|分區|道序|欄位名(系統)|值`，11 分區／358 道／1351 資料格。
  ★**所有數值一格未改**；鞋名與 ART 走代號化（預掃實得兩者皆 0 命中，∴ 代號 0 個）。
- `IE_對帳基準_彙總錨點.csv` —— 段合計 ＋ `SUM.C2B`／`SUM_Stock` 上**人算好的格**，
  附**公式原文與自檢**。★`SUM.C2B` 的 `O17` 自檢**不一致**（快取 3907.9209 vs
  公式重算 3872.5209，差 35.40）—— 拿它當錨點前先看該檔的「判定」列。
- 兩份可由 `tools/ie_baseline_{extract,anchor}.py` 從真檔重跑，sha256 逐位元相同。

## 補交 32 份（2026-08-11 上架）

這 32 份**檔案本來就在 `00_HANDOFF/`**，但不在 `MIRRORED`、也不在本檔 ——
對只讀 raw URL 的中樞而言**等於不存在**。本輪一次補齊：每上架一份補一行。

★**鏡像的一律是 repo 版，不是交來的 zip 版**：逐份做過位元級比對，實得
IDENTICAL 17／僅換行差 9／repo 為超集 1／內容分歧 5。分歧五份中
`129_CUTOVER_PLAN.md`／`TASK_BOARD.md`／`PROGRESS.md` **repo 較新**
（repo 獨有 14／69／14 行落地實得）⇒ 不覆蓋。

★★另三份分歧（`IE_COLUMN_FINAL.md`／`IE_COLUMN_SPEC.md`／`IE_SPEC.md`）差的是**真 ART 料號**：
repo 版寫 `电脑针车_<真ART>`、交來的是代號版。已就地替換成代號（新舊同長度，
∴ 可機械證明「除該 token 外一位元未動」），且替換產物與交來的版本**逐位元相同**。
★★★同輪補掉一個**已在架上**的同型殘留：`IE_缺欄清單.csv` 第 11 行同樣帶真 ART，
而它早已上架、公開可讀（實測 HTTP 200）。**代號化只做「要交的那幾份」是不夠的 ——
已上架的也要一起掃**（本輪實得）。

**【IE 規格線 13 份】**

| 檔 | 一句話 | 網址 |
|---|---|---|
| `IE_SPEC.md` | IE 規格本體：分頁×型體×道數 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_SPEC.md |
| `IE_SPEC_FINAL.md` | IE 規格定版 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_SPEC_FINAL.md |
| `IE_SPEC.csv` | IE 規格逐欄表 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_SPEC.csv |
| `IE_SPEC_V2.csv` | IE 規格逐欄表 v2 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_SPEC_V2.csv |
| `IE_COLUMN_SPEC.md` | 欄位規格：每欄的性質與公式 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_COLUMN_SPEC.md |
| `IE_COLUMN_FINAL.md` | 欄位定版（含 r11 `I=SUM−F`） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_COLUMN_FINAL.md |
| `IE_FLOW_AND_IMPL.md` | 流程與實作對照 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_FLOW_AND_IMPL.md |
| `IE_UI_SPEC.md` | IE 畫面規格 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_UI_SPEC.md |
| `IE_TEST_SCENARIO.md` | IE 測試情境 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_TEST_SCENARIO.md |
| `IE_GAP.csv` | IE 差異表 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_GAP.csv |
| `IE_GAP_V2.csv` | IE 差異表 v2 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_GAP_V2.csv |
| `IE_使用手冊.md` | IE 使用手冊（出包附件） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_%E4%BD%BF%E7%94%A8%E6%89%8B%E5%86%8A.md |
| `IE_操作卡.md` | IE 操作卡（出包附件） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_%E6%93%8D%E4%BD%9C%E5%8D%A1.md |

**【編制表線 6 份】**

| 檔 | 一句話 | 網址 |
|---|---|---|
| `BIANZHI_FRS.md` | 編制表功能需求 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/BIANZHI_FRS.md |
| `BIANZHI_PLAN.md` | 編制表計畫 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/BIANZHI_PLAN.md |
| `BIANZHI_SPEC.md` | 編制表規格本文（`.csv` 是逐欄表，兩份都要） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/BIANZHI_SPEC.md |
| `BIANZHI_SPEC_DRAFT.csv` | 編制表規格草案 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/BIANZHI_SPEC_DRAFT.csv |
| `BIANZHI_TASKS_AND_TEST.md` | 編制表任務與測試 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/BIANZHI_TASKS_AND_TEST.md |
| `BIANZHI_UI_SPEC.md` | 編制表畫面規格 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/BIANZHI_UI_SPEC.md |

**【SPEC 四份】**

| 檔 | 一句話 | 網址 |
|---|---|---|
| `SPEC_1_三層結構.csv` | 鞋名／Model／ART 三層 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_1_%E4%B8%89%E5%B1%A4%E7%B5%90%E6%A7%8B.csv |
| `SPEC_2_列表頁.csv` | 列表頁欄位 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_2_%E5%88%97%E8%A1%A8%E9%A0%81.csv |
| `SPEC_3_動作.csv` | 動作（新增／編輯／刪除／送審） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_3_%E5%8B%95%E4%BD%9C.csv |
| `SPEC_4_送審動線.csv` | 送審動線 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_4_%E9%80%81%E5%AF%A9%E5%8B%95%E7%B7%9A.csv |

**【治理與計畫 9 份】**

| 檔 | 一句話 | 網址 |
|---|---|---|
| `00_HUB_MASTER.md` | 中樞主檔 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/00_HUB_MASTER.md |
| `129_CUTOVER_PLAN.md` | 129 切換計畫（★repo 版含落地實得，比舊版新） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/129_CUTOVER_PLAN.md |
| `MASTER_PLAN.md` | 總計畫 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/MASTER_PLAN.md |
| `PLAN_16H.md` | 16 小時計畫 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/PLAN_16H.md |
| `PROGRESS.md` | 進度（★repo 版為超集） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/PROGRESS.md |
| `ROADMAP.md` | 路線圖 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/ROADMAP.md |
| `TASK_BOARD.md` | 任務板（★repo 版含綠燈判定，比舊版新） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/TASK_BOARD.md |
| `中樞盤點.md` | 中樞盤點 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/%E4%B8%AD%E6%A8%9E%E7%9B%A4%E9%BB%9E.md |
| `中樞職責定義書.md` | 中樞職責定義 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/%E4%B8%AD%E6%A8%9E%E8%81%B7%E8%B2%AC%E5%AE%9A%E7%BE%A9%E6%9B%B8.md |

## 中樞直推、2026-08-11 補登記（11 份）

這 11 份**早就在本 repo 上**，但從來不在 `INDEX` 也不在任何允許清單——它們是繞過
`status_push.py` 直推進來的，所以 `鐵則①` 的 stray 檢查每次執行都當場中止，
**任何人都推不了 STATUS**。本輪逐份掃過：**真 ART 0 命中、鞋型詞 0 命中**
（其中六份檔頭自己就寫著「代號化版本」），∴ **留下並補登記**，不移除。

★同批第 12 份 `MAP_真檔原始表頭.csv` **已移除**：它含 **7 個相異真 ART 料號**
（形狀＝2碼英文+4碼數字；最高頻的三個各出現 703／640／614 次）與 **3 個真鞋名**，
**1967／3730 行命中（52.7%）**。移除理由不是「內容不好」，是**它根本不該進公開 repo**，
且不需要任何代號對照表就能處置。
★**本段刻意不寫出那些料號本身**——`data_leak_gate` 的鐵則：
「規格／文件不得出現符合 ART 形狀的字串，示例一律寫『2碼英文+4碼數字』」。
本檔第一版就是因為把料號寫進說明而**被 pre-commit hook 當場擋下**（實得，非假設）。

| 檔 | 一句話 | 網址 |
|---|---|---|
| `SPEC_IE規格書_定版.md` | IE 規格書定版（代號化版） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_IE%E8%A6%8F%E6%A0%BC%E6%9B%B8_%E5%AE%9A%E7%89%88.md |
| `SPEC_IE規格書_六份實讀.md` | 六份真檔實讀的規格書（代號化版） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_IE%E8%A6%8F%E6%A0%BC%E6%9B%B8_%E5%85%AD%E4%BB%BD%E5%AF%A6%E8%AE%80.md |
| `SPEC_IE欄位定版_六份多數決.md` | IE 欄位定版：六份多數決（代號化版） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_IE%E6%AC%84%E4%BD%8D%E5%AE%9A%E7%89%88_%E5%85%AD%E4%BB%BD%E5%A4%9A%E6%95%B8%E6%B1%BA.md |
| `SPEC_IE欄位結構_五種.md` | IE 欄位結構五種（代號化版） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_IE%E6%AC%84%E4%BD%8D%E7%B5%90%E6%A7%8B_%E4%BA%94%E7%A8%AE.md |
| `SPEC_編制表_完整規格書.md` | 編制表完整規格書（代號化版） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_%E7%B7%A8%E5%88%B6%E8%A1%A8_%E5%AE%8C%E6%95%B4%E8%A6%8F%E6%A0%BC%E6%9B%B8.md |
| `SPEC_編制表_14區塊分解.md` | 編制表 14 區塊分解（代號化版） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SPEC_%E7%B7%A8%E5%88%B6%E8%A1%A8_14%E5%8D%80%E5%A1%8A%E5%88%86%E8%A7%A3.md |
| `SRC_六份真檔規格_多數決.csv` | 六份真檔規格多數決 129 欄 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SRC_%E5%85%AD%E4%BB%BD%E7%9C%9F%E6%AA%94%E8%A6%8F%E6%A0%BC_%E5%A4%9A%E6%95%B8%E6%B1%BA.csv |
| `SRC_橫向工序欄群_六份多數決.csv` | 橫向工序欄群：六份多數決 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SRC_%E6%A9%AB%E5%90%91%E5%B7%A5%E5%BA%8F%E6%AC%84%E7%BE%A4_%E5%85%AD%E4%BB%BD%E5%A4%9A%E6%95%B8%E6%B1%BA.csv |
| `SRC_橫向工序欄群_逐檔明細.csv` | 橫向工序欄群：逐檔明細 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SRC_%E6%A9%AB%E5%90%91%E5%B7%A5%E5%BA%8F%E6%AC%84%E7%BE%A4_%E9%80%90%E6%AA%94%E6%98%8E%E7%B4%B0.csv |
| `SYS_現有系統規格.csv` | 現有系統規格 189 欄 | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/SYS_%E7%8F%BE%E6%9C%89%E7%B3%BB%E7%B5%B1%E8%A6%8F%E6%A0%BC.csv |
| `IE_差異表_三欄_Jim結構vs真檔vs系統.csv` | 三欄併排差異表（Jim結構／真檔實得／系統現況） | https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/IE_%E5%B7%AE%E7%95%B0%E8%A1%A8_%E4%B8%89%E6%AC%84_Jim%E7%B5%90%E6%A7%8Bvs%E7%9C%9F%E6%AA%94vs%E7%B3%BB%E7%B5%B1.csv |

---

<!-- NOT_IN_DATACENTER: MAP_真檔原始表頭.csv, README_非權威.md -->

★**上面那行 HTML 註解是給守衛讀的**，不是裝飾。本檔正文會**刻意提到**一些
「不在本 repo 裡」的檔名（已移除的、或住在工作 repo 的），而守衛比對的是
**「本檔提到的檔數 ＝ 本 repo 實際檔數」**（Jim 2026-08-11 裁定二）。
沒有這行宣告，那些刻意的提及會被判成「INDEX 列了一個會 404 的檔」——
**那是假紅，而假紅會逼人去把守衛關掉，比沒有守衛更糟**。
∴ 要在正文提到一個不在本 repo 的檔，**必須同輪把它加進上面那行**。

★**本檔必須與「這個 repo 裡實際有哪些檔」一致**。
不一致 ＝ 有檔上架了卻沒人知道，或本檔列了一個 404 的網址。
`test_index_matches_mirrored` 每次跑都**直接列這個 repo 的實際檔案**做機械比對
（改建前它比的是 `status_push.py` 的 `MIRRORED` 手維清單——**清單本身就會腐爛**；
現在比的是 `git ls-tree`，沒有可以腐爛的中間人）。

## 已宣告、尚未交進來（**還沒有網址，別去抓**）

| 檔 | 狀態 |
|---|---|
| （目前沒有欠交的檔） | `MIRRORED_PENDING` 為空 tuple |

★**本段留空不刪**：空的本段＋空的 `MIRRORED_PENDING` 本身是一句話
「目前沒有欠交的檔」；砍掉整段的話，下次再宣告新檔時沒有地方登記。
★2026-08-10 21:56 之後（Jim 補登記）：`D-2_IE對帳基準.md` 已由中樞直推到 repo
（5102 bytes 實查得），本輪取回 `00_HANDOFF/`、移進 `MIRRORED`、
並從本段**移走**（不是劃掉留著）。同輪一併補登記的還有
`3-1_版面規格.md`／`1-2_三角色動線.md`／`IE_規格書_初稿.md`。

★**刻意不給網址** —— 給了就是一條 404，而 404 比「沒列」更糟：
讀的人會以為是自己抓錯或該重試。檔案一交進來，`tools/status_push.py` 會自動納入鏡像，
同輪把它移到上面的備查段並補網址（登記處：該檔的 `MIRRORED_PENDING`）。

★**本段只准列真的還沒交的檔**：`test_index_urls_reachable` 有一條
`test_pending_section_is_really_pending` 在守 —— 出現在這一段的檔必須真的在
`MIRRORED_PENDING` 裡、不得在 `MIRRORED`。
2026-08-10 實得：`DC_任務列表.md` 與 `中樞快問亂答紀錄_投訴用.md` 交進來之後
只把該列劃掉、名字還留在本段 → 那條當場轉紅（**它是對的**：已上架的檔留在
「還沒交」那一段，等於同一份檔在文件裡有兩種狀態）。∴ 交進來就從本段**移走**，
不是劃掉留著。

★`中樞快問亂答紀錄_投訴用.md`（已上架）的性質：**append-only 的錯誤紀錄**，
已記錄條目**禁改、禁刪、禁軟化**；新視窗一律**沿用既有編號往下寫**
（2026-08-10 21:56 實得 **12665 bytes、第 1~14 次** ⇒ 下一次為第 15 次），
**不得重開一份把數字歸零**。

★★這一份**特別容易被靜默回滾**（本輪實得，差一步就發生）：
repo 上是中樞直推的 12665 bytes，而 `00_HANDOFF/` 還停在 7712 bytes 的舊版；
`status_push.py` 的複製方向是 `00_HANDOFF → repo`，∴ 下一次推 STATUS 就會
**用舊版蓋掉新版，把第 12~14 次整段抹掉，而且不會有任何一條紅**。
∴ 動 `MIRRORED` 之前先把 repo 版取回本機，並逐字確認
**repo 版是本機版的嚴格前綴**（本輪確認：是，append-only 未被改寫）。
