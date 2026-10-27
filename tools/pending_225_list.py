# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」(往來 031 第三項、053 第一項):列出 v3 狀態待查的條文,切成每批 15 條。

母體 = v3 規則類條文裡,狀態欄以「狀態待查」開頭、且**不**帶「往來 031 第二項抽驗整批退回」標記的條
(帶標記的 326 條已由「查 · 已實作退回」線 326/326 查完,`5_產出\\032_往來\\查已實作退回\\`)。
母體數必須 = 225(`00_任務順序.md`、`00_現在狀態.md` 第 3 節實得),不等就 exit 1。
順序 = v3 出現順序;第 k 批 = 第 15(k-1)+1 ~ 15k 條。

用法:python tools/pending_225_list.py --batch 1 --out <json>
"""
import argparse
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, __import__('os').path.dirname(__file__))
from sample_031_impl import V3, parse  # noqa: E402

MARK = '往來 031 第二項抽驗整批退回'


def population():
    _, rules = parse(V3)
    pend = [r for r in rules if r['status'] and '狀態待查' in r['status']]
    pop = [r for r in pend if MARK not in r['status']]
    return rules, pend, pop


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batch', type=int, required=True)
    ap.add_argument('--size', type=int, default=15)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rules, pend, pop = population()
    print('規則條數 %d;狀態欄含「狀態待查」%d;去掉 326 退回標記後母體 %d' % (len(rules), len(pend), len(pop)))
    if len(pop) != 225:
        print('✗ 母體不是 225,不切批')
        return 1
    lo = (a.batch - 1) * a.size
    pick = pop[lo:lo + a.size]
    out = {'batch': a.batch, 'size': a.size, 'population': len(pop), 'v3': V3,
           'range': [lo + 1, lo + len(pick)],
           'items': [{'n': lo + k + 1, 'id': r['id'], 'line': r['line'],
                      'status_line': r['status_line'], 'status': r['status'],
                      'acc_line': r.get('acc_line'), 'acc': '\n'.join(r['acc'])}
                     for k, r in enumerate(pick)]}
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    for it in out['items']:
        print('%3d  L%-6d %s | %s' % (it['n'], it['line'], it['id'], it['status'][:60]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
