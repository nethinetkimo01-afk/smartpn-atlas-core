# Atlas (`atlas/`) — first + second knife

Logic shell + **clickable KEEP page-job mock** for SmartPN **Atlas** (≠ IE / 編制). Formal SaaS instance = **none yet**.

## Knives

| Knife | What |
|---|---|
| **First** | 37 labels · 15 KEEP page jobs · internal routes · #102 A/B/C · find-same/similar |
| **Second** | Order-chain fixture runner · clickable page-job shell · wire #102 + find-match into Register→…→Exchange→BOSS |

## Modules

| Path | Role |
|---|---|
| `fields.py` | 37 Demo form-labels + source cite |
| `page_jobs.py` | 15 KEEP page jobs |
| `routes.py` | Internal page-job route keys only — **not** HTTP paths |
| `share_allowlist.py` | #102 field×account · A pass / B 報廢 / C adapter-only |
| `find_match.py` | 找同＝identical · 找相似＝similar · no scores |
| `fixtures.py` | Demo／sim fixtures（模擬用） |
| `order_chain.py` | Acceptance order-chain runner |
| `shell/` | Clickable mock · `index.html` + `chain_state.json` |

## Clickable shell（第二刀）

```bash
python3 -m atlas.shell.build_shell_data
cd atlas/shell && python3 -m http.server 8765
# open http://127.0.0.1:8765/  → hash routes = atlas.page.* only
```

Hash navigation uses internal `route_key` values (e.g. `#atlas.page.journey.register`).
This is **not** an invented product HTTP API / port / URL contract.

## HARD

- Install = **NO** · Pack19 **HOLD** · no tip
- Do **not** invent endpoint / port / URL / I/O formulas / match scores
- F6 / F7 parked · PRIVATE-by-default · wholesale take = protection model failed
- §6 / §6.1: no Demo tip visual / column-order / pagination redesign（本殼＝頁職 mock）

## Self-test

```bash
python3 -m unittest discover -s atlas/tests -v
python3 -m atlas.order_chain
```
