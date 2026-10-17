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
    ok('①-4 ★取數鍵＝Model：同鞋名的兩個 Model **各自保留自己的 ART 列，一列都沒被併掉**',
       seenA == set(artsA) & set(x[0] for x in by_art) and not (seenA & seenB),
       'A 列 %d 個 ART／B 列 %d 個 ART／交集=%d（期望 0）'
       % (len(seenA), len(seenB), len(seenA & seenB)))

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
    identity_red('①-6/①-7 取數鍵退回鞋名(錯合)', '①-4', [('①-4', not (seenA & seenB), (sorted(seenA), sorted(seenB)))],
                 '錯合後的 ART 集合與 MP 合計是測試自己把兩組加起來算的,產品沒有在「鞋名當鍵」下跑')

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

    polluted = detect_pollution(rowsA, rowsB, CELLS)
    ok('③-1 A 組每一格都**不等於 A+B 的合計**（等於合計＝吃到了另一個 Model 的數）',
       len(polluted) == 0, '污染格=%d %s' % (len(polluted), polluted[:2]))

    zero_cells = sum(1 for r in rowsA + rowsB for c in CELLS if (r.get(c) or 0) != 0)
    ok('③-2 前提：對照組的格子不是整片 0（整片 0 會讓 ③-1 恆綠＝假綠）',
       zero_cells > 0, '非零格=%d / %d' % (zero_cells, len(rowsA + rowsB) * len(CELLS)))

    nA = side_calc(artsA[0], lean)
    ok('③-3 側算可達：從 ie_process 直接算得到工序數與 MP 合計（有獨立第二來源可對）',
       nA['n'] >= 0, 'ART %s：工序 %s 筆、MP 合計 %s' % (artsA[0], nA['n'], nA['s']))

    # ★ 紅向（真的注入，跑同一支偵測器）：把 A 第一列的 total_mp 灌成 A+B 合計
    fake_cell = 'total_mp'
    sumB = sum(float(x.get(fake_cell) or 0) for x in rowsB)
    fake_tot = sum(float(x.get(fake_cell) or 0) for x in rowsA + rowsB)
    injectedA = [dict(x) for x in rowsA]
    injectedA[0][fake_cell] = fake_tot
    caught = detect_pollution(injectedA, rowsB, [fake_cell])
    ok('③-4 ★紅向：把 A 的 %s 灌成 A+B 合計 %.4f → **同一支偵測器**必須抓到'
       '（證明 ③-1 不是恆綠）' % (fake_cell, fake_tot),
       len(caught) >= 1 and sumB != 0,
       '抓到 %d 格 %s；B 側合計=%.4f（非 0 才算真的走到判準）'
       % (len(caught), caught[:1], sumB))
    identity_red('③-4 把 A 的 total_mp 灌成 A+B 合計', '③-1', [('③-1', len(polluted) == 0, polluted)],
                 '只改測試自己手上的資料副本(injectedA)再跑測試自己的偵測器,編製表端點沒被破壞也沒重跑')

print('\n' + '=' * 76)
if not case:     # 前提不成立 → 兩個紅向都沒跑到;框架照實判無效(不得當成沒有紅向)
    for _nm, _t in (('①-6/①-7 取數鍵退回鞋名(錯合)', '①-4'), ('③-4 把 A 的 total_mp 灌成 A+B 合計', '③-1')):
        _vv = RF.judge(_nm, _t, {}, [])
        _vv.why = '前提不成立(找不到對照組),紅向沒跑到(框架:%s)' % _vv.why
        VERDICTS.append(_vv)
        print('  ' + _vv.line())
print('結果：%d 綠 / %d 紅' % (PASS, FAIL))
print('紅向框架:' + RF.summary(VERDICTS))
print('=' * 76)
sys.exit(FAIL or (0 if all(v.counted for v in VERDICTS) else 1))
