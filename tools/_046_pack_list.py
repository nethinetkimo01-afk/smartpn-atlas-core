# -*- coding: utf-8 -*-
r"""往來 046 第三項:`5_產出\更新包\` 第一層逐項列 名稱 / 類 / 檔數 / 大小(只讀)。
類:留(SmartPN_Install_129、_自驗 證據夾、Jim驗收清單_*.md —— 046 第三項第 1 節點名)
    交 Jim 判(046 點名的包副本:129上線_複製這個_*、第N批_*、GD-M4各版;另 129上線包_預演_*、_待發布 名稱看得出是包,一併列,標「執行端歸入」)
    其餘(046 沒點名,不在本項處置內,照舊不動)
只量「交 Jim 判」的項;其餘寫「未量」—— 本工具不做類 3 重活。輸出 markdown 表到 stdout。"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\smartpn-datacenter\DC\5_產出\更新包'


def kind(n):
    if n == 'SmartPN_Install_129' or n.endswith('_自驗') or re.match(r'Jim驗收清單_.*\.md$', n):
        return '留(046 點名)'
    if n.startswith('129上線_複製這個_') or re.match(r'第\d+批_', n) or n == 'GD-M4各版':
        return '交 Jim 判(046 點名)'
    if n.startswith('129上線包_預演_') or n == '_待發布':
        return '交 Jim 判(執行端歸入:名稱看得出是包;046 寫「等」)'
    return '其餘(046 沒點名,不動)'


def measure(p):
    if os.path.isfile(p):
        return 1, os.path.getsize(p)
    n = b = 0
    for dp, dns, fns in os.walk(p):
        for f in fns:
            n += 1
            if n > 10000:
                return None, None
            b += os.path.getsize(os.path.join(dp, f))
    return n, b


rows = []
for n in sorted(os.listdir(ROOT)):
    # 只量「交 Jim 判」那幾項(合計約 5 千檔);其餘不量,寫未量 —— 整夾 2.8 萬檔,全量 = 類 3 重活,本項不需要
    c, b = measure(os.path.join(ROOT, n)) if kind(n).startswith('交') else (None, None)
    rows.append((kind(n), n, c, b))
order = {'留': 0, '交': 1, '其': 2}
rows.sort(key=lambda r: (order[r[0][0]], r[1]))
print('| 處置 | 名稱 | 檔數 | 大小 |')
print('|---|---|---:|---:|')
tot = {}
for k, n, c, b in rows:
    print('| %s | `%s` | %s | %s |' % (k, n, '未量' if c is None else '{:,}'.format(c),
                                     '未量' if b is None else '%.1f MB' % (b / 1048576)))
    t = tot.setdefault(k[:2], [0, 0, 0])
    t[0] += 1
    if c is not None:
        t[1] += c
        t[2] += b
print()
for k, (i, c, b) in tot.items():
    print('- %s:%d 項、%s 檔、%.1f MB' % (k, i, '{:,}'.format(c), b / 1048576))
