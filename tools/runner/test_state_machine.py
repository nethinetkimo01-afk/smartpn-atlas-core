# -*- coding: utf-8 -*-
r"""B1／C-033：84 組合注入測試 ＋ 自檢七項 ＋ 七項紅向（規格書 18 部十一節）。

**不開任何 session、不碰工作樹、不呼叫 tasklist、不讀時間。**
判斷已抽成純函式（`state_machine.py`），這裡直接餵五個維度進去。

跑法：python tools/runner/test_state_machine.py
期望：`84 組合  通過 84  失敗 0` ＋ 自檢七項全綠 ＋ 七項紅向都轉紅過。

★七項紅向為什麼非跑不可：84 個綠**本身不構成證據**。
  一個「永遠回同一個決策」的實作也能讓某些檢查全綠。
  逐項把錯的實作注入回去、看對應的檢查**真的轉紅**，才證明那條檢查在測東西。
  （TEST_DOCTRINE：斷言若從未紅過，它可能根本沒在測東西。）
"""
import sys
import os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import state_machine as M              # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import redframe as RF                  # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


# ══ 期望決策表（18 部 11-2／11-3 照抄，**與實作分開寫**）═════════════════
#   ★這裡刻意重寫一遍規格，而不是呼叫實作再比對自己 ——
#     拿實作去驗實作永遠會過。兩邊都照規格寫，對不上就是有一邊錯了。
def want_resume_loop(s, h, l, a, o):
    if s == M.S_NONE:
        return M.R_HOLD if a == M.A_LOGIN else M.R_LAUNCH
    if h == M.H_FRESH:
        return M.R_NOOP
    return M.R_PROMPT                  # 心跳 >20 或 無 STATUS ＝ 閒置；警報不擋


def want_session(s, h, l, a, o):
    src = M.SRC_NEXT if o == M.O_NONE else M.SRC_ORDERS
    if a == M.A_LOGIN:
        return M.X_STOP, src
    if l == M.L_OTHER:
        # ★C-037：取不到鎖 → 做非工作樹的事，**做完就結束 session**，不等 15 分鐘。
        #   session 是一問一答，不會自己醒；等待與重試只屬於 resume_loop。
        return M.X_SIDE_END, src
    return M.X_MAIN, src               # 無鎖／遺留／自己的 → 取鎖做主線


def run_84():
    """回 (通過數, 失敗清單)。"""
    ok, bad = 0, []
    for st in M.all_states():
        gr, gs = M.decide_resume_loop(*st), M.decide_session(*st)
        wr, ws = want_resume_loop(*st), want_session(*st)
        if gr == wr and gs == ws:
            ok += 1
        else:
            bad.append((st, (gr, gs), (wr, ws)))
    return ok, bad


# ══ 自檢七項（18 部 11-4）═══════════════════════════════════════════════
def check1():
    """①會不會兩個 session 同時寫工作樹：做主線的鎖狀態只有 無鎖/遺留/自己的。"""
    bad = [st for st in M.all_states()
           if M.decide_session(*st)[0] == M.X_MAIN and st[2] == M.L_OTHER]
    return not bad, '「鎖活著(別人)」卻做主線的組合：%d 種%s' % (
        len(bad), ('，例：%r' % (bad[0],)) if bad else '')


def check2():
    """②無 session 時不開的唯一理由是登入過期。"""
    bad = [st for st in M.all_states()
           if st[0] == M.S_NONE and M.decide_resume_loop(*st) != M.R_LAUNCH
           and st[3] != M.A_LOGIN]
    return not bad, '無 session 卻不開、且理由不是登入過期：%d 種%s' % (
        len(bad), ('，例：%r' % (bad[0],)) if bad else '')


def check3():
    """③警報會不會擋到解卡：警報+閒置的組合全部送開場句。"""
    subj = [st for st in M.all_states()
            if st[0] == M.S_ALIVE and st[3] == M.A_LOGIN
            and st[1] in (M.H_STALE, M.H_NOSTATUS)]
    bad = [st for st in subj if M.decide_resume_loop(*st) != M.R_PROMPT]
    return (bool(subj) and not bad), '警報+閒置 %d 種，未送開場句 %d 種' % (
        len(subj), len(bad))


def check4():
    """④遺留鎖會不會卡死：全部取鎖做主線。"""
    subj = [st for st in M.all_states()
            if st[2] == M.L_ORPHAN and st[3] != M.A_LOGIN]
    bad = [st for st in subj if M.decide_session(*st)[0] != M.X_MAIN]
    return (bool(subj) and not bad), '遺留鎖 %d 種（排除登入過期），未做主線 %d 種' % (
        len(subj), len(bad))


def check5():
    """⑤全新環境（無 STATUS）會不會被誤判成「在動」：全部送開場句。"""
    subj = [st for st in M.all_states()
            if st[0] == M.S_ALIVE and st[1] == M.H_NOSTATUS]
    bad = [st for st in subj if M.decide_resume_loop(*st) != M.R_PROMPT]
    return (bool(subj) and not bad), '無 STATUS %d 種，被當成「在動」%d 種' % (
        len(subj), len(bad))


def check6():
    """⑥無新工單時未完項會不會永遠不做：仍會開，且從 _next_session 接續。"""
    subj = [st for st in M.all_states()
            if st[0] == M.S_NONE and st[4] == M.O_NONE and st[3] != M.A_LOGIN]
    bad = [st for st in subj if M.decide_resume_loop(*st) != M.R_LAUNCH]
    src_bad = [st for st in M.all_states()
               if st[4] == M.O_NONE and M.decide_session(*st)[1] != M.SRC_NEXT]
    return (bool(subj) and not bad and not src_bad), \
        '無新工單+無 session %d 種，不開 %d 種；接續來源不是 _next_session %d 種' % (
            len(subj), len(bad), len(src_bad))


def check7():
    """⑦C-037：任何決策都不得含「時間性的等待／重試」（那只屬於 resume_loop）。"""
    bad = [st for st in M.all_states() if M.has_wait(M.decide_session(*st)[0])]
    side = [st for st in M.all_states()
            if M.decide_session(*st)[0] == M.X_SIDE_END]
    return (bool(side) and not bad),         '取不到鎖 %d 種 → 全部「做完就結束 session」；含等待/重試的 %d 種' % (
            len(side), len(bad))


CHECKS = [('①兩個 session 同時寫工作樹', check1),
          ('②無 session 時無故不開', check2),
          ('③警報擋到解卡', check3),
          ('④遺留鎖卡死', check4),
          ('⑤全新環境被誤判成在動', check5),
          ('⑥無新工單時未完項永遠不做', check6),
          ('⑦session 自我排程等待', check7)]

# 紅向：注入哪一格錯誤實作 → 哪一項檢查必須轉紅
MUTANTS = [('other_alive_blocks_main', False, 0,
            '把「鎖活著(別人)→不做主線」改成「照做主線」'),
           ('nosession_lock_is_orphan', False, 1,
            '把「無 session+鎖活著→視為遺留」改回「不開新」'),
           ('alert_blocks_prompt', True, 2, '把「警報擋送開場句」加回去'),
           ('orphan_lock_reclaimable', False, 3, '把「遺留鎖→不可覆蓋」加回去'),
           ('nostatus_is_idle', False, 4, '把「無 STATUS→當作心跳正常」加回去'),
           ('launch_when_no_new_orders', False, 5, '把「無新工單→不開新」加回去'),
           ('side_line_ends_session', False, 6,
            '把「取不到鎖→等 15 分鐘再重試」加回去（C-037 判定的缺陷）')]


def main():
    print('=' * 92)
    print('B1／C-033 自動化狀態機：84 組合 ＋ 自檢七項 ＋ 七項紅向')
    print('（不開 session、不碰工作樹、不呼叫 tasklist、不讀時間）')
    print('=' * 92)

    M.assert_policy_default()
    states = M.all_states()
    ck('P-0 前提：組合數＝84（96 − 「無 session 卻持有鎖」12）',
       len(states) == 84, '實得 %d 種' % len(states))
    ck('P-1 前提：被剪掉的 12 種真的是「無 session 卻持有鎖」',
       len([1 for s in M.S_ALL for h in M.H_ALL for l in M.L_ALL
            for a in M.A_ALL for o in M.O_ALL
            if not M.valid(s, h, l, a, o)]) == 12,
       '剪掉 %d 種' % (2 * 3 * 4 * 2 * 2 - len(states)))

    ok, bad = run_84()
    print('\n%d 組合  通過 %d  失敗 %d' % (len(states), ok, len(bad)))
    for st, got, want in bad[:8]:
        print('  ✗ %r\n      實得 %r\n      期望 %r' % (st, got, want))
    ck('★84 組合全部符合規格書 11-2／11-3 的決策表', not bad,
       '通過 %d／%d' % (ok, len(states)))

    print('\n── 自檢七項（18 部 11-4）──')
    base = []
    pos_rows = []
    for i, (name, fn) in enumerate(CHECKS):
        good, detail = fn()
        base.append(good)
        pos_rows.append((i, good, detail))
        ck('自檢%s' % name, good, detail)
    base_obs = RF.observations(pos_rows)

    print('\n── 七項紅向（證明那些綠不是恆綠）──')
    for key, val, idx, desc in MUTANTS:
        name, fn = CHECKS[idx]
        old = M.POLICY[key]
        mech, red_rows = None, []
        M.POLICY[key] = val
        try:
            # 機制層:旗標真的換成注入值、且與原值不同,否則破壞沒下成功
            if M.POLICY.get(key) != val or val == old:
                raise RF.RedInvalid('POLICY[%r] 注入沒生效(原 %r、注入 %r、現 %r)' % (key, old, val, M.POLICY.get(key)))
            g_, d_ = fn()
            red_rows.append((idx, g_, d_))
            turned_red = not g_
            n_ok, n_bad = run_84()
        except RF.RedInvalid as ex:
            mech, turned_red, n_ok = str(ex), False, -1
        finally:
            M.POLICY[key] = old
        restored = fn()[0]
        v = RF.judge('紅向 ' + desc, idx, base_obs, red_rows, mech)
        VERDICTS.append(v); print('  ' + v.line())
        ck('紅向 %s → 自檢%s **必須轉紅**' % (desc, name[:3]),
           turned_red and v.counted, '注入後該檢查=%s；84 組合同時掉到 %d 通過；框架判 %s'
           % ('紅' if turned_red else '★仍綠', n_ok, v.state))
        ck('紅向 還原後自檢%s 回綠（證明不是被我改壞了）' % name[:3], restored)

    M.assert_policy_default()
    ck('收尾 政策旗標已還原＝規格書決策表（紅向沒有留下殘留）', True)

    g = sum(1 for _, ok_ in R if ok_)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 組合  通過 %d  失敗 %d' % (len(states), ok, len(bad)))
    print('自檢七項：%s' % ('①②③④⑤⑥⑦ 全綠' if all(base)
                          else '；'.join('%s=%s' % (CHECKS[i][0][:3],
                                                    '綠' if b else '紅')
                                        for i, b in enumerate(base))))
    print('斷言 %d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok_ in R:
        if not ok_:
            print('  紅 - %s' % n)
    print('紅向框架:' + RF.summary(VERDICTS))
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
