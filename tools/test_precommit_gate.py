# -*- coding: utf-8 -*-
"""pre-commit 自動擋(工單 20261012_上線前修正與129安裝 第一項):commit 前自動跑 leak gate 本次層,非 0 → 拒絕 commit,不靠人記得。
  1 這個 worktree 的 core.hooksPath 指到 githooks,且 pre-commit 在、可執行
  2 控制組:index 乾淨時鉤子 exit 0
  3 紅向:故意 staged 一個料號形狀字串 → 真的 `git commit` 必須被拒(exit≠0)、HEAD 不動、輸出寫明「拒絕 commit」
  4 紅向:詞庫讀不到(fail-closed)→ 鉤子 exit 1
  5 鉤子本體不含任何 pipe(判定不得經 pipe)
  6 收尾:探針已清除,index 回到乾淨
前提:index 必須是乾淨的(否則拒跑,不替人 reset)。全程不用 pipe 判 exit code。
  python tools\\test_precommit_gate.py"""
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
HOOK = os.path.join(ROOT, 'githooks', 'pre-commit')
PROBE = '_precommit_probe.txt'
RES = []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redframe as RF  # noqa: E402
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件)


def verdict(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    sys.stdout.flush()


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def git(*a, env=None):
    return subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=env)


def hook(env_extra=None):
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.run(['sh', HOOK], cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=env)


if git('diff', '--cached', '--quiet').returncode != 0:
    print('index 不乾淨(有 staged 的檔)→ 拒跑;請先 commit 或自行 unstage')
    sys.exit(2)
hp = git('config', 'core.hooksPath')
ck('1 core.hooksPath 指到 githooks', hp.returncode == 0 and hp.stdout.strip() == 'githooks', (hp.returncode, hp.stdout, hp.stderr))
ck('1b githooks/pre-commit 存在且可執行', os.path.isfile(HOOK) and os.access(HOOK, os.X_OK), HOOK)
r = hook()
ck('2 控制組:index 乾淨 → 鉤子 exit 0', r.returncode == 0, (r.returncode, r.stdout[-200:]))
head0 = git('rev-parse', 'HEAD').stdout.strip()
fp = os.path.join(ROOT, PROBE)
try:
    with open(fp, 'w', encoding='utf-8') as f:
        f.write('probe ' + 'AB' + '1234' + '\n')
    git('add', '-f', '--', PROBE)
    rh = hook()
    ck('3a 紅向:staged 料號形狀字串 → 鉤子 exit 1', rh.returncode == 1, (rh.returncode, rh.stdout[-200:]))
    # 壞輸入式:被測 = 鉤子的 exit code;好輸入 = 控制組 2(index 乾淨)、壞輸入 = staged 探針
    hook_base = RF.observations([('hook', r.returncode == 0, r.returncode)])
    verdict(RF.judge('3a 紅向:staged 料號形狀字串', 'hook', hook_base, [('hook', rh.returncode == 0, rh.returncode)]))
    # ★安全閥(紅向框架改造時加,不放寬任何斷言):鉤子路徑沒接上、或鉤子本身沒擋時,真的 git commit 會「真的 commit 進去」
    #   → 不跑 commit,3b/3c/3d 照樣判不過(不是放行)。
    COMMIT_RAN = hp.stdout.strip() == 'githooks' and rh.returncode == 1
    if COMMIT_RAN:
        rc = git('commit', '-m', 'probe(應被拒)')
    else:
        rc = subprocess.CompletedProcess(['git', 'commit'], 0, '未跑:core.hooksPath=%r、鉤子 exit=%s,真 commit 會真的進去 → 不跑' % (hp.stdout.strip(), rh.returncode), '')
    head1 = git('rev-parse', 'HEAD').stdout.strip()
    ck('3b 紅向:真的 git commit 被拒(exit≠0)', rc.returncode != 0, (rc.returncode, rc.stdout[-200:], rc.stderr[-200:]))
    ck('3c HEAD 沒動(沒有 commit 發生)', head0 == head1, (head0, head1))
    ck('3d 輸出寫明「拒絕 commit」與命中檔', '拒絕 commit' in (rc.stdout + rc.stderr) and PROBE in (rc.stdout + rc.stderr), (rc.stdout + rc.stderr)[-300:])
    rv = hook({'ATLAS_LEAK_VOCAB': os.path.join(ROOT, 'no_such_vocab_file.txt')})
    ck('4 紅向:詞庫讀不到(fail-closed)→ 鉤子 exit 1', rv.returncode == 1, (rv.returncode, rv.stdout[-200:]))
    if COMMIT_RAN:
        # 真 commit 的正向(index 有東西、鉤子放行 → commit 成功)不可能在不真的 commit 的前提下取得 → 基準取不到
        verdict(RF.judge('3b~3d 紅向:真的 git commit 被拒', 'commit', {}, [('commit', rc.returncode == 0, rc.returncode)]))
    else:
        verdict(RF.Verdict('3b~3d 紅向:真的 git commit 被拒', 'commit', RF.INVALID, rc.stdout))
    # 破壞 = 詞庫讀不到;唯一差別要只有詞庫 → 正向基準 = 同一個 index(探針仍 staged)、詞庫正常的那一輪(3a)
    verdict(RF.judge('4 紅向:詞庫讀不到(fail-closed)', 'hook4', RF.observations([('hook4', rh.returncode == 0, rh.returncode)]),
                     [('hook4', rv.returncode == 0, rv.returncode)]))
finally:
    git('rm', '--cached', '-q', '-f', '--', PROBE)
    if os.path.exists(fp):
        os.remove(fp)
body = [l for l in open(HOOK, encoding='utf-8').read().splitlines() if l.strip() and not l.strip().startswith('#')]
ck('5 鉤子本體沒有 pipe(判定不經 pipe)', not any(re.search(r'(?<!\|)\|(?!\|)', l) for l in body), [l for l in body if '|' in l])
ck('6 收尾:探針已清除、index 回到乾淨', git('diff', '--cached', '--quiet').returncode == 0 and not os.path.exists(fp))
print('=' * 50)
print('pre-commit 自動擋:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if all(RES) else 1)
