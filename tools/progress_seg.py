# -*- coding: utf-8 -*-
"""往來 059 第一項:`00_現在狀態.md` 第 0 節的「往來 NNN 進度」段同時只准一段 —— 本輪那一段。

  python tools/progress_seg.py write <本輪進度段.txt>
      1. 找出第 0 節(到「## 1.」為止)裡每一段以「**往來 … 進度**」開頭的段
      2. 逐段原文逐字 append 到 `3_過程\\任務歷史.md`(新節:原檔 / 原行號 / 類「進度段」/ 原文逐字 / 原處改成什麼)
      3. append 完回讀,逐段比對副本 == 原文,一個字不差才從 `00_現在狀態.md` 刪掉(對不上 ⇒ 不刪、exit 1)
      4. 寫入本輪那一段(放在「## 1.」之前)
  python tools/progress_seg.py count     印第 0 節現有幾段進度段

搬走是 `3_過程\\`,不是刪;第 1~5 節本文不動。DC 位置:環境變數 PROGRESS_DC(驗收沙盒用),預設 D:\\smartpn-datacenter\\DC。
"""
import datetime
import os
import re
import sys

DC = os.environ.get('PROGRESS_DC') or r'D:\smartpn-datacenter\DC'
ST = os.path.join(DC, '00_現在狀態.md')
HIST = os.path.join(DC, '3_過程', '任務歷史.md')
ANCHOR = '\n## 1. 總步驟幾步'
SEG = re.compile(r'(?m)^\*\*往來[^\n]*?進度\*\*')


def segments(text):
    """回 [(起點, 終點, 原行號, 原文)]:第 0 節裡每一段進度段(一段 = 該行到下一個空行或下一段 / 標題之前)。"""
    end0 = text.index(ANCHOR)
    out = []
    for m in SEG.finditer(text, 0, end0):
        s = m.start()
        e = text.find('\n\n', s)                     # 一段到下一個空行(docstring 那一句;原本只取第一行,子彈列會留在原處)
        e = end0 if e < 0 or e > end0 else e
        nxt = SEG.search(text, s + 1, e)              # 下一段緊接在後、中間沒空行 ⇒ 切在下一段之前
        e = text.rfind('\n', s, nxt.start()) if nxt else e
        out.append((s, e, text.count('\n', 0, s) + 1, text[s:e]))
    return out


def write(new_par):
    new_par = new_par.strip('\n')
    assert SEG.match(new_par), '本輪進度段要以「**往來 … 進度**」開頭'
    t = open(ST, encoding='utf-8').read()
    segs = segments(t)
    moved = 0
    if segs:
        now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
        blk = ['\n## %s · 往來 059 第一項 · 進度段搬層(原文逐字)\n' % now[:10],
               '> 搬出時間 %s。依據:往來 059 第一項「每一輪要寫本輪進度段之前,先把上一輪那一段整段逐字 append 到 `3_過程\\任務歷史.md`」。'
               '原處改成:刪除(由本輪進度段取代)。\n' % now]
        for i, (s, e, ln, txt) in enumerate(segs, 1):
            blk.append('\n### %d · `00_現在狀態.md` 第 %d 行 · 進度段\n\n原文逐字:\n\n~~~~text\n%s\n~~~~\n' % (i, ln, txt))
        h = open(HIST, encoding='utf-8').read()
        add = ''.join(blk)
        open(HIST, 'a', encoding='utf-8', newline='\n').write(('' if h.endswith('\n') else '\n') + add)
        back = open(HIST, encoding='utf-8').read()
        for s, e, ln, txt in segs:                       # 第 3 道:副本逐字 == 原文才刪
            if ('~~~~text\n%s\n~~~~' % txt) not in back:
                print('副本對不上(第 %d 行那一段),不刪' % ln)
                return 1
        for s, e, ln, txt in reversed(segs):
            cut_e = e + 1 if t[e:e + 2] == '\n\n' else e
            t = t[:s] + t[cut_e:]
        moved = len(segs)
    t = t.replace(ANCHOR, '\n' + new_par + '\n' + ANCHOR, 1) if (new_par not in t) else t
    open(ST, 'w', encoding='utf-8', newline='\n').write(t)
    print('搬走 %d 段、現存進度段 %d 段、00_現在狀態.md %d b' % (moved, len(segments(t)), len(t.encode('utf-8'))))
    return 0


def main(argv):
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(argv) >= 2 and argv[0] == 'write':
        return write(open(argv[1], encoding='utf-8').read())
    if argv and argv[0] == 'count':
        print(len(segments(open(ST, encoding='utf-8').read())))
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
