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
`BIANZHI_GAP.csv`／`BIANZHI_GAP_RULING.csv`／`BIANZHI_TEST_SCENARIO.md`／`SHARED_SPEC.md`

★**這一段與 `tools/status_push.py` 的 `MIRRORED` 必須一致**。
不一致 ＝ 有檔上架了卻沒人知道，或本檔列了一個 404 的網址。
`test_index_matches_mirrored` 每次跑都機械比對兩邊，不靠人記得。

## 已宣告、尚未交進來（**還沒有網址,別去抓**）

| 檔 | 狀態 |
|---|---|
| `中樞快問亂答紀錄_投訴用.md` | **尚未交進來**（五類搜尋 0 命中:Downloads 含子目錄／桌面／D: 四個工作區／全部 zip 逐包／近 30 分鐘落地）|

★**刻意不給網址** —— 給了就是一條 404,而 404 比「沒列」更糟:
讀的人會以為是自己抓錯或該重試。檔案一交進來，`tools/status_push.py` 會自動納入鏡像，
同輪把它移到上面的備查段並補網址（登記處：該檔的 `MIRRORED_PENDING`）。

★該檔的性質（交進來之後一樣適用）：**append-only 的錯誤紀錄**，
已記錄條目**禁改、禁刪、禁軟化**；新視窗接手一律**沿用既有編號往下寫**
（下一次為第 12 次），**不得重開一份把數字歸零**。
