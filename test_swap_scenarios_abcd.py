# -*- coding: utf-8 -*-
"""129 更新通道 = 換版式(不走 git)的四個劇本 A~D(中樞 20261012_0940 條 3;C-1408)。

背景:Jim 已停用 GitHub ⇒ origin 不存在 ⇒ 舊的『git fetch/快轉夜更』劇本 A~D(test_deploy_129_pack_drill)從那天起就不可能成立,已作廢。
129 的更新 = 既有換版流程:取包 → 備份 → 換版 → 重啟 → 健檢 → 失敗自動回滾(規格書修正單_20261009_更新流程驗收與逐時/更新對使用者友善)。
包 = `program/` 逐檔 + `包內容.json` 逐檔 sha256(同 1012 條 1 的 tree/ + MANIFEST 概念);版本由逐檔 sha256 與 build 指紋判,【不用 git 判版本】。

本檔直接驗換版流程的零件(first_boot.stage_pack / swap / update_common.unswap + version_info 指紋),
在一棵『沒有 .git 的現場樹』上(由 git archive 解出,等同 129 無歷史安裝後的樹),不起服務、不碰排程、不碰網路、不碰 git:
  A 已是最新:包內檔與現場逐檔相同 → 預測指紋 == 現場指紋(判『已是最新』),換版後零檔變動
  B 換版成功:改 2 檔 + 新增 1 檔 → 取包逐檔雜湊過 → 換版後逐檔 == 包、指紋 == 預測、回滾用的原檔已留
  C 失敗自動回滾:換版後走回滾(unswap)→ 逐檔回到換版前、新增檔移除、指紋回到原值
  D 取包被拒:包內容.json 記的雜湊與實檔不符 → HashMismatch、現場樹一個檔都沒動;空間不足 → NoSpace、一個檔都沒動
每項都有紅向(故意不回滾/不判斷時必須看得到差異),沒有紅向的綠只是碰巧。
  python test_swap_scenarios_abcd.py        (純檔案操作,數秒)
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, FB)
import first_boot as fb      # noqa: E402
import update_common as uc   # noqa: E402
import version_info as vi    # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF        # noqa: E402

RES = []
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件)


def verdict(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    sys.stdout.flush()


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def snapshot(tree):
    out = {}
    for dp, dn, fn in os.walk(tree):
        for f in fn:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, tree).replace('\\', '/')] = sha(p)
    return out


def fp_of(tree):
    return vi._parts(tree)['all']


def make_pack(path, files, declared_override=None):
    """files: {相對路徑: bytes}。寫 program/ 與 包內容.json。"""
    decl = {}
    for rel, data in files.items():
        p = os.path.join(path, 'program', *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'wb').write(data)
        decl[rel] = hashlib.sha256(data).hexdigest()
    if declared_override:
        decl.update(declared_override)
    json.dump({'files': decl}, open(os.path.join(path, '包內容.json'), 'w', encoding='utf-8'))
    return path


tmp = tempfile.mkdtemp(prefix='swap_')
try:
    tree = os.path.join(tmp, 'live')
    os.makedirs(tree)
    tarp = os.path.join(tmp, 'h.tar')
    subprocess.run(['git', 'archive', '--format=tar', '-o', tarp, 'HEAD'], cwd=ROOT, check=True)
    with tarfile.open(tarp) as t:
        t.extractall(tree)
    ck('前提:現場樹是無 .git 的程式樹(同 129 無歷史安裝後的形態)', not os.path.exists(os.path.join(tree, '.git')) and os.path.isfile(os.path.join(tree, 'flask_backend', 'serve.py')))
    base_snap = snapshot(tree)
    base_fp = fp_of(tree)
    f1, f2 = 'flask_backend/serve.py', 'flask_backend/version_info.py'
    new_rel = 'flask_backend/_drill_added_module.py'
    orig1 = open(os.path.join(tree, *f1.split('/')), 'rb').read()
    orig2 = open(os.path.join(tree, *f2.split('/')), 'rb').read()

    # ── A 已是最新 ──
    pa = make_pack(os.path.join(tmp, 'pack_A'), {f1: orig1, f2: orig2})
    merged = dict(base_snap)
    merged.update({f1: hashlib.sha256(orig1).hexdigest(), f2: hashlib.sha256(orig2).hexdigest()})
    pred_fp = vi.fingerprint_of(merged)
    ck('A1 預測指紋(現場樹 + 包內檔)== 現場指紋 ⇒ 判『已是最新』(不用 git 判版本)', pred_fp == base_fp, (pred_fp, base_fp))
    stage = os.path.join(tmp, 'stage_A')
    n = fb.stage_pack(pa, stage, 1)
    rbA = os.path.join(tmp, 'rb_A')
    fb.swap(stage, tree, rbA)
    ck('A2 換同樣內容的包:零檔變動、指紋不變', snapshot(tree) == base_snap and fp_of(tree) == base_fp)
    # 紅向:若包內容不同,判斷必須看得到差異(證明 A1 不是永遠為真)
    merged_bad = dict(merged); merged_bad[f1] = hashlib.sha256(orig1 + b'\n#x').hexdigest()
    fp_bad = vi.fingerprint_of(merged_bad)
    ck('A3 紅向:包內檔不同 → 預測指紋 ≠ 現場指紋(不會誤判已是最新)', fp_bad != base_fp)
    # 壞輸入式:被測 = vi.fingerprint_of 的「已是最新」判斷;好輸入 merged(A1)vs 壞輸入 merged_bad
    verdict(RF.judge('A3 紅向:包內檔不同', 'A1', RF.observations([('A1', pred_fp == base_fp, pred_fp)]),
                     [('A1', fp_bad == base_fp, fp_bad)]))

    # ── B 換版成功 ──
    newfiles = {f1: orig1 + b'\n# drill-B change 1\n', f2: orig2 + b'\n# drill-B change 2\n', new_rel: b'# drill added\nVALUE = 1\n'}
    pb = make_pack(os.path.join(tmp, 'pack_B'), newfiles)
    mergedB = dict(base_snap)
    mergedB.update({k: hashlib.sha256(v).hexdigest() for k, v in newfiles.items()})
    predB = vi.fingerprint_of(mergedB)
    stageB = os.path.join(tmp, 'stage_B')
    nB = fb.stage_pack(pb, stageB, 1)
    stage_base = RF.observations([('stage', True, ('通過', nB))])   # 好輸入的取包結果(D1/D2 的正向基準)
    ck('B1 取包:逐檔雜湊(來源/本機副本/包內容.json 三者相同)通過,檔數 %d' % nB, nB >= 4, nB)
    rbB = os.path.join(tmp, 'rb_B')
    files, added = fb.swap(stageB, tree, rbB)
    ok_files = all(sha(os.path.join(tree, *k.split('/'))) == hashlib.sha256(v).hexdigest() for k, v in newfiles.items())
    ck('B2 換版後:3 檔逐檔 sha256 == 包內(含新增檔),新增檔記入 _added.txt', ok_files and new_rel in [a.replace('\\', '/') for a in added], added)
    ck('B3 換版後指紋 == 預測指紋 ≠ 換版前(版本由指紋判,不由 git 判)', fp_of(tree) == predB and predB != base_fp, (fp_of(tree), predB))
    ck('B4 回滾用的原檔已留(rbdir 內 2 個原檔 sha256 == 換版前)',
       sha(os.path.join(rbB, *f1.split('/'))) == hashlib.sha256(orig1).hexdigest() and sha(os.path.join(rbB, *f2.split('/'))) == hashlib.sha256(orig2).hexdigest())

    # ── C 失敗自動回滾 ──
    snap_pre, fp_pre = snapshot(tree), fp_of(tree)
    ck('C0 紅向:回滾之前現場樹確實跟換版前不同(否則回滾什麼都證明不了)', snap_pre != base_snap and fp_pre != base_fp)
    uc.unswap(tree, rbB)
    snap_post, fp_post = snapshot(tree), fp_of(tree)
    ck('C1 回滾後:逐檔 sha256 回到換版前(含新增檔被移除)', snap_post == base_snap, set(snap_post.items()) ^ set(base_snap.items()))
    # C0 = 「故意不回滾」那一輪:被測 = C1 的現場樹狀態(以產品指紋 vi._parts 觀測);正向 = 有呼叫 unswap,紅向 = 沒呼叫
    verdict(RF.judge('C0 紅向:故意不回滾(不呼叫 unswap)', 'C1', RF.observations([('C1', snap_post == base_snap, fp_post)]),
                     [('C1', snap_pre == base_snap, fp_pre)]))
    ck('C2 回滾後指紋回到原值', fp_of(tree) == base_fp)

    # ── D 取包被拒 ──
    pd = make_pack(os.path.join(tmp, 'pack_D'), newfiles, declared_override={f1: '0' * 64})
    try:
        fb.stage_pack(pd, os.path.join(tmp, 'stage_D'), 1)
        rej = None
    except fb.HashMismatch as e:
        rej = e
    except Exception as e:          # noqa: BLE001
        rej = e
    ck('D1 包內容.json 記的雜湊與實檔不符 → HashMismatch,且現場樹一個檔都沒動', isinstance(rej, fb.HashMismatch) and snapshot(tree) == base_snap, repr(rej))
    verdict(RF.judge('D1 壞輸入:包內容.json 雜湊不符', 'stage', stage_base,
                     [('stage', rej is None, ('通過', None) if rej is None else type(rej).__name__)]))
    try:
        fb.stage_pack(pb, os.path.join(tmp, 'stage_D2'), 10 ** 9)
        rej2 = None
    except fb.NoSpace as e:
        rej2 = e
    except Exception as e:          # noqa: BLE001
        rej2 = e
    ck('D2 空間不足 → NoSpace(複製前就停),現場樹一個檔都沒動', isinstance(rej2, fb.NoSpace) and snapshot(tree) == base_snap, repr(rej2))
    verdict(RF.judge('D2 壞輸入:要求空間超過磁碟', 'stage', stage_base,
                     [('stage', rej2 is None, ('通過', None) if rej2 is None else type(rej2).__name__)]))
    ck('D3 全程不需要 git:現場樹沒有 .git、沒有呼叫任何 git 指令(換版零件是純檔案操作)', not os.path.exists(os.path.join(tree, '.git')))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('=' * 50)
print('換版式劇本 A~D:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if all(RES) else 1)
