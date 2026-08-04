# -*- coding: utf-8 -*-
r"""queue_resume.py — 讀 `00_HANDOFF/QUEUE_STATE.md`，狀態非 QUEUE_DONE 就把隊列接著跑。

★**為什麼要這一支**（實查後的真問題，2026-08-03）：
  排程工作 `SMARTPN_AUTO_RUN` 每日 07:30 只做「重生 `CURRENT_STATE.md` 的 FACTS 段
  並推 `00_HANDOFF/*.md`」——**它不讀任何隊列、不叫 claude、不跑測試**。
  真正的續跑器 `auto_resume.bat`（D-55 quota 自癒 relay）**沒有任何排程觸發器**
  （實測 `Get-ScheduledTask | Where Actions.Execute -match auto_resume` 命中數 0），
  只能人工啟動；最後一次 2026-08-01 04:45 跑滿 24 輪後
  `STOP: max progress rounds reached (24); queue NOT done`，之後就再沒跑過。
  ∴ **quota 中斷後隊列不會自己接著跑**，而沒有人知道它停了。

★**這一支做的事（只有一件，不搶 relay 的工作）**：
  讀 `QUEUE_STATE.md` → 判斷該不該續跑 → 該跑就**啟動 relay**（`auto_resume.bat`）。
  真正的輪次驅動、quota 自癒、模型降級**仍然是 relay 的事**，本檔不重造（R-INC1）。

★**為什麼狀態要放在一個檔而不是一個 flag**：
  既有機制只有 `D:\smartpn-secrets\QUEUE_DONE.flag`（**一個 bit**）——
  它答得出「做完了沒」，答不出「做到第幾項、下一項是什麼、接手點是哪顆 sha」。
  沒有那些，續跑就是「從頭再讀一次全部文件自己猜」，而猜錯不會有人發現。

★**R7（cp950）**：stdout 一律 `errors='replace'`；subprocess 一律 `encoding='utf-8'`，
  **禁 `text=True`**（會用系統預設碼頁 → 在 129 擷取不到輸出，而空字串會被當成「沒事」）。

用法：
  python tools/runner/queue_resume.py                  只讀狀態並印出決策（**不啟動**任何東西）
  python tools/runner/queue_resume.py --run            狀態非 QUEUE_DONE → 啟動 relay
  python tools/runner/queue_resume.py --run --dry-run  印出「會下什麼命令」但不真的下

環境變數（都有預設，預設就是正式值）：
  ATLAS_QUEUE_STATE   QUEUE_STATE.md 的路徑（預設：本檔往上兩層的 00_HANDOFF/QUEUE_STATE.md）
  ATLAS_RELAY_BAT     relay 的路徑（預設 D:\smartpn-secrets\runner\auto_resume.bat）
  R00_CLAUDE_CMD      注入用（自測把它換成 stub，才不必真的燒一個 session）

退出碼：
  0 ＝ 隊列已完成（QUEUE_DONE），或 `--run` 成功啟動了 relay
  1 ＝ 隊列未完成但**沒有** `--run`（＝報告模式，據實回報「該跑但我沒跑」）
  2 ＝ fail-closed（狀態檔不存在／讀不到／格式不對／relay 不存在）
"""
import argparse
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))          # tools/runner → tools → repo root
DEFAULT_STATE = os.path.join(REPO, '00_HANDOFF', 'QUEUE_STATE.md')
DEFAULT_RELAY = r'D:\smartpn-secrets\runner\auto_resume.bat'

# QUEUE_STATE.md 裡那段機器可讀的 key=value（放在 ``` 圍籬裡，人也讀得懂）
KEY_RE = re.compile(r'^([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$')


def read_state(path):
    """解析 QUEUE_STATE.md 的 key=value 區塊。

    ★**只認圍籬內的 key=value**，不做模糊比對——文件裡別處也會出現
      「QUEUE_STATE=RUNNING」這種字串（例如說明文字），模糊比對會抓到說明而不是狀態。
    ★fail-closed：檔不在／沒有 QUEUE_STATE 這個鍵 → 丟例外，**不預設成 RUNNING 也不預設成 DONE**。
      猜錯任一邊都很糟：猜 DONE 會安靜地不跑，猜 RUNNING 會在已完成後空轉。
    """
    if not os.path.isfile(path):
        raise FileNotFoundError('找不到隊列狀態檔：%s' % path)
    with open(path, encoding='utf-8', errors='replace') as f:
        txt = f.read()
    blocks = re.findall(r'```[^\n]*\n(.*?)```', txt, re.S)
    kv = {}
    for b in blocks:
        for ln in b.splitlines():
            m = KEY_RE.match(ln)
            if m:
                kv.setdefault(m.group(1), m.group(2))
    if 'QUEUE_STATE' not in kv:
        raise ValueError('%s 裡找不到 QUEUE_STATE 鍵（圍籬內的 key=value）' % path)
    return kv


def count_claude():
    """在場的 claude.exe 顆數（獨佔守門用）。回 (n, 說明字串)。

    ★R7：`encoding='utf-8'`，**禁 `text=True`**（系統預設碼頁在 129 會擷取不到輸出，
      而空輸出會被誤讀成「0 顆」→ 守門形同虛設）。
    ★探不到就回 -1 並讓呼叫端**當作有人在場**（fail-closed）——
      「查不出來」不等於「沒有人」。
    """
    try:
        p = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq claude.exe', '/NH', '/FO', 'CSV'],
                           capture_output=True, encoding='utf-8', errors='replace', timeout=60)
        lines = [l for l in (p.stdout or '').splitlines() if l.strip().startswith('"claude.exe"')]
        return len(lines), 'tasklist 實得 %d 行' % len(lines)
    except Exception as e:
        return 1, 'tasklist 探測失敗（%s）→ fail-closed 當作有人在場' % e


def decide(kv):
    """回 (should_run, why)。判準只有一條：狀態是不是 QUEUE_DONE。"""
    st = (kv.get('QUEUE_STATE') or '').strip().upper()
    if st == 'QUEUE_DONE':
        return False, '隊列已標記完成（QUEUE_STATE=QUEUE_DONE）→ 不啟動'
    return True, ('隊列未完成（QUEUE_STATE=%s）→ 應從第 %s 項續跑'
                  % (st or '(空)', kv.get('NEXT_ITEM') or '?'))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', action='store_true', help='狀態非 QUEUE_DONE 就啟動 relay')
    ap.add_argument('--dry-run', action='store_true', help='印出會下的命令但不真的下')
    ap.add_argument('--force', action='store_true',
                    help='★自測用：跳過獨佔守門。正式排程一律不帶（帶了就會雙寫）')
    ap.add_argument('--state', default=os.environ.get('ATLAS_QUEUE_STATE') or DEFAULT_STATE)
    ap.add_argument('--relay', default=os.environ.get('ATLAS_RELAY_BAT') or DEFAULT_RELAY)
    a = ap.parse_args(argv)

    print('=' * 78)
    print('queue_resume — 讀隊列狀態並決定要不要續跑')
    print('=' * 78)
    print('  狀態檔：%s' % a.state)
    try:
        kv = read_state(a.state)
    except Exception as e:
        print('  [X] fail-closed：%s' % e)
        return 2
    for k in ('QUEUE_STATE', 'QUEUE_NAME', 'NEXT_ITEM', 'BRANCH', 'RESUME_SHA',
              'WORKTREE', 'UPDATED'):
        if k in kv:
            print('    %-12s = %s' % (k, kv[k]))

    should, why = decide(kv)
    print('  決策：%s' % why)
    if not should:
        return 0
    if not a.run:
        # ★據實回報「該跑但我沒跑」——不假裝有續跑。退出碼 1 讓排程/人看得見。
        print('  [i] 報告模式（沒有 --run）：**未啟動任何東西**。')
        return 1
    if not os.path.isfile(a.relay):
        print('  [X] fail-closed：relay 不存在 → %s' % a.relay)
        return 2

    # ★獨佔守門（D-43／R26 的機械版）：已經有 claude.exe 在場就**不要再開一顆**。
    #   互動 session 與 relay 同時動同一個 worktree ＝ 雙寫，而雙寫的損壞是安靜的
    #   （2026-08-01 實例：兩顆 session 同時在同一 worktree 寫檔並各自 commit）。
    #   ★判準刻意保守（有任何一顆就跳過）：所有 claude.exe 的 cmdline 完全一樣，
    #     分不出誰是誰；寧可少跑一輪，也不要兩顆一起寫。
    n_claude, detail = (0, '--force 跳過守門（自測）') if a.force else count_claude()
    if n_claude > 0:
        print('  [i] 跳過：偵測到 %d 顆 claude.exe 在場（%s）——'
              '不再開第二顆動同一個 worktree。' % (n_claude, detail))
        print('      下一次排程觸發會再判一次；等現有 session 退場就會自己接上。')
        return 3

    cmd = ['cmd', '/c', a.relay]
    print('  啟動 relay：%s' % ' '.join(cmd))
    if a.dry_run:
        print('  [i] --dry-run：**沒有真的啟動**，以上只是會下的命令。')
        return 0
    # ★**同步等它跑完**，不 detach（2026-08-04 實測踩到並修正）：
    #   原本用 `Popen(..., DETACHED_PROCESS)` 只負責點火 → 排程工作的主進程一結束，
    #   Windows 工作排程器把整個 job 物件連同 detached 子進程一起收掉，
    #   實得 relay 只寫了第一行 log（`[07:56:34] ====`）就沒有下文、進程表也查無。
    #   改為同步：排程工作在 relay 跑完前一直是 Running，
    #   配合工作設定 `MultipleInstances=IgnoreNew`，下一次觸發會自動跳過而不是疊跑。
    #   （`ExecutionTimeLimit=0` ＝ 不限時，否則 24 輪會被 Windows 中途砍掉。）
    p = subprocess.run(cmd, cwd=os.path.dirname(a.relay))
    print('  [OK] relay 已結束，exit=%s。輪次紀錄看 '
          r'D:\smartpn-secrets\runner\runner_log.txt' % p.returncode)
    return 0 if p.returncode == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
