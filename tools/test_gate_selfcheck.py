# -*- coding: utf-8 -*-
"""tools/gate_selfcheck.py 的正向 + 紅向(48 小時工單 預防一第 3 點)。不跑真的閘,把子行程輸出換成造好的字串。
正向:G1 全有效 → 過;G2 有一個無效 → 不過;G3 沒有框架行 → 不過;G4 leak 自證塞假料號仍 exit 0 → 不過;G5 leak 自證正常 → 過。
紅向(過紅向框架):R1 拿掉「有效 = 總數」→ G2 翻;R2 拿掉「沒有框架行就不過」→ G3 翻;R3 leak 判定拿掉框架 → G4 翻。
"""
import os
import sys
import types

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

SRC = open(os.path.join(HERE, 'gate_selfcheck.py'), encoding='utf-8').read()
OUT_OK = '...\n紅向框架:紅向 3 個:有效 3 / 無效 0 / 沒紅 0\n'
OUT_INV = '...\n紅向框架:紅向 3 個:有效 2 / 無效 1 / 沒紅 0\n'
LEAK_BAD = '自證:塞入假料號 → exit 0(期望 1)；移除後 → exit 0(期望 0 或本批其他命中)'
LEAK_OK = '自證:塞入假料號 → exit 1(期望 1)；移除後 → exit 0(期望 0 或本批其他命中)'


def load(src):
    m = types.ModuleType('gate_selfcheck_t')
    m.__file__ = os.path.join(HERE, 'gate_selfcheck.py')
    exec(compile(src, m.__file__, 'exec'), m.__dict__)
    return m


def results(src):
    G = load(src)
    out = []

    def fake(seq):
        it = iter(seq)
        return lambda args, cwd=None, timeout=900: next(it)
    G.sh = fake([(0, OUT_OK)]);  r = G.gate_test('x', 'x.py'); out.append(('G1', r[1] is True, (r[1], r[2])))
    G.sh = fake([(0, OUT_INV)]); r = G.gate_test('x', 'x.py'); out.append(('G2', r[1] is False, (r[1], r[2])))
    G.sh = fake([(0, 'no line')]); r = G.gate_test('x', 'x.py'); out.append(('G3', r[1] is False, (r[1], r[2])))
    G.subprocess = types.SimpleNamespace(run=lambda *a, **k: types.SimpleNamespace(stdout=''), TimeoutExpired=Exception)
    G.sh = fake([(1, LEAK_BAD)]); r = G.gate_leak(); out.append(('G4', r[1] is False, (r[1], r[2])))
    G.sh = fake([(1, LEAK_OK)]); r = G.gate_leak(); out.append(('G5', r[1] is True, (r[1], r[2])))
    return out


def main():
    pos = results(SRC)
    for fid, ok, got in pos:
        print(('  ✓ ' if ok else '  ✗ ') + fid + ('' if ok else '   ← ' + str(got)))
    pos_ok = all(ok for _, ok, _ in pos)
    base = RF.observations(pos)
    reds = [('R1 拿掉「有效 = 總數」', 'G2', 'ok = rc == 0 and total > 0 and valid == total', 'ok = rc == 0 and total > 0'),
            ('R2 拿掉「沒有框架行就不過」', 'G3', "    if fw is None:\n        return name, False,", "    if fw is None:\n        return name, True,"),
            ('R3 leak 判定拿掉框架', 'G4', 'return name, v.counted,', 'return name, True,')]
    vs = []
    for name, target, a, b in reds:
        mech, res = None, []
        try:
            res = results(RF.replace_once(SRC, a, b))
        except RF.RedInvalid as ex:
            mech = str(ex)
        v = RF.judge(name, target, base, res, mech)
        vs.append(v)
        print('  ' + v.line())
    print('=' * 60)
    print(('[OK] ' if pos_ok else '[X]  ') + '正向 G1~G5')
    print('紅向框架:' + RF.summary(vs))
    sys.exit(0 if pos_ok and all(v.counted for v in vs) else 1)


if __name__ == '__main__':
    main()
