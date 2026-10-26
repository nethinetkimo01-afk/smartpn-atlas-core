# -*- coding: utf-8 -*-
r"""跑 · M1 紅向 階段回報(第 1~50 條)交中樞的兩筆 → 待中樞裁 append(只加不改)。編號接最後一筆。用法:python tools\_redrun_pending_b05.py"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\5_產出\待中樞裁_20261017起.md'
t = io.open(P, encoding='utf-8').read()
if '跑 · M1 紅向 · 判法第 7 點遇到【量表 / 報告那一面】的道' in t:
    print('[X] 已寫過')
    sys.exit(2)
last = max(int(m) for m in re.findall(r'^\| (\d+) \|', t, re.M))
SRC = '`5_產出\\031_往來\\跑M1紅向\\階段回報_第1至50條_20261026.md` 第四節'
ROWS = [
    ('往來 053 第一項 · 跑 · M1 紅向 · 判法第 7 點遇到【量表 / 報告那一面】的道',
     '紅向欄裡有一型道寫的是【換判準 / 只量一半 / 分趟量 / 報告只寫存檔成功】,病在量表或報告,不是受測物;執行端不造、記跑不了。判法第 7 點「一條的判定 = 各道最差」⇒ 這些條永遠到不了有效翻紅,即使受測物那一面每一道都翻了(實得:第 41~46 條受測物那一面 44 道全部有效翻紅,6 條的判定全是跑不了)。第 1~50 條合計:條 有效翻紅 19 / 不翻紅 10 / 跑不了 21;道 有效翻紅 225 / 不翻紅 18 / 跑不了 61',
     '判法 `5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md` 第 7 點(跑之前寫死);往來 031 第四項;' + SRC,
     '照現行判法照跑,判法一字沒改。中樞裁:這一型要不要另列一類、或不計入條的判定;不裁就照現行判法跑完 545 條'),
    ('往來 053 第一項 · 跑 · M1 紅向 第 50 條 §功能07 ①【未解】',
     '「只改畫面不寫庫」那一道兩趟都環境崩:第一趟 14:31 Page.goto /ie-list 30 秒逾時;第二趟 14:55 BrowserType.launch 180 秒逾時(瀏覽器起不來);兩趟都沒走到破壞那一點(實得:`9_待刪\\redrun\\b05\\f_um_nowrite\\b11_func.json` 的「錯」欄)',
     '`00_中樞必讀.md` 二「一項卡超過兩圈不試第三圈:查根因,查不出才准擱置並標【未解】」;' + SRC,
     '不試第三趟;根因沒查出單一原因(候選:這台記憶體 / 瀏覽器起動慢,同一趟 heavy 開場可用 1790 MB 上下)。記跑不了,其餘道照常'),
]
lines = ['| %d | %s | %s | %s | %s |\n' % (i, a, b, c, d) for i, (a, b, c, d) in enumerate(ROWS, start=last + 1)]
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + ''.join(lines))
for ln in lines:
    print(ln[:160])
