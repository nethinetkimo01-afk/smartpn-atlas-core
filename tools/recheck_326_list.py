# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項):列出 326 條整批退回的條文,切成每批 15 條。

母體 = v3 規則類條文裡,狀態欄(或矛盾待裁的實作判定)帶「往來 031 第二項抽驗整批退回」標記的條。
母體數必須 = 326(032 第二項結果檔實得),不等就 exit 1。
順序 = v3 出現順序;第 k 批 = 第 15(k-1)+1 ~ 15k 條。
同時標出該條是否在 031 第 1 次抽驗的 30 條裡(那 30 條已有今日實得,結果檔可直接引用)。

用法:python tools/recheck_326_list.py --batch 1 --out <json>
"""
import argparse
import io
import json
import sys

sys.path.insert(0, __import__('os').path.dirname(__file__))
from sample_031_impl import V3, parse  # noqa: E402

MARK = '往來 031 第二項抽驗整批退回'
SAMPLE = r'D:\smartpn-datacenter\DC\5_產出\031_往來\抽驗\樣本_第1次.json'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batch', type=int, required=True)
    ap.add_argument('--size', type=int, default=15)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    _, rules = parse(V3)
    pop = [r for r in rules if r['status'] and MARK in r['status']]
    print('規則條數 %d;退回母體 %d' % (len(rules), len(pop)))
    if len(pop) != 326:
        print('✗ 母體不是 326,不切批')
        return 1
    sampled = set(json.load(io.open(SAMPLE, encoding='utf-8'))['ids'])
    lo = (a.batch - 1) * a.size
    pick = pop[lo:lo + a.size]
    out = {'batch': a.batch, 'size': a.size, 'population': len(pop), 'v3': V3,
           'range': [lo + 1, lo + len(pick)],
           'items': [{'n': lo + k + 1, 'id': r['id'], 'line': r['line'],
                      'status_line': r['status_line'], 'status': r['status'],
                      'in_031_sample': r['id'] in sampled,
                      'acc_line': r.get('acc_line'), 'acc': '\n'.join(r['acc'])}
                     for k, r in enumerate(pick)]}
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    for it in out['items']:
        print('%3d  L%-6d %s%s' % (it['n'], it['line'], it['id'], '  (031 已抽)' if it['in_031_sample'] else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
