#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_bigpack_e2e.py — 一次性大包的跨批端到端驗收（中樞令 2026-07-28）

**為什麼要跨批測**：P-29～P-33 五批各自都全綠，但「改一筆製令 → 勾選表／編製表跟著動」
這種**活來源聯動**只有在五批同時在場時才測得到。各批單獨綠 ≠ 合起來對。

環境（隔離）：serve_sandbox_layout.py → http://127.0.0.1:5401
              （me129_sandbox.db 真形狀拋棄式複本、env=test、kind=test、MIGRATIONS 到 M025）
用法：LAYOUT_BASE=http://127.0.0.1:5401 python test_bigpack_e2e.py
★ 絕不碰 port 5000（本尊）／正式庫／真 129。

規格來源（反臆測律，據實標明）：
  中樞令 2026-07-28 訊息本文。repo 內查無「活來源／9 段／回補 CRUD」的字面規格
  （`grep` 全 repo 0 命中），故以下為**機械可驗的解讀**，逐項寫明：
  ・「編製表 9 段」＝ /api/bianche 每列的 **cutting／stitching／assembly × (ie_mp／moved／mp)
     ＝ 9 個 MP 欄**（實查列 keys 得出；stf_mp／manager_mp 另計，不算在 9 內）。
  ・「活來源聯動」＝ 製令(ds04_orders) 是活的上游，改它 → 編製表同 art+lean 列的 qty 跟著變。
  ・「鎖定解鎖對稱雙向」＝ 鎖上必須真的擋、解鎖必須真的放行；兩個方向各要有紅向。
  ・「衍生欄鎖死」＝ D-25：完成時數不落表、讀取端即算；源頭欄缺 → fail-loud 回 None+pending。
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

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5401')
DB = os.environ.get('SANDBOX_DST',
                    os.path.join(tempfile.gettempdir(), 'layout_sandbox_5401.db'))
MONTH = os.environ.get('E2E_MONTH', '2026-06')

PASS = FAIL = 0
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def _v(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def identity_red(name, target, base_rows, why):
    v = RF.judge(name, target, RF.observations(base_rows), [])
    v.why = '恆等式紅向:%s(框架:%s)' % (why, v.why)
    return _v(v)

# ── 紅向修理(工單 20261017 預防一):D-2c / D-4 改成真的跑產品碼 ─────────────────────
#   上一輪這兩個紅向是恆等式(測試裡換公式重算、改一列副本),編製表產品沒跑 → 框架判無效。
#   現在:把隔離沙盒庫用 SQLite backup API 複製成本行程專用暫存複本,在本行程 import 產品
#   database 模組(不起服務、不佔埠),正向與紅向都呼叫 /api/bianche 背後的 database.get_bianche_data();
#   破壞下在產品碼上(取函式原始碼 → RF.replace_once 換掉那道規則 → 在模組命名空間重新定義,跑完換回)。
#   ★fixture:真形狀沙盒的 Model 表 C/S/A MP 全空 → 九段整片 0(D-3 紅的原因),D-2 在整片 0 上
#     什麼都驗不到。暫存複本上把每個 Model 的 MP 填成明顯是合成的 1.5/2.5/3.5(只寫本行程暫存複本,
#     不寫服務端庫、不寫 secrets),讓 D-2 的「自製 mp == ie_mp − moved／外包裁斷針車 == 0」真的有東西可驗。
_INPROC = {}
SYN_MP = (1.5, 2.5, 3.5)


def inproc_db():
    if 'db' in _INPROC:
        return _INPROC['db']
    d = tempfile.mkdtemp(prefix='redC_bigpack_')
    p = os.path.join(d, 'inproc.db')
    s = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
    t = sqlite3.connect(p)
    s.backup(t)
    s.close()
    t.execute('UPDATE model SET cutting_mp=?, stitching_mp=?, assembly_mp=?', SYN_MP)
    t.commit()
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
        with _op.open(req, timeout=120) as f:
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


def bianche_row(art, lean):
    s, j = call('/api/bianche?month=%s' % MONTH)
    for r in j.get('rows', []):
        if r.get('art') == art and r.get('lean') == lean:
            return r
    return None


print('=' * 74)
print('test_bigpack_e2e — 一次性大包跨批端到端驗收')
print('BASE=%s  DB=%s  MONTH=%s' % (BASE, DB, MONTH))
print('=' * 74)

# ── 前提：環境真的是隔離沙盒、schema 真的到位 ─────────────────────
s, _ = call('/api/login', {'username': 'jim', 'password': 'admin123'})
ok('前提-1 登入隔離沙盒成功', s == 200, 'status=%d' % s)
cols = [r['name'] for r in ro("PRAGMA table_info(ds04_orders)")]
ok('前提-2 M025 源頭欄 per_hour_output 真的在（否則後面全是空測）',
   'per_hour_output' in cols, 'ds04_orders 欄數=%d' % len(cols))
mig = [r['id'] for r in ro('SELECT id FROM schema_migrations ORDER BY id')]
ok('前提-3 MIGRATIONS 已到 M025（沙盒不是過期 schema）',
   'M025' in mig, '最高=%s 共%d支' % (max(mig), len(mig)))
sh, sj = call('/api/health')
ok('前提-4 這是隔離環境不是本尊（env/kind=test）',
   'test' in json.dumps(sj, ensure_ascii=False), json.dumps(sj, ensure_ascii=False)[:120])

# ══════════════════════════════════════════════════════════════
print('\n【A】製令活來源聯動：改一筆製令 → 編製表跟著動')
s, oj = call('/api/ds04/orders?month=%s' % MONTH)
orders = oj.get('rows', [])
ok('A-0 前提：製令表非空（沒有資料就測不出聯動）', len(orders) > 0, '製令 %d 筆' % len(orders))

target = None
for o in orders:
    if o.get('art') and o.get('lean') and bianche_row(o['art'], o['lean']):
        target = o
        break
ok('A-1 前提：找到一筆在編製表有對應列的製令（聯動的兩端都在場）',
   target is not None, '' if not target else 'id=%s art=%s lean=%s qty=%s'
   % (target['id'], target['art'], target['lean'], target.get('qty')))

if target:
    art, lean, oid = target['art'], target['lean'], target['id']
    b0 = bianche_row(art, lean)
    qty0 = int(target.get('qty') or 0)
    bqty0 = b0.get('qty')
    all0 = {(r['art'], r['lean']): r.get('total_mp') for r in call('/api/bianche?month=%s' % MONTH)[1].get('rows', [])}

    newqty = qty0 + 777
    s, r = call('/api/ds04/order/%d' % oid,
                dict(target, qty=newqty, month=MONTH), method='PUT')
    ok('A-2 改製令數量成功（%d → %d）' % (qty0, newqty), s == 200 and r.get('ok'),
       'status=%d resp=%s' % (s, json.dumps(r, ensure_ascii=False)[:80]))

    b1 = bianche_row(art, lean)
    # 紅向框架:改製令(資料面破壞)→ 編製表端點回的 qty;斷言「編製表 qty == 改前值」在改後必須翻紅
    _v(RF.judge('A 改製令 qty +777(活來源)', '編製表qty=原值',
                RF.observations([('編製表qty=原值', True, bqty0)]),
                [('編製表qty=原值', bool(b1) and b1.get('qty') == bqty0, b1.get('qty') if b1 else None)],
                None if (s == 200 and r.get('ok')) else '破壞沒下成功:改製令 API 回 %s %s' % (s, r)))
    ok('A-3 ★活來源：編製表該列 qty **跟著變了**（不是靜態快照）',
       b1 and b1.get('qty') != bqty0 and int(b1.get('qty') or 0) - int(bqty0 or 0) == 777,
       '編製表 qty %s → %s（差 %s）' % (bqty0, b1.get('qty') if b1 else None,
                                     (int(b1.get('qty') or 0) - int(bqty0 or 0)) if b1 else 'n/a'))

    all1 = {(r['art'], r['lean']): r.get('total_mp') for r in call('/api/bianche?month=%s' % MONTH)[1].get('rows', [])}
    moved = [k for k in all0 if k != (art, lean) and all0[k] != all1.get(k)]
    ok('A-4 零損失：**其他列**的 total_mp 一格未動（逐格比，非只比總和）',
       len(moved) == 0, '共比 %d 列，變動列數=%d %s' % (len(all0), len(moved), moved[:3]))

    s, r = call('/api/ds04/order/%d' % oid, dict(target, qty=qty0, month=MONTH), method='PUT')
    b2 = bianche_row(art, lean)
    ok('A-5 ★雙向紅向：改回原值 → 編製表也回原值（證明 A-3 是真連動，不是單向殘留）',
       s == 200 and b2 and b2.get('qty') == bqty0,
       '改回 %d → 編製表 qty=%s（原 %s）' % (qty0, b2.get('qty') if b2 else None, bqty0))

# ══════════════════════════════════════════════════════════════
print('\n【B】鎖定／解鎖對稱雙向紅向（鎖上真的擋、解鎖真的放行）')
s, lk0 = call('/api/ds04/lock?month=%s' % MONTH)
ok('B-0 前提：讀得到鎖狀態', s == 200, json.dumps(lk0, ensure_ascii=False)[:100])
if lk0.get('locked'):
    call('/api/ds04/lock', {'action': 'unlock', 'month': MONTH})

if target:
    s, r = call('/api/ds04/order/%d' % oid, dict(target, qty=qty0, month=MONTH), method='PUT')
    ok('B-1 前提（解鎖態）：改製令**成功**——證明「擋下」不是因為別的原因',
       s == 200 and r.get('ok'), 'resp=%s' % json.dumps(r, ensure_ascii=False)[:80])
    base_b = RF.observations([('改製令放行', bool(s == 200 and r.get('ok')), (s, bool(r.get('ok'))))])

    s, r = call('/api/ds04/lock', {'action': 'lock', 'month': MONTH})
    s2, lk = call('/api/ds04/lock?month=%s' % MONTH)
    ok('B-2 鎖定動作成功且狀態查得到 locked=True', lk.get('locked'),
       json.dumps(lk, ensure_ascii=False)[:100])

    q_before = ro('SELECT qty FROM ds04_orders WHERE id=?', (oid,))[0]['qty']
    s, r = call('/api/ds04/order/%d' % oid,
                dict(target, qty=qty0 + 999, month=MONTH), method='PUT')
    q_after = ro('SELECT qty FROM ds04_orders WHERE id=?', (oid,))[0]['qty']
    _v(RF.judge('B-3 鎖定後改製令', '改製令放行', base_b,
                [('改製令放行', bool(s == 200 and r.get('ok')), (s, bool(r.get('ok'))))],
                None if lk.get('locked') else '破壞沒下成功:鎖定後查到 locked=%s' % lk.get('locked')))
    ok('B-3 ★紅向（鎖上必須真的擋）：鎖定後改製令被拒**且 DB 真的沒被改**',
       (not r.get('ok')) and q_before == q_after,
       'resp.ok=%s DB qty %s → %s' % (r.get('ok'), q_before, q_after))

    s, r = call('/api/ds04/lock', {'action': 'unlock', 'month': MONTH})
    s2, lk = call('/api/ds04/lock?month=%s' % MONTH)
    ok('B-4 解鎖動作成功且狀態 locked=False', not lk.get('locked'),
       json.dumps(lk, ensure_ascii=False)[:100])

    s, r = call('/api/ds04/order/%d' % oid,
                dict(target, qty=qty0, month=MONTH), method='PUT')
    q_end = ro('SELECT qty FROM ds04_orders WHERE id=?', (oid,))[0]['qty']
    ok('B-5 ★對稱紅向（解鎖必須真的放行）：解鎖後改製令**成功**（不是永遠擋＝假安全）',
       s == 200 and r.get('ok') and q_end == qty0,
       'resp.ok=%s DB qty=%s（期望 %s）' % (r.get('ok'), q_end, qty0))

    ok('B-6 零損失：整個鎖／解鎖循環後，該筆製令回到起始值',
       q_end == qty0, 'qty=%s == 起始 %s' % (q_end, qty0))

# 勾選表的鎖也走同一套對稱驗證
# ★ 勾選表有**獨立的登入通道**（/api/allocation/login）——主登入不給它 admin。
#   第一版沒登入就測，拿到 403 卻被我判成「鎖定沒生效」＝假紅（R6：假紅會逼人去關掉斷言）。
sA, meA = call('/api/allocation/login', {'username': 'jim', 'password': 'admin123'})
ok('B-6b 前提：勾選表獨立登入成功（否則後面全是 403 假紅）',
   sA == 200 and (meA.get('ok') or meA.get('user')),
   'status=%d resp=%s' % (sA, json.dumps(meA, ensure_ascii=False)[:90]))
s, al0 = call('/api/allocation/lock?month=%s' % MONTH)
if al0.get('locked'):
    call('/api/allocation/lock', {'action': 'unlock', 'month': MONTH})
s, _ = call('/api/allocation/lock', {'action': 'lock', 'month': MONTH})
s, al1 = call('/api/allocation/lock?month=%s' % MONTH)
ok('B-7 勾選表鎖定生效', al1.get('locked'), json.dumps(al1, ensure_ascii=False)[:90])
s, _ = call('/api/allocation/lock', {'action': 'unlock', 'month': MONTH})
s, al2 = call('/api/allocation/lock?month=%s' % MONTH)
ok('B-8 ★對稱：勾選表解鎖生效（雙向都驗，不只驗鎖）',
   not al2.get('locked'), json.dumps(al2, ensure_ascii=False)[:90])

# ══════════════════════════════════════════════════════════════
print('\n【C】衍生欄鎖死（D-25 源頭欄／衍生欄二分律）')
ok('C-1 衍生欄「完成時數」**不落表**（ds04_orders 無 hours/完成時數 欄）',
   not any(c in cols for c in ('completion_hours', 'hours', 'cum_hours')),
   'ds04_orders 欄=%s' % ','.join(cols))

s, oj = call('/api/ds04/orders?month=%s' % MONTH)
rows = oj.get('rows', [])
derived_keys = [k for k in (rows[0].keys() if rows else []) if 'hour' in k.lower() or 'complet' in k.lower()]
ok('C-2 讀取端即算：API 回傳含衍生欄位（%s）' % ','.join(derived_keys),
   len(derived_keys) > 0, 'row keys=%d' % len(rows[0]) if rows else 'no rows')

# fail-loud：源頭欄缺 → 衍生欄回 None + 指名 pending，不靜默填 0
none_php = [r for r in rows if r.get('per_hour_output') in (None, '', 0)]
if none_php:
    r0 = none_php[0]
    bad = [k for k in derived_keys if k != 'per_hour_output' and r0.get(k) == 0]
    ok('C-3 ★fail-loud：源頭欄缺時衍生欄回 None／pending，**不靜默填 0**',
       len(bad) == 0,
       '樣本 per_hour_output=%r 衍生欄=%s' % (r0.get('per_hour_output'),
                                            {k: r0.get(k) for k in derived_keys}))
else:
    ok('C-3 ★fail-loud（無缺值樣本，據實標為未測）', False, '本庫無 per_hour_output 缺值列 → 測不到')

# ── ★ 回補 CRUD 的真缺口：per_hour_output 改得動嗎 ──
if target:
    php0 = ro('SELECT per_hour_output FROM ds04_orders WHERE id=?', (oid,))[0]['per_hour_output']
    want = 12.5 if php0 != 12.5 else 34.5
    s, r = call('/api/ds04/order/%d' % oid,
                dict(target, per_hour_output=want, month=MONTH), method='PUT')
    php1 = ro('SELECT per_hour_output FROM ds04_orders WHERE id=?', (oid,))[0]['per_hour_output']
    ok('C-4 ★回補 CRUD：**編輯**製令時「小時排量」真的存得進去'
       '（前端 ds04.html 有送這欄；後端 UPDATE 少了它就是靜默不生效）',
       php1 == want, 'API ok=%s；DB per_hour_output %r → %r（期望 %r）'
       % (r.get('ok'), php0, php1, want))

# ══════════════════════════════════════════════════════════════
print('\n【D】編製表 9 段 e2e（cutting／stitching／assembly × ie_mp／moved／mp）')
SEGS = ('cutting', 'stitching', 'assembly')
PARTS = ('ie_mp', 'moved', 'mp')
NINE = ['%s_%s' % (sg, p) for sg in SEGS for p in PARTS]
s, bj = call('/api/bianche?month=%s' % MONTH)
brows = bj.get('rows', [])
ok('D-0 前提：編製表有資料', len(brows) > 0, '%d 列' % len(brows))
missing = [k for k in NINE if brows and k not in brows[0]]
ok('D-1 九段欄位**全部在場**：%s' % ' / '.join(NINE),
   len(missing) == 0, '缺=%s' % (missing or '無'))

# ★ 公式（第一版漏了外包，8 列判紅＝假紅，實查 8 列全部 is_outsource=1 才補上）：
#   外包上工的鞋型，裁斷／針車不投自家人力 → 該段 mp 恆 0，即使 ie_mp > 0。
#   自製：mp == ie_mp − moved（moved ＝ 外移出去的部件）。
def expect_mp(row, sg):
    if row.get('is_outsource') and sg in ('cutting', 'stitching'):
        return 0.0
    return float(row.get('%s_ie_mp' % sg) or 0) - float(row.get('%s_moved' % sg) or 0)


def eval_D2(rows):
    """D-2 判準(服務端正向、行程內正向、紅向共用):逐段逐列對算。"""
    bad = []
    n = 0
    for r in rows:
        for sg in SEGS:
            mp = r.get('%s_mp' % sg)
            if mp is None:
                continue
            n += 1
            if abs(expect_mp(r, sg) - float(mp)) > 0.01:
                bad.append((r.get('art'), r.get('lean'), sg,
                            r.get('%s_ie_mp' % sg), r.get('%s_moved' % sg), mp,
                            'outsource=%s' % r.get('is_outsource')))
    obs = {'checked': n, 'bad': len(bad),
           'sample': sorted(str([b[2], b[3], b[4], b[5], b[6]]) for b in bad)[:5]}
    return ('D-2', len(bad) == 0, obs), bad


_d2, bad_rows = eval_D2(brows)
out_rows = sum(1 for r in brows if r.get('is_outsource'))
ok('D-2 逐段逐列對算：自製 mp == ie_mp − moved；外包裁斷/針車 mp == 0'
   '（%d 列 × 3 段 ＝ %d 格逐格驗）' % (len(brows), len(brows) * 3),
   len(bad_rows) == 0, '不符=%d %s' % (len(bad_rows), bad_rows[:2]))
ok('D-2b 前提：外包列**真的存在**（否則外包那條分支根本沒被走到＝白寫）',
   out_rows > 0, '外包列=%d / %d' % (out_rows, len(brows)))
nz = sum(1 for r in brows for k in NINE if (r.get(k) or 0) != 0)
ok('D-3 前提斷言：九段不是整片 0（整片 0 會讓 D-2 恆綠＝假綠）',
   nz > 0, '九段非零格數=%d / %d' % (nz, len(brows) * 9))

# ★紅向(真的在產品碼上下破壞),行程內跑產品 get_bianche_data():
#   D-2c 拿掉產品「外包 → 裁斷/針車實際 MP 為 0」那道規則(if is_out: → if False:),外包列被當自製算;
#   D-4  產品算裁斷實際 MP 時多灌 +5。兩者觀測值都是 D-2(逐段逐列對算)。
_db = inproc_db()
d2p, _ = eval_D2(_db.get_bianche_data(MONTH).get('rows', []))
_prow = _db.get_bianche_data(MONTH).get('rows', [])
_out_nz = sum(1 for r in _prow if r.get('is_outsource') and float(r.get('cutting_ie_mp') or 0) != 0)
_nz = sum(1 for r in _prow for k in NINE if (r.get(k) or 0) != 0)
ok('D-2p 前提(行程內正向,合成 MP fixture):D-2 綠、九段非零格 > 0、外包且 ie_mp≠0 的列 > 0(否則外包分支走不到)',
   d2p[1] and _nz > 0 and _out_nz > 0,
   'D-2 對算 %d 格不符 %d／九段非零格=%d／外包且 ie_mp≠0 列=%d' % (d2p[2]['checked'], d2p[2]['bad'], _nz, _out_nz))
_base_d2 = RF.observations([d2p])
for _nm, _old, _new in (
        ('D-2c 把外包列當自製算', '            if is_out:\n', '            if False:\n'),
        ('D-4 把一段 mp 灌 +5', '                cut_act  = _act(cut_ie, cut_mv)\n',
         '                cut_act  = (_act(cut_ie, cut_mv) or 0) + 5\n')):
    _res, _mech = run_patched('get_bianche_data', _old, _new,
                              lambda db: [eval_D2(db.get_bianche_data(MONTH).get('rows', []))[0]])
    _vv = _v(RF.judge(_nm, 'D-2', _base_d2, _res or [], _mech))
    if _res:
        print('      紅向那一輪 D-2 觀測值:對算 %d 格、不符 %d 格' % (_res[0][2]['checked'], _res[0][2]['bad']))
    ok('%s ★紅向：產品被弄壞 → D-2 必須翻紅（紅向框架判有效）' % _nm.split()[0], _vv.counted, _vv.why)

tot_bad = []
for r in brows:
    parts = [float(r.get('%s_mp' % sg) or 0) for sg in SEGS]
    parts.append(float(r.get('stf_mp') or 0))
    parts.append(float(r.get('manager_mp') or 0))
    if r.get('total_mp') is not None and abs(sum(parts) - float(r['total_mp'])) > 0.01:
        tot_bad.append((r.get('art'), sum(parts), r.get('total_mp')))
ok('D-5 total_mp == 三段 mp ＋ stf ＋ manager（逐列）',
   len(tot_bad) == 0, '不符=%d %s' % (len(tot_bad), tot_bad[:2]))

# ══════════════════════════════════════════════════════════════
print('\n【E】回補 CRUD：月參／勾選／新增製令 四腿全鏈')
# ★ 月參用**擦寫月**（2099-01），不動任何真實月份——
#   第一版直接寫 2026-06，事後想把 None/None 寫回去復原，被 fail-loud 正確拒收 →
#   我把「拒收」判成紅＝假紅。**正解是別去動真實月份**，而不是把 fail-loud 調鬆。
SCRATCH = '2099-01'
real_before = call('/api/month_params?month=%s' % MONTH)[1]
s, mp0 = call('/api/month_params?month=%s' % SCRATCH)
ok('E-1 月參 Read 成功（擦寫月 %s，未動真實月份）' % SCRATCH, s == 200,
   json.dumps(mp0, ensure_ascii=False)[:100])
s, r = call('/api/month_params', {'month': SCRATCH, 'working_days': 21, 'daily_hours': 9.5})
s, mp1 = call('/api/month_params?month=%s' % SCRATCH)
ok('E-2 月參 Update 生效（21 / 9.5 → 月工時 199.5）',
   mp1.get('working_days') == 21 and float(mp1.get('daily_hours') or 0) == 9.5,
   json.dumps(mp1, ensure_ascii=False)[:100])
# ★ 三態語意（讀碼實得，非臆測；database.py set_month_params._num）：
#   None → 'keep'（不動這欄，供部分更新）　''  → 'set NULL'（真的清空）　數字 → 設值。
#   第一版拿 None 當「清空」測，拿到 keep 就判紅＝**我讀規格錯，不是產品錯**（假紅）。
s, rz = call('/api/month_params', {'month': SCRATCH, 'working_days': 0, 'daily_hours': 9.5})
ok('E-3 ★fail-loud：工作天填 0 **被拒收**（不接受 0／負數，絕不靜默存進去）',
   not rz.get('ok'), 'resp=%s' % json.dumps(rz, ensure_ascii=False)[:110])
s, rk = call('/api/month_params', {'month': SCRATCH, 'daily_hours': 8})
s, mpk = call('/api/month_params?month=%s' % SCRATCH)
ok('E-3b 三態之「keep」：只送 daily_hours，working_days 保持 21 不被清掉',
   mpk.get('working_days') == 21 and float(mpk.get('daily_hours') or 0) == 8,
   json.dumps(mpk, ensure_ascii=False)[:110])
s, rc = call('/api/month_params', {'month': SCRATCH, 'working_days': '', 'daily_hours': ''})
s, mpc = call('/api/month_params?month=%s' % SCRATCH)
ok('E-3c 三態之「清空」（送空字串）：真的清成 None，且 fail-loud 重新指名缺哪一項',
   mpc.get('working_days') is None and mpc.get('daily_hours') is None
   and len(mpc.get('missing') or []) == 2,
   json.dumps(mpc, ensure_ascii=False)[:130])
real_after = call('/api/month_params?month=%s' % MONTH)[1]
ok('E-3b 零損失：整段月參測試期間，**真實月份 %s 的參數一個字沒動**' % MONTH,
   real_before.get('working_days') == real_after.get('working_days')
   and real_before.get('daily_hours') == real_after.get('daily_hours'),
   'before=%s after=%s' % (real_before.get('working_days'), real_after.get('working_days')))

n0 = ro("SELECT COUNT(*) c FROM ds04_orders WHERE is_deleted=0")[0]['c']
s, r = call('/api/ds04/order',
            {'month': MONTH, 'dept': 'E2E', 'lean': 'E2E-L', 'model_name': 'E2E-MODEL',
             'art': 'E2E-ART-0728', 'order_no': 'E2E-0728', 'qty': 100,
             'delivery_date': '2026-08-01', 'per_hour_output': 25})
newid = r.get('id') or r.get('order_id')
n1 = ro("SELECT COUNT(*) c FROM ds04_orders WHERE is_deleted=0")[0]['c']
ok('E-4 製令 Create：新增一筆且列數 %d → %d' % (n0, n1), n1 == n0 + 1 and r.get('ok'),
   'resp=%s' % json.dumps(r, ensure_ascii=False)[:100])

found = ro("SELECT id,qty,per_hour_output FROM ds04_orders WHERE art='E2E-ART-0728' AND is_deleted=0")
ok('E-5 製令 Read：新增即查得到，且四源頭欄都存對（qty=100 / 小時排量=25）',
   len(found) == 1 and found[0]['qty'] == 100 and float(found[0]['per_hour_output'] or 0) == 25,
   '實得=%s' % found)

if found:
    tid = found[0]['id']
    s, r = call('/api/ds04/order/%d' % tid,
                {'month': MONTH, 'dept': 'E2E', 'lean': 'E2E-L', 'model_name': 'E2E-MODEL',
                 'art': 'E2E-ART-0728', 'order_no': 'E2E-0728', 'qty': 250,
                 'delivery_date': '2026-08-01', 'per_hour_output': 40}, method='PUT')
    got = ro("SELECT qty,per_hour_output FROM ds04_orders WHERE id=?", (tid,))[0]
    ok('E-6 製令 Update：qty 100→250 **且** 小時排量 25→40 兩欄都真的改到',
       got['qty'] == 250 and float(got['per_hour_output'] or 0) == 40, '實得=%s' % got)

    s, r = call('/api/ds04/order/%d?month=%s' % (tid, MONTH), method='DELETE')
    n2 = ro("SELECT COUNT(*) c FROM ds04_orders WHERE is_deleted=0")[0]['c']
    ok('E-7 製令 Delete：刪除後列數回到 %d（四腿閉環，測試資料不殘留）' % n0,
       n2 == n0, '刪後=%d resp.ok=%s' % (n2, r.get('ok')))

s, items = call('/api/allocation/items?month=%s&lean=%s' % (MONTH, ''))
ok('E-8 勾選表 Read 可達（回 %d）' % s, s == 200,
   'keys=%s' % list(items.keys())[:6])

print('\n' + '=' * 74)
inproc_cleanup()
print('結果：%d 綠 / %d 紅' % (PASS, FAIL))
print('紅向框架:' + RF.summary(VERDICTS))
print('=' * 74)
sys.exit(FAIL or (0 if all(v.counted for v in VERDICTS) else 1))
