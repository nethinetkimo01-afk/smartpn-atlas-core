# -*- coding: utf-8 -*-
"""第 21 批收尾:00_現在狀態 那一句尾巴補階段回報第 151~200 條那一行(原句恰好 1 處、沒寫過才寫)。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\00_現在狀態.md'
OLD = '佇列 跑 · M1 紅向 已跑 210 / 545、還剩 34 批。'
NEW = OLD + ('「跑 · M1 紅向 階段回報 第 151~200 條(條 有效翻紅 8 / 不翻紅 4 / 跑不了 37 / 【要 Jim 裁】1;道 258 / 5 / 205;晚寫一批)」—— 寫好 → '
             '`5_產出\\031_往來\\跑M1紅向\\階段回報_第151至200條_20261027.md`。')
s = io.open(P, encoding='utf-8', newline='').read()
assert s.count(OLD) == 1, s.count(OLD)
assert '階段回報 第 151~200 條' not in s, '已寫過'
io.open(P, 'w', encoding='utf-8', newline='').write(s.replace(OLD, NEW))
print('改了', P)
