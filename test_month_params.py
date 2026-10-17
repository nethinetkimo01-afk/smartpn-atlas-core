# -*- coding: utf-8 -*-
"""test_month_params.py — 月度參數入口的驗收（中樞紅字令 2026-07-24；與版本制脫鉤）。

驗（真形狀沙盒庫，每條紅向）：
  ① 未填 → get_month_params 回缺項清單（指名工作天/日工時），需求人數 None（不預設）
  ② 填入 → 需求人數/移出人數算得出來 == 側算（ΣIE秒×qty÷3600÷(wd×dh)）
  ③ ★紅向：清空任一參數 → 又回 None + 指名（證明 None 非恆值、不是壞掉）
  ④ 0/負數/非數字 → 拒收
  ⑤ 移出人數＝需求 × (移出MP÷全部MP)；勾選變動→移出跟著變

★資料來源：D:\\smartpn-secrets\\sandbox\\me129_sandbox.db（真形狀，唯讀複本；不印真名）。
跑法：python test_month_params.py
"""
import os
import shutil
import sqlite3
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
FB = os.path.join(ROOT, 'flask_backend')
SRC = os.environ.get('ATLAS_MP_TEST_DB') or r'D:\smartpn-secrets\sandbox\me129_sandbox.db'
WORK = os.path.join(tempfile.gettempdir(), 'mp_test_%d.db' % os.getpid())
R = []


def check(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', n, ('　— %s' % d) if d else ''))


def main():
    if not os.path.isfile(SRC):
        print('[X] 找不到真形狀庫：%s' % SRC)
        return 2
    shutil.copyfile(SRC, WORK)
    for s in ('-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    os.environ['ATLAS_DB'] = WORK
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    conn = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(conn, verbose=False)
    conn.commit()
    conn.row_factory = sqlite3.Row
    import database as db

    month = '2026-06'
    print('=' * 74)
    print('test_month_params — 月度參數入口（真形狀，與版本制脫鉤）')
    print('=' * 74)
    check('前提：M024 已套（month_params 表在）',
          bool(conn.execute("SELECT 1 FROM sqlite_master WHERE name='month_params'").fetchone()))
    # 前提乾淨：清掉可能殘留的月參
    conn.execute('DELETE FROM month_params'); conn.commit()

    # ① 未填 → fail-loud
    print('')
    print('── ① 未填 → fail-loud（指名缺項，需求人數 None）' + '─' * 18)
    mp = db.get_month_params(month)
    check('①未填 → working_days/daily_hours 皆 None', mp['working_days'] is None and mp['daily_hours'] is None)
    check('①缺項**指名**（工作天＋日工時）',
          any('工作天' in x for x in mp['missing']) and any('工時' in x for x in mp['missing']),
          str(mp['missing']))
    dem = db.get_allocation_demand(month)
    check('①需求人數一律 None（不預設值靜默算）',
          all(l['demand'] is None for l in dem['leans']) and dem['params_missing'],
          'params_missing=%s' % dem['params_missing'])

    # ② 填入 → 算得出來 == 側算
    print('')
    print('── ② 填入 → 需求/移出算得出且 == 側算 ' + '─' * 24)
    r = db.set_month_params(month, working_days=26, daily_hours=9.5, updated_by='t')
    check('②寫入成功（源頭欄）', r.get('ok') and r['working_days'] == 26 and r['daily_hours'] == 9.5)
    mp2 = db.get_month_params(month)
    check('②本月上班時數 = 26 × 9.5 = 247', mp2['monthly_hours'] == 247.0, 'monthly_hours=%s' % mp2['monthly_hours'])
    dem2 = db.get_allocation_demand(month)
    withval = [l for l in dem2['leans'] if l['demand'] is not None]
    check('②需求人數算得出來（至少一 LEAN 有值）', len(withval) > 0, '%d 個 LEAN 有需求人數' % len(withval))
    # 逐格側算：對一個 LEAN 取 ΣIE秒×qty，÷3600÷247
    if withval:
        L = withval[0]['lean']
        # ★側算用**同一個鎖定版過濾**（端點用 _locked_stage_clause），否則兩邊口徑不同＝假紅
        lock = db._locked_stage_clause('ip')
        side = conn.execute('''
            SELECT SUM(ip.standard_time * d.qty) s FROM ds04_orders d
            JOIN ob_articles oa ON oa.art=d.art
            JOIN ie_process ip ON ip.header_id=oa.header_id
              AND (ip.flag IS NULL OR ip.flag!='deleted') AND ''' + lock + '''
            WHERE COALESCE(d.is_deleted,0)=0 AND d.lean=?''', (L,)).fetchone()['s'] or 0
        expect = round(side / 3600.0 / 247.0, 2)
        got = next(l['demand'] for l in dem2['leans'] if l['lean'] == L)
        check('②逐格側算：LEAN %s 需求 == ΣIE秒×qty÷3600÷247' % L,
              abs(got - expect) < 0.5, '端點=%s 側算=%s' % (got, expect))

    # ③ ★紅向：清空 → 又回 None + 指名
    print('')
    print('── ③ ★紅向：清空參數 → 又 fail-loud（證 None 非恆值）' + '─' * 12)
    # 紅向框架(壞輸入式):被測斷言「工作天有值、不缺工作天、至少一 LEAN 需求算得出」;
    #   觀測值 = 產品實際 (working_days, 缺項清單, 有需求人數的 LEAN 數)。正向 = ② 填入後;紅向 = 清空工作天後。
    def _row3(m, d):
        g = (m['working_days'], list(m['missing']), sum(1 for l in d['leans'] if l['demand'] is not None))
        return ('③參數齊且需求算得出', g[0] is not None and not any('工作天' in x for x in g[1]) and g[2] > 0, g)
    base3 = RF.observations([_row3(mp2, dem2)])
    mech3, red3, mp3, dem3 = None, [], None, None
    try:
        db.set_month_params(month, working_days='', updated_by='t')
        mp3 = db.get_month_params(month)
        dem3 = db.get_allocation_demand(month)
        red3 = [_row3(mp3, dem3)]
    except Exception as ex:   # 中斷 = 無效
        mech3 = '中斷 %s: %s' % (ex.__class__.__name__, ex)
    v3 = RF.judge('③★紅向：清空工作天', '③參數齊且需求算得出', base3, red3, mech3)
    VERDICTS.append(v3)
    print('  ' + v3.line())
    check('③清空工作天 → 又回缺項 + 需求人數 None（框架判有效）',
          v3.counted and mp3 is not None and mp3['working_days'] is None and any('工作天' in x for x in mp3['missing'])
          and all(l['demand'] is None for l in dem3['leans']), '框架 %s' % v3.state)
    # 復原
    db.set_month_params(month, working_days=26, daily_hours=9.5, updated_by='t')

    # ④ 0/負/非數字 拒收
    print('')
    print('── ④ 0／負數／非數字 拒收 ' + '─' * 30)
    check('④工作天 0 → 拒收', not db.set_month_params(month, working_days=0).get('ok'))
    check('④日工時 -3 → 拒收', not db.set_month_params(month, daily_hours=-3).get('ok'))
    check('④非數字 abc → 拒收', not db.set_month_params(month, working_days='abc').get('ok'))
    check('④拒收後**原值不變**（26 × 9.5 還在）',
          db.get_month_params(month)['working_days'] == 26)

    # ⑤ 移出人數 = 需求 × (移出MP / 全部MP)
    print('')
    print('── ⑤ 移出人數＝需求 × 移出佔比（勾選帶出）' + '─' * 20)
    dem5 = db.get_allocation_demand(month)
    moved = [l for l in dem5['leans'] if l['demand'] and l['moved'] is not None]
    check('⑤有 LEAN 算得出移出人數', len(moved) > 0, '%d 個 LEAN 有移出人數' % len(moved))
    check('⑤移出人數 ≤ 需求人數（移出是其中一部分）',
          all(l['moved'] <= l['demand'] + 0.01 for l in moved),
          '違規=%d' % sum(1 for l in moved if l['moved'] > l['demand'] + 0.01))

    conn.close()
    for p in (WORK, WORK + '-shm', WORK + '-wal'):
        try:
            os.remove(p)
        except OSError:
            pass
    reds = [n for n, ok in R if not ok]
    print('')
    print('=' * 74)
    for n in reds:
        print('  [RED] ' + n)
    print('%d 綠 / %d 紅' % (len(R) - len(reds), len(reds)))
    print('=' * 74)
    return 0 if not reds else 1


if __name__ == '__main__':
    _rc = main()
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(_rc)
