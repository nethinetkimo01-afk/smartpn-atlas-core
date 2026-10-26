# -*- coding: utf-8 -*-
"""redrun_b14.py 第一趟不開瀏覽器實得之後的三處工具錯(照實記結果檔第三節):
1. j132 / j138 認 01_IN 檔的【二】【三】用字面「【二】」「【三】」—— Jim 那兩份檔的節是「## 二 ·」「## 三 ·」標題 ⇒ 改成取那一節再找;
2. 第 2 段 ② 改名:那一節子節之前「01_IN_2026-09-05_Jim實測八點」出現 2 次 ⇒ top_copy 加 count(兩處一起改名);
3. j139 ①:_c885_page_scan 輸出的是路由樣板(/ie/<int:header_id>),落檔是代進 id 的網址(/ie/1)⇒ 兩邊都把 /ie/<數字> 與 <int:header_id> 換成 <id> 再比。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-mp-model-wt\tools\redrun_b14.py'
s = io.open(P, encoding='utf-8', newline='').read()
REP = [
    ("def top_copy(tag, head_re, old, new, src=SPEC):\n    \"\"\"10_SPEC.md 複本,只在 head_re 那一節【子節之前】那一段把 old 換成 new(恰好 1 次)。\"\"\"\n",
     "def top_copy(tag, head_re, old, new, src=SPEC, count=1):\n    \"\"\"10_SPEC.md 複本,只在 head_re 那一節【子節之前】那一段把 old 換成 new(恰好 count 次)。\"\"\"\n"),
    ("    if body.count(old) != 1:\n        raise AssertionError('破壞造不上去:節「%s」子節之前「%s」出現 %d 次(要 1 次)' % (head_re, old[:60], body.count(old)))\n",
     "    if body.count(old) != count:\n        raise AssertionError('破壞造不上去:節「%s」子節之前「%s」出現 %d 次(要 %d 次)' % (head_re, old[:60], body.count(old), count))\n"),
    ("top_copy('b14s02b', r'#\\s+5-9-7\\s', '01_IN_2026-09-05_Jim實測八點', '01_IN_2026-09-05_Jim實測九點')",
     "top_copy('b14s02b', r'#\\s+5-9-7\\s', '01_IN_2026-09-05_Jim實測八點', '01_IN_2026-09-05_Jim實測九點', count=2)"),
    ("def four_cols(sec):\n",
     "def jim_sec(t, cn):\n    \"\"\"01_IN 檔的「## 二 ·」那一節(到下一個 ## 為止);規格寫【二】指的就是這一節。\"\"\"\n"
     "    m = re.search(r'^##\\s+%s\\s[^\\n]*\\n(.*?)(?=^##\\s|\\Z)' % cn, t, re.M | re.S)\n    return m.group(0) if m else ''\n\n\n"
     "def four_cols(sec):\n"),
    ("        chk[n] = ('排除上列六類所在的元素' in t) if '09-04' in n else (('【二】' in t and '2-1' in t) if '09-05' in n else None)\n",
     "        chk[n] = ('排除上列六類所在的元素' in jim_sec(t, '二')) if '09-04' in n else (bool(re.search(r'^#+\\s+2-1\\s', jim_sec(t, '二'), re.M)) if '09-05' in n else None)\n"),
    ("       那一節點名的兩份 01_IN 檔(檔名從那一節撈,在 2_指令 或 4_參考\\\\_ARCHIVE\\\\* 找得到剛好 1 份):0904 那份含「排除上列六類所在的元素」、0905 那份含「【二】」與「2-1」;\n",
     "       那一節點名的兩份 01_IN 檔(檔名從那一節撈,在 2_指令 或 4_參考\\\\_ARCHIVE\\\\* 找得到剛好 1 份):0904 那份「## 二 ·」那一節含「排除上列六類所在的元素」、0905 那份「## 二 ·」那一節有「2-1」標題;\n"),
    ("    ok2 = len(names) == 1 and len(docs[names[0]]) == 1 and '【三】' in jt and '掃不到但人眼看得到' in jt and '沒有踩到' in s569 and '這一圈用不到' in s569\n",
     "    j3 = jim_sec(jt, '三')\n    ok2 = len(names) == 1 and len(docs[names[0]]) == 1 and '掃不到但人眼看得到' in j3 and '沒有踩到' in s569 and '這一圈用不到' in s569\n"),
    ("含【三】%s、含「掃不到但人眼看得到」%s;5-9-6-9 含「沒有踩到」%s、「這一圈用不到」%s'\n                                                                 % ({k: [os.path.relpath(p, DC) for p in v] for k, v in docs.items()}, '【三】' in jt, '掃不到但人眼看得到' in jt,",
     "「## 三 ·」那一節在 %s、節內含「掃不到但人眼看得到」%s;5-9-6-9 含「沒有踩到」%s、「這一圈用不到」%s'\n                                                                 % ({k: [os.path.relpath(p, DC) for p in v] for k, v in docs.items()}, bool(j3), '掃不到但人眼看得到' in j3,"),
    ("那一節點名的 01_IN 檔(檔名從那一節撈,找得到剛好 1 份)含【三】與「掃不到但人眼看得到」·\n",
     "那一節點名的 01_IN 檔(檔名從那一節撈,找得到剛好 1 份)「## 三 ·」那一節含「掃不到但人眼看得到」·\n"),
    ("    return sorted({(r.get('url') or r.get('route') or r.get('path')) if isinstance(r, dict) else r for r in rows}), o\n",
     "    return sorted({norm_url((r.get('url') or r.get('route') or r.get('path')) if isinstance(r, dict) else r) for r in rows}), o\n\n\n"
     "def norm_url(u):\n    \"\"\"路由樣板與代進 id 的網址對齊:/ie/<int:header_id> 與 /ie/1 都記成 /ie/<id>。\"\"\"\n"
     "    return re.sub(r'/ie/(\\d+|<int:header_id>)', '/ie/<id>', u)\n"),
    ("    per = {k: sorted(r['url'] for r in v['rows']) for k, v in c954['角色'].items()}\n",
     "    per = {k: sorted(norm_url(r['url']) for r in v['rows']) for k, v in c954['角色'].items()}\n"),
    ("    ① 落檔裡的頁面清單(四個角色各自 rows 的 url)四份相同、而且 == _c885_page_scan.py 當場重跑的輸出;\n",
     "    ① 落檔裡的頁面清單(四個角色各自 rows 的 url)四份相同、而且 == _c885_page_scan.py 當場重跑的輸出(兩邊 /ie/<數字> 與 /ie/<int:header_id> 都記成 /ie/<id>);\n"),
]
for old, new in REP:
    n = s.count(old)
    assert n == 1, ('%d 處' % n, old[:80])
    s = s.replace(old, new)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('改了 %d 處' % len(REP))
