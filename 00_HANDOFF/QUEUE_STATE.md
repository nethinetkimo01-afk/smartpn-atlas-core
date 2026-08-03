# QUEUE_STATE — Q-A 隊列狀態（機器可讀 + 人可讀）

> **用途**：續跑機制的單一狀態源。每完成一項就更新這一份。
> **狀態標記**：`QUEUE_STATE=RUNNING` / `QUEUE_STATE=QUEUE_DONE`。
> 不是 `QUEUE_DONE` 就從「下一項」接著跑。

```
QUEUE_STATE=RUNNING
QUEUE_NAME=Q-A
NEXT_ITEM=5
BRANCH=mp-on-model-fill
RESUME_SHA=ecd9a41
WORKTREE=D:\smartpn-mp-model-wt
UPDATED=2026-08-03
```

---

## 接手點

| 項 | 實得 |
|---|---|
| 分支 | `mp-on-model-fill` |
| 本地 HEAD ＝ origin | `ecd9a41`（`git ls-remote origin refs/heads/mp-on-model-fill` 已複驗一致）|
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
| 5 | 看門狗帶正確 ATLAS_PORT，殺掉服務能自動拉回 | 🔴 **根因已定位，修復未做** | — | 見下節 |
| 6 | 129 模擬環境 a–h 全綠 → merge release → 產包 → 部署 5010 | ⬜ 未開始 | — | 1–5 任一紅不產包 |

---

## 第 5 項（看門狗）已定位的根因 —— 下一棒從這裡接

**問題**：安裝後接手的看門狗**沒有帶正確 `ATLAS_PORT`**，一律守 **5000**。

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

**還沒做的**（下一棒）：

- 修 `start.bat`：明確把 `ATLAS_PORT` 傳給 `serve.py` 與 `watchdog.py`
  （129 正式現場的正確值就是 5000；演練場則必須是 `SIM_PORT`）。
  ★不能只靠繼承 —— `start` 開的新 cmd 雖然會繼承，但**呼叫 start.bat 的人**
  （安裝鏈）目前沒有把 `ATLAS_PORT` 放進 env。
- 修 `watchdog.py::start_flask()`：起 `serve.py` 時**明確傳 `env`（含 ATLAS_PORT）**，
  不要只靠繼承 —— 現在「看門狗守 A、服務起在 B」這種錯配在結構上是可能的。
- 補**真紅向**：殺掉服務 → **不碰任何退路** → 斷言看門狗在 N 秒內把它拉回同一個 port，
  且 `watchdog_status.json` 的 `port` 等於演練場的 port（不是 5000）。
  e-2 現行的「退路」路徑要標成**退路**，不得再算「服務自己回來」的證據。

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

- **F-065~F-071 與 `GOLDEN_DATASET_v4.md` 不存在**：`git log --all` 掃過全部分支，
  地基檔最大 `F-064`、黃金數據集只到 `v2`。Q-C 的「照 F-069/F-070 寫結果表定版」
  目前沒有來源。
- **F-049 需正式失效**：其「裁斷段沒有生産目標欄」一句已被 Jim 2026-08-03 裁定與
  F-051 推翻，需中樞 append 一條記其失效。本機**不自行取 F 號**（中樞已在用
  F-065~F-071，取號會撞）。
- **`list_ie_models` 的段【理論人數】仍未含 post ops**（F-047 只修了
  `get_model_ie_sheet`）。本批已把段【實際人數】補成含 post，理論人數那一半未動。
- **`app.py:2668` unassign 路由寫成 `'\api\ie\<int:header_id>/unassign'`**（反斜線）
  → 實際路徑是 `"\x07pi\x07e…"`，**取消分派端點不可達**。未動。
- **editor 對未分派給自己的 Model 仍存得進去**（實測 `data-mine=0` 但存檔成功）——
  後端 `_require_editplus` 不檢查分派，與 F-032「只能編輯派給自己的」有落差。未動。
- **編製表路徑 `database.py` 另一支同名 `zone_theory()` 不含 post**（F-050，編製表
  上線第一號阻斷項）。編製表暫緩，未動。

---

## 自動續跑現況（實查，不假裝有）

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
