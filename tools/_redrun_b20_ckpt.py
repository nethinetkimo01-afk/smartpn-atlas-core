# -*- coding: utf-8 -*-
"""第 20 批收尾三處:佇列「跑 · M1 紅向」那一列(190 → 200 / 545、36 → 35)、00_現在狀態 那一句尾巴、檢查點帳第 252 筆。
數字一律從 第20批_結果.jsonl(每段取最後一筆)算,不手填。每處先驗原句恰好 1 處 / 上一筆編號 = 251,不重複寫。
用法:python tools\\_redrun_b20_ckpt.py [--dry]"""
import datetime
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
RES = DC + r'\5_產出\031_往來\跑M1紅向\第20批_結果.jsonl'
DRY = '--dry' in sys.argv
last = {}
for ln in io.open(RES, encoding='utf-8'):
    if ln.strip():
        r = json.loads(ln)
        last[r['seg']] = r
assert sorted(last) == list(range(1, 11)), sorted(last)
assert not [r for r in last.values() if r['判定'] == '紅向程式錯(不計)'], '還有紅向程式錯的段'
cnt = {'有效翻紅': 0, '不翻紅': 0, '跑不了': 0, '【要 Jim 裁】': 0}
dao = {'有效翻紅': 0, '不翻紅': 0, '跑不了': 0}
for r in last.values():
    cnt[r['判定']] += 1
    for d in r['道']:
        dao[d['判']] += 1
nof = '、'.join('第 %s 條 %s' % (r['n'], r['id'].split(' ')[-1]) for r in sorted(last.values(), key=lambda x: x['seg']) if r['判定'] == '不翻紅')
eff = '、'.join(r['id'].split(' ')[-1] for r in sorted(last.values(), key=lambda x: x['seg']) if r['判定'] == '有效翻紅')
summ = ('10 條:有效翻紅 %d%s、不翻紅 %d、跑不了 %d;%d 道:有效翻紅 %d、不翻紅 %d、跑不了 %d;不翻紅 = %s'
        % (cnt['有效翻紅'], ('(%s)' % eff) if eff else '', cnt['不翻紅'], cnt['跑不了'], sum(dao.values()), dao['有效翻紅'], dao['不翻紅'], dao['跑不了'], nof or '無'))
print(summ)
if DRY:
    sys.exit(0)


def rw(p, old, new):
    s = io.open(p, encoding='utf-8', newline='').read()
    assert s.count(old) == 1, '%s 原句 %d 處' % (p, s.count(old))
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
    print('改了', p)


rw(DC + r'\00_任務順序.md',
   '| 已跑 190 / 545 條(往來 031 第四項;第 1~19 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 36(每批 10 條) |',
   '| 已跑 200 / 545 條(往來 031 第四項;第 1~20 批結果在 `5_產出\\031_往來\\跑M1紅向\\`) | 35(每批 10 條) |')
rw(DC + r'\00_現在狀態.md',
   '佇列 跑 · M1 紅向 已跑 190 / 545、還剩 36 批。',
   '「跑 · M1 紅向 第 20 批(第 191~200 條;%s)」—— 做完 → `5_產出\\031_往來\\跑M1紅向\\第20批_結果_20261027.md`。佇列 跑 · M1 紅向 已跑 200 / 545、還剩 35 批。' % summ)
P = DC + r'\3_過程\檢查點帳.md'
s = io.open(P, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'^\| (\d+) \| 2026-', s, re.M)]
assert nums and nums[-1] == 251, '上一筆不是 251:%s' % nums[-3:]
assert '第 20 批(第 191~200 條' not in s, '已寫過'
nl = '\r\n' if '\r\n' in s else '\n'
row = ('| 252 | 2026-10-27 %s | 跑 · M1 紅向 第 20 批(第 191~200 條;%s;依據 031 第四項 order_gate exit 0(動手後才補跑,結果檔第三節照記);上一輪無聲死亡(死在 HTTP 主趟基線)後整批重做,上一輪半成品搬進沙盒 b20_上一輪殘留_20261027T1000 不沿用;'
       '193 / 195 借 acc_032_recheck_b06 seg13 / b07 seg02 在 5140 庫線上複本上造破壞;196 / 197 / 200 借 b07 seg03 / seg04 / seg08,HTTP 主趟 + 破壞七案本輪重跑;199 借 b07 seg07;191 / 192 / 194 / 198 照驗收方式欄自寫量表) | '
       '`5_產出/031_往來/跑M1紅向/第20批_結果_20261027.md` | Drive 按檔名查:待同步,本機兩件齊先記,同步後補 id |' % (datetime.datetime.now().strftime('%H:%M'), summ))
if not s.endswith(nl):
    s += nl
io.open(P, 'w', encoding='utf-8', newline='').write(s + row + nl)
print('已 append 第 252 筆')
