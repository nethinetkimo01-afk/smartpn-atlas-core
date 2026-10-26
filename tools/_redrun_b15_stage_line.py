# -*- coding: utf-8 -*-
"""00_現在狀態:第 15 批那一句後面接階段回報第 101~150 條那一句(原句恰好 1 處)。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\00_現在狀態.md'
s = io.open(P, encoding='utf-8', newline='').read()
old = '佇列 跑 · M1 紅向 已跑 150 / 545、還剩 40 批。'
assert s.count(old) == 1, s.count(old)
assert '階段回報 第 101~150 條' not in s
new = old + ('「跑 · M1 紅向 階段回報 第 101~150 條(條 有效翻紅 13 / 不翻紅 2 / 跑不了 34 / 【要 Jim 裁】1;道 158 / 2 / 67)」—— 寫好 → '
             '`5_產出\\031_往來\\跑M1紅向\\階段回報_第101至150條_20261027.md`;交中樞一筆進待中樞裁第 90 筆。')
io.open(P, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('改了')
