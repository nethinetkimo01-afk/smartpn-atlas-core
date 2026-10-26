# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」(往來 031 第四項;053 第一項解除暫停):列出 545 條執行端補的紅向,切成每批 10 條。

母體 = v3 規則類條文裡,紅向欄以「紅向缺(執行端補」開頭的條(第 1~55 輪補的)。母體數必須 = 545,不等就 exit 1。
順序(031 第四項第 2 點「先跑判定為『已實作』的那些條文的紅向」):
  ① 「查 · 已實作退回」22 批結果(`5_產出\\032_往來\\查已實作退回\\第NN批_結果.jsonl`)判「已實作」的條,照 v3 出現順序;
  ② 其餘照 v3 出現順序。
（031 第二項抽驗整批退回 ⇒ 第二項本身沒有判「已實作」的條;「已實作」只剩退回後逐條查清判出來的。)
要 Jim 裁的條(053:待中樞裁第 60、62、65、66、67、69 筆點名的)在清單上標 `jim`,跑的時候寫【要 Jim 裁】跳過。
用法:python tools\\redrun_545_list.py --batch N --out <json>    |    --stats 只印母體與排序摘要
"""
import argparse
import glob
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sample_031_impl import V3  # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
RECHECK = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
JIMFILE = os.path.join(DC, '5_產出', 'Jim待裁總表_20261019_v4.md')
JIM_ROWS = (60, 62, 65, 66, 67, 69)
RED_HEAD = '- **紅向**:'
MARK = '紅向缺(執行端補'


def parse_red(path):
    lines = io.open(path, encoding='utf-8').read().split('\n')
    out, cur, in_rules = [], None, False
    for i, ln in enumerate(lines, 1):
        if ln.startswith('# 條文(規則類)'):
            in_rules = True
        if not in_rules:
            continue
        if ln.startswith('## 條號:'):
            cur = {'id': ln[len('## 條號:'):].strip(), 'line': i}
            continue
        if cur is not None and ln.startswith(RED_HEAD) and 'red' not in cur:
            cur['red'] = ln[len(RED_HEAD):]
            cur['red_line'] = i
            out.append(cur)
    return out


def implemented_ids():
    ids = set()
    for f in sorted(glob.glob(os.path.join(RECHECK, '第*批_結果.jsonl'))):
        for ln in io.open(f, encoding='utf-8'):
            ln = ln.strip()
            if ln:
                r = json.loads(ln)
                if r.get('verdict', r.get('判定')) == '已實作':
                    ids.add(r['id'])
    return ids


def jim_ids():
    """Jim 總表〈J 項原文〉裡第 60、62、65、66、67、69 筆那一列,取「要 Jim 裁」後面點名的條號(§…)。"""
    t = io.open(JIMFILE, encoding='utf-8').read()
    got = {}
    for n in JIM_ROWS:
        m = re.search(r'^\| %d \|.*$' % n, t, re.M)
        if not m:
            got[n] = None
            continue
        row = m.group(0)
        segs = re.split(r'(?=[①②③④⑤⑥])', row)
        ids = []
        for s in segs:                                 # 只認「② …要 Jim 裁…」那一段開頭 80 字裡點名的第一個條號(後面幾格是現況說明,會重提別的條)
            if s.startswith('②') and re.search(r'要\s*Jim\s*裁', s[:80]):
                ids += re.findall(r'§[^\s、,;:()()「」`]+', s)[:1]
        got[n] = ids
    return got


def build():
    pop = [r for r in parse_red(V3) if r['red'].startswith(MARK)]
    impl = implemented_ids()
    first = [r for r in pop if r['id'] in impl]
    rest = [r for r in pop if r['id'] not in impl]
    jim = jim_ids()
    jim_flat = {('SPEC ' + x if not x.startswith('SPEC') else x) for v in jim.values() if v for x in v}
    order = first + rest
    for k, r in enumerate(order, 1):
        r['n'] = k
        r['impl_first'] = r['id'] in impl
        r['jim'] = r['id'] in jim_flat
    return order, impl, jim


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batch', type=int)
    ap.add_argument('--size', type=int, default=10)
    ap.add_argument('--out')
    ap.add_argument('--stats', action='store_true')
    a = ap.parse_args()
    order, impl, jim = build()
    print('紅向母體 %d;「查 · 已實作退回」判已實作 %d 條,其中有執行端補紅向的 %d 條排最前' %
          (len(order), len(impl), sum(r['impl_first'] for r in order)))
    print('要 Jim 裁點名:%s;母體裡對得上的 %d 條:%s' % (json.dumps(jim, ensure_ascii=False), sum(r['jim'] for r in order),
                                               '、'.join(r['id'] for r in order if r['jim'])))
    if len(order) != 545:
        print('✗ 母體不是 545,不切批')
        return 1
    if a.stats:
        return 0
    lo = (a.batch - 1) * a.size
    pick = order[lo:lo + a.size]
    out = {'batch': a.batch, 'size': a.size, 'population': len(order), 'v3': V3, 'range': [lo + 1, lo + len(pick)],
           'items': pick}
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    for r in pick:
        print('%3d L%-6d %-28s %s%s' % (r['n'], r['line'], r['id'], '[已實作先跑] ' if r['impl_first'] else '',
                                        '[要 Jim 裁]' if r['jim'] else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
