# WD-IE-SHEETS-01 — `/api/ie/<id>/sheets` 500 本機修

- **change_id**：`CHG-20261119-07`
- **缺陷**：live S6 記 `/api/ie/<id>/sheets`＝500（`E-20261119-0004`）
- **根因**：`get_ie_sheet_names` 用 `SELECT DISTINCT … ORDER BY MIN(id)` → SQLite `misuse of aggregate: MIN()`
- **修法**：與 `get_ie_model_detail` 對齊 → `GROUP BY sheet_name ORDER BY MIN(id)`
- **禁**：prod DB、ME129 部署、假關 PF／FD

## 再跑

```text
python verification/wd_ie_sheets_01/run_harness.py
```

期望：全 PASS；輸出 `mechanical-result.json`／`mechanical-console.txt`。
