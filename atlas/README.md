# Atlas (`atlas/`) — Supplier gold shell + Customer face mock

Logic + **Supplier Portal 金樣殼** + **客戶面第一殼【mock】** for SmartPN **Atlas** (≠ IE / 編制). Formal SaaS Install = **NO**.

## Knives

| Knife | What |
|---|---|
| **First** | 37 labels · 15 KEEP page jobs · internal routes · #102 A/B/C · find-same/similar |
| **Second → hub fix** | Order-chain runner · shell **對齊 Supplier 金樣**（`view-raw`／`view-secondary`）· 禁客人旅程亂殼 · wire #102 + find-match |
| **Customer face** | 客戶面首屏／進場／BOSS 錢語殼 · **分離入口** · ≠ Supplier view-* 正本 |
| **Customer journey** | 權限／找同＋交換請求／Mapping 簽署＋空／錯態讀者語 · 禁 invent 分數／錯誤碼／endpoint |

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
| `gold_strings.py` | Supplier CLEAN gold cells（§6.2） |
| `customer_face_strings.py` | 客戶面首屏／進場／BOSS／權限／找同／交換／Mapping／空錯態字串（【mock】） |
| `shell/` | Supplier Portal 金樣殼 · `index.html` + `chain_state.json` |
| `shell/customer/` | 客戶面第一殼 · `index.html`（分離入口） |

## Clickable shell（Supplier 金樣）

```bash
python3 -m atlas.shell.build_shell_data
cd atlas/shell && python3 -m http.server 8765
# open http://127.0.0.1:8765/  → title = SmartPN Atlas — Supplier Portal
```

- 建統一料號＝**供應商** `view-raw`（原物料）＋`view-secondary`（二次加工）· `regenSpn` → `SPA-MAT-` · COMP=`SPA-COMP-XXXX`
- Hash＝內部 `atlas.page.*` only（≠ invent 產品 HTTP path／埠契約）
- 訂單鏈 chip ＋ 驗收自測：找同／找相似、#102 A/B/C

## Clickable shell（客戶面 · 分離入口）

```bash
cd atlas/shell && python3 -m http.server 8765
# open http://127.0.0.1:8765/customer/  → title = SmartPN Atlas — 客戶面
# hash：#customer.face｜register｜boss｜permissions｜findsame｜exchange｜mapping｜xempty｜xerror｜empty｜error
```

- 首屏＝品牌先＋一句＋短支持＋一 CTA 組＋一 dominant visual plane
- CTA → 註冊／進場 或 看老闆結果（錢語數字標【mock】）
- 旅程＝權限與可見＋找同／找相似＋**提出交換請求**（OPT-IN 收據 · 未簽不交換）＋**Mapping 簽署狀態**
- 空態／錯態＝讀者語【mock】· 交換空／錯複用同模式 · **禁 invent** 錯誤碼／endpoint
- **≠** Supplier Portal · **禁**把 `view-*` 當客戶面正本 · Install=**NO** · wire≠PASS

## HARD

- Install = **NO** · Pack19 **HOLD** · no tip invent
- Do **not** invent endpoint / port / URL / I/O formulas / match scores
- F6 / F7 parked · PRIVATE-by-default · wholesale take = protection model failed
- §6.2：建碼頁逐格對 Supplier 金樣 · 禁「看起來差不多」客人旅程殼
- 客戶面美化**不**改壞供應商金樣測

## Self-test

```bash
python3 -m unittest discover -s atlas/tests -v
python3 -m atlas.order_chain
```
