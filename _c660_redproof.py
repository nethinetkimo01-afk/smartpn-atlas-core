# -*- coding: utf-8 -*-
r"""C-660 · D3 紅向:★弄壞 → 必翻紅 → 還原(★逐位元相同)。

★★被測物【一行未動】:★只在【記憶體內】把原始碼字串換掉再 exec ——
   ★磁碟上的 `database.py` 由本支跑完後的 sha256 證明它沒被動過。

★兩個紅向(★不是同一個東西):
   RED-1 ★FALSE 分支改回 `None`(＝ C-310 的舊做法) ⇒ ★證明判準在量【FALSE 分支有沒有照規格書算】
   RED-2 ★`_ie_attach_next()` 變成 no-op(★不掛下一列)  ⇒ ★證明判準在量【★真的取到下一列】，
         ★不是「空白格當 0」就矇過去(★否則 case2/3 會算成 0 而不是 −4/55)
"""
import io, re, sys, hashlib, importlib.util, types
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DBPY = r'D:\smartpn-mp-model-wt\flask_backend\database.py'
XLSX = r'D:\smartpn-datacenter\DC\M1_IE\IE規格書_Jim版.xlsx'
SRC0 = io.open(DBPY, encoding='utf-8', newline='').read()
SHA0 = hashlib.sha256(SRC0.encode('utf-8')).hexdigest()
print('★被測物 sha256(跑之前) =', SHA0)

sys.path.insert(0, r'D:\smartpn-mp-model-wt\flask_backend')
import openpyxl
F_G32 = openpyxl.load_workbook(XLSX)['針車']['G32'].value


def excel_eval(formula, cells):
    src = re.sub(r'\bIF\(', '_IF(', formula.lstrip('='))
    src = re.sub(r'\b([A-Z]{1,2})(\d{1,4})\b',
                 lambda m: repr(float(cells.get(m.group(0), 0))), src)
    return eval(src, {'_IF': lambda c, a, b: a if c else b})


def load(src, name):
    m = types.ModuleType(name)
    m.__file__ = DBPY
    exec(compile(src, DBPY, 'exec'), m.__dict__)
    return m


CASES = [((4, 60, 8, 76), (4, 60, 8, 76)), ((4, 200, 8, 76), (4, 60, 8, 76)),
         ((1, 500, 2, 3), (10, 20, 30, 5)), ((4, 200, 8, 76), (1, 2, 3, 99))]


def run(mod):
    bad = 0
    for (c, d, e, f), nxt in CASES:
        r1 = {'segment': 'stitching', 'zone': '電腦針車', 'seq': 1,
              'bobbin_change_time': c, 'manual_time': d,
              'clamp_change_time': e, 'machine_time': f}
        r2 = {'segment': 'stitching', 'zone': '電腦針車', 'seq': 2,
              'bobbin_change_time': nxt[0], 'manual_time': nxt[1],
              'clamp_change_time': nxt[2], 'machine_time': nxt[3]}
        rows = [r1, r2]
        mod._ie_attach_next(rows)
        got = mod.row_normal_time(r1, 'stitching', '電腦針車')
        want = excel_eval(F_G32, {'C32': c, 'D32': d, 'E32': e, 'F32': f,
                                  'C33': nxt[0], 'D33': nxt[1],
                                  'E33': nxt[2], 'F33': nxt[3]})
        same = (got is not None) and abs(got - want) < 1e-9
        if not same:
            bad += 1
        print('     規格書 %-8s 系統 %-8s %s' % (want, got, '相同' if same else '★不同'))
    return bad


print('\n★GREEN(現行碼)')
green = run(load(SRC0, 'db_green'))
print('   ⇒ RC = %d' % (1 if green else 0))

# ── RED-1 ────────────────────────────────────────────────────────────────
RED1_OLD = """    nxt = row.get('_next_row') or {}
    def _blank0(k):
        v = _row_num(nxt, k)
        return 0.0 if v is None else v          # ★Excel 空白格 ＝ 0
    return (_blank0('bobbin_change_time') + _blank0('manual_time')
            + _blank0('clamp_change_time') - _blank0('machine_time'))"""
RED1_NEW = """    return None"""
assert SRC0.count(RED1_OLD) == 1, '★紅向 1 的錨點對不上 —— 先修工具,不要動被測物'
print('\n★RED-1 · FALSE 分支改回 None(C-310 舊做法)')
red1 = run(load(SRC0.replace(RED1_OLD, RED1_NEW), 'db_red1'))
print('   ⇒ RC = %d %s' % (1 if red1 else 0, '★翻紅' if red1 else '★★沒翻紅 = 判準是恆綠的'))

# ── RED-2 ────────────────────────────────────────────────────────────────
RED2_OLD = """    buckets = {}
    for r in rows:
        buckets.setdefault((r.get('segment'), r.get('zone')), []).append(r)"""
RED2_NEW = """    return rows
    buckets = {}
    for r in rows:
        buckets.setdefault((r.get('segment'), r.get('zone')), []).append(r)"""
assert SRC0.count(RED2_OLD) == 1, '★紅向 2 的錨點對不上'
print('\n★RED-2 · `_ie_attach_next()` 變 no-op(不掛下一列)')
red2 = run(load(SRC0.replace(RED2_OLD, RED2_NEW), 'db_red2'))
print('   ⇒ RC = %d %s' % (1 if red2 else 0, '★翻紅' if red2 else '★★沒翻紅'))

SHA1 = hashlib.sha256(io.open(DBPY, encoding='utf-8', newline='').read().encode('utf-8')).hexdigest()
print('\n★還原 sha256(跑之後) =', SHA1, '⇒', '★★逐位元相同' if SHA1 == SHA0 else '★★★被測物被動過')
ok = (green == 0) and (red1 > 0) and (red2 > 0) and (SHA1 == SHA0)
print('\n★★D3 紅向 = %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
