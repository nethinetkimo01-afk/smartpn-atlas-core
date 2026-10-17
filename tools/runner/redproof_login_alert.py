# -*- coding: utf-8 -*-
r"""紅向：A1-5 登入過期偵測（ORDERS_20260813_0800）。

要證明的三件事，缺一條都會讓這個機制變成裝飾：
  ① 真的過期 → 寫 `_ALERT.txt`、回 4、且看守**從此不再開** session。
  ② 沒過期   → 不寫警報、不擋（否則整天停擺，比不裝還糟）。
  ③ ★對照組：「login expired」這串字出現在**第 10 行**（工單本文就含這串字，
     而 session 會把工單讀進輸出）→ **不得**判成過期。
     沒有這一條，這個機制的失敗形狀是：**自動化被自己的工單關掉**，
     而現場看到的只有「_ALERT.txt 出現了」，完全指不到真因。

★全程用**臨時警報路徑**，不碰資料中心那顆真的 `_ALERT.txt` ——
  紅向自己造出一個真警報、又忘了收，會讓明天一整天不開 session。
"""
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(os.path.dirname(HERE))
GUARD = os.path.join(HERE, 'auto_resume_guard.py')

sys.path.insert(0, HERE)
import auto_resume_guard as G          # noqa: E402  （紅向要直接呼叫 decide）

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


def guard(*args):
    p = subprocess.run([sys.executable, GUARD, *args], cwd=WORK,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=300)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def main():
    print('=' * 92)
    print('紅向：A1-5 登入過期 → 寫 _ALERT.txt ＋ 停止重試')
    print('=' * 92)
    tmp = tempfile.mkdtemp(prefix='a15_')
    alert = os.path.join(tmp, '_ALERT.txt')
    out_ok = os.path.join(tmp, 'ok.txt')
    out_bad = os.path.join(tmp, 'bad.txt')
    out_late = os.path.join(tmp, 'late.txt')

    with open(out_ok, 'w', encoding='utf-8') as f:
        f.write('讀 ORDERS_20260813_0800.md\nA1 開始\n三缺口修中\n')
    with open(out_bad, 'w', encoding='utf-8') as f:
        f.write('Login expired · Please run /login\n')
    with open(out_late, 'w', encoding='utf-8') as f:
        # ★對照組：工單本文（第 10 行才出現那串字）
        f.write('\n'.join(['正常開場 %d' % i for i in range(9)]
                          + ['## A1-5 · ★登入過期：現象是 Login expired',
                             '繼續做事']) + '\n')

    ck('P-0 前提：臨時警報檔一開始不存在（不然下面每條都是假綠）',
       not os.path.exists(alert), alert)

    # ── 綠向：沒過期 ────────────────────────────────────────────────
    rc, out = guard('--check-login', out_ok, '--alert', alert)
    ck('綠向  正常輸出 → rc=0', rc == 0, 'rc=%d' % rc)
    ck('綠向  正常輸出 → **不**寫警報檔', not os.path.exists(alert))
    G_ok = (rc, os.path.exists(alert))

    # ── ★對照組：關鍵字在第 10 行（工單本文）───────────────────────
    rc, out = guard('--check-login', out_late, '--alert', alert)
    ck('對照  「login expired」在第 10 行 → rc=0（不被自己的工單關掉）',
       rc == 0, 'rc=%d' % rc)
    ck('對照  第 10 行命中 → **不**寫警報檔', not os.path.exists(alert))

    # ── 紅向：第 1 行就過期 ─────────────────────────────────────────
    rc, out = guard('--check-login', out_bad, '--alert', alert)
    # 紅向:被測斷言 = 「正常輸出 → rc=0 且不寫警報」;壞輸入 = 第 1 行過期
    _rf('紅向 第 1 行 Login expired', 'no_alert', ('no_alert', G_ok == (0, False), G_ok),
        ('no_alert', (rc, os.path.exists(alert)) == (0, False), (rc, os.path.exists(alert))))
    ck('紅向  ★第 1 行過期 → rc=4（呼叫端據此停止重試）', rc == 4, 'rc=%d' % rc)
    ck('紅向  ★寫出警報檔', os.path.isfile(alert), alert)
    body = open(alert, encoding='utf-8').read() if os.path.isfile(alert) else ''
    ck('紅向  警報內容指名「需要 Jim 執行 /login」',
       '/login' in body and 'Jim' in body, body.split('\n')[0])
    ck('紅向  警報內容講清楚怎麼解除（刪掉本檔）', '刪掉本檔' in body)

    # ── 停止重試：警報在 → decide() 必須回 1，**且理由必須是登入過期** ─────
    #   ★兩件事寫成同一條斷言，不拆開：拆開的第一版「rc==1」在警報檔根本沒生出來
    #     時**照樣綠**（decide 因為「claude 還活著」也回 1）—— 那條綠沒有在測東西。
    rc_d, why = G.decide(os.path.join(tmp, 'no_such_*.flag'),
                         os.path.join(tmp, 'no_quota.marker'), alert=alert)
    ck('紅向  ★警報在 → decide()=1 **且理由是登入過期**（不接受別的理由湊出的 1）',
       rc_d == 1 and '登入過期' in why, 'rc=%d｜%s' % (rc_d, why))

    # ── 解除：刪掉警報 → 恢復 ──────────────────────────────────────
    os.remove(alert)
    rc_d2, why2 = G.decide(os.path.join(tmp, 'no_such_*.flag'),
                           os.path.join(tmp, 'no_quota.marker'), alert=alert)
    ck('還原  刪掉警報 → 不再因登入過期而擋（理由換成別的）',
       '登入過期' not in why2, why2)
    # 紅向:被測斷言 = 「沒有警報 → 不因登入過期而擋」;壞輸入 = 警報檔在
    _rf('紅向 警報在 → decide 擋', 'not_blocked', ('not_blocked', '登入過期' not in why2, (rc_d2, why2)),
        ('not_blocked', '登入過期' not in why, (rc_d, why)))

    # ── 真警報檔沒有被本紅向造出來 ─────────────────────────────────
    ck('收尾  ★資料中心那顆真 `_ALERT.txt` 未被本紅向造出',
       not os.path.isfile(G.ALERT), G.ALERT)

    for p in (out_ok, out_bad, out_late):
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
