# -*- coding: utf-8 -*-
"""往來 031 第二項:從 v3 現行標「已實作」的條文隨機抽 N 條(可重現)。

母體 = 規則類條文(`## 條號:` 起頭)裡,狀態欄是「已實作」,或「矛盾待裁」且實作判定是「已實作」。
母體數必須等於 v3 開頭數字表的「已實作」欄,不等就 exit 1(不得在母體算錯時照抽)。
抽法:母體照 v3 出現順序排,random.Random(seed).sample(母體, N)。
--exclude <json> 給已抽過的條號(第二次抽時排除第一次的 30 條)。

用法:python tools/sample_031_impl.py --seed 20261024 --n 30 --out <json>
"""
import argparse
import io
import json
import random
import re
import sys

V3 = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\10_SPEC_合併版_草稿_v3.md'


def parse(path):
    lines = io.open(path, encoding='utf-8').read().split('\n')
    m = None
    for i, ln in enumerate(lines[:40]):
        if ln.startswith('| 577 |') or (ln.startswith('| ') and i > 0 and '已實作' in lines[i - 2]):
            m = ln
            break
    head_impl = None
    if m:
        cells = [c.strip() for c in m.strip('|').split('|')]
        head_impl = int(cells[1])
    rules = []
    cur = None
    in_rules = False
    for i, ln in enumerate(lines, 1):
        if ln.startswith('# 條文(規則類)'):
            in_rules = True
        if not in_rules:
            continue
        if ln.startswith('## 條號:'):
            cur = {'id': ln[len('## 條號:'):].strip(), 'line': i, 'status': None,
                   'status_line': None, 'acc': [], 'in_acc': False}
            rules.append(cur)
            continue
        if cur is None:
            continue
        if cur['in_acc'] and cur.get('fence'):
            cur['acc'].append(ln)
            if ln.startswith('~~~~'):
                cur['fence'] = False
            continue
        if cur['in_acc'] and ln.lstrip().startswith('~~~~'):
            cur['fence'] = True
            cur['acc'].append(ln)
            continue
        if ln.startswith('- **狀態**:'):
            cur['status'] = ln[len('- **狀態**:'):]
            cur['status_line'] = i
        elif ln.startswith('- **驗收方式**:'):
            cur['in_acc'] = True
            cur['acc'].append(ln)
            cur['acc_line'] = i
        elif ln.startswith('- **') and cur['in_acc']:
            cur['in_acc'] = False
        elif cur['in_acc']:
            cur['acc'].append(ln)
    return head_impl, rules


def is_impl(st):
    if st is None:
        return False
    if st.startswith('已實作'):
        return True
    return bool(re.match(r'\*\*矛盾待裁\*\*[((]實作判定[::]已實作', st))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--n', type=int, default=30)
    ap.add_argument('--out', required=True)
    ap.add_argument('--exclude')
    a = ap.parse_args()
    head_impl, rules = parse(V3)
    pop = [r for r in rules if is_impl(r['status'])]
    print('規則條數 %d;母體(已實作)%d;v3 數字表已實作 %s' % (len(rules), len(pop), head_impl))
    if head_impl is None or len(pop) != head_impl:
        print('✗ 母體數與 v3 數字表不等,不抽')
        return 1
    if a.exclude:
        ex = set(json.load(io.open(a.exclude, encoding='utf-8'))['ids'])
        pop = [r for r in pop if r['id'] not in ex]
        print('排除已抽 %d 條後母體 %d' % (len(ex), len(pop)))
    pick = random.Random(a.seed).sample(pop, a.n)
    out = {'seed': a.seed, 'n': a.n, 'population': len(pop), 'v3': V3,
           'ids': [r['id'] for r in pick],
           'items': [{'id': r['id'], 'line': r['line'], 'status_line': r['status_line'],
                      'status': r['status'], 'acc_line': r.get('acc_line'),
                      'acc': '\n'.join(r['acc'])} for r in pick]}
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    for k, r in enumerate(pick, 1):
        print('%2d  L%-6d %s' % (k, r['line'], r['id']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
