# HANDOFF 2026-08-06（IE 線）—— 依 F-089 第 4 條九欄模板

> **下一棒第一件事在第 ⑨ 欄。** 本檔取代 `HANDOFF_20260805_IE_B.md`（那份停在 `54586cf`）。
> ★**第零步（辨機 ＋ 獨佔）每次換場都要重做，不得沿用本檔。**

---

## ① 接手點 sha

| 項 | 值 |
|---|---|
| **出口** | **`dfcfe16`**（`git ls-remote origin refs/heads/mp-on-model-fill` 逐字元一致）|
| 本輪 commit | `d9c9e72`（收檔一批）→ `55a0ca9`（七幕對照表）→ `dfcfe16`（收檔二批）|
| 閘門 | 每顆 commit → `data_leak_gate.py` **獨立判 exit code** → push → `ls-remote` 複驗 |

★**別信這行 sha**，接手時當場跑 `rev-parse HEAD` vs `ls-remote` 對（R25：手寫快照會腐爛）。

## ② 分支與 worktree

`mp-on-model-fill` ／ `D:\smartpn-mp-model-wt`（主庫 `D:\smartpn-core-clean`）／機器 **B（NB-Jim）**
臨時樹 `D:\smartpn-mp-bisect-wt` **仍在、本輪未刪**（有 2 個非本輪產生的未提交截圖，`remove` 需 `--force` 會丟掉它們）。
埠只用 5010/5797/5798；5020 全程未碰。

## ③ 環境變數

```cmd
set ATLAS_LEAK_VOCAB=D:\smartpn-secrets\leak_vocab.txt
set ATLAS_RECON_DIR=D:\smartpn-secrets\real_db_for_recon
```

## ④ 跑法

```cmd
python flask_backend\tests\test_d3_gongcai_zone.py     :: 15 綠/0 紅（★D-3b 改 15 欄後期望值要改）
python flask_backend\tests\test_d4_post_dynamic.py     :: 15 綠/0 紅
python flask_backend\tests\test_t1_full_fill.py        :: 21 綠/0 紅（★幕二期望值要重算）
python flask_backend\tests\test_c007c_crud_six.py      :: 30 綠/0 紅
python flask_backend\tests\test_c007c_role_journeys.py :: 55 綠/0 紅（幕三，引用不重造）
python flask_backend\tests\test_r11_lock_flow.py       :: 33 綠/0 紅（幕五，引用不重造）
```

## ⑤ 已完成與實得

| 項 | 實得 |
|---|---|
| **收檔（兩批）** | zip 31 檔；非 xlsx 26 個進 repo；**xlsx 4 個全在 repo 外**（`D:\smartpn-secrets\JIM_SOURCE_FILES\`）；地基合併 **116→127 條**、`294 insertions / 0 deletions`、**逐條消失數 0** |
| **F-129／F-130** | 引用檢查規則 ＋ 收檔與三條裁定的權威表述（含 D-3 vs CSV 差異表、STF 除數更正）|
| **七幕對照表** | `T1_ACTS_VS_TESTS.md` —— **真正要補的只有 7 條斷言 ＋ 1 批期望值重算**，省約 90% 的工 |
| **裁定落檔** | PR-113／116／118 結案；PR-120 新增 |

## ⑥ 未完成（隊列 2~11 全部未動工）

| # | 項 | 前置 |
|---|---|---|
| 2 | **D-3b 同材共裁改 15 欄**（照 `IE_SPEC.csv`）| ✅ CSV 已在 repo，可直接做 |
| 3 | 幕二期望值重算 → 重跑 `test_t1_full_fill` | ✅ 原版劇本已在 repo |
| 4 | 幕四補「同材共裁兩步鏈真點聯動」| 需先做 2 |
| 5 | 幕五確認 5-5「繞過前端直打 API」有無涵蓋 | 可直接做 |
| 6 | 幕七新寫四條（7-2/7-3/7-4/7-5）| 可直接做 |
| 7 | 幕一補 1-7 唯讀零可改入口 | 可直接做 |
| 8 | **I-UI 介面層** | 🔴 **`IE_UI_SPEC.md` 不在 repo**（F-129 ③）|
| 9 | I-B1 越文 | 範圍中樞已定死 |
| 10 | I-G 截圖（含十一種狀態）| 需先做 8 |
| 11 | I-H 出包（授權 ＝ PR-114）| 需先做 10 |

## ⑦ 既有紅 ＋ 未結紅線

| 項 | 狀態 |
|---|---|
| 🔴 **`00_HANDOFF/archive/BIANZHI_SPEC.md`** | **紅線 3 未結**：ART 料號 2、鞋型 1。中樞代號化了頂層 `BIANZHI_SPEC.md`，**漏了 `archive/` 的同名副本**。已依 R1 圍堵（原檔入 secrets、repo 內還原）。**Downloads 已無更新的包** |
| `test_ie_input_mother_flow.py` 33/4 ／ `test_c007c_newbie_3min.py` 20/2 | **既有**（前棒機械判定），PR-109 待裁 |

★**本輪未製造任何新的未解紅。** origin 全程未被污染（三輪 gate、兩次 FAIL 都沒推）。

## ⑧ 待裁 → `PENDING_RULINGS.md`

| PR | 題 |
|---|---|
| PR-114 | I-H 的 release 推進 ＝ ②類，中樞明示授權，**署名入帳** |
| PR-119 | 存檔回應的衍生值對公式分區是錯的（既有形狀，影響裁斷機不只同材共裁）|
| **新** | ① `archive/BIANZHI_SPEC.md` 要代號化還是刪（與頂層重複，D-42）<br>② 幕六的「**W2 取數改接 16/0**」是哪一支測試？<br>③ **`test_r12_data_layer.py` 不在本分支**（`QUEUE_STATE` 記它綠 64/0）<br>④ **`IE_UI_SPEC.md` 不在 repo**，隊列第 8 項做不了 |

## ⑨ 下一棒第一件事

```cmd
:: 1) 第零步：辨機 + 獨佔（父進程鏈判自己 PID → worktree 鎖 → 二次取樣）
:: 2) 對接手點
git -C D:\smartpn-mp-model-wt rev-parse HEAD
git -C D:\smartpn-mp-model-wt ls-remote origin refs/heads/mp-on-model-fill
:: 3) 讀 T1_ACTS_VS_TESTS.md —— 它已經算好「只要補 7 條」
```

**然後直接做隊列第 2 項（D-3b 改 15 欄）**——它沒有任何前置阻塞，`IE_SPEC.csv` 已在 repo。

**15 欄的權威定義**（`IE_SPEC.csv` 中 `分區＝同材共裁` 的那 15 列，＝「結構 E」）：
序號／部件名稱(中)／部件名稱(越)／層數／片數／**操作時間(手工)**／連刀(1/2/4/6/8/16)／
寬放率%／**標準時間＝操作時間×(1+寬放率/100)÷連刀**／生產目標＝3600÷標時／
理論人數＝標時÷(3600÷EOLR)／實際人數／機器名稱(二層選單)／機器數量／材料名稱

★**我 D-3 原本推的刀數公式是錯的**（中樞裁定二已確認）——要拿掉 `cut_per_hour`／`normal_time`，
改成 `操作時間` 手填 ＋ 連刀除在標準時間那一步。原版劇本 D10 是驗收點：
`層2 片4 操作時間22 連刀2 寬放10 → 標時 22×1.1÷2 ＝ 12.1、理論人數 0.403`。

★**幕二期望值**：裁斷合計 **563.2**（非 583.2）／**STF 用 EOLR 190、除數 18.947**（非 30）／
裁斷機 **post 七組**（印线120 磨皮80 强式片皮60 削皮50 擦膠40 贴补强30 涂边20 ＝ 380）。
