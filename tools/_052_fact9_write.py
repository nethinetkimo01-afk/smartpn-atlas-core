# -*- coding: utf-8 -*-
"""往來 052 第 71 筆:00_事實表.md 第 9 件現行值照實得更正(中樞裁定)。舊現行值 / 舊確認狀態 / 舊出處整段搬進最右欄(髒)最前面,一個字不刪。
改前全文備份到 DC\\5_產出\\052_裁定十筆\\第71筆_事實表_改前.md。用法:python tools\\_052_fact9_write.py"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
F = os.path.join(DC, '00_事實表.md')
OUT = os.path.join(DC, '5_產出', '052_裁定十筆')
NEW_VAL = '5140 `station.db` 實得有通用名 `admin`(角色 admin)一個;測試帳號 manager / editor / viewer 已刪未補'
NEW_ST = '`中樞裁定`'
NEW_SRC = ('往來 052 第一項第 71 筆裁定(中樞裁定;Jim 2026-10-12 逐字「資料正確性第一」)。實得:執行端 2026-10-26 08:58:47 '
           '唯讀實查 `D:\\smartpn-station\\station.db`(`mode=ro`,`tools\\_052_fact9.py`;庫 mtime 2026-10-20 13:34:21):'
           '`sys_users` 共 13 列;帳號名 admin 在(角色 admin)、manager / editor / viewer 三個都不在 → '
           '`5_產出\\052_裁定十筆\\第71筆_station_db實查.txt`。密碼:不記錄')

text = open(F, encoding='utf-8').read()
lines = text.split('\n')
hit = [i for i, ln in enumerate(lines) if ln.startswith('| 9 | 開發站的測試帳號與密碼 |')]
assert len(hit) == 1, '第 9 件找到 %d 列' % len(hit)
i = hit[0]
c = lines[i].split(' | ')
assert len(c) == 6 and c[0] == '| 9' and c[5].endswith(' |'), '第 9 件格數不是 6:%d' % len(c)
old_val, old_st, old_src, dirty = c[2], c[3], c[4], c[5][:-2]
moved = ('【2026-10-26 往來 052 第 71 筆以前的現行值,整格搬來】現行值「%s」,確認狀態 %s,出處「%s」<br>' % (old_val, old_st, old_src))
lines[i] = ' | '.join([c[0], c[1], NEW_VAL, NEW_ST, NEW_SRC, moved + dirty]) + ' |'
os.makedirs(OUT, exist_ok=True)
bak = os.path.join(OUT, '第71筆_事實表_改前.md')
shutil.copyfile(F, bak)
new = '\n'.join(lines)
open(F, 'w', encoding='utf-8', newline='').write(new)
# 核對:舊格每一段文字在新檔都找得到(只搬不刪)
chk = all(s in new for s in (old_val, old_src, dirty))
print('第 %d 行已改;改前備份 %s;舊現行值 / 出處 / 髒欄在新檔都找得到 = %s' % (i + 1, bak, chk))
print('改前:' + text.split('\n')[i][:300])
print('改後:' + lines[i][:600])
sys.exit(0 if chk else 1)
