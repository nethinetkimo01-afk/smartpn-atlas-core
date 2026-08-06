# BINARY_ATTESTATION —— 二進位檔「資料來源」具名切結

> **依中樞 2026-08-05 裁定 PR-113②**：`data_leak_gate` **不得對二進位檔給綠燈**。
>
> **為什麼需要「人簽的字」而不是「掃描器判斷」**：
> 二進位（PNG／xlsx／…）掃描器**看不到內容**。
> 本輪實得：歷史上 **115 個 PNG** 文字掃描全部 **0 命中**，
> 但其中 `321/322/323_legacy_*`、`202~206_c_*` 是**跑在 129 真形狀複本上拍的**
> —— **畫面上就有真鞋名與真 ART，而掃描器永遠看不到像素**。
> ∴ 對二進位而言「0 命中」**本來就不構成證據**（R6：綠燈不等於證據）。
>
> **機制**：要把二進位放進 repo，就必須在本檔**具名列出該路徑**並註明資料來源。
> **沒具名 ＝ gate 判紅。** 具名寫錯 ＝ 有署名可追（D-39 provenance）。
>
> **具名格式（gate 逐行解析）**：行首用反引號包住 repo 相對路徑，例如
> `` `00_HANDOFF/screenshots/I-A/01_列表頁_按下之前.png` ``

---

## 一、判準（寫在前面，免得下一棒憑印象簽）

| 資料來源 | 可否具名 | 判準 |
|---|---|---|
| **合成資料** | ✅ 可 | 畫面上出現的鞋名／ART／人名**全部是測試自己造的**（如 `BS-SHOE`、`C2C-ART-1`、`QC5-*`）|
| **129 真形狀複本** | ❌ **不可** | 只要跑在 `me129_atlas.db.db` 或其複本上，**畫面上就是真資料** |
| **去識別化的真形狀複本** | ⚠️ 需中樞逐張審 | 結構照真、鞋名/ART 換代號（I-13／I-G 的做法），**審過才具名** |

★**分不出來就不要簽。** 簽了等於說「我確認畫面上沒有真資料」。

---

## 二、已具名為【合成資料】的二進位

### I-A 對話框（`shot_IA_dialog.py`，夾具鞋名 `BS-SHOE`，隔離庫非真形狀）

`00_HANDOFF/screenshots/I-A/01_列表頁_按下之前.png`
`00_HANDOFF/screenshots/I-A/02_點新增鞋型_對話框出現.png`
`00_HANDOFF/screenshots/I-A/03_空白被擋在框內.png`
`00_HANDOFF/screenshots/I-A/04_建立成功_對話框已關.png`

---

## 三、★**已在歷史裡、但不該被具名**的（據實記，不粉飾）

下列截圖跑在 **129 真形狀複本**上，**視覺上很可能含真鞋名與真 ART**。
它們**在本裁定之前就已進 git**（當時 gate 對二進位是靜默放行的）。

| 路徑（節錄）| 大小 | 為什麼判定為真形狀 |
|---|---|---|
| `screenshots/321_legacy_列表頁_既有ART已進Model.png` | 1.1 MB | `test_c2c_legacy_data_visible.py` 跑在 129 複本 |
| `screenshots/322_legacy_editor進編輯頁_舊工序.png` | 337 KB | 同上 |
| `screenshots/323_legacy_未指派ART_列表頁.png` | 37 KB | 同上 |
| `screenshots/202~206_c_*.png` | 0.88–1.1 MB | 整頁列表，`test_129_scenario_bf` 系列 |

**處置**：
- **不具名**（∴ 它們若再被修改重推，gate 會判紅 —— 這是對的）。
- 已在歷史裡的物件**刪不掉**（清除＝改寫歷史＝②類）→ **已列 `PENDING_RULINGS.md` 待中樞裁**。
- 本輪產生的新版本**一律未進 commit**（每次 `git reset -- 00_HANDOFF/screenshots`）。

---

### T-1 補七條斷言（`test_t1_seven_asserts.py`）

**隔離臨時庫**（`ATLAS_DB` 指 `%TEMP%\t1seven_<pid>.db`，跑完即刪），
夾具全部是測試自己造的：Model `T7-M1`／鞋名 `T7-SHOE`／ART `T7-ART-1`／
部件名稱 `D1`〜`D5`／使用者 `mgr`／`ed`／`ed2`／`ro`。
**未接任何真形狀複本**（`ATLAS_FIXTURE_DB` 未設，129 的夾具庫未被開啟）。

`00_HANDOFF/screenshots/t1_seven_asserts/01_editor_可改入口_前提自證.png`
`00_HANDOFF/screenshots/t1_seven_asserts/02_唯讀_零可改入口.png`
`00_HANDOFF/screenshots/t1_seven_asserts/03_聯動_改之前.png`
`00_HANDOFF/screenshots/t1_seven_asserts/04_聯動_層數改2之後.png`
`00_HANDOFF/screenshots/t1_seven_asserts/05_聯動_刀數0_生産目標顯示破折號.png`
`00_HANDOFF/screenshots/t1_seven_asserts/06_整批存檔_成功.png`

---

### I-UI 介面層驗收（`test_iui_layout.py`）

**隔離臨時庫**（`%TEMP%\iui_<pid>.db`，跑完即刪），夾具全部是測試自己造的：
Model `UI-M1`／鞋名 `UI-SHOE`／ART `UI-ART-1`／部件名稱 `D1-很長的部件名稱測試`／
使用者 `mgr`／`ed`／`ro`。**未接任何真形狀複本**。

`00_HANDOFF/screenshots/iui_layout/01_版面_預設收合_主計算區不橫捲.png`
`00_HANDOFF/screenshots/iui_layout/02_版面_展開一組post.png`
`00_HANDOFF/screenshots/iui_layout/03_版面_橫捲到底_凍結區貼左不動.png`
`00_HANDOFF/screenshots/iui_layout/04_版面_互動與狀態.png`

---

### PR-125 動態 post 畫面層（`test_pr125_dynamic_post.py`）

**隔離臨時庫**（`%TEMP%\pr125_<pid>.db`，跑完即刪），夾具全部是測試自己造的：
Model `P125-M1`／鞋名 `P125-SHOE`／ART `P125-ART-1`／部件名稱 `D1`／使用者 `mgr`／`ed`。
**未接任何真形狀複本**。

`00_HANDOFF/screenshots/pr125_dynamic_post/01_畫面畫出七組post.png`
`00_HANDOFF/screenshots/pr125_dynamic_post/02_重開後七組值還在.png`

---

### I-B1 三語層驗收（`test_ib1_multilang.py`）

**隔離臨時庫**（`%TEMP%\ib1_<pid>.db`，跑完即刪），夾具全部是測試自己造的：
Model `IB1-M1`／鞋名 `IB1-SHOE`／ART `IB1-ART-1`／部件名稱 `D1`／使用者 `mgr`／`ed`。
工序名（`印线`／`削皮`／`强式片皮`／`車鞋舌`／`壓線`）與越文名皆為**測試自寫的合成值**；
機種名取自 `machine_type` 這張**源頭參考表**（M020 canonical 63 列，非真形狀資料），
另加一列測試專用的 `測試機種無越文`（只存在於臨時庫）。**未接任何真形狀複本。**

`00_HANDOFF/screenshots/ib1_multilang/01_zh_編輯頁_裁斷機.png`
`00_HANDOFF/screenshots/ib1_multilang/02_vi_編輯頁_裁斷機.png`
`00_HANDOFF/screenshots/ib1_multilang/03_vi_編輯頁_post徽章_含降級標示.png`
`00_HANDOFF/screenshots/ib1_multilang/04_vi_編輯頁_針車_工序名與機種名.png`
`00_HANDOFF/screenshots/ib1_multilang/05_vi_重整後語言仍在.png`
`00_HANDOFF/screenshots/ib1_multilang/06_vi_存檔失敗_錯誤訊息外框.png`
`00_HANDOFF/screenshots/ib1_multilang/07_zh_切回中文_編輯頁.png`
