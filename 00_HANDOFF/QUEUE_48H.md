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

# Q8 · 272 欄逐格驗收(切四批)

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
