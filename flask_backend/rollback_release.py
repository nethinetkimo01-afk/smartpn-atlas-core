# -*- coding: utf-8 -*-
"""
rollback_release.py — 一鍵回滾上一版（Jim 要求 2026-07-15，G2）。

用途：開機 schema 守門擋下啟動時（程式比 DB 新 → 會白畫面），現場需要**立刻讓系統跑起來**，
      而不是等人來查。本檔把程式碼回滾到 RELEASE_GATE.json 的 last_good_commit。

★只回滾「程式碼」，不碰 DB：
  DB 是現場輸入的真實資料，回滾程式碼可逆、動 DB 不可逆。schema 不符時正確的方向是
  「把程式退回配得上這份 DB 的版本」，不是「把 DB 改成配得上程式」。

★last_good_commit 解不出來時**降級用 prev 錨點**（中樞裁 2026-07-17）：
  `last_good_commit` 的語義是「最後**已驗證能跑**的狀態」。129 尚未首按 → 它仍是 `dbbf2cd`，
  而**新 repo 的血脈已切斷**（最早 commit ＝ `e84044b`「Clean baseline (history severed)」）
  → `dbbf2cd` 只存在於**舊 repo**，在 129 上**永遠**解不出來。

  舊行為（實測 2026-07-17）：直接 `❌ 本機找不到 commit dbbf2cd，先取得：git fetch origin` → exit 2，
  **一步都不回滾**。而那句建議**是做不到的**——`git fetch` 拿不到一顆不在 origin 上的 commit。
  → 於是「開機守門擋下 → 一鍵回滾」這條現場保命路徑，**在最需要它的那一刻是死的**，
    而畫面還叫人去跑一條**永遠不會成功**的指令。

  新行為：**降級用 prev 錨點**（`HEAD@{1}`，reflog 裡的上一個 HEAD ＝ 這次更新前跑的那版）
  **+ 記警告 + 繼續回滾**。prev 錨點正是「更新前跑得動的那版」，語義上就是我們要的東西。
  ★連 prev 錨點都拿不到 → **據實停手**（不編造錨點：回滾到猜的地方比不回滾更糟）。

用法：
  python flask_backend/rollback_release.py           回滾到 last_good_commit（解不出→降級 prev 錨點）
  python flask_backend/rollback_release.py --dry-run 只看會做什麼，不動手
"""
import io
import os
import sys
import subprocess

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE, '..'))
sys.path.insert(0, BASE)
import release_gate  # noqa: E402

DRY = '--dry-run' in sys.argv


def git(args):
    # encoding 寫死 utf-8：129 是 cp950，git 吐中文會 UnicodeDecodeError（見 update_release.git 註解）。
    p = subprocess.run(['git'] + args, cwd=ROOT, capture_output=True,
                       encoding='utf-8', errors='replace')
    return p.returncode, (p.stdout or '').strip(), (p.stderr or '').strip()


def resolvable(rev):
    """這個 rev 在**本機**解得出一顆 commit 嗎？回傳 short sha 或 None。"""
    if not rev:
        return None
    rc, out, _ = git(['rev-parse', '--verify', '--quiet', f'{rev}^{{commit}}'])
    return out[:7] if (rc == 0 and out) else None


def main():
    g = release_gate.load_gate() or {}
    last_good = (g.get('last_good_commit') or '').strip()

    _, cur, _ = git(['rev-parse', '--short', 'HEAD'])
    print(f'目前 HEAD      ：{cur}')

    # ── 選錨點：last_good 優先；解不出來 → 降級用 prev 錨點（HEAD@{1}）+ 記警告繼續 ──
    target, source = None, ''
    if last_good and resolvable(last_good):
        target, source = last_good, 'last_good_commit'
    else:
        why = ('RELEASE_GATE.json 沒有 last_good_commit' if not last_good
               else f'last_good_commit = {last_good}，但**本機解不出這顆 commit**')
        print(f'⚠  {why}。')
        prev = resolvable('HEAD@{1}')
        if not prev:
            # ★據實停手：拿不到任何有效錨點就不要動。回滾到猜的地方比不回滾更糟——
            #   不回滾至少現況還在，回錯地方連現況都沒了。
            print('❌ 且 reflog 裡也沒有可用的 prev 錨點（HEAD@{1} 解不出來）→ 不敢動手。')
            print('   請聯絡中樞。**不要自行 checkout 猜的版本。**')
            return 2
        print(f'⚠  → **降級改用 prev 錨點**（HEAD@{{1}} = {prev}）＝ 這次更新前跑的那一版，繼續回滾。')
        print('   （這是預期中的：129 尚未首按，last_good 仍指向舊 repo 的 sha；'
              '新 repo 血脈已切斷 → 解不出來是正常的，不是故障。）')
        target, source = prev, 'prev 錨點（HEAD@{1}）'

    print(f'回滾目標       ：{target}（{source}）')

    if cur == target:
        print(f'✅ 已經在{source}，無需回滾。')
        print('   若仍啟動失敗 → 是 DB 缺 schema，請跑：python flask_backend\\migrate.py')
        return 0

    if DRY:
        print(f'[dry-run] 會執行：git checkout {target}')
        return 0

    print(f'回滾中：git checkout {target} ...')
    rc, out, err = git(['checkout', target])
    if rc != 0:
        print(f'❌ 回滾失敗：{err or out}')
        print('   若因本地改動擋住，請聯絡管理員（不自動丟棄現場檔案）。')
        return 1

    _, now, _ = git(['rev-parse', '--short', 'HEAD'])
    print(f'✅ 已回滾到 {now}')
    print('   請重新啟動 Flask：python flask_backend\\app.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
