# -*- coding: utf-8 -*-
"""第 22 批收尾:檢查點帳第 254 筆(佇列那一列與 00_現在狀態 那一句已另改)。上一筆編號必須 = 253,不重複寫。"""
import datetime
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
s = io.open(P, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'(?m)^\| (\d+) \|', s)]
assert nums and nums[-1] == 253, nums[-3:]
now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
row = ('| 254 | %s | 跑 · M1 紅向 第 22 批(第 211~220 條;10 條:有效翻紅 0、不翻紅 1、跑不了 9;80 道:有效翻紅 21、不翻紅 1、跑不了 58;'
       '不翻紅 = 第 219 條 §19-1(19-1 表上刪一列 ⇒ ① 仍過,量表 7 列寫死);依據 031 第四項 order_gate exit 0(動手前跑);'
       '213 / 214 / 218 / 219 / 220 借 acc_032_recheck_b08 seg07 / 09 / 10 / 11 / 12(b08 scan、gates 本輪經 heavy 類 4 重量,HEAD 15e9672);'
       '211 / 212 / 215 / 216 / 217 自寫量表(四條母體沒指名照實記量不到,215 量 16-7 表本身);5140 station.db 開場 = 收尾 f07dd7e3384179f2) '
       '| `5_產出/031_往來/跑M1紅向/第22批_結果_20261027.md` | Drive 按檔名查:待同步,本機兩件齊先記,同步後補 id |\n' % now)
if not s.endswith('\n'):
    s += '\n'
io.open(P, 'w', encoding='utf-8', newline='').write(s + row)
print('已寫第 254 筆', now)
