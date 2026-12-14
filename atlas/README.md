# Atlas (`atlas/`) — first knife + hub acceptance Supplier gold shell

Logic + **Supplier Portal 金樣殼** for SmartPN **Atlas** (≠ IE / 編制). Formal SaaS Install = **NO**.

## Knives

| Knife | What |
|---|---|
| **First** | 37 labels · 15 KEEP page jobs · internal routes · #102 A/B/C · find-same/similar |
| **Second → hub fix** | Order-chain runner · shell **對齊 Supplier 金樣**（`view-raw`／`view-secondary`）· 禁客人旅程亂殼 · wire #102 + find-match |

## Modules

| Path | Role |
|---|---|
| `fields.py` | 37 Demo form-labels + source cite |
| `page_jobs.py` | 15 KEEP page jobs（建碼＝**供應商面**） |
| `routes.py` | Internal page-job route keys only — **not** HTTP paths |
| `share_allowlist.py` | #102 field×account · A pass / B 報廢 / C adapter-only |
| `find_match.py` | 找同＝identical · 找相似＝similar · no scores |
| `fixtures.py` | Demo／sim fixtures（模擬用） |
| `order_chain.py` | Acceptance order-chain runner |
| `shell/` | Supplier Portal 金樣殼 · `index.html` + `chain_state.json` |

## Clickable shell（Supplier 金樣）

```bash
python3 -m atlas.shell.build_shell_data
cd atlas/shell && python3 -m http.server 8765
# open http://127.0.0.1:8765/  → title = SmartPN Atlas — Supplier Portal
```

- 建統一料號＝**供應商** `view-raw`（原物料）＋`view-secondary`（二次加工）· `regenSpn` → `SPA-MAT-` · COMP=`SPA-COMP-XXXX`
- Hash＝內部 `atlas.page.*` only（≠ invent 產品 HTTP path／埠契約）
- 訂單鏈 chip ＋ 驗收自測：找同／找相似、#102 A/B/C

## HARD

- Install = **NO** · Pack19 **HOLD** · no tip invent
- Do **not** invent endpoint / port / URL / I/O formulas / match scores
- F6 / F7 parked · PRIVATE-by-default · wholesale take = protection model failed
- §6.2：建碼頁逐格對 Supplier 金樣 · 禁「看起來差不多」客人旅程殼

## Self-test

```bash
python3 -m unittest discover -s atlas/tests -v
python3 -m atlas.order_chain
```
