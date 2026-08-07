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
    """在場的 claude.exe 顆數（**全機**，不分 worktree）。回 (n, 說明字串)。

    ★R7：`encoding='utf-8'`，**禁 `text=True`**（系統預設碼頁在 129 會擷取不到輸出，
      而空輸出會被誤讀成「0 顆」→ 守門形同虛設）。
    ★探不到就回 1 並讓呼叫端**當作有人在場**（fail-closed）——
      「查不出來」不等於「沒有人」。
    ★**這個數字本身不再是守門判準**（見 `worktree_busy`）——它只是「機器上有沒有人」，
      而問題是「**這個 worktree** 上有沒有人」。留著是因為第 2／3 條判準要它當前提。
    """
    try:
        p = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq claude.exe', '/NH', '/FO', 'CSV'],
                           capture_output=True, encoding='utf-8', errors='replace', timeout=60)
        lines = [l for l in (p.stdout or '').splitlines() if l.strip().startswith('"claude.exe"')]
        return len(lines), 'tasklist 實得 %d 行' % len(lines)
    except Exception as e:
        return 1, 'tasklist 探測失敗（%s）→ fail-closed 當作有人在場' % e


LOCK_NAME = '.atlas_worktree.lock'
IDLE_SEC = int(os.environ.get('ATLAS_WT_IDLE_SEC') or '900')      # 15 分鐘沒動靜 ＝ 不算在跑


def _pid_alive(pid):
    try:
        p = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH', '/FO', 'CSV'],
                           capture_output=True, encoding='utf-8', errors='replace', timeout=60)
        return ('"%d"' % pid) in (p.stdout or '')
    except Exception:
        return True          # 查不出來 → 當作還活著（fail-closed）


def _project_dir_for(worktree):
    r"""claude 把 cwd 轉成 `~\.claude\projects\<mangled>` 的目錄名。

    實得對應（本機驗過）：`D:\smartpn-mp-model-wt` → `D--smartpn-mp-model-wt`；
    `C:\Users\jim` → `C--Users-jim`。規則 ＝ 去掉 `:`、把 `\` 與 `:` 換成 `-`。
    """
    w = os.path.abspath(worktree).replace('\\', '-').replace('/', '-').replace(':', '-')
    return os.path.join(os.path.expanduser('~'), '.claude', 'projects', w)


def _newest_mtime(paths):
    newest = 0.0
    for p in paths:
        try:
            if os.path.isfile(p):
                newest = max(newest, os.path.getmtime(p))
            elif os.path.isdir(p):
                for fn in os.listdir(p):
                    fp = os.path.join(p, fn)
                    if os.path.isfile(fp):
                        newest = max(newest, os.path.getmtime(fp))
        except OSError:
            pass
    return newest


def _gitdir_of(worktree):
    """linked worktree 的 `.git` 是一個**檔案**（內容 `gitdir: <路徑>`），不是目錄。"""
    g = os.path.join(worktree, '.git')
    try:
        if os.path.isfile(g):
            with open(g, encoding='utf-8', errors='replace') as f:
                line = f.readline().strip()
            if line.startswith('gitdir:'):
                return line.split(':', 1)[1].strip()
        if os.path.isdir(g):
            return g
    except OSError:
        pass
    return None


SKIP_DIRS = {'.git', '__pycache__', 'node_modules', '.venv', 'venv', 'screenshots',
             'test_output', '.pytest_cache', 'wheels'}


def _newest_worktree_write(wt, cutoff):
    """工作樹裡有沒有**檔案**在 `cutoff` 之後被寫過。回 (最新檔案的 age 秒, 命中的相對路徑 or None)。

    ★**一命中就立刻回傳**（early exit）：不是為了漂亮，是為了讓這條判準在大 repo 上也只要
      毫秒級 —— 排程每 2 小時跑一次，不能因為守門本身太慢而拖住。
    ★跳過 `.git`／`__pycache__`／`screenshots` 等：它們會被**非人為**動作改動
      （gc、編譯、測試產圖），拿它們當「有人在工作」的證據會**永遠判忙**。
    """
    import time as _t
    newest = 0.0
    for dirpath, dirnames, filenames in os.walk(wt):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            fp = os.path.join(dirpath, fn)
            try:
                m = os.path.getmtime(fp)
            except OSError:
                continue
            if m > newest:
                newest = m
            if m >= cutoff:
                return _t.time() - m, os.path.relpath(fp, wt)
    return (_t.time() - newest if newest else None), None


def worktree_busy(worktree):
    r"""**這個 worktree** 上有沒有 claude 在動。回 (busy, 說明字串)。

    ★**中樞 2026-08-07 裁定**：舊判準是「全機有任何一顆 claude.exe 就跳過」，
      實得 `queue_resume_log` **START 31 次、exit=3 有 28 次** ——
      本機常態同時開 2〜3 個視窗（編制表線在 `D:\smartpn-wt-bianzhi-spec`），
      於是排程幾乎永遠不接手，48 小時長跑等於白跑。改成只認本 worktree。

    ★★**為什麼不是「純比對 cwd」（實得推翻了那個做法）**：
      claude 的工作 session **cwd 不一定等於它在動的 worktree**。
      2026-08-07 15:5x 實測：專案目錄 `D--smartpn-mp-model-wt` 最新 jsonl 停在**前一天 20:30**，
      而當下**正有一個 session 在動這個 worktree**（它的 cwd 是 `C:\Users\jim`）。
      → 純 cwd 比對會判「沒人」，放 relay 進來**與人雙寫**。
      ∴ 三條判準**任一成立就算 busy**，而不是只看 cwd：

        ①**鎖檔**（權威）：`<worktree>\.atlas_worktree.lock` 內的 PID 還活著。
          relay 自己啟動前會寫、結束時刪（見 `main`）。
        ②**cwd 比對**：本 worktree 對應的 `.claude/projects` 目錄有 jsonl 在 IDLE 內被寫過，
          且機器上真的有 claude.exe。
        ③**工作樹近期寫入**：該 worktree 的 `.git/index`／`HEAD`／`logs/HEAD` 在 IDLE 內被動過，
          且機器上真的有 claude.exe。★這一條才擋得住上面那個 cwd 在別處的 session。

    ★**殘留風險（據實記，不假裝沒有）**：純「思考中、尚未寫檔」超過 `ATLAS_WT_IDLE_SEC`
      的 session，三條都測不到。要完全消除只能讓**所有**寫入者都取鎖，
      而互動 session 不會自己取鎖。∴ 這是**已知的、有界的**殘留風險，
      不是「已經解決」。要縮小就調低 `ATLAS_WT_IDLE_SEC`（代價：更常跳過）。
    """
    wt = os.path.abspath(worktree)
    now = __import__('time').time()

    # ① 鎖檔
    lock = os.path.join(wt, LOCK_NAME)
    if os.path.isfile(lock):
        try:
            with open(lock, encoding='utf-8', errors='replace') as f:
                pid = int((f.read().split() or ['0'])[0])
        except Exception:
            pid = 0
        if pid and _pid_alive(pid):
            return True, '①鎖檔 %s 的 PID %d 還活著' % (LOCK_NAME, pid)
        return False, '①鎖檔存在但 PID %s 已離場（殘留鎖，忽略）' % (pid or '?')

    n_claude, detail = count_claude()
    if n_claude <= 0:
        return False, '全機沒有任何 claude.exe（%s）' % detail

    # ② cwd 比對（本 worktree 的 .claude 專案目錄）
    pdir = _project_dir_for(wt)
    age2 = now - _newest_mtime([pdir]) if os.path.isdir(pdir) else None
    if age2 is not None and age2 < IDLE_SEC:
        return True, ('②本 worktree 的 session 目錄 %.0f 秒前還在寫（%s）'
                      % (age2, os.path.basename(pdir)))

    # ③ git 狀態近期被動過（commit／checkout／add 都會動這幾個檔）
    gd = _gitdir_of(wt)
    probes = [os.path.join(gd, x) for x in ('index', 'HEAD', os.path.join('logs', 'HEAD'))] if gd else []
    age3 = now - _newest_mtime(probes) if probes else None
    if age3 is not None and age3 < IDLE_SEC:
        return True, '③工作樹 git 狀態 %.0f 秒前被動過（有 %d 顆 claude.exe 在機器上）' % (age3, n_claude)

    # ④ ★**工作樹檔案**近期被寫過 —— 這一條是本輪複驗當場補的，不是設計時想到的。
    #   實得（2026-08-07 15:5x，本檔改完自己跑一次）：判準③說「git 1717 秒沒動 → 閒置」，
    #   但**當下正有 session 在編輯這棵樹的檔案** —— 它只是連續 28 分鐘都在改檔、
    #   沒有下任何會動 `.git/index` 的指令。∴ ①②③ 全部沒命中，relay 會被放進來雙寫。
    #   ★**「沒有 commit」不等於「沒有人在工作」** —— 編輯期比 commit 期長得多。
    age4, hit4 = _newest_worktree_write(wt, now - IDLE_SEC)
    if hit4:
        return True, ('④工作樹檔案 %.0f 秒前被寫過（%s；有 %d 顆 claude.exe 在機器上）'
                      % (age4, hit4, n_claude))

    return False, ('本 worktree 閒置（cwd 目錄 %s／git %s／檔案 %s；'
                   '全機 %d 顆 claude.exe 但都不在動這棵）'
                   % ('%.0fs' % age2 if age2 is not None else 'n/a',
                      '%.0fs' % age3 if age3 is not None else 'n/a',
                      '%.0fs' % age4 if age4 is not None else 'n/a', n_claude))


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
    # ★守門範圍 ＝ **這個 worktree**，不是整台機器（中樞 2026-08-07 裁定）。
    #   `WORKTREE` 以狀態檔內的值優先（隊列自己說它在哪棵樹上跑），否則用本檔所在的 repo。
    wt = (kv.get('WORKTREE') or '').strip() or REPO
    busy, detail = (False, '--force 跳過守門（自測）') if a.force else worktree_busy(wt)
    print('  獨佔判準（worktree 範圍）：%s' % wt)
    print('    %s' % detail)
    if busy:
        print('  [i] 跳過：**本 worktree** 上有 claude 在動 —— 不開第二顆動同一棵樹。')
        print('      ★其他 worktree 有 claude 在跑**不再**擋住這裡'
              '（舊判準是全機，實得 31 次觸發被跳過 28 次）。')
        print('      下一次排程觸發會再判一次；等它退場就會自己接上。')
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
    # ★取鎖再跑（`worktree_busy` 的第①條判準就是讀它）：讓下一次排程觸發、
    #   或另一個視窗，都能**機械地**看出這棵樹正在被 relay 動。
    #   `finally` 釋放；殘留鎖由 `worktree_busy` 以「PID 已離場」判掉，不會卡死。
    lock = os.path.join(os.path.abspath(wt), LOCK_NAME)
    try:
        with open(lock, 'w', encoding='utf-8') as f:
            f.write('%d relay queue_resume\n' % os.getpid())
        print('  取鎖：%s（PID %d）' % (lock, os.getpid()))
    except OSError as e:
        print('  [!] 取鎖失敗（%r）→ 仍繼續，但這一輪對外看不出鎖' % (e,))
    try:
        p = subprocess.run(cmd, cwd=os.path.dirname(a.relay))
    finally:
        try:
            if os.path.isfile(lock):
                os.remove(lock)
                print('  釋放鎖：%s' % lock)
        except OSError as e:
            print('  [!] 釋放鎖失敗（%r）→ 殘留鎖會被下次的 PID 存活檢查判掉' % (e,))
    print('  [OK] relay 已結束，exit=%s。輪次紀錄看 '
          r'D:\smartpn-secrets\runner\runner_log.txt' % p.returncode)
    return 0 if p.returncode == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
