# -*- coding: utf-8 -*-
"""安裝包不得帶 git 歷史(中樞 20261012_0850 條 1;C-1402)。

包內自證改成:程式樹逐檔清單 + 每檔 sha256、總 manifest 的 sha256、commit 短雜湊(只當標籤字串)、建包時間與批次號。
`C-5d` 的『包內外逐位元相同』以 manifest 逐檔 sha256 驗證,不以 bundle 驗證。

本檔驗(每一項都有紅向,沒有紅向的綠只是碰巧):
  A 建包:無 bundle/.git/pack、MANIFEST 有 tree/ 逐檔 sha256 且與 repo 的 blob 逐位元相同、MANIFEST.sha256 相符、tree_git_ids/target_tree 與 git 一致
  B 安裝前置 0-5(包完整性):正常過;改壞一個 tree 檔 / 刪 MANIFEST.sha256 / 塞 .git / 塞 release.bundle / 刪 tree → 各自必須擋
  C 換碼 bridge_tree(★2026-10-15 主鏈去 git 化:合成『舊 129』現場目錄,【沒有 .git】):裝完逐檔 == MANIFEST、包外現場檔不動、
    被換掉的檔有備份與紀錄;再裝一次 no-op;還原後程式碼逐檔快照 == 進場前;撞名的現場檔先備份、還原後內容回來;
    紅向:程式碼備份被移走 → 還原必須報「還原失敗:程式碼雜湊…」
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
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件);壞輸入式:觀測值 = 被測檢查對好 / 壞輸入的實際回傳


def verdict(name, target, base_row, red_row):
    v = RF.judge(name, target, RF.observations([base_row]), [red_row])
    VERDICTS.append(v)
    print('  ' + v.line())
    sys.stdout.flush()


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
        for m in ('_backup_129', '_smoke_129', '_deploy_129', '_site_detect'):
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
    _d1 = mkdeploy(dep, fake_root)
    _ok1 = _d1.pack_integrity()
    ck('B1 包完整性 0-5:完整的包 → 過', _ok1 is True)
    integ_base = ('integrity', _ok1 is True, (_ok1, _d1.r.get('detail', '')))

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
    verdict('B2 紅向:改壞一個程式樹檔', 'integrity', integ_base, ('integrity', ok is True, (ok, det)))
    ok, det = variant('v_nomsha', lambda pd: os.remove(os.path.join(pd, 'MANIFEST.sha256')))
    ck('B3 紅向:缺 MANIFEST.sha256 → 0-5 擋', ok is False and 'MANIFEST.sha256' in det, det)
    verdict('B3 紅向:缺 MANIFEST.sha256', 'integrity', integ_base, ('integrity', ok is True, (ok, det)))
    ok, det = variant('v_manedit', lambda pd: open(os.path.join(pd, 'MANIFEST.json'), 'ab').write(b' '))
    ck('B4 紅向:MANIFEST.json 被改(總 manifest sha256 不符)→ 0-5 擋', ok is False and '總 manifest sha256 不符' in det, det)
    verdict('B4 紅向:MANIFEST.json 被改(總 manifest sha256 不符)', 'integrity', integ_base, ('integrity', ok is True, (ok, det)))
    ok, det = variant('v_git', lambda pd: os.makedirs(os.path.join(pd, '.git')))
    ck('B5 紅向:包內塞 .git → 0-5 擋(包內不得帶 git 歷史)', ok is False and '歷史' in det, det)
    verdict('B5 紅向:包內塞 .git', 'integrity', integ_base, ('integrity', ok is True, (ok, det)))
    ok, det = variant('v_bundle', lambda pd: open(os.path.join(pd, 'release.bundle'), 'wb').write(b'x'))
    ck('B6 紅向:包內塞 release.bundle → 0-5 擋', ok is False and '歷史' in det, det)
    verdict('B6 紅向:包內塞 release.bundle', 'integrity', integ_base, ('integrity', ok is True, (ok, det)))
    ok, det = variant('v_notree', lambda pd: shutil.rmtree(os.path.join(pd, 'tree')))
    ck('B7 紅向:移走 tree/ → 0-5 擋', ok is False, det)
    verdict('B7 紅向:移走 tree/', 'integrity', integ_base, ('integrity', ok is True, (ok, det)))

    # ── C:bridge_tree(無 git;現場目錄沒有 .git)──
    old = os.path.join(tmp, 'old129')
    os.makedirs(old)
    tarp = os.path.join(tmp, 'old.tar')
    subprocess.run(['git', 'archive', '--format=tar', '-o', tarp, 'HEAD~25'], cwd=ROOT, check=True)   # 測試工具在開發機取舊樹;現場目錄本身不帶 .git
    with tarfile.open(tarp) as t:
        t.extractall(old)
    open(os.path.join(old, 'LEGACY_ONLY_FILE.txt'), 'w', encoding='utf-8').write('舊 129 才有的檔,包內沒有 → 不動(沒有 git 分不出程式或資料,寧可留著)\n')
    open(os.path.join(old, 'LOCAL_UNTRACKED.log'), 'w', encoding='utf-8').write('現場檔不得被動\n')
    rel = [k[5:] for k in sorted(tree_keys) if os.path.exists(os.path.join(old, *k[5:].split('/')))
           and dep._sha256_file(os.path.join(old, *k[5:].split('/'))) != files[k]]
    assert rel, '舊樹與程式樹完全相同,找不到會被換掉的檔(這條驗不出東西,不得當綠)'
    coll_path = rel[0]
    open(os.path.join(old, *coll_path.split('/')), 'w', encoding='utf-8').write('現場自己改過的版本,與包內程式樹撞名\n')
    paths = dep.tree_paths(man)
    snap0 = dep.code_snapshot(old, paths)
    ck('C0 前提:舊現場目錄沒有 .git、拍得到程式碼快照、確實有會被換掉的檔(%d 個)' % sum(1 for p_ in paths if snap0[p_] != files['tree/' + p_]),
       not os.path.exists(os.path.join(old, '.git')) and len(snap0) == len(paths) and any(snap0[p_] != files['tree/' + p_] for p_ in paths))
    d = mkdeploy(dep, old)
    d.r['anchor_files'] = snap0
    d.r['anchor'] = dep.snapshot_id(snap0)
    ok = d.bridge_tree()
    snap1 = dep.code_snapshot(old, paths)
    ck('C1 bridge_tree:裝完程式樹 %d 檔逐檔 sha256 == MANIFEST(不呼叫 git)' % len(paths),
       ok is True and all(dep.installed_ok(os.path.join(old, *p_.split('/')), files['tree/' + p_]) for p_ in paths), (ok, d.r.get('detail')))
    bats = [p_ for p_ in paths if p_.lower().endswith(('.bat', '.cmd'))]
    lf_only = [p_ for p_ in bats if b'\n' in open(os.path.join(old, *p_.split('/')), 'rb').read().replace(b'\r\n', b'')]
    ck('C7 .bat/.cmd(%d 支)在現場一律是 CRLF(沒有裸 LF;cmd 遇裸 LF 的標籤 / goto 會吃壞)' % len(bats), bats and not lf_only, lf_only[:3])
    cb = d.r.get('code_backup') or {}
    ck('C2 包外現場檔不動;被換掉的檔備份在 _code_backup 且有紀錄檔;撞名檔原內容在備份裡',
       os.path.exists(os.path.join(old, 'LEGACY_ONLY_FILE.txt')) and os.path.exists(os.path.join(old, 'LOCAL_UNTRACKED.log'))
       and cb.get('dir') and os.path.isfile(os.path.join(cb['dir'], dep.BACKUP_RECORD)) and coll_path in cb.get('replaced', [])
       and '現場自己改過' in open(os.path.join(cb['dir'], *coll_path.split('/')), encoding='utf-8').read()
       and dep.load_code_backup(old, 0)['dir'] == cb['dir'], cb.get('dir'))
    d2 = mkdeploy(dep, old)
    d2.r['anchor_files'] = snap1
    nb = len(os.listdir(os.path.join(old, '_code_backup')))
    ok2 = d2.bridge_tree()
    ck('C3 再裝一次 → no-op(不換檔、不多一份備份)', ok2 is True and any('no-op' in s_['detail'] for s_ in d2.r['steps'])
       and len(os.listdir(os.path.join(old, '_code_backup'))) == nb, d2.r['steps'][-1:])
    d.db = os.path.join(tmp, 'no_db.sqlite')
    d.r['pre'] = dep.fingerprint(d.db)
    d.r['pre_alive'] = dep.port_alive(d.port)
    rok = d.restore('測試還原')
    snap2 = dep.code_snapshot(old, paths)
    ck('C4 還原:程式碼逐檔快照 == 進場前(放回換掉的、移走新加的)、三項還原斷言全過',
       rok is True and dep.snapshot_diff(snap0, snap2) == [] and not d.r.get('restore_fail'), d.r.get('restore_fail'))
    restore_base = ('restore', rok is True, (rok, d.r.get('restore_fail')))
    ck('C5 撞名的現場檔:還原後內容回到現場自己的版本',
       '現場自己改過' in open(os.path.join(old, *coll_path.split('/')), encoding='utf-8').read())
    # 紅向:裝一次 → 把程式碼備份移走 → 還原 → 必須報還原失敗並指名程式碼雜湊
    d4 = mkdeploy(dep, old)
    d4.r['anchor_files'] = snap2
    d4.bridge_tree()
    shutil.rmtree(d4.r['code_backup']['dir'])
    d4.db = d.db
    d4.r['pre'], d4.r['pre_alive'] = d.r['pre'], d.r['pre_alive']
    rok4 = d4.restore('紅向:備份被移走')
    ck('C6 紅向:程式碼備份被移走 → 還原失敗,且寫明「程式碼雜湊」那一項(不得只說不明)',
       rok4 is False and any('程式碼' in x for x in d4.r.get('restore_fail') or []), d4.r.get('restore_fail'))
    verdict('C6 紅向:程式碼備份被移走', 'restore', restore_base, ('restore', rok4 is True, (rok4, d4.r.get('restore_fail'))))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('=' * 50)
print('安裝包無歷史:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if all(RES) else 1)
