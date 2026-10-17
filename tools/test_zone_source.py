# -*- coding: utf-8 -*-
"""分區清單/區數唯一來源驗證(中樞 20261012_1045 條 3;C-1415)。
  1 ⑦對照表 + 修正單覆蓋層 == 資料頁籤分區順序(來源內部一致)
  2 database.py 不再有寫死的 CUTTING_ZONES_SPEC / ZONES_FALLBACK 常數(原始碼)
  3 紅向/單點修改:只在來源加一個覆蓋層分區 → expected_zones、ie_zones_for、db.CUTTING_ZONES_SPEC、known_zone 全部自動多一區(不需改任何別處)
  4 區數沒有寫死:s14_run.py / _m6_verify.py 原始碼不含 '== 23' 這類區數比較
  python tools/test_zone_source.py
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
os.environ.setdefault('ATLAS_IE_SPEC_XLSX', r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx')
RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok)); print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:250]))


import ie_excel_source as X   # noqa: E402
import database as db         # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redframe as RF         # noqa: E402  紅向框架(第十六項第 1 件)


def zrows(ok):
    """被測行為:來源加區後各衍生出口的實際值(區數、cutting 區清單是否含新區、known_zone)。"""
    return [('3', ok, (len(X.expected_zones()), len(db.CUTTING_ZONES_SPEC), '測試新區' in db.ie_zones_for('cutting'),
                       db.known_zone('cutting', '測試新區')))]

exp = X.expected_zones()
data = [(sg, z) for sg, zs in X.EXCEL_ZONE_ORDER.items() for z in zs]
ck('1 ⑦對照表 + 修正單覆蓋層(%d 區)== 資料頁籤分區順序' % len(exp), [(a, b) for a, b, _ in exp] == data, (len(exp), len(data)))
ck('1b 每區都帶來源標籤(xlsx ⑦對照表 / 修正單覆蓋層),品包標為修正單覆蓋層', all(c for _, _, c in exp) and next(c for a, b, c in exp if b == '品包').startswith('修正單覆蓋層'))
src = open(os.path.join(ROOT, 'flask_backend', 'database.py'), encoding='utf-8').read()
ck('2 database.py 原始碼沒有 `CUTTING_ZONES_SPEC = [` / `ZONES_FALLBACK = {` 寫死定義', not re.search(r'^CUTTING_ZONES_SPEC\s*=\s*\[|^ZONES_FALLBACK\s*=\s*\{', src, re.M))
n0 = len(exp); n_spec0 = len(db.CUTTING_ZONES_SPEC)
base_obs = RF.observations(zrows(True))
saved = X.EXTRA_ZONES
red_rows, mech = [], None
try:
    X.EXTRA_ZONES = saved + (('cutting', '測試新區', '其它直工'),)
    if X.EXTRA_ZONES is saved or len(X.EXTRA_ZONES) != len(saved) + 1:
        mech = 'EXTRA_ZONES 沒加上去'
    X._CACHE['key'] = None                         # 讓來源重載
    exp2 = X.expected_zones()
    ck('3a 只在來源加一個覆蓋層分區 → expected_zones 自動 +1(%d → %d)' % (n0, len(exp2)), len(exp2) == n0 + 1, len(exp2))
    ck('3b ie_zones_for / db.CUTTING_ZONES_SPEC 自動多出該區(%d → %d),沒改任何別處' % (n_spec0, len(db.CUTTING_ZONES_SPEC)), '測試新區' in db.ie_zones_for('cutting') and len(db.CUTTING_ZONES_SPEC) == n_spec0 + 1, db.ie_zones_for('cutting'))
    ck('3c known_zone 自動認得新區', db.known_zone('cutting', '測試新區') is True)
    # 「被測斷言」= 3a~3c(單點修改會自動擴散);這條是正向擴散證明,不是破壞式紅向 —— 斷言本來就該綠
    red_rows = zrows(all(RES[-3:]))
finally:
    X.EXTRA_ZONES = saved
    X._CACHE['key'] = None
ck('3d 還原後回到 %d 區' % n0, len(X.expected_zones()) == n0 and not db.known_zone('cutting', '測試新區'))
for f in ('s14_run.py', '_m6_verify.py'):
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    code = [ln for ln in t.splitlines() if not ln.strip().startswith('#')]
    ck('4 %s 沒有寫死區數比較(== 23 / == 24)' % f, not any(re.search(r'==\s*(23|24)\b', ln) for ln in code))
print('=' * 40)
v = RF.judge('3 只在來源加一個覆蓋層分區(單點修改)', '3', base_obs, red_rows, mech)
print('  ' + v.line())
ck('紅向框架判有效:3 只在來源加一個覆蓋層分區', v.counted, v.why)
print('分區來源:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary([v]))
sys.exit(0 if all(RES) else 1)
