# -*- coding: utf-8 -*-
r"""往來 046 第五項:
① `3_過程\判定帳.md`「中樞做事方法」節(檔尾那一節)append 046 逐字兩筆(原文不刪);
② 「掛的閘」那一條寫進 `_協定.md` 四-2 之後(接在 038 第五項那一段後、`---` 之前;只加不改)。
逐字從 046 工單本身的 ``` 區塊抽出,不手抄。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
ORDER = DC + r'\2_指令\00_中樞與執行端往來\046_中樞_查卡住根因_急欄補填_更新包改處置_20261024.md'
LEDGER = DC + r'\3_過程\判定帳.md'
PROTO = DC + r'\2_指令\00_中樞與執行端往來\_協定.md'

o = io.open(ORDER, encoding='utf-8').read()
sec = o[o.index('## 五 · 第五項'):o.index('## 六 ·')]
blocks = re.findall(r'```\n(.*?)```', sec, re.S)
if len(blocks) != 1 or '【2026-10-24 · 045 第三項缺乾跑表被自己的閘擋下】' not in blocks[0]:
    print('[X] 第五項的逐字區塊抽不到唯一一塊')
    sys.exit(2)
verb = blocks[0]

# ① 判定帳
t = io.open(LEDGER, encoding='utf-8').read()
if '往來 046 第五項' in t:
    print('[X] 判定帳已寫過')
    sys.exit(2)
if t.rstrip('\n').rfind('\n## ') != t.rfind('\n## 中樞做事方法'):
    print('[X] 「中樞做事方法」不是最後一節,append 會落到別節')
    sys.exit(2)
add = '\n> 往來 046 第五項,執行端照工單逐字寫入,2026-10-24。\n\n```\n' + verb + '```\n'
io.open(LEDGER, 'a', encoding='utf-8').write(add if t.endswith('\n') else '\n' + add)
print('判定帳 append %d 字' % len(add))

# ② _協定.md 四-2 之後
gate = verb[verb.index('★掛的閘:裁定「移走 / 刪除」'):]
gate = gate[:gate.index('這一條寫進')].rstrip()
p = io.open(PROTO, encoding='utf-8', newline='').read()
if '依往來 046 第五項' in p:
    print('[X] _協定.md 已寫過')
    sys.exit(2)
anchor = '\n---\n\n## 五 · 喚醒與心跳'
if p.count(anchor) != 1:
    print('[X] 找不到唯一的「---  ## 五」錨點')
    sys.exit(2)
ins = ('> 補:2026-10-24,依往來 046 第五項(接在四-2 之後;中樞自己的錯第 2 筆的「掛的閘」)。以下逐字照抄 046:\n>\n> ```\n'
       + ''.join('> ' + ln + '\n' for ln in gate.split('\n'))
       + '> ```\n>\n> 執行端註:這一條是中樞寫工單的義務;`tools\\order_gate.py` **沒有機械檢查**'
       '(判不出一則工單有沒有先列第一層)。\n')
p2 = p.replace(anchor, '\n' + ins + anchor, 1)
io.open(PROTO, 'w', encoding='utf-8', newline='').write(p2)
print('_協定.md 插入 %d 字:' % len(ins))
print(ins)
