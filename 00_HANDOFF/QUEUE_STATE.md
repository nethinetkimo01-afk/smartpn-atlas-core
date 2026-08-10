# QUEUE_STATE — Q-A 隊列狀態（機器可讀 + 人可讀）

> **用途**：續跑機制的單一狀態源。每完成一項就更新這一份。
> **狀態標記**：`QUEUE_STATE=RUNNING` / `QUEUE_STATE=QUEUE_DONE`。
> 不是 `QUEUE_DONE` 就從「下一項」接著跑。

```
QUEUE_STATE=RUNNING
QUEUE_NAME=S 隊列（中樞 2026-08-07 令）：清障五項 → 通過後才下 48 小時隊列
ITEM=清障 5/5 已完成，等中樞驗收
STATUS=清障完成，**等中樞放行才開 48 小時隊列**  # ★②類（merge release／推 approved_commit／碰 129）中樞已裁「本輪一律不做」
S_WHY=★**為什麼 P 隊列收隊後這裡要翻回 RUNNING**：中樞 2026-08-07 裁定第 1 項。
      舊值 QUEUE_STATE=QUEUE_DONE 會讓 `queue_resume.py` 判「不啟動」→ relay 永遠不接手。
      ★本棒刻意把這一項**放到最後才做**：前面四項還沒 commit 時就翻成 RUNNING，
      排程一觸發（每 2 小時）就會撞到半成品的 relay 腳本。
S1_DONE=**排程守門改成 worktree 範圍**（`tools/runner/queue_resume.py`）。
      舊判準 `count_claude() > 0` 是**全機**計數 → 實得 `queue_resume_log` START 31 次、
      **exit=3（skipped）28 次**、exit=0 僅 2 次；本機常態同時開 2〜3 個視窗
      （編制表線在 `D:\smartpn-wt-bianzhi-spec`）→ 排程幾乎永遠不接手。
      ★★**純比對 cwd 的做法被實得推翻**：claude 的 cwd **不一定等於它在動的 worktree**。
        2026-08-07 15:5x 實測 `D--smartpn-mp-model-wt` 專案目錄最新 jsonl 停在**前一天 20:30**，
        而當下正有 session 在動這棵樹（cwd 是 `C:\Users\jim`）→ 純 cwd 比對會判「沒人」，
        放 relay 進來**與人雙寫**。∴ 改成**四**條判準任一成立即 busy：
        ①鎖檔 `.atlas_worktree.lock` 的 PID 還活著（relay 自己取／釋放）
        ②本 worktree 的 `.claude/projects` 目錄在 `ATLAS_WT_IDLE_SEC`(900s) 內被寫過
        ③本 worktree 的 `.git/index`／`HEAD`／`logs/HEAD` 在同窗口內被動過
        ④**工作樹檔案**在同窗口內被寫過（跳過 `.git`／`screenshots`／`__pycache__` 等
          會被非人為動作改動的目錄；一命中就 early exit，實測 **0.21 秒**）
      ★★**第④條是本輪複驗當場補的，不是設計時想到的**：改完先自己跑一次，
        實得判準③說「git 1717 秒沒動 → 閒置」，而**當下正有 session 在編輯這棵樹** ——
        它只是連續 28 分鐘都在改檔、沒下任何會動 `.git/index` 的指令。
        ∴ ①②③ 全部沒命中，relay 會被放進來雙寫。
        **「沒有 commit」不等於「沒有人在工作」，而編輯期比 commit 期長得多。**
      守衛 `test_queue_resume_guard.py` **17 綠/0 紅**，兩條紅向都實跑：
        E 段換回舊判準 → 同一棵閒置樹立刻被判忙（＝28/31 的成因），還原後回綠；
        G 段 git 沒動但檔案剛被編輯 → 仍判忙（命中④），把檔案也放久才判閒置。
      ★**殘留風險據實記**：純「思考中、超過 900 秒完全沒寫任何檔」的 session 四條都測不到。
        要完全消除只能讓所有寫入者都取鎖，而互動 session 不會自己取鎖。**有界、已知、未解**。
S2_DONE=**F-150／F-151 修掉**（`D:\smartpn-secrets\runner\auto_resume.bat`，改前已備份到
      `runner/_backup_20260807/auto_resume.bat.orig`，sha256 複驗一致）。
      F-150：`:loop` 加讀 `QUEUE_STATE.md`（呼叫 `queue_resume.py` 報告模式，**單一解析器**，
             不在 .bat 裡再寫一份 parser）→ 新增 `:stop_state` 出口。
             修前實得：2026-08-06 隊列已 DONE 卻又空轉 3 輪，每輪真燒一個 session。
      F-151：EXPORT leak 探針**移出 .bat**成 `tools/runner/export_leak_probe.py`。
             ★不是加 `%%d` 跳脫 —— 那只撐到下一個在 .bat 裡寫字串的人。
             cmd 在**解析階段**就把 `%d'%` 展開成空字串 → python 收到 `print('hits=len(h))`
             → SyntaxError → 被當成「leak 沒過」。實得 EXPORT SKIP 39／WRITTEN 0，
             桌面 `STATUS_auto.md` 從上線至今**一次都沒產生過**。
             新探針退出碼分三態：0 乾淨／1 真有命中／**2 探針自己壞了** ——
             F-151 拖了 39 次沒被發現，正是因為「壞了」和「有 leak」用同一個碼。
S3_DONE=**R00_MAX_ROUNDS 24 → 200**（同檔）。修前實得 2026-08-01T04:45:31
      `STOP: max progress rounds reached (24); queue NOT done`。48 小時約需 30〜60 輪。
S4_DONE=**「缺欄 × schema 有/無」對照表** → `00_HANDOFF/IE_80COL_GAP.csv`（76 列，
      產生器 `tools/dump_80col_gap.py` 可重跑）。
      ★**B 批 ＝ 0 格**：中樞點名的缺欄（目標產能(EOLR)／備註／設備種類）**全部 schema 已有**
      → **一次 `ALTER TABLE` 都不需要**，只改 `get_zone_cols()` 欄清單（A 批 51 格）。
      序號 20 格歸 N 批（中樞 1-3 裁：即時算不存欄位）。
      ★另有 3 區（電腦針車 12／ATOM 9／裁斷機 6 ＝ 27 欄）**列不出欄名**：
        要對照 `IE_標準格式.csv`，而該檔在 D:／桌面／Downloads **全都找不到**。**未猜**。
S5_DONE=**`SELECT *` 改具名欄位**（`database.py` 的 `list_ie_models()` 分區小計批量查詢）。
      ★**中樞給的理由要更正**：`get_conn()` 設了 `row_factory = sqlite3.Row`
      （`database.py:177/194`），存取一律 **by name** → **欄序從來不是那裡的風險**。
      真風險是下一行的 `dict(r)`：把整列 43 欄攤成 dict 餵進 `zone_rollup()`，
      加欄會**安靜地**多塞鍵進算式。具名後關掉這條路，順帶 43→25 欄。
      守衛 `test_mip_named_cols.py` **12 綠/0 紅**。
      ★★**這支守衛第一版自己就是假綠**（已修，教訓入帳）：AST 只掃 `row['k']`／`row.get('k')`，
        而 `row_std()` 是透過巢狀 helper `f('layers_per_cut')` 取值 → 整組裁斷機源頭欄被漏掉，
        `row_std 讀到 0 個鍵` 卻照樣判綠。改成「收集函式體內所有字串常數再與 PRAGMA 取交集」。
S_SCANNED=★按類別掃全檔（不只改被點名那一處）：`SELECT * FROM model_ie_process` 全檔共 **6 處**
      （1736／2661／2989／3114／3370／3634）。本輪只改 3634（中樞點名、且是唯一的**全表掃描**）；
      其餘 5 處都是單列或已用 WHERE 收斂，同型但爆炸半徑小。**據實列出，未一併改，列待裁。**
S_LOCK=`.atlas_worktree.lock` 已加進 `.gitignore`（執行期產物；留在 git status 會讓
      deploy 的 preflight 0-2「工作樹乾淨」直接拒絕開始）。
NEXT_ITEM=等中樞驗收清障五項；通過後才下 48 小時隊列（②類本輪一律不做）
P1_DONE=P-3 由**另一個視窗**（claude.exe PID 9112）完成並 push `dccef11`，本棒接手時當場 ls-remote
        對出 origin/mp-on-model-fill ＝ dccef11 ＝ 本地 HEAD → **不重做**（中樞已審過）。
        機械複驗：`hdr.frozen`／`hdr.main` 在 `ie_model_edit.html` 只剩 292/294 行的
        `renderLegend()`，`zoneTable()` 的 hdr1 內已無；守衛 `test_p3_band_header.py` 365 行新增。
P1_LESSON=★**本棒開場的獨佔驗證抓到它**：R26 三道判準跑完發現 9112 是活的（父進程鏈自證非我這條），
        Jim 關掉後複驗只剩我的 10840 才動工。★而且它**真的在同一個工作樹寫檔**——
        07:52 grep 到的 `atlas_i18n.js:71` 還是舊長句，09:00 再讀已是修後版。
        **獨佔驗證不是儀式，這一輪它擋掉的是一次真的並發改檔。**
P2_DONE=多地備份四項驗證 ＋ 八步 ＋ rollback（commit `789b0db`）。129_CUTOVER_PLAN 第六部
        第 1／2／3 項原標「待實作」＝**動到正式機資料的那條保護實際上不存在**，本輪補上。
        `_backup_129.py`（零第三方依賴，DB 用 sqlite backup API 取一致性快照）／
        `_smoke_129.py`（純標準庫真 HTTP）／`_rollback_129.py`＋`atlas_129_rollback.bat`（ASCII-only）。
        ★rollback **實際演練** 11 綠/0 紅：10295 →（真的刪 500 列）9795 → 還原 10295，
        Σ 1836.18 一併回復；來源鏡像 mtime／size 全程未變。
        守衛 `test_129_backup_rollback.py` **32 綠/0 紅**，Jim 明訂的四條紅向**全部實測會紅**。
P3_DONE=重跑 pack drill ＋ bf（commit `eafb4c8`）。★**第一次重跑 87/87 全綠但綠得沒有意義**——
        去看鏡像區才發現三個備份地一個檔都沒有。定因兩個真缺陷：
        ①`_pack_main.Pack` 覆寫 `run_all` 並自己抄了一份步驟表 → 八步在**現場雙擊那條路上是死碼**，
          而 87 條斷言沒有一條在數「安裝走過哪幾步」。修法：抽 `Deploy.core_sequence()` 單一表述；
          守衛 `test_129_pack_steps.py` **23 綠/0 紅**（紅向換回舊寫法：②⑦⑧確實消失且**照樣 ok=True**）。
        ②冒煙4 會讓 **129 首裝被自己擋掉並自動還原**：`data_entry` 是唯一有 `ie_edit` 的角色，
          而 F-032 明訂編輯者只能編輯派給自己的 → 臨時 `_smk_ed` 沒有分派 → 必然被擋。
          修法：目標 Model 暫時分派、用完精準移除（`ie_assignments` 是加列表，完全可逆）。
        修後實得：pack drill **87/87 綠 0 紅**（八步真的跑起來：③收 PID、⑦冒煙、⑧筆數 10295 未變、
        三地各 6 份、還原入口裝到鏡像區）／bf **51 綠 0 紅**（修前 50/1，f-1 exit 1）。
        ★四個真實備份位置演練前後**皆不存在** —— 零污染，機械複驗過。
P4_DONE=三閘門全綠（全部重跑，未沿用）：`data_leak_gate` **5/5**／`hub_gate` **83/83**
        （CAT1 18・CAT2 18・CAT3 1・CAT4 26・CAT5 10・CAT6 10）／`breaker_gate` **7 項全擋**。
        隔離庫 kind=test、隔離埠 **5798**，跑完即銷毀；未碰 5000 本尊／正式庫／真 129。
        release **純 FF** `bd5c412..eafb4c8`（非 force，ls-remote 複驗）；
        `approved_commit` bd5c412 → **eafb4c8**（plumbing 造 `3ae6e70` 在 origin/main 之上，
        機械複驗**只動一個檔、3 增 3 刪**；逐項外洩舉證 4 綠/0 紅——閘門的「待 push」範圍掃不到它）。
        ★`last_good` 維持 **9c1e8e6**（129 仍未部署，回滾錨點不變）。
        正式建包（未用 `--allow-unaligned`）：三 sha 自然對齊 → 包在
        **`C:\Users\jim\Desktop\deploy_129_20260807_1004_eafb4c8`**，`gate_aligned=True`、
        bundle 28.0 MB 取碼自證 HEAD=eafb4c87da68。
        包內附：`docs/129_CUTOVER_PLAN.md`／`IE_操作卡.md`／`IE_使用手冊.md`／`MODEL_SETUP_GUIDE.md`／
        `KNOWN_LIMITS.md`（四個零資料分區凍結：裁斷手工／YINGHUI／移印／轉印）／
        `BACKUP_VERIFY.md`（備份驗證輸出）／`ROLLBACK_DRILL.md`（演練紀錄）／`atlas_129_rollback.bat`。
        5010 以本批新碼重起（先依 netstat 精準收掉舊服務 PID 852）：
        health 實得 `release_version=eafb4c8`／`env=test`；`_q6_walkthrough_5010.py` **19 綠/0 紅 exit 0**。
P_FLAG=**已刪 `D:\smartpn-secrets\QUEUE_DONE.flag`**（520 bytes；Jim 本輪明令）→ relay 可再啟動。
       ★要收隊時記得重建它，否則 relay 會一路空轉到 `R00_MAX_ROUNDS`（見 R3_WHY／F-150）。
P_UNVERIFIED=★**真 129 上一次都沒跑過**（R21：換環境視同未測）。以上全部只對機器 B NB-JIM
       的演練環境有效。★另有一項**已知且未修**的既有弱點：`restore()` 開頭固定 `stop_service()`，
       ∴ 當「進場前服務是活的」時，還原-3「服務存活狀態 == 進場前」必然判紅。
       129 現場 5000 進場前就是死的 → 不會觸發；但它是**碰巧為真**，不是被守住的性質。列待裁。
NEXT_ITEM=—（P 隊列已 QUEUE_DONE；下一棒請等新令）
P3_DONE=**守衛 `flask_backend/tests/test_p3_band_header.py` 46 綠/0 紅 exit 0**；
        紅向 `_p3_redproof.py` **19 綠/0 紅 exit 0**（四個變異各自**實體**抽掉皆真轉紅：
        M1 讓標籤回到表頭→`B-1` 8 條紅【★中樞指定的那條】／M2 底色改回同色→`B-5` 6 條紅／
        M4 抽掉欄重排→`B-5b` 14 條紅／M3 拿掉說明列→`B-6` 16 條紅；
        還原後 sha256 **逐位元同** `ca52136e96b3d031…`，還原後複跑回 exit 0）。
P3_FIX=①「凍結區／主計算區」文字**移出 `thead`**，改到頁頂黃底說明列 `#legend` **整頁講一次**
       （實得：整頁 innerText 命中 **1 次**、`table.zt thead th` 全文命中 **0 次**，zh／vi 各驗）
       ②兩段改**底色分隔**：凍結區表頭 `rgb(215,225,247)` vs 主計算區 `rgb(238,242,250)`、`.frz-2` 分隔線加深
       ③**無 post 的分區整列不輸出**（`tr.hdr1` 從此只是 post 工序名那一層）
P3_NUMBERS=★**與中樞說法不符，據實記**：中樞記「一頁重複九次」，實得裁斷頁是 **8 個分區**
       （裁斷機／裁斷手工／ATOM／EMMA／Laser／YINGHUI／移印／轉印）。其中 **5 個無 post → 真的少 5 列**；
       另 3 個（裁斷機／EMMA／YINGHUI）的 `hdr1` 保留，但**只裝 post 徽章、零夾帶說明**
       —— 那一層是 `IE_UI_SPEC` §三之二明訂的第一層，且 `test_pr125`／`test_m032`／`test_f047` 三支
       都以 `tr.hdr1 th[data-ph1]` 數 post 組數。整頁 thead 列數實得 **19 ＝ 8×2＋3**。
P3_EXTRA=★**附帶修復（既有缺陷，非本輪產生）**：凍結區的欄**不連續**——`#`(sticky left:0) 與
       `部件名稱`(sticky left:40px) 都凍結，中間卻夾著沒凍結的 `材料類別`（實得索引 `[0,2]`，
       `_p3_probe_band.py` 逐欄量 computed style）。①底色一上去就讀成「兩個不相干的欄」而非一段
       → ②不成立；②橫捲時 `材料類別` 會鑽到 `部件名稱` 底下（z-index 6 蓋 5）才捲出去。
       修法：名稱欄排到序號欄正後方（＝`IE_UI_SPEC` §三之二的圖）。**只動顯示順序，不動 key／資料／存檔口**；
       `材料類別` 仍非凍結欄，既有 `L-2d` 前提自證不變。地基 **F-153**。
P3_ZERO_REG=**零回歸 13 支全綠、合計 491 綠 / 0 紅**（欄序動過，全部重跑未沿用）：
       `test_p3_band_header` 46／`test_iui_layout` 26／`test_pr125_dynamic_post` 20／
       `test_m032_post_actual` 19／`test_f047_correctness_gate` 44／`test_t1_full_fill` 32／
       `test_t1_seven_asserts` 50／`test_f047_editor_manual_input` 88／`test_c007c_role_journeys` 56／
       `test_r11_lock_flow` 33／`test_f051_production_target` 27／`test_f047_post_ops_in_zone` 25／
       `test_c007c_system_flow` 25。環境：**機器 B（NB-JIM）**、隔離庫 `%TEMP%\p3band_<pid>.db`、
       隨機隔離 port、Playwright chromium 1600×1000。**未碰 5000 本尊／正式庫／真 129。**
P3_SHOTS=送審兩張（合成資料，已在 `BINARY_ATTESTATION.md` 具名切結）：
       `00_HANDOFF/screenshots/301_p3_zh_裁斷機編輯頁_區段說明移出表頭.png`
       `00_HANDOFF/screenshots/302_p3_vi_裁斷機編輯頁_區段說明移出表頭.png`
P3_FLAG=★`D:\smartpn-secrets\QUEUE_DONE.flag` **本輪刻意未刪**：刪了 relay 會接著自動跑 2〜4，
       而中樞明令「第 1 項截圖過審才執行 2〜4」。**要放行時先刪 flag 再跑 `queue_resume.py --run`。**
LAST_QUEUE=隊列 2〜7（Jim 2026-08-06 令）＝ DONE，七項全綠，紀錄保留於下
R3_WHY=★**本輪（relay ROUND 3，2026-08-06 20:18:50 起）為什麼還會被叫醒**：上一棒已把
       QUEUE_STATE 標成 QUEUE_DONE 並 push（`ad52f9d`，20:17:31），但**relay 根本不讀這個檔**。
       `auto_resume.bat` 的 `:loop` 首行只有 `if exist "%R00_FLAG%" goto stop_flag`，
       `R00_FLAG` 預設 `D:\smartpn-secrets\QUEUE_DONE.flag` —— 讀 `QUEUE_STATE.md` 的是
       `queue_resume.py`，而**那支只在啟動時判一次**。∴ 不建 flag 會一路空轉到 `R00_MAX_ROUNDS=24`
       （還剩 21 輪，每輪都真的燒一個 session）。**入地基 F-150。**
R3_FLAG=**已建 `D:\smartpn-secrets\QUEUE_DONE.flag`（520 bytes，20:22:56）** → relay 這一輪結束後
       走 `:loop` 就會 `STOP: QUEUE_DONE flag present`。★要重新開跑：**先刪掉那個 flag**，
       再跑 `python tools/runner/queue_resume.py --run`（不刪的話 queue_resume 啟動了 relay 也會立刻停）。
R3_REDPROOF=**flag 判準的紅向對照，隔離跑不碰正式 relay**（`R00_FLAG`／`R00_LOG`／`R00_OUTDIR`
       全注入臨時目錄、claude 換 `stub_claude.py`、`R00_MAX_ROUNDS=1`、`R00_EXPORT=0`）：
       ①無 flag → `ROUND 1 START`＋`ROUND 1 OK`，stub 計數檔實得 **1**
       ②有 flag → `STOP: QUEUE_DONE flag present after 0 progress round(s)`，
         stub 計數檔 **根本沒生出來** ＝ 連叫都沒叫（不是「叫了但數到 0」）。
       另跑 `python tools/runner/queue_resume.py`（報告模式）實得「決策：隊列已標記完成→不啟動」exit 0。
R3_EXPORT_BUG=★**另抓到一個真缺陷：relay 的 STATUS 桌面匯出從上線至今一次都沒成功過**（入地基 F-151）。
       `auto_resume.bat` `:export` 的 leak 探針寫 `print('hits=%d'%len(h))`，**`%` 在 .bat 裡沒跳脫**
       → 批次檔解析階段把 `%d'%` 展開成空字串，送進 python 的是 `print('hits=len(h))`
       → `SyntaxError: unterminated string literal` → exit 1 → 被 `:export` 當成「leak 沒過」。
       實得統計：`EXPORT SKIP` **39 次**／`EXPORT WRITTEN` **0 次**／
       `C:\Users\jim\Desktop\STATUS_auto.md` **不存在**。方向是 fail-closed（**沒有外洩**），
       但那行訊息**在說謊**——聽起來像 STATUS 有 leak，其實是探針自己炸了（同 F-149 的形狀）。
R3_NOT_FIXED=★**F-151 本輪未修，理由是機械的兩條，不是偷懶**：①`auto_resume.bat` 在 repo 外且
       **無版控副本**（`git ls-files` 命中只有 `tools/runner/queue_resume.py`），改壞無從回溯；
       ②cmd.exe 執行 .bat 是**按檔案偏移量邊讀邊執行**，而那支 relay **此刻正在跑**（PID 14896），
       當場改會讓它讀到錯位的行。→ **列待裁**：要修請在 relay 停妥後，
       並同時決定要不要把它納入 repo 版控（修法：`%d` → `%%d`、`%len` → `%%len`）。
Q7_DONE_4=**三閘門全綠（全部重跑，未沿用）**：`data_leak_gate` **5/5 ALL GREEN exit 0**（每次 push 前各跑一次）／
          `hub_gate` **83/83 exit 0**（CAT1 18・CAT2 18・CAT3 1・CAT4 26・CAT5 10・CAT6 10）／
          `breaker_gate` **7 項攻擊全擋住 exit 0**。隔離庫 kind=test、隔離埠 **5798**，
          跑完即銷毀；**未碰 5000 本尊／正式庫／真 129**。
Q7_DONE_5=**release 推進 ＋ approved_commit（②類，PR-114 署名放行）**：
          `git push origin bd5c412:release` 實得 **cea4a81..bd5c412 純 FF、非 force、rc=0**；
          `RELEASE_GATE.json` 的 approved_commit 由 **cea4a81 → bd5c412**，
          用 plumbing 在 origin/main 之上造 commit `fe4350c`（機械複驗：**只動一個檔、5 增 5 刪**），
          push 後 origin/main=fe4350c。★該 commit 不在本分支上、`data_leak_gate` 的
          「待 push」範圍掃不到它 → **另做逐項舉證**：vocab 279 詞命中 **0**、
          ART 料號樣式命中 **0**、動到的檔只有那一個 .json → CLEAN。
          ★last_good 維持 **9c1e8e6**（129 仍未部署，回滾錨點不變）。
Q7_DONE_6=**正式建包（未用 `--allow-unaligned`、未用 `PACK_RELEASE_REF`）**：
          三 sha 自然對齊（approved=bd5c412 ＝ origin/release tip）。
          包在 **`C:\Users\jim\Desktop\deploy_129_20260806_2007_bd5c412`**，
          MANIFEST 實得 `gate_aligned=True`／`target_commit=bd5c412`／wheels 18／files 25 項，
          bundle 27.6 MB 取碼自證 HEAD=bd5c4125a171。
          ★包內 README 去**包裡**複驗（不是讀 repo）：「截圖未經中樞審查」命中 2 次、
          截圖清單 **39 張且與 repo 目錄集合相同**、與 repo 版 sha256 逐位元同。
Q7_DONE_7=**5010 部署 ＋ 使用者動線**：停掉 2026-08-04 起的舊服務，以本批新碼重起
          （health 實得 `release_version=bd5c412`／`env=test`／`kind=test`，MIGRATIONS 補到 M035）。
          `_q6_walkthrough_5010.py` **19 綠 / 0 紅 exit 0**（舊記 18，多的 1 條是新增的 ③-b2）。
          截圖 11 張寫 **repo 外** `D:\smartpn-secrets\q6_5010_shots`（D-01）。
Q7_8TH_BREAK=★`_q6_walkthrough_5010.py` 是**第 8 支**被 I-1 打斷的既有測試（bf 是第 7 支）。
          另把它的 **③-b 斷言翻面**：原本守 **F-073「生産目標出現次數＝0」**，而 F-073 已由
          **PR-122 正式失效**、F-104 復活 → 實得「生産目標×16」判紅，**畫面對、地基對，
          錯的是斷言**。同型前例：隊列 3 已把 `f047_editor_manual_input` 的 TGT-* 九條翻面
          （79/0→88/0），本條是**同一批漏網的第 10 條**。翻面後另加更嚴的 ③-b2。
          ★③-b2 的選擇器**查實不猜**：第一版猜 `.tgt` 實得 0 格判紅 —— 那是我猜錯不是產品錯；
          查 `ie_model_edit.html` 的 DER_CLASS 實得 **`tg-out`**（F-104 衍生欄家族）。
Q7_PACK_VS_HEAD=★**核可版 bd5c412 ≠ 現在 HEAD e2347ae，差異已機械舉證**：
          `git diff --stat bd5c412 e2347ae` 實得**只有 `_q6_walkthrough_5010.py` 一檔**
          （30 增 7 刪），非測試檔差異數 **0** → **包內產品碼與 HEAD 逐位元相同**。
          ∴ 未為了一支測試腳本再推一次 release（要推也在 PR-114 授權內，但沒有必要）。
Q7_DONE_1=**pack drill 重跑（不沿用 87）**：`test_deploy_129_pack_drill.py` **87/87 綠 0 紅 exit 0**
          （跑在 e62401f，全程 500 秒）。★**第一次那份 87/87 已作廢、不作為證據**：
          紅向 D 是我殺掉卡死的 credential-manager 才失敗的 ＝ 人工介入污染。
          修完重跑那次，紅向 D 實得 **零人工介入**自己乾淨失敗：
          `[X] 5. fetch origin release — fatal: Cannot prompt because user interactivity
          has been disabled. / fatal: unable to get password from user` → exit 1。
Q7_DONE_2=**bf 重跑（不沿用 47）**：`test_129_scenario_bf.py` **51 綠 / 0 紅 exit 0**（截圖 11 張）。
          條數 47→51 ＝ 本輪**新增 4 條前提斷言**（c-2a-pre／c-2c-pre1／c-2c-pre2／c-5b-pre），
          非縮減。commit `dc8692a`。
Q7_DONE_3=**包內 README（PR-114 附帶條件）**：`deploy_129/README.md` ＋ 加進 PACK_FILES。
          寫明「截圖未經中樞審查」＋附 39 張截圖清單。
          守衛 `test_ih_pack_readme.py` **10 綠 / 0 紅 exit 0** —— ★判準是「**建出來的包裡
          真的有這段字**」（C-5/C-6 真建一次包再去包裡讀），不是「repo 裡有一個 README」。
Q7_FIXED=★**本輪抓到並修掉的真缺陷（D-48 落實漏洞，兩處）**，commit `e62401f`：
         D-48 早明訂「git 操作絕不互動…取不到憑證＝乾淨失敗，絕不彈窗」，既有落實三處
         （release_gate._git／_credcheck／nightly_update.bat），**漏掉的偏偏是兩條
         真正會在 129 上被走到的路**：①`deploy_129/_deploy_129.py::git`（雙擊安裝鏈的分支橋）
         ②`flask_backend/update_release.py::git`（更新鍵與 me129_first_update 都走它）。
         實得：pack drill 紅向 D 走到 fetch 時起 git-credential-manager，**CPU 歸零卡 20 分鐘**。
         在 129 現場＝雙擊後畫面停住，等不到 [OK] 也等不到 [X]。★**掛住比失敗更糟**。
         修法照 release_gate._git **既有契約**（D-42），**保留 credential.helper**。
Q7_GUARD=`test_ih_git_noninteractive.py` **11 綠 / 0 紅 exit 0**（N-4 行為層真發 ls-remote：
         **不帶契約 25.4s 掛住／帶契約 0.9s rc=128 乾淨失敗**，快 28 倍）；
         紅向 `_ih_redproof_git.py` **10 綠 / 0 紅 exit 0**，四次實體抽掉全真轉紅、
         還原 sha256 逐位元同、行尾 CRLF 952/245 前後不變。
Q7_SELFCAUGHT=★**本輪被自己的工具抓到三次**（都已修，理由記在碼裡）：
         ①守衛 N-2 用 regex 判「cred 緊跟 git 後」，而 `['git', *args, *cred]` 照樣落在
           字元窗內 → 紅向 R-3 判綠。**順序是結構就該用 AST 判，不能用字元距離猜**。
         ②紅向工具讀寫沒帶 `newline=''`，把兩支產品碼行尾從 CRLF 改成 LF，
           而 `git diff` 因 index 存 LF **完全看不出來**。已還原並機械複驗。
         ③守衛用 `subprocess.run(capture_output=True, timeout=)` 量「掛住」，
           結果**測試自己掛住 5 分鐘**：Windows 上 timeout 只 kill 子進程 git，
           孫進程 credential-manager 還握著同一支管道 → TimeoutExpired 拋不出來。
           改 Popen ＋ 輸出導檔 ＋ taskkill /T /F。★同 F-149：量測方法把要量的東西弄不見。
Q7_BF_FIXED=★bf 是**第 7 支被 I-1 打斷的既有測試**（前 6 支在 I-1 那輪已修，它因為要跑
         6 分鐘 129 演練沒被跑到）。`pg.on('dialog')` 在 prompt 換成頁面內元件後
         **結構上再也不會觸發**。修法沿用 `_atlas_dlg_helper.Answer(pg)`，不自寫第二份。
         兩個紅逐條定因，**都不是產品壞**：①c-2c 真因是 wait 1800ms 不夠（真形狀庫
         materialize 較慢）→ 2500ms；②c-5b 是斷言過期（I-B1 三語層後表頭顯示
         「裁斷｜針車｜成型」）→ 改吃語言無關的 `data-col` 鍵，**收嚴不是放寬**。
Q7_SHOTS=★bf 跑在真形狀複本上，它覆寫的 8 張既有截圖（202–208、211）含真鞋名、
         本輪未做具名切結 → 照 BINARY_ATTESTATION §一「分不出來就不要簽」
         **整批 checkout HEAD 還原、不進 push**（同 Q6 對 33 張的處置）。
Q7_TODO=—（①〜⑦ 全綠，見 Q7_DONE_1〜7）
        ⑤`git push origin <sha>:release`（已驗 cea4a81 是 HEAD 祖先、可 FF）
          ＋ `RELEASE_GATE.json` approved_commit 填同 sha 並進 **origin/main**
          （建包器讀的是 `origin/main:00_HANDOFF/RELEASE_GATE.json`）
        ⑥`python build_129_pack.py` 產桌面包（**不得用 --allow-unaligned**）
        ⑦部署 5010（★現在被 `serve_sandbox_layout.py` PID 20004 佔著，要先處置）
          ＋ 重跑 `_q6_walkthrough_5010.py`（截圖寫 repo 外 `D:\smartpn-secrets\q6_5010_shots`）
Q6_ITEM=6 I-G 全畫面截圖（十一種狀態 ＋ 三語：列表頁+編輯頁）
Q6_STATUS=DONE                 # ★四支全 exit 0：test_ig_states 35綠/0紅（18張）・_ig_states_redproof 19綠/0紅
                               #   ・test_ig_three_roles 48綠/0紅（21張）・_ig_redproof 16綠/0紅
EVIDENCE_SHA=<Q6>              # ★別信這行，接手時當場 ls-remote 對（R25）
Q6_LEAKGATE=★本輪踩到並照規矩過的一關（**不是弱化閘門**）：第一次 commit 後
            `data_leak_gate.py` 實得 **exit 1**，L5「二進位掃不動又沒具名」76 個新 blob。
            那是 fail-closed 的**正確行為**（不能舉證「不含真實資料」≠「不含真實資料」）。
            判準＝BINARY_ATTESTATION §一「**分不出來就不要簽**」：
            ①本輪自己拍的 39 張（隔離庫、夾具全 IGS-*／IG-* 合成、未接真形狀複本）
              → **具名寫進 `BINARY_ATTESTATION.md`**（59 insertions／0 deletions）
            ②既有截圖的 **38 張未具名更新**（接手時工作樹裡就有、非本輪產生，
              其中 `321/322_legacy_*` 該檔早已標明「跑在 129 真形狀複本、**不可具名**」）
              → **整批移出本次 push**（33 張 checkout HEAD 還原＋5 張新增檔移出暫存）
            ③已具名路徑的 15 張內容更新 → 屬同一來源，留在 push 範圍
            ★做法是**改寫尚未 push 的 commit**，不是補一顆刪除的 commit（後者歷史裡還在）。
            ★★**下一棒注意**：那 5 張未具名新增檔（`351_f073`／`351_f104`／`352_f073`／
              `352_f104`／`353_f073`）現在是**未追蹤檔留在工作樹**，`git add -A` 會把它們
              **加回來**（本輪就被加回來一次、gate 再擋一次）。要嘛具名、要嘛刪掉，
              **不要無意識地 add -A 就 commit**。
            最終 `data_leak_gate.py` **5/5 ALL GREEN exit 0** 才 push。
NEXT_ITEM=—（隊列 2〜7 已 QUEUE_DONE；下一棒請等新令。原文留存：中樞已解鎖：
           包內 README 須寫明「截圖未經中樞審查」並附截圖清單。授權入帳＝PENDING_RULINGS PR-114）
Q6_DONE=十一種狀態逐張拍，**每張先斷言那個狀態真的成立、斷言過了才截圖**（截圖證明不了東西，
        它是給中樞審的證物，斷言是證明證物沒拍錯對象）。★TASK_BOARD:135 的「十一種」數法
        漏掉 §五表裡的「無分派」→ **本批拍 12 種**，寧可多一張不要少一種沒人看過。
        兩批共 39 張：`screenshots/IG_20260806_states/` 18 張（12 狀態＋三語 6）
        ＋ `screenshots/IG_20260806_three_roles/` 21 張（接上一輪未提交的半成品，非重做）。
Q6_REDPROOF=_ig_states_redproof.py 19綠/0紅 exit0，六條全實跑（抽掉→指名斷言真轉紅→還原 sha256 逐位元同）：
            ①showSkeleton 骨架列→S-01a ②applyReadonly→S-09/S-10b ③setOffline→S-12
            ④markBadFromError→S-05-2a ⑤存檔鈕 disabled＋儲存中→S-06 ⑥t() 不看語言→L-DIFF/E-DIFF/E-DIFF2
            ★紅向會改產品碼並重跑測試 → **跑完留在目錄裡的是壞狀態的截圖**。
              ∴ 兩批截圖都在紅向結束後**以乾淨態重出**；`REDPROOF-` 殘留掃描四檔全 0。
            ★另刪一張殘骸 `02_狀態02_無Model.png`（第一版拍錯對象的編輯頁，改名後舊檔留著）
              → 目錄複驗 18 張。
Q6_FIXED=★三個**被實得推翻的既有猜測**，已入地基 F-146〜F-149（全是「我猜錯」不是「產品壞」）：
         ①F-146 必填檢查在**送審**關卡，存檔關卡**不驗必填**（設計：可先存半張表）。
           第一版拿存檔驗必填，實得「已儲存 3 道」＝系統行為正確。§五那一列由兩條路共同承擔：
           送審擋必填（HTTP 400 指名「針車段／主流／第 1 道 的『正常時間』」3 格全指名）／
           存檔擋格式（input.bad=['nt bad']＋#badnote「第 1 道：正常時間 必須是數字（實得 abc）」）
         ②F-148 分區骨架**依段別固定給**：未掛 ART 的 Model 逐段實得 cutting 8／stitching 1／
           assembly 2／stf 4 個空分區，**沒有任何一段回空 zones** → renderGrid 的「無 Model」
           分支正常資料下走不到；§五那一列尾巴「manager 才見的『新增 Model』」指明它是**列表頁**的。
           「分區 0 列」要以**後端 rows 長度**判定，不可用「畫面有沒有填了值的格」
           （空白新增列本來就有預設值，第一版因此把 8 個空分區全算成非空）
         ③F-149 playwright **sync API 的 route handler 跑在主執行緒**，裡面 sleep 會把待測時點
           整個弄不見：驗「存檔中」實得 disabled=False／文字'儲存'，**長得像「沒實作」，
           其實是量測方法把要量的東西毀了**。正解＝頁面內把該發 fetch 換成永不 resolve 的 Promise
Q6_PENDING=★F-147 §五「存檔成功 3 秒自動消失」**未實作**（msg() 無 setTimeout，實得 3.5 秒後仍在）。
           **如實記錄未修**，理由是機械的：`grep -rln '#msg' tests/*.py` 實得 **14 支**既有測試
           共用這個讀取點，加自動清除會一次改掉它們全部的時序前提 —— 一組三步的形狀，
           拆開做會安靜地對不起來（同 Q4_GAP）。**不在截圖批裡夾帶行為變更** → 待中樞裁。
Q5_DONE=I-B1 三語層。新增 atlas_i18n.js（zh/en/vi 94 條字串 ＋ 18 個分區名）＋ 顯式路由 /atlas_i18n.js
        （app.py，含 fail-safe 空殼、列 _OPEN_PATHS）。ie_model_edit.html 全面改由語言表取字。
        ①工序名：vi 模式編輯 process_name_vi **自己那一欄**（後端 IE_ROW_TXT_SRC 早就收），
          不是把中文欄翻譯後存回去 → 結構上不可能「越南籍員工存一次檔就蓋掉中文工序名」
        ②post 工序名走 PR-125 已接出的 label_vi；機種名走 machine_type.name_vi
          （datalist label ＋ 格下唯讀副名），**存值永遠 name_zh 一位元不變**
        ③降級：無該語言值 → 顯示 zh ＋ 淡色 (zh)，不空白；缺 key 一律 fail-loud 回 ⟪key⟫
        ④data-zone* 維持原始中文鍵（選擇器/payload/後端比對靠它），只有顯示文字換語言
        ⑤切語言＝重繪 → **先取樣後回填**，還沒存的輸入不會被沖掉（V-9 實測 '33' 還在）
Q5B_DONE=IeInputError 帶 key+args，**中文原句一字不改**（既有斷言零影響）；代碼化 13 條。
         後端把欄位鍵 fk 一起帶出 → 前端換成 col.<fk>，**錯誤訊息裡的欄名與表頭同一份語言表**。
Q5_FIXED=★被 I-B1 斷言逼出來的**既有缺陷**（非翻譯造成）：
         ①「必填未填指名哪一格」的紅框在整批存檔這條路上**從來沒生效過** —— 兩個原因疊加：
           (a) markBadFromError 只解析「…／分區／第 N 道」，而整批驗證錯誤只回「第 N 道：」
           (b) saveAll 是「標紅框 → await load()」，**重繪當場把紅框沖掉**
           → 定位改吃後端早就回的 zone/seq/error_args.fk，句子解析降退路；順序改「先重載再標」
           實得：修前 input.bad=[] → 修後 ['nt bad']
         ②Escape 在紅框在場時**清空該格而不是還原**（className 全等比對撞上 "nt bad"）→ 改認第一個 token
Q5_REDPROOF=_ib1_redproof.py 16 綠/0 紅 exit 0，四次實體抽掉全部真轉紅、還原後 sha256 逐位元相同：
            ①移走整個 atlas_i18n.js→V-0a/V-0c/V-1z ②a t() 永遠取 zh→V-1v/V-1x/V-2
            ②b dyn() 永遠降級→V-3a/V-6a/V-7a ③拿掉 localStorage.setItem→V-8a/V-8b
            ④err_payload 不帶 key→V-10c/V-10d
            ★②拆兩條的理由：第一版把 V-3a 列進 t() 的預期紅，實跑**沒紅** —— 分區名走 zone()→dyn()，
              與 t() 是兩條路。**是預期寫錯不是實作錯**，形狀同 R25「按點名掃 ≠ 按類別掃」。
Q4B_DONE=①post_fields 讀 model_post_ops()+op_id+post_source ②key：前6組沿用legacy_key、新組op<id>
         ③saveAll 送 post_values → 寫 model_ie_post_value（同一交易）
         畫面七組·第7組 op7『强式片皮』填得進存得回·欄數32·分區436.0兩邊一致
         紅向①舊六欄寫999→畫面仍20小計仍436 ②停用第7組→畫面掉6組→還原回7組
RULINGS_LANDED2=PR-124 轉正式（必填以實作實際有的欄為準）／PR-125 結案 → 地基 F-139
Q4_DONE=§七-1 主計算區不橫捲(最右欄940px≤容器1568px,整表1892px)
        §七-2 捲到底後 序號x=0 部件名稱x=40 仍整格可見(材料類別右緣−477已捲出,前提自證)
        §七-3 post 收合徽章「工序名+標時」有值才顯示,點開三欄理論唯讀
        §七-4 分區小計 296/9.866667 = 後端 zone_ie_sec/zone_theory
        §七-7 20個灰底欄 tabindex=-1+disabled；Escape還原進頁值；Enter真的存進去
        欄寬 序號40 數值欄全部72 名稱欄173彈性
Q4_FIXED=①recalc()沒算生産目標 ②固定表頭壓住資料列(th intercepts pointer events)
         →改成表頭固定在各自分區容器內 ③徽章欄寬度規則只寫td沒寫th,欄寬兩條規則搶
Q4_GAP=PR-125 post_fields 仍是靜態六組(post_fields_of)，D-4 動態七組只在資料層成立。
       要改是「後端清單＋前端key＋存檔口」一組三步，拆開做會安靜地對不起來 → 待中樞裁
RULINGS_LANDED=PR-121(571.1定版) PR-122(payload帶production_target,F-073正式失效)
               PR-123(必填只五欄) → 地基 F-138；JIM_QUESTIONS 三題由中樞代答結案
Q3_DONE=A-1唯讀0可改格(editor同頁85格自證) A-2兩步鏈真點(36→72→生産目標50/理論2.4)
        A-3鎖定版直打API HTTP409(先前200) A-4必填指名到格HTTP400 A-5全形/負數/文字全擋
        A-6併發409(內容雜湊,非updated_at秒精度) A-7斷線整筆rollback逐格60格bit不漂
        A-8接線守衛(POST /ie_rows 1次·PUT 0次·每道帶base_row_version)
Q3_FIXED=①recalc()沒在算生産目標(F-104復活後前端沒跟上) ②_coerce_mp 全形靜默通過
         ③ie_row 回應 ie_row_derive 沒帶分區→衍生欄全None ④取數API不回updated_at/row_version
         ⑤畫面一道一交易→改整批 ⑥送審零必填檢查 ⑦名稱欄若寫死process_name整個裁斷段送不出審
Q3_TESTS_FLIPPED=test_f047_editor_manual_input TGT-*九條(守已作廢的F-073,且綠是因為缺陷)
                 →翻面守F-104；79/0 → 88/0。理由與待裁見 PR-122
BLOCKED_BY=—
T1_ACTS=幕一✅18分區逐道照劇本建滿(驗收14+凍結4) 幕二✅守恆三式差0.00e+00、逐道19/19、STF除數18.947368
        幕三🔶test_c007c_role_journeys 55/0 大部分涵蓋 幕四🔶待補裁斷機兩步鏈真點聯動(同材共裁那條隨F-131作廢)
        幕五🔶test_r11_lock_flow 33/0 大部分涵蓋 幕六⬜無既有測試(編制表線全停)
        幕七🔶已做5條(空值/除0/cp950/未知分區/第7組)，待補7-2〜7-5
T1_NUMBERS=裁斷571.1/21.036666667 針車99.16/5.305333333 成型49.5/3.65 STF110.0/8.805555556
           CSA_MP=29.992 C2B_MP=38.797555556 PPH=3.0930 四段Σ標時=829.76(不列驗收，F-130裁定3)
           ★裁斷採571.1不是口述的563.2：劇本:45「380(post七組)」是**六組**加總(漏涂边20)，
             根因與F-124「差7.9」同一件事 → PR-121／F-137，待中樞複核
QUEUE_ORDER=D-1✅→D-2✅→D-5+D-6✅→F-124+F-125✅→D-3✅→D-4✅→T-1 一組數據建滿實測(七幕)→I-B1 越文(zh/en/vi)→I-G 截圖→I-H 出包
M_ALLOCATED=M035               # ★R19 跨全 remote 分支盤點：最大 M034（mp-on-model-fill 與 bianzhi-line 的 M034 已確認是同一支、非撞號），M035 全庫 0 命中
D3_EVIDENCE=test_d3_gongcai_zone.py 12綠/0紅 exit0；紅向 7綠/5紅→還原12/0（sha256 逐位元同）；
            ★真點：test_f047_correctness_gate c-3b 實得「同材共裁:14」欄、整頁 9 張 table.zt（本尊 ie_model_edit.html 資料驅動，未改該檔一行）
D4_EVIDENCE=test_d4_post_dynamic.py 15綠/0紅 exit0（隔離臨時庫，不碰真庫/5000/5010）；
            五條紅向全實跑：①寫死→47.55 掉到 43.80（=−3.75 逐位元吻合）②第7組存入讀回相同
            ③故意+0.001→逐格bit比對判紅1格、還原回0格 ④遷移後實得['烘鞋垫','轉印鞋垫'] ⑤兩分區清單不相交；
            前提斷言 P-2 真的建出7組；P-0 M號唯一 31支/相異31
ZERO_REGRESS_Q6=本批動完全部重跑，全綠 exit 0：foundation_lock_audit（★少的條目 0，
                F-146〜F-149 已收）・ib1_multilang 40/0・r11_lock_flow 33/0・iui_layout 26/0・
                t1_seven_asserts **50/0**（帳上舊記 46，差 4 是隊列 5/5b 新增斷言，非縮減）・
                f047_editor_manual_input 88/0・f047_correctness_gate 44/0・m032_post_actual 19/0
ZERO_REGRESS=f047_post_ops 25/0・m032 19/0・correctness_gate 44/0・editor_manual_input 79/0・
             c007c_system_flow 25/0・foundation_lock_audit 少的條目0・d1_failloud 7/0（全部 exit 0；
             ★d3_gongcai 已隨 F-131 移除，不要再找它）
Q2_REDPROOF=①database.py 把 同材共裁 加回 CUTTING_ZONE_TYPE → T1-3 當場轉紅（31/1 exit1），
            git checkout 還原後 sha256 逐位元相同（120252BD…11B8D）②測試檔 EOLR_STF 190→120
            → T2-5 轉紅（30/2）；★教訓：未 commit 的改寫**不可用 git checkout -- 還原**，
            它會把檔案倒回 HEAD 的舊版（本輪踩過一次，已重寫回來）
BLOCKED_ITEMS=—                # ★中樞 2026-08-05 解鎖：I-G 完成後【不停下等中樞審】直接執行 I-H；
                               #   包內 README 須寫明「截圖未經中樞審查」並附截圖清單。授權入帳＝PENDING_RULINGS PR-114
OTHER_LINE=D:\smartpn-wt-bianzhi（編制表線 **維持全停，本線不接任何編制表工作**）
DONE_THIS_ROUND=I-A(00a6157) / 盲區稽核(6b7625e,05372f3) / 收檔F-097(cc0dcfc) / 地基F-098~F-106(1c76c03,6bcdc3d) / S1修gate(d2f14c9) / S1-post方案(6cc568e) / 編制表ASIS(21dbd01,交回編制表線) / F-104-b(8f6039e) / IE_SYS_ASIS(2d449ce,5d67bd0,798cc4c) / D-1(c9e4880) / F-107(e9ad14c) / D-2(69a7ab3)
QUEUE_AUTHORITY=隊列 I ＋ Jim 2026-08-05 兩道追加令（盲區稽核 → S1 機台二層選單）
PORTS_ALLOWED=5010,5797,5798      # ★本 session 不得碰 5020
PACKDRILL_EXPECT=87            # ★QA7 的數字，I-14 必須**重跑**，不得沿用
BF_EXPECT=47                   # ★同上
BRANCH=mp-on-model-fill
RESUME_SHA=e2347ae             # 本輪接手點（當場 rev-parse HEAD vs ls-remote 逐字元一致，已複驗）
EXIT_SHA=<Q2>                  # 本輪出口；★別信這行，接手時當場跑 ls-remote 對（R25）
WORKTREE=D:\smartpn-mp-model-wt
TEMP_WORKTREE=D:\smartpn-mp-bisect-wt   # ★仍在。本輪【未刪】：它有 2 個未提交的截圖改動
                               #   （非本輪產生），remove 要 --force 會丟掉它們。
                               #   HEAD ca14483 已含在 mp-on-model-fill 與 bianzhi-line → 不會遺失 commit。
                               #   要刪請先確認那兩個截圖不要了。本輪另建的 verify_e4ec756 臨時樹【已清】。
OTHER_LINE=D:\smartpn-wt-bianzhi（bianzhi-line，另一個 session 在跑）— 不殺不等不碰
UPDATED=2026-08-06
GATE=G-6                       # 129 這條線；Q7/Q8 是編制表的 G-2/G-3
```

## I-1 實得（2026-08-05，**全部命令輸出為憑**）

**做完的**：13 頁 48 處 `prompt`/`confirm` 全換頁面內元件（＋同一條動線上的 29 處 `alert`），
`ie_list.html` 的相對路徑一併改絕對路徑。殘留計數 `git grep -cP` ＝ **0**（只剩註解裡的字樣）。

| 測試 | 實得 | 備註 |
|---|---|---|
| `test_s2_inpage_dialog.py` | **16 綠 / 0 紅** | 既有 |
| `test_s2_dialog_async_guard.py` | **4 綠 / 0 紅**（＋紅向自測 3/0）| ★新增：靜態抓「漏改 async」與「漏 await 裸呼叫」 |
| `test_s2_all_pages_dialog.py` | **149 綠 / 0 紅** | ★新增：14 頁真路由逐頁驗，紅向 **6 綠/77 紅**、還原 sha256 逐位元相同 |
| `_i1_redproof_d129_06.py` | **6 綠 / 0 紅** | ★新增：D-129-06 的紅向實證 |

**★本輪抓到並修掉的真缺陷 D-129-06**（詳見 `PENDING_RULINGS.md` PR-104）：
`0aaeb25`（標題正是「修：建好 Model、掛上 ART，IE 本體卻導入 0 道」）
**用 `AND p.header_id <> ?` 把 `transfer_art` 那條路整條打死**，
真形狀複本上 `model_ie_process` 實得 **0 列**（來源 578 列）而 API 照樣回 `ok:true`。
二分定位逐顆實跑：`b02515d` 14/0 綠 → `0aaeb25` 11/3 紅。

**★修回綠的既有測試**（`25731c1` 換 `ie_list.html` 時**沒有動任何一支測試**造成）：

| 測試 | 本輪修前 | 修後 |
|---|---|---|
| `test_c2c_new_model_first_art.py` | **崩潰**（Timeout） | **22 綠 / 0 紅** |
| `test_c2c_legacy_data_visible.py` | 11 綠 / 3 紅 | **15 綠 / 0 紅** |
| `test_edit_entry_model_only.py` | **崩潰** | **9 綠 / 0 紅** |
| `test_ie_actual_operators_chain.py` | **崩潰**（TypeError，★`ca14483` 也崩＝既有）| **25 綠 / 0 紅** |
| `test_r11_lock_flow.py` | 5 紅 | **33 綠 / 0 紅** |
| `_qc5_model_setup_timing.py` | 8 綠 / 2 紅 | **15 綠 / 0 紅** |

**零回歸（同批一起跑，全綠）**：`m032` 19/0、`f047_correctness_gate` 44/0、
`f047_editor_manual_input` 79/0、`f047_post_ops_in_zone` 25/0、`c007c_role_journeys` 55/0、
`c007c_system_flow` 25/0、`no_update_button` 7/0、`f051_production_target` 27/0、
`model_setup_guide` 20/0、`foundation_lock_audit` 綠、`f077_shoe_name` 15/0、
`watchdog_autorevive` 13/0。

**★仍紅、且機械判定為【既有】（`ca14483` 同名同筆數）—— 未算進任何「全綠」宣稱**：
`test_ie_input_mother_flow.py` **33 綠 / 4 紅**、`test_c007c_newbie_3min.py` **20 綠 / 2 紅**。
其中 `f-3` 已被編制表線 `PR-004` 判為假綠且中樞明示「先不要改」；
`紅向①-b`（EOLR 軸獨立）與 F-059 鏡射**互相矛盾**，需中樞裁。見 `PENDING_RULINGS.md` PR-109。

## ★★★隊列 I（中樞 2026-08-05「IE 線完整隊列」）—— **現行權威隊列，跑到 `QUEUE_DONE` 才停**

> **本 session 只用 5010 / 5797 / 5798，不得碰 5020。**
> **★I-13 截圖沒過中樞逐張審查，不得執行 I-15。**
> 任一紅自己修到綠再往下。每項 commit + push + `ls-remote` 複驗。

| # | 項目 | 狀態 | 實得／對應 |
|---|---|---|---|
| **I-1** | 21 處 `prompt` 全換頁面內元件（＋38 `confirm`／80 `alert` 評估）| ✅ **綠　14/14 頁** | 殘留 `git grep -cP` ＝ **0**。三支守衛 **16/0 ＋ 4/0 ＋ 149/0**，紅向各自實跑。★**alert 評估（實得，`git grep -cP` 重算）**：全庫剩 **65 處**＝`docs/preview/` 示範頁 **17** ＋ 產品頁 **48**（`ie_cell_detail` 26／`ie_interface` 11／`ds04` 5／`ds03` 2／`ie_detail` 2／`allocation` 1／`bianche` 1）。本輪**已換 29 處** —— 判準是「**與已換的 prompt/confirm 在同一條動線上**」：那些 alert 不換，使用者勾掉對話框後**結果訊息會靜默消失**，等於沒修完。**剩下的 48 處未換**（多為載入期/唯讀路徑），列 backlog。★另修掉真缺陷 **D-129-06** 並把 6 支被 `25731c1` 打斷的既有測試修回綠 |
| **I-2** | F-081 列表頁母本結構（不折疊）| ⬜ | 紅向：加回折疊必紅 |
| **I-3** | F-082 分派標示掛 **model 層** | ⬜ | 紅向：掛回鞋型必紅 |
| **I-4** | F-083 三欄顯示一位小數 | ⬜ | 紅向：底層先取整必紅 |
| **I-5** | F-077 鞋名拆解**接顯示層** | 🔄 **後端完成** | `test_f077_shoe_name.py` **15 綠/0 紅**（真形狀）。**待做：接 `ie_list.html` 顯示層 ＋ h47/h140「待確認」徽章** |
| **I-6** | 移除 IE 表「產能導出」鈕，移編製表頁籤 | ⬜ | 先實查導出欄位與格式，附前 20 列 |
| **I-7** | `UI_CONTROL_INVENTORY.md` 逐顆真點 | ⬜ | 產出是清單不是綠燈數 |
| **I-8** | 同型全掃：IE 表側的編製表概念 | ⬜ | 判準：值每月變或來自排程表/勾選表 → 不屬 IE 表 |
| **I-9** | ★多語 中/越/英 逐頁驗 ＋ 三語截圖 | ⬜ | **新 Model 版頁面從未驗過** |
| **I-10** | ★空狀態與錯誤狀態 | ⬜ | 訊息要人看得懂，不得是堆疊訊息 |
| **I-11** | R12-D1/D2/D3/D4 | ✅ **綠**（D4 部分回報）| `test_r12_data_layer.py` **64 綠/0 紅** ＋ 紅向 **14/0**（commit `e35edbb`）。D1 補 18 條 FK／D2 回退演練／D3 還原演練皆完成；**D4 單列原子性成立、整表原子性是缺口已回報（D-R12-03）** |
| **I-12** | ★真形狀資料重跑五套 | ⬜ | 產出是問題清單不是綠燈數 |
| **I-13** | ★全畫面截圖交中樞逐張審 | ⬜ | ★**與 D-01 的衝突處置**：拍**去識別化的真形狀複本**（結構照真、鞋名/ART 換代號，映射存 repo 外），比照 D-55 附裁前例 |
| **I-14** | 重跑 pack drill ＋ bf | ⬜ | **不得沿用**先前的 87/87、47/47（本輪已動 `app.py`／`database.py`／`migrate.py`／`ie_list.html` ＋ 新增 `atlas_dialog.js`）|
| **I-15** | merge release → 產包 → 5010 → 通知中樞 | ⏸ **鎖住** | ★**I-13 沒過中樞審查前不得執行**。★**release 至今一次都沒推** |
| — | `QUEUE_DONE` | ⬜ | 上面全部結案才標 |

---

## 隊列 Q-C（中樞 2026-08-05 合成指令）—— **已被上面的隊列 I 接續，內容對應如下**

> **IE 出包前必須全數完成。任一紅自己修到綠再往下，不停等、不產包、不通知 Jim。**
> **`QUEUE_DONE` 才停。** 每項 commit + push + `ls-remote` 複驗。**編制表全 backlog。**

| # | 項目 | 狀態 | 完成 commit | 實得／備註 |
|---|---|---|---|---|
| **S0** | 地基 append **F-077~F-083** | ✅ **綠** | `<S1>` | F 條數 **73 → 80**（最大 F-083）；append-only 機械複驗 **175 insertions / 0 deletions** |
| **S1** | **F-077** 鞋名拆解（`ie_version` 既有表，不重造）| ✅ **綠** | `<S1>` | `test_f077_shoe_name.py` **15 綠 / 0 紅**（真形狀副本）。★可逆：`ob_header` 指紋前後逐位元相同；★拆不乾淨 2 筆（h47／h140）**保留原文 + `needs_review=1` + 理由**；★EOLR 只認欄位（21 筆矛盾未被動）|
| **S2** | ★共用**頁面內對話框元件** + **21 處 `prompt()` 全換**（不分批）| 🔄 **進行中（1/14 頁）** | `<S2a>` | **元件 `atlas_dialog.js` ＋ 顯式路由 ＋ `_OPEN_PATHS` 完成**；`ie_list.html` **4 prompt + 4 confirm 全換完**（含 129 阻斷的「新增鞋型」）。`test_s2_inpage_dialog.py` **16 綠 / 0 紅**。**待換：其餘 13 頁**（見下表）|
| **S3** | **F-081** 列表頁母本結構（不做折疊）| ⬜ | — | 欄序 `我的｜鞋名｜model｜ART｜eolr｜cutting｜stitching｜Assembly`；鞋名跨列合併；每 model 兩列（60/120）；**無折疊/無▸**；只能左鍵雙擊 model 進編輯。紅向：加回折疊必紅 |
| **S4** | **F-082** 分派標示改掛 **Model 層** | ⬜ | — | 紅向：掛回鞋型層必紅 |
| **S5** | **F-083** 三欄顯示**一位小數**，底層精度不變 | ⬜ | — | 紅向：底層先取整必紅 |
| **S6** | 移除 IE 表的**產能導出**鈕（移到編製表頁籤，**不刪功能**）| ⬜ | — | 先實查它導出什麼欄位／格式，附**前 20 列**。紅向：加回 IE 表必紅 |
| **S7** | **F-078/079/080** 第一個 ART ＝ Model 最終值 | ⬜ | — | 5 點驗收（10 ART → 3 Model → 4/3/3；逐格對；bit 比對；搬走第一個 ART 後 IE 不變；兩條紅向）。★先實查 `materialize_model_ie_from_art` 現況，**它已是 Model 層判空，不重造** |
| **S8** | 全站控件枚舉 → `UI_CONTROL_INVENTORY.md` | ⬜ | — | 逐顆真點。**「點了沒反應」＝ 缺陷**；同一功能入口數 >1 ＝ 缺陷（F-015）。★同型全掃：IE 表側還有沒有其他編製表概念的東西 |
| **S9** | ★**真形狀資料重跑**五套 | ⬜ | — | 三角色動線／CRUD 六件／系統流向／新手三分鐘／5010 動線。**產出是問題清單，不是綠燈數**。往後一律同時跑「乾淨資料」與「129 真形狀複本」兩套 |
| **S10** | ★**全畫面截圖集**交中樞逐張審（抽查不算）| ⬜ | — | 存 `00_HANDOFF/screenshots/<批號>/`。★**與 D-01 衝突的處置**：截圖拍**去識別化的真形狀複本**（結構照真、鞋名/ART 換代號，映射存 repo 外），比照 D-55 附裁前例 |
| **Q6** | 出包三步（merge release → 產包 → 5010 重部署）| ⏸ **暫停** | — | **S1–S10 全綠 + 截圖過中樞才恢復**。★**release 至今一次都沒推** |
| — | `QUEUE_DONE` | ⬜ | — | 上面全部結案才標 |

### S2 待換清單（`prompt` / `confirm` 逐頁實得；跑 `git grep -cE "(?<![.\w])(prompt|confirm)\s*\(" -- "*.html"` 重算）

| 頁面 | prompt | confirm | 備註 |
|---|---|---|---|
| `ie_list.html` | ✅ **0**（剩 1 處是註解裡的字）| ✅ **0** | **已完成** |
| `ds04.html` | 4 | 4 | |
| `ie_cell_detail.html` | 2 | 9 | ★confirm 最多的一頁 |
| `ie_interface.html` | 2 | 5 | |
| `models.html` | 2 | 3 | |
| `backup_admin.html` | 1 | 1 | |
| `bianche.html` | 1 | 0 | 編制表側，**只換對話框、不動邏輯** |
| `equipment_types_admin.html` | 1 | 1 | |
| `review_queue.html` | 1 | 1 | **駁回原因**輸入在這 |
| `admin_users.html` | 0 | 2 | |
| `allocation.html` | 0 | 4 | 編制表側，同上 |
| `ds03_ob_interface.html` | 0 | 1 | |
| `ie_detail.html` | 0 | 1 | |
| `recalc_cutting_admin.html` | 0 | 2 | |

★**做法**：每頁加 `<script src="atlas_dialog.js?v=f077-1"></script>`（放在該頁 inline script 之前），
呼叫端改 `await AtlasDialog.prompt/confirm`，**外層函式要改 `async`**
（漏改會變成未處理的 promise rejection —— **不觸發 `pageerror`，測試看不到**，本輪踩過）。

★**Q-B 的 Q3（66 處弱斷言）依中樞 2026-08-05 裁定：不擋出包，列 backlog。**
理由（中樞原文）：它們是「斷言寫得不夠嚴」不是「功能壞了」，
且已知的兩個點名例已修、作廢公式在 IE 表側已 0 處。

---

## 隊列總表 Q-B（Jim 2026-08-04 令；**已被 Q-C 接續**）

| # | 項目 | 狀態 | 完成 commit | 實得 |
|---|---|---|---|---|
| **Q1** | R12-D2/D3/D4 ＋ D1 補 FK | ✅ **綠** | `e35edbb` | `test_r12_data_layer.py` **64 綠 / 0 紅**；紅向 `_qc11_redproof_r12.py` **14 綠 / 0 紅**；`_qc10` 2綠/4紅 → **4綠/2紅**（剩 2 紅的理由見 `R12_D1_CONSTRAINTS.md`，**未動斷言**）|
| **Q2** | 補測試五項 R4/R5/R8/R9/R10 | ✅ **綠** | `6abd9b4` | `test_q2_five.py` **35 綠 / 0 紅**；紅向 `_qc12_redproof_q2.py` **7 綠 / 0 紅**。★R4 抓到並修掉「EOLR 兩版源頭欄完全不連動」（D-R4-01）；R5／R10 的編制表側缺口**登錄未修**（Jim 令編制表 backlog）|
| **Q3** | 全庫弱斷言掃描補強（含掃是否還有頁面在用已作廢的 `3600/st`）| 🔶 **部分完成**（據實記）| `<Q3>` | 掃描器 `_qc13_weak_assert_scan.py`（含 `--selftest` 紅向）＋ 兩個點名例已修 ＋ 作廢公式全庫掃：**IE 表側 0 處**、勾選表 2 處登錄不改。★**逐條清 66 處弱斷言未完成**，明細與理由見 `Q3_WEAK_ASSERT.md` |
| **Q4** | ROUND2 d：`MODEL_SETUP_GUIDE.md`（★Model 編號**不做自動建議**，manager 全部自己命名）| ✅ **綠** | `<Q4>` | 手冊已產出；守衛 `test_model_setup_guide.py` **20 綠 / 0 紅**（逐句對照畫面文字 ＋ Fraction 側算算術 ＋ 兩條紅向）|
| **Q5** | 重跑 pack drill ＋ bf | ✅ **綠** | `<Q5>` | **本輪實得（跑在 `c569de0`，★沒有沿用 QA7）**：`test_deploy_129_pack_drill.py` **87 綠/0 紅 exit 0**（包內 `target=c569de0`、`gate_aligned=True`）；`test_129_scenario_bf.py` **47 綠/0 紅 exit 0**（截圖 11 張）。收尾複驗：本尊 5000 監聽＝0、鏡像場 python＝0 顆、Jim 既有排程前後皆 Ready |
| **Q6** | ROUND3 出包 | 🔶 **一半完成／一半排 `PENDING_RELEASE`** | `<Q6>` | **已做**：部署 **5010**（真形狀沙盒 env=test）＋ 使用者角度整條動線 `_q6_walkthrough_5010.py` **18 綠/0 紅**、截圖 11 張。**未做（②類，不自行執行）**：`merge → release`、推進 `approved_commit`、產桌面包 —— 理由見下 |
| **Q7** | 編制表 **G-2**：`FEATURE_MATRIX.md` | ✅ **綠** | `<Q78>` | 已產出。**零程式碼變更**（`git status -- *.py *.html *.js *.sql` 無輸出，機械複驗）。★頭號實得：**有鎖定版的 header ＝ 1／199**，而編制表只讀鎖定版 → 現況幾乎全空的根因在此 |
| **Q8** | 編制表 **G-3**：`BIANZHI_GAP.md` | ✅ **綠** | `<Q78>` | 已產出。★**比值定案**：口徑＝針車+成型+STF 時 **1.13 倍（＝Jim 給的數字，複核成立）**；帳上舊記 6.5 倍（189.00／29.24）**任何口徑都對不上、且原記錄沒標口徑 → 標「無法複核」，未刪未改**。★另抓到更大的一項：`zone_theory()` 不含 post → 裁斷段理論人數**少算 56.1%**（2.28 倍）|
| — | `QUEUE_DONE` | ⬜ **尚未** | — | **Q3 逐條清 66 處未完成**；**Q6 的 merge release／`approved_commit`／產包排 `PENDING_RELEASE`**。這兩項結案前不得標 `QUEUE_DONE` |

## ★Q6 為什麼只做得了一半（實查，不是推託）

```
中樞閘 approved_commit（origin/main:00_HANDOFF/RELEASE_GATE.json） = cea4a81（中樞 2026-07-28 核可）
origin/release tip（git ls-remote）                                 = cea4a81  ← 兩者已對齊
本分支 HEAD                                                          = 806a553  ← QA8/QA9 成果全在這
```

`build_129_pack.py` 的規則是「**`origin/release` tip 必須 == `approved_commit`，不等就拒絕建包**」。
現在是對齊的 → **現在建得出來的包目標是 `cea4a81`（舊版），一個字都不含本輪成果**。
要讓桌面包含本輪的 F-073／R11 鎖定／R12 外鍵／EOLR 連動，就得先把 release 推到 `806a553`
並改 `approved_commit` —— 那是**②類**（D-03：`approved_commit` 只能中樞核可後填；
D-31 零停等模式的「唯一絕對不變」明列 release／main 程式碼批一律排 `PENDING_RELEASE`，
**零停等不放寬這一條**）。

建包器有 `--allow-unaligned`，但它自己的說明寫著「**演練用：正式建包禁用**」。
拿它產一個看起來可發布、實際未核可的包放上 Jim 桌面，正是 **D-36** 要防的形狀 → **未使用**。

### `PENDING_RELEASE`（等中樞放行，本 session 一律未執行）

1. `git push origin 806a553:release`（release 推進）
2. `RELEASE_GATE.json` 的 `approved_commit` 填 `806a553`
3. `python build_129_pack.py` 產桌面包（**上兩步完成後才會過它自己的三 sha 對帳**）
4. **D-LEAK-01**：要不要改寫 `787fe43` 的歷史（force-push 亦屬②類）

★**Q7 的兩項已知先列進去**：`database.py` ~5650 的 `zone_theory()` 不含 post ops；
編制表取數與 IE 畫面的比值 —— **帳上原記 6.5 倍，Jim 2026-08-04 指令給定 1.13 倍**。
兩個數字不一致，**Q7 以實測為準並同時列出兩者**，不逕自覆寫任何一方。

★**門檻制度已上線（Jim 2026-08-04）**：見 `00_HANDOFF/GATES.md`。
**129 這條線在 G-6**（本隊列＝ G-6 的內容）；**全系統在 G-2 未開始**，
129 收尾完成後回 G-2，**不得直接跳 G-5**。
**每一輪開工第一句話必須是「現在在第幾道門、出口條件是什麼」。**

---

## 接手點

| 項 | 實得 |
|---|---|
| 分支 | `mp-on-model-fill` |
| 本地 HEAD ＝ origin | ★**不寫死 sha**（R25：手寫快照會腐爛——本列先前寫著 `ecd9a41`，而本輪接手實得已是 `e4ec756`，**帳面比實際落後兩顆**）。**判準改為不變式**：`git rev-parse HEAD` 與 `git ls-remote origin refs/heads/mp-on-model-fill` **逐字元相同**，每次接手當場跑 |
| 工作區 | `D:\smartpn-mp-model-wt`（worktree；主庫 `D:\smartpn-core-clean`）|
| 機器 | `NB-Jim` / `nb-jim\jim` / Win 10.0.26200 |

★**第零步每次換場都要重做，不可沿用本檔**：辨機 ＋ 獨佔檢查
（父進程鏈判自己的 PID → `refs/heads/<branch>` mtime → 工作樹檔案二次取樣）。

---

## 環境變數（每次開場必設，硬編預設在本機是錯的）

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```

129 劇本另加：

```cmd
set ATLAS_DRILL=1
set ATLAS_FIXTURE_DB=C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db
set ATLAS_OLD_TREE_REPO=C:\smartpn-atlas-core
```

★`test_129_scenario_bf.py` **不可與 pack drill 同時跑**（共用鏡像現場與 port 5797）。
★隔離複本一律各用各的乾淨複本，否則前一套的寫入污染後一套。

---

## Q-A 隊列（Jim 2026-08-03 16 小時排程）

| # | 項目 | 狀態 | commit | 實得 |
|---|---|---|---|---|
| 1 | c-2c：新建 Model 掛得上第一個 ART（含 F-064 bit 比對）| ✅ 綠 | `50222b2` | `test_c2c_new_model_first_art.py` **20 綠 / 0 紅**（截圖 301–309）|
| 2 | ★129 既有資料可見性（隔離複本，逐格對舊值）| ✅ 綠 | `50222b2` | `test_c2c_legacy_data_visible.py` **14 綠 / 0 紅**（截圖 321–323）|
| 3 | post 欄群補【實際人數】欄（M032）| ✅ 綠 | `1b5b0fa` | `test_m032_post_actual.py` **19 綠 / 0 紅**（截圖 341–343）|
| 4 | 生産目標改取值欄（F-051，讀排程表）| ✅ 綠 | `ecd9a41` | `test_f051_production_target.py` **26 綠 / 0 紅**（截圖 351–356）|
| 5 | 看門狗帶正確 ATLAS_PORT，殺掉服務能自動拉回 | ✅ 綠 | 見 `git log` | `test_watchdog_autorevive.py` **13 綠 / 0 紅**；W-3 殺掉服務後 **1.2 秒自己拉回**，全程零退路 |
| 6 | 129 模擬環境 a–h 全綠 → merge release → 產包 → 部署 5010 | ⏳ **下一項** | — | 1–5 已全綠；截圖未重出 |

---

## 第 5 項（看門狗）—— 已修，紅向兩道實跑

**問題（修前）**：安裝後接手的看門狗**沒有帶正確 `ATLAS_PORT`**，一律守 **5000**。

實得（命令輸出）：

- `flask_backend/start.bat`（129 現場那份）兩支都用**裸 `python`、不帶任何 env**：
  ```bat
  start "" /min cmd /c "python flask_backend\serve.py    >> flask_backend\flask_boot.log 2>&1"
  timeout /t 5 /nobreak >nul
  start "" /min cmd /c "python flask_backend\watchdog.py >> flask_backend\watchdog.log 2>&1"
  ```
- `flask_backend/watchdog.py:20` → `PORT = int(os.environ.get('ATLAS_PORT', '5000'))`
- `flask_backend/watchdog.py::start_flask()` 起 `serve.py` 時 **沒有傳 `env=`** →
  子進程靠**繼承**。∴ 看門狗自己拿到什麼 port，服務就被拉到什麼 port。
- 現場 `watchdog.log` 同一份檔裡兩種 port 交錯（＝兩顆看門狗）：
  ```
  [15:06:12] Watchdog started — monitoring port 5797 every 30s   ← 劇本用 sim_env 起的（對）
  [15:06:24] Watchdog started — monitoring port 5000 every 30s   ← ★start.bat 起的，守錯 port
  [15:10:26] Port 5000 down — restarting Flask ...（第 1 次）
  [15:10:31] Server started (pid=14044)
  [15:12:02] Watchdog started — monitoring port 5000 every 30s
  ```
- `watchdog_status.json` → `{"state":"watching","port":5000,"pid":1608}`

**後果兩個，都嚴重**：

1. 演練場的服務（`SIM_PORT`，如 5797）掛掉時，**安裝後接手的那顆看門狗不會救它**
   —— 它守的是 5000。∴ `test_129_scenario_bf.py` 的 e-2 走的一直是**退路**
   （直接起 serve.py ＋ 明確 env），從來沒證明過「看門狗自動拉回」。
2. 它反而會在 **5000（Jim 本尊 port）** 上生出一個指向演練場的 `serve.py`。
   ★**現在機器上就有這個殘骸**（2026-08-03 15:12 產生，尚未清）：
   ```
   PID=1488 serve.py    D:\atlas_psim129\smartpn-atlas-core\flask_backend\serve.py   (listening 0.0.0.0:5000)
   PID=1608 watchdog.py D:\atlas_psim129\smartpn-atlas-core\flask_backend\watchdog.py
   父 PID 18760（start.bat 的 cmd）已離場
   ```
   ★要清必須**先殺 watchdog(1608) 再殺 serve(1488)**，否則看門狗會立刻把它拉回來。
   ★碰 5000 是碰 Jim 的正式 port → **等 Jim 一句話再動，不自行處置**。

**已修（本批）**：

- `flask_backend/start.bat`：`if not defined ATLAS_PORT set "ATLAS_PORT=5000"`
  （129 正式值就是 5000；演練場先設 `ATLAS_PORT` 就用演練場的），
  兩條啟動行都改成 `set ATLAS_PORT=%ATLAS_PORT%& python ...` 明確傳下去。
  ★全檔改為純 ASCII（R7 cp950：`.bat` 的位元由 cmd 以 OEM 碼頁解析，中文會在**解析期**糊掉）。
  ★註解裡刻意不把「直譯器＋腳本名」寫在一起 —— `deploy_129\_deploy_129.py::detect_interpreter`
  會 regex 掃這個檔找啟動行，寫了會讓它抓到註解而不是真命令（W-6c 有斷言守著）。
- `flask_backend/watchdog.py::start_flask()`：起 `serve.py` 時**明確傳 `env`**
  （`env['ATLAS_PORT'] = str(PORT)`，PORT 就是本看門狗守的那個），
  讓「守的 port」與「起的 port」在同一個變數上，**結構上不可能分岔**。
- `acquire_or_exit()` 的日誌不再寫死 `port 5000`，改印 `PORT`
  （寫死會讓 watchdog.log 在演練場說謊）。

**紅向兩道實跑**：

1. 抽掉 `start.bat` 的 `ATLAS_PORT` 傳遞 → **W-6a 轉紅**。
2. 讓 `watchdog.py` 把服務起在 `PORT+1`（守 A 起 B）→ **W-3／W-4／W-5 三條轉紅**，
   狀態檔實得 `giving_up`「連續 5 次重啟後 port 50497 仍無回應」
   —— 正是註解裡預言的失效形狀。還原後 13 綠。

**驗收（`flask_backend/tests/test_watchdog_autorevive.py`，13 綠 / 0 紅）**：

```
W-0  本場 port 不是 5000（不碰現場正式 port）
W-1c ★看門狗守的是本場 port 不是 5000   狀態檔 port=50454／本場 port=50454
W-2b ★服務真的被殺掉了（否則 W-3 是假綠）  殺後 port_alive=False
W-3  ★★殺掉服務後【看門狗自己把它拉回來】  等 1.2s 後 health=200（零人工、零退路）
W-4  ★救回來的服務聽在同一個 port          殺前 PID=[19672]／救回後 PID=[8828]
W-4b ★本場沒有在 5000 上生出任何東西
W-5  狀態檔回到 watching 且 port 仍是本場 port
W-6c ★安裝鏈的 detect_interpreter 仍抓得到啟動行（改檔沒弄壞它）
```

★本檔**完全不走退路**：不 `Popen(serve.py)`、不跑 `start.bat`，只等看門狗。
★`test_129_scenario_bf.py` 的 e-2 仍保留退路分支 —— 那條要標成**退路**，
  下一棒接 129 a–h 時應改成先驗看門狗路徑（本檔已證明它會通）。

---

## 零回歸現況（每次改完重跑這幾套）

```cmd
python flask_backend\tests\test_c2c_new_model_first_art.py     :: 20 綠 / 0 紅
python flask_backend\tests\test_c2c_legacy_data_visible.py     :: 14 綠 / 0 紅
python flask_backend\tests\test_m032_post_actual.py            :: 19 綠 / 0 紅
python flask_backend\tests\test_f051_production_target.py      :: 26 綠 / 0 紅
python flask_backend\tests\test_f047_post_ops_in_zone.py       :: 25 綠 / 0 紅
python flask_backend\tests\test_f047_correctness_gate.py       :: 42 綠 / 0 紅
python flask_backend\tests\test_f047_editor_manual_input.py    :: 79 綠 / 0 紅
python flask_backend\tests\test_c007c_system_flow.py           :: 25 綠 / 0 紅
python flask_backend\tests\test_foundation_lock_audit.py       :: F-024 綠
python flask_backend\tests\test_watchdog_autorevive.py         :: 13 綠 / 0 紅
```

---

## 每項交付前的固定動作（別省）

1. 紅向要**實跑**：實體抽掉修復 → 看它真的轉紅 → 還原 → sha256 複驗還原成功
2. `commit` → `python data_leak_gate.py` **並判 exit code** → `git push`
   （leak gate 只掃「待 push 的 commit」，所以順序是 commit → gate → push）
3. push 後 `git ls-remote origin refs/heads/mp-on-model-fill` 與本地 `rev-parse HEAD` 對一致
4. 地基檔 `00_FOUNDATION_LOCK.md` **只准 append**，既有 F 條目禁改禁刪

---

## 待中樞裁（不得當成已解決）

- **編製表路徑 `database.py` 另一支同名 `zone_theory()` 不含 post**（F-050，編製表
  上線第一號阻斷項）。編製表暫緩，未動。
- ★**新（2026-08-04 G-2 實查）合併人數：畫面口徑 ≠ 編製表口徑**。
  畫面（`ie_cell_detail.html`）合併群組「只計一次」＝ `ie_process_group.headcount`；
  編製表（`database.py::zone_actual`）＝ `Σ ie_process.actual_operators`，**完全不看群組**。
  129 真庫實得：149 群中 **136 群兩邊不同**；Σ 畫面 293.00 vs Σ 編製表 47.03。
  只影響針車/成型/STF（裁斷走理論）：**畫面 189.00 vs 編製表 29.24，差 6.5 倍**。
  **只查未改**（Jim 令），已列 `GATES.md` G-3 差異表。
- ★**`ie_group_headcount` 子表 129 真庫不存在**（由 `migrate.py:303` 建）。

### 上一版四條「未修項」的處置（2026-08-04，commit `1d9e35e`）—— 全部收斂，不再是待辦

| 原記載 | 實得 | 處置 |
|---|---|---|
| `app.py:2668` unassign 路由反斜線 → 端點不可達 | `git log --all -S'\api\'` **全歷史 0 命中**；AST 掃 200 條 route 違規 **0**；實打 `HTTP 200` 且分派真的解除；`:2668` 實際是 `transfer_art` | **帳錯**，缺陷從未存在 → 轉成守衛 `U-3` |
| `list_ie_models` 理論人數未含 post | 比帳上更重：**整段 None**（`ie_row_derive` 沒帶 segment/zone，連 F-022 刀數公式都分派不到）| **已修**：收斂成 `zone_rollup()` 一份（D-42）|
| editor 存得進未分派的 Model | 修前 `HTTP 200` 且 DB 真的寫入 | **已修**：`_require_model_assigned`（fail-closed）|
| F-049 需正式失效 | `F-072` 已 append（`7940c45`），實作 `ecd9a41`，裁斷機欄組實得 10 欄 | **早已完成**，本輪只複驗，未重做 |

★**下一棒警惕（本輪踩過）**：`grep` 類工具會把 `'/api/'` 渲染成反斜線形式。
**判路徑字串一律用 AST 求值或 hex，不看 grep 的顯示** —— 上一棒的帳錯八成就是這樣來的。

---

## 中樞 2026-08-04 裁定三條 —— 已全部執行完

| # | 裁定 | 實得 |
|---|---|---|
| ① | 5000 本尊 port 殺掉 | 先殺 watchdog `1608` 再殺 serve `1488`，複驗 **5000 無人監聽 ✓**，兩顆 PID 已不存在 ✓。★往後演練一律禁用 5000 |
| ② | 自行 append F-065~F-071 | 已 append，另加 code 機的 **F-072**（記 F-049 那句失效）。純 append 機械驗證：`git diff --numstat` → 地基檔 `102 0`、JIM_QUESTIONS `31 0`（**0 刪**）。常數 233 已列 `J-F070-1` 待 Jim 答 |
| ③ | 自動續跑接上去 | 新增受追蹤的 `tools/runner/queue_resume.py` ＋ repo 外 `queue_resume_daily.bat` ＋ 排程工作 `SMARTPN_QUEUE_RESUME`（每日 07:45、每 2 小時重複、`IgnoreNew`、不限時）。四分支實跑驗證，見下 |

### ③ 的驗證（四個分支都實跑，不假裝）

```
A 獨佔守門    python tools\runner\queue_resume.py --run        → exit 3，未開第二顆 claude
B 同步等待    --run --force --relay <stub>                     → exit 0，stub 跑到底、151ms 才回來
C QUEUE_DONE  --state <QUEUE_DONE 的檔>                        → exit 0，不啟動
D fail-closed --state <不存在的檔>                              → exit 2
★端到端      Start-ScheduledTask SMARTPN_QUEUE_RESUME
             → LastTaskResult=3、log 寫「跳過：偵測到 1 顆 claude.exe 在場」
★守門加上去之前那次觸發 → LastTaskResult=0，log 印「啟動 relay：cmd /c auto_resume.bat」
  ＝ 排程器 → bat → py → 讀狀態 → 啟動 relay **整條通**
```

★**續跑會自己接手**：本 session 退場後，`SMARTPN_QUEUE_RESUME` 最多 2 小時內觸發，
  獨佔守門看到沒有 claude.exe 在場 → 啟動 relay → relay 讀
  `D:\smartpn-secrets\runner\qa_queue_prompt.txt` → 從 `NEXT_ITEM` 接著跑。
★**全部做完時**要把本檔的 `QUEUE_STATE` 改成 `QUEUE_DONE` 並 push，relay 看到就會停。

---

## 自動續跑現況（2026-08-03 實查；②③ 執行前的原始狀態，保留作沿革）

- 排程工作 `SMARTPN_AUTO_RUN`：每日 07:30 → `D:\smartpn-secrets\runner\auto_run_daily.bat`
  → `python auto_run.py --push`（工作目錄 `D:\smartpn-core-clean`）。
  它**只重生 `CURRENT_STATE.md` 的 FACTS 段並推 `00_HANDOFF/*.md` 到 main**，
  **不讀任何隊列、不叫 claude、不跑測試**。
- 真正的續跑器是 `D:\smartpn-secrets\runner\auto_resume.bat`（D-55 quota 自癒 relay），
  但**沒有任何排程觸發器指向它**（實測命中數 0），只能人工啟動；
  最後一次跑是 2026-08-01 04:45:31 `STOP: max progress rounds reached (24); queue NOT done`。
- 既有隊列狀態只有 `D:\smartpn-secrets\QUEUE_DONE.flag`（目前不存在），
  **只有一個 bit，沒有「做到第幾項」**。
- ∴ **目前沒有自動續跑。** 本檔是狀態源，但把它接上 `auto_run` 需要動
  `auto_run.py` 或把 `auto_resume.bat` 掛進排程 —— Jim 令「只查不改，由中樞決定」，
  故**未動**。

---

## 2026-08-07 12:24 隊列「四支 dump」——★五項全部完成

| # | 項 | 狀態 | 憑據 |
|---|---|---|---|
| 1 | 收檔 | ⚠️ **部分**（見下） | 包在 `files (8).zip` 內層，非令文寫的 Downloads 直放路徑 |
| 2 | dump 程式 ＋ 前三份 | ✅ | `tools/ie_sys_dump.py`；180／27／7 列 |
| 3 | 第四份（動作，三角色真點） | ✅ | `tools/ie_sys_dump_ui.py`；104 列，manager/data_entry/read_only 各一遍 |
| 4 | commit ＋ push ＋ ls-remote 複驗 | ✅ | `b97642b`；`rev-parse HEAD` == `ls-remote origin mp-on-model-fill` |
| 5 | QUEUE_STATE ＋ 九欄交接單 | ✅ | 本段 ＋ `HANDOFF_20260807_IE_G.md` |

**★第 1 項為什麼是「部分」**（不是漏做，是刻意停下來記錄）：

- 令文指的 `C:\Users\jim\Downloads\SmartPN_00_HANDOFF_0807_0442.zip` **該路徑不存在**；
  實際包在 `C:\Users\jim\Downloads\files (8).zip` 的內層（外層另有四份 SPEC csv）。
- 解到暫存區後**逐檔機械比對**，覆蓋會消失的行：**合計 1321 行**
  | 檔 | 新 size | 現 size | 會消失行 |
  |---|---|---|---|
  | `00_FOUNDATION_LOCK.md` | 56218 | 145432 | **1183** |
  | `TASK_BOARD.md` | 3826 | 13709 | 69 |
  | `IE_SPEC.csv` | 24448 | 25589 | 41 |
  | `PROGRESS.md` | 4402 | 5775 | 14 |
  | `129_CUTOVER_PLAN.md` | 4060 | 6052 | 14 |
- ∴ **只放進「新檔」與令文明說已更新的 `IE_SPEC.csv`**（283 欄／18 分區已到位，
  本輪的 dump 就是對它產的）；`00_FOUNDATION_LOCK.md`／`TASK_BOARD.md`／
  `PROGRESS.md`／`129_CUTOVER_PLAN.md` **未覆蓋**，等中樞裁 append-only 合併方式（F-141）。
- 進來的新檔：`SPEC_1_三層結構.csv`／`SPEC_2_列表頁.csv`／`SPEC_3_動作.csv`／
  `SPEC_4_送審動線.csv`／`ROADMAP.md`／`中樞盤點.md`／`BIANZHI_GAP_RULING.csv`／
  `BIANZHI_TEST_SCENARIO.md`。

`D:\smartpn-secrets\QUEUE_DONE.flag`：本輪開場檢查 → **本來就不存在**，未重建（relay 可續跑）。

---

# 2026-08-10 · 48 小時隊列(Q0~Q10)

| 欄 | 值 |
|---|---|
| ITEM | Q1 · 補 80 欄(A 批) |
| STATUS | **DONE** |
| EVIDENCE_SHA | `e7e7274`(core / mp-on-model-fill),STATUS repo `79b4fe9` |
| NEXT_ITEM | Q2 · 前端寫死點全部改動態 |
| BLOCKED_BY | (無) |

| ITEM | STATUS | EVIDENCE_SHA | 備註 |
|---|---|---|---|
| Q0 建 STATUS 中轉 | DONE | `8f9b33d` / status `b9f97e0` | public repo 已建;閘門紅向實證 exit=1 自動撤回 |
| Q1 補 80 欄 A 批 | DONE | `e7e7274` | 51 格拆 33+18,實補 33;18 格列 PENDING_RULINGS |
| Q2 前端寫死點 | TODO | — | — |
| Q3 SELECT * 改具名 | TODO | — | — |
| Q4 補 80 欄 B 批 | **SKIP** | — | Jim 令整項跳過;★但「0 欄」前提已不成立,見 PR-Q1c |
| Q5 設備種類二層下拉 | TODO | — | — |
| Q6 diff 歸零 | TODO | — | — |
| Q7 六份真檔自動導入 | TODO | — | — |
| Q8 272 欄逐格驗收 | TODO | — | — |
| Q9 權限操作 | TODO | — | — |
| Q10 全畫面截圖 | TODO | — | — |

**Q1 實得(數字都是跑出來的,不是估的)**:
- A 批 51 格 = 標準格式支持 **33** + 標準格式沒有 **18**(水蜘蛛 4×3=12、equipment_type×6 裁斷區)
- 逐分區增量:ATOM +3,其餘 15 區各 +2 = **33**;水蜘蛛/移印/折边 **未動**
- 紅向①(ATOM 少補一欄)→ `實補格數 32 != 33` 轉紅;紅向②(注入 seq)→ **8 條裡 5 條轉紅**;還原後 8/8 綠
- 既有測試:D-1 **7 綠/0 紅**(紅向模式仍紅 3 條)、C-007b **24 綠/0 紅**
- leak gate **5/5 ALL GREEN**,`GATE_EXIT=0`,掃過 6 個新 blob(非空綠)

## 2026-08-10 追記(F-167~F-174 落地)

| ITEM | STATUS | 變更 |
|---|---|---|
| Q4 補 80 欄 B 批 | **SKIP → TODO** | F-168:前提垮了,跳過裁定自動失效,放回隊列 |

同輪落地:F-167(status repo 放三份)、F-169(欄名以標準格式「欄位名(系統)」為準,收斂歸 Q4)、
F-170(`normal_time` 進裁斷機轉正式)、F-171(水蜘蛛/裁斷段以標準格式為準,原處置正確)、
F-172(`中樞交接_20260807.md` 刪除,獨有內容先併入 F-174)、
F-173(★中樞不能寫 status repo,裁定要靠 code append 才會上網址)。

## 2026-08-10 · Q2 完成

| 欄 | 值 |
|---|---|
| ITEM | Q2 · 前端寫死點全部改動態 |
| STATUS | **DONE** |
| EVIDENCE_SHA | `06cd9c9` |
| NEXT_ITEM | Q3 · `database.py` `SELECT *` 改具名欄位 |
| BLOCKED_BY | (無) |

**Q2 實得**:四個字面常數具名化(`POST_SUB`／`POST_PREFIX`／`SEQ_COL_COUNT`／`ZONE_TAIL_MP`
＋ `postKeyOf()`),四處 `slice(3)` 收斂成一處;三段註解的過期欄數移除。
紅向三條各自實跑轉紅(3 紅／3 紅／1 紅),還原後 6/6 綠。
回歸:Q1 守衛 9/9、C-007b 24 綠/0 紅、D-1 7 綠/0 紅、leak gate 5/5。

**Q11~Q17 查證**:存在但只是範圍佔位,屬 C-007c/QA 隊列(應為 QA-11~QA-17),
無個別定義。詳見 `QUEUE_48H.md` 末段。

## 2026-08-10 · Q3 完成

| 欄 | 值 |
|---|---|
| ITEM | Q3 · `model_ie_process` 一律具名查詢 |
| STATUS | **DONE** |
| EVIDENCE_SHA | `926ac4a` |
| NEXT_ITEM | Q4 · 補 80 欄 B 批(含 F-169 欄名收斂,需 ALTER TABLE) |
| BLOCKED_BY | (無) |

**Q3 實得**:四處接上 `mip_sheet_select()`(必填檢查／存檔回讀／版本衝突／編輯頁取列);
遷移 seed 為唯一例外,帶裁定註記(欄集由本遷移定義)。
★守衛抓到真缺口:版本戳還吃 `machine`／`machine_qty`／`process_name_vi`／`process_name_zh`,
不在任何分區顯示欄裡,少帶會讓併發偵測**安靜失效** → 已把顯示欄∪版本戳欄∪小計鏈欄全部聯集。
真 DB 實跑:**37 具名欄 / 全表 43 欄**,SQL 取回 3 列,缺欄零。
紅向:SELECT * 復活 → 3 紅;拿掉例外註記 → 1 紅;還原 7/7 綠。
回歸:Q1+Q2 守衛 15/15、MIP 12 綠/0 紅、C-007b 24 綠/0 紅、D-1 7 綠/0 紅、leak gate 5/5。

## 2026-08-10 · Q4 完成(a+b)

| 欄 | 值 |
|---|---|
| ITEM | Q4 · 補 80 欄 B 批 + F-169 欄名收斂 |
| STATUS | **DONE** |
| EVIDENCE_SHA | `5e0790f`(M036 schema) / `1077247`(合併+讀取面) |
| NEXT_ITEM | Q5 · 設備種類二層下拉 |
| BLOCKED_BY | (無) |

**Q4-a(M036)**:B 批實得 **7 欄**(標準格式列 10 個,其中 3 個是公式欄 → 衍生欄不落庫 D-25);
F-169 新增 `note`／`machine_type` 並複製舊欄值,舊欄不刪(過渡態)。
演練(沙盒副本):列數 **10295/408 全程不變**、欄數 43→52、自動備份 3 份、可前進可回退可再前進。
★第一份演練的「複製完整」是**空綠**(0==0),補塞值演練:5 列逐列相同、回退後舊欄毫髮無傷。
紅向①分兩層:deferred 路徑 + **硬失敗路徑**(`OperationalError near "THIS"`,不標 applied、列數不變)。

**Q4-b**:標準格式掃全 23 分區,`equipment_type`/`machine_type` 成對重複 **10 個分區** →
合併後 **272 → 262 列**;`remark`/`note` 0 重複。
讀取面三處同步切換(get_zone_cols / COL_META / 語言表),`ZONE_EXTRA_COLS` **47 格**(機械重算)。
紅向③:後端舊名復活 2 紅、前端舊鍵復活 1 紅,還原 5/5 綠。

## 2026-08-10 · Q5 + 追加項 完成

| ITEM | STATUS | EVIDENCE_SHA | 實得 |
|---|---|---|---|
| Q5 設備種類二層下拉 | **DONE** | `37532ab` | IE 段對照層;唯一鍵改用 `machine_type.id`;cutting 空清單不擋輸入 |
| 追加·三公式欄取值鏈 | **DONE** | (本顆) | `machine_derive()`;三欄不落庫不給輸入格 |

NEXT_ITEM:**Q6 diff 歸零(基準已改 262 列)**。BLOCKED_BY:(無)

**Q5 實得**:`list_machine_types()` 先前**沒撈 id** → 唯一鍵只能自己拼,
拼成 `(segment,name_zh)` 會把 `Assembly/打磨机` 兩台併成一台(越文 `Máy mài thô` vs
`Máy mài thô (mài keo mũi)`,實查確認是兩列)。已補 id。
對照層:stitching→Stitching 20、assembly→Assembly 29、stf→Stockfitting 14(合 63),
**cutting→None → 空清單 + hint_key,`ok` 仍為 True**(回 `ok:False` 等於擋住輸入)。
紅向①(拿掉 id)1 紅、②(cutting 回 ok:False)3 紅,還原 9/9 綠。

**追加項實得**:鏈是有順序的 —— `pairs_per_bobbin` → `bobbin_change_time`(32÷雙每次)
→ `total_machine_time`(換線芯+換夾板+機器時間) → `machine_efficiency`
(ATOM:3600÷機器切割時間;電腦針車:3600÷總共時間)。
三項少一項 → 總時間 None(當 0 加會得到一個**看起來像總時間**的數)。
紅向(建成資料欄 / 給可輸入格)各 1 紅,還原 12/12 綠。
