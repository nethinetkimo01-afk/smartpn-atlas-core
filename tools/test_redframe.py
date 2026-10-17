# -*- coding: utf-8 -*-
"""紅向框架 tools/redframe.py 自己的驗收(第十六項第 1 件)。純函式,秒級。
  F1 機制層:錨點 0 處 / 2 處 / 替換後沒變 → RedInvalid;恰好 1 處 → 換成功
  F2 重演下午 R8 第一版:破壞拿掉一行、下一行照樣回「-」→ 被測觀測值與正向相同 → 判【無效】(不計入通過)
  F3 重演上午 preflight 第 7 項:錨點不唯一 → 判【無效】
  F4 被測斷言碰巧因中斷沒跑到 → 判無效;觀測值變了且翻紅 → 有效;觀測值變了但仍過 → 沒紅
紅向(對框架本身):R1 拿掉「觀測值相同 → 無效」那一道 → F2 翻紅(R8 第一版會被當成有效)
用法:python tools/test_redframe.py
"""
import os, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redframe as RF   # noqa: E402


def run():
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, bool(ok), got))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))

    errs = []
    for t, a in (('abc', 'x'), ('aXbX', 'X')):
        try:
            RF.replace_once(t, a, 'y'); errs.append(None)
        except RF.RedInvalid as ex:
            errs.append(str(ex))
    try:
        RF.replace_once('abc', 'b', 'b'); errs.append(None)
    except RF.RedInvalid as ex:
        errs.append(str(ex))
    ok1 = RF.replace_once('abc', 'b', 'Z') == 'aZc'
    ck('F1', '機制層:0 處 / 2 處 / 換了沒變 都丟 RedInvalid;恰好 1 處換成功', all(errs) and ok1, (errs, ok1))

    # F2:正向 K8 觀測值 = ('-','-');R8 第一版破壞後畫面仍是 ('-','-'),K8 照樣過
    pos = [('K7', True, 728043), ('K8', True, {'品包': ['-', '-'], '副總室': ['-', '-']})]
    red_v1 = [('K7', True, 728043), ('K8', True, {'品包': ['-', '-'], '副總室': ['-', '-']})]
    red_v2 = [('K7', True, 728043), ('K8', False, {'品包': ['—', '—'], '副總室': ['—', '—']})]
    v1 = RF.judge('R8 第一版', 'K8', RF.observations(pos), red_v1)
    v2 = RF.judge('R8 第二版', 'K8', RF.observations(pos), red_v2)
    ck('F2', '重演 R8:第一版(觀測值沒變)→ %s;第二版(畫成「—」且 K8 紅)→ %s' % (v1.state, v2.state),
       v1.state == RF.INVALID and not v1.counted and v2.state == RF.VALID and v2.counted, (v1.line(), v2.line()))
    # 就算第一版碰巧因為別的斷言紅了,也不能算數
    red_v1b = [('K7', False, 0), ('K8', True, {'品包': ['-', '-'], '副總室': ['-', '-']})]
    v1b = RF.judge('R8 第一版(別處紅)', 'K8', RF.observations(pos), red_v1b)
    ck('F2b', '觀測值沒變、但別的斷言碰巧紅 → 仍判無效(%s)' % v1b.state, v1b.state == RF.INVALID, v1b.line())

    # F3:錨點不唯一
    mech = None
    try:
        RF.replace_once('|---|\nA\n|---|\nB\n', '|---|\n', '|---|\n新\n')
    except RF.RedInvalid as ex:
        mech = str(ex)
    v3 = RF.judge('preflight 第 7 項(舊錨點)', 7, RF.observations([(7, True, (True, ''))]), [(7, True, (True, ''))], mech)
    ck('F3', '錨點出現 2 處 → 機制層判無效(%s)' % v3.state, v3.state == RF.INVALID and '機制層' in v3.why, v3.line())

    # F4
    v4a = RF.judge('中斷', 'K9', RF.observations([('K9', True, 1)]), [('中斷', False, 'Timeout')])
    v4b = RF.judge('不敏感', 'K9', RF.observations([('K9', True, 1)]), [('K9', True, 2)])
    v4c = RF.judge('多目標', ('K9', 'L2'), RF.observations([('K9', True, 1), ('L2', True, 1)]), [('K9', True, 1), ('L2', False, 9)])
    ck('F4', '被測斷言沒跑到 → %s;變了但仍過 → %s;多目標任一變且紅 → %s' % (v4a.state, v4b.state, v4c.state),
       v4a.state == RF.INVALID and v4b.state == RF.NOT_RED and v4c.state == RF.VALID, (v4a.line(), v4b.line(), v4c.line()))
    # F5:正向那一輪被測斷言本來就紅 → 判無效(紅向在借正向的紅;C 組代理抓到的框架缺口)
    v5 = RF.judge('借正向的紅', 'D6', RF.observations([('D6', False, 48.85)]), [('D6', False, 47.0)])
    ck('F5', '正向就紅的斷言,紅向那一輪再紅 → %s' % v5.state, v5.state == RF.INVALID and '本來就紅' in v5.why, v5.line())
    return res


def main():
    print('【正向】')
    pos = run()
    pos_ok = all(r[1] for r in pos)
    # 紅向 R1:拿掉「觀測值相同 → 無效」
    print('【紅向R1_拿掉觀測值比對】')
    orig = RF.judge

    def broken(name, target, base_obs, red_res, mech_error=None):
        if mech_error:
            return orig(name, target, base_obs, red_res, mech_error)
        fails = {r[0] for r in red_res if not r[1]}
        t = list(target) if isinstance(target, (list, tuple, set)) else [target]
        return RF.Verdict(name, target, RF.VALID if (fails and not any(x == '中斷' for x in fails)) or any(x in fails for x in t) else RF.NOT_RED, '舊判法')
    RF.judge = broken
    try:
        red = run()
    finally:
        RF.judge = orig
    v = RF.judge('框架 R1', 'F2', RF.observations(pos), red)
    print('  ' + v.line())
    # 紅向 R2:拿掉「正向必須是綠的」那一道(observations 不記正向綠紅)→ F5 翻紅
    print('【紅向R2_拿掉正向必綠】')
    orig_obs = RF.observations
    RF.observations = lambda res: {k: x for k, x in orig_obs(res).items() if not (isinstance(k, tuple) and k and k[0] == '__ok__')}
    try:
        red2 = run()
    finally:
        RF.observations = orig_obs
    v2 = RF.judge('框架 R2', 'F5', RF.observations(pos), red2)
    print('  ' + v2.line())
    print('=' * 60)
    print(('[OK] ' if pos_ok else '[X]  ') + '正向')
    print(('[OK] ' if v.counted else '[X]  ') + '紅向R1_拿掉觀測值比對')
    print(('[OK] ' if v2.counted else '[X]  ') + '紅向R2_拿掉正向必綠')
    print('紅向框架:' + RF.summary([v, v2]))           # 給 tools/gate_selfcheck.py 讀(每日閘自檢)
    sys.exit(0 if pos_ok and v.counted and v2.counted else 1)


if __name__ == '__main__':
    main()
