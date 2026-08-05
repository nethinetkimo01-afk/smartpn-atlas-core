# HANDOFF 2026-08-05（IE 線，第二棒）—— 依 F-089 第 4 條九欄模板

> **下一棒第一件事在第 ⑨ 欄。** 隊列狀態讀 `QUEUE_STATE.md`；待裁讀 `PENDING_RULINGS.md`。
> ★**第零步（辨機 ＋ 獨佔檢查）每次換場都要重做，不得沿用本檔。**

---

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **本輪接手點** | `e4ec756`（`git ls-remote` 已複驗**逐字元一致**）|
| **本輪出口** | **`54586cf`**（同上，逐字元一致）|
| 本輪 commit | `c4c15f5`（F-124+F-125）→ `8254049`（D-3）→ `230bd12`（D-4）→ `14d020d`（IE_TEST_SCENARIO）→ `8777352`（T-1 資料層）→ `102e5bc`（幕三/五查既有＋crud_six 修紅＋交接單）→ **`54586cf`**（D-3 補漏 F-128）|
| 每顆的閘門 | **7 顆全部**：commit → `data_leak_gate.py` **獨立判 exit code ＝ 0** → push → `ls-remote` 逐字元複驗 |

★**判準是不變式不是快照**（R25）：
`git rev-parse HEAD` 與 `git ls-remote origin refs/heads/mp-on-model-fill` **逐字元相同**，
**每次接手當場跑**，不要相信本檔寫的 sha（它會腐爛——本輪接手時 `QUEUE_STATE` 的接手點
就寫著已過期兩顆的 `ecd9a41`）。

## ② 分支與 worktree

| 項 | 值 |
|---|---|
| 分支 | `mp-on-model-fill` |
| 工作樹 | `D:\smartpn-mp-model-wt`（主庫 `D:\smartpn-core-clean`）|
| 機器 | **機器 B**：`hostname` **NB-Jim**／`whoami` **nb-jim\jim**／`%USERPROFILE%` `C:\Users\jim`／Python **3.14.6**（與 `MACHINES.md` 台帳吻合，本輪無矛盾需回寫）|
| **★臨時樹（尚未清）** | `D:\smartpn-mp-bisect-wt`（detached，上一棒為二分定位建的）→ **`git worktree remove` 仍未執行** |
| 另一條線 | `D:\smartpn-wt-bianzhi`（`bianzhi-line`）—— **不殺、不等、不碰**；本輪只讀過它的 `migrate.py` 一次（比對 M034 是否撞號）|
| 埠 | 只用 5010／5797／5798；**5020 全程未碰**。★機上既有：`PID 8112` `serve.py` 聽 **5310**、`PID 20004` `serve_sandbox_layout.py` 聽 **5010** —— 依 R26 **禁模糊比對收殘留，一根手指都沒碰** |
| 獨佔驗證（本輪實得）| 父進程鏈 `powershell 18444 ← claude.exe 9732 ← cmd 5540 ← explorer`；全機 `claude.exe` **只有 9732 ＝ 自己**；worktree 鎖檔 **0**；二次取樣（16:27:11／16:27:39）ref mtime 與檔數**完全未動** |

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
set PYTHONIOENCODING=utf-8
```

★**台帳回寫（本輪，R21＋R22）**：`D:\smartpn-secrets\sandbox\me129_sandbox.db`
台帳原記「🔴 不存在」（07-31 實得），**本輪實得存在**（82,198,528 bytes、mtime 08-04 17:45）。
歸因記為「**08-04 後續棒次建立**」，★**未標「漂移」**（R22：無證據標漂移＝捏造歸因）。
本輪的前提斷言即直接跑在它上面（`mode=ro` ＋ `PRAGMA query_only=ON`）。

## ④ 跑法

```cmd
:: 本輪新增的三支（都不需要瀏覽器，秒級）
python flask_backend\tests\test_d3_gongcai_zone.py        :: 期望 15 綠/0 紅 exit 0
python flask_backend\tests\test_d3_gongcai_zone.py --redproof   :: 期望 9 綠/6 紅
python flask_backend\tests\test_d4_post_dynamic.py        :: 期望 15 綠/0 紅 exit 0
python flask_backend\tests\test_t1_full_fill.py           :: 期望 21 綠/0 紅 exit 0
python flask_backend\tests\test_c007c_crud_six.py         :: 期望 30 綠/0 紅 exit 0（本輪由 27/1 修到 30/0）

:: 零回歸（本輪跑過，全綠）
python flask_backend\tests\test_d1_unknown_zone_failloud.py     :: 7 綠/0 紅（★本輪由 5/1 修到 7/0）
python flask_backend\tests\test_foundation_lock_audit.py        :: 少的條目 0
python flask_backend\tests\test_f047_correctness_gate.py        :: 44 綠/0 紅
python flask_backend\tests\test_f047_post_ops_in_zone.py        :: 25 綠/0 紅
python flask_backend\tests\test_f047_editor_manual_input.py     :: 79 綠/0 紅
python flask_backend\tests\test_m032_post_actual.py             :: 19 綠/0 紅
python flask_backend\tests\test_c007c_system_flow.py            :: 25 綠/0 紅
python flask_backend\tests\test_f051_production_target.py       :: 26 綠/0 紅

:: 每項交付前的固定動作（別省）
commit → python data_leak_gate.py 並【獨立判 exit code】→ git push
      → git ls-remote origin refs/heads/mp-on-model-fill 與 rev-parse HEAD 對逐字元
```

## ⑤ 已完成與實得數字

| 項 | commit | 實得 |
|---|---|---|
| **F-124**（T-1 期望值更正）| `c4c15f5` | 守恆三式**親自驗算**差皆 `0.000000`。★據實記：中樞說「漏算同材共裁 12.1」但兩端點實際各 **+20.0**（差 7.9）→ PR-113 |
| **F-125**（成型主區／水蜘蛛）| `c4c15f5` | 前提斷言四項**全部命中**中樞給定值（成型主區 425 列/10 header、成型 120/3、兩名共存 header **0**、水蜘蛛 **515** 列＝205+11+149+150）|
| **順手修的既有真缺陷**（R7）| `c4c15f5` | `get_zone_cols` 的 fail-loud 告警**讀不出分區名**：註解寫「ASCII-only」但用 `%r`（Python 3 對中文 repr 保留中文）→ 子進程 cp950 編出、父進程 utf-8 讀 → 糊掉。改用 `ascii()` 逸出。**已用 `git stash` 機械證明是既有紅**（HEAD 原版同樣 5 綠/1 紅同一條）|
| **D-3 同材共裁**（type G／14 欄）| `8254049` | `test_d3_gongcai_zone.py` **12 綠/0 紅**；紅向 7 綠/5 紅→還原 12/0（sha256 逐位元同）。★**真點證據**：`test_f047_correctness_gate` `c-3b` 實得「**同材共裁:14**」欄、整頁 **9 張** `table.zt` |
| **D-4 post 動態化**（M035 長表）| `230bd12` | `test_d4_post_dynamic.py` **15 綠/0 紅**；五條紅向全實跑（①47.55→43.80 ＝−3.75 逐位元吻合 ②存讀相同 ③故意+0.001 判紅 1 格、還原 0 格 ④實得 `['烘鞋垫','轉印鞋垫']` ⑤兩分區清單不相交）|
| **IE_TEST_SCENARIO.md** | `14d020d` | ★**重建版非原檔**（原檔 `find` 與 git 全歷史皆 **0 命中**）|
| **T-1 資料層三幕** | `8777352` | **21 綠/0 紅**。守恆三式差皆 `0.00e+00`；`583.2/30＋水蜘蛛2 ＝ 21.44` 精確；`PPH 120/39.2009 → 3.0612` 吻合；紅向 ATOM +1.0 → CSA 差 `0.033333 ＝ 1.0÷30` |
| **幕三/五查既有＋修既有紅** | `102e5bc` | `role_journeys` **55/0**、`r11_lock_flow` **33/0**、`actual_operators_chain` **25/0** 皆實跑 → 幕三/五不必重造。`crud_six` **27/1 → 30/0**（既有紅，臨時 worktree 跑接手點原版證明）|
| **F-128 D-3 補漏**（正常時間是衍生欄）| `54586cf` | ★**自己交付的東西自己查出來的洞**：`ie_row_derive` 先前**沒有正常時間的衍生鍵** → 本尊顯示 DB 的 `None`（標時 6.6 有值、正常時間空白），且該格是**黃底可填 ＝ 違反 D-25 第一原則**。修後 `test_d3` **12 → 15 綠/0 紅**，紅向 9 綠/6 紅 |

### ★本輪最有價值的三個發現

1. **`ie_model_edit.html` 是資料驅動的本尊**（該檔 `:173` 明寫「欄位由分區規格決定，不由版面硬編」）
   → D-3 只改後端，**本尊就自動長出第 9 張分區表**，未改該檔一行。
   ★我一度只查 `ie_cell_detail.html` 就宣稱「F-104 生産目標半套」，**實跑瀏覽器推翻**（c-1b 9/9 全有）。
   **方法學**：下「某功能缺 X」的結論前，**先枚舉該功能有幾個實作**（PR-117）。
2. **F-124 的 [3] 推不動不是錯，是結構性**：`IE_SPEC §四` 記著 `貼底總標時 663.30（手填）`、
   `貼底人員 25（手填）` → **STF 那半是源頭欄不是公式**。
   ★**T-1 幕二不能用標時反推 STF**（PR-113 追加實得／PR-118）。
3. **`_post_dyn` 判有無必須用 `is None`**：`[]` ＝「已遷移但這列沒 post 值」，`None` 才是「還沒遷移」。
   寫成 `if not dyn:` 會**讓同一筆值算兩次**，而畫面只是數字偏大、零錯誤訊息（F-127）。

## ⑥ 未完成（逐項）

| # | 項 | 狀態 | 缺什麼 |
|---|---|---|---|
| 1 | **T-1 幕三 三角色全走** | 🔶 **大部分已涵蓋** | `test_c007c_role_journeys.py` **本輪實跑 55 綠/0 紅 exit 0** → 逐條對照 `IE_TEST_SCENARIO` 幕三的期望值，**缺的才補**（F-005 不重造）|
| 2 | **T-1 幕四 聯動** | 🔶 部分 | `test_ie_actual_operators_chain` **25/0**、`test_f047_editor_manual_input` **79/0**。★**明確缺口**：同材共裁（type G）**兩步鏈的真點聯動從未驗過** —— 它走的是另一支 `recalcGongcaiByPid`，目前只有靜態守衛（G-8）|
| 3 | **T-1 幕五 審核變更** | 🔶 **大部分已涵蓋** | `test_r11_lock_flow.py` **本輪實跑 33 綠/0 紅 exit 0** → 對照幕五五步，確認「一鍵還原逐格 bit 比對」有沒有被涵蓋 |
| 4 | **T-1 幕六 編制表取數** | ⬜ **無既有測試** | 編制表線**全停** → 產出是**差異清單不是綠燈數**，只查不改 |
| 5 | **T-1 幕七 邊界** | 🔶 部分 | 已做 5 條（空值／除0／cp950／未知分區／第7組）。**未做**：重複（同名碰撞）、併發、超長字串 |

★**七幕 vs 既有測試的完整對照表在 `IE_TEST_SCENARIO.md`**（本輪新增一節）——
**下一棒先跑那張表**，不要重造。
| 6 | **I-B1 越文** | ⬜ | 三語 zh/en/vi，涵蓋欄位標題／按鈕／對話框／錯誤訊息／分區名／`process_name_vi`／`machine_type.name_vi`；**無 vi 降級顯示 zh 並標示** |
| 7 | **I-G 全畫面截圖** | ⬜ | 存 `00_HANDOFF/screenshots/<批號>/`；拍**去識別化真形狀複本** |
| 8 | **I-H 出包** | ⬜ | 重跑 pack drill ＋ bf（**不得沿用** 87/47）→ merge release → 推進 `approved_commit` → 產包擺桌面 → 部署 5010 |

★**I-H 的授權已入帳 ＝ PR-114**（中樞明示「I-G 完成後不停下等審，直接執行 I-H」；
包內 README **必須**寫明「截圖未經中樞審查」並附截圖清單）。
★**未放寬**：三閘門照跑全綠才 push、建包器三 sha 對帳照走、**不得用 `--allow-unaligned`**。

## ⑦ 既有紅（★區分本批造成與既有已知）

| 項 | 狀態 | 歸屬 |
|---|---|---|
| `test_ie_input_mother_flow.py` 33 綠/4 紅 | 未動 | **既有**（`ca14483` 同名同筆數，上一棒已機械判定）|
| `test_c007c_newbie_3min.py` 20 綠/2 紅 | 未動 | **既有**（同上）。其中 `紅向①-b` 與 F-059 鏡射互相矛盾 → PR-109 待裁 |
| `test_d1_unknown_zone_failloud.py` T-4 | ✅ **本輪修好** | **既有紅**（`git stash` 回 HEAD 原版重跑，同樣 5 綠/1 紅同一條）→ 現 7 綠/0 紅 |
| `test_f047_correctness_gate.py` c-3 | ✅ **本輪修好** | **本批造成**（D-3 讓裁斷分區 8→9）→ 期望值改為 `len(CUTTING_ZONES_SPEC)` 不變式，現 44/0 |
| `test_c007c_crud_six.py` P-5 | ✅ **本輪修好** | **既有紅**（★**在臨時 worktree 上跑接手點 `e4ec756` 原版**，同樣 27 綠/1 紅、同一條、同樣 `deleted=2`）。根因 ＝ **實作對、期望值舊**：`delete_model_ie_row` 依 **F-059** 刻意「兩個 EOLR 一起刪」。修法是**加強**：期望值改從「刪除前實得的版本數」機械取得 ＋ 新增 P-5a 前提斷言 ＋ P-5b 直接驗 F-059 → 現 **30 綠/0 紅** |

★**本輪未製造任何新的未解紅。**

## ⑧ 待裁事項 → `00_HANDOFF/PENDING_RULINGS.md`

| # | 題 |
|---|---|
| **PR-113** | F-124 的「同材共裁 12.1」與定版值的 **+20.0** 對不起來（差 7.9）。**暫定採用【】標定的定版值**，12.1 不進任何斷言。★追加實得：PPH 與裁斷關係**精確吻合**，[3] 推不動是 STF 手填造成的結構性 |
| **PR-114** | I-H 的 release 推進／`approved_commit` ＝ ②類，**依中樞明示指令執行，署名入帳** |
| **PR-115** | `IE_TEST_SCENARIO.md` 原檔不存在（兩路掃皆 0 命中）→ 本輪重建 |
| **PR-116** | D-3 規格來源空白（`IE_SPEC.csv` 不存在、「結構 E」無定義、既有 type E ＝ 5 欄）。**四題待裁**，其中「`seq` 是列序還是共裁組編號」**最可能推翻那 14 欄** |
| **PR-117** | 兩個編輯頁的裁斷段欄組**不同源**（本尊資料驅動／legacy 硬編）。★本條第一版判斷錯誤，已更正並記入方法學 |
| **PR-118** | T-1 幕二的 **總標時 841.86 建不出來**（四段 Σ ＝ 1116.027）。系統有沒有「總標時手填欄」**本輪未查證** |
| **PR-119** | **存檔回應的衍生值對「公式分區」是錯的**（`upsert_model_ie_row` 沒帶 segment/zone 且 `SELECT` 只撈四欄）→ **裁斷機與同材共裁的標時/理論人數/生産目標一律 `None`**，而同一列用 `get_model_ie_sheet()` 讀是對的 ＝ **同一筆資料兩條路徑不一致**。★**既有形狀、影響裁斷機不只同材共裁 → 登錄不擅改** |

★另：`PENDING_RULINGS.md` 先前記 F-120／F-121「已列待裁」，但**該檔實際 0 命中**
（記帳缺陷，非實作缺陷）——本輪的 PR-113~118 已補上正規登錄。

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步（不得沿用本檔）
whoami & hostname & echo %USERPROFILE% & dir /b D:\smartpn-secrets
:: → 對 00_HANDOFF/MACHINES.md 找出在哪台，只讀該機那段
:: 2) 獨佔檢查：父進程鏈判自己的 PID → worktree 鎖檔 → 二次取樣 mtime
:: 3) 對接手點
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
:: → 兩者必須逐字元一致（本輪出口 8777352）
```

**然後接 T-1 剩下四幕。★第一件實質工作是「先查既有、不要重造」**：

```cmd
python flask_backend\tests\test_c007c_role_journeys.py   :: 幕三 三角色（帳上 55/0）
python flask_backend\tests\test_r11_lock_flow.py         :: 幕五 審核鎖定（帳上 33/0）
python flask_backend\tests\test_c007c_crud_six.py        :: D-57 CRUD 四腿
```

**跑出來對照 `IE_TEST_SCENARIO.md` 幕三/幕五的每一格期望值**，
**缺的才補**（F-005：複製沿用，不重寫）。三幕都有既有實作卻重造一遍，
是本專案已經付過學費的錯誤。

★**T-1 完成的判準寫在 `IE_TEST_SCENARIO.md` 收尾檢查清單（9 條），缺一即未完成。**
★**I-G 截圖完成後直接做 I-H，不停下等中樞審**（PR-114），但包內 README 必須寫明未經審查。
