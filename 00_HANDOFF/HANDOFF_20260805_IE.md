# HANDOFF 2026-08-05（IE 線）—— 依 F-089 第 4 條九欄模板

> **下一棒第一件事在第 ⑨ 欄。** 隊列與狀態讀 `TASK_BOARD.md`（Jim 只看那一份）＋ `QUEUE_STATE.md`。

---

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **接手點** | **`6bcdc3d`**（`git ls-remote origin refs/heads/mp-on-model-fill` 已複驗**逐字元一致**）|
| 本輪起點 | `3453970` |
| 本輪 commit | `00a6157` → `6b7625e` → `cc0dcfc` → `1c76c03` → `05372f3` → `6bcdc3d`（**6 顆，每顆 gate 4/4 exit 0 後才 push**）|

## ② 分支與 worktree

| 項 | 值 |
|---|---|
| 分支 | `mp-on-model-fill` |
| 工作樹 | `D:\smartpn-mp-model-wt` |
| **★臨時樹（收尾要清）** | `D:\smartpn-mp-bisect-wt`（detached，本輪為二分定位建的）→ **`git worktree remove` 尚未執行** |
| 另一條線 | `D:\smartpn-wt-bianzhi`（`bianzhi-line`，另一個 session）—— **不殺、不等、不碰**（本輪只讀過它一次） |
| 機器 | `NB-Jim` / `nb-jim\jim` / Win 10.0.26200 |
| 埠 | 只用 **5010 / 5797 / 5798**；**5020 全程未碰**（已複驗）；5010 上有既有沙盒 `PID 20004`；`PID 8112` 是 Jim 自己的服務，不碰 |

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
set PYTHONIOENCODING=utf-8
:: 129 劇本另加
set ATLAS_DRILL=1
set ATLAS_FIXTURE_DB=C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db
set ATLAS_OLD_TREE_REPO=C:\smartpn-atlas-core
```

## ④ 跑法

```cmd
:: I-A 出口證據（4 張截圖）
python flask_backend\tests\shot_IA_dialog.py                  :: 期望 7/0

:: 對話框三支守衛
python flask_backend\tests\test_s2_inpage_dialog.py           :: 16/0
python flask_backend\tests\test_s2_dialog_async_guard.py      :: 4/0（--selftest 紅向 3/0）
python flask_backend\tests\test_s2_all_pages_dialog.py        :: 149/0（--redproof → 6綠/77紅）

:: 盲區稽核
python _i2_blindspot_audit.py --check                         :: 六個注入點須「全部唯一」
python _i2_blindspot_audit.py                                 :: 全套（約 40 分）
python _i2_blindspot_audit.py --fast D-2 D-3 D-4a D-4b D-4c   :: 新守衛對照（約 10 分）
python flask_backend\tests\test_i2_blindspot_guards.py        :: 23/0

:: 本輪真修復的紅向
python _i1_redproof_d129_06.py                                :: 6/0
```

★**`_i2_blindspot_audit.py` 會實體改產品碼再還原**（sha256 複驗）。跑它時**不要同時編輯那三個 HTML**
（`ie_list` / `ie_detail` / `ie_cell_detail`）——本輪踩過，量出來的數字會混到半改狀態。

## ⑤ 已完成與實得數字

| 項 | 實得 | commit |
|---|---|---|
| **I-A 對話框（＝原 I-1）** | 14/14 頁換完；殘留 `git grep -cP` **0**；守衛 16/0＋4/0＋149/0；截圖 4 張 | `00a6157`／`05372f3` |
| **★D-129-06 真修復** | `0aaeb25`（標題正是「修：IE 本體卻導入 0 道」）把 `transfer_art` 打死 → 真形狀複本 `model_ie_process` **0 列**（來源 578）。二分定位逐顆實跑：`b02515d` 14/0 綠 → `0aaeb25` 11/3 紅。已修＋紅向 **6/0** | `00a6157` |
| **★6 支被打斷的既有測試修回綠** | c2c_new_model 崩潰→**22/0**；legacy 11/3→**15/0**；edit_entry 崩潰→**9/0**；ie_actual_chain 崩潰→**25/0**；r11 5紅→**33/0**；_qc5 8/2→**15/0** | `00a6157` |
| **盲區稽核第一輪** | 六注入、九支既有測試。**D-1 有防護**；**D-2/D-3/D-4a/D-4b/D-4c ＝ 盲區**（9 支全綠）| `6b7625e` |
| **盲區斷言（新守衛）** | `test_i2_blindspot_guards.py` **23/0**。第二輪：**D-2、D-3 已擋住**；**D-4a/b/c 仍盲** | `05372f3` |
| **S1 實查** | 7/22 記錄的三個症狀**現行逐條不成立**；★真缺陷是新 Model 版 `/ie-edit` **完全沒接二層字典**；129 真庫**沒有 `machine_type` 表**；映射報告 37→matched 25／**ambiguous 2**／**unmatched 10** | `6b7625e` |
| **收檔（第零步）** | ★指令指的 zip 是舊版；真正的**巢狀在 `files (6).zip`**。地基走 **append 合併**（150 插/0 刪），20 檔純新增，PROGRESS 保留較新的 repo 版 | `cc0dcfc` |
| **地基 append** | F-097（78 插/0 刪）、F-098~F-104、F-105/F-106（61 插/0 刪）。**行首條目 80 → 104**，最大 **F-106**。守衛每次重跑皆「少的條目 0」 | `1c76c03`／`6bcdc3d` |
| **F-106 橫向掃描第一個成果** | 水蜘蛛四段全掃 **515 列、標時一律 0**；★另抓到「無標時但有實際人數」**不只水蜘蛛**，另有 **60 列**在裁斷機 47／主流 4／成型主區 3／支流 3／水洗 2／EMMA 1 | `6bcdc3d` |

## ⑥ 未完成（逐項）

| 項 | 狀態 | 卡在哪 |
|---|---|---|
| **F-104-b 生產目標欄恢復** | ⬜ **未動工**（規則已入檔，程式未改）| 落點已查清，見 `1c76c03` 的 commit 訊息；公式用 **3600÷標時**（不是 F-051 的排程表取值）|
| **I-B1 越文** | ⬜ 未開始 | 新 Model 版兩頁都沒有多語機制（`ie_list.html`／`ie_model_edit.html` 0 命中）|
| **I-J STF 段完整實作** | ⬜ 未開始（F-098~F-102 已入檔）| 四分區＋EOLR 190＋`SUM_Stock`＋C2B 連動；**第 1 步實查尚未做** |
| **I-G 截圖 → I-H 出包** | ⬜／⏸ | I-G 未過中樞審不得執行 I-H |
| **I-C 盲區** | 🔶 一半 | **D-4a/b/c 仍盲**：夾具在 `ie_cell_detail` 渲染不出針車列 → 機種下拉沒出現 → 守衛量不到那條路徑 |
| **I-D／I-E／I-F** | ⬜ | 批次 2 |
| 臨時樹清理 | ⬜ | `git worktree remove D:\smartpn-mp-bisect-wt` |

## ⑦ 既有紅（**區分本批造成與既有已知**）

| 測試 | 實得 | 判定 |
|---|---|---|
| `test_ie_input_mother_flow.py` | 33 綠 / **4 紅** | **既有**（`ca14483` 同名同筆數，機械判定）|
| `test_c007c_newbie_3min.py` | 20 綠 / **2 紅** | **既有**（同上）|

★其中 `f-3` 已被編制表線 `PR-004` 判為**假綠**且中樞明示「先不要改」；
`紅向①-b`（EOLR 軸獨立）與 F-059 鏡射行為**互相矛盾**，需中樞裁。
**本批未把它們算進任何「全綠」宣稱。**

## ⑧ 待裁事項 → 指向 `00_HANDOFF/PENDING_RULINGS.md`

本輪新增 **PR-100~PR-113**，其中最重的三條：

- **★PR-113**：`data_leak_gate` **讀不到 `.xlsx`**。五份 xlsx 實測含真 ART **19,589**／真鞋名 **186**，
  gate 卻判 4/4 綠 —— **假綠**。已依 D-01 全部移出 repo 到 `D:\smartpn-secrets\JIM_SOURCE_FILES\`。
  ★**連中樞的「唯一黃金數據集」都含真鞋名與真 ART**。
- **PR-104**：D-129-06 的流程問題（動雙呼叫端函式時只驗了一條路）＋ 帳錯（`50222b2` 記綠、實跑 11/3 紅，真綠點是 `ecd9a41`）。
- **PR-109／PR-110**：兩處既有紅的判定；以及**自我一致的斷言照不到「多出來的列」**（本輪親手撞到的盲區實例）。

## ⑨ 下一棒第一件事

**接批次 1 的第二項：`F-104-b` 生產目標欄恢復**（它是 Jim 8/5 的插隊更正，優先於 I-B1）。

1. `git show cb123e9 -- flask_backend/database.py ie_model_edit.html ie_cell_detail.html`
   看它移除了什麼（**不要直接 revert** —— revert 會回到 F-051 的「排程表取值」版本，
   而 F-104 要的是 **3600÷標時 的工序層衍生欄**）。
2. 落點：`database.py` 的 `get_zone_cols` 五個欄組分支、`ie_row_derive`、`get_model_ie_sheet`；
   `ie_model_edit.html` 的 `COL_META` ＋ 衍生渲染；`ie_cell_detail.html` 的 `renderCell` 分支。
3. 期望值要同步改回的測試：`test_f051_production_target.py`、`test_foundation_lock_audit.py`（F-024 欄數）、
   `test_f047_correctness_gate.py`、`test_f047_editor_manual_input.py`、`test_c007c_system_flow.py`、
   `flask_backend/tests/e2e_taskL_stf_cols.js`。
4. **紅向**（F-104 明列）：讓生產目標欄消失 → **必紅**。
5. ★**F-105 同時要顧到**：恢復欄位時**不得讓「無標時」的列變成必填**——
   全庫有 **420 列**是這個形狀（水蜘蛛 360 ＋ 其他分區 60）。
   段合計：**標時加總跳過此列，人數加總含此列**。

★**每項完成即**：截圖存 `screenshots/<項目編號>/` → 更新 `TASK_BOARD.md` 狀態欄 → **停下等中樞審**
（Jim 2026-08-05「逐項交付，不合併驗收」）。
★**每項** commit → `data_leak_gate.py` **獨立跑、獨立判 exit code** → push → `ls-remote` 複驗。
