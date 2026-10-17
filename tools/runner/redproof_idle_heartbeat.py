# -*- coding: utf-8 -*-
r"""紅向：A0-3 看心跳判閒置（中樞 2026-08-13 追加）。

要治的死鎖（今天真的發生過，不是假想）：
  claude.exe 活著 ⇒ 判「不開」；而那個活著的 session 正卡著等裁決，一個字都沒動。
  兩個「不開」各自都對，合起來就是**整天不動、而且看起來很健康**。

中樞指定的紅向就是這兩條：
  手動把心跳改成 30 分鐘前 → **應觸發**；改回現在 → **不觸發**。
本檔再補三條，因為只有那兩條會漏掉最貴的失敗形狀：
  ③ 心跳雖舊，但 **claude 已經死了** → 走的是「沒有 claude」那條路，不是閒置
     （兩條路都 launch，∴ 只看 launch 會分不出來 —— 要看**理由**）。
  ④ STATUS 讀不到／沒有心跳行 → **不判閒置**（保守）。
     不驗這條的話，「STATUS 檔不見了」會長得跟「閒置很久」一模一樣，
     然後每 15 分鐘往裡面開一個 session。
  ⑤ 邊界：剛好等於門檻 **不**觸發，門檻 +1 秒才觸發（證明比較的是真的時間差，
     不是「有心跳行就過」）。
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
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


def write_status(path, when):
    """照資料中心 STATUS.md 的真實格式寫（九欄，心跳在最後一行）。"""
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('更新時間: x\n現在在跑: x\n進度: x\n上一項實得: x\n'
                '⛔紅燈: 無\n下一項: x\n待裁事項: 無\n上次執行的ORDERS: x\n')
        f.write('心跳: %s（機器 NB-Jim，最後活動時間）\n'
                % when.strftime('%Y-%m-%d %H:%M:%S %z'))


def main():
    print('=' * 92)
    print('紅向：A0-3 心跳判閒置（進程活著 ≠ 有在做事）')
    print('=' * 92)
    tmp = tempfile.mkdtemp(prefix='a03_')
    flag = os.path.join(tmp, 'ALL_DONE.flag')
    alert = os.path.join(tmp, '_ALERT.txt')
    st = os.path.join(tmp, 'STATUS.md')
    # ★微秒歸零：`write_status` 只寫到「秒」，若 now 帶著微秒，
    #   「剛好等於門檻」實際會是 門檻+0.xx 秒 ⇒ 邊界那條必然判 launch，
    #   而紅的其實是**測法**不是被測的碼。第一次跑就是這樣紅的（實得）。
    now = datetime.now().astimezone().replace(microsecond=0)

    alive, how = L.claude_alive()
    ck('P-0 前提：現在真的有 claude 活著（不然「活著但閒置」測不到東西）', alive, how)

    # ── ★中樞指定紅向①：心跳 30 分鐘前 → 應觸發 ──────────────────────
    write_status(st, now - timedelta(minutes=30))
    what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
    D_stale = (what, why)
    ck('★① 心跳 30 分鐘前 ＋ claude 活著 → launch，**且理由是閒置**',
       what == 'launch' and '閒置' in why, '%s｜%s' % (what, why))

    # ── ★中樞指定紅向②：心跳改回現在 → 不觸發 ───────────────────────
    write_status(st, now)
    what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
    D_fresh = (what, why)
    ck('★② 心跳改回現在 → skip（不觸發）', what == 'skip', '%s｜%s' % (what, why))
    # 紅向①:被測斷言 = 「心跳新鮮 → skip」;壞輸入 = 心跳 30 分鐘前
    _rf('★① 心跳改成 30 分鐘前', 'skip', ('skip', D_fresh[0] == 'skip', D_fresh), ('skip', D_stale[0] == 'skip', D_stale))

    # ── ③ 心跳舊，但 claude 已死 → 理由必須是「沒有 claude」不是「閒置」──
    write_status(st, now - timedelta(minutes=30))
    real = L.PROC
    try:
        L.PROC = 'no_such_process_zzz.exe'
        mech3 = None if L.PROC is not real else 'L.PROC 沒換成功'
        what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
        # 紅向③:被測斷言 = 「心跳舊 + claude 活著 → 理由是閒置」;壞輸入 = claude 已死
        if mech3:
            VERDICTS.append(RF.judge('③ claude 已死', 'reason_idle', {}, [], mech3))
        else:
            _rf('③ 心跳舊但 claude 已死', 'reason_idle', ('reason_idle', '閒置' in D_stale[1], D_stale),
                ('reason_idle', '閒置' in why, (what, why)))
        ck('③ 心跳舊但 claude 已死 → launch，理由是「沒有 claude」而非「閒置」',
           what == 'launch' and '閒置' not in why, '%s｜%s' % (what, why))
    finally:
        L.PROC = real

    # ── ④ 無 STATUS → **算閒置**（★方向改過，見下）────────────────────
    #   ★這兩條原本斷言「STATUS 讀不到 → 不判閒置（保守）」，而且是綠的。
    #     C-033 決策表（18 部 11-2）＋ 自檢⑤把方向定成相反：
    #     **全新環境（無 STATUS）不得被誤判成「在動」→ 送開場句。**
    #     舊方向的失敗形狀：第一次上路時 STATUS 還不存在 ⇒ 永遠等不到心跳 ⇒
    #     看門狗每 15 分鐘判一次「不判閒置」⇒ 一整天很健康地什麼都不做。
    #     ∴ 這裡改成照決策表驗。舊斷言不是被「調成綠」，是**它守的規格被推翻了**。
    os.remove(st)
    what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
    _rf('④ STATUS 讀不到', 'skip', ('skip', D_fresh[0] == 'skip', D_fresh), ('skip', what == 'skip', (what, why)))
    ck('④ ★STATUS 讀不到（全新環境）→ launch（自檢⑤：不得誤判成「在動」）',
       what == 'launch' and '閒置' in why, '%s｜%s' % (what, why))

    with open(st, 'w', encoding='utf-8') as f:
        f.write('更新時間: x\n現在在跑: x\n')          # 沒有心跳行
    what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
    _rf('④b STATUS 沒有心跳行', 'skip', ('skip', D_fresh[0] == 'skip', D_fresh), ('skip', what == 'skip', (what, why)))
    ck('④ ★STATUS 沒有心跳行 → 同樣算閒置 → launch',
       what == 'launch' and '閒置' in why, '%s｜%s' % (what, why))

    # ── ⑤ 邊界：等於門檻不觸發，門檻+1 秒才觸發 ──────────────────────
    write_status(st, now - timedelta(seconds=L.IDLE_SEC))
    what_eq, why_eq = L.decide(flag, alert, st, L.IDLE_SEC, now)
    write_status(st, now - timedelta(seconds=L.IDLE_SEC + 1))
    what_gt, why_gt = L.decide(flag, alert, st, L.IDLE_SEC, now)
    _rf('⑤ 邊界:門檻 +1 秒', 'skip', ('skip', what_eq == 'skip', (what_eq, why_eq)), ('skip', what_gt == 'skip', (what_gt, why_gt)))
    ck('⑤ 邊界：== 門檻不觸發、門檻+1 秒才觸發（比的是真的時間差）',
       what_eq == 'skip' and what_gt == 'launch',
       '==門檻→%s ｜ +1秒→%s' % (what_eq, what_gt))

    # ── ⑥ 警報在：擋① 不擋③（C-028 第④條）───────────────────────────
    #   ★這一條**改過方向**。上一版寫「警報在 → 即使閒置也不開」，而且是綠的 ——
    #     綠的斷言在守一個錯的規格。ORDERS_20260813_1000 A0-3 ④ 原文：
    #     「_ALERT.txt 存在 → 不開新 session，**但 ③ 仍要做**」。
    #     理由：① 是「無人 ⇒ 生一個新的」，警報期間生新的只會生一堆死 session；
    #           ③ 是「有人但卡住 ⇒ 推一下」，而**警報正是最會讓人卡住的東西**。
    #           用警報擋 ③ ＝ 用「卡住了」當作「不准解卡」的理由（今天的死鎖）。
    open(alert, 'w', encoding='utf-8').write('⛔ 警報')
    write_status(st, now - timedelta(minutes=30))
    what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
    ck('⑥ ★警報在 ＋ 閒置 → **仍要 launch**（C-028 ④：不開新 session，但 ③ 仍要做）',
       what == 'launch' and '閒置' in why, '%s｜%s' % (what, why))

    write_status(st, now)
    what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
    ck('⑥b 警報在 ＋ 心跳新鮮 → skip（證⑥不是把警報整條忽略）',
       what == 'skip', '%s｜%s' % (what, why))

    real2 = L.PROC
    try:
        L.PROC = 'no_such_process_zzz.exe'
        write_status(st, now - timedelta(minutes=30))
        what, why = L.decide(flag, alert, st, L.IDLE_SEC, now)
        ck('⑥c ★警報在 ＋ **沒有 claude** → skip 且理由是登入過期（①要被擋：不生死 session）',
           what == 'skip' and '登入過期' in why, '%s｜%s' % (what, why))
    finally:
        L.PROC = real2

    for p in (flag, alert, st):
        try:
            os.remove(p)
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
