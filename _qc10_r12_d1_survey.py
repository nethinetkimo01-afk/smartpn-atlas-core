# -*- coding: utf-8 -*-
r"""R12-D1 現況實查探針（可重跑）：外鍵／唯一鍵／NOT NULL 到底有沒有、到底擋不擋。

★為什麼要這支：D1 的要求是「**先查現況再補，不重造**」。
  而「有沒有 FK」這件事**不能只看 schema** —— SQLite 的 FK 預設**不強制執行**，
  有定義不等於會擋；反過來，`PRAGMA foreign_keys=ON` 也不等於每張表都有定義。
  ∴ 必須**真的塞一筆孤兒列進去看它擋不擋**。

★本輪踩過的坑（留給下一棒）：第一次用裸 `sqlite3.connect()` 探，讀到
  `PRAGMA foreign_keys = 0` 就差點下結論「外鍵整個沒生效」——**那是探針自己的連線**，
  App 走的是 `database.get_conn()`，它有 `PRAGMA foreign_keys = ON`（`database.py:27`）。
  **用錯連線去探，探到的是自己。**

★本檔的「紅」＝**現況的真缺口**，不是「壞掉了」。它是 D1 補洞前的基準線。
"""
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend')
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


# (要塞的孤兒列, 說明, 這條關聯應不應該被擋)
ORPHANS = [
    ("INSERT INTO ob_articles (header_id, art, model_id) VALUES (999999,'D1-PROBE',1)",
     'ob_articles.header_id -> ob_header.id', True),
    ("INSERT INTO model_ie_process (model_id,eolr,segment,zone,seq) "
     "VALUES (999999,60,'cutting','裁斷機',1)",
     'model_ie_process.model_id -> model.id（孤兒 IE 列）', True),
    ("INSERT INTO ie_stage (header_id,stage_name) VALUES (999999,'孤兒版本')",
     'ie_stage.header_id -> ob_header.id（孤兒鎖定版）', True),
]


def main():
    W = os.path.join(tempfile.gettempdir(), 'r12_d1_%d.db' % os.getpid())
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(W + s)
        except OSError:
            pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = W
    import sqlite3
    import database as db
    import migrate
    db.init_db()
    c0 = sqlite3.connect(W)
    migrate.apply_all(c0, verbose=False)
    c0.commit()
    c0.close()

    print('=' * 96)
    print('R12-D1 現況實查：外鍵／唯一鍵（真塞孤兒列，不只看 schema）')
    print('=' * 96)

    conn = db.get_conn()
    fkon = conn.execute('PRAGMA foreign_keys').fetchone()[0]
    ck('D1-0 前提自證：App 連線的 FK 強制執行是開的（關著的話下面全是空測）',
       fkon == 1, 'PRAGMA foreign_keys = %r（1=強制執行）' % fkon)

    print('\n-- D1-a 逐條關聯：孤兒列擋不擋 --')
    for sql, lab, should_block in ORPHANS:
        try:
            conn.execute(sql)
            conn.commit()
            ck('D1-a[%s] 孤兒列被擋' % lab, not should_block,
               '★**寫進去了** —— 該關聯無 FK 定義，孤兒列可產生')
        except Exception as e:
            ck('D1-a[%s] 孤兒列被擋' % lab, True, '%s' % type(e).__name__)

    print('\n-- D1-b 全庫盤點 --')
    tabs = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    withfk = [t for t in tabs
              if conn.execute('PRAGMA foreign_key_list("%s")' % t).fetchall()]
    KEY = ['model', 'model_ie_process', 'ob_header', 'ob_articles', 'ie_process',
           'ie_stage', 'sys_users', 'allocation_item', 'ds04_orders', 'ie_review',
           'lock_history']
    key_nofk = [t for t in KEY if t in tabs and t not in withfk]
    print('   表數 %d／有 FK 定義 %d：%s' % (len(tabs), len(withfk), withfk))
    ck('D1-b ★關鍵表都有 FK 定義', not key_nofk,
       ('缺 %d 張：%s' % (len(key_nofk), key_nofk)) if key_nofk else '全部齊')

    uniq = {}
    for t in KEY:
        if t not in tabs:
            continue
        uniq[t] = [i['name'] for i in conn.execute('PRAGMA index_list("%s")' % t)
                   if i['unique']]
    nouniq = [t for t, u in uniq.items() if not u]
    ck('D1-c ★關鍵表都有唯一鍵', not nouniq,
       ('缺 %d 張：%s' % (len(nouniq), nouniq)) if nouniq else str(uniq))

    conn.close()
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(W + s)
        except OSError:
            pass

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('R12-D1 現況實查： %d 綠 / %d 紅　（紅 ＝ 現況的真缺口，不是壞掉）' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
