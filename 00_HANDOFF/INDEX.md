# SmartPN 資料中心 · 唯一入口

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
`IE_差異表_真檔vs系統.csv`／`IE_規格書_v2.md`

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

★**這一段與 `tools/status_push.py` 的 `MIRRORED` 必須一致**。
不一致 ＝ 有檔上架了卻沒人知道，或本檔列了一個 404 的網址。
`test_index_matches_mirrored` 每次跑都機械比對兩邊，不靠人記得。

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
