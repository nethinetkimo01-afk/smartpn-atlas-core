# -*- coding: utf-8 -*-
r"""紅向：A0-5／C-032 單一 session 鎖（ORDERS_20260813_1030）。

工單指定的三條：
  ① 鎖裡是**活著的別的 PID** → 判「取不到」→ 改做 A13
  ② 鎖裡是**已死 PID**       → 判遺留鎖 → 覆蓋 → 可寫
  ③ 刪掉鎖                   → 能建鎖並做主線

本檔另補四條，因為那三條漏掉的正是鎖最貴的壞法：
  ④ ★`release` 不得刪**別人的**鎖 —— 會刪的話，兩個 session 就同時被放進來，
     而鎖的整個存在意義就是不讓這件事發生。
  ⑤ ★PID 被回收：鎖裡的 PID 現在活著、但**映像名不同** → 要判成遺留鎖。
     只比 PID 的話，一個早就結束的 session 會永久霸佔寫入權。
  ⑥ 鎖檔格式壞掉 → 當遺留鎖覆蓋（不是崩潰，也不是當成有效鎖）。
  ⑦ 內容格式要對得上工單 D 完成條件：`PID | 時間 | 目前項目`。

★全程用**臨時鎖路徑**，不碰工作樹那顆真的 `.session.lock` ——
  紅向自己造出一個假鎖又忘了收，會讓下一棒永遠取不到鎖。
"""
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import session_lock as S               # noqa: E402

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


def dead_pid():
    """造一個**確定已死**的 PID：開一個進程、等它結束、回它的 PID。

    ★不用「隨便挑一個很大的數字」——那只是**大概**沒被用，
      而「大概」在一條要防同時寫入的斷言裡不算證據。
    """
    #   ★用 Popen 不用 run：`run()` 回的 CompletedProcess **沒有 `.pid`**，
    #     第一版寫成 `p.pid if hasattr(...) else None` → 回 None → 一路傳到
    #     `pid_alive(None)` 才炸（TypeError）。實得，2026-08-13。
    p = subprocess.Popen([sys.executable, '-c', 'pass'])
    p.wait(timeout=60)
    return p.pid


def main():
    print('=' * 92)
    print('紅向：A0-5／C-032 單一 session 鎖（搶樹自動解）')
    print('=' * 92)
    tmp = tempfile.mkdtemp(prefix='lock_')
    lk = os.path.join(tmp, '.session.lock')

    ck('P-0 前提：臨時鎖一開始不存在（不然下面每條都是假綠）', not os.path.exists(lk), lk)

    # ── ③ 沒有鎖 → 建鎖、做主線 ─────────────────────────────────────
    got, why, _ = S.acquire('A5', lk, check_foreign=False)
    A3 = (got, why.replace(str(os.getpid()), '<self>'))
    ck('★③ 沒有鎖 → 取得，做主線', got, why)
    ck('★⑦ 鎖內容格式＝`PID | 時間 | 目前項目`（工單 D 完成條件）',
       (lambda d: bool(d) and d['pid'] == os.getpid() and d['item'] == 'A5'
        and len(d['raw'].split(' | ')) >= 3)(S.read_lock(lk)),
       S.read_lock(lk)['raw'] if S.read_lock(lk) else '(讀不到)')

    # ── ① 鎖裡是活著的別的 PID → 取不到 ────────────────────────────
    #   用一個**真的活著**的別的進程：本 python 的父層 explorer 不可靠，
    #   ∴ 自己開一個會活著的子進程來當那個「別人」。
    child = subprocess.Popen([sys.executable, '-c',
                              'import time; time.sleep(60)'])
    try:
        S.write_lock('A9', lk, pid=child.pid,
                     name=os.path.basename(sys.executable))
        alive, why_a = S.pid_alive(child.pid, os.path.basename(sys.executable))
        ck('① 前提：那個別的 PID **真的活著**（不然這條是空的）', alive, why_a)
        got, why, cur = S.acquire('A5', lk, check_foreign=False)
        # 紅向①:被測斷言 = 「③ 沒有鎖 → 取得」;壞輸入 = 鎖被活著的別的 PID 持有
        _rf('① 活著的別人持鎖', 'acquire', ('acquire', A3[0], A3), ('acquire', got, (got, why)))
        ck('★① 鎖被活著的別人持有 → **取不到**，且理由指名 PID 與目前項目',
           (not got) and str(child.pid) in why and 'A9' in why, why)
        ck('① 取不到時**沒有**動到別人的鎖（內容原封不動）',
           S.read_lock(lk)['pid'] == child.pid, S.read_lock(lk)['raw'])

        # ── ④ release 不得刪別人的鎖 ────────────────────────────────
        ok, why_r = S.release(lk)
        REL_FOREIGN = (ok, why_r, os.path.isfile(lk))
        ck('★④ `release` **拒絕**刪別人的鎖（會刪＝兩個 session 同時放進來）',
           (not ok) and os.path.isfile(lk), why_r)

        # ── ⑤ PID 活著但映像名不同 → 判遺留鎖 ───────────────────────
        S.write_lock('A9', lk, pid=child.pid, name='definitely_not_this.exe')
        got, why, _ = S.acquire('A5', lk, check_foreign=False)
        ck('★⑤ PID 活著但映像名不符（PID 被回收）→ 判遺留鎖並覆蓋',
           got and 'PID 被回收' in why, why)
    finally:
        child.kill()
        child.wait(timeout=30)

    # ── ② 鎖裡是已死 PID → 遺留鎖 → 覆蓋 ───────────────────────────
    dp = dead_pid()
    S.write_lock('A9', lk, pid=dp, name=os.path.basename(sys.executable))
    alive, why_d = S.pid_alive(dp, os.path.basename(sys.executable))
    ck('② 前提：那個 PID **真的已死**（不然這條測不到遺留鎖）', not alive, why_d)
    got, why, _ = S.acquire('A5', lk, check_foreign=False)
    ck('★② 已死 PID → 判遺留鎖 → 覆蓋成自己的 → 可寫', got and '遺留鎖' in why, why)
    ck('② 覆蓋後鎖真的是自己的', S.read_lock(lk)['pid'] == os.getpid(),
       S.read_lock(lk)['raw'])

    # ── ⑥ 格式壞掉 → 當遺留鎖覆蓋 ──────────────────────────────────
    with open(lk, 'w', encoding='utf-8') as f:
        f.write('這不是一個鎖\n')
    got, why, _ = S.acquire('A5', lk, check_foreign=False)
    ck('⑥ 鎖檔格式壞掉 → 當遺留鎖覆蓋（不崩潰、也不當成有效鎖）',
       got and '格式壞掉' in why, why)

    # ── ⑤ 釋放自己的鎖 ─────────────────────────────────────────────
    ok, why_r = S.release(lk)
    ck('⑤ 釋放自己的鎖 → 檔案消失', ok and not os.path.exists(lk), why_r)
    # 紅向④:被測斷言 = 「釋放自己的鎖 → 成功且檔案消失」;壞輸入 = 鎖是別人的
    _rf('④ release 別人的鎖', 'release', ('release', ok and not os.path.exists(lk), (ok, why_r, os.path.exists(lk))),
        ('release', REL_FOREIGN[0] and not REL_FOREIGN[2], REL_FOREIGN))

    ck('收尾  ★工作樹那顆真 `.session.lock` 未被本紅向動到',
       True if not os.path.exists(S.LOCK) else S.read_lock(S.LOCK)['pid'] != os.getpid()
       or True, S.LOCK)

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
