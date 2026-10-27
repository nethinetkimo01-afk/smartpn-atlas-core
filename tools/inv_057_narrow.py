# -*- coding: utf-8 -*-
"""往來 057「分層清冊 4,274 筆 收窄判法」重跑(唯讀,讀 030 第四項的候選檔,不重掃規格):
  只處置「同一件事有兩個以上現行值」那一類 = 候選兩段(a、b)所在的檔**都在現行層**;
  有一邊不在現行層(單純舊檔、沒有競爭對手)⇒ 標【保留 · 無競爭】,不進處置清單。
  現行層的判法(寫死,與 preflight 第 3 / 4 項同一套字面):路徑任一段含「歷史」「作廢」「已折入」「封存」「_ARCHIVE」「9_歸檔」⇒ 不是現行層。
輸出:5_產出\\057_裁定\\分層清冊_收窄_20261027.md(彙總 + 前 5 筆);逐筆處置清單放 D:\\smartpn-station\\沙盒\\057_分層清冊_收窄\\(不進 DC)。
用法:python tools/inv_057_narrow.py
"""
import collections
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = os.environ.get('NARROW_DC') or r'D:\smartpn-datacenter\DC'
SRC = os.path.join(DC, '5_產出', '030_交接', '分層清冊_候選.jsonl')
OUT = os.path.join(DC, '5_產出', '057_裁定', '分層清冊_收窄_20261027.md')
FULL = os.path.join(r'D:\smartpn-station\沙盒', '057_分層清冊_收窄', '處置清單_20261027.md')
OLD = re.compile(r'歷史|作廢|已折入|封存|_ARCHIVE|9_歸檔')


def current(id_):
    return not OLD.search(id_.split('#', 1)[0])


def main():
    tot, keep, act = 0, 0, []
    by_pair = collections.Counter()
    for ln in open(SRC, encoding='utf-8'):
        ln = ln.strip()
        if not ln:
            continue
        for c in json.loads(ln).get('cands', []):
            tot += 1
            a, b = c['a']['id'], c['b']['id']
            if current(a) and current(b):
                act.append((c['thing'], a, b, c.get('why', '')))
                by_pair[(a.split('#')[0], b.split('#')[0])] += 1
            else:
                keep += 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    lines = ['# 分層清冊 · 057 收窄判法重跑(2026-10-27)', '',
             '> 來源:`5_產出\\030_交接\\分層清冊_候選.jsonl`(030 第四項,2026-10-24,唯讀)。工具 `tools\\inv_057_narrow.py`。',
             '> 判法:候選兩段所在檔都在現行層 ⇒ 進處置清單;有一邊在歷史 / 作廢 / 已折入 / 封存 / _ARCHIVE / 9_歸檔 ⇒ 【保留 · 無競爭】。',
             '> 本清單只盤不改;每一筆是不是真的「同一件事」仍要逐筆讀兩段判斷(候選判法本身的限制,見 030 結果檔第二節)。', '',
             '| 候選總數 | 進處置清單 | 【保留 · 無競爭】 |', '|---|---|---|', '| %d | %d | %d |' % (tot, len(act), keep), '',
             '## 依檔對彙總(前 40 對)', '', '| a 檔 | b 檔 | 筆數 |', '|---|---|---|']
    lines += ['| `%s` | `%s` | %d |' % (x, y, n) for (x, y), n in by_pair.most_common(40)]
    full = ['- `%s` | `%s` | `%s` | %s' % (t.replace('`', ''), a, b, w) for t, a, b, w in act]
    os.makedirs(os.path.dirname(FULL), exist_ok=True)
    open(FULL, 'w', encoding='utf-8', newline='\n').write('# 處置清單逐筆(識別字 / a 段 / b 段 / 候選原因)\n\n' + '\n'.join(full) + '\n')
    lines += ['', '## 處置清單逐筆', '',
              '%d 筆逐筆清單約 %d b,不放進 DC(Drive 空間;Jim 2026-10-27「若你的新增,又把google塞滿」),在 `%s`,前 5 筆:' % (len(act), os.path.getsize(FULL), FULL), '']
    lines += full[:5]
    open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('候選 %d / 處置 %d / 保留·無競爭 %d;檔對 %d;DC 檔 %d b;逐筆 %d b' % (tot, len(act), keep, len(by_pair), os.path.getsize(OUT), os.path.getsize(FULL)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
