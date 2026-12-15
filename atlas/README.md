# Atlas first knife + K2 (`atlas/`)

Logic shell for SmartPN **Atlas** (≠ IE / 編制). Formal SaaS instance = **none yet**.

## What this package includes

| Module | Role |
|---|---|
| `fields.py` | 37 Demo form-labels + source cite (`1Q_PXU…`) |
| `page_jobs.py` | 15 KEEP page jobs (plain job text + coverage) |
| `routes.py` | Internal page-job route keys only — **not** HTTP paths |
| `share_allowlist.py` | #102 field×account allowlist · A pass / B 報廢 / C adapter-only · **欄位資料夾** folder→fields→account (permission UX REQUIRED) |
| `find_match.py` | 找同＝identical · 找相似＝similar · no scores |
| `composite_pricing.py` | **K2** 組合物料：計算／實際單價＋LT · Requests 帶入 · cite pricing-lt-locked |

## HARD

- Install = **NO** · Pack19 **HOLD** · no tip
- Do **not** invent endpoint / port / URL / I/O formulas / match scores
- F6 / F7 parked · PRIVATE-by-default · wholesale take = protection model failed
- §6 / §6.1: no visual / column-order / pagination changes in this knife
- Ratio＝永遠寬比？／SaaS 同頁職＝**【未鎖】** · do not invent

## Self-test

```bash
python3 -m unittest discover -s atlas/tests -v
```
