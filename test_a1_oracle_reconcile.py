#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_a1_oracle_reconcile.py — A1 收尾：把獨立 oracle **真的拿去對帳**（不是只印）

── TEST_DOCTRINE 三問自檢 ──────────────────────────────────────────
問一「側算基準從哪來？是不是系統自己算的翻版？」
  → 基準來自 **Jim 的原始進度表 xlsx**（oracle_real_file，路徑走 ATLAS_JIM_XLSX），
    且期望完成時數是 **oracle 自己用 qty÷小時排量重算的**，不是抄真檔那一欄、
    更不是拿 ds04_get_orders 回的欄位互比。**完全獨立於被測系統。**
問二「若把功能改壞，它會不會變紅？」
  → 紅向（2026-10-17 改機制層）：①-2 把 oracle 取數碼的期望公式改壞(+1)後重跑；
    ③-4 把產品 ds04_get_orders 的完成時數改回 RULING-0728D 之前的先取整後重跑；同一支對帳器必須判不符。
    跑法：設 ATLAS_DB=<隔離複本> 對真形狀資料；或不設 ATLAS_DB 加 --synth 用暫存區合成夾具（產品寫入）。
    另有前提斷言：先證明「真的有對到資料」，沒對到就不准宣稱對帳通過（空集合不算綠）。
問三「在驗規格對不對，還是系統自洽？」
  → 驗**規格**：系統算出來的完成時數，是否等於 Jim 的表所定義的 qty ÷ 小時排量。

★ 前置：
    set ATLAS_JIM_XLSX=<6月正式進度表.xlsx>
    set ATLAS_DB=<隔離複本 .db>      ← 絕不指向本尊 production 庫
★ 本檔不印任何料號／訂單號真值（入規27）；只印筆數與數值差異。
"""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

PASS = FAIL = 0
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []


def red(name, tid, base_row, red_row):
    """紅向框架:base_row / red_row = (tid, ok, 被測值)。2026-10-17 起兩個紅向都是機制層破壞
    (RF.replace_once 改壞 oracle 取數碼 / 產品 ds04_get_orders 後真的重跑),不再只擾動測試自己的期望值。"""
    v = RF.judge(name, tid, RF.observations([base_row]), [red_row] if red_row else [])
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('[OK] %s　— %s' % (name, detail))
    else:
        FAIL += 1
        print('[XX] %s　— %s' % (name, detail))


print('=' * 74)
print('test_a1_oracle_reconcile — 獨立 oracle 真對帳（A1 收尾）')
print('=' * 74)

# ── 取得獨立基準 ────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oracle_real_file import load_schedule_oracle, OracleUnavailable  # noqa: E402

try:
    orc = load_schedule_oracle()
except OracleUnavailable as e:
    print('[X] 取不到獨立基準 → **不得改用系統數字頂替**，本檔判紅收工：\n%s' % e)
    sys.exit(2)

ok('前提-1 獨立基準取得成功（來源＝Jim 原始 xlsx，非系統）', True,
   '%d 資料列／%d 筆訂單／小時排量=%s' % (orc['rows'], len(orc['orders']), orc['hourly_rate']))
ok('前提-2 小時排量是單一值（否則逐列取用，不可挑一個當代表）',
   orc['hourly_rate'] is not None, '出現過的值=%s' % orc['hourly_rate_values'])
ok('前提-3 基準本身**非空**（空集合會讓後面全部假綠）',
   len(orc['orders']) > 0 and len(orc['done_expect']) > 0,
   'orders=%d done_expect=%d' % (len(orc['orders']), len(orc['done_expect'])))

# ── ① oracle 自算 vs 真檔原欄：兩邊都不是系統算的 ──────────────
pairs = [(o, e) for o, e in zip(orc['orders'], orc['done_expect'])
         if o.get('done_hours') is not None and e is not None]
ok('①-0 前提：真檔「完成時數」欄有值可對（%d 筆）' % len(pairs), len(pairs) > 0)
bad1 = [(round(o['qty']), round(o['done_hours'], 6), round(e, 6))
        for o, e in pairs if abs(o['done_hours'] - e) > 1e-6]
ok('①-1 我重算的 qty÷小時排量 == 真檔「完成時數」欄（逐筆 %d 筆）' % len(pairs),
   len(bad1) == 0, '不符=%d %s' % (len(bad1), bad1[:2]))

# ★紅向(2026-10-17 紅向修理隊 D 改寫):舊版只把「測試自己的期望值」+1,被測值兩輪相同 → 框架判無效(恆等式)。
#   改為機制層:在 oracle_real_file 的原始碼上用 RF.replace_once 把「qty÷小時排量」改成「qty÷小時排量 + 1」,
#   重新執行 load_schedule_oracle(真的跑被破壞的取數碼),觀測值 = 逐筆 (真檔完成時數, 期望完成時數) 配對。
def _pairs_obs(o_):
    pp = [(o, e) for o, e in zip(o_['orders'], o_['done_expect'])
          if o.get('done_hours') is not None and e is not None]
    return pp, [(round(o['done_hours'], 6), round(e, 6)) for o, e in pp]


_ORF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'oracle_real_file.py')
_mech1, orc_red = None, None
try:
    with open(_ORF, encoding='utf-8') as _f:
        _src1 = _f.read()
    _src1 = RF.replace_once(_src1, "done_expect.append(o['qty'] / rate if rate else None)",
                            "done_expect.append(o['qty'] / rate + 1.0 if rate else None)")
    _ns1 = {'__name__': 'oracle_real_file_red', '__file__': _ORF}
    exec(compile(_src1, _ORF, 'exec'), _ns1)
    orc_red = _ns1['load_schedule_oracle']()
except RF.RedInvalid as _ex:
    _mech1 = str(_ex)
_, _obs1 = _pairs_obs(orc)
if orc_red is not None:
    pairs_r, _obs1r = _pairs_obs(orc_red)
    bad1_probe = [1 for o, e in pairs_r if abs(o['done_hours'] - e) > 1e-6]   # 同一條判準(同 ①-1)
    red_row1 = ('①-1', len(bad1_probe) == 0, _obs1r)
else:
    bad1_probe, red_row1 = [], None
v12 = RF.judge('①-2 ★紅向：期望公式被改壞(+1)', '①-1', RF.observations([('①-1', len(bad1) == 0, _obs1)]),
               [red_row1] if red_row1 else [], _mech1)
VERDICTS.append(v12)
print('  ' + v12.line())
ok('①-2 ★紅向：oracle 取數碼的期望公式被改壞(+1) → 同一條判準判不符 %d/%d 筆（證非恆綠；框架判有效才算）'
   % (len(bad1_probe), len(pairs)),
   v12.counted and len(bad1_probe) == len(pairs) and len(pairs) > 0, '框架 %s' % v12.state)

# ── ② 累積：我逐列累加 vs 真檔「排程累積工作時數」欄 ────────────
cum_pairs = list(zip(orc['sched_cum'], orc['sched_cum_calc']))
ok('②-0 前提：真檔累積欄有值（%d 筆）' % len(orc['sched_cum']), len(orc['sched_cum']) > 0)
bad2 = [(a, b) for a, b in cum_pairs if abs(a - b) > 1e-6]
ok('②-1 我逐列累加的工作時數 == 真檔「排程累積工作時數」欄',
   len(bad2) == 0, '比 %d 筆，不符=%d %s' % (len(cum_pairs), len(bad2), bad2[:2]))

# ── ③ 真對帳：拿獨立期望去對**系統**算出來的完成時數 ─────────────
print('\n── ③ 對系統：ds04_get_orders 的完成時數（這一步才是 A1 的重點）──')
db_path = os.environ.get('ATLAS_DB')
_SYNTH = '--synth' in sys.argv and not db_path
if _SYNTH:
    # 合成夾具(2026-10-17 紅向修理隊 D):明確給 --synth 且未設 ATLAS_DB 時,在暫存目錄自己造隔離庫,
    # 用產品 init_db + ds04_add_order 寫入 120 筆有小時排量 + 5 筆沒填的合成製令(假鞋名/假單號,不含 ART 樣式)。
    # 只驗「系統公式 == oracle 公式」與紅向;不宣稱對到真資料(真資料覆蓋率仍以 ATLAS_DB 跑為準)。
    import tempfile
    import atexit
    import shutil
    _tmpd = tempfile.mkdtemp(prefix='a1_oracle_synth_')
    atexit.register(shutil.rmtree, _tmpd, True)
    db_path = os.path.join(_tmpd, 'a1_oracle_synth.db')
    os.environ['ATLAS_DB'] = db_path
    print('[合成夾具] ATLAS_DB=%s' % db_path)
if not db_path:
    ok('③-0 前提：需設 ATLAS_DB 指向**隔離複本**（絕不指本尊）', False,
       '未設 ATLAS_DB → 本節無法執行。**據實判紅，不跳過、不宣稱通過**')
else:
    ok('③-0 前提：ATLAS_DB 已設且非本尊 production 庫', 'data\\atlas.db' not in db_path,
       db_path)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
    import database as db  # noqa: E402
    if _SYNTH:
        db.init_db()
        _rate = orc['hourly_rate'] or 135.0
        _addok = 0
        for _i in range(125):
            _r = db.ds04_add_order({'dept': '合成部', 'lean': 'L%d' % (_i % 3 + 1), 'model_name': 'ZZ假鞋型%d' % (_i % 7),
                                    'order_no': 'FAKE-%04d' % _i, 'qty': 37 + 13 * _i,
                                    'per_hour_output': (_rate if _i < 120 else None)})
            _addok += 1 if _r.get('ok') else 0
        ok('③-S 合成夾具：產品 ds04_add_order 寫入 125 筆（120 有小時排量／5 筆未填）', _addok == 125, '成功 %d' % _addok)

    rows = db.ds04_get_orders().get('rows', [])
    ok('③-1 前提：系統回得出製令列（%d 筆）' % len(rows), len(rows) > 0)

    # ★ 對帳設計修正（2026-07-28）：第一版用「真檔的 qty」去 join 系統的列，
    #   結果只對到 1 筆（真因：沙盒 1454 筆裡 per_hour_output 非 NULL 的只有 1 筆），
    #   12/12 全綠卻**只測到 1 筆**——那不是「測過了」，是「測到一筆」。
    #   正解：oracle 給的是**規格（公式）**，不是只有那 23 個值。
    #   拿公式去對**每一筆有小時排量的列**，覆蓋率才是真的。
    #   （公式來源仍是 Jim 真檔：完成時數 ＝ 訂單數量 ÷ 小時排量，①-1 已逐筆驗過該公式成立。）
    have_rate = [r for r in rows if r.get('per_hour_output')]
    ok('③-2 前提：**真的有足量資料可對**（%d / %d 筆有小時排量）'
       '——覆蓋率太低就不准宣稱對帳通過' % (len(have_rate), len(rows)),
       len(have_rate) >= 100,
       '有小時排量 %d 筆（%.1f%%）；<100 筆視為樣本不足'
       % (len(have_rate), 100.0 * len(have_rate) / max(1, len(rows))))

    mismatch, pending_bad = [], []
    for r in have_rate:
        q, php = r.get('qty'), float(r['per_hour_output'])
        sys_done = r.get('complete_hours')
        if q is None:
            continue
        expect = q / php
        if sys_done is None or abs(float(sys_done) - expect) > 1e-6:
            mismatch.append((round(q), sys_done, round(expect, 4)))
    ok('③-3 系統的完成時數 == 數量 ÷ 小時排量（逐筆 %d 筆，公式來自 Jim 真檔）'
       % len(have_rate),
       len(mismatch) == 0, '不符=%d %s' % (len(mismatch), mismatch[:2]))

    # ★紅向(2026-10-17 紅向修理隊 D 改寫):舊版只擾動測試自己的期望值,系統完成時數兩輪相同 → 框架判無效(恆等式)。
    #   改為機制層打在產品碼上:取 database.ds04_get_orders 原始碼,RF.replace_once 把完整精度
    #   「ch = qty / php」改回 RULING-0728D 之前的「先取整」寫法 round(qty / php, 2),行程內換函式後重跑
    #   ds04_get_orders,觀測值 = 系統完成時數;跑完換回原函式。
    import inspect
    _mech3, rows_r = None, None
    _orig_fn = db.ds04_get_orders
    try:
        _src3 = inspect.getsource(_orig_fn)
        _src3 = RF.replace_once(_src3, 'ch = qty / php ', 'ch = round(qty / php, 2) ')
        _ns3 = dict(db.__dict__)
        exec(compile(_src3, db.__file__, 'exec'), _ns3)
        rows_r = _ns3['ds04_get_orders']().get('rows', [])
    except RF.RedInvalid as _ex:
        _mech3 = str(_ex)
    finally:
        db.ds04_get_orders = _orig_fn

    def _mism(rs):
        out = []
        for r in rs:
            if not r.get('per_hour_output') or r.get('qty') is None:
                continue
            sd, ex = r.get('complete_hours'), r['qty'] / float(r['per_hour_output'])
            if sd is None or abs(float(sd) - ex) > 1e-6:
                out.append(r.get('id'))
        return out
    _obs3 = [r.get('complete_hours') for r in have_rate]   # 被測值 = 系統完成時數
    if rows_r is not None:
        have_rate_r = [r for r in rows_r if r.get('per_hour_output')]
        probe_bad = len(_mism(have_rate_r))                 # 同一條判準(同 ③-3)
        red_row3 = ('③-3', probe_bad == 0, [r.get('complete_hours') for r in have_rate_r])
    else:
        probe_bad, red_row3 = 0, None
    v34 = red('③-4 ★紅向：產品完成時數改回先取整', '③-3', ('③-3', len(mismatch) == 0, _obs3), red_row3) \
        if _mech3 is None else RF.judge('③-4 ★紅向：產品完成時數改回先取整', '③-3',
                                        RF.observations([('③-3', len(mismatch) == 0, _obs3)]), [], _mech3)
    if _mech3 is not None:
        VERDICTS.append(v34); print('  ' + v34.line())
    ok('③-4 ★紅向：產品 ds04_get_orders 完成時數改回先取整 → 同一判準判不符 %d/%d 筆（證 ③-3 非恆綠；框架判有效才算）'
       % (probe_bad, len(have_rate)),
       v34.counted and probe_bad > 0 and len(have_rate) > 0, '框架 %s' % v34.state)

    # ★fail-loud 對照：沒有小時排量的列，完成時數必須是 None＋指名，不可靜默填 0
    no_rate = [r for r in rows if not r.get('per_hour_output')]
    if no_rate:
        zero_filled = [r for r in no_rate if r.get('complete_hours') == 0]
        ok('③-5 fail-loud：無小時排量的 %d 筆，完成時數**不得靜默填 0**' % len(no_rate),
           len(zero_filled) == 0, '被填 0 的=%d' % len(zero_filled))

print('\n' + '=' * 74)
print('結果：%d 綠 / %d 紅' % (PASS, FAIL))
print('=' * 74)
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(FAIL)
