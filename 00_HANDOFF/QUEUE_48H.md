# 48 小時長跑隊列(2026-08-07)

**全部工作已由中樞預先裁定,不需要人在線上。**
**任何未裁定的:用最合理做法先做並註明「暫定,待裁」,寫 PENDING_RULINGS,續跑不停。**
**唯一可以停的:模擬數據跑到某一格,規則不存在且推不下去。**

---

# 前置(清障,已另單完成才開始)
- QUEUE_STATE = RUNNING(不是 DONE)
- 排程只認本 worktree,不因別的 claude.exe 而 skip
- ROUND_MAX_ROUNDS = 200
- F-150 / F-151 已修

---

# Q1 · 補 80 欄(A 批:schema 已有,只改欄清單)

依「80 欄 × schema 有/無」對照表的 A 批。
- 只改 `get_zone_cols()` 的欄清單,不動 schema
- 前端 COL_META 同步加項
- **序號 = 即時算列序,不存欄位**(seq 已重複 1957 組)
- **目標產能(EOLR)= 取 model_ie_process.eolr,不新建段層表**
- 每個分區改完當場驗:該分區欄數 = 標準格式欄數

**紅向**:①欄數對不上 → 必紅 ②seq 存成欄位 → 必紅

---

# Q2 · 前端寫死點全部改動態

740 `total=1+cols.length+posts.length*3` / 754 `colspan total-2` /
596 `colspan '3'` / 887 / 888 / 1053 / 1128 `className.slice(3)`

**紅向**:加一欄後表頭欄數對不上 → 必紅

---

# Q3 · database.py:3634 `SELECT *` 改具名欄位

---

# Q4 · 補 80 欄(B 批:schema 沒有,ALTER TABLE)

- 走 migration 版本檔,可前進可回退
- 每支 migration 前自動備份 DB
- 改完驗:既有 10295 列 ie_process / 408 列 model_ie_process 筆數不變

**紅向**:①migration 失敗未自動還原 → 必紅 ②既有列數改變 → 必紅

---

# Q5 · 設備種類二層下拉

- IE 段(小寫)↔ `machine_type.segment`(Assembly/Stitching/Stockfitting)加對照層
- **Cutting 段無機種資料 → 空清單 + 「尚未建機種」提示,不擋輸入**
- **唯一鍵用 `machine_type.id`**,顯示 `name_zh` + `name_vi`
- 23 個分區全部套用

**紅向**:①用 (segment,name_zh) 當鍵 → 必紅(Assembly/打磨机 重複)②Cutting 段擋住輸入 → 必紅

---

# Q6 · 重跑 diff,差異歸零

標準格式 272 欄 vs 系統。**出口:零差異。**
不為零就修到零,不停等。

---

# Q7 · 六份真檔自動導入

路徑 `D:\smartpn-secrets\JIM_SOURCE_FILES\IE真檔6份\`
- 用現成 12 支匯入程式,不新寫
- **鞋名從分頁內容取,不從檔名**
- 匯入只建 ART 與道,**Model 由 manager 事後建**
- **能導就導,導不進的跳過並列清單,不擋進度**
- 跳過清單:CSV,欄位 = 檔名,分頁,列,欄名,值,跳過原因

---

# Q8 · 逐格驗收(欄數以標準格式為準,切四批)

★項目名原為「272 欄逐格驗收」。**272 已過期** —— Q4-b 合併重複列之後基準是 262 列,
而它還會再變。欄數一律**從 `IE_標準格式.csv` 算**,不寫進項目名(F-158:
紅向不准寫死欄數;項目名寫死同理,而且項目名沒有任何測試會發現它過期)。

`cutting` → `stitching` → `assembly` → `stf`,每批獨立 commit。
用 `layout_sandbox_5010.db`。
每欄驗:輸入 → 存 → 重開 → 值不漂。
公式欄驗算出的值對不對。

---

# Q9 · 權限操作

- manager:新增 / 編輯 / 刪除 —— 逐端點對照,列出缺哪些並補
- 操作員:輸入每一筆手工資料 → 存(`PUT /api/model/<id>/ie_row`、
  `POST /ie_rows` 整批一交易)→ 備份(6 支備份程式 + `/backup-admin`)
- 唯讀:零可改入口,繞過前端直打 API 也要擋

**紅向**:①唯讀能改 → 必紅 ②editor 能改未分派的 Model → 必紅

---

# Q10 · 全畫面截圖

每個分區 × 三角色 × 十一種狀態。
**存 `D:\smartpn-secrets\shots_48h\`,不進 repo**,`BINARY_ATTESTATION` 具名。

---

# ★ 不做的(等 Jim 回來)

- merge release / 推 approved_commit / 碰 129 —— **一律不做**
- 中樞審圖 —— 截圖照拍,**不停等**,中樞回來補審

---

# 死規則

1. 任一紅自己修到綠再往下,**不停等、不問**
2. 每項 commit → leak gate 獨立判 exit code → push → ls-remote 複驗
3. 每項完成即更新 QUEUE_STATE(ITEM / STATUS / EVIDENCE_SHA / NEXT_ITEM / BLOCKED_BY)
4. context 將滿依九欄模板寫交接單
5. 待裁事項寫 PENDING_RULINGS,**用最合理做法先做並註明「暫定,待裁」**
6. QUEUE_DONE 才停
7. **每完成一項即產 `00_HANDOFF/STATUS.md`(固定七行)並 push 到 public repo
   `Jimforsmartpn/smartpn-status`**(Jim 2026-08-10 Q0)。
   指令:`python tools/status_push.py --now/--progress/--last/--red/--next/--pending`
   —— 該支自帶 leak gate(exit code 判生死)與 ls-remote 複驗,閘門非 0 會自動撤回 commit。
   中樞讀取:`https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/STATUS.md`
8. **地基每次 append,同一輪一併推到 status repo**(F-166,Jim 2026-08-10)。
   `tools/status_push.py` 已把 `00_FOUNDATION_LOCK.md` 一起帶,不需額外指令。
   地基讀取:`https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/00_FOUNDATION_LOCK.md`

---

# ★Q4 放回隊列(F-168,Jim 2026-08-10)

原判「B 批 = 0 格,一次 ALTER TABLE 都不用」→ 整項跳過。
該結論建立在「`IE_標準格式.csv` 在本機找不到」之上。基準到齊後,
標準格式列出而 schema(`migrate.py` 遷移鏈實得 43 欄)**沒有**的欄至少十個:

```
machine_speed / machine_cut_time / machine_efficiency   (cutting/ATOM)
cut_machine_operators                                    (cutting/裁斷機)
pairs_per_bobbin / bobbin_change_time / manual_time /
clamp_change_time / machine_time / total_machine_time    (stitching/電腦針車)
```

**前提垮 → 跳過的裁定自動失效(F-168 通則)→ Q4 照本檔上方原樣做,不需另行放行。**

★Q4 同時要處理 **F-169 欄名收斂**:權威 = 標準格式的「欄位名(系統)」
→ 備註 `note`(現行 schema 是 `remark`)、設備種類 `machine_type`(現行是 `equipment_type`)。
收斂前 `get_zone_cols()` 回 schema 名,測試以 `ALIAS` 對照,**那是過渡態,不是第二套權威**。

**執行順序不變**:Q2 → Q3 → **Q4** → Q5 → … → QUEUE_DONE。

---

# ★Q11~Q17 的下落(2026-08-10 全庫查證)

**結論:存在,但只是一個「範圍佔位」,沒有任何一條有個別定義。**
且它們**不屬於本檔的隊列** —— 依 F-159,那是 C-007c/QA 30 小時自主排程隊列,
編號應加前綴寫成 **QA-11~QA-17**。本檔的隊列只有 Q1~Q10。

★code 前一輪只查 `QUEUE_48H.md` 一個檔就回報「不存在」,**那是查得不夠**。
Jim 判斷它們存在是對的。以下是五類查詢的實得。

## 出處(唯一):`00_HANDOFF/CURRENT_STATE.md`

```
:222  | Q6~Q17  | ⏳ 未開始 | — | — |
:254  | Q10~Q17 | ⏳ | — | — |
:341  | Q11~Q17 | ⏳ | 未開始 |
```
三處**都是同一種範圍佔位列**,沒有展開。同檔的 QA 隊列已展開的是:
Q1 收 5932 殘留 / Q2 地基逐條核 / Q3 F-026+突變④ / Q4 三角色動線 / Q5 CRUD 六件 /
Q6 系統驗證 / Q7 新手三分鐘 / Q8 零回歸+leak / Q9 斷網無鑰匙雙擊 / Q10 出包 /
**Q9.5 Excel 導出/導入(下一項,未開始)**。

## 個別定義:查不到

| 編號 | 全歷史全 ref 的不同上下文 | 唯一線索 |
|---|---|---|
| Q11 | 0 | — |
| Q12 | 1 | `GOLDEN_DATASET.md:214`「§7 完成時數/完成日期、§8 勾選外移、§9 滿載率、§10 外包 —— 對應 Q12/Q13」 |
| Q13 | 1 | 同上 |
| Q14 | 0 | — |
| Q15 | 0 | — |
| Q16 | 0 | — |
| Q17 | 0(只出現在 `Q6~Q17`／`Q10~Q17`／`Q11~Q17` 三種範圍寫法裡) | — |

## 五類查詢與實得

1. `git log --all -S"Q11".."Q17"` —— 全歷史全分支:命中的 commit 全部只動到上面那幾行範圍佔位。
2. `grep -rnE 'Q1[1-7]'` 整個 repo:8 處,扣掉 `package-lock.json` 的 base64 偶合與
   本輪自己寫的兩處,實得只有 `CURRENT_STATE.md` 三行 + `GOLDEN_DATASET.md` 一行。
3. `D:\smartpn-secrets\`:文字檔(md/txt/csv/py)命中 **0**;
   `*.json` 的 `Q1198` 是資料值不是隊列項;xlsx/png 命中為二進位偶合。
   **`qa_queue_prompt.txt` 不存在**。
4. `D:\smartpn-wt-bianzhi-spec`:命中 **0**。
5. stash(`stash@{0}`)與全部 20 個分支:除上述範圍佔位外無他。

## 處置(暫定,待裁)

- **不併進本檔的 Q 編號**:它們是另一條隊列,併進來會造成第二次撞號(F-159 就是為此立的)。
- 若要做,需要中樞**先給出 QA-11~QA-17 各是什麼**——現在檔案裡沒有,猜不出來。
- QA 隊列真正的「下一項」是檔案裡寫明的 **Q9.5 Excel 導出/導入**,不是 Q11。

---

# BACKLOG(Jim 2026-08-10 裁定:本輪不做,不併進 Q1~Q10)

| 項 | 狀態 | 理由 |
|---|---|---|
| **QA-11~QA-17** | **定義待補,不在本輪範圍** | 無個別定義,檔案裡沒有,**不得猜**。唯一線索:`GOLDEN_DATASET.md:214`「§7 完成時數/完成日期、§8 勾選外移、§9 滿載率、§10 外包 —— 對應 Q12/Q13」。等 IE 表 Q1~Q10 跑完再談 |
| **QA Q9.5 Excel 導出/導入** | **本輪不納入** | 不在本檔 Q1~Q10 裡;本輪目標是**標準格式與系統一致**。`CURRENT_STATE.md` 標它為 QA 隊列的下一項,兩條隊列各走各的(F-159) |

★這兩項**不佔用本檔的 Q 編號**,要做時另立或加 `QA-` 前綴(F-159)。

---

# 死規則第 8 條 · 擴充(Jim 2026-08-10)

原文只講「地基每次 append 同一輪一併推」。**擴充為:下列七個檔任一有異動,同一輪一併推 status repo。**

| # | 檔 | 為什麼要在網址上 |
|---|---|---|
| 1 | `STATUS.md` | 七行狀態,中樞的主要抓取點 |
| 2 | `00_FOUNDATION_LOCK.md` | 唯一權威地基(F-166) |
| 3 | `IE_標準格式.csv` | F-163 第③步要新視窗自證 272 欄(F-167) |
| 4 | `QUEUE_48H.md` | 中樞讀不到隊列就無法判斷還剩什麼 |
| 5 | `IE_開發流程_JIM定版.md` | Jim 定的八步流程(F-156 四份權威之一) |
| 6 | `PENDING_RULINGS.md` | 待裁事項,中樞要據此下裁定 |
| 7 | `CURRENT_STATE.md` | 現況與 QA 隊列進度 |

**實作**:`tools/status_push.py` 的 `MIRRORED` tuple。`ALLOWED` 由它算出,
∴ **加檔只改一處**,不會出現「複製了卻沒放行」或反過來。
**推之前一律跑 leak gate 判 exit code**;首次納入前已逐檔預掃(詞庫 279 key):
六份**全部 ART 0 命中、鞋型詞 0 命中**,`CURRENT_STATE.md` 亦然 → 不需代號化。

---

# BACKLOG · QA 隊列定義(Jim 2026-08-10 取回,依 F-159 加 `QA-` 前綴)

**這一段補上前面「QA-11~QA-17 定義待補」那一列的內容。**
★全部 **backlog,不納入本檔 Q1~Q10**,不佔用本檔 Q 編號。

| 編號 | 定義 | 狀態 |
|---|---|---|
| **QA-9.5** | **Excel 導出/導入** —— 員工可下載 → Excel 補完 → 上傳 → 走**同一條送審流**,**不強迫改習慣** | 定義已有 |
| **QA-11** | **B 包**:建帳號介面(admin 建 manager、manager 建編輯者,**★只補介面,不重造既有權限**)＋ 審核歷史頁 | 定義已有 |
| **QA-12** | **C 工程** | ★**定義待補**(只有代號,不得猜) |
| **QA-13** | **D 工程** | ★**定義待補**(只有代號,不得猜) |
| **QA-14** | **E 工程** | ★**定義待補**(只有代號,不得猜) |
| **QA-15** | **同一 ART 各階段對比頁** | 定義已有 |
| **QA-16** | **資料自檢頁** —— 每日比對現庫 vs 前日備份,**逐表列數 + Σ** | 定義已有 |
| **QA-17** | **FOB vs IE 人數比較表** —— **純衍生零輸入**;報價 > IE 綠、< 紅 | 定義已有 |

★**QA-12/13/14 標「定義待補」而不是留白**:留白會讓下一棒以為那三項不存在,
標出來才看得見「這裡欠三個定義」。**不得猜** —— C/D/E 工程各是什麼,檔案裡沒有。

★與先前查證的對照:`GOLDEN_DATASET.md:214` 說「§7 完成時數/完成日期、§8 勾選外移、
§9 滿載率、§10 外包 —— 對應 Q12/Q13」。那是**編制表的區塊編號**對應到 QA-12/QA-13,
可作為補定義時的線索,但**它本身不是定義**(沒說要做成什麼、給誰用、出口是什麼)。

★`QA-9.5` 的編號沿用 `CURRENT_STATE.md` 原寫法(它排在 QA-10 出包之後、QA-11 之前),
**不改號**——改號會讓既有交接檔對不上(F-159 立此前綴規矩的同一理由)。

---

# 死規則第 8 條 · 再擴充:十三檔(Jim 2026-08-10)

**IE 七檔 + 編制表六檔 = 十三檔。任一有異動,同一輪一併推 status repo。**

| # | 檔 | 線 | 是什麼 |
|---|---|---|---|
| 1 | `STATUS.md` | IE | 七行狀態 |
| 2 | `00_FOUNDATION_LOCK.md` | IE | 唯一權威地基(F-166) |
| 3 | `IE_標準格式.csv` | IE | 272 欄唯一基準(F-147/F-167) |
| 4 | `QUEUE_48H.md` | IE | 現行隊列 |
| 5 | `IE_開發流程_JIM定版.md` | IE | Jim 定的八步流程 |
| 6 | `PENDING_RULINGS.md` | IE | 待裁事項 |
| 7 | `CURRENT_STATE.md` | IE | 現況與 QA 隊列進度 |
| 8 | `BIANZHI_BLOCKS.md` | 編制表 | **14 區塊結構(Jim 定,主)** |
| 9 | `BIANZHI_SPEC.csv` | 編制表 | 規格 75 欄 |
| 10 | `BIANZHI_GAP.csv` | 編制表 | 差異表 |
| 11 | `BIANZHI_GAP_RULING.csv` | 編制表 | 19 條預裁 |
| 12 | `BIANZHI_TEST_SCENARIO.md` | 編制表 | 七幕期望值 |
| 13 | `SHARED_SPEC.md` | 共用 | 233／EOLR／MP／PPH／標時三套算法 |

★**為什麼編制表也要上去**:編制表線與 IE 線是兩條線(worktree 都不同),
但**中樞只有一個**,它要同時看得到兩邊才排得出順序。

**實作**:`tools/status_push.py` 的 `MIRRORED`。`ALLOWED` 由它算出 → **加檔只改一處**。
**推前一律跑 leak gate 判 exit code**;編制表六份首次納入前已逐檔預掃(詞庫 279 key):
**全部 ART 0 命中、鞋型詞 0 命中** → 不需代號化。

---

# 已宣告、尚未交付的檔(2026-08-10)

| 檔 | 狀態 | 實查 |
|---|---|---|
| `00_HANDOFF/BIANZHI_開發流程.md`(十三步) | **尚未交進來** | `files (11)/(12)/(13).zip` 三包**皆無**;repo 也沒有 |

Jim 說「在下次交的 zip 裡」。`tools/status_push.py` 已把它登記在 `MIRRORED_PENDING`:
**檔案一出現就自動納入鏡像**,不需要再改一次程式。
每次推送會印出還缺哪幾份,∴「宣告了但沒交」不會靜靜地被忘掉。

---

# 收檔 `SmartPN_00_HANDOFF_0810_0404.zip`(2026-08-10 11:05)

**只收兩份新檔,其餘一律不覆蓋**(逐檔機械比對後決定):

| 檔 | zip | repo | 判定 |
|---|---|---|---|
| `BIANZHI_開發流程.md` | 29,984 | — | **新檔 → 收**(783 行) |
| `欄位字典.csv` | 7,029 | — | **新檔 → 收**(46 個相異欄位) |
| `IE_標準格式.csv` | 33,929 | 31,183 | ★**zip 較長但較舊 → 不覆蓋** |
| `00_FOUNDATION_LOCK.md` | 68,026 | 164,946 | zip 較短 → 不覆蓋 |
| `QUEUE_48H.md` / `TASK_BOARD.md` / `PROGRESS.md` / `129_CUTOVER_PLAN.md` | 皆較短 | | 不覆蓋 |
| 其餘 36 份 | | | 逐位元組相同 |

★**「較長」不等於「較新」**——`IE_標準格式.csv` 的 zip 版 272 列 / 23 分區,
`equipment_type` 還有 11 列、`assembly/成型` 重複分區還在,是 **Q6 合併之前**的版本。
repo 版 251 列 / 22 分區才是裁定後的。**只看大小會把 Q6 的成果整個退掉。**

status repo 允許清單 → **十五檔**;`MIRRORED_PENDING` 清空(兩份都已交進來)。
