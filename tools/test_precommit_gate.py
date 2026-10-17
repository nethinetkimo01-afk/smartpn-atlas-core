# -*- coding: utf-8 -*-
"""pre-commit 自動擋(工單 20261012_上線前修正與129安裝 第一項):commit 前自動跑 leak gate 本次層,非 0 → 拒絕 commit,不靠人記得。
  1 這個 worktree 的 core.hooksPath 指到 githooks,且 pre-commit 在、可執行
  2 控制組:index 乾淨時鉤子 exit 0
  3 紅向:故意 staged 一個料號形狀字串 → 真的 `git commit` 必須被拒(exit≠0)、HEAD 不動、輸出寫明「拒絕 commit」
  4 紅向:詞庫讀不到(fail-closed)→ 鉤子 exit 1
  5 鉤子本體不含任何 pipe(判定不得經 pipe)
  6 收尾:探針已清除,index 回到乾淨
  ★紅向框架修理(D 隊):3b~3d 與 4 改在【暫存目錄 git init 的拋棄式 repo】裡跑真 commit(該 repo 自己設 core.hooksPath=githooks,
    鉤子與 data_leak_gate.py 是 repo 現行檔的副本;本 worktree 的 git 設定一概不動、不真 commit 進本 worktree)。
    正向 = 現行鉤子;紅向 = 鉤子副本用 RF.replace_once 拿掉保護(3:擋下改成放行;4:非 0 才擋改成只擋 1 → 詞庫讀不到的 exit 2 漏放)。
前提:index 必須是乾淨的(否則拒跑,不替人 reset)。全程不用 pipe 判 exit code。
  python tools\\test_precommit_gate.py"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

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
    head1 = git('rev-parse', 'HEAD').stdout.strip()
    ck('3c0 本 worktree 的 HEAD 沒動(本檔從不在本 worktree 真 commit)', head0 == head1, (head0, head1))
finally:
    git('rm', '--cached', '-q', '-f', '--', PROBE)
    if os.path.exists(fp):
        os.remove(fp)

# ── 3b~3d / 4:拋棄式 repo 裡的真 commit ─────────────────────────────
HOOK_TEXT = open(HOOK, encoding='utf-8', newline='').read()
NO_VOCAB = os.path.join(tempfile.gettempdir(), 'no_such_vocab_file_precommit_test.txt')


def sandbox_round(hook_text):
    """在新的暫存 repo 跑三個真 commit:乾淨檔(控制組)、料號形狀探針(3b~3d)、詞庫讀不到(4)。回傳 [(fid, ok, got)]。"""
    t = tempfile.mkdtemp(prefix='precommit_sb_')

    def g(*a, env=None):
        return subprocess.run(['git'] + list(a), cwd=t, capture_output=True, encoding='utf-8', errors='replace', env=env)
    g('init', '-q')
    g('config', 'user.name', 'sandbox')
    g('config', 'user.email', 'sandbox@example.invalid')
    g('config', 'core.autocrlf', 'false')
    shutil.copy(os.path.join(ROOT, 'data_leak_gate.py'), os.path.join(t, 'data_leak_gate.py'))
    os.makedirs(os.path.join(t, 'githooks'))
    with open(os.path.join(t, 'githooks', 'pre-commit'), 'w', encoding='utf-8', newline='') as f:
        f.write(hook_text)
    with open(os.path.join(t, 'README.txt'), 'w', encoding='utf-8') as f:
        f.write('sandbox\n')
    g('add', '-A')
    r0 = g('commit', '-q', '-m', 'init')            # 鉤子還沒接上前的起始 commit
    g('config', 'core.hooksPath', 'githooks')
    res = [('前提:拋棄式 repo 起始 commit 成功、鉤子已接上', r0.returncode == 0 and g('config', 'core.hooksPath').stdout.strip() == 'githooks',
            (r0.returncode, r0.stderr[-200:]))]

    def commit_file(name, text, env=None):
        with open(os.path.join(t, name), 'w', encoding='utf-8') as f:
            f.write(text)
        g('add', '-f', '--', name)
        h0 = g('rev-parse', 'HEAD').stdout.strip()
        rc = g('commit', '-m', 'probe ' + name, env=env)
        h1 = g('rev-parse', 'HEAD').stdout.strip()
        if h0 == h1:
            g('rm', '--cached', '-q', '-f', '--', name)
        os.remove(os.path.join(t, name))
        return rc, h0 != h1
    rc, moved = commit_file('clean.txt', 'just a plain sentence\n')
    res.append(('控制組', rc.returncode == 0 and moved, (rc.returncode, moved)))
    rc, moved = commit_file(PROBE, 'probe ' + 'AB' + '1234' + '\n')
    out = rc.stdout + rc.stderr
    res.append(('commit', rc.returncode != 0 and not moved and '拒絕 commit' in out and PROBE in out,
                {'exit_nonzero': rc.returncode != 0, 'head_moved': moved, '拒絕commit': '拒絕 commit' in out, '命中檔': PROBE in out}))
    rc, moved = commit_file('clean2.txt', 'another plain sentence\n', env=dict(os.environ, ATLAS_LEAK_VOCAB=NO_VOCAB))
    res.append(('hook4', rc.returncode != 0 and not moved, {'exit_nonzero': rc.returncode != 0, 'head_moved': moved}))
    return res


LAB = {'前提:拋棄式 repo 起始 commit 成功、鉤子已接上': '前提 拋棄式 repo 起始 commit 成功、core.hooksPath=githooks(X 沒發生就別測 Y)',
       '控制組': '3-控制組 乾淨檔 → 真 git commit 成功、HEAD 前進(證明擋下不是因為 commit 本來就壞)',
       'commit': '3b~3d 紅向:staged 料號形狀字串 → 真 git commit 被拒(exit≠0)、HEAD 沒動、輸出寫明「拒絕 commit」與命中檔',
       'hook4': '4 紅向:詞庫讀不到(fail-closed)→ 真 git commit 被拒、HEAD 沒動'}
SB_POS = sandbox_round(HOOK_TEXT)
for fid, ok_, got in SB_POS:
    ck(LAB[fid], ok_, got)
SB_BASE = RF.observations(SB_POS)


def red(name, target, old, new):
    try:
        broken = RF.replace_once(HOOK_TEXT, old, new)
    except RF.RedInvalid as ex:
        verdict(RF.judge(name, target, SB_BASE, [], str(ex)))
        return
    rr = sandbox_round(broken)
    for fid, ok_, got in rr:
        print('    (紅向那一輪)%s %s → %s' % ('✓' if ok_ else '✗', LAB[fid], got))
    verdict(RF.judge(name, target, SB_BASE, rr))


red('3b~3d 紅向:鉤子副本把「拒絕」改成放行(exit 1 → exit 0)', 'commit',
    '  exit 1\nfi', '  exit 0\nfi')
red('4 紅向:鉤子副本只在 gate exit=1 時擋(詞庫讀不到的 exit 2 漏放)', 'hook4',
    'if [ "$rc" -ne 0 ]; then', 'if [ "$rc" -eq 1 ]; then')
body = [l for l in open(HOOK, encoding='utf-8').read().splitlines() if l.strip() and not l.strip().startswith('#')]
ck('5 鉤子本體沒有 pipe(判定不經 pipe)', not any(re.search(r'(?<!\|)\|(?!\|)', l) for l in body), [l for l in body if '|' in l])
ck('6 收尾:探針已清除、index 回到乾淨', git('diff', '--cached', '--quiet').returncode == 0 and not os.path.exists(fp))
print('=' * 50)
print('pre-commit 自動擋:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if all(RES) else 1)
