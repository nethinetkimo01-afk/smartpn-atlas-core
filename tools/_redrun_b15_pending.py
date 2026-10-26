# -*- coding: utf-8 -*-
"""第 15 批:待中樞裁加第 90 筆(5140 庫 model_key 全空讓 C-956 工具量不到)。先驗上一筆是 89、沒寫過。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\5_產出\待中樞裁_20261017起.md'
s = io.open(P, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'^\| (\d+) \|', s, re.M)]
assert nums[-1] == 89, nums[-3:]
assert '| 90 |' not in s
nl = '\r\n' if '\r\n' in s else '\n'
row = ('| 90 | 往來 031 第四項 · 跑 · M1 紅向 第 15 批 第 144 條 ①-乙、第 146 條 ③、第 147 條 ② | '
       '5140 庫(唯讀複本,2026-10-27 04:06)model 表 96 列 model_key 全是空字串 ⇒ C-956 工具 `_c956_qie.one_model_key()` 炸 Bad「對照組②不成立:model 表撈不到 model_key」'
       '⇒ 第 144 條 ①-乙(⟦值⟧ → ⟦值⟧ 那一件,工具自己拿 model_key 當 v0)、第 146 條 ③(分類器那一道,原樣當場重跑整支沒跑完)量不到;'
       '第 147 條 ② 表上字面 GD-M1 已不在庫裡 ⇒ 分類器現判 S_固定部分不成句(該判成 D_純資料值)⇒ 基線不合 '
       '(實得:`5_產出\\031_往來\\跑M1紅向\\第15批_結果.jsonl` 第 4、6、7 段) | '
       '`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md` 第 2 步(基線本身不過 ⇒ 跑不了)、第 5 步表格(量不到 ⇒ 跑不了);'
       '`5_產出\\031_往來\\跑M1紅向\\階段回報_第101至150條_20261027.md` 第四節第 2 點 | '
       '判法、判定、庫、工具一字沒改;量表照工具原樣取值,沒另挑值頂替。中樞裁:是 5140 庫要補 model_key、還是條文 / 工具的取值要改;不裁就照現行判法記跑不了 |')
if not s.endswith(nl):
    s += nl
io.open(P, 'w', encoding='utf-8', newline='').write(s + row + nl)
print('已加第 90 筆')
