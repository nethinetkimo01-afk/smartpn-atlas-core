#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
data_leak_gate 改造自測（真跑真斷言，不搜字串）。

在一個**臨時 git repo**（非本工作區）裡真的 commit、真的呼叫 data_leak_gate.py，
以 exit code 斷言。合成詞庫用假客戶名，全程不碰真庫、不碰本工作區歷史。

★合約更新（C-1383 / 85a72b4，LEAK_HISTORY_NOTICE.md:10）：閘門分三層 —— 歷史層（已存在的 commit）
  照報不照擋、本次層（staged）一律擋、推送層無條件擋。舊版 A/C 在 commit 之後才跑閘門，壞輸入落在
  歷史層 → exit 0 與乾淨相同 → 紅向框架判無效。2026-10-17 紅向修理隊 D 改為「git add 後不 commit」，
  讓壞輸入進到會擋的本次層；判準與期望 exit code 一字未改。

情境：
  A. 詞庫含合成假客戶名 + 測試檔塞入該字串 + git add（staged）→ 閘門紅（本次層 T-L2 命中）
  B. 乾淨檔 git add（staged）→ 閘門綠
  C. 假 .db 檔 git add（staged）→ 閘門紅（本次層 T-L4）
  D. 未設 ATLAS_LEAK_VOCAB → 閘門 exit 2（fail-closed）
  E. 詞庫檔放在工作區內 → 閘門 exit 2（拒用洩漏源）

跑法： python test_leak_gate_selftest.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
VERDICTS = []
OBS = {}    # 情境 → 閘門實際輸出(exit code, 是否點名 L4)
GATE_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data_leak_gate.py')
FAKE_BRAND = 'ZZFAKEBRANDX'   # 合成假客戶名（絕不可能是真資料）
results = []


def rec(msg, ok):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def run(cwd, *args, env=None):
    # 閘門用 ROOT=__file__ 的目錄當 git cwd，所以要把它「複製進 sandbox」才驗得到 sandbox，
    # 而不是驗到本工作區自己。gate 是 stdlib-only 單檔，複製即可獨立執行。
    gate = os.path.join(cwd, 'data_leak_gate.py')
    if not os.path.isfile(gate):
        shutil.copy2(GATE_SRC, gate)
    return subprocess.run([sys.executable, gate, *args], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          env=env)


def git(cwd, *args, env=None):
    subprocess.run(['git', *args], cwd=cwd, check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, 'sandbox_repo')
        os.makedirs(repo)
        genv = dict(os.environ,
                    GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t',
                    GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
        git(repo, 'init', '-q', env=genv)
        git(repo, 'checkout', '-q', '-b', 'main', env=genv)
        # 建一個假的 "origin/main"（空 baseline）讓 new_objects 的 --not --remotes 有基準
        with open(os.path.join(repo, 'README'), 'w') as f:
            f.write('baseline\n')
        git(repo, 'add', 'README', env=genv)
        git(repo, 'commit', '-qm', 'baseline', env=genv)
        # 造一個 remote 指向自己現況，讓「已 push」= baseline
        bare = os.path.join(tmp, 'origin.git')
        git(repo, 'clone', '-q', '--bare', repo, bare, env=genv)
        git(repo, 'remote', 'add', 'origin', bare, env=genv)
        git(repo, 'fetch', '-q', 'origin', env=genv)

        # 詞庫檔放 repo 外（tmp 根，非 sandbox_repo 內）
        vocab = os.path.join(tmp, 'leak_vocab.txt')
        with open(vocab, 'w', encoding='utf-8') as f:
            f.write(FAKE_BRAND + '\n')
        env_ok = dict(genv, ATLAS_LEAK_VOCAB=vocab)

        # ── D. 未設 ATLAS_LEAK_VOCAB → exit 2 ──
        env_noenv = dict(genv)
        env_noenv.pop('ATLAS_LEAK_VOCAB', None)
        r = run(repo, env=env_noenv)
        OBS['D'] = r.returncode
        rec(f'D 未設 ATLAS_LEAK_VOCAB → fail-closed exit 2（實得 {r.returncode}）', r.returncode == 2)

        # ── E. 詞庫落在工作區內 → exit 2 ──
        vocab_in = os.path.join(repo, 'leak_vocab.txt')
        with open(vocab_in, 'w', encoding='utf-8') as f:
            f.write(FAKE_BRAND + '\n')
        r = run(repo, env=dict(genv, ATLAS_LEAK_VOCAB=vocab_in))
        OBS['E'] = r.returncode
        rec(f'E 詞庫檔在工作區內 → 拒用 exit 2（實得 {r.returncode}）', r.returncode == 2)
        os.remove(vocab_in)

        # ── A. 測試檔含假客戶名 → 紅（exit 1）──
        leaky = os.path.join(repo, 'leak_me.txt')
        with open(leaky, 'w', encoding='utf-8') as f:
            f.write(f'this file mentions {FAKE_BRAND} on purpose\n')
        git(repo, 'add', 'leak_me.txt', env=genv)
        r = run(repo, env=env_ok)
        outa = r.stdout.decode('utf-8', 'replace')
        OBS['A'] = r.returncode
        rec(f'A 塞入合成客戶名 + staged → 閘門紅 exit 1（實得 {r.returncode}）', r.returncode == 1)
        rec('A 紅因命中本次層 T-L2（客戶名詞庫）',
            any('❌' in ln and 'T-L2' in ln for ln in outa.splitlines()) and 'leak_me.txt' in outa)

        # ── B. 綠路徑（exit 0）：回到乾淨 baseline 再 commit 乾淨檔。
        # 不能只是「在 A 上面覆蓋」——A 那顆 leaky blob 仍在歷史裡、仍是 remote 沒有的新物件，
        # 閘門本就會抓（HEAD 乾淨、中間 commit 髒也要紅）。所以先 reset 掉 A，讓它不可達。
        git(repo, 'reset', '-q', '--hard', 'origin/main', env=genv)
        with open(os.path.join(repo, 'clean.txt'), 'w', encoding='utf-8') as f:
            f.write('this file is clean\n')
        git(repo, 'add', 'clean.txt', env=genv)
        r = run(repo, env=env_ok)
        OBS['B'] = r.returncode
        rec(f'B 乾淨檔 staged（無合成客戶名）→ 閘門綠 exit 0（實得 {r.returncode}）', r.returncode == 0)
        git(repo, 'commit', '-qm', 'clean commit', env=genv)

        # ── C. 假 .db 檔 → 紅（L4，exit 1）──
        # 用 -f 硬加，繞過任何 .gitignore（模擬有人硬把 db 加進來）
        dbf = os.path.join(repo, 'sneaky.db')
        with open(dbf, 'wb') as f:
            f.write(b'SQLite format 3\x00fake')
        git(repo, 'add', '-f', 'sneaky.db', env=genv)
        r = run(repo, env=env_ok)
        out = r.stdout.decode('utf-8', 'replace')
        OBS['C'] = r.returncode
        rec(f'C 假 .db 檔 staged → 閘門紅 exit 1（實得 {r.returncode}）', r.returncode == 1)
        rec('C 紅因命中本次層 T-L4（.db 檔）',
            any('❌' in ln and 'T-L4' in ln for ln in out.splitlines()) and 'sneaky.db' in out)

    # ── 紅向框架(壞輸入式):被測 = 「閘門放行(exit 0)」;正向基準 = B 乾淨 commit 那一輪的閘門 exit code ──
    if 'B' in OBS:
        base = RF.observations([('gate_pass', OBS['B'] == 0, OBS['B'])])
        for k, nm in (('D', 'D 未設詞庫'), ('E', 'E 詞庫在工作區內'), ('A', 'A 塞入合成客戶名'), ('C', 'C 假 .db 檔')):
            red = [('gate_pass', OBS[k] == 0, OBS[k])] if k in OBS else []
            v = RF.judge('紅向 ' + nm, 'gate_pass', base, red)
            VERDICTS.append(v); print('  ' + v.line(), flush=True)
            rec(f'{nm} 紅向框架判有效（{v.state}）', v.counted)
    npass = sum(results)
    print(f"\n  合計 {npass} PASS / {len(results) - npass} FAIL / {len(results)} 項")
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
