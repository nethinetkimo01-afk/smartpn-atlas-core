# -*- coding: utf-8 -*-
"""往來工單「逐項三欄」閘 —— 由報改成擋(往來 011 第一節第 24 筆根因;00_中樞必讀 四 第 12 條)。

preflight 第 15 項以前只「報」:每次開工都印,執行端沒逐項看就動手(錯誤帳第 12、14 筆)。
現在每一項動手前先問這支,缺欄就在執行端這一側拒絕:

  python tools/order_gate.py check <NNN 或工單路徑> <標題片段>
      找到那一項:三欄齊 → exit 0「可執行」;缺欄 → exit 1「拒絕執行:哪一則、哪一項、缺哪一欄」
      找不到 / 片段對到不只一項 → exit 2(不得當成可執行)
  python tools/order_gate.py list [<往來資料夾>]
      列出往來資料夾所有工單的執行項,缺欄的逐條印「拒絕執行:…」;有任何一項缺 → exit 1(回報第一行用)

判法與 preflight 第 15 項是同一支 `preflight.order_items()`(單一表述,不另寫一套)。
門鈴派出去的 claude 的指示裡也要求每一項先跑 check(tools/doorbell.py PROMPT)。
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preflight as P            # noqa: E402

CH_DEFAULT = os.path.join(os.environ.get('DOORBELL_DC') or r'D:\smartpn-datacenter\DC', '2_指令', P.CHANNEL)   # 門鈴沙盒驗收指到沙盒 DC(往來 017)


def resolve(order, ch):
    if os.path.isfile(order):
        return order
    hits = sorted(glob.glob(os.path.join(ch, '%s_中樞_*.md' % order)))
    return hits[0] if len(hits) == 1 else None


def reject_line(fname, title, miss):
    return '拒絕執行:%s〈%s〉缺 %s' % (fname, title, '/'.join(miss))


def check(order, frag, ch=CH_DEFAULT):
    p = resolve(order, ch)
    if not p:
        print('找不到工單:%s(往來資料夾 %s)' % (order, ch))
        return 2
    items = [(t, m) for t, m in P.order_items(P.read(p)) if frag in t]
    if not items:
        print('找不到這一項:%s 裡沒有標題含「%s」的執行項 → 不得當成可執行' % (os.path.basename(p), frag))
        return 2
    if len(items) > 1:
        print('「%s」對到 %d 項:%s → 請給更精確的片段' % (frag, len(items), [t for t, _ in items]))
        return 2
    t, miss = items[0]
    if miss:
        print(reject_line(os.path.basename(p), t, miss))
        return 1
    print('可執行:%s〈%s〉三欄齊' % (os.path.basename(p), t))
    return 0


def list_all(ch=CH_DEFAULT):
    bad = 0
    for p in sorted(glob.glob(os.path.join(ch, '[0-9][0-9][0-9]_中樞_*.md'))):
        for t, miss in P.order_items(P.read(p)):
            if miss:
                bad += 1
                print(reject_line(os.path.basename(p), t, miss))
    print('缺欄 %d 項' % bad)
    return 1 if bad else 0


def main(argv):
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(argv) >= 3 and argv[0] == 'check':
        return check(argv[1], argv[2], argv[3] if len(argv) > 3 else CH_DEFAULT)
    if argv and argv[0] == 'list':
        return list_all(argv[1] if len(argv) > 1 else CH_DEFAULT)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
