# -*- coding: utf-8 -*-
r"""C-033：自動化狀態機的**純判斷**（規格書 18 部十一節）。

★為什麼要單獨有這一支（Jim 2026-08-13 原話）：
  「做到哪改到哪，完全沒有規劃的感覺，動工前沒有進行測試，直到成功才上線，
    等於是造一台車先給消費者開，開出問題再回廠修理。」
  先前的自動化就是**撞到一個補一個**：進程死了才補看門狗、登入過期才補警報、
  搶樹了才補鎖。每一次都對，但每一次都是**上路之後**才知道。
  ∴ 把判斷從 I/O 裡抽出來 —— 抽出來之後，84 種狀況可以在**不開任何 session、
  不碰工作樹**的情況下走完。

★這支**不做任何 I/O**：不呼叫 tasklist、不讀檔、不看時間。
  五個維度由呼叫端量好再餵進來。這是能把 84 種組合跑完的唯一原因 ——
  只要判斷還混在「去量一下現在幾點」裡面，就只能等真的發生才驗得到。

五個維度（18 部 11-1）：
  S 有沒有 session ／ H 心跳 ／ L 鎖 ／ A 警報 ／ O 工單
  2×3×4×2×2 = 96，剪掉「無 session 卻持有鎖」12 種 → **84**
"""

# ── 維度取值（字串常數，不用 bool：bool 讀起來會分不出是哪一個維度）──────
S_NONE, S_ALIVE = 'no_session', 'session_alive'
H_FRESH, H_STALE, H_NOSTATUS = 'hb_fresh', 'hb_stale', 'hb_nostatus'
L_NONE, L_OTHER, L_ORPHAN, L_MINE = 'no_lock', 'lock_other_alive', 'lock_orphan', 'lock_mine'
A_NONE, A_LOGIN = 'no_alert', 'alert_login_expired'
O_NEW, O_NONE = 'orders_new', 'orders_same'

S_ALL = (S_NONE, S_ALIVE)
H_ALL = (H_FRESH, H_STALE, H_NOSTATUS)
L_ALL = (L_NONE, L_OTHER, L_ORPHAN, L_MINE)
A_ALL = (A_NONE, A_LOGIN)
O_ALL = (O_NEW, O_NONE)

# ── resume_loop 的決策 ────────────────────────────────────────────────
R_LAUNCH = 'launch_new'        # 開一個新 session，餵固定開場句
R_PROMPT = 'send_prompt'       # 有人但卡住 → 把開場句送進去解卡
R_NOOP = 'noop'                # 有人且在動 → 不要打擾
R_HOLD = 'hold_alert'          # 登入過期 → 不開（開了一樣過期）

# ── session 自己的決策 ────────────────────────────────────────────────
X_STOP = 'stop'                # 唯一的停止條件：登入過期，只有 Jim 能救
X_MAIN = 'main_line'           # 取得寫入權 → 做主線（可寫工作樹）
# ★★C-037（2026-08-13 實得）：取不到鎖 → 做非工作樹的事，**做完就結束 session**。
#   原本這裡寫「15 分鐘後重試」。那是把 session 當成**常駐迴圈**在寫規格，
#   而它其實是**一問一答**：做完一輪就結束回合等輸入，
#   它**不會自己睡 15 分鐘再醒過來**。實得後果：取不到鎖的 session 停在提示符 30 分鐘。
#   ∴ 通則：**時間性的等待與重試只能寫給 `resume_loop`，不能寫給 session。**
#   由 resume_loop 在鎖釋放後開新的 —— 那一側才真的有迴圈。
X_SIDE_END = 'side_line_then_end'
# ★只為紅向⑦而存在的**錯誤**決策：取不到鎖 → 原地等 15 分鐘再試。
#   它不是一個可選行為，是被 C-037 判定為缺陷的那一個 —— 留著才驗得到「它會被擋掉」。
X_SIDE_WAIT = 'side_line_wait_retry'

SRC_ORDERS = 'from_orders'     # 有新工單 → 照工單做
SRC_NEXT = 'from_next_session'  # 無新工單 → 從 `_next_session.txt` 接續未完項

# ★★政策旗標 —— **預設值就是規格書 18 部 11-2／11-3 的決策表**。
#   它存在的唯一理由是**紅向可以逐項翻掉一條再驗那條檢查會不會轉紅**
#   （「把錯的實作注入回去，對應的檢查必須紅」）。
#   不是給人在正式環境調的旋鈕 —— `assert_policy_default()` 每次跑測試都複驗一次，
#   任何一格被改掉、測試當場中止。
#   ★這樣做的替代方案是「測試自己抄一份錯的實作」，那證不到**真的那一支**；
#     或是 monkeypatch 函式內部，那會隨著重構而安靜失效。
POLICY = {
    # ① 鎖被**活著的別人**持有 → 不做主線（不然兩個 session 同時寫工作樹）
    'other_alive_blocks_main': True,
    # ② 無 session 時，鎖的持有者**必定已死** → 「鎖活著」一律視為遺留鎖
    #    （不然：持有者死了、鎖還在 ⇒ 永遠沒有人來做。中樞自檢抓到的死鎖①）
    'nosession_lock_is_orphan': True,
    # ③ 警報**不擋**「送開場句解卡」
    #    （擋了就是用「卡住了」當作「不准解卡」的理由 —— 今天真的死鎖過）
    'alert_blocks_prompt': False,
    # ④ 遺留鎖可以覆蓋（不然遺留鎖會把寫入權永久鎖死）
    'orphan_lock_reclaimable': True,
    # ⑤ 沒有 STATUS（全新環境）算**閒置**，不算「在動」
    #    （不然第一次上路永遠等不到心跳，看起來像很健康地什麼都不做）
    'nostatus_is_idle': True,
    # ⑥ **無新工單也要開** —— 可能有未完項，從 `_next_session.txt` 接續
    #    （中樞自檢抓到的死鎖②）
    'launch_when_no_new_orders': True,
    # ⑦ C-037：取不到鎖 → 做完非工作樹的事就**結束 session**（不是等 15 分鐘）。
    #    session 是一問一答，不會自己醒；等待與重試只屬於 resume_loop。
    'side_line_ends_session': True,
}
_POLICY_SPEC = dict(POLICY)


def assert_policy_default():
    """複驗政策旗標＝規格書的決策表。★測試每次跑都先問這一句。"""
    bad = {k: (POLICY[k], v) for k, v in _POLICY_SPEC.items() if POLICY[k] != v}
    if bad:
        raise AssertionError('POLICY 與規格書決策表不符（實得, 期望）：%r' % bad)


def valid(s, h, l, a, o):
    """這組五元組是不是**可能發生的狀態**。

    ★「無 session 卻持有鎖（`lock_mine`）」不可能：`lock_mine` 的定義是
      「鎖裡那個 PID ＝ 現在這個 session」。沒有 session 就沒有那個 PID。
      96 − 12 ＝ 84 就是剪掉這 12 種（H×A×O ＝ 3×2×2）。
    """
    return not (s == S_NONE and l == L_MINE)


def decide_resume_loop(s, h, l, a, o):
    """看門狗這一 tick 要做什麼。回 R_* 之一。（18 部 11-2）"""
    if s == S_NONE:
        # ★無 session ⇒ 鎖的持有者必定已死 ⇒ 「鎖活著」在這裡不成立。
        #   `l` 在本分支刻意**不影響決策** —— 記在這裡是為了讓讀的人知道
        #   那不是漏看，是規格：鎖不該擋住「沒有人」這件事被修好。
        if POLICY['nosession_lock_is_orphan'] is False and l == L_OTHER:
            return R_HOLD                      # ←紅向②注入的錯誤實作
        if a == A_LOGIN:
            return R_HOLD                      # 開新的一樣過期，等 Jim /login
        if o == O_NONE and not POLICY['launch_when_no_new_orders']:
            return R_HOLD                      # ←紅向⑥注入的錯誤實作
        return R_LAUNCH                        # ★無新工單也要開（未完項）

    # 有 session：問的不是「活著嗎」，是「**有在動嗎**」
    idle = (h == H_STALE) or (h == H_NOSTATUS and POLICY['nostatus_is_idle'])
    if not idle:
        return R_NOOP
    if a == A_LOGIN and POLICY['alert_blocks_prompt']:
        return R_NOOP                          # ←紅向③注入的錯誤實作
    return R_PROMPT


def decide_session(s, h, l, a, o):
    """session 自己該做什麼。回 (mode, source)。（18 部 11-3）"""
    if a == A_LOGIN:
        return X_STOP, SRC_NEXT if o == O_NONE else SRC_ORDERS
    if l == L_MINE:
        mode = X_MAIN
    elif l == L_NONE:
        mode = X_MAIN
    elif l == L_ORPHAN:
        mode = X_MAIN if POLICY['orphan_lock_reclaimable'] else X_SIDE_END
    else:                                       # L_OTHER
        if not POLICY['other_alive_blocks_main']:
            mode = X_MAIN                       # ←紅向①注入的錯誤實作
        elif POLICY['side_line_ends_session']:
            mode = X_SIDE_END
        else:
            mode = X_SIDE_WAIT                  # ←紅向⑦注入的錯誤實作（會停等）
    return mode, (SRC_NEXT if o == O_NONE else SRC_ORDERS)


def has_wait(mode):
    """這個決策裡有沒有「時間性的等待／重試」。★C-037 要它恆為 False。

    ★判準對準**決策本身**，不是對準註解裡有沒有出現「15 分鐘」這幾個字 ——
      字串判準會懲罰把理由寫清楚的人（C-034 ③）。
    """
    return mode == X_SIDE_WAIT


def all_states():
    """84 組合，順序固定（好對帳、好 diff）。"""
    return [(s, h, l, a, o)
            for s in S_ALL for h in H_ALL for l in L_ALL
            for a in A_ALL for o in O_ALL if valid(s, h, l, a, o)]
