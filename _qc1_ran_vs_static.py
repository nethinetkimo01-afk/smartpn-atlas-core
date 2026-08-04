# -*- coding: utf-8 -*-
"""查點1-B：靜態 check() 條目 vs 本輪實跑條目，找出「沒被走到」的那些。
非字面標題（%s 格式化）用「第一個 % 之前的前綴」比對。
"""
import ast, io, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

SRC = open('test_deploy_129_pack_drill.py', encoding='utf-8').read()
OUT = open('_qa6_packdrill_out.txt', encoding='utf-8-sig', errors='replace').read()

# ---- 靜態：抽 check() 第一參數 ----
static = []          # (lineno, kind, key)   kind: lit / fmt
tree = ast.parse(SRC)
for n in ast.walk(tree):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'check' and n.args:
        a = n.args[0]
        try:
            v = ast.literal_eval(a)
            if isinstance(v, str):
                static.append((n.lineno, 'lit', v))
                continue
        except Exception:
            pass
        # 格式化字串：取最左邊的字面前綴
        pref = ''
        if isinstance(a, ast.BinOp) and isinstance(a.op, ast.Mod):
            left = a.left
            if isinstance(left, ast.Constant) and isinstance(left.value, str):
                pref = left.value.split('%')[0]
        elif isinstance(a, ast.JoinedStr):
            for v2 in a.values:
                if isinstance(v2, ast.Constant) and isinstance(v2.value, str):
                    pref = v2.value.split('{')[0]
                    break
        static.append((n.lineno, 'fmt', pref))
static.sort()

# ---- 實跑：抽輸出中的 check 行（排除末尾 RED 重印段）----
lines = OUT.splitlines()
cut = len(lines)
for i, L in enumerate(lines):
    if L.startswith('結果：'):
        cut = i
        break
# 重印段：從「結果：」往上找連續的 RED 區塊起點
j = cut - 1
while j >= 0 and (lines[j].strip().startswith('[RED]') or not lines[j].strip()):
    j -= 1
reprint_from = j + 1

body = lines[:reprint_from]
ran = []
for L in body:
    m = re.match(r'^  \[(OK|RED)\] (.*)$', L)
    if m:
        ran.append((m.group(1), m.group(2)))

print('實跑抓到 check 行 = %d 條（輸出自報 75）' % len(ran))
print('靜態 check() = %d 條（字面 %d／格式化 %d）'
      % (len(static), sum(1 for _, k, _ in static if k == 'lit'),
         sum(1 for _, k, _ in static if k == 'fmt')))
print()

ran_txt = [t for _, t in ran]
missing = []
for lineno, kind, key in static:
    if not key:
        continue
    hit = any(t.startswith(key) if kind == 'fmt' else t.startswith(key) for t in ran_txt)
    if not hit:
        missing.append((lineno, kind, key))

print('=== 靜態有、本輪實跑沒出現（＝這條沒被走到）===')
for lineno, kind, key in missing:
    print('  L%-5d [%s] %s' % (lineno, kind, key))
print('  小計 %d 條' % len(missing))
print()

# 反向：實跑有但靜態對不上（動態或日誌誤抓）
unmatched = []
for st, t in ran:
    ok = False
    for lineno, kind, key in static:
        if key and t.startswith(key):
            ok = True
            break
    if not ok:
        unmatched.append((st, t))
print('=== 實跑有、靜態前綴對不上（檢查解析是否誤抓日誌行）===')
for st, t in unmatched:
    print('  [%s] %s' % (st, t[:90]))
print('  小計 %d 條' % len(unmatched))
