# -*- coding: utf-8 -*-
r"""verify_pack_three.py —— 出包三項技術驗證(夜間工單 20261015 第六項 1 的寫法),對一個已建好的安裝包跑,不改包本身。
  一 碼來自包內:MANIFEST 標 code_carrier=tree、git_history_in_pack=False;tree/ 每檔存在且 sha256 == MANIFEST;
     包裡的 _deploy_129 對這個包跑 0-5 包完整性 → 過;安裝鏈三支(_pack_main / _deploy_129 / _site_detect)沒有任何 git 子行程呼叫。
  二 移走包內碼必紅:複製到暫存區,(a) 整個 tree/ 移走、(b) 移走一個程式樹檔 → 0-5 都必須擋(b 要指名那個檔)。
  三 MANIFEST 與 tree 相符:build_129_pack.gate_manifest 從磁碟重算(清單有磁碟沒有 / 磁碟有清單沒有 / 雜湊 / tree 總雜湊 / MANIFEST.sha256)。
★不得污染受驗的包:sys.dont_write_bytecode(載入包裡的模組不寫 __pycache__);第三項先跑(在任何載入之前),結束前再跑一次確認包沒被動。
  (試跑實得:未關 bytecode 時,載入包內模組會在包裡留下 __pycache__ → 第三項「磁碟有、清單沒有」。)
用法:python tools/verify_pack_three.py <安裝包目錄>   (三項全過 exit 0)"""
import ast
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import stat
import sys
import tempfile
import time


def _clear_ro(func, path, exc):
    """rmtree 碰到唯讀檔 / 唯讀資料夾:拿掉唯讀屬性再刪一次。"""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def rm_tree_retry(path, tries=10):
    """移走包內碼那一步用。根因(2026-10-19 實得三次 WinError 5):DC 裡的安裝包資料夾帶 Windows「唯讀」屬性
    (雲端硬碟同步後才有;10-17 那包當時沒有),copytree 把屬性一起複製,rmdir 唯讀資料夾被拒 —— 檔刪得掉、資料夾刪不掉。
    做法:碰到存取被拒先拿掉唯讀再刪;仍不行再等 1 秒重試,最多 tries 次。最後確認路徑真的不在(破壞有下成功)才回;
    沒刪掉就丟例外,不得當成「移走了」。"""
    for i in range(tries):
        try:
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=_clear_ro)
            else:
                shutil.rmtree(path, onerror=_clear_ro)
        except PermissionError:
            time.sleep(1)
        if not os.path.exists(path):
            return i + 1
    raise RuntimeError('移不走 %s(重試 %d 次仍在)' % (path, tries))

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = []


def ck(n, ok, d=''):
    RES.append((n, bool(ok)))
    print('  [%s] %s%s' % ('OK' if ok else 'X', n, '' if ok else '   ← ' + str(d)[:400]))


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def load_dep(pdir):
    sys.path.insert(0, pdir)
    for m in ('_backup_129', '_smoke_129', '_deploy_129', '_site_detect'):
        sys.modules.pop(m, None)
    spec = importlib.util.spec_from_file_location('_deploy_129', os.path.join(pdir, '_deploy_129.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.path.remove(pdir)
    return mod


def integrity(pdir, root):
    mod = load_dep(pdir)
    a = argparse.Namespace(root=root, branch='release', remote='x', port=5999, db=None, simulate_fail=None, dry_run=False)
    d = mod.Deploy(a)
    import io
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        ok = d.pack_integrity()
    return ok, d.r.get('detail', '')


def git_calls(path):
    """AST:找真正的 git 子行程呼叫 —— 呼叫的引數裡有 list/tuple 第一個元素是字串 'git',或字串引數以 'git ' 開頭。
    註解、docstring、不是呼叫引數的字串常數(例如垃圾字清單)不算。"""
    tree = ast.parse(open(path, encoding='utf-8', errors='replace').read())
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        for arg in list(node.args) + [k.value for k in node.keywords]:
            if isinstance(arg, (ast.List, ast.Tuple)) and arg.elts and isinstance(arg.elts[0], ast.Constant) and arg.elts[0].value == 'git':
                hits.append(node.lineno)
            elif isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith('git '):
                hits.append(node.lineno)
    return hits


def gate3(pack, label):
    sys.path.insert(0, ROOT)
    import build_129_pack as bp
    ok, probs = bp.gate_manifest(pack)
    ck(label, ok, probs[:5])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pack')
    a = ap.parse_args()
    pack = os.path.abspath(a.pack)
    man = json.load(open(os.path.join(pack, 'MANIFEST.json'), encoding='utf-8'))
    files = man.get('files') or {}
    tree = sorted(k for k in files if k.startswith('tree/'))
    print('包:%s\nMANIFEST sha256:%s\n' % (pack, sha(os.path.join(pack, 'MANIFEST.json'))))
    print('三 MANIFEST 與 tree 相符(先跑,在任何載入之前)')
    gate3(pack, '3-1 gate_manifest 從磁碟重算:清單有磁碟沒有 0、磁碟有清單沒有 0、雜湊 / tree 總雜湊 / MANIFEST.sha256 全符')
    print('\n一 碼來自包內')
    ck('1-1 MANIFEST:code_carrier=tree、git_history_in_pack=False、self_contained=True、tree/ %d 檔' % len(tree),
       man.get('code_carrier') == 'tree' and man.get('git_history_in_pack') is False and man.get('self_contained') is True and len(tree) > 100,
       (man.get('code_carrier'), man.get('git_history_in_pack'), len(tree)))
    bad = [k for k in tree if not os.path.isfile(os.path.join(pack, *k.split('/'))) or sha(os.path.join(pack, *k.split('/'))) != files[k]]
    ck('1-2 tree/ 每檔存在且 sha256 == MANIFEST(%d 檔)' % len(tree), not bad, bad[:5])
    tmp = tempfile.mkdtemp(prefix='pack3_')
    try:
        root = os.path.join(tmp, 'r0')
        os.makedirs(root)
        ok, det = integrity(pack, root)
        ck('1-3 包裡的 _deploy_129 對本包跑 0-5 包完整性 → 過', ok is True, det)
        hits = []
        for f in ('_pack_main.py', '_deploy_129.py', '_site_detect.py', '_cleanup_old.py', '_backup_129.py', '_smoke_129.py'):
            p = os.path.join(pack, f)
            if os.path.isfile(p):
                hits += ['%s:%d' % (f, n) for n in git_calls(p)]
        ck('1-4 安裝鏈(_pack_main/_deploy_129/_site_detect/_cleanup_old/_backup_129/_smoke_129)沒有 git 子行程呼叫(AST)', not hits, hits[:5])
        print('\n二 移走包內碼必紅')
        pa = os.path.join(tmp, 'notree')
        shutil.copytree(pack, pa)
        n_try = rm_tree_retry(os.path.join(pa, 'tree'))
        print('  (tree/ 移走:第 %d 次成功,路徑已不在)' % n_try)
        ok, det = integrity(pa, root)
        ck('2-1 整個 tree/ 移走 → 0-5 擋', ok is False, det)
        pb = os.path.join(tmp, 'onefile')
        shutil.copytree(pack, pb)
        victim = 'tree/flask_backend/serve.py' if 'tree/flask_backend/serve.py' in files else tree[0]
        os.remove(os.path.join(pb, *victim.split('/')))
        assert not os.path.exists(os.path.join(pb, *victim.split('/'))), '破壞沒下成功:%s 還在' % victim
        ok, det = integrity(pb, root)
        ck('2-2 移走一個程式樹檔(%s)→ 0-5 擋且指名該檔' % victim, ok is False and victim in det, det[:300])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('\n三(再跑一次)驗證過程沒有動到受驗的包')
    gate3(pack, '3-2 驗完再重算一次 gate_manifest 仍全符(本工具沒有在包裡留下任何檔)')
    n = sum(ok for _, ok in RES)
    print('\n出包三項技術驗證:共 %d 項,通過 %d,不合 %d' % (len(RES), n, len(RES) - n))
    return 0 if n == len(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
