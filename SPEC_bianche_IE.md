# SPEC_bianche_IE.md — 編製表／IE 表 結構與規格（可執行規格書，隨建隨寫）

> 本檔＝A 線編製表/IE 表的**結構規格單一真相**（中樞令 2026-07-29：任何規格當下寫入此檔）。
> 規則位階：HUB_PROTOCOL > 本檔 > 實作。實作一字對一字照本檔；本檔與實得矛盾→改本檔並註日期。

## 1. MP-on-Model 三層結構（中樞裁定 2026-07-29，Jim 兩次確認；A 線第一順位地基）

### 1.1 結構（由上而下建立）
```
鞋名（最上層，顯示分組）
  └─ Model（唯一鍵 model_key，如 OQR44；display_name＝鞋名，可同名）
       └─ 【製程明細 MP：cutting_mp / stitching_mp / assembly_mp】← MP 是 Model 的屬性
            └─ ART（掛在 Model：ob_articles.model_id 指標）
```
- **MP 掛在 Model，不掛 ART、不掛鞋名。** 同 Model 所有 ART 共用同一組 MP。
- **同鞋名異 Model ＝ 不同 MP**（不誤合併：display_name 同名不代表 MP 同）。

### 1.2 取數（由下而上）
`編製表抓 ART → ob_articles.model_id → model.cutting/stitching/assembly_mp`。
**退場**：舊「從 ie_process 算 MP、掛在鞋名/header」的路徑（`update_ie_mp` 等）在讀取改綁 Model 後停用。

### 1.3 資料模型（D-25 分類）
- `model.model_key`＝源頭欄（人建，唯一鍵）；`model.display_name`（鞋名）＝源頭欄（人填，可同名）。
- `model.cutting_mp/stitching_mp/assembly_mp`＝**源頭欄**（manager 人填、手填色底）；**NULL＝未填**（下游 fail-loud 指名缺哪段，不靜默填 0；0 合法＝該段真的 0 人）。
- `ob_articles.model_id`＝歸屬指標（人搬，留 `model_transfer_log` 審計）；ie_process 內容不動（bit 指紋不變）。
- **鞋名不是獨立表**：＝`model.display_name` 的分組值。一個鞋名「存在」⟺ ≥1 個 Model 用它。空鞋名（無 Model）只在 UI 暫存，不落 DB 空列。

### 1.4 三層 CRUD 規則
| 層 | 建 | 看 | 改 | 刪 |
|---|---|---|---|---|
| 鞋名 | 建 Model 時給 display_name（鞋名隨首個 Model 出現）| `list_shoe_names`（分組+Model 數）| `rename_shoe_name`（該鞋名下所有 Model 的 display_name 一起改）| `delete_shoe_name`：**空鞋名才可刪**（底下有 Model 擋，先搬/刪 Model）|
| Model | `create_model`（可帶 C/S/A MP）| `list_models`/`get_model_arts` | `update_model`（改 model_key/display_name）+ `set_model_mp`（改 MP）| `delete_model`：**空 Model 才可刪**（有 ART 歸屬擋，先搬走；★刪後無殘影：不留懸空 model_id）|
| ART | 由匯入產生（ob_articles）| `get_model_mp_for_art` 等 | `transfer_arts`（搬到別 Model／解除歸屬）| ART 不獨立刪（屬匯入資料）；搬走＝改歸屬 |

### 1.5 驗收（真形狀＋每條紅向＋逐格；`flask_backend/tests/test_a1_mp_on_model.py`）
- ① 建 Model 填 MP → 掛兩 ART → 兩 ART 取到 MP **完全相同**（共用同 model_id）。
- ② 同鞋名建兩個異 Model → MP **不同**（不誤合併）。
- ③ 搬 ART 到另一 Model → 取數**跟著變**。
- 紅向：R1 未掛 Model 的 ART 取數→None（不無中生有）；R2 負數 MP 拒收；R3 未填段→NULL（未填≠0）；R4 改鞋名 MP 不變（MP 掛 Model）。
- ★**UI 實按驗證**（中樞令）：真點每顆鈕、每操作，通過且邏輯對才算過（見三層 CRUD UI 測試）。

### 1.6 取數改接（A1 收尾；讀取端一律改吃 Model.MP）

**改接的四個點**（同一支取數，畫面與匯出不得各算各的）：

| 位置 | 函式 | 改前（退場） | 改後 |
|---|---|---|---|
| 編製表畫面主表 | `get_bianzhi_detail` | 裁斷＝ΣIE秒×EOLR÷3600；針車/成型＝Σ`actual_operators` | `ART→model_id→Model.MP` |
| 編製表明細 API | `get_bianche_data` | 同上 | 同上 |
| CSA 分頁 | `get_bianche_csa_data` | 同上 | 同上（群內取 Model MP，**不一致標 `mp_conflict`**）|
| xlsx 匯出 | `generate_bianche.get_ob_mp` | `ob_epph`（每 header 一組） | `get_model_mp_for_art` |

- **只加不改**：舊算法值續算進 `*_legacy_ie_mp`／`*_legacy`（對帳用），主欄不再是它。
- **fail-loud 三態**：`mp_source` ＝ `model`／`model_partial`（掛了但有段未填）／`unmounted`（ART 未掛 Model）；
  `mp_missing` 指名缺哪一段。畫面**把「未掛Model」「未填」寫在格子裡**——留白會被讀成「這段不用人」。
- **合計 fail-loud**：C/S/A 任一段未填 → 合計 `total_k` 為 None。把未填當 0 加進去，
  會算出一個看起來正常、其實少一整段人力的合計。
- **與 IE 鎖定版脫鉤**：MP 是人填在 Model 上的源頭欄，`has_locked` 只再節制**外移量與 legacy 欄**。

### 1.7 已落地 / 待續（實得）
- ✅ M026（model 加 C/S/A MP）、`create_model`(MP)/`set_model_mp`/`get_model_mp_for_art`/`list_models`(MP)、後端測 15/15（commit `8370a86`）。
- ✅ API 端點補 MP + set_model_mp + 鞋名層（`6fe0488`）；三層 CRUD 畫面 models.html + Playwright 實按 17/0（`a8dc13d`）。
- ✅ **取數改接**（本節 1.6）：真形狀 `test_a1_takenumber_rewire.py` **55/0**（recon 隔離複本，264 真 ART／1454 真製令，
  含真扣減：取真庫裡已勾選移出最多的那個 ART，移出量 46.7499 → Model 填 100 得 53.2501）；
  畫面實按 `test_a1_bianche_ui.py` **20/0**（真點真看：未掛→「未掛Model」、掛上→12/24/36、改 MP→50、清一段→「未填」且合計不假算、零 pageerror 零 5xx）。
- 🔄 待續：滿載率取數（A4~A6 機台版新建時一併綁 Model.MP）。

## 2. 上層（Jim 驗過地基才解鎖，此處先佔位）
A8-1 對帳（對 Model 層 MP）→ 滿載率機台版（MP 按部門+Model 兩維、勾選扣減如 10−1.5=8.5、分子跨 Model 上機部件×CT÷機台總工時、CT 用 EOLR 不用 135）→ 製令活來源 → 編製表九段逐格對六月 oracle → 新手三分鐘 → 大包。
