# MACHINES.md — 機器台帳（D-38）

**用途**：每場開工的**第零步**先辨機，然後**只讀本檔**取得該機的帳號／路徑／資產現況，
**不再重新考古**。台帳沒記的才探，探完**回寫本檔**。

> **為什麼要有這本**（D-38 的由來，2026-07-17 中樞裁）：本專案跨**三台機器**，
> 帳號、家目錄、磁碟、資產、Python 全都不同，而每一棒都在**重新考古一次**——
> 第 4 棒甚至因此誤報「治理骨架從未落地」（真相是本地 clone 落後 41 個 commit）。
> 考古吃掉的是每一棒最貴的東西：**開場的 context 與時間**。
>
> ★**本檔記的是「事實」，不是「假設」。** 每格都標**誰、哪天、在哪台、實跑什麼**測到的。
> 沒實測的一律寫「**未實測**」，**不准用另一台的值填**——那正是本檔要根治的病。

---

## ★ 台帳的三條使用規則（照做，別憑印象）

1. **先辨機再動工**：用下面的「辨識指紋」判定你在哪台。判不出來 → **停，先探，再回寫本檔**，
   不要假設你在上一棒那台。
2. **台帳已記的不重探**：本檔寫了的事實直接用。要重探的唯一理由是**它與你眼前的實得矛盾**——
   那代表環境變了，**以你的實得為準並立刻回寫本檔**（見「環境會漂移」）。
3. **回寫是義務不是好意**：探到台帳沒有的事實 → 當場補進來。下一棒少考古一次，就是本檔的全部價值。

## ★ 環境會漂移（血的教訓，2026-07-17 實得）

**同一台機器、相隔數小時，資產狀態就變了**：

| 項 | 第 4 棒 HANDOFF 記載（2026-07-17 稍早）| 第 5 棒實得（2026-07-17 09:0x）|
|---|---|---|
| `D:\smartpn-secrets\real_db_for_recon\` | 🔴 **「整個不存在」** → 判定「資料批全部被 A0 擋死」 | ✅ **存在且完整**（`atlas.db`＋`baseline_expect.json`＋fixture，檔案時間 **08:51**）→ **A0 實跑 8/8 全綠，資料批不再被擋** |

**結論**：台帳的每一格都有**保鮮期**。**與你的實得矛盾時，一律以實得為準**，並回寫本檔＋註明日期。
**這不是台帳失效，這正是台帳的用法**：它讓你「查一次就知道該不該重查」，而不是每次從零考古。

---

## 機器 A：`user` 機（第 4／5 棒所在；**本檔撰寫當下的這台**）

**辨識指紋**（第 5 棒 2026-07-17 實跑 `whoami` / `hostname` / `ls`）：

| 探針 | 實得 |
|---|---|
| `whoami` | **`user`** |
| `%USERPROFILE%` | **`C:\Users\user`** |
| `hostname` | `LAPTOP-8K8NQUUT` |
| 桌面 | 🔴 **`C:\Users\user\Desktop` 不存在**；真桌面 ＝ **`C:\Users\user\OneDrive\Desktop`**（已被 OneDrive 接管）|
| 磁碟 | `C:` ＋ `D:` 皆在 |

| 項 | 實得（第 5 棒 2026-07-17 實測）|
|---|---|
| **工作區** | **`D:\smartpn-core-clean`**（唯一工作區；repo ＝ `Jimforsmartpn/smartpn-core`）|
| **Python** | **3.14.5**。`where python` 首位 ＝ `C:\Users\user\AppData\Local\Microsoft\WindowsApps\python.exe`（shim）；實體 ＝ `C:\Users\user\AppData\Local\Python\pythoncore-3.14-64\python.exe`。**主 python 有 flask**（≠ 129 的形態）|
| **詞庫** `ATLAS_LEAK_VOCAB` | ✅ `D:\smartpn-secrets\leak_vocab.txt` — **279 詞**（實數）|
| **基準庫** `ATLAS_RECON_DIR` | ✅ `D:\smartpn-secrets\real_db_for_recon\atlas.db` — **16 MB**，指紋 **ie_process=20,434／actual-header=140／Σ=76357.1897042778**。**A0 驗身實跑 8/8 全綠** ★**2026-07-17 08:51 才出現**（第 4 棒當時記為「不存在」）|
| **A0 期望值** | ✅ `D:\smartpn-secrets\real_db_for_recon\baseline_expect.json`（repo 外，入規27）|
| **R-129 fixture** | ✅ `D:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db` — 82 MB，指紋 **10,295／18／1836.18**。★**口徑（R10）：ME129 的較早期快照，≠ 現場現值（10,347／18／1920.18）**。同一份亦已出現在 `D:\smartpn-secrets\real_db_for_recon\` |
| **角色** | 程式碼批、隔離副本上的資料工作、模擬環境演練（R-129）。**基準庫已就位 → 資料批的 A0 前置本機可過** |

**禁區（本機專屬，別跟別台混）**：

| 路徑 | 本機實得 | 處置 |
|---|---|---|
| `C:\smartpn-atlas-core` | **停用的舊工作區**：`fcb4135`、分支 `taskO1-same-eolr-siblings`、remote ＝ 舊 repo `nethinetkimo01-afk`、**push URL ＝ `DO_NOT_PUSH_OLD_REPO`** | ⛔ **程式碼禁用**。只讀其 DB／原始檔。★**R-129 演練的舊樹 `16ccdff` 由此取**（`git archive`）|
| `D:\smartpn-atlas-core` | 舊 `dev-iever` 工作區，`a06de1e`；**R-129 fixture 所在** | ⛔ 程式碼禁用；只讀 |
| **port 5000** | 🟡 **有一支 `serve.py`（pid 3956）＋ `watchdog.py`（pid 16808）在跑，08:22 起，聽 `0.0.0.0:5000`** | **零觸碰**（不是 129，是本機既有服務）。★注意 `_deploy_129.py` 的 `DEFAULT_PORT=5000`／`DEFAULT_REPO=C:\smartpn-atlas-core` —— **在本機裸跑 deploy_129 會打到它**。演練一律 `--port 5799 --root <模擬區>`（`test_deploy_129_drill.py` 已用 `assert SIM_PORT != 5000` 硬擋）|
| **↑ 它是什麼（2026-07-17 第 6 棒補；D-39／R22 來源動作入帳）** | **＝開機自啟的 Jim 本機服務，不是任何 agent 的殘留** | **證據（實跑）**：① 啟動資料夾內有 **`SmartPN Flask Server.lnk`**（2026-06-10）與 **`SmartPN Atlas Automation Watchdog.cmd`**（2026-05-13）；② 起始時刻 **08:22:57／08:23:02** ＝ 登入（`explorer.exe` **08:21:58**）後約 60 秒；③ 父進程 ＝ 已離場的登入 shell（pid 15888），**非 `claude.exe`**。★**所以它「無主」不是異常，是能歸因的**（R22：**能歸因的不是異常**）。★**別用 cmdline 模糊比對收殘留**——`python.*serve.py` 會**第一個殺掉它**（見 R26）|
| **⚠️ port 5000 已於 2026-07-21 被接管（中樞授權「限此項」；上兩列描述已超越）** | **本尊 5000 現＝`D:\smartpn-core-clean` 新碼（車 1d）**，非 atlas-core 舊碼 | **實得（D-51 本尊律 + D-38 實得回寫）**：接管前本尊由**舊工作區 `D:\smartpn-atlas-core`** 服務（開機 `SmartPN Flask Server.lnk` 原指該處 `start.bat`；`/api/health` 需登入＝舊碼）＝**正是 D-51 事故根因**。接管動作：停舊 watchdog/serve → 起 **core-clean serve.py + watchdog**（fresh 測試庫自動烙印 production 過守門）→ **`.lnk` 重指 `D:\smartpn-core-clean\flask_backend\start.bat`**（原目標備份桌面 `lnk_original_backup.txt`）。舊 atlas-core 81 MB 庫**留碟未刪**可回復。★**下棒辨機時：5000 不再是「atlas-core 零觸碰舊服務」，而是 core-clean 本尊**；仍**勿裸跑 `_deploy_129.py`（其 `DEFAULT_PORT=5000`）打到它**，演練照舊隔離 5799。★橫幅條件化後（裁1）**正式(production)設定不顯示橫幅**——本尊 5000 若烙印 production 則不顯示，屬正常。|

> ★**同路徑 ≠ 同東西**：`C:\smartpn-atlas-core` 在**機器 C（129）**上是**正式現場 repo**，
> 在**本機**是**停用的舊區**。**絕不可因為路徑一樣就套用另一台的結論。**

**★本機的工作排程器「派不動 `/it`（互動權杖）排程」（2026-07-24 實跑，R21 回寫義務）**

| 探針（機械，可複跑）| 實得 |
|---|---|
| 建一個 `/ru <本機使用者> /it` 的 schtask，`/tr` 指向一個只寫一行 log 的 .bat，然後 `schtasks /run` | **執行體一個字都沒跑**；`schtasks /query` → **`Status: Queued`**、`Last Result: 0`；等 20 秒仍無 log |
| 我的工作階段是不是互動階段 | **是**：`(Get-Process -Id $PID).SessionId` ＝ `explorer` 的 SessionId ＝ **13**；`Schedule` 服務 Running |

- **後果（會誤診的地方）**：D-48 更新鍵是**單一通道**——按下去只做 `schtasks /run` 觸發排程。
  在本機，觸發會**回 200 triggered 但排程永遠不跑** → 看起來像「更新鍵壞了」，實際是**本機派不動 /it**。
- **處置（本機演練一律照這條）**：`test_deploy_129_pack_drill.py` 開場先跑探針；派不動時，
  四劇本改用**排程 XML 裡那條命令列**（`nightly_update.bat`）直接跑，並把「**Windows 派工**」
  那一段**據實列為未驗項**（R6：測不出來就不要假裝測得出來）。
- **真 129 的條件不同**（ie5 本人就登入坐在那台上），故這是**本機環境限制、不是包的缺陷**；
  但也**不能拿本機的綠去宣稱 129 的派工可用**（R21：換環境視同未測）。

---

## 機器 B：`jim-Acer`（第 3 棒所在；**2026-07-17 夜 首次實測＝hostname `NB-Jim`**）

★**指紋列已於 2026-07-17 夜（本棒）在該機首次實跑補齊**（先前為第 3／4 棒 HANDOFF 轉錄、未在該機實測）。
下表「實得」欄為本機實跑值；`handoff.py` 辨機需要 `whoami`／`hostname` 命中本段，故補上。

| 探針（本棒實跑）| 實得 |
|---|---|
| `whoami` | **`nb-jim\jim`** |
| 帳號名（acct，辨機 matcher 用）| `jim` |
| `hostname` | **`NB-Jim`**（先前只有人稱「jim-Acer」，hostname 未記；本棒實測補上）|
| `%USERPROFILE%` | **`C:\Users\jim`** |
| 桌面 | 🟢 **`C:\Users\jim\Desktop` 存在**（與機器 A 相反，實測確認）|
| OneDrive | 🟢 `C:\Users\jim\OneDrive` 存在；`OneDrive\Desktop` **不存在**（真桌面＝`C:\Users\jim\Desktop`）|
| 磁碟 | `C:` ＋ `D:` 皆在 |

| 項 | 實得（2026-07-17 夜 本棒實測；未實測者標明）|
|---|---|
| **工作區** | **`D:\smartpn-core-clean`**（`main` 本棒開場落後 origin/main **32 commit** → 已 `--ff-only` 對齊 `28d83f1`；非 force、純本地）|
| **Python** | **3.14.6**，實體 ＝ `C:\Users\jim\AppData\Local\Programs\Python\Python314\python.exe`（**有 flask**，≠129 形態）|
| **詞庫** `ATLAS_LEAK_VOCAB` | 🟢 `D:\smartpn-secrets\leak_vocab.txt` — **279 詞**（`data_leak_gate.load_shoe_vocab()` 實得，非手寫）|
| **基準庫** `ATLAS_RECON_DIR` | 🟢 `D:\smartpn-secrets\real_db_for_recon\atlas.db` — **A0 驗身實跑 8/8 全綠 exit 0**；同目錄有 `baseline_expect.json` |
| **`D:\smartpn-secrets` 內容** | `real_db_for_recon`、`leak_vocab.txt`、`leak_vocab_baseline.txt`、`leak_vocab_me129.txt`、`candidate_fingerprints.md`、`deident_map_20260716.json`、`NIGHT_MASTER_PLAN_20260716.md` |
| **git identity（repo scope）** | `Claude Code <noreply@anthropic.com>`（與既有歷史一致）|
| **local `release` 分支** | **無**（只有 `origin/release`＝`3142f15`）|
| **port 5000** | 🟢 **空**（本機無自啟 `serve.py`／`watchdog`，與機器 A 相反——機器 A 有 Jim 開機自啟服務佔 5000）|
| **`C:\smartpn-atlas-core`** | 存在且含 `DO_NOT_USE.md` ＝ **停用舊區**（程式碼禁用，只讀其 DB／原始檔）|
| Google Drive | ❌ **無**（2026-07-16 記載：無 `G:\`、無 `GoogleDriveFS.exe`、`Y:`/`Z:` 是公司網芳非 Drive）→ 結果出口只走本機桌面 |
| **角色定位（2026-07-17 夜 本棒中樞裁）** | ★**非 r129 作業機**。r129 加固（`origin/r129-ops-hardening`／P-14）、deploy-pack、handoff.py(P-13) 皆在**機器 A（`user`）**發生並 push origin。**本機接手時：不得從規格重建（會分叉已稽核成果），全②類 hold，等中樞按排**（中樞分流 (b)）|
| **`test_deploy_129_drill.py` 執行方法學（2026-07-18 本棒實得）** | ★**只能前景獨佔跑**：它起 `serve.py` 子程序並用 `os._exit(0)` 自我重啟，**背景任務追蹤會誤殺整棵樹**（本棒實得三次 `killed`/`hang`）；**兩輪 drill 並跑會互殺**（＝R26／FINDING-B「環境不獨佔就別開始跑」）。**前景獨佔一次即 97/97**。fixture 用 env 覆寫：`ATLAS_FIXTURE_DB`（機器 B 無 me129 快照，用 recon `atlas.db`）/`ATLAS_SIM_PORT=5800`/`ATLAS_OLD_TREE_REPO=C:\smartpn-atlas-core`；且需 `ATLAS_DRILL=1` 才跑 |
| **`D:\smartpn-secrets\sandbox\me129_sandbox.db`** | 🔴 **不存在**（2026-07-31 A8-2 棒實得；`D:\smartpn-secrets` 下只有 `real_db_for_recon`／`a1_evidence`／`runner` 三個目錄）。**影響**：檔頭寫「環境：serve_sandbox_layout.py」的測試在本機**無法用預設路徑跑**——`test_sum_c2b_strict.py`（已於 A8-2 改吃 `SUMSTRICT_SRC` 環境變數，可指隔離複本）、`test_model_key_bianche.py`（**仍寫死**，且其 ③ 段需要「同鞋名異 Model」**真形狀**，recon 基材 `model` 列數 ＝ **0** → 該段整段不執行 ⇒ ④(a) 紅向**在本機無法複驗**）。★**不得捏造 Model 分組頂替**（＝系統自己對自己）|
| **recon 基材與 sandbox 庫的形狀差異（2026-07-31 A8-2 實得，會讓斷言假紅）** | ① `actual_operators=''`（空字串）格數 ＝ **0**（sandbox 有 41）→ 「抽掉 `_ie_num` 必崩 header 19」測不出來；② **無 header 161**；③ `model` 列數 **0**；④ 建庫時間早於 `interlock_cut` 欄 → 需先跑 `database.init_db()` 自癒，否則 `get_ie_cell_data` 整支 `ok:False`；⑤ `ie_stage` **140 列 0 核可** → `get_ie_sum` 一律回 0，須先 `is_approved=1` 才比得下去 |
| 已知事故 | **稽核 CLI（`claude.exe`）曾與該機 Windows 不相容** → `hub_audit.py` 起不動稽核員（fail-closed）。根因 ＝ native binary 套件 `@anthropic-ai\claude-code-win32-x64` 缺席；**已於該棒修復**（`claude --version` ＝ 2.1.212）。追認案 ＝ `PENDING_RELEASE` P-08 |

---

## 機器 C：`ME129`（正式現場；**任何動作皆屬②類，不得自行執行**）

★**本檔撰寫者從未登入過這台**。以下全為 HANDOFF／規格轉錄 ＋ R-129 演練所**假設並模擬**的形態。
**「模擬過」不等於「在 129 上測過」**（見 R21）。

| 項 | 記載／假設值 | 來源 |
|---|---|---|
| OS | **繁中 Windows（cp950）** | R7 的由來；坑1 |
| repo | **`C:\smartpn-atlas-core`**（＝現場正式 repo，**與機器 A 的同名路徑完全不同**）| `_deploy_129.py` `DEFAULT_REPO` |
| 服務 port | **5000** | `DEFAULT_PORT` |
| 啟動形態 | `flask_backend\start.bat` 用**裸 `python`** 起 `serve.py` | 舊樹 `16ccdff` 實讀 |
| Python | PATH 上的 `python`，**沒有 flask**（＝ deploy_129 帶 wheels 離線裝的理由）| R-129 模擬前提 |
| 更新目標 | **`release` 分支**（不追 main）；`release` ＝ `dd4ee0c`；`RELEASE_GATE.approved_commit` ＝ `dd4ee0c` | STATUS 第 5 批 |
| `last_good_commit` | `dbbf2cd` —— **129 尚未首按**，首按成功後才可晉升 | STATUS |
| 現場現值指紋 | **ie_process=10,347／actual-header=18／Σ=1920.18** | HANDOFF；★**不等於** fixture 的 10,295／18／1836.18 |
| 進場前服務狀態 | **port 5000 進場前就是死的**（既有故障，非本包造成）| `_deploy_129.py` 「安全態」定義的由來 |

---

## 開場第零步：辨機程序（照抄）

```cmd
whoami                         :: user → 機器 A ／ jim → 機器 B
echo %USERPROFILE%
dir /b D:\smartpn-secrets      :: 詞庫/基準庫在不在
git -C D:\smartpn-core-clean rev-parse --abbrev-ref HEAD
git -C D:\smartpn-core-clean fetch origin & git -C D:\smartpn-core-clean rev-list --left-right --count main...origin/main
```

★**最後一行不可省**（第 4 棒的教訓）：**「本地找不到」≠「不存在」**。
本地 clone 落後是**安靜的**——工作區看起來完全正常，只是少了 41 個 commit。
**查缺件一律先 `git fetch` 查 origin 再下結論。**
（第 5 棒同型實得：本地 `release` 落後 `origin/release` **27 個 commit**，
且**不含 `me129_first_update.py`** —— 差點讓 R-129 演練對著一份 129 永遠不會拿到的版本演。）


## ★ 回寫（2026-08-03，機器 B NB-Jim 實得；R21 台帳與實得矛盾即回寫）

| 項目 | 台帳原記 | 2026-08-03 實得 | 處置 |
|---|---|---|---|
| 啟動資料夾內容 | R26 記 `SmartPN Flask Server.lnk` ＋ `SmartPN Atlas Automation Watchdog.cmd` | 實得只有 `smartpn_auto_resume.bat`（另 `desktop.ini`） | 以實得為準 |
| `127.0.0.1:5000` 本尊服務 | R26 記 `serve.py`(pid 3956)＋`watchdog.py`(pid 16808) 開機自啟 | **不可達**（連線被拒）；`python.exe` pid 8112 跑 `serve.py` 但 :5000 不通 | 以實得為準；佔用 :5000 前須先確認 |
| `D:\smartpn-atlas-core` | `test_deploy_129_pack_drill.py` 預設 fixture 指這裡 | **不存在**（本機無此路徑） | fixture 改用 `ATLAS_FIXTURE_DB` 指隔離複本 |
| `C:\smartpn-atlas-core` | CLAUDE.md 記「舊血統，程式碼禁用（只讀其 DB）」 | 存在且含 `16ccdff`，可當演練的 `ATLAS_OLD_TREE_REPO`（只讀） | 台帳正確，補記其演練用途 |

## ★ 回寫（2026-08-05，機器 B NB-Jim 實得；R21 矛盾即回寫 ＋ R22 必須標明來源動作）

| 項目 | 台帳原記 | 2026-08-05 實得（命令輸出） | 歸因（R22）|
|---|---|---|---|
| `D:\smartpn-secrets\sandbox\me129_sandbox.db` | 🔴 **不存在**（2026-07-31 A8-2 棒實得，見機器 B 表）| 🟢 **存在**，`82,198,528` bytes，mtime **2026-08-04 17:45**；同目錄另有 `c007c_sandbox.db`（552,960 bytes，08-03 09:11）| **能歸因 → 不是異常**：台帳的「不存在」是 **07-31 當下為真**；該庫是 **08-04 由後續棒次建立**（mtime 落在 QA8/QA9 批次期間，且 `sandbox/` 目錄本身即 A8-2 之後才出現）。★**未標「漂移」**——R22：沒有證據支持「無主」就標漂移＝捏造歸因。**確切是哪一棒、哪一條命令建的，本輪未查到**，故記為「08-04 某棒建立，指令未考據」，**不是「原因未明」**（那是異常的標籤，本例有明確時間與批次脈絡）|
| `D:\smartpn-secrets` 目錄內容 | 07-31 記「只有 `real_db_for_recon`／`a1_evidence`／`runner` 三個目錄」| 實得 **`sandbox` 亦在**（共 4 個目錄 ＋ 檔案若干）| 同上 |

★**對測試的影響（這才是回寫的用處）**：機器 B 表第 118 列據「sandbox 不存在」推論
「`test_model_key_bianche.py` 在本機無法用預設路徑跑、④(a) 紅向本機無法複驗」——
**該推論的前提現已不成立**。本輪的前提斷言即直接跑在 `me129_sandbox.db` 上
（`mode=ro` + `PRAGMA query_only=ON`），成型/水蜘蛛四項數字**一次命中**。
★**但不得就此宣稱該測試已可跑**（R21：換環境視同未測）——**要跑才算**，本輪未跑該支。
