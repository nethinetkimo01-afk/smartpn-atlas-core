# -*- coding: utf-8 -*-
"""leak_enumerate.py — leak 舉證的**機械枚舉不變式**（R25：不寫顆數／blob 數快照）。

★為什麼要這一支（稽核 2026-07-24 第四輪判 A5 紅，判得對）：
  「掃過 21 個 blob／push 範圍 5 顆 commit」是**快照**——下一顆 commit 一落地它就過期，
  而讀的人不知道它爛了。而且快照無法回答「**現在的 HEAD** 涵蓋了嗎」。
  → 改成不變式：**`git rev-list <base>..<ref>` 取出全部，逐顆逐檔掃**，輸出 `GRAND_TOTAL_HITS`。

判準：`GRAND_TOTAL_HITS == 0` 才算乾淨。詞庫缺席 → fail-closed（不能舉證乾淨 ≠ 乾淨）。

跑法：
  set ATLAS_LEAK_VOCAB=D:\\smartpn-secrets\\leak_vocab.txt
  python tools/leak_enumerate.py                 :: 預設 origin/main..HEAD
  python tools/leak_enumerate.py <base> <ref>
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import data_leak_gate as g  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

TEXT_SKIP = {'.whl', '.png', '.jpg', '.jpeg', '.gif', '.zip', '.xlsx', '.xls', '.pdf',
             '.db', '.sqlite', '.sqlite3', '.eddx', '.pptx', '.docx'}


def run(*a):
    return subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True,
                          encoding='utf-8', errors='replace', timeout=900)


def main():
    base = sys.argv[1] if len(sys.argv) > 2 else 'origin/main'
    ref = sys.argv[2] if len(sys.argv) > 2 else 'HEAD'
    vocab, vpath = g.load_shoe_vocab()
    if not vocab or vocab == 'IN_WORKTREE':
        print('[X] 詞庫缺席／落在工作區（%s）→ fail-closed，拒絕宣稱乾淨' % vpath)
        return 2
    print('=' * 74)
    print('leak_enumerate — 機械枚舉不變式（不寫顆數快照）')
    print('=' * 74)
    print('範圍：`git rev-list --reverse %s..%s`（全部取出，逐顆逐檔）' % (base, ref))
    print('詞庫：%s（%d 詞，只在記憶體）' % (vpath, len(vocab)))

    commits = [c for c in (run('rev-list', '--reverse', '%s..%s' % (base, ref)).stdout or '').split()]
    grand, scanned, skipped = 0, 0, 0
    for c in commits:
        files = [f for f in (run('diff-tree', '--no-commit-id', '--name-only', '-r', c).stdout
                             or '').splitlines() if f.strip()]
        chits = 0
        for f in files:
            if os.path.splitext(f)[1].lower() in TEXT_SKIP:
                skipped += 1
                continue
            p = subprocess.run(['git', 'show', '%s:%s' % (c, f)], cwd=ROOT,
                               capture_output=True, timeout=300)
            if p.returncode != 0:
                continue          # 該 commit 刪掉的檔：內容不進 repo，無須掃
            txt = p.stdout.decode('utf-8', 'replace')
            chits += len(g.scan_text(txt, vocab))
            scanned += 1
        grand += chits
        print('  %s  檔 %-3d  hits=%d' % (c[:12], len(files), chits))
    print('')
    print('掃描檔次：%d（二進位/大檔跳過 %d）' % (scanned, skipped))
    print('GRAND_TOTAL_HITS = %d' % grand)
    print('=' * 74)
    print('%s' % ('✅ 乾淨（可 push）' if grand == 0 else '🔴 非 0 → 依 R1 不得 push'))
    return 0 if grand == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
