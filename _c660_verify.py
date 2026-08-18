# -*- coding: utf-8 -*-
r"""C-660 · 裁定 6「電腦針車 IF ★照規格書作業」——★純函式層逐字比對。

★判準不是「我覺得對」,★是:
   ★把【規格書儲存格裡那一條 IF 的原字串】當成★可執行的東西跑一遍,
   ★再與 `row_normal_time()` 的輸出★逐格比對 —— ★兩邊不同 = 紅。

★D6 工具先驗:先餵【已知為真】的樣本進 Excel 譯碼器,譯錯就先修工具。
"""
import io, os, re, sys, importlib.util
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

XLSX = r'D:\smartpn-datacenter\DC\M1_IE\IE規格書_Jim版.xlsx'
DBPY = r'D:\smartpn-mp-model-wt\flask_backend\database.py'

# ── 載入被測物(★只取兩支純函式,不起 server)────────────────────────────
sys.path.insert(0, r'D:\smartpn-mp-model-wt\flask_backend')
spec = importlib.util.spec_from_file_location('dbmod', DBPY)
db = importlib.util.module_from_spec(spec)
spec.loader.exec_module(db)

# ── ① 規格書逐格實得:把 G32 那一格的原字串讀出來 ───────────────────────
import openpyxl
ws = openpyxl.load_workbook(XLSX)['針車']
F_G32 = ws['G32'].value
print('★① 規格書 針車!G32 原字串 =', F_G32)
HDR = {c: ws.cell(31, i).value for i, c in enumerate('ABCDEFGHIJKLM', start=1)}
print('★  欄名逐字  C=%r D=%r E=%r F=%r' % (HDR['C'], HDR['D'], HDR['E'], HDR['F']))

# ── ② Excel 譯碼器(★把那條 IF 當成可執行的)────────────────────────────
def excel_eval(formula, cells):
    """`=IF(cond,a,b)` → Python。★cells 缺的格 = Excel 的空白格 ⇒ 0。"""
    src = formula.lstrip('=')
    src = re.sub(r'\bIF\(', '_IF(', src)
    src = re.sub(r'\b([A-Z]{1,2})(\d{1,4})\b', lambda m: repr(float(cells.get(m.group(0), 0))), src)
    return eval(src, {'_IF': lambda c, a, b: a if c else b})

# ★D6 工具先驗:已知為真的樣本(規格書自己填的值,Excel 打開就是這個數)
KNOWN = {'C32': 4, 'D32': 60, 'E32': 8, 'F32': 76, 'C33': 4, 'D33': 60, 'E33': 8, 'F33': 76}
tool = excel_eval(F_G32, KNOWN)
hand = (4 + 8 + 76) - 60            # ★手算:88 > 60 ⇒ TRUE 分支
ok_tool = abs(tool - hand) < 1e-9
print('★② 工具先驗  譯碼器 = %s / 手算 = %s ⇒ %s' % (tool, hand, 'PASS' if ok_tool else '★FAIL(先修工具)'))
if not ok_tool:
    sys.exit(2)

# ── ③ 被測物:同一組值餵進 row_normal_time ─────────────────────────────
def call(c32, d32, e32, f32, nxt=None):
    r1 = {'segment': 'stitching', 'zone': '電腦針車', 'seq': 1,
          'bobbin_change_time': c32, 'manual_time': d32,
          'clamp_change_time': e32, 'machine_time': f32}
    rows = [r1]
    if nxt is not None:
        c33, d33, e33, f33 = nxt
        rows.append({'segment': 'stitching', 'zone': '電腦針車', 'seq': 2,
                     'bobbin_change_time': c33, 'manual_time': d33,
                     'clamp_change_time': e33, 'machine_time': f33})
    db._ie_attach_next(rows)
    return db.row_normal_time(r1, 'stitching', '電腦針車')

CASES = [
    ('規格書自己的值(TRUE:88>60)',        (4, 60, 8, 76),  (4, 60, 8, 76)),
    ('★FALSE:手工 200 > 機器側 88',       (4, 200, 8, 76), (4, 60, 8, 76)),
    ('★FALSE:下一列另一組值',             (1, 500, 2, 3),  (10, 20, 30, 5)),
    ('★FALSE:下一列 = 負的機器側',        (4, 200, 8, 76), (1, 2, 3, 99)),
]
print('\n★③ 逐格比對(★規格書那條 IF vs row_normal_time)')
bad = 0
for name, (c, d, e, f), nxt in CASES:
    cells = {'C32': c, 'D32': d, 'E32': e, 'F32': f,
             'C33': nxt[0], 'D33': nxt[1], 'E33': nxt[2], 'F33': nxt[3]}
    want = excel_eval(F_G32, cells)
    got = call(c, d, e, f, nxt)
    same = (got is not None) and abs(got - want) < 1e-9
    bad += 0 if same else 1
    print('   %-28s 規格書 = %-8s 系統 = %-8s ⇒ %s' % (name, want, got, '相同' if same else '★不同'))

# ── ④ ★最後一個資料列(沒有下一列)——★據實記差異,★不當成綠 ────────────
cells_last = {'C32': 4, 'D32': 200, 'E32': 8, 'F32': 76}          # C33/D33/E33/F33 缺 ⇒ Excel 當 0
want_last = excel_eval(F_G32, cells_last)
got_last = call(4, 200, 8, 76, None)
same_last = (got_last is not None) and abs(got_last - want_last) < 1e-9
bad += 0 if same_last else 1
print('\n★④ ★最後一個資料列(規格書指到空白的「分區合計」列 ⇒ Excel 空白格 = 0)')
print('   規格書 = %s / 系統 = %s ⇒ %s' % (want_last, got_last, '相同' if same_last else '★不同'))

# ★④b 下一列【部分沒填】—— Excel 一樣把那幾格當 0
cells_p = {'C32': 4, 'D32': 200, 'E32': 8, 'F32': 76, 'C33': 10, 'F33': 5}
want_p = excel_eval(F_G32, cells_p)
got_p = call(4, 200, 8, 76, (10, None, None, 5))
same_p = (got_p is not None) and abs(got_p - want_p) < 1e-9
bad += 0 if same_p else 1
print('   下一列只填 C33=10/F33=5(D33/E33 空白)  規格書 = %s / 系統 = %s ⇒ %s'
      % (want_p, got_p, '相同' if same_p else '★不同'))

# ── ⑤ D4 基準:★改之前 FALSE 一律 None ⇒ 基準不為 0 的證明 ─────────────
print('\n★⑤ D4 基準(★不先量就是恆綠)')
print('   改【前】FALSE 分支 = None(逐字見 git show HEAD:flask_backend/database.py)')
print('   改【後】FALSE 分支 = %s ⇒ ★None → 有值,★不是 0 → 0' % call(4, 200, 8, 76, (4, 60, 8, 76)))

print('\n★★RC = %d(0 = 逐格相同)' % (1 if bad else 0))
sys.exit(1 if bad else 0)
