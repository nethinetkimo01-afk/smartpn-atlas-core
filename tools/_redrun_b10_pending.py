# -*- coding: utf-8 -*-
"""待中樞裁 append 第 89 筆(跑 · M1 紅向 第 51~100 條階段回報 第四節第 1 點)。先驗上一筆 = 88、沒寫過。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\5_產出\待中樞裁_20261017起.md'
s = io.open(P, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'^\| (\d+) \|', s, re.M)]
assert nums and max(nums) == 88, nums[-3:]
assert '第 97 條 ②、第 100 條 ①' not in s, '已寫過'
nl = '\r\n' if '\r\n' in s else '\n'
row = ('| 89 | 往來 053 第一項 · 跑 · M1 紅向 第 10 批 第 97 條 ②、第 100 條 ① | 破壞有造上去(狀態斷言先過:第 97 條覆蓋層拿掉品包後 expected_zones 品包來源 []、EXTRA_ZONES [];'
       '第 100 條刪版不跳框、那一版第一下就被刪,沒有 #atlas-dlg),借來的判定(逐字照抄「查 · 已實作退回」第 21 批 315、第 22 批 321)過 / 不合算得出不合,'
       '但同一行組說明字取 `[0]` / `[\'title\']` ⇒ IndexError / KeyError ⇒ 照判法記「破壞後量測程式例外 ⇒ 跑不了」(實得:`5_產出\\031_往來\\跑M1紅向\\第10批_結果.jsonl` 第 7、10 段) | '
       '`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md` 第 5 步表格(量不到 ⇒ 跑不了);`5_產出\\031_往來\\跑M1紅向\\階段回報_第51至100條_20261026.md` 第四節 | '
       '判法、判定一字沒改。中樞裁:這一型要不要另立一類(例「有效翻紅,量表說明字崩」);不裁就照現行判法記跑不了 |')
if not s.endswith(nl):
    s += nl
io.open(P, 'w', encoding='utf-8', newline='').write(s + row + nl)
print('已 append 第 89 筆')
