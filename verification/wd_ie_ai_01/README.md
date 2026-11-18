# WD-IE-AI-01 — AI 整理資料本機試跑（CHG-11）

- **change_id**：`CHG-20261118-16`
- **目的**：正式 API 未接前，用**乾淨 L3 樣例**＋需求句，本機可再現「整理結果給人看」
- **禁止**：假接上線、連正式庫、寫回原表／IE 正式資料

## 怎麼跑（無 Flask／無 DB）

在產品樹根目錄：

```text
python verification/wd_ie_ai_01/run_harness.py "依 Model 分組"
python verification/wd_ie_ai_01/run_harness.py "列出 ART"
python verification/wd_ie_ai_01/run_harness.py "比較 EOLR" --json
python verification/wd_ie_ai_01/run_harness.py "只看通過版並整理摘要"
```

輸入固定為 `fixtures/clean_sample_rows.json`（`meta.hygiene=clean`／`layer=L3`）。  
輸出＝文字整理結果；`write_back=false`／`live_api=false`。

## IE 畫面入口（可選）

本機 Flask 登入後：

1. IE 總表工具列 → **AI整理試跑**
2. 或直開 `/ie/ai-organize`

頁面只讀乾淨樣例（或你貼上的乾淨 JSON rows），呼叫 `POST /api/ie/ai/organize`。  
此 API **不**讀正式 IE 表當權威、**不**寫回任何 IE／Model 表；與既有 `/api/agent/query`（讀通過版總表）分開。

## 檔案

| 檔 | 用途 |
|---|---|
| `fixtures/clean_sample_rows.json` | 乾淨樣例輸入 |
| `organize.py` | 可再現整理邏輯 |
| `run_harness.py` | CLI |
| `ie_ai_organize.html`（repo 根） | IE 入口雛形頁 |
