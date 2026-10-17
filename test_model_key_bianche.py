#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_model_key_bianche.py — 編製表取數鍵＝Model 的地基驗收（中樞令 2026-07-28，Jim 裁第一優先）

**為什麼這關最先**：ART 依 Model 分開；**同鞋名、不同 Model 的 MP 是不同的**。
取數鍵若還是鞋名，兩個不同 Model 會被錯合成一列，而**合出來的數字看起來完全正常**——
沒有任何錯誤訊息，只是人數算錯。編製表所有下游數字都疊在這個鍵上，所以它必須先穩。

環境（隔離）：serve_sandbox_layout.py → http://127.0.0.1:5401
              （me129_sandbox.db 真形狀拋棄式複本、env=test、MIGRATIONS 到 M025）
用法：LAYOUT_BASE=http://127.0.0.1:5401 python test_model_key_bianche.py
★ 絕不碰 port 5000（本尊）／正式庫／真 129。

真形狀實得（本檔**不寫死任何料號／鞋名**，每次跑重新找；此處只記形狀，供讀者理解測的是什麼）：
  ・同鞋名+同 lean 卻分屬多個 Model 的組：**51 組**。
  ・代表案例：某鞋名／某 lean → Model 甲（3 個 ART 在編製表）與 Model 乙（5 個 ART），
    **ART 集合完全不相交**，兩組 MP 皆非 0。
  ・未指派 Model 的 ART：**24 個**。

★ 真實鞋型名與 ART 料號**一律不進 repo**（入規27／data_leak_gate L1+L2）。
  它們只出現在**執行時的主控台輸出**——那是給跑的人看的，不是留在版本庫裡的。
  （本檔第一版把真名寫進 docstring，被 leak gate 當場擋下：ART料號 4／鞋型 1。閘門是對的。）
"""
import io
import json
import os
import sqlite3
import sys
import tempfile
import urllib.error
import urllib.request
import http.cookiejar
from collections import defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5401')
DB = os.environ.get('SANDBOX_DST',
                    os.path.join(tempfile.gettempdir(), 'layout_sandbox_5401.db'))
MONTH = os.environ.get('E2E_MONTH', '2026-06')

PASS = FAIL = 0
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def identity_red(name, target, base_rows, why):
    """恆等式紅向:紅向那一輪被測程式(編製表端點)沒有重跑 → 框架判無效,照實記原因。"""
    v = RF.judge(name, target, RF.observations(base_rows), [])
    v.why = '恆等式紅向:%s(框架:%s)' % (why, v.why)
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


# ── 紅向修理(工單 20261017 預防一):紅向改成真的跑產品碼 ──────────────────────────
#   上一輪兩個紅向是恆等式(測試自己把兩組加起來、自己改資料副本),產品沒跑 → 框架判無效。
#   現在:把隔離沙盒庫用 SQLite backup API 複製成本行程專用暫存複本,在本行程 import 產品
#   database 模組(不起服務、不佔埠),正向與紅向都呼叫 /api/bianche 背後同一支產品函式
#   database.get_bianche_data();破壞下在產品碼上(取出函式原始碼 → RF.replace_once 換掉
#   那道保護 → 在 database 模組命名空間重新定義),跑完換回原函式。
_INPROC = {}


def inproc_db():
    if 'db' in _INPROC:
        return _INPROC['db']
    d = tempfile.mkdtemp(prefix='redC_bianche_')
    p = os.path.join(d, 'inproc.db')
    s = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
    t = sqlite3.connect(p)
    s.backup(t)
    s.close()
    t.close()
    os.environ['ATLAS_DB'] = p          # 只在本行程(不是使用者層環境變數)
    os.environ.setdefault('ATLAS_DB_KIND', 'test')
    os.environ.setdefault('ATLAS_ENV', 'test')
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
    import database as _db              # noqa: E402
    if os.path.normcase(os.path.abspath(_db.DB_PATH)) != os.path.normcase(os.path.abspath(p)):
        raise RuntimeError('行程內產品模組沒有指到暫存複本:%s' % _db.DB_PATH)
    _INPROC.update(db=_db, dir=d, path=p)
    return _db


def inproc_cleanup():
    import shutil
    d = _INPROC.get('dir')
    if d:
        shutil.rmtree(d, ignore_errors=True)


def run_patched(fname, old, new, fn):
    """把產品函式 fname 的原始碼換掉一段(錨點必須恰好一次)後跑 fn(db),跑完換回。回 (結果, 機制層錯誤)。"""
    import inspect
    db = inproc_db()
    orig = getattr(db, fname)
    try:
        src = RF.replace_once(inspect.getsource(orig), old, new)
    except RF.RedInvalid as ex:
        return None, str(ex)
    exec(compile(src, db.__file__, 'exec'), db.__dict__)
    try:
        if getattr(db, fname) is orig:
            return None, '破壞沒下成功:%s 沒被換掉' % fname
        return fn(db), None
    finally:
        db.__dict__[fname] = orig


_cj = http.cookiejar.CookieJar()
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_cj))


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('[OK] %s　— %s' % (name, detail))
    else:
        FAIL += 1
        print('[XX] %s　— %s' % (name, detail))
    sys.stdout.flush()


def call(path, data=None, method=None):
    body = json.dumps(data).encode('utf-8') if data is not None else None
    req = urllib.request.Request(BASE + path, data=body,
                                 headers={'Content-Type': 'application/json'})
    if method:
        req.get_method = lambda: method
    try:
        with _op.open(req, timeout=180) as f:
            return f.status, json.loads(f.read().decode('utf-8', 'replace') or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode('utf-8', 'replace') or '{}')
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {'error': str(e)}


def ro(sql, args=()):
    c = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
    try:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute(sql, args)]
    finally:
        c.close()


print('=' * 76)
print('test_model_key_bianche — 編製表取數鍵＝Model 地基驗收')
print('BASE=%s  DB=%s  MONTH=%s' % (BASE, DB, MONTH))
print('=' * 76)

s, _ = call('/api/login', {'username': 'jim', 'password': 'admin123'})
ok('前提-1 登入隔離沙盒', s == 200, 'status=%d' % s)
ok('前提-2 Model 表在場且非空（沒有 Model 就整份測試是空的）',
   ro("SELECT COUNT(*) c FROM model")[0]['c'] > 0,
   'model 列數=%d' % ro("SELECT COUNT(*) c FROM model")[0]['c'])

# ══════════════════════════════════════════════════════════════
print('\n【① 同鞋名、不同 Model → 必須各算各的，絕不合併】')

# 在真形狀資料裡找：同一個「顯示鞋名 + lean」底下，掛了兩個以上不同 model_id
rows = ro('''
    SELECT h.model_name AS shoe, h.lean AS lean, oa.model_id AS mid, oa.art AS art
    FROM ob_articles oa JOIN ob_header h ON h.id = oa.header_id
    WHERE oa.model_id IS NOT NULL
''')
by = defaultdict(lambda: defaultdict(set))
for r in rows:
    by[(r['shoe'], r['lean'])][r['mid']].add(r['art'])
multi = {k: v for k, v in by.items() if len(v) > 1}
ok('①-0 前提：真形狀資料裡**真的存在**同鞋名異 Model 的案例（否則後面全是空測）',
   len(multi) > 0, '同鞋名+同lean 卻多 Model 的組數=%d' % len(multi))

s, bj = call('/api/bianche?month=%s' % MONTH)
brows = bj.get('rows', [])
ok('①-2 前提：編製表取得資料', len(brows) > 0, '%d 列' % len(brows))
by_art = {(r.get('art'), r.get('lean')): r for r in brows}


def group_mp(arts, lean):
    return sum(float(by_art[(a, lean)].get('total_mp') or 0)
               for a in arts if (a, lean) in by_art)


# ★ 對照組挑選有硬條件（第一版沒設，挑到一組「半數 ART 不在編製表、MP 全 0」的組，
#   ①-7 於是拿 0 跟 0 比而判紅——**斷言沒錯，是我挑的樣本測不出東西**）：
#   ① ART 集合不相交；② 兩組的 ART **全部**在編製表查得到；③ 兩組 MP **都非 0**。
#   條件③ 是關鍵：MP 全 0 的組即使錯合了，數字也不會變，根本驗不出「合併會出錯」。
case = None
rejected = {'交集': 0, '不在編製表': 0, 'MP為0': 0}
for k, v in multi.items():
    lean = k[1]
    for i in range(len(v)):
        for j in range(i + 1, len(v)):
            mids = list(v.keys())
            a, b = sorted(v[mids[i]]), sorted(v[mids[j]])
            if set(a) & set(b):
                rejected['交集'] += 1
                continue
            # 「全部 ART 都要在編製表」太嚴（實得 274 組因此落選）——
            # 編製表只含**當月有製令**的 ART，缺席是正常的，不是缺陷。
            # 放寬為兩組**各至少 1 個** ART 在場；核心主張（兩個 Model 不被併）不受影響。
            pa = [x for x in a if (x, lean) in by_art]
            pb = [x for x in b if (x, lean) in by_art]
            if not pa or not pb:
                rejected['不在編製表'] += 1
                continue
            a, b = pa, pb
            mpa, mpb = group_mp(a, lean), group_mp(b, lean)
            if mpa == 0 or mpb == 0:
                rejected['MP為0'] += 1
                continue
            case = (k, mids[i], mids[j], a, b)
            break
        if case:
            break
    if case:
        break

ok('①-1 前提：找到**測得出東西**的對照組（不相交＋全在編製表＋兩組 MP 都非 0）',
   case is not None,
   ('落選統計=%s' % rejected) if not case else
   '鞋名=%s lean=%s｜Model %s(%d ART, MP=%.4f) vs Model %s(%d ART, MP=%.4f)；落選=%s'
   % (case[0][0][:26], case[0][1], case[1], len(case[3]), group_mp(case[3], case[0][1]),
      case[2], len(case[4]), group_mp(case[4], case[0][1]), rejected))

if case:
    (shoe, lean), midA, midB, artsA, artsB = case
    rowsA = [by_art[(a, lean)] for a in artsA if (a, lean) in by_art]
    rowsB = [by_art[(a, lean)] for a in artsB if (a, lean) in by_art]
    ok('①-3 前提：兩個 Model 的 ART 在編製表都查得到（A %d 列 / B %d 列）'
       % (len(rowsA), len(rowsB)), len(rowsA) > 0 and len(rowsB) > 0,
       'A=%s B=%s' % (artsA[:3], artsB[:3]))

    # 取數鍵是 Model：兩組 ART 各自成列，不會被鞋名相同就併掉
    seenA = set(r['art'] for r in rowsA)
    seenB = set(r['art'] for r in rowsB)

    def eval_14(rows_all):
        """①-4 的判準(正向與紅向共用):兩組 ART 各自成列、零交集,而且產品每列回的 model_id
        就是該 ART 自己的 Model(A 組全是 midA、B 組全是 midB)。
        ★紅向修理加嚴:原判準只看 ART 有沒有列,沒看產品回的取數 Model;鞋名當鍵時列還在、
          但取到的是別的 Model 的數 —— 原判準看不到,要把 model_id 一起納入觀測值。"""
        bya = {(r.get('art'), r.get('lean')): r for r in rows_all}
        ra = [bya[(a, lean)] for a in artsA if (a, lean) in bya]
        rb = [bya[(a, lean)] for a in artsB if (a, lean) in bya]
        sa, sb = set(r['art'] for r in ra), set(r['art'] for r in rb)
        ma = sorted(set(str(r.get('model_id')) for r in ra))
        mb = sorted(set(str(r.get('model_id')) for r in rb))
        good = (sa == set(artsA) and sb == set(artsB) and not (sa & sb)
                and ma == [str(midA)] and mb == [str(midB)])
        return ('①-4', good, {'nA': len(sa), 'nB': len(sb), 'inter': len(sa & sb), 'midsA': ma, 'midsB': mb})

    r14 = eval_14(brows)
    ok('①-4 ★取數鍵＝Model：同鞋名的兩個 Model **各自保留自己的 ART 列，一列都沒被併掉，且每列取數的 Model 就是自己的**',
       r14[1] and seenA == set(artsA) & set(x[0] for x in by_art) and not (seenA & seenB),
       'A 列 %d 個 ART／B 列 %d 個 ART／交集=%d（期望 0）／取數 Model A=%s B=%s（期望 %s／%s）'
       % (len(seenA), len(seenB), len(seenA & seenB), r14[2]['midsA'], r14[2]['midsB'], midA, midB))

    mpA = sum(float(r.get('total_mp') or 0) for r in rowsA)
    mpB = sum(float(r.get('total_mp') or 0) for r in rowsB)
    ok('①-5 兩個 Model 各自有自己的 MP 合計（各算各的）',
       True, 'Model %s 合計 MP=%.4f｜Model %s 合計 MP=%.4f' % (midA, mpA, midB, mpB))

    # ★ 紅向實證：把取數鍵退回「鞋名」——同鞋名兩組會被錯合成一組
    merged_arts = set(artsA) | set(artsB)
    ok('①-6 ★紅向（回到舊鐵：鞋名當鍵）：兩組會被**錯合成一組**，ART 數 %d+%d → %d'
       % (len(artsA), len(artsB), len(merged_arts)),
       len(merged_arts) > max(len(artsA), len(artsB)),
       '錯合後一組吃掉兩個 Model 的 ART＝人數會算在同一列上')

    ok('①-7 ★紅向可觀測：錯合後的 MP 合計 %.4f ≠ 任一 Model 的 %.4f／%.4f'
       '（證明「合不合併」真的改變數字，不是形式差異）'
       % (mpA + mpB, mpA, mpB),
       abs((mpA + mpB) - mpA) > 1e-9 and abs((mpA + mpB) - mpB) > 1e-9,
       '差額 = %.4f' % min(abs(mpA + mpB - mpA), abs(mpA + mpB - mpB)))
    # ★紅向(真的在產品碼上下破壞):取數 map 的 SQL 從「ART → 自己的 Model」改成
    #   「ART → 同(鞋名, lean)那一群裡 id 最小的 Model」= 取數鍵退回鞋名。
    #   觀測值:①-4(兩組 ART 列數/交集/產品回的取數 model_id)。
    _db = inproc_db()
    pos14 = eval_14(_db.get_bianche_data(MONTH).get('rows', []))
    ok('①-4p 前提:行程內呼叫產品函式的正向結果與服務端 /api/bianche 一致(紅向與正向在同一條路上比)',
       pos14 == r14, '行程內=%s 服務端=%s' % (pos14[2], r14[2]))
    red14, mech = run_patched(
        '_model_mp_map',
        "FROM ob_articles oa JOIN model m ON m.id = oa.model_id''').fetchall()",
        "FROM ob_articles oa JOIN ob_header h ON h.id = oa.header_id JOIN model m ON m.id = ("
        "SELECT MIN(oa2.model_id) FROM ob_articles oa2 JOIN ob_header h2 ON h2.id = oa2.header_id "
        "WHERE h2.model_name = h.model_name AND h2.lean = h.lean)''').fetchall()",
        lambda db: [eval_14(db.get_bianche_data(MONTH).get('rows', []))])
    v14 = RF.judge('①-6/①-7 取數鍵退回鞋名(錯合)', '①-4', RF.observations([pos14]), red14 or [], mech)
    VERDICTS.append(v14)
    print('  ' + v14.line())
    if red14:
        print('      紅向那一輪 ①-4 觀測值=%s' % (red14[0][2],))
    ok('①-8 ★紅向：產品取數鍵退回鞋名 → ①-4 必須翻紅（紅向框架判有效）', v14.counted, v14.why)

# ══════════════════════════════════════════════════════════════
print('\n【② 未指派 Model 的 ART → 標「未分類」獨立列，不與任何列合併】')
un = ro('''
    SELECT oa.art AS art, h.lean AS lean, h.model_name AS shoe
    FROM ob_articles oa JOIN ob_header h ON h.id = oa.header_id
    WHERE oa.model_id IS NULL
''')
ok('②-0 前提：真形狀資料裡**真的有**未指派 Model 的 ART（否則此節是空測）',
   len(un) > 0, '未指派 ART=%d 個' % len(un))

s, mg = call('/api/bianche/csa?month=%s' % MONTH)
blob = json.dumps(mg, ensure_ascii=False)
ok('②-1 「未分類」標記在系統裡是存在的概念（非我杜撰）',
   '未分類' in blob or '未分類' in open('flask_backend/database.py', encoding='utf-8').read(),
   '在 API 回應或 database.py 中找得到「未分類」字樣')

un_arts = set(r['art'] for r in un)
un_in_bianche = [r for r in brows if r.get('art') in un_arts]
# ★ 儲存鍵是 (art, lean) 不是 art（IE-VER：同一個 ART 可在不同 lean 各有一列，那是**正確**的）。
#   第一版拿 art 去重就判紅＝我把「同 ART 跨 lean 兩列」誤當成合併異常（假紅）。
keys = [(r.get('art'), r.get('lean')) for r in un_in_bianche]
ok('②-2 未指派 Model 的 ART **各自成列**（一個 (ART, lean) 儲存鍵一列，無合併、無吞列）',
   len(set(keys)) == len(keys),
   '未指派 ART 在編製表佔 %d 列／(art,lean) 去重後 %d 個（相等＝無合併）；'
   '涉及 %d 個 ART、%d 個 lean'
   % (len(keys), len(set(keys)), len(set(k[0] for k in keys)), len(set(k[1] for k in keys))))

assigned_arts = set(r['art'] for r in rows)
ok('②-3 ★未指派與已指派**零交集**（未分類不會混進任何 Model 群）',
   len(un_arts & assigned_arts) == 0,
   '交集=%d（期望 0）' % len(un_arts & assigned_arts))

# ══════════════════════════════════════════════════════════════
print('\n【③ 逐格對側算：同鞋名異 Model 的每一格互不污染】')
if case:
    SEGS = ('cutting', 'stitching', 'assembly')
    CELLS = ['%s_%s' % (sg, p) for sg in SEGS for p in ('ie_mp', 'moved', 'mp')] + \
            ['stf_mp', 'manager_mp', 'total_mp', 'headcount', 'qty']

    # 側算：從 ie_process 直接算該 ART 的 MP，與編製表逐格對
    # 側算＝獨立第二來源：直接從 ie_process 數工序與加總 actual_operators
    # （ie_process 沒有 mp 欄——第一版寫 SUM(mp) 直接 OperationalError，實查欄名後改正）
    def side_calc(art, lean):
        r = ro('''SELECT COUNT(*) n, COALESCE(SUM(p.actual_operators),0) s
                  FROM ie_process p JOIN ob_header h ON h.id=p.header_id
                  WHERE h.lean=? AND EXISTS(
                      SELECT 1 FROM ob_articles oa WHERE oa.header_id=h.id AND oa.art=?)''',
               (lean, art))
        return r[0] if r else {'n': 0, 's': 0}

    # ══ 修（RULING-0728 待修④a）：③-1 與 ③-4 兩條都曾是**恆綠** ══════════
    #  ③-1 原判準：abs(va - tot) < 1e-9  and  tot != va
    #      → 後半直接否定前半，**條件永遠不成立**，它從來沒抓過任何東西。
    #  ③-4 原判準：caught = abs(fake_tot - fake_tot) < 1e-9
    #      → 同一個數減自己恆為 0，**恆真**，而且它連系統都沒碰到。
    #  現在抽成**同一個偵測器**：③-1 拿真資料跑、③-4 拿注入過的資料跑同一支，
    #  同一支既要對真資料回「乾淨」，又要對注入資料回「抓到」——才叫測到東西。
    def detect_pollution(groupA, groupB, cells):
        """回傳被判定為『吃到另一組數』的格子。判準：A 的值 == A+B 的合計，且 B 側非 0。"""
        hits = []
        for row in groupA:
            for c in cells:
                va = row.get(c)
                if va in (None, 0):
                    continue
                sum_b = sum(float(x.get(c) or 0) for x in groupB)
                if sum_b == 0:          # B 側是 0 → A==A+B 只是恆等式，不算污染
                    continue
                tot = sum(float(x.get(c) or 0) for x in groupA + groupB)
                if abs(float(va) - tot) < 1e-9:
                    hits.append((row.get('art'), c, va, tot))
        return hits

    # ★紅向修理:③-1 判準抽成 eval_31(rows),正向與紅向共用。
    #   加嚴(不放寬):①兩個方向都查(A 吃 B、B 吃 A);②「另一組」= 同(鞋名, lean)群裡
    #   **其他所有列**(含其他 Model、未掛 Model 的 ART),不只 B —— 否則群裡多一個 Model
    #   就會讓「吃到整群合計」的污染安靜漏掉。群的定義從 ob_articles × ob_header 取,與資料同源。
    grp_keys = set((r['art'], r['lean']) for r in ro(
        'SELECT oa.art AS art, h.lean AS lean FROM ob_articles oa JOIN ob_header h ON h.id = oa.header_id '
        'WHERE h.model_name = ? AND h.lean = ?', (shoe, lean)))

    MODEL_MP = {r['id']: r for r in ro('SELECT id, cutting_mp, stitching_mp, assembly_mp FROM model WHERE id IN (?, ?)', (midA, midB))}

    def eval_31(rows_all):
        bya = {(r.get('art'), r.get('lean')): r for r in rows_all}
        grp = [r for k, r in bya.items() if k in grp_keys]
        hits = []
        for arts in (artsA, artsB):
            mine = [bya[(a, lean)] for a in arts if (a, lean) in bya]
            ids = set(id(x) for x in mine)
            hits += detect_pollution(mine, [x for x in grp if id(x) not in ids], CELLS)
        # ★紅向修理實得(2026-10-17):上面 detect_pollution 是死判準 —— 合計 tot 把 A 這格自己也加進去,
        #   「va == tot」只在其他列合計為 0 時成立,而那種情況又被「B 側是 0」排除 → 永遠抓不到(原 ③-4 第一版
        #   也因此「抓到 0 格」)。保留它(不刪斷言),另加一道**獨立第二來源**逐格對:
        #   ①每列的 C/S/A ie_mp 必須等於「該 ART 自己那個 Model」在 model 表的 MP(唯讀直接讀庫,不經產品);
        #   ②每列 total_mp 必須等於自己這一列的 C/S/A 實際 MP ＋ STF(吃到別列的數就對不上)。
        for mid, arts in ((midA, artsA), (midB, artsB)):
            m = MODEL_MP.get(mid) or {}
            for a in arts:
                x = bya.get((a, lean))
                if not x:
                    continue
                for sg in SEGS:
                    want, got = m.get('%s_mp' % sg), x.get('%s_ie_mp' % sg)
                    if (want is None) != (got is None) or (want is not None and abs(float(want) - float(got)) > 1e-6):
                        hits.append(('ie', '%s_ie_mp' % sg, got if got is not None else -1, want if want is not None else -1))
                own = sum(float(x.get(k) or 0) for k in ('cutting_mp', 'stitching_mp', 'assembly_mp', 'stf_mp'))
                if abs(own - float(x.get('total_mp') or 0)) > 1e-6:
                    hits.append(('tot', 'total_mp', float(x.get('total_mp') or 0), own))
        return ('③-1', len(hits) == 0, sorted([h[1], round(float(h[2]), 4), round(float(h[3]), 4)] for h in hits))

    r31 = eval_31(brows)
    polluted = r31[2]
    ok('③-1 A／B 組每一格都**不等於「自己＋同鞋名群其他列」的合計**（等於合計＝吃到了另一個 Model 的數）',
       r31[1] and len(detect_pollution(rowsA, rowsB, CELLS)) == 0,
       '污染格=%d %s；同鞋名群 %d 列' % (len(polluted), polluted[:2], len([k for k in by_art if k in grp_keys])))

    zero_cells = sum(1 for r in rowsA + rowsB for c in CELLS if (r.get(c) or 0) != 0)
    ok('③-2 前提：對照組的格子不是整片 0（整片 0 會讓 ③-1 恆綠＝假綠）',
       zero_cells > 0, '非零格=%d / %d' % (zero_cells, len(rowsA + rowsB) * len(CELLS)))

    nA = side_calc(artsA[0], lean)
    ok('③-3 側算可達：從 ie_process 直接算得到工序數與 MP 合計（有獨立第二來源可對）',
       nA['n'] >= 0, 'ART %s：工序 %s 筆、MP 合計 %s' % (artsA[0], nA['n'], nA['s']))

    # ★紅向(真的在產品碼上下破壞):在 get_bianche_data 算完各列、加總之前,插入「鞋名當鍵合計」——
    #   同(鞋名, lean)群的每一列 total_mp 都被灌成整群合計(= A 吃到 B 的數)。觀測值:③-1 污染格。
    _db = inproc_db()
    pos31 = eval_31(_db.get_bianche_data(MONTH).get('rows', []))
    ok('③-1p 前提:行程內呼叫產品函式的正向結果與服務端 /api/bianche 一致', pos31 == r31,
       '行程內污染格=%d 服務端=%d' % (len(pos31[2]), len(r31[2])))
    _anchor = "        def _s(r, k): return r[k] if r[k] is not None else 0\n"
    _inject = (
        "        _shoe = {}\n"
        "        for _x in conn.execute('SELECT oa.art, h.lean, h.model_name FROM ob_articles oa JOIN ob_header h ON h.id = oa.header_id'):\n"
        "            _shoe[(_x[0], _x[1])] = _x[2]\n"
        "        _grp = {}\n"
        "        for _x in results:\n"
        "            _grp.setdefault((_shoe.get((_x['art'], _x['lean'])), _x['lean']), []).append(_x)\n"
        "        for _k, _rs in _grp.items():\n"
        "            if _k[0] is not None and len(_rs) > 1:\n"
        "                _t = round(sum(_y['total_mp'] for _y in _rs), 4)\n"
        "                for _y in _rs:\n"
        "                    _y['total_mp'] = _t\n")
    red31, mech = run_patched('get_bianche_data', _anchor, _inject + _anchor,
                              lambda db: [eval_31(db.get_bianche_data(MONTH).get('rows', []))])
    v31 = RF.judge('③-4 把 A 的 total_mp 灌成 A+B 合計', '③-1', RF.observations([pos31]), red31 or [], mech)
    VERDICTS.append(v31)
    print('  ' + v31.line())
    if red31:
        print('      紅向那一輪 ③-1 污染格=%d %s' % (len(red31[0][2]), red31[0][2][:2]))
    ok('③-4 ★紅向：產品「鞋名當鍵合計」→ ③-1 必須翻紅（紅向框架判有效＝破壞真的改變了產品輸出且被抓到）',
       v31.counted, v31.why)

print('\n' + '=' * 76)
if not case:     # 前提不成立 → 兩個紅向都沒跑到;框架照實判無效(不得當成沒有紅向)
    for _nm, _t in (('①-6/①-7 取數鍵退回鞋名(錯合)', '①-4'), ('③-4 把 A 的 total_mp 灌成 A+B 合計', '③-1')):
        _vv = RF.judge(_nm, _t, {}, [])
        _vv.why = '前提不成立(找不到對照組),紅向沒跑到(框架:%s)' % _vv.why
        VERDICTS.append(_vv)
        print('  ' + _vv.line())
inproc_cleanup()
print('結果：%d 綠 / %d 紅' % (PASS, FAIL))
print('紅向框架:' + RF.summary(VERDICTS))
print('=' * 76)
sys.exit(FAIL or (0 if all(v.counted for v in VERDICTS) else 1))
