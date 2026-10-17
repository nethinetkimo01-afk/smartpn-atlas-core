# -*- coding: utf-8 -*-
"""分區清單/區數唯一來源驗證(中樞 20261012_1045 條 3;C-1415)。
  1 ⑦對照表 + 修正單覆蓋層 == 資料頁籤分區順序(來源內部一致)
  2 database.py 不再有寫死的 CUTTING_ZONES_SPEC / ZONES_FALLBACK 常數(原始碼)
  3 紅向/單點修改:只在來源加一個覆蓋層分區 → expected_zones、ie_zones_for、db.CUTTING_ZONES_SPEC、known_zone 全部自動多一區(不需改任何別處)
    紅向(2026-10-17):把 database.ie_zones_for 改成讀加區前快照(= 寫死清單)→ 同一個加區動作下 3b 必紅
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
saved = X.EXTRA_ZONES
red_rows, mech, base_obs = [], None, {}


def add_zone():
    X.EXTRA_ZONES = saved + (('cutting', '測試新區', '其它直工'),)
    X._CACHE['key'] = None                         # 讓來源重載
    return X.EXTRA_ZONES is not saved and len(X.EXTRA_ZONES) == len(saved) + 1


def ok3():
    """3a~3c 的判準(同一支):來源加一區後,各衍生出口都自動多出該區。"""
    return (len(X.expected_zones()) == n0 + 1, '測試新區' in db.ie_zones_for('cutting') and len(db.CUTTING_ZONES_SPEC) == n_spec0 + 1,
            db.known_zone('cutting', '測試新區') is True)


try:
    if not add_zone():
        mech = 'EXTRA_ZONES 沒加上去'
    exp2 = X.expected_zones()
    ck('3a 只在來源加一個覆蓋層分區 → expected_zones 自動 +1(%d → %d)' % (n0, len(exp2)), len(exp2) == n0 + 1, len(exp2))
    ck('3b ie_zones_for / db.CUTTING_ZONES_SPEC 自動多出該區(%d → %d),沒改任何別處' % (n_spec0, len(db.CUTTING_ZONES_SPEC)), '測試新區' in db.ie_zones_for('cutting') and len(db.CUTTING_ZONES_SPEC) == n_spec0 + 1, db.ie_zones_for('cutting'))
    ck('3c known_zone 自動認得新區', db.known_zone('cutting', '測試新區') is True)
    base_obs = RF.observations(zrows(all(ok3())))   # 正向基準 = 產品原樣、來源加一區後的擴散結果
finally:
    X.EXTRA_ZONES = saved
    X._CACHE['key'] = None
# ★2026-10-17 紅向修理:原本這條是「正向擴散證明」當紅向(沒有破壞,觀測值只是加區前後不同 → 沒紅)。
#   改成真的破壞產品:database.ie_zones_for 從「即時讀分區來源」改成「讀加區前的快照」(= 退回寫死清單),
#   重新編譯進 database 模組(錨點恰好一次;db.CUTTING_ZONES_SPEC 的模組 __getattr__ 也就跟著吃寫死版),
#   再做同一個「來源加一區」→ 3b 應翻紅。跑完放回原函式。
import inspect  # noqa: E402
_orig_izf = db.ie_zones_for
try:
    db._REDPROOF_FROZEN = {sg: list(zs) for sg, zs in X.EXCEL_ZONE_ORDER.items()}   # 加區前的快照
    _src = RF.replace_once(inspect.getsource(_orig_izf),
                           "    zs = list((getattr(_XLS, 'EXCEL_ZONE_ORDER', None) or {}).get(seg) or [])",
                           "    zs = list(_REDPROOF_FROZEN.get(seg) or [])   # 紅向:寫死清單,不再讀來源")
    exec(compile(_src, db.__file__, 'exec'), db.__dict__)
    if db.ie_zones_for is _orig_izf:
        mech = 'ie_zones_for 沒被換掉'
    if not add_zone():
        mech = 'EXTRA_ZONES 沒加上去'
    red_rows = zrows(all(ok3()))
except RF.RedInvalid as ex:
    mech = str(ex)
finally:
    db.ie_zones_for = _orig_izf
    db.__dict__.pop('_REDPROOF_FROZEN', None)
    X.EXTRA_ZONES = saved
    X._CACHE['key'] = None
ck('3d 還原後回到 %d 區' % n0, len(X.expected_zones()) == n0 and not db.known_zone('cutting', '測試新區'))
for f in ('s14_run.py', '_m6_verify.py'):
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    code = [ln for ln in t.splitlines() if not ln.strip().startswith('#')]
    ck('4 %s 沒有寫死區數比較(== 23 / == 24)' % f, not any(re.search(r'==\s*(23|24)\b', ln) for ln in code))
print('=' * 40)
v = RF.judge('3 ie_zones_for 改回寫死清單,來源加一區(單點修改)', '3', base_obs, red_rows, mech)
print('  ' + v.line())
ck('紅向框架判有效:3 只在來源加一個覆蓋層分區', v.counted, v.why)
print('分區來源:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary([v]))
sys.exit(0 if all(RES) else 1)
