# -*- coding: utf-8 -*-
"""gate_selfcheck —— 每日開工戳一次每道閘該抓的狀況(工單_20261017_48小時無人看管_預防優先 預防一第 3 點)。
每道閘:正向一輪必須綠、破壞一輪必須紅,且由紅向框架(tools/redframe.py)判「破壞確實改變了被測行為」。
任何一道沒翻紅(框架判無效 / 沒紅 / 跑不起來)→ 寫進當日結果的 red,preflight 第 16 項讀它 → 當日第一行報紅。

  閘 1 preflight 十六項 + dc_snapshot + 已讀行   → tools/test_preflight.py(全在暫存假 DC,真 DC 不碰)
  閘 2 紅向框架本身                               → tools/test_redframe.py
  閘 3 data_leak_gate 本次層                      → data_leak_gate.py --selftest(暫存一個假料號 → 本次層 exit 1;移除 → exit 0)
  閘 5 測試產物不得預設寫進資料中心               → tools/test_no_dc_output.py(錯誤帳第 8 筆)
  閘 4 本工具自己的判定                          → tools/test_gate_selfcheck.py(造好的輸出餵進來,拿掉判定條件必須被抓到)

結果:<DC>\\3_過程\\閘自檢\\<今天>.json。同一天跑多次 → 每一輪都留著;當日 red = 所有輪的聯集(不得重跑湊綠)。
用法:python tools/gate_selfcheck.py [--dc D:\\smartpn-datacenter\\DC]
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402


def sh(args, cwd=ROOT, timeout=900):
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, encoding='utf-8', errors='replace', timeout=timeout, env=env)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return None, '逾時 %d 秒' % timeout


def framework_line(out):
    m = re.search(r'紅向框架:紅向 (\d+) 個:有效 (\d+) / 無效 (\d+) / 沒紅 (\d+)', out)
    return tuple(int(x) for x in m.groups()) if m else None


def gate_test(name, script):
    """測試檔自己內含正向 + 紅向且已接框架:exit 0 且框架行「有效 = 總數」才算翻紅。"""
    rc, out = sh([sys.executable, os.path.join(HERE, script)])
    fw = framework_line(out)
    if rc is None:
        return name, False, '跑不起來:' + out
    if fw is None:
        return name, False, 'exit %s,輸出沒有紅向框架那一行(沒接框架 → 無從證明破壞有下成功)' % rc
    total, valid, invalid, nored = fw
    ok = rc == 0 and total > 0 and valid == total
    return name, ok, 'exit %s;紅向 %d 個:有效 %d / 無效 %d / 沒紅 %d' % (rc, total, valid, invalid, nored)


def gate_leak():
    name = 'data_leak_gate 本次層'
    st = subprocess.run(['git', 'diff', '--cached', '--name-only'], cwd=ROOT, capture_output=True, encoding='utf-8')
    if st.stdout.strip():
        return name, False, '未跑:工作區有暫存中的變更(自證會動 index,先 commit 或取消暫存再跑)'
    rc, out = sh([sys.executable, os.path.join(ROOT, 'data_leak_gate.py'), '--selftest'])
    m = re.search(r'塞入假料號 → exit (\S+?)\(期望 1\).*?移除後 → exit (\S+?)\(', out)
    if not m:
        return name, False, 'exit %s,自證輸出讀不到兩輪結果:%s' % (rc, out.strip()[-200:])
    bad, good = m.group(1), m.group(2)
    base = RF.observations([('this_layer', good == '0', good)])
    v = RF.judge('塞一個假料號進本次變更', 'this_layer', base, [('this_layer', bad == '0', bad)])
    return name, v.counted, '正向(移除後)exit %s / 破壞(塞假料號)exit %s;框架:%s' % (good, bad, v.state)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dc', default=r'D:\smartpn-datacenter\DC')
    a = ap.parse_args()
    t0 = datetime.datetime.now()
    gates = [gate_test('preflight 十六項 + dc_snapshot + 已讀行', 'test_preflight.py'),
             gate_test('紅向框架本身', 'test_redframe.py'),
             gate_leak(),
             gate_test('閘自檢工具自己的判定', 'test_gate_selfcheck.py'),
             gate_test('測試產物不得預設寫進資料中心', 'test_no_dc_output.py')]
    red = []
    for name, ok, why in gates:
        print(('✓ ' if ok else '✗ ') + name + ' — ' + why)
        if not ok:
            red.append('%s:%s' % (name, why))
    d = os.path.join(a.dc, '3_過程', '閘自檢')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, t0.strftime('%Y%m%d') + '.json')
    rec = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {'day': t0.strftime('%Y%m%d'), 'runs': []}
    rec['runs'].append({'at': t0.strftime('%H:%M:%S'), 'gates': [{'name': n, 'ok': o, 'why': w} for n, o, w in gates]})
    rec['gates'] = len(gates)
    allred = []
    for r in rec['runs']:
        for g in r['gates']:
            if not g['ok']:
                allred.append('%s(%s):%s' % (g['name'], r['at'], g['why']))
    rec['red'] = allred
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    line = '閘自檢 %d 道:%s' % (len(gates), '全部翻紅' if not red else '%d 道沒翻紅' % len(red))
    if allred and not red:
        line += '(但今天稍早有一輪沒翻紅,當日仍算紅)'
    print(line)
    sys.exit(0 if not allred else 1)


if __name__ == '__main__':
    main()
