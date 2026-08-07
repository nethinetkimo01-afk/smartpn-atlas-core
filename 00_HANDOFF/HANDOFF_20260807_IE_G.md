# HANDOFF 2026-08-07 G（IE 線）—— 依 F-089 第 4 條九欄模板

> 接續 `HANDOFF_20260807_IE_F.md`。★**第零步（辨機＋獨佔）每次換場都要重做，不得沿用本檔。**
> ★**本檔所有 sha 都別信**，接手時當場 `rev-parse HEAD` vs `ls-remote` 對（R25）。
> 本棒任務單一：**dump 系統現有結構的完整清單，只查不改**。做完即停。

## ① 接手點 sha

| 項 | 值 |
|---|---|
| 入口 | `298bace`（`rev-parse HEAD` == `ls-remote origin/mp-on-model-fill`，當場對出）|
| **出口** | **`baacefc`**（push 後 `ls-remote` 複驗逐字元一致）|
| 本 session commit | `baacefc`（dump 產出）→ 本交接單另一顆 |
| origin/main ／ origin/release | `3ae6e70` ／ `eafb4c8` |

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt` ／ 機器 **B（NB-JIM，`nb-jim\jim`，`C:\Users\jim`）**
★`C:\smartpn-atlas-core` 有 `DO_NOT_USE.md`（1504 bytes，2026-07-16）→ **全程未碰**。

★**獨佔實得（R26 三道判準）**：我的 `claude.exe` ＝ **10840**
（父鏈 `powershell 1380 → claude 10840 → cmd 18524 → explorer 19308`）。
**同時另有兩支活的**：`14816`（08:48 起，編制表線）／`10468`（11:20 起）。
兩者皆**無子進程、全 22 個 worktree 皆無 `locked` 檔**；
二次取樣（14:14:19 → 14:20:10）transcript **size/mtime 完全未變**（13:48:18／13:26:05）。
★**我未碰它們**（R26 禁止自行裁「可以殺」），本輪任務為唯讀故無衝突風險。

## ③ 環境變數（本棒實跑）

```cmd
set ATLAS_DB=D:\smartpn-secrets\struct_dump\struct_129.db
set ATLAS_DB_KIND=test
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set PYTHONIOENCODING=utf-8
```

## ④ 跑法（可重跑，死規則 1）

```cmd
:: 1) 備 129 真形狀隔離複本（來源零寫入：mode=ro + sqlite backup API）
::    來源 D:\smartpn-secrets\sandbox\me129_sandbox.db → D:\smartpn-secrets\struct_dump\struct_129.db
:: 2) 跑 dump
python tools\dump_ie_sys_struct.py --out 00_HANDOFF\IE_SYS_STRUCT.csv
```

## ⑤ 已完成與實得

**產出**：`00_HANDOFF/IE_SYS_STRUCT.csv`（53,236 B，**364 列**，六欄
`分頁,分區,欄序,欄位名,性質,來源或公式`）＋ `IE_SYS_STRUCT.csv.meta.txt`（掃描來源）
＋ `tools/dump_ie_sys_struct.py`（14,465 B）。副本已放 `C:\Users\jim\Desktop\dump_給中樞\`
（三檔逐位元複驗與 repo 內一致：`7EADD029…`／`702DF7E7…`／`643C4F49…`）。

**掃描來源（死規則 2）**：庫 ＝ `D:\smartpn-secrets\struct_dump\struct_129.db`
（82,198,528 B；來源 `me129_sandbox.db` 零寫入實證 mtime/size 前後一致），
時間 **2026-08-07 14:18:44**（本機時鐘）。

★**一格都不由 dump 程式寫死**：

| 欄 | 來源 |
|---|---|
| 分頁 | `database.IE_SEGMENTS` → 實得 `cutting/stitching/assembly/stf` |
| 分區① | 真庫 `SELECT DISTINCT segment,zone FROM ie_process` → **22 組** |
| 分區② | 硬編 `CUTTING_ZONES_SPEC`／`CUTTING_ZONE_TYPE`／`ZONES_FALLBACK`／`WATER_SPIDER` → **22 組** |
| 欄位 | 呼叫產品碼 `database.get_zone_cols(segment, zone)` |
| post | `post_fields_of(CUTTING_ZONE_TYPE[zone])` 展開，每組三欄 |
| 性質 | 解析 `ie_model_edit.html` 的 `COL_META(k)`／`DER_CLASS`／datalist 接線 |
| 公式 | `inspect.getsource()` 取 `ie_row_derive`／`row_std`／`zone_rollup`，先用 `ast` 剝 docstring 再濾 `#` → **抓到的一定是算式不是註解** |

**實得摘要（程式吐的，非人工整理）**：

| 項 | 實得 |
|---|---|
| 分區數 | cutting **10**／stitching **5**／assembly **4**／stf **5** |
| 性質分佈 | 手工 **212**・公式 **131**・下拉 **20**・空 **1** |
| 空的那 1 列 | `cutting/_summary` —— `get_zone_cols` 回 `None`（D-1 fail-loud）→ **照實留空，不猜** |
| 下拉 | 只有 `equipment_type` 一欄，來源 `machine_type.name_zh`（`/api/machine_types`）|
| post 欄群 | 展開 **78 列**（裁斷機 36／EMMA 30／YINGHUI 12）|
| 只在真庫、硬編沒有 | `assembly/成型`、`cutting/_summary` |
| 只在硬編、真庫 0 列 | `cutting/移印`、`stitching/折边` |
| 公式樣本 | `theory_operators = st / (3600.0 / _coerce_eolr(eolr))`；`production_target = 3600.0 / float(st)`；`row_std` 三分支含 `3600.0 / cph / lay * qty * 1.0 / il` |

**死規則 4 複驗**：`git status --porcelain -- '*.py' '*.html' '*.js'`
→ 實得**只有** `?? tools/dump_ie_sys_struct.py` 一行。

**閘門**：`data_leak_gate` **5/5 ALL GREEN exit 0**（掃 3 個新 blob）。

## ⑥ 未完成

本棒任務單一且已完成，**未動 `HANDOFF_20260807_IE_F.md` ⑥ 所列的任何一項**
（S1-1 鞋名／S1-2 MP／S1-3 插入刪除拖拉／S1-4 逐函式對照／S1-5 post 徽章漂移
／那份「填滿的 IE 表」）。★**根因位置全部已在 F 檔，下一棒不要重考古。**

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| ★桌面已有**另一份** dump | `C:\Users\jim\Desktop\dump_給中樞\` 內有 **12:24 產出的四份**（`IE_SYS_DUMP.csv` 181 列等，已 commit `b97642b`，在 origin 上），由另一個視窗做的，用 `settrace` 抓真的執行到的公式行。★**兩份不重複**，機械測試為憑：那份涵蓋 **19 個分區、只有真庫來源**，`移印`／`折边` **命中 0**；本份各有 5／8 列 —— 本份補上的正是第②來源。**本棒未覆蓋既有檔，兩份併存。** |
| ★`interlock_cut`（連刀）**不是下拉** | 依中樞給的判定規則（有 select 或二層選單→下拉）機械掃描：`ie_model_edit.html` 內**無** select／datalist 接到這一欄 → CSV 記為**手工**。★這與「填表令」的「連刀用下拉真的選」對不上。**本棒只據實記錄，不下判定**（中樞明令不要「判定」）。 |
| ★`cutting/_summary` | 真庫有 2 列，`get_zone_cols` 回 `None` → CSV 該列欄位名與性質**留空**。 |
| 那 5 張未追蹤截圖 | `351_f073`／`351_f104`／`352_f073`／`352_f104`／`353_f073` 仍未追蹤 → ★**全程不得 `git add -A`** |
| 本棒未製造任何新的未解紅 | 只查不改；origin 未被污染 |

## ⑧ 待裁 → `PENDING_RULINGS.md`

| 項 | 狀態 |
|---|---|
| **`QUEUE_DONE.flag` 要不要重建** | 🔴 **仍待 Jim 裁**（沿用 F 檔⑧）。目前 flag **不存在**、無 relay 在跑 |
| 兩份 dump 要不要合併 | 待裁：`IE_SYS_DUMP.csv`（9 欄／19 分區／settrace 公式）vs `IE_SYS_STRUCT.csv`（6 欄／24 分區／兩來源）。**內容互補、欄位定義不同**，本棒不自行合併 |
| `interlock_cut` 該不該是下拉 | 待裁（見⑦）|
| PR-109 ／ `D-CUTOVER-01` | 沿用 F 檔⑧，本棒未動 |

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（★父進程鏈判自己 PID；本機常有多個 claude 視窗，本輪實得三個）
:: 2) 當場對接手點（★不要用 C:\smartpn-atlas-core）
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
```

**然後看 `HANDOFF_20260807_IE_F.md` ⑥／⑦** —— 那裡有 S1-1〜S1-5 的根因（已定到行）
與「填滿的 IE 表」的備料坑。**本棒只交結構清單，那些一項都沒動。**
