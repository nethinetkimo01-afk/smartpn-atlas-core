#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Schema 單一真相來源 —— 嚴格自測（真跑真斷言，不搜字串）。

背景：全庫掃差集發現 ie_stage / ie_edit_log / ie_process_group / bianzhi_unit_manual /
      bianzhi_monthly_manual / sys_users / recalc_lock **建不出來**卻被程式碼實際讀寫
      （只存在於匯入腳本、init_db 命令式建表、或執行期 lazy create）。M014 把它們收進
      MIGRATIONS，讓「建庫 / 既有庫升級 / 開機守門期望」三者共用同一份定義。

三項嚴格自測：
  T1 全新空 DB → init_db（末段自動跑 apply_all）→ 服務起得來（release_gate.check_schema 過 +
     db_identity guard 過）+ expected_schema 的每一張表都真的存在且欄位齊。
  T2 舊 DB 升級路徑 → 模一個「缺這 7 張表、但有既有資料」的舊庫 → apply_all → 不炸 +
     既有資料零損失（逐筆 sentinel 比對）+ 7 張表補齊。
  T3 抽掉任一 CREATE → 變紅 → 對 7 張新表逐一：fresh DB DROP 掉該表 → check_schema 必須
     回 not-ok 且指名該表（證明 release_gate 現在真的守得到它們；M014 之前守不到）。

全程隔離：只用臨時 DB（本檔自建自刪），不碰正式庫 / ME129 / 任何現場 DB。
跑法： python test_schema_single_source.py
"""
import io
import os
import sqlite3
import sys
import tempfile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

REPO = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(REPO, 'flask_backend')
sys.path.insert(0, BE)

NEW_TABLES = ['ie_stage', 'ie_edit_log', 'ie_process_group',
              'bianzhi_unit_manual', 'bianzhi_monthly_manual', 'sys_users', 'recalc_lock']
results = []
sys.path.insert(0, os.path.join(REPO, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def rec(msg, ok):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def fresh_db(path):
    """用 init_db 建一個全新 DB（init_db 末段對 _is_new 會自動跑 apply_all）。"""
    os.environ['ATLAS_DB'] = path
    # 每個子程序重新載入，確保吃到當前 ATLAS_DB
    import importlib
    import database
    importlib.reload(database)
    database.init_db()
    return database


# ─────────────────────────────────────────────────────────────────────────────
# T1：全新空 DB → 服務起得來 + 表齊
# ─────────────────────────────────────────────────────────────────────────────
def t1(tmp):
    path = os.path.join(tmp, 't1_fresh.db')
    fresh_db(path)
    import release_gate as rg
    import db_identity as ident

    ok_schema, problems, detail = rg.check_schema(path)
    rec(f"T1 release_gate.check_schema 過（期望 {detail.get('expected_tables')} 表；problems={problems[:2]}）",
        ok_schema)

    # db_identity guard：全新 DB 應已被 init 自動烙印為 production 且驗身過
    id_ok, id_problems, _ = ident.verify(path, 'production')
    rec(f"T1 db_identity guard 過（problems={id_problems}）", id_ok)

    # expected_schema 每張表都在且欄位齊
    exp = rg.expected_schema()
    c = sqlite3.connect(path)
    missing = []
    for t, cols in exp.items():
        act = {r[1] for r in c.execute(f'PRAGMA table_info({t})')}
        if not act:
            missing.append(f'缺表 {t}')
        elif cols - act:
            missing.append(f'{t} 缺欄 {sorted(cols - act)}')
    c.close()
    rec(f"T1 expected_schema 全 {len(exp)} 表在 fresh DB 都存在且欄位齊（缺={missing[:3]}）", not missing)

    # 針對本批 7 張新表明確再確認一次
    c = sqlite3.connect(path)
    present = {t: {r[1] for r in c.execute(f'PRAGMA table_info({t})')} for t in NEW_TABLES}
    c.close()
    all7 = all(present[t] for t in NEW_TABLES)
    rec(f"T1 本批 7 張新表在 fresh DB 全部存在（{[t for t in NEW_TABLES if not present[t]] or '全在'}）", all7)


# ─────────────────────────────────────────────────────────────────────────────
# T2：舊 DB 升級路徑 → 不炸 + 零資料損失
# ─────────────────────────────────────────────────────────────────────────────
def t2(tmp):
    path = os.path.join(tmp, 't2_old.db')
    fresh_db(path)   # 先建一個完整的，再降級成「舊庫」
    c = sqlite3.connect(path)

    # 模「舊庫」：丟掉本批 7 張表 + 移除 M014 的施工紀錄（讓 apply_all 認為它沒跑過）
    for t in NEW_TABLES:
        c.execute(f'DROP TABLE IF EXISTS {t}')
    c.execute("DELETE FROM schema_migrations WHERE id='M014'")
    # 塞既有資料 sentinel：ob_header + ob_articles（升級不得動到）
    c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
              "VALUES ('ZZOLD_MODEL', 120, 1, '2026-01-01', '2026-01-01')")
    hid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    c.execute("INSERT INTO ob_articles (header_id, art) VALUES (?, 'ZZOLD-ART1')", (hid,))
    c.execute("INSERT INTO ob_articles (header_id, art) VALUES (?, 'ZZOLD-ART2')", (hid,))
    c.commit()
    before = {
        'ob_header': c.execute("SELECT COUNT(*) FROM ob_header").fetchone()[0],
        'ob_articles': sorted(r[0] for r in c.execute("SELECT art FROM ob_articles WHERE header_id=?", (hid,))),
        'lookup': c.execute("SELECT COUNT(*) FROM lookup_viet_zh").fetchone()[0],
    }
    # 確認「舊庫」現在真的缺表
    pre_missing = [t for t in NEW_TABLES
                   if not c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()]
    c.close()
    rec(f"T2 前置：模出的舊庫確實缺這 7 張表（缺 {len(pre_missing)}/7）", len(pre_missing) == 7)

    # 升級：apply_all（migrate.py 的既有庫升級路徑）
    import importlib, migrate
    importlib.reload(migrate)
    crashed = None
    conn = sqlite3.connect(path)
    try:
        migrate.apply_all(conn, verbose=False)
        conn.commit()
    except Exception as e:
        crashed = str(e)
    finally:
        conn.close()
    rec(f"T2 apply_all 升級不炸（err={crashed}）", crashed is None)

    c = sqlite3.connect(path)
    post_missing = [t for t in NEW_TABLES
                    if not c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()]
    rec(f"T2 升級後 7 張表補齊（仍缺 {post_missing or '無'}）", not post_missing)

    after = {
        'ob_header': c.execute("SELECT COUNT(*) FROM ob_header").fetchone()[0],
        'ob_articles': sorted(r[0] for r in c.execute("SELECT art FROM ob_articles WHERE header_id=?", (hid,))),
        'lookup': c.execute("SELECT COUNT(*) FROM lookup_viet_zh").fetchone()[0],
    }
    c.close()
    rec(f"T2 既有資料零損失（before={before} == after={after}）", before == after)


# ─────────────────────────────────────────────────────────────────────────────
# T3：抽掉任一 CREATE → 變紅
# ─────────────────────────────────────────────────────────────────────────────
def t3(tmp):
    path = os.path.join(tmp, 't3_fresh.db')
    fresh_db(path)
    import release_gate as rg

    all_red = True
    # 紅向框架:正向觀測值 = check_schema 對完整 fresh DB 的實際輸出(逐表:ok、指名該表的 problems)
    ok0, problems0, _ = rg.check_schema(path)
    base = RF.observations([('check_schema:' + t, ok0 and not any(t in p for p in problems0),
                             (ok0, [p for p in problems0 if t in p])) for t in NEW_TABLES])
    for t in NEW_TABLES:
        # 複製一份完整 fresh DB，DROP 掉其中一張新表 → check_schema 必須紅且指名該表
        dpath = os.path.join(tmp, f't3_drop_{t}.db')
        import shutil
        shutil.copy2(path, dpath)
        c = sqlite3.connect(dpath)
        c.execute(f'DROP TABLE {t}')
        c.commit()
        still = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
        c.close()
        ok, problems, _ = rg.check_schema(dpath)
        named = any(t in p for p in problems)
        v = RF.judge('T3 DROP %s' % t, 'check_schema:' + t, base,
                     [('check_schema:' + t, ok and not named, (ok, [p for p in problems if t in p]))],
                     '破壞沒下成功:DROP 之後 %s 仍在' % t if still else None)
        VERDICTS.append(v)
        print('  ' + v.line())
        red_ok = (not ok) and named
        all_red &= red_ok
        if not red_ok:
            print(f"      ! DROP {t} 後 check_schema ok={ok} problems={problems}")
    rec(f"T3 逐一 DROP 這 7 張新表 → check_schema 全部變紅且指名該表", all_red)

    # 反向對照：完整 fresh DB 必須綠（避免「永遠紅」的假陽性）
    ok, problems, _ = rg.check_schema(path)
    rec(f"T3 對照：完整 fresh DB check_schema 綠（problems={problems[:2]}）", ok)

    # 字面版「抽掉任一 CREATE」：這 7 張表必須在 expected_schema（＝schema.sql+MIGRATIONS）裡。
    # 若有人把 M014 的某個 CREATE 刪掉 → 該表從 expected_schema 消失 → 這條斷言立刻紅。
    exp = rg.expected_schema()
    not_pinned = [t for t in NEW_TABLES if t not in exp]
    rec(f"T3 這 7 張表都被 expected_schema 釘住（移除 M014 任一 CREATE 即紅；漏={not_pinned or '無'})",
        not not_pinned)


def t4():
    """M 編號全庫唯一（中樞 2026-07-16 指示：防撞號）。

    ★為什麼這條斷言值得存在：
      MIGRATIONS 是 append-only 的清單，兩個人（或兩批工作）同時往後加，很容易都挑到同一個下一號。
      撞號的後果是**安靜的**：apply_all 用 id 當「套過沒」的鍵，兩支同 id 的遷移只會跑到第一支，
      第二支永遠被當成「已套用」跳過——欄位缺著、沒有任何錯誤訊息。
      實測背景：M015 是批次代號與 migration id 撞名，正是這類混淆。
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location('_mig_uniq', os.path.join(BE, 'migrate.py'))
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    ids = [m['id'] for m in mig.MIGRATIONS]
    dups = sorted({i for i in ids if ids.count(i) > 1})
    rec(f"T4 M 編號全庫唯一（{len(ids)} 支，重複={dups or '無'}）", not dups)
    # 每支都要有 id 和 sql，否則 apply_all 會在現場才炸
    bad = [m.get('id', '(無 id)') for m in mig.MIGRATIONS if not m.get('id') or not m.get('sql')]
    rec(f"T4 每支遷移都有 id 與 sql（缺={bad or '無'}）", not bad)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        print("### T1 全新空 DB → 服務起得來 + 表齊")
        t1(tmp)
        print("### T2 舊 DB 升級 → 不炸 + 零資料損失")
        t2(tmp)
        print("### T3 抽掉任一 CREATE → 變紅")
        t3(tmp)
        print("### T4 M 編號全庫唯一（防撞號）")
        t4()
    npass = sum(results)
    print(f"\n  合計 {npass} PASS / {len(results) - npass} FAIL / {len(results)} 項")
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (all(results) and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
