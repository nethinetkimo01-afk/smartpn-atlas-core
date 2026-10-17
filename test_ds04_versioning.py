# -*- coding: utf-8 -*-
"""test_ds04_versioning.py — DS-04 版本制接線的驗收（中樞裁定 2026-07-24#4）。

驗六件事，每件都有紅向對照：
  ① 匯入**必填版本名**（沒名字擋下，不靜默建一個無名版本）
  ② 匯入＝**建立一個版本**，**舊版原地不動**（不再整表覆蓋 ← 七月被蓋掉的坑從根消失）
  ③ **現用版驅動全鏈**：切版後，編製表／明細看到的是那一版（不是混在一起、也不是空的）
  ④ 月度參數**隨版本存**（工作天／每日工時＝源頭欄）
  ⑤ 沒填月參 → **fail-loud**：`working_hours`／`total_manhours`／效率全部 None ＋ `missing_params` **指名**
  ⑥ 填了月參 → 同一條鏈算得出來（＝證明 ⑤ 的 None 不是恆值）

★環境：**合成庫**（schema.sql + migrate 建，種少量列），跨機可攜、零真資料。
跑法：python test_ds04_versioning.py
"""
import os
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
WORK = os.path.join(tempfile.gettempdir(), 'ds04_ver_test_%d.db' % os.getpid())
RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def red(name, tid, base_row, red_fn):
    """紅向框架(壞輸入式):base_row = 正向那次的 (tid, ok, 產品實際值);red_fn() 回紅向同形狀列。中斷 = 無效。"""
    mech, red_res = None, []
    try:
        red_res = [red_fn()]
    except Exception as ex:
        mech = '中斷 %s: %s' % (ex.__class__.__name__, ex)
    v = RF.judge(name, tid, RF.observations([base_row]), red_res, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def rec(dept, lean, model, art, order_no, qty):
    return {'部門': dept, 'LEAN': lean, '鞋型名稱': model, 'ART': art,
            '訂單號': order_no, '數量': qty, '交期': '2026-08-01', '外包鞋面': 'N'}


def main():
    for p in (WORK, WORK + '-shm', WORK + '-wal'):
        try:
            os.remove(p)
        except OSError:
            pass
    os.environ['ATLAS_DB'] = WORK
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    conn = sqlite3.connect(WORK)
    conn.executescript(open(os.path.join(FB, 'schema.sql'), encoding='utf-8').read())
    conn.commit()
    import migrate
    migrate.apply_all(conn, verbose=False)
    conn.commit()
    conn.row_factory = sqlite3.Row
    import database as db

    print('=' * 74)
    print('test_ds04_versioning — DS-04 版本制接線（合成庫，零真資料）')
    print('=' * 74)
    check('前提：M021 已套（ds04_version 表 + ds04_orders.version_id 都在）',
          bool(conn.execute("SELECT 1 FROM sqlite_master WHERE name='ds04_version'").fetchone())
          and 'version_id' in {r[1] for r in conn.execute('PRAGMA table_info(ds04_orders)')})
    check('前提：全新庫沒有任何版本（不會憑空生一個假版本）',
          conn.execute('SELECT COUNT(*) FROM ds04_version').fetchone()[0] == 0)

    # ── ① 必填版本名 ────────────────────────────────────────────────────
    print('')
    print('── ① 匯入必填版本名 ' + '─' * 40)
    r = db.ds04_import([rec('C', '1A', '合成鞋型甲', 'TESTART-1', 'PO1', 100)], user='t')
    check('①沒填名字 → 擋下並講清楚為什麼', not r.get('ok') and '版本名稱必填' in (r.get('error') or ''),
          r.get('error', '')[:60])
    check('①擋下時**一列都沒進去**（不是先寫再說）',
          conn.execute('SELECT COUNT(*) FROM ds04_orders').fetchone()[0] == 0)

    # ── ② 匯入＝建版本；舊版不動 ────────────────────────────────────────
    print('')
    print('── ② 匯入＝建立一個版本，舊版原地不動 ' + '─' * 26)
    r1 = db.ds04_import([rec('C', '1A', '合成鞋型甲', 'TESTART-1', 'PO1', 100),
                         rec('C', '1A', '合成鞋型甲', 'TESTART-2', 'PO2', 200)], user='t',
                        version_name='第1版')
    check('②第一次匯入成功並建了版本', r1.get('ok') and r1.get('versioned') and r1.get('version_id'),
          '版本=%s 筆數=%s' % (r1.get('version_name'), r1.get('count')))
    v1 = r1['version_id']
    r2 = db.ds04_import([rec('C', '1A', '合成鞋型甲', 'TESTART-1', 'PO1', 999),
                         rec('C', '2A', '合成鞋型乙', 'TESTART-9', 'PO3', 50)], user='t',
                        version_name='第2版')
    check('②第二次匯入成功（另一版）', r2.get('ok'), '版本=%s' % r2.get('version_name'))
    v2 = r2['version_id']
    n1 = conn.execute('SELECT COUNT(*) FROM ds04_orders WHERE version_id=?', (v1,)).fetchone()[0]
    n2 = conn.execute('SELECT COUNT(*) FROM ds04_orders WHERE version_id=?', (v2,)).fetchone()[0]
    check('②★舊版原地不動：第1版仍有 2 列（舊行為會 DELETE 全表 → 這裡會變 0）', n1 == 2, 'v1=%d 列' % n1)
    check('②第2版有 2 列', n2 == 2, 'v2=%d 列' % n2)
    check('②現用版＝最後匯入那一版',
          (conn.execute('SELECT id FROM ds04_version WHERE is_current=1').fetchone() or [None])[0] == v2)
    check('②重名擋下（版本不覆蓋版本）',
          not db.ds04_import([rec('C', '1A', '合成鞋型甲', 'TESTART-1', 'PO1', 1)], user='t',
                             version_name='第1版').get('ok'))

    # ── ③ 現用版驅動全鏈 ────────────────────────────────────────────────
    print('')
    print('── ③ 現用版驅動全鏈（編製表／明細看到的是同一版）' + '─' * 18)
    d2 = db.get_bianzhi_detail('2026-06')
    rows2 = [m for lg in d2['leans'] for m in lg['models']]
    qty2 = sum(m['qty'] or 0 for m in rows2)
    o2 = db.ds04_get_orders()
    check('③現用版＝第2版時：編製表 Σqty ＝ 第2版的量（999+50=1049）', qty2 == 1049, 'Σqty=%s' % qty2)
    check('③明細列表也只給第2版（2 列）', len(o2.get('rows', [])) == 2, '%d 列' % len(o2.get('rows', [])))
    db.set_current_ds04_version(v1, user='t')
    d1 = db.get_bianzhi_detail('2026-06')
    qty1 = sum(m['qty'] or 0 for lg in d1['leans'] for m in lg['models'])
    o1 = db.ds04_get_orders()
    check('③切回第1版：編製表 Σqty 變成第1版的量（100+200=300）', qty1 == 300, 'Σqty=%s' % qty1)
    check('③明細列表同步切回第1版（2 列且不含第2版的 ART）',
          len(o1.get('rows', [])) == 2 and all(r['art'] != 'TESTART-9' for r in o1['rows']))
    # 紅向框架:被測斷言「編製表 Σqty == 1049(第2版)」;觀測值 = get_bianzhi_detail 實際 Σqty。
    #   正向 = 現用第2版那次;紅向 = 切到第1版那次(壞輸入:換版)。
    v3 = red('★紅向③：切到第1版', '③Σqty==1049', ('③Σqty==1049', qty2 == 1049, qty2),
             lambda: ('③Σqty==1049', qty1 == 1049, qty1))
    check('★紅向③：同一個端點在兩版之間給出**不同**的數字（證明切版真的驅動了鏈，不是擺設；框架判有效）',
          v3.counted and qty1 != qty2, '框架 %s／第1版 %s ／ 第2版 %s' % (v3.state, qty1, qty2))

    # ── ④⑤⑥ 月度參數隨版本 + fail-loud ────────────────────────────────
    print('')
    print('── ④⑤⑥ 月度參數隨版本存 + 沒填就 fail-loud ' + '─' * 20)
    s0 = db.get_bianzhi_summary('2026-06')
    m0 = s0.get('monthly', {})
    check('⑤未填月參 → working_hours 是 None（不用預設值頂替）', m0.get('working_hours') is None,
          'working_hours=%s' % m0.get('working_hours'))
    check('⑤未填月參 → total_manhours／planned_eff／actual_eff 全部 None',
          m0.get('total_manhours') is None and m0.get('planned_eff') is None
          and m0.get('actual_eff') is None,
          'mh=%s eff=%s' % (m0.get('total_manhours'), m0.get('planned_eff')))
    check('⑤缺項要**指名**（不是只說「沒有」）',
          any('工作天' in x for x in m0.get('missing_params', []))
          and any('工時' in x for x in m0.get('missing_params', [])),
          str(m0.get('missing_params'))[:80])
    check('⑤來源標明為 ds04_version（月參隨版）', m0.get('param_source') == 'ds04_version',
          m0.get('param_source'))
    r = db.set_ds04_version_params(v1, working_days=26, daily_hours=9.5, user='t')
    check('④月參寫得進去（源頭欄，隨版本）', r.get('ok') and r.get('working_days') == 26,
          str({k: r.get(k) for k in ('working_days', 'daily_hours')}))
    s1 = db.get_bianzhi_summary('2026-06')
    m1 = s1.get('monthly', {})
    check('⑥填了之後同一條鏈算得出來：working_hours ＝ 26 × 9.5 ＝ 247',
          m1.get('working_hours') == 247.0, 'working_hours=%s' % m1.get('working_hours'))
    check('⑥缺項清單清空', not m1.get('missing_params'), str(m1.get('missing_params')))
    # 紅向框架:被測斷言「working_hours == 247 且無缺項」;觀測值 = get_bianzhi_summary 實際 (working_hours, missing_params)。
    #   正向 = 填了月參那次(m1);紅向 = 把工作天清空後(壞輸入:源頭欄空白)。
    def _row5(m):
        g = (m.get('working_hours'), list(m.get('missing_params') or []))
        return ('⑥working_hours==247', g[0] == 247.0 and not g[1], g)
    _clr = {}

    def _red5():
        _clr['ok'] = db.set_ds04_version_params(v1, working_days='', user='t').get('ok')
        return _row5(db.get_bianzhi_summary('2026-06')['monthly'])
    v5 = red('★紅向⑤：把工作天清空', '⑥working_hours==247', _row5(m1), _red5)
    m5 = db.get_bianzhi_summary('2026-06')['monthly']
    check('★紅向⑤：把工作天清空 → 又回到 None + 指名缺項（證明 None 不是恆值、也不是壞掉；框架判有效）',
          v5.counted and _clr.get('ok') and m5.get('working_hours') is None
          and any('工作天' in x for x in m5.get('missing_params', [])),
          '框架 %s／working_hours=%s 缺項=%s' % (v5.state, m5.get('working_hours'), m5.get('missing_params')))
    check('④月參跟著版本走：切到第2版 → 看到的是第2版自己的（未填）',
          (db.set_current_ds04_version(v2, user='t').get('ok') and
           db.get_current_version_info().get('missing_params')),
          str(db.get_current_version_info().get('missing_params'))[:60])
    check('④非數字／負數擋下（源頭欄的最低防呆）',
          not db.set_ds04_version_params(v2, working_days='abc').get('ok')
          and not db.set_ds04_version_params(v2, daily_hours=-3).get('ok'))

    conn.close()
    for p in (WORK, WORK + '-shm', WORK + '-wal'):
        try:
            os.remove(p)
        except OSError:
            pass
    reds = [n for n, ok in RESULTS if not ok]
    print('')
    print('=' * 74)
    for n in reds:
        print('  [RED] ' + n)
    print('%d 綠 / %d 紅' % (len(RESULTS) - len(reds), len(reds)))
    print('=' * 74)
    return 0 if not reds else 1


if __name__ == '__main__':
    _rc = main()
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(_rc)
