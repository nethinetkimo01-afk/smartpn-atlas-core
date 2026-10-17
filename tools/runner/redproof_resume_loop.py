# -*- coding: utf-8 -*-
r"""紅向：A0 看門狗**不會重複開 session**（ORDERS_20260813_0900）。

★這條紅向是被真實缺陷逼出來的，不是補文件：
  第一版 `_auto\resume.bat` 把同一個迴圈寫在 cmd 裡，`tasklist | findstr
  claude.exe` 那道防重開的檢查**整段沒有執行**（`@echo on` 追出來的實跡），
  於是 claude 活著它照樣開了第二個 session。**沒有錯誤訊息、rc 正常。**
  ∴ 這裡要證的不是「有寫這段程式」，是「**它真的擋得住**」。

四種情境各驗一次；每一條都要能單獨判紅：
  ① claude 活著            → 不開
  ② ALL_DONE.flag 在       → 收工
  ③ _ALERT.txt 在（登入過期）→ 不開，**且理由必須是登入過期**（不接受別的理由湊出的「不開」）
  ④ 什麼都沒有 ＋ 沒有 claude → **要開**（否則整天不會動，比誤開更難發現）
"""
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import resume_loop as L                # noqa: E402

R = []
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import redframe as RF                  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []


def _rf(name, target, base_row, red_row):
    """壞輸入式紅向:觀測值 = 被測函式對好輸入(base)與壞輸入(red)的實際輸出。"""
    VERDICTS.append(RF.judge(name, target, RF.observations([base_row]), [red_row]))




def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def main():
    print('=' * 92)
    print('紅向：A0 看門狗不重複開 session')
    print('=' * 92)
    tmp = tempfile.mkdtemp(prefix='a0_')
    flag = os.path.join(tmp, 'ALL_DONE.flag')
    alert = os.path.join(tmp, '_ALERT.txt')
    # ★E2 修理(2026-10-17):decide() 第三個維度是心跳(STATUS.md 的「心跳:」行,門檻 20 分)。
    #   本檔原本沒傳 status ⇒ 讀的是資料中心那份真 STATUS.md:心跳 20 分沒更新就判「閒置 → 該開」,
    #   ①③⑤⑥ 與兩個紅向的被測斷言 skip 在正向就紅(框架判無效)—— 結果取決於別人多久沒寫 STATUS,不是被測行為。
    #   ⇒ 在暫存區自己造一份帶【現在】心跳的 STATUS,所有 decide() 與 ⑥ 的 --status 都指它(不讀不寫資料中心)。
    from datetime import datetime as _dt
    status = os.path.join(tmp, 'STATUS.md')
    with open(status, 'w', encoding='utf-8') as _f:
        _f.write('心跳: %s\n' % _dt.now().astimezone().strftime('%Y-%m-%d %H:%M:%S%z'))

    # ── 前提：現在**真的**有 claude 活著（不然情境①是空的）────────────
    alive, how = L.claude_alive()
    ck('P-0 前提：現在真的有 claude 活著（不然情境①測不到東西）', alive, how)

    # ① claude 活著 → 不開
    what, why = L.decide(flag, alert, status)
    D1 = (what, why)
    ck('① claude 活著 → 不開（skip），理由指名 claude 還活著',
       what == 'skip' and 'claude 還活著' in why, '%s｜%s' % (what, why))

    # ② ALL_DONE.flag → 收工（優先於一切）
    open(flag, 'w').close()
    what, why = L.decide(flag, alert, status)
    ck('② ALL_DONE.flag 在 → stop（收工）', what == 'stop', '%s｜%s' % (what, why))
    # 紅向②:被測斷言 = 「① claude 活著 → skip」;壞輸入 = ALL_DONE.flag 在
    _rf('② ALL_DONE.flag 在', 'skip', ('skip', D1[0] == 'skip', D1), ('skip', what == 'skip', (what, why)))
    os.remove(flag)

    # ③ _ALERT.txt（登入過期）
    #   ★這一條**改過**：C-033 決策表把警報的效力縮到「**只擋開新 session**」。
    #     有 session 且心跳新鮮時，決策是 R_NOOP（不動），理由本來就該是
    #     「還活著且心跳新鮮」而不是「登入過期」——
    #     舊版斷言要求理由必須是登入過期，那是把警報寫成一票否決，
    #     而一票否決正是今天死鎖的成因（自檢③）。
    #   ∴ 分成兩條驗：**沒有 claude 時**警報才是不開的理由（⑥c 已驗），
    #     **有 claude 且在動時**警報不該改變任何事。
    open(alert, 'w', encoding='utf-8').write('⛔ 登入過期')
    what, why = L.decide(flag, alert, status)
    ck('③ 警報在 ＋ claude 活著且在動 → skip（警報不改變「不打擾」這件事）',
       what == 'skip', '%s｜%s' % (what, why))
    os.remove(alert)

    # ④ 沒 flag、沒 alert、沒 claude → 要開
    #    ★用一個**不存在的進程名**把 claude_alive() 打成 False：
    #      這是唯一能在「本 session 正活著」的情況下測到「該開」的辦法。
    #      不做這一條的話，「永遠不開」也會全綠 —— 而那正是最貴的失敗
    #      （整天不會動，而且看起來很安全）。
    real = L.PROC
    try:
        L.PROC = 'no_such_process_zzz.exe'
        alive2, how2 = L.claude_alive()
        ck('④ 前提：已成功造出「沒有 claude」的狀態', not alive2, how2)
        what, why = L.decide(flag, alert, status)
        if L.PROC is real:
            VERDICTS.append(RF.judge('④ 沒有 claude', 'skip', {}, [], 'L.PROC 沒換成功'))
        else:
            _rf('④ 沒 flag/沒 alert/沒 claude', 'skip', ('skip', D1[0] == 'skip', D1), ('skip', what == 'skip', (what, why)))
        ck('④ ★沒 flag／沒 alert／沒 claude → launch（該開）',
           what == 'launch', '%s｜%s' % (what, why))
    finally:
        L.PROC = real

    # ⑤ 還原後必須回到「不開」——證明上一條不是把判斷改成永遠 launch
    what, why = L.decide(flag, alert, status)
    ck('⑤ 還原進程名 → 又回到不開（證④不是把它調成恆 launch）',
       what == 'skip', '%s｜%s' % (what, why))

    # ⑥ --dry-run 走完整迴圈一次，不真的開 session
    p = subprocess.run([sys.executable, os.path.join(HERE, 'resume_loop.py'),
                        '--max-ticks', '1', '--interval', '1', '--dry-run',
                        '--log', os.path.join(tmp, 'r.log'),
                        '--flag', flag, '--alert', alert, '--status', status,
                        '--out', os.path.join(tmp, 'out.txt')],
                       cwd=WORK, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=300)
    out = p.stdout.decode('utf-8', 'replace')
    ck('⑥ 整支跑得起來（--max-ticks 1 --dry-run）rc=0', p.returncode == 0,
       'rc=%d' % p.returncode)
    ck('⑥ 有留下 TICK 日誌行', 'TICK 1' in out,
       [l for l in out.split('\n') if 'TICK' in l][:1])
    ck('⑥ ★本輪沒有真的開 session（claude 活著 ⇒ 應為不開）',
       'claude 還活著' in out, [l for l in out.split('\n') if 'TICK' in l][:1])

    for f in (flag, alert, os.path.join(tmp, 'r.log'), status, os.path.join(tmp, 'out.txt')):
        try:
            os.remove(f)
        except OSError:
            pass
    try:
        os.rmdir(tmp)
    except OSError:
        pass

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
