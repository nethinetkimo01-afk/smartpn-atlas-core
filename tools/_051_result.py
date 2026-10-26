# -*- coding: utf-8 -*-
"""往來 051 第一項結果檔:改前改後(git diff -U0 逐字)+ 紅向輸出逐字(test_051_hubself.py 落檔)+ 乾跑表三格實數。用法:python tools\\_051_result.py"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = r'D:\smartpn-datacenter\DC\5_產出\051_閘第22項\051第一項_結果_20261026.md'
TEST = r'D:\smartpn-datacenter\DC\9_待刪\test_051.txt'
diff = subprocess.run(['git', 'diff', '-U0', '--', 'tools/preflight.py', 'tools/order_gate.py'], cwd=ROOT,
                      capture_output=True, encoding='utf-8', errors='replace').stdout
test = io.open(TEST, encoding='utf-8').read()
hit_line = next(ln for ln in test.split('\n') if '份中命中' in ln).strip()
scope_line = next(ln for ln in test.split('\n') if '實際套的範圍' in ln).strip()
os.makedirs(os.path.dirname(OUT), exist_ok=True)
md = '''# 往來 051 第一項 · preflight 加第 22 項:工單缺「中樞自驗」段即紅 —— 結果

> 工單:`2_指令\\00_中樞與執行端往來\\051_中樞_閘加一項_工單必須有中樞自驗段_20261026.md`
> order_gate:`python tools\\order_gate.py check 051 "preflight 加第 22 項"` ⇒ exit 0。順序照 053 第三節:052 → 053 → **051**。

## 一 · 做了什麼

- `tools\\preflight.py` 加第 22 項 `c_hubself`:往來資料夾裡**未回報、編號 051 起**的 `NNN_中樞_*.md`,每一則要有「## 中樞自驗」段、底下 ≥ 4 條編號項(`1.` 起頭)、每一條非空;缺段 / 少於 4 條 / 任一條空白 ⇒ 不過。``` 區塊裡的不算。回報檔不適用。`ITEMS` 開放 `--items 22` 單獨跑。
- `tools\\order_gate.py` `check`:編號 051 起的工單,自驗段不過 ⇒ `拒絕執行:… 中樞自驗閘不過 —— <缺什麼>`、exit 1,**整則**不得執行(比照已讀閘的位置,在逐項三欄之前判)。新增 `hubself <檔>` 子命令(不看編號,紅向用;同一支 `hubself_problem`)。
- **1~21 項判準一字沒動**(diff 只有新增;唯一改到的既有行是 `run()` 的清單尾巴加 `c_hubself(dc)`、`ITEMS` 第 21 項那一行行尾的 `}` 改成 `,`)。

### 兩處判斷(照實寫,交中樞看)

1. **標題「逐字」的判法**:051 第 1 點寫標題要「逐字是 `## 中樞自驗`」,但 **051 本檔的標題是「## 中樞自驗(本則自己先照做一次)」**,而紅向 1 要求它是綠。兩句同時成立的最窄寫法:`## 中樞自驗` 後面**只准再跟一個括號說明**;「## 中樞自驗段」之類一律紅(邊界 b 實測紅)。中樞若要的是一字不多,改成拿掉括號那一段即可 —— 但那樣 051 本檔會紅。
2. **生效範圍 = 編號 051 起**:依 051 第二節「050 照原樣跑,本項對它不適用(它在本項上線之前就送出)」。preflight 第 22 項只看未回報的 051 起工單(同第 20 項已讀閘的做法);`hubself` 子命令不看編號。

## 二 · 改了哪幾行(git diff -U0,改前 `-` / 改後 `+`,逐字)

```diff
''' + diff + '''```

## 三 · 紅向(指令與輸出逐字;`tools\\test_051_hubself.py`,副本在 `DC\\9_待刪\\gate051_probe\\`)

051 指定的五條 = 紅向 1~4 + 第 5 點「任一不符不得上線」;另加對照組(副本原樣 ⇒ order_gate exit 0,證明紅向 2 的 exit 1 來自自驗閘)與邊界 a(只剩 3 條)、b(標題不逐字)、c(整段包進 ```)。**8 / 8 合** ⇒ 第 5 點不觸發,上線。

```
''' + test + '''```

## 四 · 乾跑表三格實數

| 判準 | 改之前 | 改之後(實數) | 出處 |
|---|---|---|---|
| 「缺中樞自驗段」套在往來現存的 `NNN_中樞_*.md`(不看編號) | 閘不存在 ⇒ 0 | ''' + hit_line.replace('|', '/') + '''(050 以前全缺,051、052、053 有) | 上面〈三〉乾跑表段逐檔列 |
| 第 22 項實際套的範圍(未回報、051 起) | — | ''' + scope_line.replace('|', '/') + ''' | 同上 |
| preflight 項數 | 21 | 22(`run()` 清單 22 個;`--items 22` 單跑:「第 22 項過(未回報的中樞工單(051 起)1 則中樞自驗段都齊)」) | `python tools\\preflight.py --items 22` |
| 既有 1~21 項的判準 | 不變 | 不變(diff 只有新增) | 〈二〉 |

回歸:`test_033_readgate.py` 5 / 5、`test_034_dryrun.py` 5 / 5(order_gate 改過,已讀閘與乾跑閘照舊)。

## 五 · 守的線

沒改 1~21 項判準、沒加例外清單、沒重發舊工單、沒刪資料;沒碰 129、共享資料夾、`.git` 設定;沒關任何行程。
'''
io.open(OUT, 'w', encoding='utf-8', newline='').write(md)
print('已寫', OUT, len(md))
