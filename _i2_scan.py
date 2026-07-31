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
    # ★探針檔名**故意用中文**：本專案是繁中現場，漏掃中文檔名等於漏掃大半。
    #   若探針只用 ASCII 檔名，「中文檔各 0 hit」與「中文檔根本沒掃到」在紙上長得一樣。
    names = ['_i2自測探針_中文檔名.tmp', '_i2_selftest_probe_ascii.tmp']
    made, results, ok = [], [], True
    for n in names:
        p = os.path.join(REPO, n)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(words[0] + '\n')       # 只寫一個真敏感詞，掃完立刻刪
        made.append((n, p))
    try:
        for n, _ in made:
            hits, _d = handoff.leak_scan_worktree([n])
            results.append((n, hits))
            if hits <= 0:
                ok = False
            print('  %s 自測：在 %-32s 植入命中詞 → hits=%d（>0 才算掃得到）'
                  % ('[綠]' if hits > 0 else '[紅]', n, hits))
        # 再驗一次「經由 worktree_paths() 列舉」也抓得到中文檔（列舉錯＝整批漏掃）
        listed = worktree_paths()
        in_list = [n for n, _ in made if n in listed]
        print('  %s 自測：worktree_paths() 有列出探針 %d/%d（列舉不到＝永遠掃不到）'
              % ('[綠]' if len(in_list) == len(made) else '[紅]', len(in_list), len(made)))
        if len(in_list) != len(made):
            ok = False
        h_all, _d = handoff.leak_scan_worktree(listed)
        print('  %s 自測：連同全樹一起掃 → hits=%d（此時應 >0，因為探針還在）'
              % ('[綠]' if h_all > 0 else '[紅]', h_all))
        if h_all <= 0:
            ok = False
        return ok
    finally:
        for _n, p in made:
            os.remove(p)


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
