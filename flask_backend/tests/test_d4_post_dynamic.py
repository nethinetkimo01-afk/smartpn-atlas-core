# -*- coding: utf-8 -*-
r"""D-4 守衛：post 工序欄群**動態化**（中樞 2026-08-05 四題裁定；M035 建表）。

## 這支在守什麼

修之前 post 欄群**寫死六組**（`POST_ALL` 六個 key ＋ 兩張表各六個固定 `_std` 欄），
而真庫**已有 6 個 header 把六組用滿**，中樞掃到的 MODEL-D 需要 **7 組**
→ **結構上無處可放**（class-1，不是理論風險）。

D-4 改成長表：清單 `model_post_op`（鍵 ＝ **(model_id, segment, zone)**）＋ 值 `model_ie_post_value`。

## 口徑（R10）

本檔跑在**隔離臨時庫**上（`ATLAS_DB` 指到 temp 目錄），**不碰任何真庫、不碰 5000/5010**。
資料是**合成的**，形狀照 SPEC §三 與 129 真庫的 type 分布，但**數字不是真庫統計**。

## 紅向（SPEC §四之二 明列五條，逐條實跑）

  ① 清單寫死          → 第 7 組消失 → 逐格比對必紅
  ② 第 7 個 post 填不進去 → 必紅
  ③ 遷移後不一致        → 逐格 bit 比對必紅
  ④ YINGHUI 組別名變成「印线画线」→ 必紅
  ⑤ 同一 Model 不同分區共用同一份 post 清單 → 必紅

★另加**前提斷言**（避免空的綠燈，R6）：「本測試真的建出了 7 組」——組數 == 7 才往下驗。
"""
import os
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, FB)

R = []
sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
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


TMP = tempfile.mkdtemp(prefix='d4_post_')
WORK = os.path.join(TMP, 'atlas.db')
os.environ['ATLAS_DB'] = WORK
os.environ.setdefault('SKIP_SCHEMA_GUARD', '1')


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def build_db(path=None):
    """建一個**只含本測試需要的表**的隔離庫，再套 M035 的 SQL。"""
    c = sqlite3.connect(path or WORK)
    # ★必須與 database.py::get_conn() 同樣掛 Row factory —— 產品碼一律用 r['欄名'] 取值，
    #   測試給一個沒有 row_factory 的連線＝拿一個**與產品不同形狀的替身**去測（D-51）。
    c.row_factory = sqlite3.Row
    c.executescript('''
        CREATE TABLE model (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT);
        CREATE TABLE model_ie_process (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_id INTEGER, eolr INTEGER, segment TEXT, zone TEXT, seq INTEGER,
            process_name TEXT, normal_time REAL, allowance_pct REAL,
            standard_time REAL, actual_operators REAL,
            -- ★裁斷機（type A）的標時**不讀 standard_time**，走 F-022 的刀數公式
            --   （3600÷刀數÷層數×片數÷連刀）。fixture 少了這三欄 → row_std 正確回 None
            --   → 段合計少掉標時那一段。本測試第一版就是這樣紅的：**產品是對的，替身形狀不對**（D-51）。
            layers_per_cut REAL, qty_per_pair REAL, cut_per_hour REAL, interlock_cut INTEGER,
            post_marking_std REAL, post_marking_act REAL,
            post_skiving_std REAL, post_skiving_act REAL,
            post_attach_std  REAL, post_attach_act  REAL,
            post_edge_std    REAL, post_edge_act    REAL,
            post_heat_std    REAL, post_heat_act    REAL,
            post_polish_std  REAL, post_polish_act  REAL);
    ''')
    c.commit()
    import migrate as mg
    m035 = next((m for m in mg.MIGRATIONS if m['id'] == 'M035'), None)
    assert m035, 'M035 不在 MIGRATIONS 裡'
    for s in m035['sql']:
        c.execute(s)
    c.commit()
    return c, m035


def seed(conn):
    """造資料：type A（6 組種子）在 cutting/裁斷機；type D 在 cutting/YINGHUI(兩個庫共用同一份種子)。"""
    conn.execute("INSERT INTO model(id,name) VALUES(1,'MODEL-D')")
    # A 區兩列，六組都有值（＝真庫「6 個 header 用滿」的形狀）
    # ★刀數/層數/片數/連刀給滿 —— 裁斷機標時 ＝ 3600÷cph÷lay×qty÷il（F-022），
    #   101：3600÷300÷4×2÷2 ＝ 3.0 秒／102：3600÷180÷2×1÷1 ＝ 10.0 秒（＝正常時間;C-310 後標時再乘 1.1）
    conn.execute(
        "INSERT INTO model_ie_process(id,model_id,eolr,segment,zone,seq,process_name,"
        "layers_per_cut,qty_per_pair,cut_per_hour,interlock_cut,"
        "standard_time,actual_operators,post_marking_std,post_skiving_std,post_attach_std,"
        "post_edge_std,post_heat_std,post_polish_std,post_marking_act) "
        "VALUES(101,1,120,'cutting','裁斷機',1,'A-1',4,2,300,2,12.0,2,1.1,2.2,3.3,4.4,5.5,6.6,0.5)")
    conn.execute(
        "INSERT INTO model_ie_process(id,model_id,eolr,segment,zone,seq,process_name,"
        "layers_per_cut,qty_per_pair,cut_per_hour,interlock_cut,"
        "standard_time,actual_operators,post_skiving_std) "
        "VALUES(102,1,120,'cutting','裁斷機',2,'A-2',2,1,180,1,8.0,1,7.7)")
    # D 區一列，借用前兩欄存「烘鞋垫／轉印鞋垫」
    conn.execute(
        "INSERT INTO model_ie_process(id,model_id,eolr,segment,zone,seq,process_name,"
        "standard_time,actual_operators,post_marking_std,post_skiving_std) "
        "VALUES(201,1,120,'cutting','YINGHUI',1,'D-1',5.0,1,9.9,8.8)")
    conn.commit()


def _bitcheck(conn, db):
    """③ 遷移無損：逐格 bit 比對(舊六欄 vs 長表)。"""
    bad, total = [], 0
    for r in conn.execute('SELECT * FROM model_ie_process'):
        ztype = db.zone_type_of(r['segment'], r['zone']) if False else None
        # 用 keys() 取欄，避免 sqlite3.Row 的 get
        keys = r.keys()
        for lk, _nm in db.post_seed_for(
                db.CUTTING_ZONE_TYPE.get(r['zone'], 'A')):
            for suf in ('std', 'act'):
                col = lk + '_' + suf
                if col not in keys:
                    continue
                old = r[col]
                if old is None:
                    continue
                total += 1
                got = conn.execute(
                    'SELECT v.%s FROM model_ie_post_value v '
                    'JOIN model_post_op o ON o.id=v.post_op_id '
                    'WHERE v.row_id=? AND o.legacy_key=?' % suf,
                    (r['id'], lk)).fetchone()
                if got is None or got[0] != old:
                    bad.append((r['id'], col, old, got and got[0]))
    return bad, total


def _patched(db, fn, old, new):
    """行程內換函式:取產品函式原始碼,RF.replace_once 下破壞(錨點恰好一次),在 database 模組命名空間的副本裡編譯。
    不動 database 模組本身(別的斷言照用原函式)。"""
    import inspect
    import textwrap
    src = textwrap.dedent(inspect.getsource(fn))
    src2 = RF.replace_once(src, old, new)
    g = dict(db.__dict__)
    exec(compile(src2, '<red:%s>' % fn.__name__, 'exec'), g)
    out = g[fn.__name__]
    if out is fn:
        raise RF.RedInvalid('破壞沒下成功:函式沒被換掉 %s' % fn.__name__)
    return out


def main():
    print('=' * 92)
    print('D-4 post 工序欄群動態化（M035 長表）')
    print('=' * 92)
    conn, m035 = build_db()
    try:
        import migrate as mg
        import database as db

        # ── P-0 M 編號唯一（R4／R19；本分支沒有 T4，這條就是它）────────────────
        ids = [m['id'] for m in mg.MIGRATIONS]
        ck('P-0 ★M 編號分支內唯一（R4：撞號的後果是安靜的——同 id 第二支永遠被跳過）',
           len(ids) == len(set(ids)),
           '共 %d 支／相異 %d 個' % (len(ids), len(set(ids))))

        # ── P-1 兩張表真的建出來了 ─────────────────────────────────────────────
        tabs = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        ck('P-1 M035 建出 model_post_op ＋ model_ie_post_value',
           {'model_post_op', 'model_ie_post_value'} <= tabs,
           '實得表：%s' % sorted(tabs))

        seed(conn)

        # ── 遷移（無損）────────────────────────────────────────────────────────
        st = db.migrate_post_to_long(conn)
        ck('M-1 遷移有實際動作（建了清單列、搬了值格；0 表示根本沒跑）',
           st['ops'] > 0 and st['values'] > 0, '實得 %s' % st)

        def bitcheck(cx=None):
            return _bitcheck(cx or conn, db)

        bad, total = bitcheck()
        ck('D-3 ★★遷移無損：逐格 bit 比對（紅向③ 的守衛）',
           not bad and total > 0,
           '比對 %d 格／不符 %d 格%s' % (total, len(bad), ('：%s' % bad[:3]) if bad else ''))

        # ── ③ 紅向(產品層):把 migrate_post_to_long 寫值那一行的 std/act 對調(行程內換函式),
        #    在另一個同樣種子的隔離庫上真的跑「被弄壞的遷移」,再用同一支 bitcheck 判。
        #    被測 = 產品遷移的結果(D-3 觀測值 = (不符格數, 比對格數))。
        red3_mech, red3_res = None, []
        try:
            fn = _patched(db, db.migrate_post_to_long,
                          "(r['id'], op_id, sv, av))", "(r['id'], op_id, av, sv))")
            c3, _ = build_db(os.path.join(TMP, 'red3.db'))
            try:
                seed(c3)
                fn(c3)
                b3, t3 = _bitcheck(c3, db)
                red3_res = [('D-3', not b3 and t3 > 0, (len(b3), t3))]
            finally:
                c3.close()
        except RF.RedInvalid as ex:
            red3_mech = str(ex)
        _v(RF.judge('R-③ 遷移寫值時 std/act 對調(產品 migrate_post_to_long 行程內換函式)', 'D-3',
                    RF.observations([('D-3', not bad and total > 0, (len(bad), total))]), red3_res, red3_mech))

        # ── ④ YINGHUI 的組別名必須是「烘鞋垫／轉印鞋垫」，不是「印线/画线」──────
        dnames = [r[0] for r in conn.execute(
            "SELECT name_zh FROM model_post_op WHERE zone='YINGHUI' ORDER BY seq")]
        ck('D-4 ★★type D（YINGHUI）遷移後組別名 ＝ 烘鞋垫／轉印鞋垫（紅向④）',
           dnames == ['烘鞋垫', '轉印鞋垫'],
           '實得 %s（若是 印线/画线 ＝ 第 4 題裁定沒生效）' % dnames)

        # ── ⑤ 同一 Model 不同分區各有各的清單（不共用）────────────────────────
        def d5(mpo):
            ao = mpo(1, 'cutting', '裁斷機', conn)
            do = mpo(1, 'cutting', 'YINGHUI', conn)
            an = [o['name_zh'] for o in ao]
            dn = [o['name_zh'] for o in do]
            return ao, do, an, dn, bool(an and dn and set(an) != set(dn) and '烘鞋垫' not in an)

        a_ops, d_ops, a_names, d_names, d5_ok = d5(db.model_post_ops)
        ck('D-5 ★★同一 Model 不同分區**各有各的 post 清單**（紅向⑤：共用必紅）', d5_ok,
           '裁斷機 %s／YINGHUI %s' % (a_names, d_names))

        # ── ④⑤ 紅向(產品層):model_post_ops 的查詢鍵退回 model_id(拿掉 segment/zone),行程內換函式後同一庫重查 → D-5 必紅
        red5_mech, red5_res = None, []
        try:
            mpo_bad = _patched(db, db.model_post_ops,
                               "'WHERE model_id=? AND segment=? AND zone=? AND active=1 ORDER BY seq',\n"
                               "            (model_id, segment, zone))",
                               "'WHERE model_id=? AND active=1 ORDER BY seq',\n"
                               "            (model_id,))")
            _, _, an5, dn5, ok5 = d5(mpo_bad)
            red5_res = [('D-5', ok5, (an5, dn5))]
        except RF.RedInvalid as ex:
            red5_mech = str(ex)
        _v(RF.judge('R-④⑤ 清單掛 Model 層(產品 model_post_ops 查詢鍵拿掉 segment/zone)', 'D-5',
                    RF.observations([('D-5', d5_ok, (a_names, d_names))]), red5_res, red5_mech))

        # ── ① 加第 7 組（動態化的核心）：只是多一列，不動 schema ─────────────────
        conn.execute(
            "INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,legacy_key,active,created_by)"
            " VALUES(1,'cutting','裁斷機',7,'强式片皮',NULL,1,'test')")
        conn.commit()
        ops7 = db.model_post_ops(1, 'cutting', '裁斷機', conn)
        ck('P-2 ★前提斷言：本測試**真的建出了 7 組**（組數 ≠ 7 則以下全是空的綠燈）',
           len(ops7) == 7, '實得 %d 組：%s' % (len(ops7), [o['name_zh'] for o in ops7]))

        # ── ② 第 7 組的值存得進去、讀得回來 ────────────────────────────────────
        op7 = [o for o in ops7 if o['name_zh'] == '强式片皮'][0]
        conn.execute(
            'INSERT INTO model_ie_post_value(row_id,post_op_id,std,act) VALUES(?,?,?,?)',
            (101, op7['id'], 3.75, 0.25))
        conn.commit()
        back = db.post_values_for_rows([101], conn).get(101, {}).get(op7['id'])
        ck('D-2 ★★第 7 個 post 工序**存得進去也讀得回來**（紅向②）',
           back is not None and back['std'] == 3.75 and back['act'] == 0.25,
           '實得 %r' % (back,))

        # ── D-6 口徑不變：zone_rollup 走長表算出的值 ＝ 側算 ───────────────────
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM model_ie_process WHERE zone='裁斷機' ORDER BY id")]
        vals = db.post_values_for_rows([r['id'] for r in rows], conn)
        for r in rows:
            rv = vals.get(r['id']) or {}
            r['_post_dyn'] = [{'std': (rv.get(o['id']) or {}).get('std'),
                               'act': (rv.get(o['id']) or {}).get('act')} for o in ops7]
        roll = db.zone_rollup(rows, 120, 'cutting', '裁斷機')
        # 側算（獨立實作，逐項寫開，**不呼叫被測物**）：
        #   標時：裁斷機**正常時間**走刀數公式（不是 standard_time 欄）
        #         101 → 3600/300/4*2/2 ＝ 3.0    102 → 3600/180/2*1/1 ＝ 10.0
        #   ★2026-10-17 依 C-310 更新(原側算早於 C-310,少乘寬放):標準時間 ＝ 正常時間 × (1 + 寬放%/100),
        #     裁斷機也套寬放(Jim 的 Excel 裁斷機 J11);寬放 NULL → 預設 10%(database.DEFAULT_ALLOWANCE_PCT)。
        #     依據:DC 1_規格/M1_IE/中樞裁示_20261010_1620_pr125期望值與導入自動建組.md 條 1(第 7–33 行:系統乘 1.1 是對的,
        #     期望值過期,「D2、D3 等列同樣檢查是否少乘寬放,一併照 C-310 更新」)、條 2(post 欄群不乘寬放)。
        #     → 101 ＝ 3.3、102 ＝ 11.0
        #   post：101 六組 1.1+2.2+3.3+4.4+5.5+6.6 ＝ 23.1／102 一組 7.7／第 7 組 3.75(不乘寬放)
        std101 = 3600.0 / 300 / 4 * 2 / 2 * 1.10
        std102 = 3600.0 / 180 / 2 * 1 / 1 * 1.10
        want_sec = std101 + std102 + (1.1 + 2.2 + 3.3 + 4.4 + 5.5 + 6.6) + 7.7 + 3.75
        ck('D-6 ★★IE 秒口徑一字不改（F-047）：長表算出的 ＝ 側算，且**含第 7 組**',
           abs(roll['ie_sec'] - want_sec) < 1e-9,
           '實得 %.6f／側算 %.6f（差 %.2e）' % (roll['ie_sec'], want_sec,
                                              roll['ie_sec'] - want_sec))

        # ── ① 紅向：把清單寫死回 POST_ALL 六組 → 第 7 組消失 → D-6 必紅 ────────
        for r in rows:
            rv = vals.get(r['id']) or {}
            r['_post_dyn'] = [{'std': (rv.get(o['id']) or {}).get('std'),
                               'act': (rv.get(o['id']) or {}).get('act')}
                              for o in ops7 if o['legacy_key'] in db.POST_ALL]
        roll_hard = db.zone_rollup(rows, 120, 'cutting', '裁斷機')
        # 紅向框架:被測 = zone_rollup 的 ie_sec(產品函式在兩輪都真的跑了);破壞 = 餵給它的 post 清單少了第 7 組
        _n7 = len([o for o in ops7 if o['legacy_key'] in db.POST_ALL])
        _v(RF.judge('R-① 清單寫死回六組(餵 zone_rollup 的清單去掉非六組)', 'D-6',
                    RF.observations([('D-6', abs(roll['ie_sec'] - want_sec) < 1e-9, round(roll['ie_sec'], 9))]),
                    [('D-6', abs(roll_hard['ie_sec'] - want_sec) < 1e-9, round(roll_hard['ie_sec'], 9))],
                    None if _n7 < len(ops7) else '破壞沒下成功:過濾後清單仍是 %d 組' % _n7))
        ck('R-① ★★紅向：清單寫死回六組 → 第 7 組的 3.75 秒**消失** → 與側算對不上',
           abs(roll_hard['ie_sec'] - want_sec) > 1e-9
           and abs(roll_hard['ie_sec'] - (want_sec - 3.75)) < 1e-9,
           '寫死後 %.6f（＝側算 −3.75 ＝ %.6f）' % (roll_hard['ie_sec'], want_sec - 3.75))

        # ── ③ 紅向：故意改動一格新值 → 逐格 bit 比對必紅 ───────────────────────
        conn.execute("UPDATE model_ie_post_value SET std=std+0.001 "
                     "WHERE row_id=101 AND post_op_id=("
                     "SELECT id FROM model_post_op WHERE model_id=1 AND zone='裁斷機' "
                     "AND legacy_key='post_marking')")
        conn.commit()
        bad2, total2 = bitcheck()
        ck('R-③ ★★紅向：故意改動一格新值 → 逐格 bit 比對**當場判紅**',
           len(bad2) == 1, '不符 %d 格（期望恰好 1）：%s' % (len(bad2), bad2[:2]))
        conn.execute("UPDATE model_ie_post_value SET std=std-0.001 "
                     "WHERE row_id=101 AND post_op_id=("
                     "SELECT id FROM model_post_op WHERE model_id=1 AND zone='裁斷機' "
                     "AND legacy_key='post_marking')")
        conn.commit()
        bad3, _ = bitcheck()
        ck('R-③b 還原後逐格比對回綠（證明上一條不是永遠紅）', not bad3,
           '不符 %d 格' % len(bad3))

        # ── ④/⑤ 紅向：若清單鍵退回 model_id（不含 segment/zone）會怎樣 ──────────
        #   實證：拿 YINGHUI 的清單去查裁斷機 —— 名字對不上 ＝ 第 4 題裁定的理由成立
        mixed = [o['name_zh'] for o in d_ops]
        ck('R-④⑤ ★★紅向：清單若掛 Model 層（不分 segment/zone），'
           'YINGHUI 的「烘鞋垫」會落到裁斷機頭上',
           '烘鞋垫' in mixed and '烘鞋垫' not in a_names,
           'YINGHUI 清單 %s／裁斷機清單 %s —— 兩者不得互換' % (mixed, a_names))

        # ── D-7 舊欄一列未動（R2 只加不改／F-103①）──────────────────────────────
        old_still = conn.execute(
            'SELECT post_marking_std, post_skiving_std FROM model_ie_process WHERE id=101'
        ).fetchone()
        ck('D-7 ★舊六欄**一列未動**（R2 只加不改；舊欄留著才有東西對帳、才回得去）',
           old_still[0] == 1.1 and old_still[1] == 2.2,
           '實得 post_marking_std=%r post_skiving_std=%r' % (old_still[0], old_still[1]))

        # ── D-8 down 能回退（不碰既有六欄）─────────────────────────────────────
        for s in m035['down']:
            conn.execute(s)
        conn.commit()
        tabs2 = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        cols_after = {d[1] for d in conn.execute('PRAGMA table_info(model_ie_process)')}
        ck('D-8 ★down 回退只 DROP 本 M 建的表，**既有六欄一個都不碰**',
           'model_post_op' not in tabs2 and 'model_ie_post_value' not in tabs2
           and 'post_marking_std' in cols_after and 'post_polish_std' in cols_after,
           '回退後表 %s／六欄仍在=%s'
           % (sorted(tabs2), 'post_marking_std' in cols_after))

    finally:
        try:
            conn.close()
        except Exception:
            pass
        shutil.rmtree(TMP, ignore_errors=True)

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 92)
    print('D-4 post 動態化： %d 綠 / %d 紅' % (g, b))
    print('紅向框架:' + RF.summary(VERDICTS))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 92)
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
