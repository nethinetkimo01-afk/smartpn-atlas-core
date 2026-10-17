# -*- coding: utf-8 -*-
"""test_ds04_d24.py — d24 製令「小時排量」源頭欄＋「完成時數」衍生欄驗收（中樞總單 item#2）。

依 FIELD_LINEAGE §3（D-24）：
  源頭欄：訂單號／ART／訂單數量／**小時排量**（人填色底）
  衍生欄：**完成時數＝數量÷小時排量**、**累積完成時數＝逐筆累加**（灰底鎖死、永不手改）
  既有明細一律唯讀；新製令歸現用版（版本制整合）。

驗（真形狀沙盒庫，唯讀複本；每條紅向）：
  ① 新增製令帶小時排量 → per_hour_output 存為源頭；完成時數＝數量÷小時排量（== 側算）
  ② ★紅向（衍生非凍結值）：同 LEAN 兩張單同排量不同數量 → 完成時數**按數量成比例**，不是常數
  ③ ★fail-loud：不填小時排量 → 完成時數 None＋pending 且**指名**「小時排量」（不靜默填 0/預設）
  ④ 累積完成時數＝同 LEAN 內逐筆累加（單調不減，末筆＝該 LEAN 完成時數總和）
  ⑤ 新製令歸**現用版**（version_id == current_version_id）
  ⑥ ★紅向：小時排量 0／負／非數字 → 拒收，且**拒收後一列都沒進庫**
  ⑦ ★紅向（pending 是針對性、非全表恆定）：填了排量的單有真數字、沒填的單 pending —— 兩者並存

★資料來源：D:\\smartpn-secrets\\sandbox\\me129_sandbox.db（真形狀，唯讀複本；不印真名）。
跑法：python test_ds04_d24.py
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
SRC = os.environ.get('ATLAS_D24_TEST_DB') or r'D:\smartpn-secrets\sandbox\me129_sandbox.db'
WORK = os.path.join(tempfile.gettempdir(), 'd24_test_%d.db' % os.getpid())
R = []


def check(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', n, ('　— %s' % d) if d else ''))
    return bool(ok)


def red(name, tid, base_row, red_fn):
    """紅向框架(壞輸入式):base_row = 好輸入那次的 (tid, ok, 產品實際值);red_fn() 餵壞輸入回同形狀列。
    中斷 = 無效。回傳 Verdict。"""
    mech, red_res = None, []
    try:
        red_res = [red_fn()]
    except Exception as ex:
        mech = '中斷 %s: %s' % (ex.__class__.__name__, ex)
    v = RF.judge(name, tid, RF.observations([base_row]), red_res, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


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

    print('=' * 74)
    print('test_ds04_d24 — 小時排量源頭欄＋完成時數衍生欄（真形狀，唯讀複本）')
    print('=' * 74)

    # ── A4 零損失：M025（ALTER ADD COLUMN per_hour_output）套用前後基準三項不變 ──
    #   基準＝R2 零損失三項：ie_process 列數／有 actual_operators 的 header 數／Σactual_operators。
    #   ★M025 結構上只在 ds04_orders 上加一欄（default NULL），**碰不到 ie_process**——
    #     這條斷言把「碰不到」從散文變成實測數字（前後全等），並額外驗 ds04_orders 列數不變。
    def _has(tbl):
        return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tbl,)).fetchone() is not None
    def snap():
        s = {}
        s['ds04_orders'] = conn.execute('SELECT COUNT(*) FROM ds04_orders').fetchone()[0]
        if _has('ie_process'):
            s['ie_process'] = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
            s['actual_headers'] = conn.execute(
                'SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE actual_operators IS NOT NULL '
                'AND actual_operators > 0').fetchone()[0]
            s['sum_actual_ops'] = round(conn.execute(
                'SELECT COALESCE(SUM(actual_operators),0) FROM ie_process').fetchone()[0], 2)
        return s
    pre_applied = conn.execute("SELECT 1 FROM sqlite_master WHERE name='schema_migrations'").fetchone() and \
        conn.execute("SELECT 1 FROM schema_migrations WHERE id='M025'").fetchone()
    before = snap()
    migrate.apply_all(conn, verbose=False)
    conn.commit()
    after = snap()
    conn.row_factory = sqlite3.Row
    import database as db

    check('A4 前提：M025 在本複本上是**首次**套用（否則零損失沒對到真變更）',
          not pre_applied, 'M025 pre-applied=%s' % bool(pre_applied))
    check('A4 零損失：ds04_orders 列數 M025 前後不變',
          before['ds04_orders'] == after['ds04_orders'],
          'before=%s after=%s' % (before['ds04_orders'], after['ds04_orders']))
    if 'ie_process' in before:
        check('A4 零損失：ie_process 列數／actual-header 數／Σactual_operators 三項前後全等（M025 結構上碰不到 ie_process）',
              before['ie_process'] == after['ie_process']
              and before['actual_headers'] == after['actual_headers']
              and before['sum_actual_ops'] == after['sum_actual_ops'],
              'ie_process %s→%s／header %s→%s／Σops %s→%s'
              % (before['ie_process'], after['ie_process'], before['actual_headers'],
                 after['actual_headers'], before['sum_actual_ops'], after['sum_actual_ops']))
    else:
        check('A4 零損失：此複本無 ie_process（匯入才建）→ 據實記無該表，只驗 ds04_orders 不變', True,
              'ie_process 表不存在（真形狀複本尚未匯 IE）')

    # 前提：M025 已套（per_hour_output 欄在）
    cols = {r[1] for r in conn.execute('PRAGMA table_info(ds04_orders)')}
    check('前提：M025 已套（ds04_orders.per_hour_output 欄在）', 'per_hour_output' in cols, str('per_hour_output' in cols))

    # 前提：有現用版（沒有就建一個乾淨的空版，避免污染真列）
    vid = db.current_version_id(conn)
    if vid is None:
        r = db.create_ds04_version('d24-test-版', user='t', make_current=True)
        vid = r.get('id') or db.current_version_id(conn)
    check('前提：有現用版可掛新製令', vid is not None, 'version_id=%s' % vid)

    month = '2026-06'
    # 清掉本測試版裡可能殘留的測試單（乾淨前提）——只刪本現用版、且是本測試 order_no 前綴
    conn.execute("DELETE FROM ds04_orders WHERE version_id=? AND order_no LIKE 'D24T-%'", (vid,))
    conn.commit()

    # ── ① 新增帶小時排量 → 完成時數＝數量÷小時排量 ──────────────────────
    print('')
    print('── ① 新增製令帶小時排量 → 完成時數自動算 ' + '─' * 22)
    r1 = db.ds04_add_order({'month': month, 'dept': '1部', 'lean': '1A', 'model_name': 'D24MODEL',
                            'art': 'D24-ART1', 'order_no': 'D24T-001', 'qty': 1000,
                            'per_hour_output': 50, 'user': 't'})
    check('①新增成功', r1.get('ok'), str(r1))
    got = db.ds04_get_orders(dept='1部', lean='1A')
    mine = [x for x in got['rows'] if x['order_no'] == 'D24T-001']
    check('①讀得回這張單', len(mine) == 1)
    if mine:
        o = mine[0]
        check('①per_hour_output 存為源頭欄（==50）', o['per_hour_output'] == 50, 'per_hour_output=%s' % o['per_hour_output'])
        check('①完成時數＝數量÷小時排量＝1000÷50＝20（衍生，讀取端算）',
              o['complete_hours'] == 20.0, 'complete_hours=%s' % o['complete_hours'])
        check('①pending=False（有排量就算得出）', o['complete_hours_pending'] is False)

    # ── ② ★紅向：衍生非凍結值，隨數量成比例 ────────────────────────────
    print('')
    print('── ② ★紅向：完成時數隨數量變（非凍結常數）' + '─' * 20)
    db.ds04_add_order({'month': month, 'dept': '1部', 'lean': '1A', 'model_name': 'D24MODEL',
                       'art': 'D24-ART2', 'order_no': 'D24T-002', 'qty': 2000,
                       'per_hour_output': 50, 'user': 't'})
    got2 = db.ds04_get_orders(dept='1部', lean='1A')
    o1 = next((x for x in got2['rows'] if x['order_no'] == 'D24T-001'), None)
    o2 = next((x for x in got2['rows'] if x['order_no'] == 'D24T-002'), None)
    # 紅向框架:被測斷言「完成時數 == 20(單 1:1000÷50)」;正向 = 單 1 的產品值,紅向 = 數量兩倍的單 2 的產品值
    ch1 = o1 and o1['complete_hours']
    v2 = red('②★紅向：同排量數量兩倍', '②完成時數==20', ('②完成時數==20', ch1 == 20.0, ch1),
             lambda: ('②完成時數==20', (o2 and o2['complete_hours']) == 20.0, o2 and o2['complete_hours']))
    check('②同排量、數量兩倍 → 完成時數兩倍（20 vs 40，非同一常數；框架判有效）',
          v2.counted and o1 and o2 and o1['complete_hours'] == 20.0 and o2['complete_hours'] == 40.0,
          '框架 %s／單1=%s 單2=%s' % (v2.state, o1 and o1['complete_hours'], o2 and o2['complete_hours']))

    # ── ③ ★fail-loud：不填排量 → 完成時數 None＋指名 ────────────────────
    print('')
    print('── ③ ★fail-loud：不填小時排量 → 完成時數待定＋指名 ' + '─' * 12)
    db.ds04_add_order({'month': month, 'dept': '1部', 'lean': '1A', 'model_name': 'D24MODEL',
                       'art': 'D24-ART3', 'order_no': 'D24T-003', 'qty': 500, 'user': 't'})  # 無 per_hour_output
    got3 = db.ds04_get_orders(dept='1部', lean='1A')
    o3 = next((x for x in got3['rows'] if x['order_no'] == 'D24T-003'), None)
    check('③不填排量 → per_hour_output NULL、完成時數 None、pending=True',
          o3 and o3['per_hour_output'] is None and o3['complete_hours'] is None
          and o3['complete_hours_pending'] is True)
    check('③**指名**缺「小時排量」（不只是說「沒有」）',
          o3 and o3.get('complete_hours_missing') == '小時排量', str(o3 and o3.get('complete_hours_missing')))

    # ── ④ 累積完成時數＝逐筆累加 ─────────────────────────────────────
    print('')
    print('── ④ 累積完成時數＝同 LEAN 逐筆累加 ' + '─' * 26)
    got4 = db.ds04_get_orders(dept='1部', lean='1A')
    withch = [x for x in got4['rows'] if x['complete_hours'] is not None]
    cchs = [x['cumulative_complete_hours'] for x in withch]
    mono = all(cchs[i] <= cchs[i + 1] + 1e-9 for i in range(len(cchs) - 1))
    sum_ch = round(sum(x['complete_hours'] for x in withch), 2)
    check('④累積單調不減', mono and len(cchs) >= 2, '累積序列=%s' % cchs)
    check('④末筆累積 == 該 LEAN 完成時數總和', withch and abs(cchs[-1] - sum_ch) < 0.01,
          '末筆累積=%s 總和=%s' % (cchs[-1] if cchs else None, sum_ch))

    # ── ⑤ 新製令歸現用版 ─────────────────────────────────────────────
    print('')
    print('── ⑤ 新製令歸現用版（版本制整合）' + '─' * 28)
    row = conn.execute("SELECT version_id FROM ds04_orders WHERE order_no='D24T-001'").fetchone()
    check('⑤D24T-001 的 version_id == 現用版', row and row['version_id'] == vid,
          '單 version_id=%s 現用版=%s' % (row and row['version_id'], vid))

    # ── ⑥ ★紅向：0／負／非數字 拒收，且拒收後零插入 ────────────────────
    print('')
    print('── ⑥ ★紅向：小時排量 0／負／非數字 拒收 ' + '─' * 20)
    before = conn.execute("SELECT COUNT(*) c FROM ds04_orders WHERE version_id=? AND order_no LIKE 'D24T-9%'", (vid,)).fetchone()['c']
    r0 = db.ds04_add_order({'month': month, 'dept': '1部', 'lean': '1A', 'art': 'D24-ART9',
                            'order_no': 'D24T-900', 'qty': 100, 'per_hour_output': 0, 'user': 't'})
    rn = db.ds04_add_order({'month': month, 'dept': '1部', 'lean': '1A', 'art': 'D24-ART9',
                            'order_no': 'D24T-901', 'qty': 100, 'per_hour_output': -5, 'user': 't'})
    ra = db.ds04_add_order({'month': month, 'dept': '1部', 'lean': '1A', 'art': 'D24-ART9',
                            'order_no': 'D24T-902', 'qty': 100, 'per_hour_output': 'abc', 'user': 't'})
    # 紅向框架(壞輸入式):被測斷言「新增放行且該單進庫 1 列」;觀測值 = (產品回的 ok, 該訂單號在庫裡的列數)。
    #   正向 = ① 的 D24T-001(排量 50);紅向 = 排量 0／-5／abc。
    def _n(no):
        return conn.execute("SELECT COUNT(*) c FROM ds04_orders WHERE version_id=? AND order_no=?", (vid, no)).fetchone()['c']
    def _row6(r, no):
        got6 = (bool(r.get('ok')), _n(no))
        return ('⑥新增放行且進庫', got6 == (True, 1), got6)
    base6 = _row6(r1, 'D24T-001')
    for lab, rr_, no in (('0', r0, 'D24T-900'), ('-5', rn, 'D24T-901'), ('abc', ra, 'D24T-902')):
        v6 = red('⑥★紅向：排量 %s' % lab, '⑥新增放行且進庫', base6, lambda rr_=rr_, no=no: _row6(rr_, no))
        check('⑥排量 %s → 拒收（框架判有效）' % lab, v6.counted and not rr_.get('ok'),
              '框架 %s／%s' % (v6.state, rr_.get('error')))
    after = conn.execute("SELECT COUNT(*) c FROM ds04_orders WHERE version_id=? AND order_no LIKE 'D24T-9%'", (vid,)).fetchone()['c']
    check('⑥拒收後**一列都沒進庫**（before==after）', before == after, 'before=%d after=%d' % (before, after))

    # ── ⑦ ★紅向：pending 針對性，非全表恆定 ────────────────────────────
    print('')
    print('── ⑦ ★紅向：pending 針對性（有排量真算、沒排量待定，並存）' + '─' * 6)
    got7 = db.ds04_get_orders(dept='1部', lean='1A')
    has_real = any(x['complete_hours'] is not None for x in got7['rows'])
    has_pending = any(x['complete_hours_pending'] for x in got7['rows'])
    # 紅向框架:被測斷言「pending 全為 False」;觀測值 = 產品回的 pending 旗標集合。
    #   正向 = 同頁「有排量」的列;紅向 = 同頁「沒排量」的列(壞輸入:缺源頭欄)。
    def _pend(rows):
        s = sorted({bool(x['complete_hours_pending']) for x in rows})
        return ('⑦pending全False', s == [False], s)
    v7 = red('⑦★紅向：同頁沒排量的列', '⑦pending全False',
             _pend([x for x in got7['rows'] if x.get('per_hour_output')]),
             lambda: _pend([x for x in got7['rows'] if not x.get('per_hour_output')]))
    check('⑦同一頁：有單真算得出完成時數、也有單待定（證 pending 非恆真；框架判有效）',
          v7.counted and has_real and has_pending, '框架 %s／有真值=%s 有待定=%s' % (v7.state, has_real, has_pending))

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
