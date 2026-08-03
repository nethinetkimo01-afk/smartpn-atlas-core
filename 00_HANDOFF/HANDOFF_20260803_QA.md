# HANDOFF 2026-08-03 — Q-A 第 1～5 項（129 上線）

**接手點**：branch `mp-on-model-fill` @ `70d1049`（已 push，`git ls-remote` 複驗一致）。
**下一項**：**Q-A 第 6 項**（129 a–h → merge release → 產包 → 部署 5010）。
**隊列狀態單一來源**：`00_HANDOFF/QUEUE_STATE.md`（做到第幾項／環境變數／接手點 sha 都在那）。

---

## 零、第零步實得（每次換場都要重做，不可沿用本檔）

- **辨機**：`hostname`→`NB-Jim`；`whoami`→`nb-jim\jim`；Win 10.0.26200
- **獨佔檢查**（三道機械證據，缺一不可）：
  ① 父進程鏈判自己：`powershell 7164 → claude.exe 14468 → cmd.exe 5952 → explorer.exe 19308`
     → **本 session ＝ 14468**
  ② `refs/heads/mp-on-model-fill` mtime `15:07:22`，接手時已靜止 15 分
  ③ 工作樹二次取樣（15:21:51 / 15:22:13）**完全相同**；另一顆 `claude.exe 6928`
     CPU 100 秒僅 +0.015s、子進程 0 個 → **已停工（idle 分頁，非在飛）**
- **工作區**：`D:\smartpn-mp-model-wt`（worktree，主庫 `D:\smartpn-core-clean`）

---

## 一、本批做完的五項（全部 commit + push + ls-remote 複驗）

| # | 事 | 結果 | commit |
|---|---|---|---|
| 1 | c-2c 新建 Model 掛得上第一個 ART（含 F-064 bit 比對）| 20 綠 / 0 紅 | `50222b2` |
| 2 | ★129 既有資料可見性（隔離複本逐格對舊值）| 14 綠 / 0 紅 | `50222b2` |
| 3 | post 欄群補【實際人數】欄（M032）| 19 綠 / 0 紅 | `1b5b0fa` |
| 4 | 生産目標改取值欄（F-051 讀排程表）| 26 綠 / 0 紅 | `ecd9a41` |
| 5 | 看門狗帶正確 ATLAS_PORT ＋ 殺掉服務自動拉回 | 13 綠 / 0 紅 | `70d1049` |

細節（根因、修法、紅向、oracle 更新）逐項寫在各 commit message 裡，**不在此重複**。
`QUEUE_STATE.md` 有第 5 項的完整根因與紅向紀錄。

### 各項的紅向都實跑過（不是紙上）

| 項 | 抽掉什麼 | 實得轉紅 |
|---|---|---|
| 1 | `ctx-addart` 改回吃 `hids[0]` | 4 紅（掛不上第一/第二個 ART、分派 405、未標分派）|
| 2 | 抽掉 F-064 首個 ART 內容導入 | 3 紅 |
| 2 | 抽掉導入時的型別收斂 | 導入 578 列但畫面 0 列（API 500），2 紅 |
| 3 | 抽掉 post 實際人數的前後端加總 | 3 紅，實得掉回 `2`（只算本體那一道）|
| 4 | 把 `recalc()` 的 `3600/st` 放回去 | 6 紅，實得 `100`／`200` |
| 5 | 抽掉 `start.bat` 的 ATLAS_PORT 傳遞 | W-6a 紅 |
| 5 | 讓看門狗把服務起在 `PORT+1` | 3 紅，狀態檔 `giving_up` |

還原後全部復綠，`ie_list.html` sha256 復原 `D87527A1…47AD52`，紅向殘留掃描 0 命中。

---

## 二、零回歸現況（本批動完，全部重跑過）

```
test_c2c_new_model_first_art.py   20 綠   test_f047_post_ops_in_zone.py    25 綠
test_c2c_legacy_data_visible.py   14 綠   test_f047_correctness_gate.py    42 綠
test_m032_post_actual.py          19 綠   test_f047_editor_manual_input.py 79 綠
test_f051_production_target.py    26 綠   test_c007c_system_flow.py        25 綠
test_watchdog_autorevive.py       13 綠   test_foundation_lock_audit.py    F-024 綠
```

★`correctness_gate` 40→42、`editor_manual_input` 70→79 是**本批新增斷言**造成的條數變動，
不是既有斷言被拆掉。欄數期望值三次同步更新（22→28→29 等），
**每一次都是預期內更新、不是把斷言放寬** —— 理由逐條寫在測試碼註解與 commit message。

---

## 三、★下一棒直接接第 6 項（129 a–h → 產包）

跑法環境變數（硬編預設在本機是錯的）：

```cmd
set ATLAS_DRILL=1
set ATLAS_FIXTURE_DB=C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db
set ATLAS_OLD_TREE_REPO=C:\smartpn-atlas-core
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```

★`test_129_scenario_bf.py` **不可與 pack drill 同時跑**（共用鏡像現場與 port 5797）。
★`test_deploy_129_pack_drill.py` 舊 73/73 已因碼改而作廢，**需重跑**。
★**e-2 要改口徑**：它現行有「等不到看門狗就走退路」的分支，而退路成功也判綠。
  第 5 項已證明看門狗路徑會通 → e-2 應改成**先驗看門狗**，退路只在看門狗失效時走，
  且走了退路就**不得**算「服務自己回來」的證據。
★放行條件（Jim 定，不得放寬）：Q-A 1–5 全綠 ＋ a–h 全綠 ＋ **截圖交出**，才產包。
  任一紅不產包、不通知 Jim。截圖沒交也不產包。
★**重出截圖**：post 三欄與生産目標欄都改了版面，舊截圖已過期，要重出存
  `00_HANDOFF/screenshots/`。

---

## 四、★現場殘骸（未清，等 Jim 裁示；碰的是正式 port）

上一棒演練留下的兩顆進程**現在還在跑**，佔著 **5000（Jim 本尊 port）**：

```
PID=1488 python.exe  D:\atlas_psim129\smartpn-atlas-core\flask_backend\serve.py    (0.0.0.0:5000)
PID=1608 python.exe  D:\atlas_psim129\smartpn-atlas-core\flask_backend\watchdog.py
父 PID 18760（start.bat 的 cmd）已離場
```

∴ Jim 的 5000 現在聽的是**演練場**的服務，而且有看門狗守著會一直拉回來。
★要清必須**先殺 watchdog(1608) 再殺 serve(1488)**，否則看門狗立刻把它拉回。
★**未自行處置** —— 碰 5000 是碰正式 port。

另有 `:5010 → PID 17004`、`:5797 → PID 19124` 也是演練殘留。

---

## 五、待中樞裁 / 未修（不得當成已解決）

1. **F-065~F-071 與 `GOLDEN_DATASET_v4.md` 不存在**：`git log --all` 掃過全部分支，
   地基檔最大 `F-064`、黃金數據集只到 `v2`。Q-C「照 F-069/F-070 寫結果表定版」**沒有來源**。
2. **F-049 需正式失效**：其「裁斷段沒有生産目標欄」一句已被 Jim 2026-08-03 裁定與 F-051 推翻
   （理由是「＝3600÷標時，對刀數公式無意義」，而 F-051 已改判為排程表取值 → 理由消失）。
   需中樞 append 一條記其失效。**本機不自行取 F 號**（中樞已在用 F-065~F-071，取號會撞）。
3. **`list_ie_models` 的段【理論人數】仍未含 post ops**（F-047 只修了 `get_model_ie_sheet`）。
   本批已把段【實際人數】補成含 post，理論人數那一半未動（不在第 3 項範圍）。
4. **`app.py:2668` unassign 路由寫成 `'\api\ie\<int:header_id>/unassign'`**（反斜線）
   → 實際路徑是 `"\x07pi\x07e…"`，**取消分派端點不可達**。未動。
5. **editor 對未分派給自己的 Model 仍存得進去**（實測 `data-mine=0` 但存檔成功）
   —— 後端 `_require_editplus` 不檢查分派，與 F-032「只能編輯派給自己的」有落差。未動。
6. **編製表路徑另一支同名 `zone_theory()` 不含 post**（F-050，編製表上線第一號阻斷項）。
   編製表暫緩，未動。
7. **129 現場 `ds04_orders` 1454 筆、`per_hour_output` 有值 0 列**（實查）
   → 上線首日每一格生産目標都會是「—」。與 Jim 定的口徑一致，但要讓現場知道。

---

## 六、自動續跑（實查結論：**目前沒有，不假裝有**）

- `SMARTPN_AUTO_RUN` 每日 07:30 → `auto_run_daily.bat` → `python auto_run.py --push`
  （workdir `D:\smartpn-core-clean`）。它**只**重生 `CURRENT_STATE.md` 的 FACTS 段
  並推 `00_HANDOFF/*.md` 到 main，**不讀隊列、不叫 claude、不跑測試**。
- 真正的續跑器 `D:\smartpn-secrets\runner\auto_resume.bat`（D-55 quota 自癒）
  **沒有任何排程觸發器**（實測命中數 0），只能人工啟動；
  最後一次 2026-08-01 04:45 `STOP: max progress rounds reached (24); queue NOT done`。
- 既有隊列狀態只有 `D:\smartpn-secrets\QUEUE_DONE.flag`（不存在），**只有一個 bit**。
- 本批已建 `00_HANDOFF/QUEUE_STATE.md` 當狀態源，
  但**把它接上 auto_run 需要動 `auto_run.py` 或加排程 —— Jim 令「只查不改」，故未動。**
