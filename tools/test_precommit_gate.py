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
    rc = git('commit', '-m', 'probe(應被拒)')
    head1 = git('rev-parse', 'HEAD').stdout.strip()
    ck('3b 紅向:真的 git commit 被拒(exit≠0)', rc.returncode != 0, (rc.returncode, rc.stdout[-200:], rc.stderr[-200:]))
    ck('3c HEAD 沒動(沒有 commit 發生)', head0 == head1, (head0, head1))
    ck('3d 輸出寫明「拒絕 commit」與命中檔', '拒絕 commit' in (rc.stdout + rc.stderr) and PROBE in (rc.stdout + rc.stderr), (rc.stdout + rc.stderr)[-300:])
    rv = hook({'ATLAS_LEAK_VOCAB': os.path.join(ROOT, 'no_such_vocab_file.txt')})
    ck('4 紅向:詞庫讀不到(fail-closed)→ 鉤子 exit 1', rv.returncode == 1, (rv.returncode, rv.stdout[-200:]))
finally:
    git('rm', '--cached', '-q', '-f', '--', PROBE)
    if os.path.exists(fp):
        os.remove(fp)
body = [l for l in open(HOOK, encoding='utf-8').read().splitlines() if l.strip() and not l.strip().startswith('#')]
ck('5 鉤子本體沒有 pipe(判定不經 pipe)', not any(re.search(r'(?<!\|)\|(?!\|)', l) for l in body), [l for l in body if '|' in l])
ck('6 收尾:探針已清除、index 回到乾淨', git('diff', '--cached', '--quiet').returncode == 0 and not os.path.exists(fp))
print('=' * 50)
print('pre-commit 自動擋:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
