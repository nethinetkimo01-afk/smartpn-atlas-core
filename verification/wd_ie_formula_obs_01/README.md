# WD-IE-FORMULA-OBS-01（公式觀測閉集）

- **change_id**：`CHG-20261119-08`
- **基線 tip**：`cursor/wd-ie-sheets-01-sql-6543` @ `a77411a`（含 CHG-07 sheets）
- **結論**：**無改碼**。S6-OBS-SHOE `std÷theory`「偏 header EOLR」＝ companion 預期行為，不是計算錯。

## 對 companion

| 族 | companion 公式 | tip 實作 | `std÷theory` |
|---|---|---|---|
| CSA 主流類 | `E/$B$4`（TT 錨） | `mp_divisor(model_eolr)`＝`3600/EOLR` | EOLR60→60；EOLR120→**30**（≠120） |
| 成型UV／STF 四區 | `F/(3600/C)` 列 EOLR | `_row_eolr_divisor`；默認 C＝190 | →**18.947**；與 model EOLR 無關 |
| assembly 段合計 | 主流＋UV 混 | zone_rollup 加總 | 略偏 TT（S6-OBS-SHOE UV≈20.35 秒標時） |

## 如何驗

```text
cd D:\smartpn-mp-model-wt
python verification/wd_ie_formula_obs_01/run_harness.py
```

期望：`mechanical-result.json` → `ok=true`；本輪 **31／31**。

## 禁守

無 prod／無 live 部署／不發明 FD-*／不假關 PF。
