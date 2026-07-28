#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_doctrine_gate.py — 把 TEST_DOCTRINE 的三問裡「機械可查」的部分變成閘門

**為什麼要有它**：三問寫成文件，會被忘記；寫成閘門，忘不掉。
兩次都是同一種病（恆真斷言、自相矛盾條件），而兩次我都是**事後**才發現——
所以判準不能是「下次記得檢查」，要是「檢查不過就跑不動」。

檢查項（對應 TEST_DOCTRINE §四）：
  D1 恆真斷言：比較式兩側是**同一個表達式**（abs(x-x) < ε、a == a …）
  D2 自相矛盾合取：abs(a-b) < ε  and  a != b（前後互斥 → 條件永不成立）
  D3 三問檔頭：每個 test_*.py 檔頭要具名交代「側算基準」與「紅向」

豁免：該行或前一行加 `# DOCTRINE-EXEMPT: <理由>`（例如刻意保留恆真式當反面教材）。

跑法：python test_doctrine_gate.py [檔案...]　（不給參數＝掃全 repo 的 test_*.py）
離開碼：0＝全綠；非 0＝違規數
"""
import ast
import glob
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

EXEMPT = '# DOCTRINE-EXEMPT'


def dump(node):
    try:
        return ast.dump(node)
    except Exception:
        return repr(node)


def exempted(lines, lineno):
    """該行或**前 4 行內**有豁免註記。
    （回看 2 行不夠——豁免理由通常要寫兩三行才講得清楚，實得被咬過一次。）"""
    for i in range(lineno - 1, max(-1, lineno - 6), -1):
        if 0 <= i < len(lines) and EXEMPT in lines[i]:
            return True
    return False


def scan(path):
    src = open(path, encoding='utf-8', errors='replace').read()
    lines = src.splitlines()
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [('D0', getattr(e, 'lineno', 0), '無法解析：%s' % e)]
    bad = []

    for node in ast.walk(tree):
        # ── D1：比較式兩側同一表達式 ────────────────────────────
        if isinstance(node, ast.Compare) and len(node.comparators) == 1:
            left, right = node.left, node.comparators[0]
            # abs(X - X) < eps
            if (isinstance(left, ast.Call) and isinstance(left.func, ast.Name)
                    and left.func.id == 'abs' and len(left.args) == 1
                    and isinstance(left.args[0], ast.BinOp)
                    and isinstance(left.args[0].op, ast.Sub)
                    and dump(left.args[0].left) == dump(left.args[0].right)):
                if not exempted(lines, node.lineno):
                    bad.append(('D1', node.lineno,
                                'abs(X - X) < ε：同一個數減自己恆為 0 → 斷言恆真，'
                                '而且沒有碰到待測資料'))
            # a == a / a != a
            elif dump(left) == dump(right) and isinstance(node.ops[0], (ast.Eq, ast.NotEq)):
                if not exempted(lines, node.lineno):
                    bad.append(('D1', node.lineno, '比較式兩側是同一個表達式 → 恆真／恆假'))

        # ── D2：abs(a-b) < ε  and  a != b（互斥合取）───────────────
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
            near, neq = [], []
            for v in node.values:
                if (isinstance(v, ast.Compare) and isinstance(v.left, ast.Call)
                        and isinstance(v.left.func, ast.Name) and v.left.func.id == 'abs'
                        and len(v.left.args) == 1
                        and isinstance(v.left.args[0], ast.BinOp)
                        and isinstance(v.left.args[0].op, ast.Sub)):
                    near.append({dump(v.left.args[0].left), dump(v.left.args[0].right)})
                if isinstance(v, ast.Compare) and isinstance(v.ops[0], ast.NotEq) \
                        and len(v.comparators) == 1:
                    neq.append({dump(v.left), dump(v.comparators[0])})
            for a in near:
                for b in neq:
                    if a == b and not exempted(lines, node.lineno):
                        bad.append(('D2', node.lineno,
                                    'abs(a-b)<ε 與 a!=b 同時要求 → 互斥，條件永不成立，'
                                    '這條斷言從來沒抓過東西'))
    # ── D3：三問檔頭 ────────────────────────────────────────
    head = src[:4000]
    if not any(k in head for k in ('側算基準', '側算', 'oracle')):
        bad.append(('D3', 1, '檔頭沒有交代**側算基準從哪來**（TEST_DOCTRINE 問一）'))
    if not any(k in head for k in ('紅向', '真紅', '故意改壞')):
        bad.append(('D3', 1, '檔頭沒有交代**紅向怎麼做**（TEST_DOCTRINE 問二）'))
    return bad


def main():
    targets = sys.argv[1:]
    if not targets:
        targets = sorted(glob.glob('test_*.py'))
    targets = [t for t in targets if os.path.basename(t) != os.path.basename(__file__)]

    print('=' * 74)
    print('test_doctrine_gate — TEST_DOCTRINE 三問的機械化部分')
    print('掃描 %d 個測試檔' % len(targets))
    print('=' * 74)

    total = 0
    for t in targets:
        hits = scan(t)
        if hits:
            total += len(hits)
            print('\n[X] %s' % t)
            for code, ln, msg in hits:
                print('    %s  行 %-5s %s' % (code, ln, msg))
    print()
    print('=' * 74)
    if total == 0:
        print('  test_doctrine_gate: 0 違規 → ✅ ALL GREEN')
    else:
        print('  test_doctrine_gate: %d 違規 → ❌ FAIL' % total)
        print('  D1/D2 是「斷言沒在測東西」；D3 是「沒交代側算基準或紅向」。')
        print('  刻意保留的反面教材：該行加 %s: <理由>' % EXEMPT)
    print('=' * 74)
    return total


if __name__ == '__main__':
    sys.exit(main())
