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
| — | `GOLDEN_DATASET.xlsx` | **不是 Jim 原檔**，是中樞造的唯一黃金數據集 | — | — | — | ⚠️ 在 `D:\smartpn-core-clean\00_HANDOFF\`，**未受追蹤**（列此僅為避免下一棒把它誤當原檔）|

**合計：Jim 原檔 5 份，進 repo 的 0 份。**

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
