# CLAUDE.md — 每個 session 自動載入

## 先讀這個（不是選讀）

**開工前必讀 [`HUB_PROTOCOL.md`](HUB_PROTOCOL.md)。** 它是中樞所有裁決固化成的可執行規則
＋裁決帳本，是規則的**單一真相來源**。本檔只是入口與速查，規則細節與理由一律以 HUB_PROTOCOL 為準。

> 中樞職能已內建化（D-21）：規則在 repo 裡，不靠人逐批重貼。
> 你不需要等人告訴你規矩——規矩在 HUB_PROTOCOL 裡，照著做。

## ★ 對人輸出一律繁體中文（D-45）

**所有會被人讀到的產出——回報／`STATUS`／看板／操作卡／commit 訊息——一律繁體中文。日文飄移即日起禁止。**
內部 tool 指令語言不拘，但**對人的那一面必繁中**（Jim 與中樞讀的是繁中，飄移＝閱讀負擔＋不專業）。

## ★ 模型額度管理（D-50，每場自執行）

**分工切模型**：例行磨隊列／跑測試／稽核複核 → `/model` 切 **Sonnet**；
**設計裁決／複雜修復／事故診斷** → 切回**高階模型**。
**每輪開場 `/status` 看餘額**；**額度緊時全部降 Sonnet 並在 `STATUS` 註記**。
★**品質不隨模型降**：閘門／稽核／紅向實證／USER-SIM／未驗項**只認證據**——
小模型＝慢一點、紅得多一點，**標準一格都不降**。
> 註：`/model`、`/status` 是**操作者 CLI 指令，agent 無法自呼**。agent 據此遵循、
> 在每輪出口的 STATUS 註記當前額度狀態；實際切模型由跑 session 的人（或 harness）執行。

## ★ 開工先跑一次 129狀態.bat（2026-10-09 中樞裁；規格 20261009_129台帳與可見性 第三節）

**每次開始工作前**，先跑 `D:\smartpn-datacenter\DC_產出
9台帳
9狀態.bat`（雙擊或在終端機執行皆可，約 2 秒）。
它只對 `me129:5000/api/health` 送一個 GET，量通不通與回應時間，覆蓋 `129狀態_最新.json`，**狀態有變（批次／版本／通不通）才**在 `129狀態_歷史.csv` 加一行。
**不設排程、不常駐**——觸發只有「你每次開工先跑」與「Jim 手動雙擊」。狀態檔不含帳密、資料內容、帳號名。

## ★ 第零步：辨機（D-38）——**在讀任何東西之前先做這件事**

本專案跨**三台機器**（`user` 機／`jim-Acer`／**ME129 現場**），
帳號、家目錄、資產、Python **全都不同**，**同名路徑在不同機上是不同的東西**
（`C:\smartpn-atlas-core` 在 129 是**正式現場**，在本機是**停用舊區**）。

```cmd
whoami & echo %USERPROFILE% & dir /b D:\smartpn-secrets
```

→ 拿這個結果去 **[`00_HANDOFF/MACHINES.md`](00_HANDOFF/MACHINES.md)** 對出你在哪台 → **只讀該機那一段**。

- **台帳已記的事實，不准重新考古**（那是每一棒最貴的 context，別再燒一次）。
- **台帳沒記的才探；探完當場回寫台帳。**
- **台帳與你的實得矛盾 → 以實得為準**（環境會漂移，實得過的例子見該檔），**並回寫＋註明日期**。
- ★**「本地找不到」≠「不存在」**：查缺件一律先 `git fetch` 再查 origin 才下結論。
  本地 clone 落後是**安靜的**（實得：main 落後 41 個、release 落後 27 個 commit）。

## 換場交接（D-28）

**這三份就是交接，不需要任何人重貼**：`HUB_PROTOCOL.md`（規則+裁決帳本）、本檔、
`STATUS.md`（現場狀態，見文末 **`HANDOFF`** 段：分支/待辦/JIM_QUESTIONS/PENDING_RELEASE）。
**新 session 第一件事：讀這三份再動工。**

## ★ 換場器：`python handoff.py`（**別再手寫 HANDOFF**）

```cmd
python handoff.py            :: 只印：辨機 + git 事實（先 fetch）+ 資產驗身 + 未結事項
python handoff.py --write    :: I2（掃工作樹 leak）0-hit 才把 STATUS 的 HANDOFF 段**整段重生**
```

- **開場**：跑 `python handoff.py` 一條命令拿到現況——**不必再考古**。
- **context 將滿**：跑 `python handoff.py --write` → 直接開新 session。
- ★**HANDOFF 段禁止手改**（D-42／R25）：它由指令當場產生，**手改的下次重生就沒了**（刻意的）。
  **段落過期了 → 重跑，不要手寫。** 要改內容 → 改 `handoff.py`。
  *理由（實得）*：手寫的 `main ＝ 1a53e66` 害下一棒誤報「治理骨架從未落地」（真相：本地落後 41 個 commit）；
  手寫的出口路徑 `C:\Users\jim\Desktop` 在本機根本不存在。**手寫的事實會腐爛，而讀的人不知道它爛了。**

## 設計第一原則：源頭欄／衍生欄二分律（D-25）

全系統每一欄必屬兩類之一：**源頭欄**（匯入/人填，手填色底）或**衍生欄**（依公式推導，
**灰底鎖死永不可手改**）。Jim 的原始檔與說明頁即推導規格書。
**新欄位必先入 `FIELD_LINEAGE.md` 分類才能實作**（表外無欄、欄外無表）。
位階高於所有 R 規則。

## ★ 零停等模式（D-31，無人值守期間）

**不得向任何人確認任何事。** 待決→**保守預設+記錄**繼續。
**三紅線＝「批內即停、全局繼續」**：該批封存（分支留現場+STATUS 記錄）→ **立刻轉下一批**，
不准因一項卡住而閒置。leak 非 0 → 不 push 但本地照做照稽核。
**Token 不省**：斷言寫深寫寬、breaker 多輪、稽核不過修到過、邊界情境（空值/重複/亂碼/併發）真測。
**唯一不放寬**：不碰 129／正式庫、真資料不進工作區、程式碼批一律排 PENDING_RELEASE。

## 三條紅線（技術判定；處置見零停等模式）

1. **零損失斷言失敗**
2. **非預期資料衝突**（含同名碰撞、資料模型前提被真資料推翻）
3. **leak-scan 非 0**

停手不是失敗，是唯一正確的動作。

## 升級分流（決定「我自己做，還是要人」）

| 類別 | 處置 |
|---|---|
| ① 例行批（寫碼/測試/隔離副本上的資料工作/push 工作分支）| **稽核過即自行推進，不需任何人** |
| ①b **文件快車道**（D-30）：**零程式碼變更**的 `HUB_PROTOCOL`/`CLAUDE.md`/`STATUS`/`FIELD_LINEAGE`/`00_HANDOFF/*.md` | leak gate 0-hit → **直進 main 不排隊**。先跑 `git diff --name-only origin/main..HEAD` 驗全部落在白名單（**機械判準，不靠人判斷**）；出現 .py/.js/.sql/.html/.json 即退回② |
| ② merge main（**含程式碼/schema/資料**）／**release 推進**／RELEASE_GATE 異動／**任何碰 129 的動作**／force-push | 排進 STATUS 的 `PENDING_RELEASE` 段，**不得自行執行** |
| ③ 業務真相（只有 Jim 知道的事實）| 列入 STATUS 的 `JIM_QUESTIONS` 段，**不阻塞其餘工作** |
| ④ 三紅線 | 即停回報 |

## 環境（本機資產一律 repo 外）

```
工作區    D:\smartpn-core-clean          唯一工作區；repo = Jimforsmartpn/smartpn-core
機密資產  D:\smartpn-secrets\            真庫/詞庫/基準庫/真統計報告，永不進 git
禁用      C:\smartpn-atlas-core          舊血統，程式碼禁用（只讀其 DB；見該處 DO_NOT_USE.md）
```

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```

沒設這兩個變數 → `data_leak_gate` 與 `ie_ver_a0_verify` 會 **fail-closed 擋下**。
那是**正確行為**，不是故障：不能舉證「不含真實資料」≠「不含真實資料」。
**絕不為了讓它過而弱化或繞過閘門。**

## 每批的固定動作

```cmd
python data_leak_gate.py                    # push 前必須 0-hit
python ie_ver_a0_verify.py                  # 資料批的前置關卡（每次續跑必先過）
python hub_audit.py --batch <批名>          # 批次完成後強制稽核（乾淨 context、全票制）
```

三閘門（merge 後全部重跑，全綠才 push）：
`data_leak_gate.py`、`hub_gate.py`（需隔離 server + admin 帳號）、`breaker_gate.py`

STATUS 每批要記：**批目標 / 各項綠紅 / 關鍵斷言（含實得數字）/ branch+commit / 下一步**。
**不要寫「已完成」**——那四個字不構成證據。

## 最容易踩的三個坑（都是實測踩過的）

1. **cp950**：129 是繁中 Windows。所有 print 要 `errors='replace'`；所有 subprocess 讀取要
   `encoding='utf-8'`，**不可用 `text=True` 的系統預設**。後果不是字醜，是**擷取不到輸出**
   （`head_commit()` 回空字串，而空字串就是回滾錨點）。
2. **綠燈不等於證據**：「寫入中備份」曾在**寫入 0 列**時綠燈通過。測「X 情況下 Y」前，
   先斷言 X 真的發生了。斷言若從未紅過，它可能根本沒在測東西。
3. **假紅同樣有害**：斷言誤判會逼人去關掉斷言，比沒有斷言更糟。修完假紅要再做紅向實證，
   證明不是「調成永遠綠燈」。

## 資料模型（IE-VER）速查

- 儲存鍵＝**版本×ART×EOLR**；**鞋型名只是顯示層分組，不是儲存鍵**。
- 名稱收斂同名的鞋型**永不去重**；碰撞＝不同儲存鍵被迫映射到同一列（同名**不算**碰撞）。
- **只加不改**：舊欄一律保留（才有東西對帳、才回得去）。**逐格對舊欄**，不只比總和
  （總和相等可能兩邊互相抵消）。

## Compact Instructions

壓縮時務必保留：
1. 目前跑到 `SIM_輸入判準.md` 的第幾條斷言、`SIM_完整IE表.csv` 的第幾個分區
2. 已填分區清單與各自 saved 筆數
3. 六區（ATOM／EMMA／Laser／YINGHUI／裁斷手工／轉印）已記錄的 `standard_time` 實得值
4. 尚未解決的紅燈

其餘（檔案內容、探索過程、已完成分區的細節）一律丟棄 —— 需要時重讀檔案。

★壓縮後第一件事：重讀 `INDEX.md` → `STATUS.md` → `GATES.json` → `SIM_輸入判準.md`。
★這四項之所以是「保留」而不是「重讀」：前三項**只存在於本輪的實際操作結果裡**，
  檔案上沒有；丟掉就得整批重跑（實得：整批消失過一次）。第 4 項丟掉會讓紅燈
  在壓縮後看起來像不存在 —— 那比記錯更糟。
