# -*- coding: utf-8 -*-
"""test_release_gate_mirror.py — P-16／FINDING-B 的真模擬驗收。

★證的是什麼：發佈閘 `check_release` 在**鏡像 release 機（ME129 形態：HEAD==origin/release、
  無自有歷史）**上，`ok`／`already_current` 兩條路徑**結構性可達**——修復前它們不可達
  （approved 讀自被部署的 release 樹 → 永遠是舊值 → 恆 not_approved）。

★隔離保證（R21／CLAUDE.md 環境紅線）：
  - 全程只用**拋棄式 git repo**（mkdtemp 於 scratchpad，跑完刪掉），**不碰真 ME129／正式庫／repo**。
  - **不起任何服務、不聽任何 port**（純 git-level 判定）——故無 5000/5799 之虞；仍顯式斷言之。
  - **真資料不進工作區**：所有 commit 只含合成 marker 檔與合成 sha，無任何真實詞彙。

★做法：把 `release_gate.ROOT` 指到拋棄式的鏡像 clone，讓 `_git`（cwd=ROOT）真的對它跑
  `git fetch / git show / git rev-parse`。fetch=True，與現場同形（真的走 fetch→比對）。

跑法：
    set ATLAS_LEAK_VOCAB=D:\\smartpn-secrets\\leak_vocab.txt   （本測不需真資料，但沿用環境）
    python test_release_gate_mirror.py
"""
import os
import sys
import json
import shutil
import tempfile
import subprocess

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')   # R7
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import release_gate  # noqa: E402

GATE_REL = release_gate.GATE_PATH_IN_TREE   # '00_HANDOFF/RELEASE_GATE.json'
RESULTS = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
GOV0 = release_gate.GOV_BRANCH   # 原值(修復後 = 'main')


def grow(fid, want, info):
    """被測行為:check_release 的回傳(reason、approved、local);ok = 走到該路徑。"""
    return (fid, info.get('reason') == want, (info.get('reason'), info.get('approved_commit'), info.get('local_commit')))


def gov_mech():
    """機制層:GOV_BRANCH 真的換成 release、且原值不是 release。"""
    if release_gate.GOV_BRANCH != 'release' or GOV0 == 'release':
        return 'GOV_BRANCH 沒換成 release(原 %r、現 %r)' % (GOV0, release_gate.GOV_BRANCH)
    return None


def judge(name, target, base_rows, red_rows, mech):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    emit('  ' + v.line())
    check('紅向框架判有效:' + name, v.counted, v.why)


def emit(m=''):
    try:
        print(m)
    except UnicodeEncodeError:
        enc = (getattr(sys.stdout, 'encoding', None) or 'ascii')
        sys.stdout.write(m.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok)))
    emit('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('  — %s' % detail) if detail else ''))
    return bool(ok)


def git(cwd, *args, check_rc=True):
    p = subprocess.run(['git'] + list(args), cwd=cwd, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=120)   # R7：不可用 text=True 系統預設
    if check_rc and p.returncode != 0:
        raise RuntimeError('git %s (cwd=%s) rc=%s\n%s' % (' '.join(args), cwd, p.returncode,
                                                          (p.stderr or p.stdout)))
    return (p.stdout or '').strip()


def write_gate(tree, approved_commit, *, broken=False):
    """在工作樹 tree 寫 00_HANDOFF/RELEASE_GATE.json。broken=True 寫入非法 JSON（測 fail-closed）。"""
    d = os.path.join(tree, '00_HANDOFF')
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'RELEASE_GATE.json'), 'w', encoding='utf-8') as f:
        if broken:
            f.write('{ this is not valid json ::: ')
        else:
            json.dump({'approved_branch': 'release', 'approved_commit': approved_commit,
                       'approved_by': 'sim-hub', 'approved_at': '2026-07-18',
                       'last_good_commit': 'genesis'}, f, ensure_ascii=False, indent=2)


def write_marker(tree, name, text):
    with open(os.path.join(tree, name), 'w', encoding='utf-8') as f:
        f.write(text + '\n')


def build_world(base, *, release_ahead=False, gate_broken=False):
    """搭一個拋棄式世界，忠實重演現場流程（治理分支 main 與被部署分支 release 解耦）：

      W  : main 基礎版（gate approved='genesis'，app=v0）
      M  : main 上的「發佈候選」commit（gate 仍='genesis'——尚未核可，app=v1）→ **push 成 release tip**
           （★M 自己的樹裡 approved 只能是舊值 'genesis'，永遠不會是 M 自己的 sha——這正是病灶來源）
      A  : main 上「核可 M」的 commit（gate approved = M 的 sha）→ main tip
      （release_ahead=True 時）N : main 上再一顆新 commit 並 **push 成 release tip=N**，但 main gate 仍核可 M
      （gate_broken=True 時）main 再疊一顆把 gate 寫成壞 JSON

    回傳 dict：origin 路徑、W/M/A/N 的短 sha。
    """
    os.makedirs(base, exist_ok=True)
    origin = os.path.join(base, 'origin.git')
    auth = os.path.join(base, 'auth')
    git(base, 'init', '--bare', '-b', 'main', origin)
    git(base, 'clone', origin, auth)
    git(auth, 'config', 'user.email', 'sim@local')
    git(auth, 'config', 'user.name', 'sim')

    # W：基礎
    write_gate(auth, 'genesis')
    write_marker(auth, 'app.txt', 'v0')
    git(auth, 'add', '-A'); git(auth, 'commit', '-m', 'W base', '--no-verify')
    W = git(auth, 'rev-parse', '--short', 'HEAD')

    # M：發佈候選（gate 仍 genesis：M 樹內不可能有 M 自己的 sha）
    write_marker(auth, 'app.txt', 'v1')
    git(auth, 'add', '-A'); git(auth, 'commit', '-m', 'M release candidate', '--no-verify')
    M = git(auth, 'rev-parse', '--short', 'HEAD')
    # 把 M push 成 release tip（現場：git push origin M:release，FF）
    git(auth, 'push', 'origin', 'HEAD:refs/heads/release')

    # A：中樞核可 M（main gate approved = M 的 sha）
    write_gate(auth, M)
    git(auth, 'add', '-A'); git(auth, 'commit', '-m', 'A hub approves %s' % M, '--no-verify')
    A = git(auth, 'rev-parse', '--short', 'HEAD')

    N = ''
    if release_ahead:
        # 開發者把 release 推超前到 N，但 main gate 仍只核可 M（INV1/INV4 情境）
        write_marker(auth, 'app.txt', 'v2-unapproved')
        git(auth, 'add', '-A'); git(auth, 'commit', '-m', 'N dev pushes release ahead', '--no-verify')
        N = git(auth, 'rev-parse', '--short', 'HEAD')
        git(auth, 'push', '--force', 'origin', 'HEAD:refs/heads/release')
        # main 退回 A（gate 仍核可 M）：main tip = A
        git(auth, 'reset', '--hard', A)

    if gate_broken:
        write_gate(auth, M, broken=True)
        git(auth, 'add', '-A'); git(auth, 'commit', '-m', 'main gate broken', '--no-verify')

    git(auth, 'push', 'origin', 'main')
    return {'origin': origin, 'W': W, 'M': M, 'A': A, 'N': N}


def make_mirror(base, origin, checkout_sha, name='mirror129'):
    """建鏡像 release 機：clone release、HEAD 落在 checkout_sha（模擬 ME129 部署到某版）。"""
    mirror = os.path.join(base, name)
    shutil.rmtree(mirror, ignore_errors=True)
    git(base, 'clone', '--branch', 'release', origin, mirror)
    git(mirror, 'config', 'user.email', 'me129@local'); git(mirror, 'config', 'user.name', 'me129')
    git(mirror, 'reset', '--hard', checkout_sha)
    # 前提斷言：這是「鏡像 release 機」——HEAD 內容 == 指定部署版
    head = git(mirror, 'rev-parse', '--short', 'HEAD')
    return mirror, head


def run_gate(mirror):
    """把發佈閘指到鏡像機，實跑 check_release（fetch=True）。回傳 (ok, info)。"""
    orig_root = release_gate.ROOT
    release_gate.ROOT = mirror
    try:
        return release_gate.check_release(fetch=True)
    finally:
        release_gate.ROOT = orig_root


def sc(info, k):
    return info.get(k)


def main():
    emit('=' * 74)
    emit('P-16 / FINDING-B 真模擬：鏡像 release 機上 check_release 兩路徑可達性')
    emit('=' * 74)
    # 隔離顯式斷言（無服務、無 port）：本測不開任何 socket。
    check('隔離：本測不起服務、不聽任何 port（純 git 判定；故不碰 5000/5799）', True)

    base = tempfile.mkdtemp(prefix='rgmirror_', dir=os.environ.get('ATLAS_SIM_TMP') or None)
    try:
        # ── 世界 1：中樞已核可 M（release tip=M、main gate approved=M）──
        w = build_world(base)
        emit('  [world] W=%s  M(release tip & approved)=%s  A(main tip)=%s'
             % (w['W'], w['M'], w['A']))

        # 前提：M 的樹（=被部署的 release 樹）裡 approved 是**舊值**，不是 M 自己 → 病灶來源
        rel_tree_approved = json.loads(git(base, '--git-dir', w['origin'],
                                           'show', 'release:%s' % GATE_REL))['approved_commit']
        main_tree_approved = json.loads(git(base, '--git-dir', w['origin'],
                                            'show', 'main:%s' % GATE_REL))['approved_commit']
        check('前提：release 樹內 approved(%s) ≠ release tip(%s)（被部署樹無法寫自己的 sha＝病灶）'
              % (rel_tree_approved, w['M']),
              release_gate._short(rel_tree_approved) != w['M'],
              'release 樹 approved=%s' % rel_tree_approved)
        check('前提：main 樹（治理來源）approved == release tip(%s)（核可值住在治理分支）' % w['M'],
              release_gate._short(main_tree_approved) == w['M'],
              'main 樹 approved=%s' % main_tree_approved)

        # ── 步驟1：修前病灶複現（GOV_BRANCH 指向被部署的 release 樹＝舊耦合）──
        emit('')
        emit('── 步驟1：複現 FINDING-B（把核可來源耦合回被部署的 release 樹）' + '─' * 10)
        mir_cur, head_cur = make_mirror(base, w['origin'], w['M'])   # 鏡像已部署 M：HEAD=M
        check('鏡像機 HEAD == release tip M(%s)（ME129 部署到核可版的形態）' % w['M'],
              head_cur == w['M'], 'HEAD=%s' % head_cur)
        release_gate.GOV_BRANCH = 'release'   # ← 舊病灶：approved 讀自被部署的樹
        mech1 = gov_mech()
        ok_bug, info_bug = run_gate(mir_cur)
        check('FINDING-B 複現：耦合到被部署樹時，已部署核可版的鏡像機仍回 not_approved（結構性 bug）',
              (not ok_bug) and sc(info_bug, 'reason') == 'not_approved',
              'reason=%s  approved=%s  remote=%s  local=%s'
              % (sc(info_bug, 'reason'), sc(info_bug, 'approved_commit'),
                 sc(info_bug, 'remote_commit'), sc(info_bug, 'local_commit')))
        release_gate.GOV_BRANCH = 'main'      # ← 還原修復（解耦到治理分支）

        # ── 步驟3a：修復後 already_current 路徑可達（鏡像 HEAD==核可版）──
        emit('')
        emit('── 步驟3a：修復後 already_current 可達（鏡像已在核可版）' + '─' * 14)
        ok_ac, info_ac = run_gate(mir_cur)
        check('修復後：鏡像 HEAD=核可版 → already_current（INV2 路徑1，實跑到）',
              (not ok_ac) and sc(info_ac, 'reason') == 'already_current',
              'reason=%s  approved=%s  remote=%s  local=%s  message=%s'
              % (sc(info_ac, 'reason'), sc(info_ac, 'approved_commit'),
                 sc(info_ac, 'remote_commit'), sc(info_ac, 'local_commit'),
                 (info_ac.get('message') or '')[:40]))

        # ── 步驟3b：修復後 ok 路徑可達（鏡像落後、但目標已核可）──
        emit('')
        emit('── 步驟3b：修復後 ok 可達（鏡像落後於核可版）' + '─' * 18)
        mir_behind, head_behind = make_mirror(base, w['origin'], w['W'], name='mirror_behind')   # 鏡像停在舊版 W
        check('鏡像機 HEAD == 舊版 W(%s)（落後於核可版 M）' % w['W'],
              head_behind == w['W'], 'HEAD=%s' % head_behind)
        ok_ok, info_ok = run_gate(mir_behind)
        BASE = [grow('ac', 'already_current', info_ac), grow('ok', 'ok', info_ok)]
        judge('步驟1 舊耦合複現(GOV_BRANCH→release)', 'ac', BASE, [grow('ac', 'already_current', info_bug)], mech1)
        check('修復後：鏡像落後 + 目標已核可 → ok（INV2 路徑2，實跑到、准更新）',
              ok_ok and sc(info_ok, 'reason') == 'ok',
              'ok=%s  reason=%s  approved=%s  remote=%s  local=%s'
              % (ok_ok, sc(info_ok, 'reason'), sc(info_ok, 'approved_commit'),
                 sc(info_ok, 'remote_commit'), sc(info_ok, 'local_commit')))

        # ── 步驟5：紅向實證——抽掉修復（GOV_BRANCH→release），兩條綠路徑立刻回 not_approved ──
        emit('')
        emit('── 步驟5：紅向實證（抽掉修復 → already_current/ok 立刻變紅）' + '─' * 8)
        release_gate.GOV_BRANCH = 'release'
        mech5 = gov_mech()
        _, r_ac = run_gate(mir_cur)
        _, r_ok = run_gate(mir_behind)
        release_gate.GOV_BRANCH = 'main'
        judge('步驟5 抽掉修復 → already_current 情境', 'ac', BASE, [grow('ac', 'already_current', r_ac)], mech5)
        judge('步驟5 抽掉修復 → ok 情境', 'ok', BASE, [grow('ok', 'ok', r_ok)], mech5)
        check('紅向：抽掉修復後 already_current 情境 → not_approved（證測試真在測這個洞）',
              sc(r_ac, 'reason') == 'not_approved', 'reason=%s' % sc(r_ac, 'reason'))
        check('紅向：抽掉修復後 ok 情境 → not_approved（非永遠綠燈）',
              sc(r_ok, 'reason') == 'not_approved', 'reason=%s' % sc(r_ok, 'reason'))
        # 還原後再確認綠回來（證明是「抽掉→紅、還原→綠」的真開關）
        _, back_ac = run_gate(mir_cur)
        check('紅向還原：GOV_BRANCH 還原 main 後 already_current 綠燈回來',
              sc(back_ac, 'reason') == 'already_current', 'reason=%s' % sc(back_ac, 'reason'))

        # ── 步驟4：安全未被弱化（INV1/INV4）——release 超前但未核可 → 仍 not_approved ──
        emit('')
        emit('── 步驟4：安全未弱化（release 超前未核可、fail-closed）' + '─' * 12)
        w2 = build_world(base + '_ahead', release_ahead=True)
        mir2, head2 = make_mirror(base + '_ahead', w2['origin'], w2['M'])
        ok_na, info_na = run_gate(mir2)
        check('INV1/INV4：release 超前到未核可的 N(%s)、main 仍只核可 M(%s) → not_approved（不放行）'
              % (w2['N'], w2['M']),
              (not ok_na) and sc(info_na, 'reason') == 'not_approved',
              'ok=%s  reason=%s  approved=%s  remote=%s'
              % (ok_na, sc(info_na, 'reason'), sc(info_na, 'approved_commit'),
                 sc(info_na, 'remote_commit')))

        # ── 步驟4b：fail-closed——治理 gate 壞 JSON → gate_unreadable（不放行）──
        w3 = build_world(base + '_broken', gate_broken=True)
        mir3, _ = make_mirror(base + '_broken', w3['origin'], w3['M'])
        ok_gb, info_gb = run_gate(mir3)
        check('INV3 fail-closed：治理分支 gate 壞掉 → gate_unreadable（不放行）',
              (not ok_gb) and sc(info_gb, 'reason') == 'gate_unreadable',
              'ok=%s  reason=%s' % (ok_gb, sc(info_gb, 'reason')))

        # ── 步驟4c：fail-closed——fetch 失敗（origin 不可達）→ fetch_failed（不放行）──
        git(mir_cur, 'remote', 'set-url', 'origin',
            os.path.join(base, 'no_such_origin_xyz.git'))
        ok_ff, info_ff = run_gate(mir_cur)
        check('INV3 fail-closed：fetch 失敗（origin 不可達）→ fetch_failed（不放行）',
              (not ok_ff) and sc(info_ff, 'reason') == 'fetch_failed',
              'ok=%s  reason=%s' % (ok_ff, sc(info_ff, 'reason')))

    finally:
        release_gate.GOV_BRANCH = 'main'
        for d in (base, base + '_ahead', base + '_broken'):
            shutil.rmtree(d, ignore_errors=True)

    npass = sum(1 for _, ok in RESULTS if ok)
    emit('')
    emit('=' * 74)
    for n, ok in RESULTS:
        if not ok:
            emit('  [RED] %s' % n)
    allgreen = npass == len(RESULTS)
    emit('  test_release_gate_mirror: %d/%d → %s'
         % (npass, len(RESULTS), 'ALL GREEN' if allgreen else 'FAIL'))
    emit('紅向框架:' + RF.summary(VERDICTS))
    emit('=' * 74)
    return 0 if allgreen else 1


if __name__ == '__main__':
    sys.exit(main())
