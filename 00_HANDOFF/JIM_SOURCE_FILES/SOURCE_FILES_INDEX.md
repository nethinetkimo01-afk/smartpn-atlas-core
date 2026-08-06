# SOURCE_FILES_INDEX —— Jim 原檔收檔清單（F-097）

> **F-097（Jim 2026-08-05）**：Jim 上傳的任何真檔，**中樞收到當輪**就要
> ① 自己讀完並把結構抄成規格條目 ② **立刻叫 code 收進 `JIM_SOURCE_FILES/` 並 commit**。
> **兩件都做完才算收到。只做①等於沒收到。**
>
> **本檔是②那一半的帳。** 每一列：`檔名｜用途｜收到日期｜commit sha｜中樞已讀否｜實得狀態`。
>
> ★**往後任何 Jim 給的檔，一律先進本資料夾 + commit，才開始用。**
>
> ★**去識別化（D-55 附裁）**：檔名含真鞋型名／ART 料號者，本檔一律用**代號**；
> 真檔名存 repo 外 `D:\smartpn-secrets\gov_sanitize_map.txt`。
> *理由*：ART 料號樣式（2 碼英文＋4 碼數字）會被 `data_leak_gate` L1 判紅擋下 push——
> **把真檔名寫進治理檔，等於用治理檔洩漏一次**（D-55 就是這樣來的）。

---

## ★零、開帳當下的實得（機械枚舉，2026-08-05）

**建本檔之前先查了一次「到底哪些原檔真的進過 repo」，結果與帳上的說法不同，據實記：**

```
$ git log --all --pretty=format:"" --name-only --diff-filter=A -- "*.xlsx" "*.xls" | grep -c "\.xls"
0                       ← ★全歷史、所有分支，**從來沒有任何 xlsx/xls 進過 git**

$ git ls-files | grep "\.xlsx$"
(無輸出)                 ← 目前也沒有任何受追蹤的 xlsx

$ git ls-files | grep JIM_SOURCE_FILES
(無輸出)                 ← 本資料夾**本次才建立**

$ Get-ChildItem D:\smartpn-secrets -Include *.xlsx,*.xls,*.csv -Recurse
(無輸出)                 ← repo 外的機密資產區也沒有任何原檔

$ Test-Path D:\smartpn-mp-model-wt\data\source_files\IE_xlsx        → False
$ Test-Path D:\smartpn-mp-model-wt\data\source_files\IE_xlsx_Jun    → False
                          ← `.gitignore` 第 9-11 行指名要排除的兩個路徑**根本不存在**
```

★**與指令裡「現有檔全部登錄（六月/八月排程表、工具表）」這句話不符**：
本機與 git 全歷史都找不到那幾份檔。
依 D-37（前提被推翻即停下回報）與 R22（禁止無證據就標「漂移」），
**本檔不替它們捏造 commit sha**，一律標 `未進 repo（實查 0 命中）`，
並在下表註明「帳上記為已收」——**哪一邊對，需要 Jim 或中樞一句話**。

★**唯一在本機找到、與本專案有關的 xlsx**：
`D:\smartpn-core-clean\00_HANDOFF\GOLDEN_DATASET.xlsx`（2026-08-04，27,933 bytes）
—— 但 `git ls-files` 判定它 **未受追蹤**（它是黃金數據集，不是 Jim 原檔，另列於下表末）。

---

## 一、收檔清單

| # | 檔名（代號）| 用途 | Jim 給的日期 | commit sha | 中樞已讀 | **實得狀態** |
|---|---|---|---|---|---|---|
| 1 | **`SRC-IE-01`**（IE 表原檔，單一鞋型完整 IE；真檔名含 ART 料號 → 見 repo 外對照表）| IE 表逐欄規格的**原型**：欄名、公式、分區、post 欄群 | 2026-07（中樞讀過）| — | ✅ 已讀 | 🔴 **未進 repo，且原檔已遺失** → **待 Jim 重傳** |
| 2 | **`2026年8月份廠務組織編制.xlsx`** | 編制表母本（單位別、效率層、上區塊七欄的來源）| **2026-08-04** | — | ✅ 已讀 | 🔴 **未進 repo**。檔在中樞機，中樞機的 `/mnt/user-data/` 換視窗即消失 → **待 Jim 放進 Acer** |
| 3 | 六月排程表 | DS-04 排程來源（每日排量／完成日期推導）| 2026-06（帳上）| — | ✅ 已讀（帳上）| 🔴 **未進 repo（實查 0 命中）**。★帳上記為「已做②」，與實得不符 |
| 4 | 八月排程表 | 同上，八月版 | 2026-08（帳上）| — | ✅ 已讀（帳上）| 🔴 **未進 repo（實查 0 命中）**。★同上 |
| 5 | 工具表 | 工時評估／報價效率／目標效率的自動計算欄原型（R16 引它）| 帳上未載明 | — | ✅ 已讀（帳上）| 🔴 **未進 repo（實查 0 命中）**。★同上 |
| — | `GOLDEN_DATASET.xlsx` | **不是 Jim 原檔**，是中樞造的唯一黃金數據集 | — | `<Z0>` | — | ✅ 已隨 2026-08-05 的 `SmartPN_00_HANDOFF.zip` 收進 `00_HANDOFF/`（不在本資料夾）|

---

## 一之二、2026-08-05 第二次收檔（Jim 令「16 小時作戰・第零步」）

| # | 檔名 | 用途 | Jim 給的日期 | commit sha | **實得狀態** |
|---|---|---|---|---|---|
| 6 | `2026年8月份廠務组织編制.xlsx`（3,621,310 bytes）| 八月編制表母本 | 2026-08-03（在 Acer 桌面）| `<Z0>` | ✅ **已收**（同時備份至 `D:\smartpn-secrets\JIM_SOURCE_FILES\`）|
| 7 | `廠務編制表_2026-06.xlsx`（27,639 bytes）| 六月編制表 | 2026-08-05 07:52（在 Acer 下載匣）| `<Z0>` | ✅ **已收**（同備份）|
| 8 | **六份真實 IE 表 xlsx** | IE 表逐欄規格原型（＝上表 SRC-IE-01 要的東西）| — | — | 🔴 **本機找不到** → 見下 |
| 9 | **八月排程表** | DS-04 排程來源 | — | — | 🔴 **本機找不到** → 見下 |

### ★第 8、9 項的實查輸出（不是「沒看到」，是**掃過了**）

```
$ Get-ChildItem C:\Users\jim -Recurse -Include *.xlsx,*.xls -Force `
    | ? { $_.LastWriteTime -gt '2026-08-01' -and $_.FullName -notmatch 'AppData\\Local\\Microsoft|INetCache|\$RECYCLE' }

實得（排除本次 zip 解出的暫存與程式產生的 temp 檔後）只有兩個：
  C:\Users\jim\Desktop\2026年8月份廠務组织編制.xlsx     3,621,310   08-03 15:45
  C:\Users\jim\Downloads\廠務編制表_2026-06.xlsx          27,639   08-05 07:52

$ Get-ChildItem D:\ -Recurse -Include *.xlsx,*.xls -Force   → 2026-08 之後 0 個（D:\save 全是 2025 年的舊備份）
```

∴ **六份 IE 表與八月排程表沒有到達這台機器**（可能還在中樞機、或還沒下載）。
**待 Jim 放進 Acer 的任一資料夾**（下載匣或桌面皆可，找得到就會自動收）。

---

**合計：Jim 原檔 9 份；本輪收到本機的 2 份，仍缺 7 份（含最關鍵的 IE 表原檔）。**

---

## ★★一之三、2026-08-05 實測：**五份 xlsx 全部含真實生產資料，而 leak gate 讀不到它們**

**怎麼發現的**：F-097 要求原檔進 repo，我先 commit 再跑 gate（既有流程）。
gate 判 **4/4 綠**。但 gate 的 L1/L2 是**逐 blob 讀文字**，
而 `.xlsx` 是**壓縮二進位** —— 它結構上看不到裡面的字。
∴ 那個綠燈是**假綠**，不是「這些檔安全」。

**於是自己拆開 xlsx 的 XML 直接掃**（用 gate 自己的 `ART_RE` 與同一份詞庫）：

| 檔案 | bytes | ART 料號命中 | 真鞋名命中 |
|---|---|---|---|
| `2026年8月份廠務组织編制.xlsx` | 3,621,310 | **19,589** | **186** |
| `廠務編制表_2026-06.xlsx` | 27,639 | 323 | 89 |
| `GOLDEN_DATASET.xlsx`（★中樞的「唯一黃金數據集」）| 27,933 | 8 | 4 |
| `1A單位_完整編製表模擬.xlsx` | 28,563 | 6 | 4 |
| `archive/黃金模擬數據_整套跑通.xlsx` | 27,933 | 8 | 4 |

★**連「黃金模擬數據」都含真鞋名與真 ART** —— 它本應是合成資料。

**處置（依 D-01「真實生產資料永不進 git」，不因 gate 給綠就放行）**：
**五份全部移出 repo**，改放 `D:\smartpn-secrets\JIM_SOURCE_FILES\`（機器層永久保存）。
本檔改為**指向 repo 外**的索引 —— F-097 要的「下一棒拿得到」由本檔＋該路徑滿足。

| 檔案 | repo 內 | repo 外位置 |
|---|---|---|
| 全部五份 | ❌ 不進 git | `D:\smartpn-secrets\JIM_SOURCE_FILES\` |

★**已列 `PENDING_RULINGS.md` PR-113 待裁**：
F-097（原檔進 repo）與 D-01（真資料永不進 git）在 xlsx 這一類上**直接衝突**，
且 **leak gate 對二進位是盲的**（這本身就是閘門缺口，屬②類，本線不自行修閘門）。

---

## 二、缺檔登錄（Jim 令第 3 點）

### 🔴 SRC-IE-01 —— IE 表原檔，**待 Jim 重傳**

- **是什麼**：一份完整的單一鞋型 IE 表（裁斷／針車／成型／STF 全段）。
- **為什麼非它不可**：IE 表的**欄名、公式原文、精度、分區結構**目前散在程式碼與各版交接單裡，
  **沒有一份可對照的原始規格**。G-4【一】要求「每一個欄位：名稱｜取值來源｜手工 or 公式｜公式原文｜精度」，
  沒有原檔就只能從實作反推——而**從實作反推規格，等於用答案驗答案**。
- **狀態**：中樞 2026-07 讀過，**未執行②**，該視窗關閉後檔案消失（F-097 的由來實例）。
- **可接受的替代**：任一份完整 IE 表皆可，不必是原來那一份。
- ★**收到後的第一個動作**：放進本資料夾 → `git add` → **`data_leak_gate` 判 exit 0** → commit → 回填本表 sha。
  ★**注意**：IE 原檔含真鞋名／ART → **leak gate 會判紅**。
  收檔流程需先確認：是要**去識別化副本進 repo、原檔進 `D:\smartpn-secrets\`**（R1 的既有規矩），
  還是中樞另有裁定。**本線不自行決定，已列 `PENDING_RULINGS.md` PR-111。**

---

## 三、往後的收檔流程（F-097 的②，機械步驟）

```
1. 檔放到 00_HANDOFF/JIM_SOURCE_FILES/
2. git add 00_HANDOFF/JIM_SOURCE_FILES/<檔名>
3. python data_leak_gate.py     ← **獨立跑、獨立判 exit code，不與 push 同行**（D-LEAK-01）
4. exit 0 才 git commit；非 0 → 依 R1：原檔改放 D:\smartpn-secrets\，repo 只留去識別化引用版
5. git push → git ls-remote 對帳 sha
6. 回填本表的 `commit sha` 欄
```

★**「只做①等於沒收到」的機械判準**：本表該列的 `commit sha` 欄是空的 ＝ **沒收到**。
不看誰說讀過了。

---

## 四、2026-08-06 收檔登錄（`SmartPN_00_HANDOFF (1).zip`）

**來源包**：`C:\Users\jim\Downloads\SmartPN_00_HANDOFF (1).zip`（228,892 bytes，mtime **2026-08-06 07:39**）
**處置**：★**xlsx 一個都沒進 repo**（中樞裁定：leak gate 已證 xlsx 假綠）。
全部歸 **`D:\smartpn-secrets\JIM_SOURCE_FILES\`**（repo 外，R1）。

| 檔名 | bytes | sha256(前16) | 狀態 |
|---|---|---|---|
| `1A單位_完整編製表模擬.xlsx` | 28,563 | `b096df866e2416af` | **早已在該處且逐位元相同** → 未重放 |
| `GOLDEN_DATASET.xlsx` | 27,933 | `cf8d54170e2df671` | **早已在該處且逐位元相同** → 未重放 |
| `IE表_完整模擬_12分頁.xlsx` | 29,598 | `e3bfdf7a0b994633` | ★**新檔，已複製**（來源與目的 sha256 複驗一致）|
| `archive/黃金模擬數據_整套跑通.xlsx` | 27,933 | `cf8d54170e2df671` | **早已在該處且逐位元相同** → 未重放 |

★**中樞指令說「三份 xlsx」，機械枚舉（`find . -iname "*.xls*"`）實得 4 個** ——
多出來的是 `archive/黃金模擬數據_整套跑通.xlsx`。**四個全部處置，未漏。**

★**附帶實得（D-42 重複，登錄未處置）**：
`GOLDEN_DATASET.xlsx` 與 `黃金模擬數據_整套跑通.xlsx` 的 **sha256 完全相同（`cf8d54170e2df671`）**
—— **同一份檔兩個名字**。要不要收斂成一份，待中樞裁。

★**本表的 `commit sha` 欄對這四筆一律留空且將永遠留空**：
它們**不在 repo 裡**（R1：真庫/原檔一律 repo 外，靠環境變數指路）。
∴ 對這四筆而言，「有沒有收到」的判準**不是 commit sha，而是
`D:\smartpn-secrets\JIM_SOURCE_FILES\` 下的 sha256 與上表相符**。
