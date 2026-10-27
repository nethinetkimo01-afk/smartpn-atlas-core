# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 9 批:在沙盒建一棵 HEAD 產品碼的樹(git archive),逐檔驗它 = HEAD,寫 state.json 給量表用。

開工時以為舊樹(第 13 批那一棵 b09_tree_9ede172)比 HEAD 舊(產品碼 b9bd5e2 → HEAD 有變的檔:share_backup.py、ie_list.html…),
所以另建;事後 `pending_225_b09_oldtree.py` 實比:舊樹產品碼 836 檔與 HEAD 去行尾差 0 檔不同(舊樹有跟著更新)。
另列舊樹裡有、git 沒有的檔(看沙盒站要不要它們)。
用法:python tools/pending_225_b09_tree.py
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b09')
OLD = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck', 'b09_tree_9ede172')
SEED_STATE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b05', 'state.json')


def git(*a):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    assert r.returncode == 0, r.stderr.decode('utf-8', 'replace')
    return r.stdout


def main():
    os.makedirs(BOX, exist_ok=True)
    head = git('rev-parse', '--short', 'HEAD').decode().strip()
    tree = os.path.join(BOX, 'tree_%s' % head)
    if not os.path.isdir(tree):
        tar = os.path.join(BOX, 'head_%s.tar' % head)
        io.open(tar, 'wb').write(git('archive', '--format=tar', 'HEAD'))
        with tarfile.open(tar) as t:
            t.extractall(tree)
        os.remove(tar)
    files = [x for x in git('ls-files', '-z').decode('utf-8').split('\0') if x]
    bad, miss, crlf = [], [], []
    for f in files:
        p = os.path.join(tree, f)
        if not os.path.isfile(p):
            if os.path.islink(p) or os.path.isdir(p):
                continue
            miss.append(f)
            continue
        want = git('cat-file', 'blob', 'HEAD:%s' % f)
        got = open(p, 'rb').read()
        if want != got:
            crlf.append(f)
            if want.replace(b'\r\n', b'\n') != got.replace(b'\r\n', b'\n'):
                bad.append(f)
    extra_old = []
    if os.path.isdir(OLD):
        fs = set(x.replace('/', os.sep) for x in files)
        for dp, dn, fn in os.walk(OLD):
            dn[:] = [d for d in dn if d not in ('__pycache__', '.git')]
            for n in fn:
                rel = os.path.relpath(os.path.join(dp, n), OLD)
                if rel not in fs and not rel.endswith('.pyc'):
                    extra_old.append(rel)
    seed = json.load(io.open(SEED_STATE, encoding='utf-8'))
    st = dict(seed, root=tree, head=head)
    io.open(os.path.join(BOX, 'state.json'), 'w', encoding='utf-8').write(json.dumps(st, ensure_ascii=False, indent=1))
    out = {'HEAD': head, 'tree': tree, 'git 檔數': len(files), '只差行尾檔數': len(crlf) - len(bad), '去掉行尾差仍不同': bad, '樹裡缺': miss,
           '舊樹有、git 沒有的檔(前 40)': extra_old[:40], '舊樹多出檔數': len(extra_old)}
    io.open(os.path.join(BOX, 'b09_tree.json'), 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if not bad and not miss else 1


if __name__ == '__main__':
    sys.exit(main())
