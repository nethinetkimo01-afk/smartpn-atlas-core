# -*- coding: utf-8 -*-
"""test_version_wiring.py — DS-04 版本制接線補全（中樞總單 item#3）：rename／delete／create 留痕。

既有 test_ds04_versioning.py 25/25 已覆蓋 create/set_current/params/現用版過濾/零損失遷移；
本檔只補**新增的函式與守則**（每條紅向）：
  ① create 留痕（bianche_edit_log 有 ds04_version_create）
  ② rename：改名成功＋留痕；★紅向撞名拒收、★紅向空名拒收
  ③ delete 三道防線：★現用版不得直刪、★唯一版不得刪、★非空版不得刪（指名筆數）、空非現用版可刪＋留痕
  ④ set_current 留痕；★紅向切到不存在的版拒收
  ⑤ 現用版驅動：切版後明細可見集合跟著換
  ⑥ 月參隨版本存：A 設參→切 B→A 的參數原封不動、B 獨立

★資料來源：D:\\smartpn-secrets\\sandbox\\me129_sandbox.db（真形狀，唯讀複本；不印真名）。
跑法：python test_version_wiring.py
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
SRC = os.environ.get('ATLAS_VER_TEST_DB') or r'D:\smartpn-secrets\sandbox\me129_sandbox.db'
WORK = os.path.join(tempfile.gettempdir(), 'ver_test_%d.db' % os.getpid())
R = []


def check(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', n, ('　— %s' % d) if d else ''))
    return bool(ok)


def red(name, tid, base_res, red_call, extra_ok=lambda r: True):
    """紅向框架(壞輸入式):被測斷言 tid =「產品函式放行」;觀測值 = 產品函式回傳的 ok。
    base_res = 好輸入那一次的實際回傳(正向);red_call() = 餵壞輸入,回傳實際回傳。中斷 = 無效。"""
    base = RF.observations([(tid, bool(base_res.get('ok')), bool(base_res.get('ok')))])
    mech, red_res, rr = None, [], {}
    try:
        rr = red_call() or {}
        red_res = [(tid, bool(rr.get('ok')), bool(rr.get('ok')))]
    except Exception as ex:
        mech = '中斷 %s: %s' % (ex.__class__.__name__, ex)
    v = RF.judge(name, tid, base, red_res, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    return check(name + '（框架判有效）', v.counted and extra_ok(rr), '框架 %s／產品回 %s' % (v.state, str(rr)[:120]))


def main():
    if not os.path.isfile(SRC):
        print('[X] 找不到真形狀庫：%s（R21 換機視同未測）' % SRC)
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

    def log_count(ttype):
        return conn.execute("SELECT COUNT(*) FROM bianche_edit_log WHERE target_type=?", (ttype,)).fetchone()[0]

    print('=' * 74)
    print('test_version_wiring — rename／delete／留痕（真形狀，唯讀複本）')
    print('=' * 74)

    # A4 零損失不變式：本批**無 schema 遷移**，且版本 create/rename/delete 只碰
    #   ds04_version 元資料與 bianche_edit_log（留痕），**絕不碰製令列**。
    #   用「全域製令列數（所有版、未刪）在整個測試前後不變」把「不碰」變成實測數字。
    orders_before = conn.execute('SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0').fetchone()[0]

    # ── ① create 留痕 ────────────────────────────────────────────────
    print('')
    print('── ① create 版本 → 留痕 ' + '─' * 40)
    b = log_count('ds04_version_create')
    r = db.create_ds04_version('VW-A', user='t', make_current=True)
    vidA = r.get('version_id')
    check('①create 成功', r.get('ok'), str(r))
    check('①create 留痕 +1（bianche_edit_log ds04_version_create）', log_count('ds04_version_create') == b + 1)

    # ── ② rename ─────────────────────────────────────────────────────
    print('')
    print('── ② rename：成功＋留痕；★撞名/空名拒收 ' + '─' * 20)
    b = log_count('ds04_version_rename')
    r = db.rename_ds04_version(vidA, 'VW-A2', user='t')
    r_rename_ok = dict(r)
    check('②改名成功', r.get('ok') and r.get('name') == 'VW-A2', str(r))
    check('②改名留痕 +1', log_count('ds04_version_rename') == b + 1)
    db.create_ds04_version('VW-B', user='t', make_current=False)
    red('②★紅向：改成已存在名「VW-B」→ 拒收', '②rename放行', r_rename_ok,
        lambda: db.rename_ds04_version(vidA, 'VW-B'))
    red('②★紅向：改成空名 → 拒收', '②rename放行', r_rename_ok,
        lambda: db.rename_ds04_version(vidA, '   '))
    check('②撞名/空名拒收後名稱仍是 VW-A2（沒被改壞）',
          conn.execute('SELECT name FROM ds04_version WHERE id=?', (vidA,)).fetchone()['name'] == 'VW-A2')

    # ── ③ delete 三道防線 ────────────────────────────────────────────
    print('')
    print('── ③ delete：★現用版/唯一版/非空版不得刪；空非現用版可刪 ' + '─' * 4)
    # VW-A2 目前是現用版
    # 正向基準(空的非現用版刪得掉)要等下面 VW-B 那一刪才有;紅向先跑、存起來,最後一起判。
    pending_reds = []
    rr_cur = db.delete_ds04_version(vidA)
    pending_reds.append(('③★紅向：現用版不得直刪', rr_cur, lambda r: True))
    # 找一個真實有製令的既有版當「非空版」樣本
    nonempty = conn.execute(
        'SELECT version_id, COUNT(*) c FROM ds04_orders WHERE version_id IS NOT NULL '
        'AND COALESCE(is_deleted,0)=0 GROUP BY version_id HAVING c>0 '
        'AND version_id NOT IN (SELECT id FROM ds04_version WHERE is_current=1) LIMIT 1').fetchone()
    if nonempty:
        rr = db.delete_ds04_version(nonempty['version_id'])
        _c = str(nonempty['c'])
        pending_reds.append(('③★紅向：非空版不得刪（指名筆數）', rr,
                             lambda r, _c=_c: _c in str(r.get('error', ''))))
    else:
        check('③★紅向：非空版不得刪 —— 找不到非現用非空版可測，據實記無法對照', False,
              '真形狀庫無非現用非空版')
    # VW-B 是空的、非現用 → 可刪
    b = log_count('ds04_version_delete')
    vidB = conn.execute("SELECT id FROM ds04_version WHERE name='VW-B'").fetchone()['id']
    rr = db.delete_ds04_version(vidB, user='t')
    check('③空的非現用版 VW-B → 刪得掉', rr.get('ok'), str(rr))
    for _n, _rr, _x in pending_reds:
        red(_n, '③delete放行', rr, lambda _rr=_rr: _rr, _x)
    check('③delete 留痕 +1', log_count('ds04_version_delete') == b + 1)
    check('③刪後 VW-B 真的不在了', conn.execute("SELECT 1 FROM ds04_version WHERE name='VW-B'").fetchone() is None)

    # ── ④ set_current 留痕；★切到不存在的版拒收 ────────────────────────
    print('')
    print('── ④ set_current 留痕；★切不存在版拒收 ' + '─' * 22)
    b = log_count('ds04_current_version')
    # 建 VW-C 供切換
    rC = db.create_ds04_version('VW-C', user='t', make_current=False)
    vidC = rC.get('version_id')
    r_set_ok = dict(db.set_current_ds04_version(vidC, user='t') or {})
    check('④切到 VW-C → 現用版==VW-C', db.current_version_id(conn) == vidC)
    check('④set_current 留痕 +1', log_count('ds04_current_version') == b + 1)
    red('④★紅向：切到不存在版 999999 → 拒收', '④set_current放行', r_set_ok,
        lambda: db.set_current_ds04_version(999999))

    # ── ⑤ 現用版驅動：切版換掉可見集合 ────────────────────────────────
    print('')
    print('── ⑤ 現用版驅動明細可見集合 ' + '─' * 30)
    db.set_current_ds04_version(vidC, user='t')  # VW-C 空版
    empty_rows = db.ds04_get_orders()['rows']
    # 切到一個有資料的既有版
    withdata = conn.execute(
        'SELECT version_id FROM ds04_orders WHERE version_id IS NOT NULL AND COALESCE(is_deleted,0)=0 '
        'GROUP BY version_id ORDER BY COUNT(*) DESC LIMIT 1').fetchone()
    if withdata:
        db.set_current_ds04_version(withdata['version_id'], user='t')
        full_rows = db.ds04_get_orders()['rows']
        check('⑤空版現用→明細 0 筆；切到有料版→明細>0（現用版真的驅動）',
              len(empty_rows) == 0 and len(full_rows) > 0,
              '空版=%d 有料版=%d' % (len(empty_rows), len(full_rows)))
    else:
        check('⑤找不到有料版對照', False)

    # ── ⑥ 月參隨版本存（獨立） ────────────────────────────────────────
    print('')
    print('── ⑥ 月參隨版本存、版版獨立 ' + '─' * 30)
    db.set_ds04_version_params(vidA, working_days=26, daily_hours=9.5, user='t')   # VW-A2
    db.set_ds04_version_params(vidC, working_days=20, daily_hours=8, user='t')     # VW-C
    a = conn.execute('SELECT working_days,daily_hours FROM ds04_version WHERE id=?', (vidA,)).fetchone()
    c = conn.execute('SELECT working_days,daily_hours FROM ds04_version WHERE id=?', (vidC,)).fetchone()
    check('⑥VW-A2 月參==26/9.5、VW-C 月參==20/8（各存各的，不互相覆蓋）',
          a['working_days'] == 26 and a['daily_hours'] == 9.5 and c['working_days'] == 20 and c['daily_hours'] == 8,
          'A=%s/%s C=%s/%s' % (a['working_days'], a['daily_hours'], c['working_days'], c['daily_hours']))

    # ── A4 零損失：整批版本操作後，全域製令列數不變（版本 CRUD 碰不到製令資料）──
    print('')
    print('── A4 零損失：製令列數整批前後不變 ' + '─' * 26)
    orders_after = conn.execute('SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0').fetchone()[0]
    check('A4 全域製令列數整批前後全等（版本 create/rename/delete/set_current 碰不到製令）',
          orders_before == orders_after, 'before=%d after=%d' % (orders_before, orders_after))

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
