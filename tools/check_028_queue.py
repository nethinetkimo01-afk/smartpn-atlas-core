# -*- coding: utf-8 -*-
"""往來 028 第一項:真 00_任務順序.md 複本上套派工判準(不派工、只算 queue_waiting_on_executor)。

E1 真表現況:C 129(在等誰 = 暫停)不在可做清單;B 新版 IE 是第一條。
RD-5 把複本 C 線那一格改回「不等任何人」⇒ C 129 必須出現在可做清單(證明這一格字面真的在起作用,不是恆綠)。
複本建在 DC\\9_待刪\\028_queue\\,真檔只讀。
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import doorbell  # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
REAL = os.path.join(DC, '00_任務順序.md')
BOX = os.path.join(r'D:\smartpn-station\沙盒', '028_queue')


def main():
    os.makedirs(BOX, exist_ok=True)
    cp = os.path.join(BOX, '00_任務順序_複本.md')
    shutil.copyfile(REAL, cp)
    text = open(cp, encoding='utf-8').read()
    ok = True
    q = doorbell.queue_waiting_on_executor(text)
    e1 = isinstance(q, list) and bool(q) and q[0] == 'B 新版 IE' and 'C 129' not in q
    print('%s E1 真表複本:可做 = %s' % ('✓' if e1 else '✗', q))
    ok &= e1
    pat = r'(\| \*\*C 129\*\* \|(?:[^|\n]*\|){3}) 暫停[^|\n]*\|'
    red, n = re.subn(pat, r'\1 不等任何人(排在最後) |', text, count=1)
    if n != 1:
        print('✗ RD-5 造不出來:複本裡找不到 C 129 那一列的「暫停」格')
        return 1
    rp = os.path.join(BOX, '00_任務順序_RD5.md')
    open(rp, 'w', encoding='utf-8', newline='').write(red)
    q5 = doorbell.queue_waiting_on_executor(red)
    r5 = isinstance(q5, list) and 'C 129' in q5
    print('%s RD-5 C 線改回「不等任何人」:可做 = %s(C 129 %s)' % (
        '✓' if r5 else '✗', q5, '被派出去 = 紅向有效' if r5 else '仍沒被派 = 紅向無效'))
    ok &= r5
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
