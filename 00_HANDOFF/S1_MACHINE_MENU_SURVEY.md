# S1 機台二層選單 —— 第 1 步【實查現況】（2026-08-05）

> Jim 令：「現況（7/22 記錄，**需先實查是否仍然如此**）」。
> 本檔就是那次實查。**每一列都附取得方式**；沒查到的標「未查」，不填猜測。
> ★**本檔只查不改**：S1 的第 2 步（修）在盲區稽核產出盲區清單之後才做（Jim 2026-08-05 令）。

---

## 零、先講結論（與 7/22 記錄的三個症狀逐條對照）

| 7/22 記錄的症狀 | 現行實作實得 | 判定 |
|---|---|---|
| 點「標準時間」欄卻彈出設備種類第二層清單 | `standard_time` 的渲染分支**完全不產生任何 select**（見 §3） | **現行不成立** |
| 清單浮在畫面右上角壓住其它內容 | 二層選單是**儲存格內的兩個原生 `<select>`**，**沒有任何自訂彈出層**；選項清單由瀏覽器錨定在 select 上（見 §3） | **現行結構上不成立** |
| 選單未錨定於所屬儲存格 | 兩個 `<select>` 直接寫在該欄的 `<td>` 內（`padding:0`），**就是錨定在儲存格裡** | **現行不成立** |

★**但實查同時抓到一個 7/22 記錄裡沒有、而且更嚴重的問題** —— 見 §4：
**新的 Model 版編輯頁根本沒有接上這個元件。**

---

## 一、字典來源表

| 項 | 實得 | 取得方式 |
|---|---|---|
| 表 | `machine_type`（**M020**）| `flask_backend/migrate.py` migration id `M020` |
| DDL | `id / segment / seq / name_zh / name_vi`，**`UNIQUE(segment, name_zh, name_vi)`** | `grep -A10 "CREATE TABLE IF NOT EXISTS machine_type"` |
| 唯一真相常數 | `migrate.MACHINE_TYPE_SEED`（表的 seed 與「永不空單降級」的回退**同讀這一份**）| `migrate.py` 檔頭 §machine_type 註解 |
| 條數 | **63 ＝ Stitching 20／Assembly 29／Stockfitting 14** | `Counter(s for s,_,_,_ in migrate.MACHINE_TYPE_SEED)` 實跑 |
| **同名跨段的中文機種** | **9 個**（Jim 點名的高单机／烘箱／手工屬其中）| 同上，`Counter(name_zh)` 取 `v>1` |
| 讀取函式 | `database.list_machine_types()` —— 表缺失/空 → **回退 canonical 63 列** ＋ `degraded=True` ＋ `reason` | `database.py::list_machine_types` docstring |
| 端點 | `GET /api/machine_types` | `app.py:852` `@app.route('/api/machine_types')` |

### ★§1 的頭號實得：**129 真形狀庫沒有 `machine_type` 表**

```
$ ATLAS_DB=<129 真形狀複本> python flask_backend/machine_type_mapping_report.py
[report] 此 DB 尚無 machine_type 表（未跑 M020）
$ (對複本套 migrate.apply_all 之後) SELECT COUNT(*) FROM machine_type → 63
```

∴ **129 現場的二層下拉一直是靠 `list_machine_types()` 的 canonical 回退在撐**
（`source='builtin_fallback'`、`degraded=True`）。
畫面上看起來完全正常 —— 這正是那條「永不空單降級」要防的形狀，它有效；
但**「回退生效中」這件事現場沒有任何人看得到**，值得列一項（見 §6）。

---

## 二、二層選單元件在哪

**全庫只有一頁在用**（`git grep -n "machine_types\|MACHINE_TYPES" -- "*.html"` 實得）：
**`ie_cell_detail.html`**（路由 `/ie/<int:header_id>/detail`）。

| 元件 | 位置（檔名＋函式名，不寫行號）|
|---|---|
| 字典快取 | `ie_cell_detail.html` → `init()` 內 `fetch('/api/machine_types')`，存進 `MACHINE_TYPES` |
| 段對映 | `const SEG_TO_MTSEG = {stitching:'Stitching', assembly:'Assembly', stf:'Stockfitting'}` |
| 第一階選項 | `mtSegOptionsHtml(selSeg)` —— 三段 ＋「全部段」 |
| 第二階選項 | `mtMachineOptionsHtml(mtSeg, cur)` —— 依段過濾，`value=name_zh`，顯示「中文｜越文」 |
| 第一階換 → 重建第二階 | `mtRebuild(segSel, pid)` —— `segSel.closest('td').querySelector('select.mt-mac')` |
| 渲染點 | `equipment_type` 欄的 `<td>`（`col === 'equipment_type'` 分支）|

---

## 三、命中區怎麼綁、彈出層怎麼定位

**渲染出來的實體（原始碼逐字）**：

```
<td class="num" style="padding:0">
  <select class="cell-inp mt-seg" onchange="mtRebuild(this,<pid>)"> …第一階… </select>
  <select class="cell-inp mt-mac" onchange="saveSingleField(this,<pid>,'equipment_type')"> …第二階… </select>
</td>
```

- **命中區 ＝ 兩個 `<select>` 元素本身**，它們是**該 `<td>` 的子節點**。
  ∴ 「選單未錨定於所屬儲存格」在現行實作上不成立。
- **沒有自訂彈出層**：用的是**原生 `<select>`**，選項清單的定位由瀏覽器負責，
  **不可能被寫成 `position:fixed` 跑到畫面角落**（除非有人加了 style —— 現行沒有）。
- **第一階預設依該列製程段自動篩**：`const defSeg = SEG_TO_MTSEG[seg] || 'ALL'`
  → **Jim 要求的第 4 點，現況已符合**。
- **同名跨段不合併**：唯一鍵 `UNIQUE(segment, name_zh, name_vi)`，seed「逐字匯入、不合併、不改名」
  → **Jim 要求的第 5 點，現況已符合**（9 個同名跨段機種各自獨立存在）。
- **`standard_time` 欄**：走 `col === 'standard_time'` 分支，渲染的是數值輸入/衍生顯示，
  **整段沒有任何 `select`、沒有任何 `MACHINE_TYPES` 參照**
  → **「點標準時間卻彈設備清單」現行不成立**。
- **舊值保護**：`mtMachineOptionsHtml` 對不在清單內的舊值會補一個
  `<option ...>（舊值）</option>` 並選中 —— **不靜默丟棄**。

---

## ★四、真正的缺陷：新的 Model 版頁面**沒有接上這個元件**

Jim 問的是「**新的 Model 版頁面有沒有接上這個元件**」。實得：

| 頁面 | 路由 | 服務者 | 機器/設備欄怎麼渲染 |
|---|---|---|---|
| `ie_cell_detail.html`（舊）| `/ie/<int:header_id>/detail` | `app.py::ie_cell_detail` | **二層下拉**（見 §3）|
| **`ie_model_edit.html`（新 Model 版）** | **`/ie-edit`** | `app.py::page_ie_edit` | ★**純文字輸入框** |

實得（`ie_model_edit.html`）：

```
equipment_type: {t:'設備種類', k:'src', w:100},
machine:        {t:'機器名稱', k:'src', w:100},
...
const txt = ['process_name','part_name','mat_cat','equipment_type','machine','remark'].includes(c);
h += '<td>' + srcInput(SRC_CLASS[c], z, s, v, ph, txt) + '</td>';
```

`git grep -n "machine_types\|MACHINE_TYPES\|machine_type" -- ie_model_edit.html` → **0 命中**。

**後果**：
1. **員工現在真正在用的那一頁**（列表雙擊 Model 就是進 `/ie-edit`）**沒有字典、沒有防呆、沒有中越雙語**，
   機器名是**自由打字**。
2. 打進去的值與 `machine_type` 字典**沒有任何約束關係** → 下游要對映時只能靠事後比對（見 §5）。
3. ★**全庫沒有任何一支測試發現這件事**：`machine_type` 相關的兩支測試
   （`test_machine_type.py`／`test_machine_type_dropdown.py`）**都是純 DB 層**
   —— 不起服務、不開瀏覽器、不看任何一頁。
   ∴ 「字典有 63 列」永遠是綠的，而「**畫面上有沒有用到它**」從來沒有被驗過。
   **這條直接進測試架構盲區清單。**

---

## 五、既有 `ie_process.machine` 值的映射報告（Jim 令第 5 項）

**用既有工具，不重造**（F-032）：`flask_backend/machine_type_mapping_report.py`（唯讀 DB）。

跑法與實得（129 真形狀複本，**套過 migrate 之後**）：

```
$ ATLAS_DB=<複本> python flask_backend/machine_type_mapping_report.py
既有 ie_process.machine distinct 值 = 37  → matched=25  ambiguous=2  unmatched=10
```

| 類別 | 筆數 | 該工具的處置（原文）|
|---|---|---|
| MATCHED | **25** | 唯一命中（候選僅 1 個中文機種），附命中依據供複核 |
| AMBIGUOUS | **2** | 「同名對到多個不同中文機種 → ★**不臆測，交 Jim 挑**」|
| UNMATCHED | **10** | 「未對到；★**不臆測對應**，列入 JIM_QUESTIONS **一次問完**」|

★**明細（含真實機器名）一律留 repo 外**，不進 git（D-01／R1）。
★`AMBIGUOUS=2` 正是 Jim 說的「同名機器跨段存在」的實例；工具已經是**不合併、不臆測**的處置，
與 §3 的唯一鍵（段＋全名）一致 —— **不需要改，需要的是 Jim 挑那 2 個 ＋ 答那 10 個。**

---

## 六、本次實查登錄、但**未修**的項（等盲區清單出來後一併排序）

| 編號 | 內容 | 為什麼現在不修 |
|---|---|---|
| **S1-01** | **新 Model 版 `/ie-edit` 沒接二層字典**（§4）| Jim 令：盲區稽核先於修控件 |
| **S1-02** | 129 現場 `machine_type` 表不存在，靠 canonical 回退在撐；**「回退生效中」現場看不到**（§1）| 同上；且改成顯性告警屬畫面變更 |
| **S1-03** | 兩支 machine_type 測試都是純 DB 層，**沒有任何一支驗畫面**（§4-3）| 這正是盲區清單要收的東西 |
| **S1-04** | `ambiguous=2` ＋ `unmatched=10` 需 Jim 一次答完（§5）| **業務真相（③類）**，不臆測、不阻塞其餘工作 |

★**7/22 記錄的三個症狀，本次實查在現行程式碼上逐條都不成立**（§0）。
可能是後續已修、或當時看到的是別的頁面/別的元件。
**未改任何一行**；若 Jim 手上仍有畫面可重現，請指出是哪一頁哪一欄，本線立刻照那個實得重查。
