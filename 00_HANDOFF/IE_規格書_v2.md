> ★★【作廢 2026-08-11】本檔以【系統現況】為基準產出,會把系統缺口寫成正常。
> **有效版本:`IE_規格書_v3_標準格式為準.csv`**(以 `IE_標準格式.csv` 251 欄為準,逐欄標系統實況)。
> 本檔依 append-only 精神保留不刪,僅標作廢,供追溯當時的判斷。

# IE 表 · 規格書 v2

**產生**:2026-08-10 by 中樞　**階段**:F-114 階段 1-1
**來源**:`IE_系統欄位清單.csv`(189 列,逐分區,真庫枚舉)+ `IE_差異表_真檔vs系統.csv`(129 欄結構層)
**v1 作廢**:v1 照 `欄位字典.csv` 出,字典一欄只能給一個性質,**無法表達「同一欄在不同分區性質不同」**。
本版逐分區出,那個問題不存在。

**每欄六要素**:性質 | 型別 | 公式原文 | 來源參照 | 顯示規則 | 真檔驗證

★**真檔驗證**欄的意思:該欄在【該分區存在的那幾份真檔】中出現幾份。
`4/4` = 該區只在 4 份真檔出現,那 4 份全有此欄 → 結構一致。

---

## 分區索引

| 分頁 | 分區 | 欄數 | 真檔中存在 |
|---|---|---|---|
| assembly | **成型** | 8 | 0/6 份 |
| assembly | **成型UV** | 10 | 4/6 份 |
| assembly | **成型主區** | 10 | 6/6 份 |
| assembly | **水蜘蛛** | 2 | 0/6 份 |
| cutting | **ATOM** | 16 | 4/6 份 |
| cutting | **EMMA** | 10 | 0/6 份 |
| cutting | **Laser** | 10 | 0/6 份 |
| cutting | **YINGHUI** | 10 | 0/6 份 |
| cutting | **水蜘蛛** | 2 | 0/6 份 |
| cutting | **裁斷手工** | 7 | 0/6 份 |
| cutting | **裁斷機** | 15 | 6/6 份 |
| cutting | **轉印** | 7 | 0/6 份 |
| stf | **打粗** | 10 | 6/6 份 |
| stf | **水洗** | 10 | 6/6 份 |
| stf | **水蜘蛛** | 2 | 0/6 份 |
| stf | **照射** | 10 | 4/6 份 |
| stf | **貼底** | 10 | 6/6 份 |
| stitching | **主流** | 10 | 6/6 份 |
| stitching | **支流** | 10 | 6/6 份 |
| stitching | **水蜘蛛** | 2 | 0/6 份 |
| stitching | **電腦針車** | 18 | 4/6 份 |

---

## assembly / 成型　—　8 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | — | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |

## assembly / 成型UV　—　10 欄　(真檔中 4/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 4/4 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/4 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 4/4 | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/4 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## assembly / 成型主區　—　10 欄　(真檔中 6/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## assembly / 水蜘蛛　—　2 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.process_name |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |

## cutting / ATOM　—　16 欄　(真檔中 4/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `mat_cat` | 手工 | TEXT | — | 原文,超長截斷加… | 0/4 ⚠️ | model_ie_process.mat_cat |
| `part_name` | 手工 | TEXT | — | 原文,超長截斷加… | 0/4 ⚠️ | model_ie_process.part_name |
| `layers_per_cut` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.layers_per_cut |
| `qty_per_pair` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 0/4 ⚠️ | model_ie_process.qty_per_pair |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 0/4 ⚠️ | model_ie_process.note |
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 4/4 | model_ie_process.process_name |
| `machine_speed` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.machine_speed |
| `machine_cut_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.machine_cut_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.allowance_pct |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 4/4 | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/4 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |
| `machine_efficiency` | 公式 | (schema 無·衍生) | row_machine_efficiency 回傳: None ／ None ／ SECONDS_PER_HOUR / denom | — | 4/4 | ZONE_DERIVED_COLS[(cutting,ATOM)]（schema 無此欄·D-25 衍生欄不落庫） |

## cutting / EMMA　—　10 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `mat_cat` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.mat_cat |
| `part_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.part_name |
| `layers_per_cut` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.layers_per_cut |
| `qty_per_pair` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.qty_per_pair |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | — | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## cutting / Laser　—　10 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `mat_cat` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.mat_cat |
| `part_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.part_name |
| `layers_per_cut` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.layers_per_cut |
| `qty_per_pair` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.qty_per_pair |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | — | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## cutting / YINGHUI　—　10 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `mat_cat` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.mat_cat |
| `part_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.part_name |
| `layers_per_cut` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.layers_per_cut |
| `qty_per_pair` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.qty_per_pair |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | — | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## cutting / 水蜘蛛　—　2 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.process_name |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |

## cutting / 裁斷手工　—　7 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.process_name |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | — | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## cutting / 裁斷機　—　15 欄　(真檔中 6/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `mat_cat` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.mat_cat |
| `part_name` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.part_name |
| `interlock_cut` | 手工 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.interlock_cut |
| `layers_per_cut` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.layers_per_cut |
| `qty_per_pair` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.qty_per_pair |
| `cut_per_hour` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.cut_per_hour |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 0/6 ⚠️ | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | model_ie_process.note |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.allowance_pct |
| `cut_machine_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.cut_machine_operators |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## cutting / 轉印　—　7 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `mat_cat` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.mat_cat |
| `part_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.part_name |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | — | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## stf / 打粗　—　10 欄　(真檔中 6/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## stf / 水洗　—　10 欄　(真檔中 6/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## stf / 水蜘蛛　—　2 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.process_name |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |

## stf / 照射　—　10 欄　(真檔中 4/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 4/4 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/4 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 4/4 | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/4 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## stf / 貼底　—　10 欄　(真檔中 6/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## stitching / 主流　—　10 欄　(真檔中 6/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 2/6 ⚠️ | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## stitching / 支流　—　10 欄　(真檔中 6/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 6/6 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 0/6 ⚠️ | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 6/6 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 5/6 | model_ie_process.note |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/6 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |

## stitching / 水蜘蛛　—　2 欄　(真檔中 0/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | — | model_ie_process.process_name |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | — | model_ie_process.actual_operators |

## stitching / 電腦針車　—　18 欄　(真檔中 4/6 份存在)

| 欄位名(系統) | 性質 | 型別 | 公式原文 | 顯示規則 | 真檔 | 來源參照 |
|---|---|---|---|---|---|---|
| `process_name` | 手工 | TEXT | — | 原文,超長截斷加… | 4/4 | model_ie_process.process_name |
| `machine_type` | 下拉 | TEXT | — | 原文,超長截斷加… | 4/4 | machine_type.name_zh（字典表 63 列；前端 mtDatalistHtml() 的 value＝na… |
| `normal_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.normal_time |
| `allowance_pct` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.allowance_pct |
| `standard_time` | 公式 | REAL | ie_row_derive: st = row_std(row, segment, zone) ｜ 無分區時: st = float(nt) * (1.0 + ap_eff / 100.0) ｜ row_std 回傳: float(v) if v is not None else None ／ None ／ 3600.0 / cph / lay * qty * 1.0 / il ／ None ／ f('standard_time') ／ nt * (1.0 + (10.0 if ap is None else ap) / 100.0) ／ f('standard_time') ／ f('standard_time') | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `production_target` | 公式 | (schema 無·衍生) | ie_row_derive: 3600.0 / float(st) | — | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `theory_operators` | 公式 | REAL | ie_row_derive: st / (3600.0 / _coerce_eolr(eolr)) | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | DER_CLASS（前端衍生欄，灰底鎖死不可手改） |
| `actual_operators` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.actual_operators |
| `note` | 手工 | TEXT | — | 原文,超長截斷加… | 1/4 ⚠️ | model_ie_process.note |
| `pairs_per_bobbin` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.pairs_per_bobbin |
| `manual_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.manual_time |
| `clamp_change_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.clamp_change_time |
| `machine_time` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 4/4 | model_ie_process.machine_time |
| `machine_speed` | 手工 | REAL | — | 小數 · 顯示一位,底層完整精度(F-083/F-014) | 0/4 ⚠️ | model_ie_process.machine_speed |
| `eolr` | 來源 | INTEGER | — | 整數,無小數點 | 0/4 ⚠️ | model_ie_process.eolr（該列所屬 EOLR 版本的隨附值，非逐列手填） |
| `bobbin_change_time` | 公式 | (schema 無·衍生) | row_bobbin_change_time 回傳: None ／ None ／ BOBBIN_CHANGE_SECONDS / ppb | — | 4/4 | ZONE_DERIVED_COLS[(stitching,電腦針車)]（schema 無此欄·D-25 衍生欄不落庫） |
| `total_machine_time` | 公式 | (schema 無·衍生) | row_total_machine_time 回傳: None ／ None ／ sum(parts) | — | 4/4 | ZONE_DERIVED_COLS[(stitching,電腦針車)]（schema 無此欄·D-25 衍生欄不落庫） |
| `machine_efficiency` | 公式 | (schema 無·衍生) | row_machine_efficiency 回傳: None ／ None ／ SECONDS_PER_HOUR / denom | — | 4/4 | ZONE_DERIVED_COLS[(stitching,電腦針車)]（schema 無此欄·D-25 衍生欄不落庫） |
