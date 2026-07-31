# -*- coding: utf-8 -*-
"""I2：commit 前掃工作樹內容取 0-hit 實得（稽核 A5 要求的取樣時點）。"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import handoff

REPO = os.path.dirname(os.path.abspath(__file__))
rc, out, _ = handoff.git(REPO, 'status', '--porcelain')
paths = []
for line in out.splitlines():
    if not line.strip():
        continue
    # `git status --porcelain` 前兩碼是狀態、第三碼是空白；但 ' M x' 與 '?? x' 前綴長度一樣，
    # 用 line[3:] 會在某些狀態碼下把檔名切掉一個字（實得：CLAUDE.md → LAUDE.md）。
    p = line[2:].strip().strip('"')
    if p.endswith('/'):
        continue
    if not os.path.exists(os.path.join(REPO, p)):
        # 中文檔名在 porcelain 會被 C-escape；還原不了就據實列出，不靜默略過
        print('  ! 路徑還原不了（可能是 C-escape 的中文檔名），據實列出不當作已掃：', p)
        continue
    paths.append(p)
print('工作樹待掃檔案 %d 個：' % len(paths))
for p in paths:
    print('  -', p)
res = handoff.leak_scan_worktree(paths)
print('\nI2 實得 =', res)
