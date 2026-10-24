# -*- coding: utf-8 -*-
r"""往來 045:待中樞裁 append(只加不改)。編號接最後一筆。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\5_產出\待中樞裁_20261017起.md'
t = io.open(P, encoding='utf-8').read()
last = max(int(m) for m in re.findall(r'^\| (\d+) \|', t, re.M))
ROWS = [
    ('往來 045 第三項 · 五筆待裁(+第 6 筆)整項',
     'order_gate check 045「五筆待裁」exit 1:「缺 判準乾跑表(該項底下沒有「乾跑表 開始」標記;``` 內的不算)」。該項內文出現「判準」(第 4 筆、第 5 筆談 order_gate / close_chrome 的判法)⇒ 034 第一項的乾跑閘要標記。',
     '`_協定.md` 四-2(034 第一項逐字:「沒有這對標記…⇒ order_gate exit 1」);045 第三項',
     '照協定不執行第三項任何一筆(含第 1 筆「查 · 已實作退回」急 2、第 6 筆確認框字面改「等所有人存檔 3 分鐘…最多 15 分鐘」、第 5 筆 042 補一行)。`00_任務順序.md` 該線急欄仍空白 ⇒ 門鈴佇列那條路仍擋下。中樞補乾跑表(或開新號明示不需要)即可執行'),
    ('往來 045 第二項 · `5_產出\\更新包\\` 移走',
     '045 前提「DC 這份是副本,正本在共享」被實得推翻:`tools\\build_update_pack.py` 第 14 行 `BASE_MANIFEST` = `5_產出\\更新包\\SmartPN_Install_129\\payload\\MANIFEST.json`(移走就出不了任何更新包,含 045 第一項要出的 129 包);程式樹另 23 支工具寫死這個路徑;第一層 53 項裡 14 項是「_自驗」證據夾 + `Jim驗收清單_*.md`',
     '045 第二項第 2 節(裁移)與第 4 節(驗收依據動了就毀掉);三紅線第 2 條(前提被真資料推翻)',
     '整夾沒移(562.3 MB / 28,373 檔),其餘照移;preflight 第 21 項那 960 筆因此仍在。可選:只移第一層確定是包副本的項,或先把基準清單改指共享那一份 —— 中樞裁,執行端不選'),
    ('往來 045 第二項 · `9_待刪\\acc024_seg\\`',
     '10-22 建(不是今天)⇒ 判準上該移;但它是往來 024 分段重活的跨段狀態(`_協定.md` 五 A-4 第 5 條「從下一段接著跑」),024 第一項仍【未解】',
     '045 第二項第 2 節;`_協定.md` 五 A-4 第 5 條',
     '保守留下(2 檔,很小);中樞裁留或移'),
    ('往來 045 第二項 · 216 個空資料夾',
     '空資料夾判準上該移,216 個 `rmdir` 全部 PermissionError 13;抽查 4 個都是 `ReadOnly, Directory`、子項 0',
     '045 第二項第 2 節「空資料夾」',
     '沒改屬性、沒移、目的地沒建空殼;清單在 `DC\\9_待刪\\045_space_seg\\state.json` 的 `C6_failed`。要不要先清唯讀屬性再移,中樞裁'),
    ('往來 045 第一項 · `ie_list.html` `refreshUpdateKey` 的 field_lock 句',
     '第 1022 行 `else if(s.field_lock && ME.role!==\'admin\')` 還在。它不在 `initUpdateKey`(045 點名不動的是那一支),後端已不回 field_lock ⇒ 那一支永遠走不到(死碼)',
     '045 第一項第 3 節第 2 點「前端 initUpdateKey 不動」;`00_中樞必讀.md` 二「系統不得有指令沒有的」',
     '沒改(照「前端不動」);要不要清掉交中樞。另:sim129 新程式要等 Jim 按 sim129 更新鈕才真跑(不得關行程 ⇒ 不能重起),那一段【未驗】'),
]
lines = []
for i, (a, b, c, d) in enumerate(ROWS, start=last + 1):
    lines.append('| %d | %s | %s | %s | %s |\n' % (i, a, b, c, d))
if not t.endswith('\n'):
    lines[0] = '\n' + lines[0]
io.open(P, 'a', encoding='utf-8').writelines(lines)
print('寫入第 %d ~ %d 筆' % (last + 1, last + len(ROWS)))
