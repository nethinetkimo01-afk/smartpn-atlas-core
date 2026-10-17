# -*- coding: utf-8 -*-
r"""A8-1：把六月真檔的訂單**經系統自己的新增路徑**匯入隔離庫，再對 oracle 逐筆對帳。

為什麼要這一步（診斷見前一棒）：`test_a1_oracle_reconcile` 的 ③ 一直紅，
不是 bug，是**覆蓋缺口**——隔離庫 1454 筆製令的 `per_hour_output` 全 NULL，
系統根本算不出完成時數，也就沒有東西可以對。要把真檔訂單帶著小時排量進系統，
讓 `ds04_get_orders` 真的算一次，才驗得到「系統算的 ＝ Jim 真檔算的」。

★三條規矩：
1. **走系統路徑**（`ds04_add_order`／`ds04_update_order`），不直接 INSERT ——
   直接寫表只證明 SQLite 會存數字，證明不了系統的新增與讀取是對的。
2. **基準獨立**：期望值一律取自 `oracle_real_file`（Jim 原始 xlsx），不拿系統欄位互比。
3. **只在隔離複本上跑**，絕不指 recon 本尊。

跑法：
  set ATLAS_DB=<隔離複本>
  set ATLAS_JIM_XLSX=C:\Users\jim\Desktop\<六月進度表>.xlsx
  python flask_backend/tests/test_a8_1_june_orders_reconcile.py
"""
import os, sys, shutil, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
sys.path.insert(0, FB)
sys.path.insert(0, ROOT)

PASS, FAIL = [], []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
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
TAG = 'A81JUN'          # 匯入列的識別（order_no 前綴），方便逐筆撈回來對


def ck(name, cond, extra=''):
    (PASS if cond else FAIL).append(name)
    print('%s %s%s' % ('  [綠]' if cond else '  [紅]', name, ('  ← %s' % (extra,)) if extra else ''))
    return cond


def main():
    src = os.environ.get('ATLAS_DB')
    recon = os.path.join(os.environ.get('ATLAS_RECON_DIR', ''), 'atlas.db')
    if not src or not os.path.exists(src):
        src = recon
    assert os.path.exists(src), 'no source DB；請設 ATLAS_DB 指向隔離複本'
    assert os.path.abspath(src) != os.path.abspath(recon), \
        '拒絕在 recon 本尊上跑寫入測試'
    work = os.path.join(tempfile.gettempdir(), 'a8_1_june.db')
    shutil.copy2(src, work)
    os.environ['ATLAS_DB'] = work
    import database as db
    import migrate
    c = db.get_conn(); migrate.apply_all(c); c.close()
    print('測試 DB（隔離複本的複本）=', work)

    # ── ① 獨立基準（Jim 原始 xlsx，非系統） ─────────────────────────────────
    print('\n【1】獨立基準：六月真檔 oracle')
    import oracle_real_file as orc
    o = orc.load_schedule_oracle()
    orders = o.get('orders') or []
    ck('1-1 oracle 讀得到訂單（基準非空，空集合會讓後面全部假綠）', len(orders) > 0,
       '%d 筆／來源=%s' % (len(orders), o.get('source')))
    rates = {r['rate'] for r in orders}
    ck('1-2 小時排量單一值（否則不可挑一個當代表）', len(rates) == 1, rates)
    RATE = orders[0]['rate']
    ck('1-3 ★完成時數是全程完整精度（RULING-0728D，不可先取整）',
       all(abs(r['done_hours'] - r['qty'] / r['rate']) < 1e-12 for r in orders),
       '例 %s' % (orders[0],))

    # ── ② 經系統路徑匯入 ───────────────────────────────────────────────────
    print('\n【2】經系統自己的新增路徑匯入（不是直接 INSERT）')
    conn = db.get_conn()
    before_n = conn.execute(
        'SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0').fetchone()[0]
    conn.close()
    # ★零損失基準：本批**新增** 23 列，舊列一格都不該被動到。先把舊列逐格拍下來。
    conn = db.get_conn()
    before_rows = {r['id']: (r['qty'], r['per_hour_output'], r['art'], r['order_no'])
                   for r in conn.execute(
                       'SELECT id, qty, per_hour_output, art, order_no FROM ds04_orders')}
    conn.close()
    added, errs = [], []
    for i, r in enumerate(orders):
        res = db.ds04_add_order({
            'dept': 'A81', 'lean': 'A81', 'model_name': '', 'art': '',
            'order_no': '%s-%03d' % (TAG, i), 'qty': int(r['qty']),
            'per_hour_output': r['rate'], 'user': 'a8_1_test',
        })
        (added if res.get('ok') else errs).append(res)
    ck('2-1 23 筆全部新增成功（走 ds04_add_order）', len(added) == len(orders) and not errs,
       '成功 %d／失敗 %d %s' % (len(added), len(errs), errs[:1]))
    conn = db.get_conn()
    after_n = conn.execute(
        'SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0').fetchone()[0]
    conn.close()
    ck('2-2 前提：DB 真的多了 %d 列（不驗這個，後面可能在對空氣）' % len(orders),
       after_n - before_n == len(orders), '%d → %d' % (before_n, after_n))

    print('\n【2c】零損失：新增 23 列，**舊列逐格一格未動**（只加不改）')
    conn = db.get_conn()
    after_rows = {r['id']: (r['qty'], r['per_hour_output'], r['art'], r['order_no'])
                  for r in conn.execute(
                      'SELECT id, qty, per_hour_output, art, order_no FROM ds04_orders')}
    conn.close()
    lost = [i for i in before_rows if i not in after_rows]
    changed = [(i, before_rows[i], after_rows[i]) for i in before_rows
               if i in after_rows and before_rows[i] != after_rows[i]]
    ck('2c-0 前提：舊列數 > 0（否則下面在比空集合）', len(before_rows) > 0, '%d 列' % len(before_rows))
    ck('2c-1 ★沒有任何舊列消失', not lost, '消失 %d 列' % len(lost))
    ck('2c-2 ★★舊列逐格未變（qty／小時排量／art／單號 4 欄 × %d 列）' % len(before_rows),
       not changed, '被動到 %d 列%s' % (len(changed), ('　例：%s' % (changed[:1],)) if changed else ''))
    ck('2c-3 新舊列數差 ＝ 恰好新增的筆數（沒有多冒出來的列）',
       len(after_rows) - len(before_rows) == len(orders),
       '%d → %d（差 %d）' % (len(before_rows), len(after_rows),
                             len(after_rows) - len(before_rows)))

    print('\n【2d】★零損失斷言自己的紅向：刻意動一格舊列，5816 格比對必須抓到')
    print('  （不驗這個，2c 有可能是在比自己——R6：斷言若從未紅過，它可能根本沒在測東西）')

    def snap():
        c2 = db.get_conn()
        s = {r['id']: (r['qty'], r['per_hour_output'], r['art'], r['order_no'])
             for r in c2.execute('SELECT id, qty, per_hour_output, art, order_no FROM ds04_orders')}
        c2.close()
        return s

    def diff_vs_before(now):
        return [i for i in before_rows if i in now and before_rows[i] != now[i]]

    vid = sorted(before_rows)[0]
    old_qty = before_rows[vid][0]
    c2 = db.get_conn()
    c2.execute('UPDATE ds04_orders SET qty = qty + 1 WHERE id=?', (vid,))
    c2.commit(); c2.close()
    try:
        mut_changed = diff_vs_before(snap())
        ck('2d-1 ★動一格舊列的 qty → 逐格比對抓到（不符 1 列）', len(mut_changed) == 1,
           '抓到 %d 列（id=%s，qty %s → %s）' % (len(mut_changed), vid, old_qty, old_qty + 1))
    finally:
        c2 = db.get_conn()
        c2.execute('UPDATE ds04_orders SET qty=? WHERE id=?', (old_qty, vid))
        c2.commit(); c2.close()
    ck('2d-2 還原後不符回到 0 列（證明紅是突變造成的，不是測試壞了）',
       not diff_vs_before(snap()), '不符 %d 列' % len(diff_vs_before(snap())))
    # 另一種壞法：整列被刪掉（消失偵測那條也要證明會紅）
    c2 = db.get_conn()
    victim_row = c2.execute('SELECT * FROM ds04_orders WHERE id=?', (vid,)).fetchone()
    cols = list(victim_row.keys())
    c2.execute('DELETE FROM ds04_orders WHERE id=?', (vid,))
    c2.commit(); c2.close()
    try:
        gone = [i for i in before_rows if i not in snap()]
        ck('2d-3 ★刪掉一列舊資料 → 消失偵測抓到（不是只看得到值變動）', len(gone) == 1,
           '抓到消失 %d 列' % len(gone))
    finally:
        c2 = db.get_conn()
        c2.execute('INSERT INTO ds04_orders (%s) VALUES (%s)'
                   % (','.join(cols), ','.join('?' * len(cols))),
                   tuple(victim_row[c] for c in cols))
        c2.commit(); c2.close()
    now = snap()
    ck('2d-4 還原後：無消失、無變動（回到零損失狀態）',
       not [i for i in before_rows if i not in now] and not diff_vs_before(now),
       '消失 %d／變動 %d' % (len([i for i in before_rows if i not in now]),
                             len(diff_vs_before(now))))

    # ── 2d-1 / 2d-3 紅向(紅向修理隊 C 改):被測 = 產品新增路徑 ds04_add_order「只加不改」──
    #   原寫法:測試自己改庫 / 刪庫再跑自己的比對,ds04_add_order 沒跑(恆等式)。
    #   改成:把 database.ds04_add_order 的原始碼在 commit 前插一句「順手動到舊列」(RF.replace_once,錨點唯一),
    #   行程內換上這個壞版,真的呼叫一次新增,再用 2c 同一套判準(舊列逐格 / 消失)比新增前後。
    import inspect
    _orig_add = db.ds04_add_order
    _add_src = inspect.getsource(_orig_add).replace('\r\n', '\n')
    _ADD_ANCHOR = "        conn.commit()\n        return {'ok': True, 'id': cur.lastrowid}"

    def _red_add(rname, target, bad_stmt, base_rows):
        mech, red = None, []
        bad_src = None
        try:
            bad_src = RF.replace_once(_add_src, _ADD_ANCHOR, '        conn.execute(%r)\n' % bad_stmt + _ADD_ANCHOR)
        except RF.RedInvalid as ex:
            mech = str(ex)
        c3 = db.get_conn()
        vrow = c3.execute('SELECT * FROM ds04_orders WHERE id=?', (vid,)).fetchone()
        vcols = list(vrow.keys())
        c3.close()
        pre = snap()
        try:
            if mech is None:
                exec(compile(bad_src, db.__file__, 'exec'), db.__dict__)
                if db.ds04_add_order is _orig_add:
                    mech = '破壞沒下成功:ds04_add_order 沒被換掉'
            if mech is None:
                res = db.ds04_add_order({'dept': 'A81', 'lean': 'A81', 'order_no': 'RF-2D-PROBE',
                                         'qty': 1, 'per_hour_output': RATE, 'user': 'a8_1_test'})
                post = snap()
                if target == '2c-2':
                    ch2 = [i for i in pre if i in post and pre[i] != post[i]]
                    red = [('2c-2', not ch2, len(ch2))]
                else:
                    lo2 = [i for i in pre if i not in post]
                    red = [('2c-1', not lo2, len(lo2))]
                print('  紅向 %s:壞版 ds04_add_order 回 %s' % (rname, res))
        finally:
            db.ds04_add_order = _orig_add
            c3 = db.get_conn()
            for nid in [i for i in snap() if i not in pre]:
                c3.execute('DELETE FROM ds04_edit_log WHERE order_id=?', (nid,))
                c3.execute('DELETE FROM ds04_orders WHERE id=?', (nid,))
            c3.execute('INSERT OR REPLACE INTO ds04_orders (%s) VALUES (%s)'
                       % (','.join(vcols), ','.join('?' * len(vcols))), tuple(vrow[c] for c in vcols))
            c3.commit(); c3.close()
        return _v(RF.judge(rname, target, RF.observations(base_rows), red, mech))

    _red_add('2d-1 新增路徑順手改舊列 qty(壞版 ds04_add_order)', '2c-2',
             'UPDATE ds04_orders SET qty = qty + 1 WHERE id = %d' % vid, [('2c-2', not changed, len(changed))])
    _red_add('2d-3 新增路徑順手刪舊列(壞版 ds04_add_order)', '2c-1',
             'DELETE FROM ds04_orders WHERE id = %d' % vid, [('2c-1', not lost, len(lost))])
    now = snap()
    ck('2d-5 兩個新增路徑紅向還原後:無消失、無變動、無殘留探針列',
       not [i for i in before_rows if i not in now] and not diff_vs_before(now) and len(now) == len(after_rows),
       '消失 %d／變動 %d／列數 %d vs %d' % (len([i for i in before_rows if i not in now]),
                                       len(diff_vs_before(now)), len(now), len(after_rows)))

    print('\n【2b】紅向：小時排量 0／負／非數字必須被系統拒收（源頭欄守門）')
    # 紅向框架(壞輸入式):正向 = 同一顆 ds04_add_order 吃合法小時排量的回應
    _good = db.ds04_add_order({'dept': 'A81', 'lean': 'A81', 'order_no': 'RF-GOOD-2b',
                               'qty': 100, 'per_hour_output': RATE, 'user': 'a8_1_test'})
    _b2 = RF.observations([('2b-add', bool(_good.get('ok')), (bool(_good.get('ok')), _good.get('error')))])
    if _good.get('ok') and _good.get('id'):
        db.ds04_delete_order(_good['id']) if hasattr(db, 'ds04_delete_order') else None
    for bad, label in ((0, '0'), (-5, '負數'), ('abc', '非數字')):
        res = db.ds04_add_order({'dept': 'A81', 'lean': 'A81', 'order_no': TAG + '-BAD',
                                 'qty': 100, 'per_hour_output': bad, 'user': 'a8_1_test'})
        _v(RF.judge('2b 小時排量 %s' % label, '2b-add', _b2,
                    [('2b-add', bool(res.get('ok')), (bool(res.get('ok')), res.get('error')))]))
        ck('2b-%s 小時排量 %s 被拒' % (label, label), not res.get('ok'), res.get('error'))

    # ── ③ 對帳：系統算的完成時數 ＝ oracle 的 done_hours（逐筆） ─────────────
    print('\n【3】★對帳：系統 ds04_get_orders 算的完成時數 ＝ oracle 的完成時數（逐筆）')
    sys_rows = db.ds04_get_orders() or []
    if isinstance(sys_rows, dict):
        sys_rows = sys_rows.get('orders') or sys_rows.get('rows') or []
    mine = {r.get('order_no'): r for r in sys_rows
            if str(r.get('order_no') or '').startswith(TAG + '-')}
    ck('3-0 前提：系統回得出剛匯入的那 %d 筆' % len(orders), len(mine) == len(orders),
       '撈回 %d 筆' % len(mine))
    key = None
    if mine:
        sample = list(mine.values())[0]
        for k in ('complete_hours', 'done_hours', 'completed_hours', '完成時數'):
            if k in sample:
                key = k
                break
    ck('3-1 前提：系統回傳裡找得到「完成時數」欄（找不到就不是對帳失敗，是沒對到欄）',
       key is not None, '欄名=%s｜可用欄=%s' % (key, list(mine.values())[0].keys() if mine else None))
    if key:
        mism = []
        for i, r in enumerate(orders):
            sr = mine.get('%s-%03d' % (TAG, i))
            got = sr.get(key) if sr else None
            exp = r['done_hours']
            if got is None or abs(float(got) - exp) > 1e-9:
                mism.append((i, exp, got))
        ck('3-2 ★逐筆一致（%d 筆，期望來自 Jim 真檔不是系統自算）' % len(orders),
           not mism, '不符 %d 筆%s' % (len(mism), ('　例：%s' % (mism[:2],)) if mism else ''))
        # 紅向：擾動期望值，同一條判準必須判不符（證明 3-2 不是恆綠）
        pert = []
        for i, r in enumerate(orders):
            sr = mine.get('%s-%03d' % (TAG, i))
            got = sr.get(key) if sr else None
            exp = r['done_hours'] + 1
            if got is None or abs(float(got) - exp) > 1e-9:
                pert.append(i)
        ck('3-3 ★紅向：期望 +1 → 同一判準判不符 %d/%d 筆（證 3-2 非恆綠）' % (len(pert), len(orders)),
           len(pert) == len(orders), '判不符 %d 筆' % len(pert))
        # 3-3 紅向(紅向修理隊 C 改):原本只改測試自己的期望值(恆等式)。改成在產品碼上下破壞:
        #   把 ds04_get_orders 的完成時數退回 RULING-0728D 之前的「先取整」(RF.replace_once 錨點唯一),
        #   行程內換上,真的重跑 ds04_get_orders,用 3-2 同一判準對 oracle。
        import inspect
        _orig_get = db.ds04_get_orders
        _mech3, _red3, _bad_get = None, [], None
        try:
            _bad_get = RF.replace_once(inspect.getsource(_orig_get).replace('\r\n', '\n'),
                                       'ch = qty / php ', 'ch = round(qty / php, 2) ')
        except RF.RedInvalid as ex:
            _mech3 = str(ex)
        try:
            if _mech3 is None:
                exec(compile(_bad_get, db.__file__, 'exec'), db.__dict__)
                if db.ds04_get_orders is _orig_get:
                    _mech3 = '破壞沒下成功:ds04_get_orders 沒被換掉'
            if _mech3 is None:
                _rs = db.ds04_get_orders() or []
                if isinstance(_rs, dict):
                    _rs = _rs.get('orders') or _rs.get('rows') or []
                _mine = {r.get('order_no'): r for r in _rs if str(r.get('order_no') or '').startswith(TAG + '-')}
                _mm = []
                for i, r in enumerate(orders):
                    sr = _mine.get('%s-%03d' % (TAG, i))
                    got = sr.get(key) if sr else None
                    if got is None or abs(float(got) - r['done_hours']) > 1e-9:
                        _mm.append(i)
                _red3 = [('3-2', not _mm, len(_mm))]
        finally:
            db.ds04_get_orders = _orig_get
        _v(RF.judge('3-3 完成時數退回先取整(壞版 ds04_get_orders)', '3-2',
                    RF.observations([('3-2', not mism, len(mism))]), _red3, _mech3))
        ck('3-4 ★完整精度未被取整（qty÷135 多為無限小數，取整就會對不上）',
           any(abs(r['done_hours'] - round(r['done_hours'], 2)) > 1e-9 for r in orders),
           '例 %s' % (orders[0]['done_hours'],))
        # RULING-0728D：完整精度只在**顯示層**取整 → display 欄應是 2 位，值欄不得被它污染
        disp = [r for r in mine.values() if r.get('complete_hours_display') is not None]
        ck('3-5 ★顯示欄取整、值欄保完整精度（雙重取整缺陷的防線）',
           bool(disp) and all(
               abs(float(d['complete_hours']) - round(float(d['complete_hours']), 2)) < 1e-12
               or float(d['complete_hours']) != float(d['complete_hours_display'])
               for d in disp),
           '例 值=%s 顯示=%s' % (disp[0]['complete_hours'], disp[0]['complete_hours_display'])
           if disp else None)

        print('\n【3b】累積完成時數：系統逐筆累加 ＝ 自己重算的累加（衍生欄不落表、讀取端即算）')
        seq = [mine.get('%s-%03d' % (TAG, i)) for i in range(len(orders))]
        seq = [s for s in seq if s]
        run, cum_mis = 0.0, []
        for i, s in enumerate(seq):
            run += float(s[key] or 0)
            got = s.get('cumulative_complete_hours')
            if got is None or abs(float(got) - run) > 1e-6:
                cum_mis.append((i, run, got))
        ck('3b-1 累積欄逐筆等於前面完成時數之和',
           not cum_mis, '不符 %d 筆%s' % (len(cum_mis), ('　例：%s' % (cum_mis[:2],)) if cum_mis else ''))
        ck('3b-2 ★前提：累積欄真的有值（全 None 的話上一條在比空氣）',
           any(s.get('cumulative_complete_hours') is not None for s in seq),
           '有值 %d／%d' % (sum(1 for s in seq if s.get('cumulative_complete_hours') is not None),
                           len(seq)))

    print('\n【4】fail-loud：沒填小時排量的製令，完成時數不得靜默填 0')
    no_php = [r for r in sys_rows if not r.get('per_hour_output')]
    zeroed = [r for r in no_php if r.get(key) == 0] if key else []
    ck('4-0 前提：庫裡確實有「沒填小時排量」的製令', len(no_php) > 0, '%d 筆' % len(no_php))
    ck('4-1 ★它們的完成時數沒有被填 0（未填≠0）', not zeroed, '被填 0 的 %d 筆' % len(zeroed))

    print('\n' + '=' * 66)
    print('綠 %d／紅 %d' % (len(PASS), len(FAIL)))
    print('紅向框架:' + RF.summary(VERDICTS))
    for f in FAIL:
        print('  紅 -', f)
    print('=' * 66)
    return 1 if (FAIL or not all(v.counted for v in VERDICTS)) else 0


if __name__ == '__main__':
    sys.exit(main())
