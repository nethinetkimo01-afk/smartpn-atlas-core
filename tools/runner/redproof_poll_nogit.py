# -*- coding: utf-8 -*-
r"""紅向：證明 ORDERS 輪詢**不依賴 git**。

作法（Jim 2026-08-12 指定）：把資料中心的 `.git` 目錄**改名**，
poll 仍必須正常讀到「檔名最大的 `ORDERS_*.md`」並推出心跳。

★為什麼這條非驗不可：
  舊判準是「資料中心 git HEAD 有沒有變」。工單經 **Google Drive** 落地、
  在 git 裡是 **untracked** ⇒ 新工單進來 HEAD 不動 ⇒ 永遠判「無新內容」。
  再加上 GitHub 停權讓 `git pull` 非 0 而原本是 fail-closed ⇒ 直接 return。
  兩者相乘的結果是：**工單就在硬碟上、看得見、卻永遠不會被執行，而且是安靜的。**
  ∴ 「不依賴 git」不是加分項，是這條鏈能不能活的前提。

★安全：改名一律包在 try/finally，最後**再驗一次**目錄真的回去了。
  `.git` 被留在改名狀態 = 資料中心的版控史從工具眼中消失 —— 不可接受。
"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

WORK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DC = r'D:\smartpn-datacenter'
GIT = os.path.join(DC, '.git')
BAK = os.path.join(DC, '.git_REDPROOF_BAK')
POLL = os.path.join(WORK, 'tools', 'poll_orders.py')

R = []
sys.path.insert(0, os.path.join(WORK, 'tools'))
import redframe as RF                  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []


def _obs(rc, out):
    """觀測值 = 輪詢器(poll_orders.py)實際的 rc 與「最新工單」那一行。"""
    return ('poll', rc == 0 and '最新工單 =' in out, (rc, [l for l in out.split('\n') if '最新工單' in l][:1]))


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def run_poll():
    p = subprocess.run([sys.executable, POLL, '--force'], cwd=WORK,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=1800)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def main():
    print('=' * 92)
    print('紅向：ORDERS 輪詢不依賴 git（把資料中心 .git 改名）')
    print('=' * 92)

    ck('P-0 前提：資料中心現在**有** .git（不然這條紅向是空的）',
       os.path.isdir(GIT), GIT)
    ck('P-1 前提：備份名不存在（不覆蓋任何東西）', not os.path.exists(BAK), BAK)
    if not os.path.isdir(GIT) or os.path.exists(BAK):
        return 2

    # ── 綠向：有 git 時本來就要能跑 ──────────────────────────────────
    rc, out = run_poll()
    BASE = RF.observations([_obs(rc, out)])
    ck('綠向  有 git → poll rc=0', rc == 0, 'rc=%d' % rc)
    ck('綠向  有 git → 讀到最新工單', '最新工單 =' in out,
       [l for l in out.split('\n') if '最新工單' in l][:1])

    # ── 紅向：改名 .git，poll 仍要正常 ───────────────────────────────
    moved = False
    try:
        os.rename(GIT, BAK)
        moved = True
        ck('紅向 前提：.git 真的不見了（git 認不得這個目錄了）',
           not os.path.isdir(GIT), 'isdir(.git)=%s' % os.path.isdir(GIT))
        grc = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=DC,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL).returncode
        ck('紅向 前提：git 在該目錄確實失效（rev-parse 非 0）', grc != 0,
           'git rev-parse rc=%d' % grc)

        rc2, out2 = run_poll()
        # 註:本紅向是「拿掉 git 後應該仍綠」的反向紅向 —— 觀測值不變時框架判無效、變了仍綠判沒紅,照實記
        VERDICTS.append(RF.judge('改名資料中心 .git', 'poll', BASE, [_obs(rc2, out2)]))
        ck('紅向  ★無 git → poll 仍 rc=0（不依賴 git）', rc2 == 0, 'rc=%d' % rc2)
        ck('紅向  ★無 git → 仍讀到檔名最大的 ORDERS_*.md',
           '最新工單 =' in out2,
           [l for l in out2.split('\n') if '最新工單' in l][:1])
        # ★這一條**換掉了**（C-031，ORDERS_20260813_1000）。
        #   原本驗的是「無 git 時有印『略過 pull』而不是中止」——
        #   那條斷言的前提是**輪詢器還會呼叫 git，只是失敗不擋**。
        #   C-031 把判準改成「不依賴 X ＝ 輸出裡不得出現 X」，`git pull` 已整段移除，
        #   ∴ 「有印略過」現在**應該**印不出來；留著它就是留一條路讓 git 呼叫回來。
        #   改成驗真正該驗的：整份輸出裡一個 git 字樣都不該有。
        #   ★範圍收斂（第一版掃過頭了，實得）：整份 stdout 掃 `git` 會掃到
        #     **`status_push.py`** 的訊息（「[--no-git] …未 add／未 commit／未 push」、
        #     「GitHub 停權」）—— 那是**另一個元件在說明它刻意不用 git**，
        #     而 C-031 管的是「**輪詢器**不呼叫 git」。把別人的說明算成違規，
        #     會逼人把那句說明刪掉，於是「為什麼不 push」反而變成沒人講。
        #   ∴ 判準對準**呼叫**：不得出現任何 git 子命令的執行痕跡。
        #     （`_poll.log` 整份 0 行含 git 由 `verify_poll_nogit_c031.py` 專責驗，
        #       那支才是 C-031 的驗收器，這裡不重複造第二個真相源。）
        import re as _re
        calls = [l for l in out2.split('\n')
                 if _re.search(r'\bgit\s+(pull|fetch|rev-parse|ls-files|status|push)\b', l)]
        ck('紅向  ★C-031：輪詢輸出裡沒有任何 git **子命令執行痕跡**（非「失敗不擋」）',
           not calls, calls[:3] or '0 行')
        ck('紅向  ★無 git → STATUS 仍落檔（心跳沒有跟著 git 一起死）',
           'STATUS.md 已寫入資料中心' in out2,
           [l for l in out2.split('\n') if 'STATUS.md' in l][:1])
        ck('紅向  無 git → 不假裝有推（訊息要說清楚只落檔）',
           '未 add' in out2 or '不碰 git' in out2,
           [l for l in out2.split('\n') if '未 add' in l or '不碰 git' in l][:1])
    finally:
        if moved:
            os.rename(BAK, GIT)

    # ── 還原後複驗 ───────────────────────────────────────────────────
    ck('還原  .git 回到原位', os.path.isdir(GIT) and not os.path.exists(BAK),
       'isdir(.git)=%s  isdir(bak)=%s'
       % (os.path.isdir(GIT), os.path.exists(BAK)))
    grc2 = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=DC,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL)
    ck('還原  git 又活了，且 HEAD 讀得到',
       grc2.returncode == 0,
       'HEAD=%s' % grc2.stdout.decode('utf-8', 'replace').strip()[:12])

    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 92)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (r == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
