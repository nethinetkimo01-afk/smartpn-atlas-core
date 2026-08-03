# DEFECT_LOG — 缺陷登錄

**每個 bug 一列:編號 / 發現方式 / 根因 / 修在哪個 commit / 防再犯的測試名。**
★**同類第二次出現 → 標記「流程要改」而非「修完了事」**(見文末根因分類統計)。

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
| **D-F047-03** | **空分區每按一次儲存就長出一條鬼列** —— 只打 1 道，畫面回報「已儲存 5 道」 | editor 畫面逐格輸入實測(`test_f047_editor_manual_input.py`) | `zoneTable()` 的 `z.rows.length? z.rows : [{seq:1}]` 會在**沒有資料的分區憑空畫一列 isNew=false 的列**，該列吃到寬放%預設 10 → `saveAll` 的 `any` 判定為真 → 每個空分區各存一條只有寬放%的鬼列。原碼註解只防到 isNew 那一列，沒防到這條合成列 | 本輪 | `test_f047_editor_manual_input.py::E-4`(總列數 == 空白新增列數) |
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
