#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
機種二階字典 machine_type（M020）—— 嚴格自測（真跑真斷言，不搜字串）。

背景：機器（機種）改二階（製程段 + 機器中文/越文）。migration M020 建 machine_type 表並逐字
      灌入 63 列（Stitching 20 / Assembly 29 / Stockfitting 14）。唯一鍵＝(segment,name_zh,name_vi)
      （＝Jim 指定「(製程段+全名)」）。Assembly seq 21/22 同名「打磨机」異越文，兩列都必須匯入。

自測項：
  T1  M020 套到全新 DB → 恰 63 列、20/29/14 split。
  T2  唯一鍵容納 21/22：Assembly「打磨机」恰 2 列，越文各異，都在。
  T3  紅向實證：若把唯一鍵誤設成 (segment,name_zh)，用**同一批 INSERT OR IGNORE** 灌入 →
      seq 22 會被當重複剔除 → 只剩 62 列、且 Assembly「打磨机」只剩 1 列（證明 merge/dedup 會丟值）。
  T4  零損失（純加法）：M020 每一句 SQL 只碰 machine_type（CREATE machine_type / INSERT machine_type）——
      不含任何 ALTER/DROP/UPDATE/DELETE，也不碰 ie_process 或任何既有表（靜態掃 SQL）。
  T5  M 編號：本批 id＝M020，且 M017/M018/M019 不在本分支 migrate.py（跨分支占用，R19）。

全程隔離：只用臨時 DB（自建自刪），不碰正式庫 / ME129 / 任何現場 DB。無 subprocess。
跑法： python test_machine_type.py
"""
import io
import os
import re
import sqlite3
import sys
import tempfile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

REPO = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(REPO, 'flask_backend')
sys.path.insert(0, BE)

sys.path.insert(0, os.path.join(REPO, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
results = []
VERDICTS = []
OBS_POS = []   # 正向:(被測 id, ok, 庫裡實際值)


def rec(msg, ok):
    results.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def _load_m020():
    import importlib.util
    spec = importlib.util.spec_from_file_location('_mig_mt', os.path.join(BE, 'migrate.py'))
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    m = [x for x in mig.MIGRATIONS if x['id'] == 'M020']
    return mig, (m[0] if m else None)


def apply_m020(conn, create_sql=None):
    """套 M020：若給 create_sql 則用它取代原 CREATE（供 T3 紅向換唯一鍵），INSERT 照原批。"""
    _, m = _load_m020()
    replaced = 0
    for sql in m['sql']:
        s = sql.strip()
        if s.upper().startswith('CREATE TABLE') and create_sql is not None:
            conn.execute(create_sql)
            replaced += 1
        else:
            conn.execute(sql)
    conn.commit()
    return replaced


def t1_t2(tmp):
    path = os.path.join(tmp, 't1.db')
    conn = sqlite3.connect(path)
    apply_m020(conn)
    n = conn.execute("SELECT COUNT(*) FROM machine_type").fetchone()[0]
    rec(f"T1 恰 63 列（實得 {n}）", n == 63)
    OBS_POS.append(('T1', n == 63, n))
    split = dict(conn.execute("SELECT segment, COUNT(*) FROM machine_type GROUP BY segment").fetchall())
    want = {'Stitching': 20, 'Assembly': 29, 'Stockfitting': 14}
    rec(f"T1 split 20/29/14（實得 {split}）", split == want)

    dm = conn.execute(
        "SELECT seq, name_vi FROM machine_type WHERE segment='Assembly' AND name_zh='打磨机' ORDER BY seq"
    ).fetchall()
    both = ([r[0] for r in dm] == [21, 22]) and (dm[0][1] != dm[1][1]) if len(dm) == 2 else False
    rec(f"T2 唯一鍵容納 21/22：Assembly「打磨机」2 列且越文各異（實得 {dm}）", both)
    OBS_POS.append(('T2', len(dm) == 2, len(dm)))
    conn.close()


def t3_red(tmp):
    """紅向：唯一鍵誤設 (segment,name_zh) → 同一批 INSERT OR IGNORE 會丟掉 seq 22。"""
    path = os.path.join(tmp, 't3.db')
    conn = sqlite3.connect(path)
    wrong = '''CREATE TABLE machine_type (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        segment TEXT NOT NULL, seq INTEGER NOT NULL,
        name_zh TEXT NOT NULL, name_vi TEXT NOT NULL,
        UNIQUE(segment, name_zh)
    )'''
    replaced = apply_m020(conn, create_sql=wrong)
    # 機制層:CREATE 必須恰好換掉 1 句,且庫裡的表定義真的是誤鍵
    ddl = (conn.execute("SELECT sql FROM sqlite_master WHERE name='machine_type'").fetchone() or [''])[0]
    mech = None
    if replaced != 1:
        mech = '破壞沒下成功:CREATE TABLE 換掉 %d 句(要恰好 1 句)' % replaced
    elif 'UNIQUE(segment, name_zh)' not in ddl:
        mech = '破壞沒下成功:表定義不是誤鍵'
    n = conn.execute("SELECT COUNT(*) FROM machine_type").fetchone()[0]
    dm = conn.execute(
        "SELECT COUNT(*) FROM machine_type WHERE segment='Assembly' AND name_zh='打磨机'").fetchone()[0]
    red_rows = [('T1', n == 63, n), ('T2', dm == 2, dm)]
    for t in ('T1', 'T2'):
        v = RF.judge('T3 誤用 (segment,name_zh) 唯一鍵 → %s' % t, t, RF.observations(OBS_POS), red_rows, mech)
        VERDICTS.append(v)
        print('  ' + v.line())
    # 誤鍵下：總數 62（少 1）、打磨机只剩 1 列 → 證明 dedup/merge 會丟掉 21 或 22 其中一列
    dropped_ok = (n == 62) and (dm == 1)
    rec(f"T3 紅向：誤用 (segment,name_zh) 唯一鍵 → 62 列、打磨机剩 1（實得 n={n}, 打磨机={dm}）", dropped_ok)
    conn.close()


def t4_zero_loss():
    _, m = _load_m020()
    bad = []
    forbidden = re.compile(r'\b(ALTER|DROP|UPDATE|DELETE|TRUNCATE)\b', re.IGNORECASE)
    touches_other = re.compile(r'\b(ie_process|ob_header|ob_articles|ds04_orders|equipment_types)\b',
                               re.IGNORECASE)
    for sql in m['sql']:
        if forbidden.search(sql):
            bad.append(('forbidden-op', sql[:60]))
        if touches_other.search(sql):
            bad.append(('touches-existing-table', sql[:60]))
        # 每句只能提到 machine_type（或是索引）——不得寫到任何既有表
        if 'machine_type' not in sql.lower() and not sql.strip().upper().startswith('CREATE INDEX'):
            bad.append(('not-machine_type', sql[:60]))
    rec(f"T4 零損失：M020 純加法，只碰 machine_type，無 ALTER/DROP/UPDATE/DELETE（違規={bad or '無'}）",
        not bad)


def t5_mnum():
    mig, m = _load_m020()
    ids = [x['id'] for x in mig.MIGRATIONS]
    rec(f"T5 本批 id＝M020 且僅一支（實得 M020×{ids.count('M020')}）", m is not None and ids.count('M020') == 1)
    clash = [i for i in ('M017', 'M018', 'M019') if i in ids]
    rec(f"T5 本分支 migrate.py 不含 M017/M018/M019（跨分支占用，R19；實得撞號={clash or '無'}）", not clash)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        print("### T1/T2 M020 → 63 列、20/29/14、21/22 並存")
        t1_t2(tmp)
        print("### T3 紅向：誤用 (segment,name_zh) 唯一鍵會丟值")
        t3_red(tmp)
        print("### T4 零損失（純加法，靜態掃 SQL）")
        t4_zero_loss()
        print("### T5 M 編號 M020（R19 跨分支唯一）")
        t5_mnum()
    npass = sum(results)
    print(f"\n  合計 {npass} PASS / {len(results) - npass} FAIL / {len(results)} 項")
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (all(results) and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
