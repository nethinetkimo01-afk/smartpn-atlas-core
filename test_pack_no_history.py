# -*- coding: utf-8 -*-
"""安裝包不得帶 git 歷史(中樞 20261012_0850 條 1;C-1402)。

包內自證改成:程式樹逐檔清單 + 每檔 sha256、總 manifest 的 sha256、commit 短雜湊(只當標籤字串)、建包時間與批次號。
`C-5d` 的『包內外逐位元相同』以 manifest 逐檔 sha256 驗證,不以 bundle 驗證。

本檔驗(每一項都有紅向,沒有紅向的綠只是碰巧):
  A 建包:無 bundle/.git/pack、MANIFEST 有 tree/ 逐檔 sha256 且與 repo 的 blob 逐位元相同、MANIFEST.sha256 相符、tree_git_ids/target_tree 與 git 一致
  B 安裝前置 0-5(包完整性):正常過;改壞一個 tree 檔 / 刪 MANIFEST.sha256 / 塞 .git / 塞 release.bundle / 刪 tree → 各自必須擋
  C 安裝橋 bridge_tree(合成『舊 129』repo,autocrlf=true):裝完 HEAD^{tree} == 核可版 tree、舊檔被移除、工作樹乾淨;再裝一次 no-op;
    未追蹤檔撞名 → 拒絕且不動;回滾(reset --hard 錨點)後回到進場前
  python test_pack_no_history.py
"""
import argparse
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
ROOT = os.path.dirname(os.path.abspath(__file__))
RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def git(cwd, *a):
    return subprocess.run(['git'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')


tmp = tempfile.mkdtemp(prefix='nohist_')
try:
    packdir = os.path.join(tmp, 'pack')
    env = dict(os.environ, PACK_RELEASE_REF='HEAD', PYTHONIOENCODING='utf-8')
    b = subprocess.run([sys.executable, os.path.join(ROOT, 'build_129_pack.py'), '--out', packdir], cwd=ROOT, env=env,
                       capture_output=True, encoding='utf-8', errors='replace', timeout=900)
    ck('A0 建包成功(PACK_RELEASE_REF=HEAD)', b.returncode == 0, (b.stdout or '')[-300:])
    man = json.load(open(os.path.join(packdir, 'MANIFEST.json'), encoding='utf-8'))
    files = man['files']
    approved = man['target_commit']
    hist = [os.path.join(dp, x) for dp, dn, fn in os.walk(packdir) for x in (dn + fn)
            if x.lower() == '.git' or x.lower().endswith(('.bundle', '.pack', '.idx'))]
    ck('A1 包內沒有任何 git 歷史物件(無 .git/*.bundle/*.pack/*.idx)、MANIFEST 不含 release.bundle、git_history_in_pack=False',
       not hist and 'release.bundle' not in files and man.get('git_history_in_pack') is False, hist[:3])
    tree_keys = [k for k in files if k.startswith('tree/')]
    ck('A2 MANIFEST 有程式樹逐檔 sha256(%d 檔)與 tree_manifest_sha256、commit 標籤是字串、有建包時間與批次欄' % len(tree_keys),
       len(tree_keys) > 100 and man.get('tree_files') == len(tree_keys) and len(man.get('tree_manifest_sha256', '')) == 64
       and isinstance(approved, str) and len(approved) == 40 and man.get('build_time') and 'batch' in man, man.get('tree_files'))
    # 逐檔與 repo 的 blob 逐位元相同(用 git 的 blob 內容 sha256 對)
    import hashlib
    ls = subprocess.run(['git', 'ls-tree', '-r', '-z', '--full-tree', approved], cwd=ROOT, capture_output=True).stdout
    bad = []
    n = 0
    for rec in ls.split(b'\0'):
        if not rec:
            continue
        meta, path = rec.split(b'\t', 1)
        oid = meta.split()[2].decode()
        p = path.decode('utf-8')
        blob = subprocess.run(['git', 'cat-file', 'blob', oid], cwd=ROOT, capture_output=True).stdout
        n += 1
        if files.get('tree/' + p) != hashlib.sha256(blob).hexdigest() or man['tree_git_ids'].get(p) != oid:
            bad.append(p)
        if len(bad) >= 5:
            break
    ck('A3 程式樹 %d 檔逐檔與 repo 的 blob 逐位元相同(sha256 + git blob id)' % n, not bad and n == len(tree_keys), bad)
    tgt_tree = subprocess.run(['git', 'rev-parse', '%s^{tree}' % approved], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
    ck('A4 target_tree == 核可版的 git tree oid', man.get('target_tree') == tgt_tree and len(tgt_tree) == 40, (man.get('target_tree'), tgt_tree))
    msha = hashlib.sha256(open(os.path.join(packdir, 'MANIFEST.json'), 'rb').read()).hexdigest()
    ck('A5 MANIFEST.sha256 == MANIFEST.json 實算(總 manifest 的 sha256)', open(os.path.join(packdir, 'MANIFEST.sha256')).read().split()[0] == msha)

    # ── B:載入「包裡的」_deploy_129,對包跑 0-5 ──
    def load_dep(pdir):
        sys.path.insert(0, pdir)
        for m in ('_backup_129', '_smoke_129', '_deploy_129'):
            sys.modules.pop(m, None)
        spec = importlib.util.spec_from_file_location('_deploy_129', os.path.join(pdir, '_deploy_129.py'))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.path.remove(pdir)
        return mod

    def mkdeploy(mod, root):
        a = argparse.Namespace(root=root, branch='release', remote='x', port=5999, db=None, simulate_fail=None, dry_run=False)
        return mod.Deploy(a)

    fake_root = os.path.join(tmp, 'r0'); os.makedirs(fake_root)
    dep = load_dep(packdir)
    ck('B1 包完整性 0-5:完整的包 → 過', mkdeploy(dep, fake_root).pack_integrity() is True)

    def variant(name, mutate):
        pd = os.path.join(tmp, name)
        shutil.copytree(packdir, pd)
        mutate(pd)
        m = load_dep(pd)
        d = mkdeploy(m, fake_root)
        ok = d.pack_integrity()
        return ok, d.r.get('detail', '')

    first = sorted(tree_keys)[0]

    def tamper(pd):
        fp = os.path.join(pd, *first.split('/'))
        open(fp, 'ab').write(b'\n#tampered')
    ok, det = variant('v_tamper', tamper)
    ck('B2 紅向:改壞一個程式樹檔 → 0-5 擋(且指名該檔)', ok is False and first in det, det)
    ok, det = variant('v_nomsha', lambda pd: os.remove(os.path.join(pd, 'MANIFEST.sha256')))
    ck('B3 紅向:缺 MANIFEST.sha256 → 0-5 擋', ok is False and 'MANIFEST.sha256' in det, det)
    ok, det = variant('v_manedit', lambda pd: open(os.path.join(pd, 'MANIFEST.json'), 'ab').write(b' '))
    ck('B4 紅向:MANIFEST.json 被改(總 manifest sha256 不符)→ 0-5 擋', ok is False and '總 manifest sha256 不符' in det, det)
    ok, det = variant('v_git', lambda pd: os.makedirs(os.path.join(pd, '.git')))
    ck('B5 紅向:包內塞 .git → 0-5 擋(包內不得帶 git 歷史)', ok is False and '歷史' in det, det)
    ok, det = variant('v_bundle', lambda pd: open(os.path.join(pd, 'release.bundle'), 'wb').write(b'x'))
    ck('B6 紅向:包內塞 release.bundle → 0-5 擋', ok is False and '歷史' in det, det)
    ok, det = variant('v_notree', lambda pd: shutil.rmtree(os.path.join(pd, 'tree')))
    ck('B7 紅向:移走 tree/ → 0-5 擋', ok is False, det)

    # ── C:bridge_tree ──
    old = os.path.join(tmp, 'old129')
    os.makedirs(old)
    tarp = os.path.join(tmp, 'old.tar')
    subprocess.run(['git', 'archive', '--format=tar', '-o', tarp, 'HEAD~25'], cwd=ROOT, check=True)
    with tarfile.open(tarp) as t:
        t.extractall(old)
    open(os.path.join(old, 'LEGACY_ONLY_FILE.txt'), 'w', encoding='utf-8').write('舊 129 才有的追蹤檔,核可版沒有 → 應被移除\n')
    git(old, 'init', '-q'); git(old, 'config', 'core.autocrlf', 'true')
    git(old, 'add', '-A'); git(old, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'old 129')
    anchor = git(old, 'rev-parse', 'HEAD').stdout.strip()
    old_tree = git(old, 'rev-parse', 'HEAD^{tree}').stdout.strip()
    open(os.path.join(old, 'LOCAL_UNTRACKED.log'), 'w', encoding='utf-8').write('現場未追蹤檔不得被動\n')
    d = mkdeploy(dep, old)
    d.r['anchor'] = anchor
    ok = d.bridge_tree()
    now_tree = git(old, 'rev-parse', 'HEAD^{tree}').stdout.strip()
    ck('C1 bridge_tree:裝完 HEAD^{tree} == 核可版的 tree(包內無歷史、一顆本機 commit)', ok is True and now_tree == tgt_tree, (ok, now_tree[:10], tgt_tree[:10], d.r.get('detail')))
    ck('C2 舊 129 才有的追蹤檔被移除、現場未追蹤檔沒被動、本機分支 release 指向新 commit、工作樹乾淨',
       not os.path.exists(os.path.join(old, 'LEGACY_ONLY_FILE.txt')) and os.path.exists(os.path.join(old, 'LOCAL_UNTRACKED.log'))
       and git(old, 'rev-parse', 'release').stdout.strip() == git(old, 'rev-parse', 'HEAD').stdout.strip()
       and not [x for x in git(old, 'status', '--porcelain', '--untracked-files=no').stdout.splitlines() if x.strip()])
    head_after = git(old, 'rev-parse', 'HEAD').stdout.strip()
    d2 = mkdeploy(dep, old); d2.r['anchor'] = head_after
    ok2 = d2.bridge_tree()
    ck('C3 再裝一次 → no-op(不產生新 commit)', ok2 is True and git(old, 'rev-parse', 'HEAD').stdout.strip() == head_after
       and any('no-op' in s_['detail'] or 'no-op' in s_['name'] for s_ in d2.r['steps']), d2.r['steps'][-1:])
    # 回滾:reset --hard 錨點 → 程式樹回到進場前(restore() 用的就是這兩條 git 指令)
    git(old, 'checkout', '-B', git(old, 'rev-parse', '--abbrev-ref', 'HEAD').stdout.strip() or 'master', anchor)
    git(old, 'reset', '--hard', anchor)
    ck('C4 回滾(checkout -B + reset --hard 錨點)後 HEAD^{tree} == 進場前、舊檔回來', git(old, 'rev-parse', 'HEAD^{tree}').stdout.strip() == old_tree
       and os.path.exists(os.path.join(old, 'LEGACY_ONLY_FILE.txt')))
    # 紅向:未追蹤檔撞名 → 拒絕、不動
    rel = [k[5:] for k in sorted(tree_keys) if k.startswith('tree/') and not os.path.exists(os.path.join(old, *k[5:].split('/')))]   # 2026-10-12:不再限 00_HANDOFF/(舊樹錨在 HEAD~25,HEAD 往前走後 00_HANDOFF 都已存在於舊樹,候選變空 → 假紅);任何『舊樹沒有、程式樹有』的檔都能當撞名點
    assert rel, '舊樹與程式樹完全相同,找不到撞名點(這條紅向無從造出,不得當綠)'
    coll_path = rel[0]
    os.makedirs(os.path.dirname(os.path.join(old, *coll_path.split('/'))), exist_ok=True)
    open(os.path.join(old, *coll_path.split('/')), 'w', encoding='utf-8').write('現場自己放的未追蹤檔,與包內程式樹撞名\n')
    before = git(old, 'rev-parse', 'HEAD').stdout.strip()
    d3 = mkdeploy(dep, old); d3.r['anchor'] = before
    ok3 = d3.bridge_tree()
    ck('C5 紅向:現場未追蹤檔與程式樹撞名 → bridge 拒絕(不靜默蓋掉)、HEAD 沒動、該檔內容仍是現場的',
       ok3 is False and git(old, 'rev-parse', 'HEAD').stdout.strip() == before
       and '現場自己放' in open(os.path.join(old, *coll_path.split('/')), encoding='utf-8').read(), (ok3, d3.r.get('detail')))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('=' * 50)
print('安裝包無歷史:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
