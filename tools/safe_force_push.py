# -*- coding: utf-8 -*-
r"""force-push 前的機械確認 —— 遠端 tip 必須等於你以為的那顆。

★由來（2026-08-11，本人實得，且真的吃掉了東西）：
  R-126 清歷史時，我在 fetch 之後、push 之前沒有再確認一次遠端 tip。
  那段時間中樞推了一顆新 commit 上去，`git push --force` **直接覆蓋掉它**。

★病根不是「忘了 fetch」，是**力度與確認不對等**：
  一般 `git push` 有 non-fast-forward 保護 —— 遠端有你沒有的東西時它會擋。
  `--force` 的全部作用就是**關掉那道保護**。
  ∴ 用 force 的人有義務自己補上那一次確認，否則等於「把安全帶拆了再上路」。

★正確作法（本支實作）：把「我以為遠端是哪一顆」**明講出來**當參數，
  由本支當場對 `git ls-remote` 比對。**猜不到就不准推** ——
  不接受「我剛剛才 fetch 過」這種理由（剛剛不是現在）。

★更好的替代：`git push --force-with-lease=<ref>:<expected-sha>`。
  本支在確認通過後**就是用它**推，等於雙保險：
  應用層比對一次、git 自己再用 lease 比對一次（避免比對與推之間的縫隙）。
  ——只用 `--force-with-lease` 而不帶 `<expected>` 是不夠的：
    它會拿本地的 remote-tracking ref 當期望值，而那份**正是可能過期的東西**。

用法：
  python tools/safe_force_push.py --repo D:\smartpn-datacenter --branch main \
      --expect <你以為的遠端 sha>
  加 --dry-run 只比對不推。
"""
import argparse
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def git(args, cwd):
    p = subprocess.run(['git'] + args, cwd=cwd,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode('utf-8', 'replace').strip()


def remote_tip(repo, branch):
    rc, out = git(['ls-remote', 'origin', 'refs/heads/' + branch], repo)
    if rc != 0 or not out:
        return None, out
    return out.split()[0], out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--branch', default='main')
    ap.add_argument('--expect', required=True,
                    help='你以為的遠端 tip（完整或縮寫 sha）。★必填，不給就不准推')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)

    print('=' * 72)
    print('force-push 前置確認：%s @ %s' % (a.repo, a.branch))
    print('=' * 72)

    tip, raw = remote_tip(a.repo, a.branch)
    if tip is None:
        print('❌ 取不到遠端 tip → fail-closed，不推。（%s）' % raw)
        return 2

    exp = a.expect.strip()
    print('  遠端實際 tip = %s' % tip)
    print('  你宣告的期望 = %s' % exp)

    if not (tip == exp or tip.startswith(exp) or exp.startswith(tip)):
        print('\n🔴 不符 —— **拒絕 force-push**。')
        print('   意思是：從你上次看遠端到現在，**有人推了東西上去**。')
        print('   force 會把它安靜地吃掉（實得：2026-08-11 就這樣吃掉了一顆）。')
        print('   處置：先 `git fetch` 看清楚那是什麼、決定要不要保留，再重跑本支。')
        return 1

    print('  ✅ 相符')
    if a.dry_run:
        print('\n[dry-run] 未推。')
        return 0

    # 雙保險：應用層已比對，再讓 git 用 lease 自己比一次（關掉比對與推之間的縫隙）
    rc, out = git(['push', '--force-with-lease=%s:%s' % (a.branch, tip),
                   'origin', a.branch], a.repo)
    print(out)
    if rc != 0:
        print('❌ push 失敗（rc=%d）' % rc)
        return rc

    new_tip, _ = remote_tip(a.repo, a.branch)
    rc2, local = git(['rev-parse', 'HEAD'], a.repo)
    print('\n  local  HEAD = %s' % local)
    print('  remote tip  = %s' % new_tip)
    if local != new_tip:
        print('🔴 推完複驗不符 —— 當作沒推')
        return 3
    print('✅ 推完 ls-remote 複驗相符')
    return 0


if __name__ == '__main__':
    sys.exit(main())
