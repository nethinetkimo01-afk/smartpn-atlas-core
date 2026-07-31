# -*- coding: utf-8 -*-
r"""I2：commit 前掃工作樹內容取 0-hit 實得（稽核要求的取樣時點）。

★**這支不是閘門，是閘門的呼叫器**。判定邏輯完全在 `handoff.leak_scan_worktree`（＋詞庫），
本批**一格未動**那支（可複核：`git diff origin/main..HEAD -- handoff.py data_leak_gate.py
hub_audit.py ie_ver_a0_verify.py hub_gate.py breaker_gate.py` → 空）。
本檔只做兩件事：把「要掃哪些檔」列對，以及**自己先紅一次**證明真的掃得到。

★自測（`--selftest`，預設就跑）：先造一個**必然含敏感詞**的暫存檔，
掃它必須回**非 0**；刪掉後全樹必須回 **0**。沒有這一步，「0 hit」跟「掃描器沒在掃」
在紙上長得一模一樣。

用法：set ATLAS_LEAK_VOCAB=<詞庫> && python _i2_scan.py
"""
import sys, os, subprocess
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
REPO = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPO)
import handoff


def worktree_paths():
    """★用 `-z`（NUL 分隔）拿路徑：預設的 `--porcelain` 會把非 ASCII 檔名輸出成
    C-escape（`\346\216\233…`），還原不了就等於**掃不到中文檔名的檔案**——
    而那正是本專案的常態（繁中現場）。順帶：舊寫法用 `line[3:]` 取路徑，
    在某些狀態碼下會切掉檔名第一個字（實得 `CLAUDE.md` → `LAUDE.md`
    ＝ 掃了一個不存在的檔還回報 0）。"""
    out = subprocess.run(['git', '-C', REPO, 'status', '--porcelain', '-z'],
                         capture_output=True).stdout.decode('utf-8', 'replace')
    paths, parts = [], [p for p in out.split('\0') if p]
    skip_next = False
    for p in parts:
        if skip_next:                      # 改名的第二段是舊路徑
            skip_next = False
            continue
        if len(p) > 3 and p[2] == ' ':
            code, path = p[:2], p[3:]
            if 'R' in code:
                skip_next = True
        else:
            continue
        if path.endswith('/'):
            continue
        full = os.path.join(REPO, path)
        if os.path.isdir(full):
            for root, _, files in os.walk(full):
                for f in files:
                    paths.append(os.path.relpath(os.path.join(root, f), REPO))
        elif os.path.exists(full):
            paths.append(path)
        else:
            print('  ! 路徑不存在，據實列出不當作已掃：', path)
    return paths


def selftest():
    """紅向：造一個必然命中的檔，掃它要非 0。證明這支不是「永遠回 0」。"""
    vocab = os.environ.get('ATLAS_LEAK_VOCAB', '')
    if not os.path.exists(vocab):
        print('  [紅] 自測無法進行：詞庫不在（fail-closed）', vocab)
        return False
    with open(vocab, encoding='utf-8', errors='replace') as f:
        words = [w.strip() for w in f if w.strip() and not w.strip().startswith('#')]
    if not words:
        print('  [紅] 自測無法進行：詞庫是空的（那 0 hit 毫無意義）')
        return False
    probe = os.path.join(REPO, '_i2_selftest_probe.tmp')
    with open(probe, 'w', encoding='utf-8') as f:
        f.write(words[0] + '\n')           # 只寫一個真敏感詞，掃完立刻刪
    try:
        hits, detail = handoff.leak_scan_worktree(['_i2_selftest_probe.tmp'])
        ok = hits > 0
        print('  %s 自測：植入一個詞庫命中詞 → 實得 hits=%d（>0 才算掃得到）'
              % ('[綠]' if ok else '[紅]', hits))
        return ok
    finally:
        os.remove(probe)


if __name__ == '__main__':
    print('【自測】先證明掃描器抓得到（否則 0 hit 與「沒在掃」長得一樣）')
    st = selftest()
    print('\n【正式】掃工作樹（commit 前）')
    ps = worktree_paths()
    print('待掃 %d 個檔：' % len(ps))
    for p in ps:
        print('  -', p)
    res = handoff.leak_scan_worktree(ps)
    print('\nI2 實得 = hits %d｜逐檔 %s' % (res[0], res[1]))
    print('自測 =', 'PASS' if st else 'FAIL（0 hit 不可採信）')
    sys.exit(0 if (st and res[0] == 0) else 2)
