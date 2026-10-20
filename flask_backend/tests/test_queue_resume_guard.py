# -*- coding: utf-8 -*-
# 【作廢 · 2026-10-20 中樞裁定(往來 022 第一項第 7 筆)】本測試作廢,不計入通過;產品不動。
#   判準由 dcd2b37(2026-08-07「清障五項:排程守門改 worktree 範圍…」)加入,
#   78fb593(2026-08-10「三層續跑保險 + 對帳基準重產 + SIM 前置實測」)改寫時拿掉
#   (現行 tools\runner\queue_resume.py 全機只要有 claude.exe 就判忙)。檔留著不刪。
r"""守衛：`queue_resume.worktree_busy()` 的獨佔判準是 **worktree 範圍**，不是全機。

★中樞 2026-08-07 裁定的紅向（逐字）：
  **「另一個 worktree 有 claude.exe 在跑時，本 worktree 的 relay 仍要能啟動。」**

★為什麼要有這一支（實得，非假想）：
  舊判準 `count_claude() > 0` 是**全機**計數。`queue_resume_log.txt` 實得
  **START 31 次、exit=3（skipped）28 次、exit=0 僅 2 次** ——
  本機常態同時開 2〜3 個 claude 視窗（編制表線在另一棵 worktree），
  於是每 2 小時的排程幾乎永遠不接手，48 小時長跑等於白跑。

環境（R21）：機器 B `NB-JIM`／python 3.14.6／純結構層，不起服務、不碰 DB、不碰埠、不啟動 relay。
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'runner'))

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import queue_resume as qr          # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF              # noqa: E402  紅向框架(第十六項第 1 件)

OK = [0]
NG = [0]


def ck(name, cond, detail=''):
    (OK if cond else NG)[0] += 1
    print('  %s %s%s' % ('[OK]' if cond else '[X] ', name, ('　— %s' % detail) if detail else ''))
    return bool(cond)


def main():
    tmp = tempfile.mkdtemp(prefix='qrguard_')
    try:
        print('\n══ A. 前提自證：機器上真的有 claude.exe（否則整支是空測）' + '═' * 12)
        n, detail = qr.count_claude()
        if not ck('A-1 ★前提：全機至少有 1 顆 claude.exe 在跑', n > 0, detail):
            print('     （沒有 claude.exe 時本測試沒有意義 —— 舊判準本來就會放行）')
            return 2
        ck('A-2 ★這正是舊判準會判「跳過」的情境（count_claude()=%d > 0）' % n, n > 0)

        print('\n══ B. ★★紅向：另一棵 worktree 有 claude 在跑 → 本樹仍要能啟動 ' + '═' * 6)
        # 一棵「乾淨的、沒人在動」的 worktree：沒有鎖、沒有對應的 .claude 專案目錄、
        # git 狀態也沒被動過。它代表「48 小時隊列要跑的那棵樹」。
        idle = os.path.join(tmp, 'idle_worktree')
        os.makedirs(os.path.join(idle, '.git'), exist_ok=True)
        old = time.time() - qr.IDLE_SEC * 3
        for fn in ('index', 'HEAD'):
            p = os.path.join(idle, '.git', fn)
            with open(p, 'w', encoding='utf-8') as f:
                f.write('x')
            os.utime(p, (old, old))          # 刻意做成「很久沒動」
        busy, why = qr.worktree_busy(idle)
        base_obs = RF.observations([('B-1', not busy, (busy, why))])
        ck('B-1 ★★閒置 worktree 判為**不忙** → relay 可以啟動', not busy, why)
        ck('B-2 ★說明字串要講得出「全機有 claude 但都不在動這棵」',
           ('不在動這棵' in why) or ('閒置' in why), why)

        print('\n══ C. 本棵樹真的有人在動 → 必須判忙（否則就是雙寫）' + '═' * 14)
        # 用「工作樹 git 狀態剛被動過」這條（判準③）—— 它就是本輪實得
        # 「cwd 在別處、但正在動這棵樹」那個 session 的形狀。
        live = os.path.join(tmp, 'live_worktree')
        os.makedirs(os.path.join(live, '.git', 'logs'), exist_ok=True)
        for fn in ('index', 'HEAD'):
            with open(os.path.join(live, '.git', fn), 'w', encoding='utf-8') as f:
                f.write('x')                  # 現在寫 → mtime ＝ 現在
        busy, why = qr.worktree_busy(live)
        ck('C-1 ★剛被動過的 worktree 判為**忙**', busy, why)
        ck('C-2 ★判準③（工作樹 git 狀態）真的是那條命中的', '③' in why, why)

        print('\n══ D. 鎖檔（判準①，權威）' + '═' * 38)
        lock = os.path.join(idle, qr.LOCK_NAME)
        with open(lock, 'w', encoding='utf-8') as f:
            f.write('%d relay test\n' % os.getpid())      # 本進程一定活著
        busy, why = qr.worktree_busy(idle)
        ck('D-1 ★鎖檔內 PID 活著 → 判忙', busy and '①' in why, why)
        with open(lock, 'w', encoding='utf-8') as f:
            f.write('999999 relay test\n')                # 幾乎不可能存在的 PID
        busy, why = qr.worktree_busy(idle)
        ck('D-2 ★殘留鎖（PID 已離場）→ **不**判忙，不會卡死隊列', not busy, why)
        os.remove(lock)

        print('\n══ E. ★紅向對照：把判準換回舊的全機版 → B-1 必紅 ' + '═' * 12)
        # 真的把保護換掉，看斷言會不會紅 —— 不是寫一個一定會紅的 assert。
        orig = qr.worktree_busy

        def legacy_busy(worktree):
            """事故當天的寫法：全機有任何 claude.exe 就判忙。"""
            k, d = qr.count_claude()
            return (k > 0), '（舊判準）全機 %d 顆 claude.exe' % k

        qr.worktree_busy = legacy_busy
        mech = None if qr.worktree_busy is not orig else 'worktree_busy 沒被換掉'
        try:
            busy_bad, why_bad = qr.worktree_busy(idle)
            # 紅向框架:被測程式 = queue_resume.worktree_busy。紅向把它整個換成測試自寫的舊判準並直接呼叫,
            # 原 worktree_busy 一行都沒跑 → 該輪沒有被測程式的觀測值(恆等式)
            print('  (紅向那一輪被測程式 queue_resume.worktree_busy 被呼叫 0 次 —— 整個換成測試自寫的舊判準)')
            v = RF.judge('E 判準換回舊的全機版(測試自寫 legacy_busy)', 'B-1', base_obs, [], mech)
            print('  ' + v.line())
            ck('紅向框架判有效:E 判準換回舊的全機版', v.counted, v.why)
            ck('E-1 ★舊判準下，同一棵閒置 worktree 被判**忙**（＝28/31 被跳過的成因）',
               busy_bad, why_bad)
            ck('E-2 ★★∴ B-1 那條斷言在舊判準下會紅（它真的在守東西）', busy_bad)
        finally:
            qr.worktree_busy = orig
        busy_back, why_back = qr.worktree_busy(idle)
        ck('E-3 ★還原後又回綠（證明 E 的紅是「換回舊判準」造成）', not busy_back, why_back)

        print('\n══ G. ★判準④：工作樹「檔案」被寫過（不是只看 git 狀態）' + '═' * 6)
        # ★這一條是 2026-08-07 複驗當場補的，不是設計時想到的：
        #   當時判準③說「git 1717 秒沒動 → 閒置」，而**實際上正有 session 在編輯這棵樹** ——
        #   它只是連續 28 分鐘都在改檔、沒下任何會動 .git/index 的指令。
        #   ★「沒有 commit」不等於「沒有人在工作」，而編輯期比 commit 期長得多。
        edited = os.path.join(tmp, 'edited_worktree')
        os.makedirs(os.path.join(edited, '.git'), exist_ok=True)
        for fn in ('index', 'HEAD'):                     # git 狀態刻意做成「很久沒動」
            p = os.path.join(edited, '.git', fn)
            with open(p, 'w', encoding='utf-8') as f:
                f.write('x')
            os.utime(p, (old, old))
        src = os.path.join(edited, 'some_source.py')      # 但**工作樹檔案剛被寫**
        with open(src, 'w', encoding='utf-8') as f:
            f.write('# just edited\n')
        busy, why = qr.worktree_busy(edited)
        ck('G-1 ★★git 沒動、但檔案剛被編輯 → 仍判**忙**', busy, why)
        ck('G-2 ★命中的是判準④（不是③）', '④' in why, why)
        os.utime(src, (old, old))                         # 把檔案也調成很久沒動
        busy, why = qr.worktree_busy(edited)
        ck('G-3 ★檔案也放久之後才判閒置（證明 G-1 的忙是那個檔造成）', not busy, why)
        ck('G-4 ★`.git` 與 screenshots 等目錄不列入判準④（否則會永遠判忙）',
           '.git' in qr.SKIP_DIRS and 'screenshots' in qr.SKIP_DIRS,
           '跳過：%s' % ', '.join(sorted(qr.SKIP_DIRS)))

        print('\n══ F. 專案目錄名對應（判準②的前提）' + '═' * 28)
        got = os.path.basename(qr._project_dir_for(r'D:\smartpn-mp-model-wt'))
        ck('F-1 D:\\smartpn-mp-model-wt → D--smartpn-mp-model-wt',
           got == 'D--smartpn-mp-model-wt', got)
        got2 = os.path.basename(qr._project_dir_for(r'C:\Users\jim'))
        ck('F-2 C:\\Users\\jim → C--Users-jim', got2 == 'C--Users-jim', got2)

        print('\n' + '=' * 70)
        print('%s  %d 綠 / %d 紅' % ('[OK]' if NG[0] == 0 else '[X] ', OK[0], NG[0]))
        print('紅向框架:' + RF.summary([v]))
        print('環境：機器 B NB-JIM／python %s／純結構層（未啟動 relay、未碰 DB／埠）'
              % '.'.join(str(x) for x in sys.version_info[:3]))
        return 0 if NG[0] == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
