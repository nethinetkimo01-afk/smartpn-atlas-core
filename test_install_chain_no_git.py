# -*- coding: utf-8 -*-
"""C-1487:安裝鏈去 git 化的靜態守門(工單 20261015〈安裝目標路徑與開機自啟_129實戰缺陷〉第五項)。

安裝鏈 = 安裝包裡、現場會被執行的檔:deploy_129 的驅動與 .bat、flask_backend/me129_first_update.py、
         一鍵安裝那一包(tools/oneclick/*.py、*.bat)。
斷言(逐檔、以 AST 與逐行掃描,不是搜一個字):
  G1 沒有任何 subprocess 呼叫的命令是 git(['git', …] / 'git …' 字串 / git(...) 包裝函式)
  G2 沒有定義或呼叫 git / head_commit / current_branch / resolve_commit / read_last_good 這類 git 包裝
  G3 程式碼(非註解、非文件字串)裡沒有 github.com / origin / DEFAULT_REMOTE / DEFAULT_BRANCH
  G4 建包白名單(build_129_pack.PACK_FILES)不含 _credcheck.py
  前提:安裝鏈檔一個都不缺(母體非空,檔案真的存在)

  python test_install_chain_no_git.py              驗現行(必須全綠)
  python test_install_chain_no_git.py --redproof   拿改前版本(git cb1ce9a)跑同一組斷言,必須翻紅
"""
import ast
import io
import os
import re
import subprocess
import sys
import tempfile

if getattr(sys.stdout, 'reconfigure', None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
OLD_REV = 'cb1ce9a'
CHAIN_PY = ['deploy_129/_pack_main.py', 'deploy_129/_deploy_129.py', 'deploy_129/_backup_129.py',
            'deploy_129/_smoke_129.py', 'deploy_129/_rollback_129.py', 'flask_backend/me129_first_update.py',
            'tools/oneclick/oneclick_install.py', 'tools/oneclick/start_service.py']
CHAIN_BAT = ['deploy_129/deploy_129.bat', 'deploy_129/atlas_129_rollback.bat',
             'tools/oneclick/一鍵安裝.bat', 'tools/oneclick/啟動.bat']
GIT_WRAPPERS = {'git', 'head_commit', 'current_branch', 'resolve_commit', 'read_last_good'}
BAD_WORDS = re.compile(r'github\.com|\borigin\b|DEFAULT_REMOTE|DEFAULT_BRANCH')


def _call_name(f):
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


def scan_py(src):
    """回 (G1 違規, G2 違規, G3 違規) 各一串說明。"""
    tree = ast.parse(src)
    g1, g2, g3 = [], [], []
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and node.body \
                and isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], 'value', None), ast.Constant) \
                and isinstance(node.body[0].value.value, str):
            docs.add(id(node.body[0].value))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in GIT_WRAPPERS:
            g2.append('第 %d 行定義 %s()' % (node.lineno, node.name))
        if isinstance(node, ast.Call):
            nm = _call_name(node.func)
            if nm in GIT_WRAPPERS:
                g2.append('第 %d 行呼叫 %s()' % (node.lineno, nm))
            if nm in ('run', 'Popen', 'call', 'check_call', 'check_output', 'sysrun') and node.args:
                a0 = node.args[0]
                first = None
                if isinstance(a0, (ast.List, ast.Tuple)) and a0.elts and isinstance(a0.elts[0], ast.Constant):
                    first = str(a0.elts[0].value)
                elif isinstance(a0, ast.BinOp) and isinstance(a0.left, (ast.List, ast.Tuple)) and a0.left.elts \
                        and isinstance(a0.left.elts[0], ast.Constant):
                    first = str(a0.left.elts[0].value)
                elif isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                    first = a0.value.split()[0] if a0.value.split() else ''
                if first is not None and os.path.basename(first).lower() in ('git', 'git.exe'):
                    g1.append('第 %d 行 %s([%r, …])' % (node.lineno, nm, first))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            if re.search(r'github\.com', node.value):
                g3.append('第 %d 行字串含 github.com' % node.lineno)
        if isinstance(node, ast.Name) and BAD_WORDS.fullmatch(node.id or ''):
            g3.append('第 %d 行用到 %s' % (node.lineno, node.id))
    return g1, g2, g3


def scan_bat(src):
    bad = []
    for i, ln in enumerate(src.splitlines(), 1):
        s = ln.strip()
        if not s or s.upper().startswith('REM') or s.startswith('::'):
            continue
        if re.search(r'(^|[\s&|("])git(\.exe)?\s', s, re.I) or re.search(r'github\.com', s, re.I):
            bad.append('第 %d 行:%s' % (i, s[:80]))
    return bad


def run(read, obs=None):
    res = []
    obs = [] if obs is None else obs

    def check(name, ok, got):
        res.append(ok)
        obs.append((name.split(' ')[0], ok, got))   # 觀測值 = 掃描器對該版本的實際輸出(違規處數 / 白名單項數)
        print('  [%s] %s — %s' % ('OK' if ok else 'NG', name, got))

    missing = [f for f in CHAIN_PY + CHAIN_BAT if read(f) is None]
    check('前提:安裝鏈 %d 支檔全部讀得到' % len(CHAIN_PY + CHAIN_BAT), not missing, missing or '全在')
    g1 = g2 = g3 = 0
    for f in CHAIN_PY:
        src = read(f)
        if src is None:
            continue
        a, b, c = scan_py(src)
        for x in a:
            print('      G1 %s %s' % (f, x))
        for x in b:
            print('      G2 %s %s' % (f, x))
        for x in c:
            print('      G3 %s %s' % (f, x))
        g1 += len(a)
        g2 += len(b)
        g3 += len(c)
    gb = 0
    for f in CHAIN_BAT:
        src = read(f)
        if src is None:
            continue
        for x in scan_bat(src):
            print('      G1 %s %s' % (f, x))
            gb += 1
    check('G1 安裝鏈沒有任何 git 子行程呼叫(.py + .bat)', g1 + gb == 0, '違規 %d 處' % (g1 + gb))
    check('G2 安裝鏈沒有 git 包裝函式(git/head_commit/current_branch/resolve_commit/read_last_good)', g2 == 0, '違規 %d 處' % g2)
    check('G3 安裝鏈程式碼沒有 github.com / origin / DEFAULT_REMOTE / DEFAULT_BRANCH', g3 == 0, '違規 %d 處' % g3)
    bsrc = read('build_129_pack.py') or ''
    m = re.search(r'PACK_FILES\s*=\s*\((.*?)\)\s*\n\s*(?:#|PACK_|[A-Z_]+\s*=)', bsrc, re.S)
    body = m.group(1) if m else ''
    entries = re.findall(r"'([^']+)'", re.sub(r'#.*', '', body))
    check('G4 建包白名單不含 _credcheck.py', bool(entries) and '_credcheck.py' not in entries, '白名單 %d 項' % len(entries))
    return res


def main():
    def read(f):
        p = os.path.join(ROOT, *f.split('/'))
        return io.open(p, encoding='utf-8', errors='replace').read() if os.path.isfile(p) else None
    if '--redproof' in sys.argv:
        def read_old(f):
            p = subprocess.run(['git', '-C', ROOT, 'show', '%s:%s' % (OLD_REV, f)], capture_output=True)
            return p.stdout.decode('utf-8', 'replace') if p.returncode == 0 else None
        # 紅向框架:先跑正向(現行)取觀測值基準,再跑改前版本
        print('正向(現行,取觀測值基準)')
        obs0 = []
        run(read, obs0)
        base_obs = RF.observations(obs0)
        # 機制層:改前版本必須真的取得到、且安裝鏈至少一支檔與現行不同(否則「改前版本」沒下成功)
        mech = None
        diff = [f for f in CHAIN_PY + CHAIN_BAT if read_old(f) is not None and read_old(f) != read(f)]
        if not diff:
            mech = '改前版本 %s 取不到或安裝鏈檔與現行完全相同' % OLD_REV
        print('紅向:改前版本 %s(與現行不同的安裝鏈檔 %d 支)' % (OLD_REV, len(diff)))
        obs1 = []
        res = run(read_old, obs1)
        red = [i for i, ok in enumerate(res) if not ok]
        vs = [RF.judge('改前版本 %s → %s' % (OLD_REV, t), t, base_obs, obs1, mech) for t in ('G1', 'G2')]
        for v in vs:
            print('  ' + v.line())
        print('紅向結果:翻紅 %d 項(G1、G2 必須紅)' % len(red))
        print('紅向框架:' + RF.summary(vs))
        return 0 if (1 in red and 2 in red and all(v.counted for v in vs)) else 1

    res = run(read)
    print('%d/%d' % (res.count(True), len(res)))
    return 0 if all(res) else 1


if __name__ == '__main__':
    sys.exit(main())
