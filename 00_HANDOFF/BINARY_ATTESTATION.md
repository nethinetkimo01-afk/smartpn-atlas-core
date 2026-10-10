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

---

### I-G 隊列 6 · 十一種狀態 ＋ 三語（`test_ig_states.py`）

**隔離臨時庫**（`%TEMP%\igs_<pid>.db`，跑完即刪）＋ 隔離 `serve.py`（隨機 port）。
畫面上出現的名稱**全部是測試自己造的**：鞋名 `IGS-SHOE`／`IGS-SHOE2`、
Model `IGS-M1`／`IGS-M2`、ART `IGS-ART-1`、工序名 `IGS 工序甲/乙/丙`、
部件 `IGS 部件`、使用者 `mgr`／`ed`／`ed2`／`ro`（顯示名 `王經理`／`陳員工`／`李員工`／`林唯讀`）、
駁回原因 `IGS 駁回原因原文：…`。分區名（`裁斷機`／`主流`…）與欄位標題來自
**系統自己的分區清單與語言表**，不是資料。**未接任何真形狀複本、未讀 `me129_atlas.db`。**

`00_HANDOFF/screenshots/IG_20260806_states/01_狀態01_載入中_骨架列.png`
`00_HANDOFF/screenshots/IG_20260806_states/02_狀態02_無Model_列表頁.png`
`00_HANDOFF/screenshots/IG_20260806_states/03_狀態03_無分派_editor列表頁.png`
`00_HANDOFF/screenshots/IG_20260806_states/04_狀態04_分區0列.png`
`00_HANDOFF/screenshots/IG_20260806_states/05_狀態05_必填未填_指名到格.png`
`00_HANDOFF/screenshots/IG_20260806_states/06_狀態06_存檔中.png`
`00_HANDOFF/screenshots/IG_20260806_states/07_狀態07_存檔成功.png`
`00_HANDOFF/screenshots/IG_20260806_states/08_狀態08_存檔失敗.png`
`00_HANDOFF/screenshots/IG_20260806_states/09_狀態09_權限不足_唯讀帳號.png`
`00_HANDOFF/screenshots/IG_20260806_states/10_狀態10_鎖定版.png`
`00_HANDOFF/screenshots/IG_20260806_states/11_狀態11_已駁回_顯示原因原文.png`
`00_HANDOFF/screenshots/IG_20260806_states/12_狀態12_離線.png`
`00_HANDOFF/screenshots/IG_20260806_states/13_三語_列表頁_zh.png`
`00_HANDOFF/screenshots/IG_20260806_states/14_三語_列表頁_en.png`
`00_HANDOFF/screenshots/IG_20260806_states/15_三語_列表頁_vi.png`
`00_HANDOFF/screenshots/IG_20260806_states/16_三語_編輯頁_zh.png`
`00_HANDOFF/screenshots/IG_20260806_states/17_三語_編輯頁_en.png`
`00_HANDOFF/screenshots/IG_20260806_states/18_三語_編輯頁_vi.png`

### I-G 前置 · 三角色全權限實測（`test_ig_three_roles.py`）

同上口徑（隔離庫 `%TEMP%\ig3_<pid>.db` ＋ 隨機 port）。夾具全合成：
鞋名 `IG-SHOE`／Model `IG-M1`／ART `IG-ART-1`、`IG-ART-2`／
工序名 `IG 工序 A~C`、`IG 別的 A~E`／使用者同上四個角色。
**未接任何真形狀複本。**

`00_HANDOFF/screenshots/IG_20260806_three_roles/01_M1_manager_列表頁_看得到新增鞋型.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/02_M2_manager_新增鞋型後.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/03_M3_manager_建立Model後.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/04_M4_manager_掛第一個ART後.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/05_M5_manager_掛第二個ART後_IE不變.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/06_M6_manager_分派給editor後.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/07_M7_manager_待審佇列.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/08_M8_manager_通過後.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/09_M8c_manager_鎖定後.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/10_M10_manager_解鎖後.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/11_M99_manager_右鍵選單全項.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/12_E1_editor_列表頁_我的與別人的.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/13_E3_editor_雙擊model進編輯頁.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/14_E4_editor_四頁籤.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/15_E5_editor_post七組全填.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/16_E7_editor_越文編輯頁.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/17_E9_editor_右鍵選單.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/18_E10_editor_駁回原因.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/19_R1_viewer_列表頁.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/20_R4_viewer_右鍵選單.png`
`00_HANDOFF/screenshots/IG_20260806_three_roles/21_R2_viewer_編輯頁_cutting.png`

---

### P-3 區段說明移出表頭（`flask_backend/tests/test_p3_band_header.py`）

**資料來源＝合成，逐項可覆核**：夾具全部由測試自己造 ——
鞋名 `P3-SHOE`／Model `P3-M1`／ART `P3-ART-1`／部件名 `D1-部件名稱`／
使用者 `mgr`(manager)、`ed`(data_entry)。
庫是 `%TEMP%\p3band_<pid>.db`（`db.init_db()` ＋ `migrate.apply_all` 從零建），
**未接任何 129 真形狀複本，未碰正式庫**。
畫面上出現的每一個名字都在上一段裡，**沒有第二個來源**。

`00_HANDOFF/screenshots/301_p3_zh_裁斷機編輯頁_區段說明移出表頭.png`
`00_HANDOFF/screenshots/302_p3_vi_裁斷機編輯頁_區段說明移出表頭.png`

---

## 三、【反向具名】刻意**不進 repo** 的二進位 —— 2026-08-07 逐格輸入驗收

**具名人**：本輪 IE 線 session（機器 B `NB-JIM`，claude.exe PID `10468`，分支 `mp-on-model-fill`）。

**切結內容**：下列檔案跑在 **129 真形狀複本**（`layout_sandbox_5010.db`，源自
`D:\smartpn-secrets\sandbox\me129_sandbox.db`）上，畫面上**有真鞋名與真 ART 編號**。
依本檔§一判準「129 真形狀複本 ❌ 不可具名」，**一張都不進 repo**，
全部留在 `D:\smartpn-secrets\fill_shots\`（repo 外、永不 push）：

```
D:\smartpn-secrets\fill_shots\seg1_01_list_after_models.png
D:\smartpn-secrets\fill_shots\seg1_02_models_page.png
D:\smartpn-secrets\fill_shots\seg1_03_list_final.png
D:\smartpn-secrets\fill_shots\recon_app_shell.png
D:\smartpn-secrets\fill_shots\recon_ie_list.png
D:\smartpn-secrets\fill_shots\FILL_RESULT.xlsx
D:\smartpn-secrets\fill_shots\_real_shoe_names.json
```

**xlsx 為何也在外面**：`.gitignore:79-81` 明文禁 `00_HANDOFF/*.xlsx`，
理由就是「leak gate 讀不到 xlsx 內文，不可靠它把關」。
**本輪不用 `git add -f` 繞過**，改在 repo 放可被掃描的 Markdown 鏡像
`00_HANDOFF/FILL_RESULT.md`（其中真名一律寫成 `«真名»`）。

**★這一段是「反向」切結**：它不是在說「這些可以放進來」，
而是在說「這些**確定有真資料、確定沒放進來、放在哪裡可查**」。
下一棒要看畫面請自己開那個資料夾，不要問為什麼 repo 裡沒有。


---

## 三、已具名為【第三方 pip 套件】的二進位(C-1383,依規格書修正單 20261010 條 4)

> 這 18 個是 pip 套件 wheel,不是本廠資料;以套件名+版本+sha256 具名。**不是**合成資料聲明,是「第三方套件」聲明。
> ★`00_HANDOFF/screenshots/` 的 61 個未具名截圖**不得**簽成合成資料:已 `git rm --cached` + `.gitignore`,檔移出 repo。

`deploy_129/wheels/blinker-1.9.0-py3-none-any.whl`
套件:blinker　版本:1.9.0　sha256:ba0efaa9080b619ff2f3459d1d500c57bddea4a6b424b60a91141db6fd2f08bc

`deploy_129/wheels/click-8.4.2-py3-none-any.whl`
套件:click　版本:8.4.2　sha256:e6f9f66136c816745b9d65817da91d61d957fb16e02e4dcd0552553c5a197b76

`deploy_129/wheels/colorama-0.4.6-py2.py3-none-any.whl`
套件:colorama　版本:0.4.6　sha256:4f1d9991f5acc0ca119f9d443620b77f9d6b33703e51011c16baf57afb285fc6

`deploy_129/wheels/et_xmlfile-2.0.0-py3-none-any.whl`
套件:et_xmlfile　版本:2.0.0　sha256:7a91720bc756843502c3b7504c77b8fe44217c85c537d85037f0f536151b2caa

`deploy_129/wheels/flask-3.1.3-py3-none-any.whl`
套件:flask　版本:3.1.3　sha256:f4bcbefc124291925f1a26446da31a5178f9483862233b23c0c96a20701f670c

`deploy_129/wheels/flask_cors-6.0.5-py3-none-any.whl`
套件:flask_cors　版本:6.0.5　sha256:68fcf75693e961f3af26683b23c4b9a8fb6b64de17d20d0c37b95e8de7ab2ed8

`deploy_129/wheels/itsdangerous-2.2.0-py3-none-any.whl`
套件:itsdangerous　版本:2.2.0　sha256:c6242fc49e35958c8b15141343aa660db5fc54d4f13a1db01a3f5891b98700ef

`deploy_129/wheels/jinja2-3.1.6-py3-none-any.whl`
套件:jinja2　版本:3.1.6　sha256:85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67

`deploy_129/wheels/markupsafe-3.0.3-cp310-cp310-win_amd64.whl`
套件:markupsafe　版本:3.0.3　sha256:c4ffb7ebf07cfe8931028e3e4c85f0357459a3f9f9490886198848f4fa002ec8

`deploy_129/wheels/markupsafe-3.0.3-cp311-cp311-win_amd64.whl`
套件:markupsafe　版本:3.0.3　sha256:de8a88e63464af587c950061a5e6a67d3632e36df62b986892331d4620a35c01

`deploy_129/wheels/markupsafe-3.0.3-cp312-cp312-win_amd64.whl`
套件:markupsafe　版本:3.0.3　sha256:26a5784ded40c9e318cfc2bdb30fe164bdb8665ded9cd64d500a34fb42067b1c

`deploy_129/wheels/markupsafe-3.0.3-cp313-cp313-win_amd64.whl`
套件:markupsafe　版本:3.0.3　sha256:9a1abfdc021a164803f4d485104931fb8f8c1efd55bc6b748d2f5774e78b62c5

`deploy_129/wheels/markupsafe-3.0.3-cp314-cp314-win_amd64.whl`
套件:markupsafe　版本:3.0.3　sha256:bdc919ead48f234740ad807933cdf545180bfbe9342c2bb451556db2ed958581

`deploy_129/wheels/markupsafe-3.0.3-cp39-cp39-win_amd64.whl`
套件:markupsafe　版本:3.0.3　sha256:7c3fb7d25180895632e5d3148dbdc29ea38ccb7fd210aa27acbd1201a1902c6e

`deploy_129/wheels/openpyxl-3.1.5-py2.py3-none-any.whl`
套件:openpyxl　版本:3.1.5　sha256:5282c12b107bffeef825f4617dc029afaf41d0ea60823bbb665ef3079dc79de2

`deploy_129/wheels/waitress-3.0.2-py3-none-any.whl`
套件:waitress　版本:3.0.2　sha256:c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e

`deploy_129/wheels/werkzeug-3.1.8-py3-none-any.whl`
套件:werkzeug　版本:3.1.8　sha256:63a77fb8892bf28ebc3178683445222aa500e48ebad5ec77b0ad80f8726b1f50

`deploy_129/wheels/xlrd-1.2.0-py2.py3-none-any.whl`
套件:xlrd　版本:1.2.0　sha256:e551fb498759fa3a5384a94ccd4c3c02eb7c00ea424426e212ac0c57be9dfbde

