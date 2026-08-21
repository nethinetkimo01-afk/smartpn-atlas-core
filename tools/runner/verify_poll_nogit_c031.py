# -*- coding: utf-8 -*-
r"""C-031 驗收：輪詢器**完全不呼叫 git**（ORDERS_20260813_1000 A0-4）。

★這支存在的理由，就是上一版判準錯了：
  `redproof_poll_nogit.py` 把資料中心的 `.git` 改名，證明 poll 仍 rc=0，
  13 綠/0 紅 回報「不依賴 git」。**那證的是「git 壞掉時不會擋住我」**，
  不是「我不碰 git」。證據就留在 `_poll.log` 自己身上：
      git pull rc=1 ／ remote: Your account is suspended ／ 403
  一個宣稱不依賴 git 的元件，每輪對一個已停權的帳號發一次網路請求。

  ∴ 判準照工單全程紀律改寫：
    「規格寫『不依賴 X』時，驗收判準是**輸出裡不得出現 X**，
      不是『X 失敗時不擋』。」

  兩個維度都驗，缺一個都能被繞過：
    A. **靜態**：`poll_orders.py` 原始碼裡不得有 git 的 subprocess 呼叫。
       （只驗動態的話，「這一輪剛好沒走到那條分支」也會全綠。）
    B. **動態**：實跑一次 `_auto\poll.bat`，`_poll.log` 內不得出現 `git` 字樣。
       （只驗靜態的話，別的地方偷偷呼叫仍然驗不到。）

★`data_leak_gate.py` **不在本條範圍內**：它是另一個元件，而且它的工作**就是**
  掃 git（三紅線③要它問「本地有、remote 沒有的 commit 裡有沒有真資料」）。
  把它一起拆掉不是「更乾淨」，是把一道紅線關掉。
  本條要的是「**輪詢器**不呼叫 git」，∴ 只驗 `poll_orders.py` 與它寫的日誌。
"""
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(os.path.dirname(HERE))
POLL_PY = os.path.join(WORK, 'tools', 'poll_orders.py')
POLL_BAT = r'D:\smartpn-datacenter\_auto\poll.bat'
POLL_LOG = r'D:\smartpn-datacenter\_poll.log'

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def code_lines(path):
    """回 [(行號, 原文)]，**已剝掉註解與 docstring**。

    ★不剝的話這支必然假紅：移除 git 的那段**理由**本身就寫滿了 `git pull`
      這幾個字（而且應該寫滿——那是為什麼移除的證據）。
      驗「有沒有呼叫」就只能看**會執行的碼**，不能看講解。
    """
    src = open(path, 'rb').read().decode('utf-8', 'replace')
    out, in_doc, doc_q = [], False, ''
    for i, ln in enumerate(src.split('\n'), 1):
        s = ln.strip()
        if in_doc:
            if doc_q in s:
                in_doc = False
            continue
        m = re.match(r'^[a-zA-Z]?(\'\'\'|""")', s)
        if m:
            doc_q = m.group(1)
            if s.count(doc_q) < 2:
                in_doc = True
            continue
        if s.startswith('#'):
            continue
        out.append((i, ln.split('#')[0] if '#' in ln else ln))
    return out


def main():
    print('=' * 92)
    print('C-031 驗收：輪詢器完全不呼叫 git（判準＝輸出裡不得出現 git，非「失敗不擋」）')
    print('=' * 92)

    # ── A. 靜態：可執行碼裡沒有 git 呼叫 ───────────────────────────────
    lines = code_lines(POLL_PY)
    ck('A-0 前提：真的剝掉註解了（可執行行數 < 全檔行數）',
       0 < len(lines) < len(open(POLL_PY, 'rb').read().decode('utf-8', 'replace').split('\n')),
       '可執行 %d 行' % len(lines))
    hits = [(i, l.strip()[:110]) for i, l in lines if re.search(r'[\'"]git[\'"]|\bgit\s+(pull|fetch|rev-parse|ls-files|status|push)', l)]
    ck('A-1 ★`poll_orders.py` 可執行碼內**沒有任何 git 呼叫**',
       not hits, hits[:5] or '0 處')

    # ★對照組：證明 A-1 這條斷言真的會紅（不是因為正則寫壞而恆綠）
    probe = "    rc, out = run(['git', 'pull', '--ff-only', 'origin', 'main'], cwd=DC)"
    ck('A-2 對照組：把一行假的 git 呼叫餵進同一條判準 → **必須判紅**',
       bool(re.search(r'[\'"]git[\'"]|\bgit\s+(pull|fetch|rev-parse)', probe)),
       '判準對 %r 有反應 ⇒ A-1 的綠不是恆綠' % probe.strip()[:48])

    # ── B. 動態：實跑一次，日誌內不得出現 git ─────────────────────────
    before = os.path.getsize(POLL_LOG) if os.path.isfile(POLL_LOG) else 0
    p = subprocess.run(['cmd', '/c', POLL_BAT], cwd=WORK,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=1800)
    ck('B-0 前提：`_auto\\poll.bat` 真的跑起來了（日誌有變長）',
       os.path.isfile(POLL_LOG) and os.path.getsize(POLL_LOG) > before,
       '%d → %d bytes（rc=%d）' % (before, os.path.getsize(POLL_LOG), p.returncode))

    log = open(POLL_LOG, 'rb').read().decode('utf-8', 'replace')
    bad = [l for l in log.split('\n') if 'git' in l.lower()]
    ck('B-1 ★`_poll.log` **整份**不得出現 git 字樣（工單 D 完成條件）',
       not bad, bad[:5] or '0 行')

    new = log[:] if before == 0 else \
        open(POLL_LOG, 'rb').read().decode('utf-8', 'replace')[before:]
    ck('B-2 本輪新寫的那幾行也不含 git（不是靠舊行稀釋）',
       'git' not in new.lower(), new.strip().split('\n')[-2:])

    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
