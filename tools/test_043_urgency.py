# -*- coding: utf-8 -*-
"""往來 043 第一項:佇列「急」欄 —— 派工照急排、急不合擋下。直接測 doorbell.queue_waiting_on_executor。

  U-0 對照組:表沒有「急」欄 ⇒ 照 028 舊判法由上而下(證明下面的排序是「急」造成的)
  U-1 B(急 4)在上、軟體(急 2)在下 ⇒ 軟體先
  U-2 同急 ⇒ 照表由上而下
  U-3 可做的線急空白 ⇒ 擋下('BAD',含「急:空白」)
  U-4 急 = 0 / 10 / 2.5 / 二 / -1 ⇒ 各自擋下
  U-5 跳過的線(暫停 / Jim / 中樞)或還剩 0 步的線急空白 ⇒ 不擋(043 乾跑表那幾列沒給急數)
  U-6 急欄加 ** 粗體 ⇒ 照數字(去 ** 再判)
  U-7 真表 DC\\00_任務順序.md 現行版 ⇒ 印出派工順序或擋下原因(照實,不設期望值)
  紅向 RU-1 排序拿掉(照表序)⇒ U-1 翻紅;RU-2 急欄驗證拿掉 ⇒ U-3 翻紅;RU-3 驗到跳過的線 ⇒ U-5 翻紅
沙盒:DC\\9_待刪\\043_urgency_<時間>\\(突變複本)。用法:python tools/test_043_urgency.py
"""
import importlib.util
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'doorbell.py')
BOX = os.path.join(r'D:\smartpn-datacenter\DC\9_待刪', '043_urgency_' + time.strftime('%Y%m%d_%H%M%S'))
REAL_Q = r'D:\smartpn-datacenter\DC\00_任務順序.md'

HEAD = '## 現在的位置\n\n| 急 | 線 | 到哪 | 還剩幾步 | 下一件事 | 在等誰 |\n|---|---|---|---|---|---|\n'


def row(u, name, left, who):
    return '| %s | **%s** | x | %s | y | %s |\n' % (u, name, left, who)


def load(path, tag):
    sys.path.insert(0, HERE)
    spec = importlib.util.spec_from_file_location('db_' + tag, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def cases(db):
    q = db.queue_waiting_on_executor
    r = []
    t0 = ('## 現在的位置\n\n| 線 | 到哪 | 還剩幾步 | 下一件事 | 在等誰 |\n|---|---|---|---|---|\n'
          '| **B** | x | 3 | y | 執行端 |\n| **軟體** | x | 5 | y | 執行端 |\n')
    g = q(t0)
    r.append(('U-0', g == ['B', '軟體'], g))
    t1 = HEAD + row(4, 'B', 3, '執行端') + row(2, '軟體', 5, '執行端') + row(5, '追溯', 3, '不等任何人')
    g = q(t1)
    r.append(('U-1', g == ['軟體', 'B', '追溯'], g))
    t2 = HEAD + row(4, 'B', 3, '執行端') + row(4, 'A', 3, '執行端') + row(4, 'C', 1, '不等任何人')
    g = q(t2)
    r.append(('U-2', g == ['B', 'A', 'C'], g))
    t3 = HEAD + row(2, '軟體', 5, '執行端') + row('', '查', 22, '執行端')
    g = q(t3)
    r.append(('U-3', isinstance(g, tuple) and any('急:空白' in x for x in g[1]), g))
    for v in ['0', '10', '2.5', '二', '-1']:
        g = q(HEAD + row(v, '軟體', 5, '執行端'))
        r.append(('U-4〈%s〉' % v, isinstance(g, tuple) and any('急:%s' % v in x for x in g[1]), g))
    t5 = (HEAD + row(2, '軟體', 5, '執行端') + row('', 'C 129', 2, '暫停(x)') + row('', '治理', 147, 'Jim')
          + row('', '中', 1, '中樞') + row('', '補', 0, '執行端'))
    g = q(t5)
    r.append(('U-5', g == ['軟體'], g))
    g = q(HEAD + row('**3**', '甲', 1, '執行端') + row('**1**', '乙', 1, '執行端'))
    r.append(('U-6', g == ['乙', '甲'], g))
    return r


def main():
    os.makedirs(BOX, exist_ok=True)
    base = cases(load(SRC, 'base'))
    for t, ok, g in base:
        print(('過  ' if ok else '紅  ') + t + ' | ' + repr(g))
    db = load(SRC, 'real')
    real = db.queue_waiting_on_executor(open(REAL_Q, encoding='utf-8').read())
    print('U-7 真表現行版 ⇒ ' + repr(real))
    s = open(SRC, encoding='utf-8').read()
    muts = [
        ('RU-1 排序拿掉(照表序)', 'U-1', 'return [x[2] for x in sorted(out)]', 'return [x[2] for x in out]'),
        ('RU-2 急欄驗證拿掉(不合的當成最不急照派)', 'U-3', "                if not URG_RE.match(uc):",
         "                uc = uc if URG_RE.match(uc) else '9'\n                if False:"),
        ('RU-3 驗到跳過的線(暫停 / Jim / 中樞 / 0 步也驗急)', 'U-5',
         "        if w not in WHO_SKIP:\n            if j is not None",
         "        uc0 = cells[u].replace('*', '').strip() if u is not None and len(cells) > u else '1'\n"
         "        if not URG_RE.match(uc0):\n            bad.append('%s〈急:%s〉' % (name, uc0 or '空白'))\n            continue\n"
         "        if w not in WHO_SKIP:\n            if j is not None"),
    ]
    red = []
    for title, target, a, b in muts:
        if a not in s:
            red.append((title, False, '突變錨點找不到'))
            continue
        p = os.path.join(BOX, 'mut_%s.py' % title.split()[0])
        open(p, 'w', encoding='utf-8').write(s.replace(a, b, 1))
        try:
            got = {t: ok for t, ok, _ in cases(load(p, title.split()[0].replace('-', '_')))}
        except Exception as e:      # 突變後跑不起來 ⇒ 不算有效翻紅
            red.append((title, False, '突變複本跑不起來:%s' % e))
            continue
        flipped = [t for t, ok in got.items() if not ok]
        # 被測那一格必須在翻紅清單裡;同一段程式管到的其他格一起翻(例 RU-1 排序拿掉同時翻 U-1 與 U-6)照實印出
        red.append((title, target in flipped, '翻紅:%s' % flipped))
    for title, ok, info in red:
        print(('  [有效翻紅] ' if ok else '  [無效] ') + title + ' | ' + info)
    nb = sum(1 for _, ok, _ in base if ok)
    nr = sum(1 for _, ok, _ in red if ok)
    print('\n正向 %d / %d;紅向有效 %d / %d;沙盒 %s' % (nb, len(base), nr, len(red), BOX))
    return 0 if nb == len(base) and nr == len(red) else 1


if __name__ == '__main__':
    sys.exit(main())
