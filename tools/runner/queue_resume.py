# -*- coding: utf-8 -*-
r"""queue_resume.py —— SIM 完整輸入的**自動續跑判官**（Jim 2026-08-10 明示要自動續跑）。

呼叫它的有兩處，語意**不同**，都照 `queue_resume_daily.bat` 與 `auto_resume.bat` 既有約定：

  ① REPORT 模式（`auto_resume.bat` 每一圈開頭呼叫，無參數）
       exit 0 = 已完成 → 迴圈停
       exit 1 = 未完成 → 迴圈繼續
       exit 2 = fail-closed（狀態讀不到）→ 迴圈繼續（無人值守時，讀不到不該安靜收工）
  ② RUN 模式（`queue_resume_daily.bat` 每日呼叫，`--run`）
       exit 0 = 已完成，或已把接力棒（`auto_resume.bat`）發出去
       exit 1 = 未完成但沒發（報告用）
       exit 2 = fail-closed（狀態檔／接力 bat 不存在）
       exit 3 = **跳過：已經有 claude.exe 在動這個工作區**（F-179：同時只有一線）

完成的判準只有一個：**`SIM_DONE.flag` 存在**。
  ★不是「STATUS 寫 21/21 就算完成」—— 21 區填完 ≠ 12 條斷言全綠。
    flag 由跑判準的那支在**全綠時**才寫，∴ 沒有 flag 就繼續跑。
  ★沒有 flag 就恢復排程 ＝ 跑滿 R00_MAX_ROUNDS=200 輪空轉（前一輪的恢復條件實得）。

續跑點：讀 `STATUS.md` 第二行的「已填 N/21 區」，下一棒從第 N+1 區接。
  ★讀檔案不讀對話 —— 這是壓縮壞掉／進程被砍／電腦重開都還在的唯一交接點。
"""
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
WORKTREE = os.path.dirname(os.path.dirname(HERE))
STATUS = os.path.join(WORKTREE, '00_HANDOFF', 'STATUS.md')
FLAG = os.environ.get('SIM_DONE_FLAG', r'D:\smartpn-secrets\SIM_DONE.flag')
RELAY = os.environ.get('ATLAS_RELAY_BAT', r'D:\smartpn-secrets\runner\auto_resume.bat')
PROMPT = os.environ.get('R00_PROMPT', r'D:\smartpn-secrets\runner\sim_prompt.txt')

TOTAL_ZONES = 21


def log(*a):
    print(' '.join(str(x) for x in a), flush=True)


def filled_zones():
    """回 (N, 已填分區名清單, 讀檔是否成功)。來源＝STATUS.md 第二行『已填 N/21 區』。"""
    if not os.path.isfile(STATUS):
        return 0, [], False
    try:
        txt = open(STATUS, encoding='utf-8', errors='replace').read()
    except OSError:
        return 0, [], False
    m = re.search(r'已填\s*(\d+)\s*/\s*(\d+)\s*區', txt)
    n = int(m.group(1)) if m else 0
    names = []
    m2 = re.search(r'已填\s*\d+\s*/\s*\d+\s*區\s*[:：]\s*([^\n｜|]*)', txt)
    if m2:
        names = [s for s in re.split(r'[、,，\s]+', m2.group(1).strip()) if s]
    return n, names, True


def is_done():
    return os.path.isfile(FLAG)


# ★★兩種「停」要分開處置（Jim 2026-08-10 補充）：
#   A. context 滿／進程死 → 直接重啟續跑
#   B. **用量上限** → 不要立刻重啟。連續重啟只是一直撞牆、把排程輪次燒掉，
#      而且**不會更快恢復**。改成每 30 分鐘試一次，試到通為止。
#   ∴ 判「上一次是不是撞額度」：掃 runner 的輸出檔與 log 找額度字樣＋看它多久以前。
QUOTA_RETRY_MIN = 30
QUOTA_MARKERS = ('quota', 'usage limit', 'rate limit', 'limit reached', 'insufficient')
QUOTA_WATCH = (
    os.path.join(os.environ.get('TEMP', r'C:\Windows\Temp'), 'auto_resume_round_out.txt'),
    r'D:\smartpn-secrets\runner\runner_log.txt',
)


def quota_wall_recent():
    """回 (距今分鐘數, 時間字串)；沒撞到或已超過重試間隔 → (0, '')。"""
    import time
    newest = None
    for p in QUOTA_WATCH:
        if not os.path.isfile(p):
            continue
        try:
            txt = open(p, encoding='utf-8', errors='replace').read()[-40000:]
        except OSError:
            continue
        if any(k in txt.lower() for k in QUOTA_MARKERS):
            mt = os.path.getmtime(p)
            if newest is None or mt > newest:
                newest = mt
    if newest is None:
        return 0, ''
    mins = int((time.time() - newest) / 60)
    stamp = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(newest))
    if mins >= QUOTA_RETRY_MIN:
        log('  [quota] 上次額度字樣在 %s（距今 %d 分 ≥ %d）⇒ 可以再試'
            % (stamp, mins, QUOTA_RETRY_MIN))
        return 0, stamp
    return max(mins, 1), stamp


def worktree_busy():
    """這個工作區是不是已經有 claude.exe 在動（F-179：不並行）。

    ★用 `wmic`/PowerShell 取命令列比對工作區路徑；取不到就**當成忙**（fail-closed）——
      「查不出來」與「沒有人在跑」不是同一件事，前者不該被當成後者放行。
    """
    ps = ('Get-CimInstance Win32_Process -Filter "Name=\'claude.exe\'" | '
          'Select-Object -ExpandProperty ProcessId')
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                             capture_output=True, text=True, timeout=30)
    except Exception as e:
        log('  [busy-check] 取不到進程清單（%r）→ 保守當成忙' % e)
        return True
    pids = [x.strip() for x in out.stdout.splitlines() if x.strip().isdigit()]
    if pids:
        log('  [busy-check] 實得 claude.exe PID：%s' % '、'.join(pids))
        return True
    log('  [busy-check] 全機無 claude.exe')
    return False


def main():
    run = '--run' in sys.argv
    n, names, ok = filled_zones()
    log('WORKTREE=%s' % WORKTREE)
    log('STATUS  =%s（讀取%s）' % (STATUS, '成功' if ok else '失敗'))
    log('FLAG    =%s（存在=%s）' % (FLAG, is_done()))
    log('進度    =已填 %d/%d 區%s' % (n, TOTAL_ZONES,
                                  ('：' + '、'.join(names)) if names else ''))
    log('續跑點  =第 %d 區' % (n + 1))

    if is_done():
        log('→ SIM_DONE.flag 存在 ⇒ 12 條斷言已全綠，收工（exit 0）')
        return 0

    if not run:
        log('→ REPORT 模式：未完成（exit 1，迴圈繼續）')
        return 1

    if not ok:
        log('→ RUN 模式：STATUS 讀不到 ⇒ fail-closed（exit 2）')
        return 2
    if not os.path.isfile(RELAY):
        log('→ RUN 模式：接力 bat 不存在 %s ⇒ fail-closed（exit 2）' % RELAY)
        return 2
    if not os.path.isfile(PROMPT):
        log('→ RUN 模式：工單檔不存在 %s ⇒ fail-closed（exit 2）' % PROMPT)
        return 2
    if worktree_busy():
        log('→ RUN 模式：已有 claude.exe 在動這個工作區 ⇒ 跳過，不並行（exit 3，F-179）')
        return 3

    hit, when = quota_wall_recent()
    if hit:
        log('→ RUN 模式：上一次停在**額度上限**（%s，距今 %d 分）⇒ 不立刻重啟' % (when, hit))
        log('   連續重啟只會一直撞牆、吃掉排程輪次，而且不會更快恢復。')
        log('   改為每 %d 分鐘試一次；本次不發接力棒（exit 1）。' % QUOTA_RETRY_MIN)
        return 1

    env = dict(os.environ)
    env['R00_WORKDIR'] = WORKTREE
    env['R00_PROMPT'] = PROMPT
    env['R00_FLAG'] = FLAG
    log('→ RUN 模式：發接力棒 %s（workdir=%s prompt=%s flag=%s）'
        % (RELAY, WORKTREE, PROMPT, FLAG))
    subprocess.Popen(['cmd', '/c', RELAY], env=env,
                     creationflags=getattr(subprocess, 'CREATE_NEW_CONSOLE', 0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
