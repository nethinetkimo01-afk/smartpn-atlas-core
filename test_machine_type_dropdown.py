# -*- coding: utf-8 -*-
"""下拉全空熱修 — machine_type 兩階下拉「永不空單降級」嚴格自測。

背景（紅向已存證）：list_machine_types() 原本在
  (A) 表缺失(舊庫未跑 M020 → no such table) → {'ok':False,'options':[]}
  (B) 表存在但 0 列(seed 失敗/被清空)        → {'ok':True, 'options':[]}
兩種情況都回**空清單**，害前端兩階機種下拉靜默退化為自由輸入、現場一個機種都看不到；
且「ok:True + 空」與合法空無法區分（handoff.py D-42 同一教訓：空被讀成「沒有」）。

修法：machine_type 是 D-25 源頭參考表、63 列 canonical(migrate.MACHINE_TYPE_SEED)，
空恆為缺陷 → 回退 canonical 常數(永遠非空)+degraded 標記。本測試以**真庫形狀**(migrate 產出
= 正式庫同一 schema)、**全值域**(全 63 真點，含 seq21/22 同名異越文碰撞)驗證。

隔離：每情境一個自建自刪 temp DB(scratchpad 外的 tempfile)；不碰正式庫/基準庫/ME129。
用法：  python test_machine_type_dropdown.py     (無需 server / playwright)
"""
import os, sys, tempfile, shutil, sqlite3
try: sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'flask_backend'))
os.environ['SKIP_SCHEMA_GUARD'] = '1'
os.environ.setdefault('ATLAS_DB', os.path.join(tempfile.mkdtemp(prefix='mt_boot_'), 'boot.db'))

import database as db
import migrate

RESULTS = []
def record(title, ok, detail=""):
    RESULTS.append((title, ok))
    print(f"\n{'[PASS]' if ok else '[FAIL]'} — {title}")
    for line in str(detail).splitlines():
        if line.strip(): print("     " + line)

_TMPDIRS = []
def make_db(migrated=True):
    """建一個獨立 temp DB 並把 database.DB_PATH 指過去；migrated=True 跑 M020(63 列)。"""
    d = tempfile.mkdtemp(prefix='mt_test_'); _TMPDIRS.append(d)
    p = os.path.join(d, 'atlas.db')
    if migrated:
        c = sqlite3.connect(p); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    else:
        sqlite3.connect(p).close()  # 空檔，無任何表 → 模擬「舊庫未跑 M020」
    db.DB_PATH = p            # get_conn() 每次讀此全域 → 立即生效
    migrate.DB = p
    return p

def raw(p, sql):
    c = sqlite3.connect(p); c.execute(sql); c.commit(); c.close()

SEED = migrate.MACHINE_TYPE_SEED
SEED_SET = set(SEED)


def main():
    # ── T1 前提斷言：fresh migrated DB 真的有 63 列（斷言 X 發生，才有資格測 Y）──────
    p = make_db(migrated=True)
    n = sqlite3.connect(p).execute('SELECT COUNT(*) FROM machine_type').fetchone()[0]
    record("前提：M020 遷移後 machine_type 真的有 63 列(非假設)", n == 63, f"實得列數={n} 期望=63")

    # ── T2 控制組：完整 63 列 → ok, source=db, 非空, 未 degraded ────────────────────
    r = db.list_machine_types()
    ok2 = (r.get('ok') and r.get('source') == 'db' and len(r.get('options', [])) == 63
           and not r.get('degraded'))
    record("控制組：完整表 → ok:True source=db options=63 且未標 degraded", ok2,
           f"ok={r.get('ok')} source={r.get('source')} n={len(r.get('options',[]))} degraded={r.get('degraded')}")

    # ── T3 全值域真點：控制組 63 列逐點 == canonical 常數(段別 20/29/14 + seq21/22 碰撞)─
    got = set((o['segment'], o['seq'], o['name_zh'], o['name_vi']) for o in r['options'])
    seg_cnt = {s: sum(1 for o in r['options'] if o['segment'] == s)
               for s in ('Stitching', 'Assembly', 'Stockfitting')}
    coll = sorted([(o['seq'], o['name_zh'], o['name_vi']) for o in r['options']
                   if o['segment'] == 'Assembly' and o['seq'] in (21, 22)])
    ok3 = (got == SEED_SET and seg_cnt == {'Stitching': 20, 'Assembly': 29, 'Stockfitting': 14}
           and coll == [(21, '打磨机', 'Máy mài thô'), (22, '打磨机', 'Máy mài thô (mài keo mũi)')])
    record("全值域真點：63 列逐點==canonical；段別20/29/14；seq21/22同名異越文兩列都在", ok3,
           f"逐點相等={got==SEED_SET} 段別={seg_cnt} 碰撞列={coll}")

    # ── T4 情境A 缺表(no such table) → 永不空：ok:True + 回退 63 + degraded ──────────
    make_db(migrated=True); raw(db.DB_PATH, 'DROP TABLE machine_type')
    r = db.list_machine_types()
    okA = (r.get('ok') is True and len(r.get('options', [])) == 63
           and r.get('source') == 'builtin_fallback' and r.get('degraded') is True
           and 'no such table' in (r.get('reason') or '').lower())
    record("情境A 缺表：ok:True + 回退 canonical 63 + degraded + reason=no such table(永不空)", okA,
           f"ok={r.get('ok')} n={len(r.get('options',[]))} source={r.get('source')} "
           f"degraded={r.get('degraded')} reason={r.get('reason')}")

    # ── T5 情境B 空表(0 列) → 永不空：ok:True + 回退 63 + degraded ───────────────────
    make_db(migrated=True); raw(db.DB_PATH, 'DELETE FROM machine_type')
    r = db.list_machine_types()
    okB = (r.get('ok') is True and len(r.get('options', [])) == 63
           and r.get('source') == 'builtin_fallback' and r.get('degraded') is True)
    record("情境B 空表(0列)：ok:True + 回退 canonical 63 + degraded(不再靜默 ok:True+空)", okB,
           f"ok={r.get('ok')} n={len(r.get('options',[]))} source={r.get('source')} degraded={r.get('degraded')}")

    # ── T6 回退內容 == canonical(全值域)：A/B 回退的 63 列逐點與常數一致 ─────────────
    fb = set((o['segment'], o['seq'], o['name_zh'], o['name_vi']) for o in r['options'])
    record("回退內容==canonical 常數(回退不是隨便塞，是真點全值域)", fb == SEED_SET,
           f"回退逐點==常數={fb==SEED_SET} 回退列數={len(r['options'])}")

    # ── T7 單源一致：migrate seed 灌出的 DB 列(集合) == MACHINE_TYPE_SEED == 回退來源 ─
    p = make_db(migrated=True)
    dbrows = set(sqlite3.connect(p).execute(
        'SELECT segment,seq,name_zh,name_vi FROM machine_type').fetchall())
    record("單源一致：M020 灌出的 DB 列 == MACHINE_TYPE_SEED 常數(migrate 與回退同吃一份)",
           dbrows == SEED_SET, f"DB列==常數={dbrows==SEED_SET} DB列數={len(dbrows)}")

    # ── T8 部分列不過度回退：只剩 1 列 → source=db(非回退)，回真實 1 列 ──────────────
    make_db(migrated=True)
    raw(db.DB_PATH, "DELETE FROM machine_type WHERE NOT (segment='Stitching' AND seq=1)")
    r = db.list_machine_types()
    ok7 = (r.get('source') == 'db' and len(r.get('options', [])) == 1 and not r.get('degraded'))
    record("部分列(1列)不觸發回退：source=db、回真實 1 列(回退只在『真空』時才動)", ok7,
           f"source={r.get('source')} n={len(r.get('options',[]))} degraded={r.get('degraded')}")

    # ── T9 前端契約：全空情境恆 ok:True + 非空 → 前端 line 629(ok && array)必 populate ─
    make_db(migrated=True); raw(db.DB_PATH, 'DROP TABLE machine_type')
    rA = db.list_machine_types()
    make_db(migrated=True); raw(db.DB_PATH, 'DELETE FROM machine_type')
    rB = db.list_machine_types()
    ok9 = all(x.get('ok') is True and isinstance(x.get('options'), list) and len(x['options']) > 0
              for x in (rA, rB))
    record("前端契約：兩全空情境皆 ok:True + options 非空陣列(前端必填滿、不退化為自由輸入)", ok9,
           f"A(ok={rA.get('ok')},n={len(rA.get('options',[]))}) B(ok={rB.get('ok')},n={len(rB.get('options',[]))})")

    # ── T10 HTTP 契約(端到端)：/api/machine_types 於空表 DB 回 200 + ok:True + 非空 ───
    try:
        # 用 init_db() 建庫：除 schema/M020 外還 seed 預設 sys_users(before_request 需登入)
        d = tempfile.mkdtemp(prefix='mt_http_'); _TMPDIRS.append(d)
        db.DB_PATH = os.path.join(d, 'atlas.db'); migrate.DB = db.DB_PATH
        db.init_db()
        uid_row = sqlite3.connect(db.DB_PATH).execute(
            'SELECT id FROM sys_users ORDER BY id LIMIT 1').fetchone()
        raw(db.DB_PATH, 'DELETE FROM machine_type')       # 空表情境
        from app import app as flask_app
        flask_app.config['TESTING'] = True
        cl = flask_app.test_client()
        if uid_row:
            with cl.session_transaction() as s:
                s['user_id'] = uid_row[0]
        resp = cl.get('/api/machine_types')
        j = resp.get_json()
        ok10 = (resp.status_code == 200 and j and j.get('ok') is True
                and isinstance(j.get('options'), list) and len(j['options']) == 63)
        record("HTTP 契約：GET /api/machine_types(空表) → 200 + ok:True + options=63", ok10,
               f"status={resp.status_code} ok={j.get('ok') if j else None} "
               f"n={len(j.get('options',[])) if j else 0} source={j.get('source') if j else None}")
    except Exception as e:
        record("HTTP 契約：GET /api/machine_types(空表) → 200 + ok:True + options=63", False,
               f"[未驗項] test_client 例外：{type(e).__name__}: {e}")

    # ── 收尾 ──────────────────────────────────────────────────────────────────────
    for d in _TMPDIRS:
        shutil.rmtree(d, ignore_errors=True)
    passed = sum(1 for _, ok in RESULTS if ok); total = len(RESULTS)
    print("\n" + "=" * 66)
    print(f"machine_type 下拉『永不空單降級』自測：{passed}/{total} " +
          ("GREEN 全綠" if passed == total else "RED 有紅"))
    print("=" * 66)
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
