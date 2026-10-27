# -*- coding: utf-8 -*-
"""印出某批清單每一條在 v3 的整段原文(條號行到下一個條號行之前),供逐條判定時讀。
用法:python tools/pending_225_dump.py <清單.json> [n ...]
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def main():
    L = json.load(io.open(sys.argv[1], encoding='utf-8'))
    want = set(int(x) for x in sys.argv[2:])
    lines = io.open(L['v3'], encoding='utf-8').read().split('\n')
    for it in L['items']:
        if want and it['n'] not in want:
            continue
        i = it['line'] - 1
        j = i + 1
        while j < len(lines) and not lines[j].startswith('## 條號:'):
            j += 1
        print('=' * 20, it['n'], it['id'], 'L%d-L%d' % (i + 1, j))
        print('\n'.join(lines[i:j])[:6000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
