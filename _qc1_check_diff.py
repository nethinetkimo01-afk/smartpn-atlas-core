# -*- coding: utf-8 -*-
"""查點1：pack drill 條目（check() 呼叫）逐版清單與 diff。
只讀 git 歷史，不改任何檔。標題用 AST 求值，不用 grep（交接單警惕：grep 會騙人）。
"""
import ast, subprocess, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

FILE = 'test_deploy_129_pack_drill.py'

def blob(sha):
    p = subprocess.run(['git', 'show', '%s:%s' % (sha, FILE)],
                       capture_output=True)
    if p.returncode != 0:
        return None
    return p.stdout.decode('utf-8', 'replace')

def titles(src):
    """回傳 [(lineno, title_or_None)]；title 只在第一個參數是純字面字串時求得。"""
    tree = ast.parse(src)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
           and node.func.id == 'check' and node.args:
            a = node.args[0]
            try:
                v = ast.literal_eval(a)
                t = v if isinstance(v, str) else None
            except Exception:
                t = None
            out.append((node.lineno, t))
    return sorted(out)

def loop_ctx(src):
    """找出被 for/while 包住的 check 行號（動態條數的來源）。"""
    tree = ast.parse(src)
    inloop = set()
    def walk(n, depth):
        for c in ast.iter_child_nodes(n):
            d = depth + (1 if isinstance(n, (ast.For, ast.While, ast.AsyncFor)) else 0)
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == 'check' and d > 0:
                inloop.add(c.lineno)
            walk(c, d)
    walk(tree, 0)
    return inloop

shas = sys.argv[1:]
data = {}
for s in shas:
    src = blob(s)
    if src is None:
        print('!! %s 沒有這個檔' % s)
        continue
    ts = titles(src)
    data[s] = ts
    inl = loop_ctx(src)
    print('%-10s check() 靜態呼叫數 = %3d   其中在迴圈內 = %d   標題非字面 = %d'
          % (s, len(ts), len(inl), sum(1 for _, t in ts if t is None)))

print()
if len(shas) >= 2:
    a, b = shas[0], shas[-1]
    if a in data and b in data:
        A = [t for _, t in data[a] if t]
        B = [t for _, t in data[b] if t]
        sa, sb = set(A), set(B)
        print('=== 只在舊版 %s 有（%d 條）===' % (a, len(sa - sb)))
        for t in A:
            if t not in sb:
                print('  -', t)
        print()
        print('=== 只在新版 %s 有（%d 條）===' % (b, len(sb - sa)))
        for t in B:
            if t not in sa:
                print('  +', t)
        print()
        print('=== 兩版皆有 = %d 條 ===' % len(sa & sb))
