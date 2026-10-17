# -*- coding: utf-8 -*-
r"""G2-1 紅向：Model 路的版本維（M038）—— 帶資料驗，不是空庫綠。

要證的四件事，缺一條這支遷移就不算數：
  ① **零損失**：既有列一列不少、逐格一字不改（rebuild 換 UNIQUE 是搬表，搬表會掉東西）。
  ② **回填不留 NULL**：`stage_id` 全部有值。
     ★這條不是形式：唯一鍵裡只要有一欄是 NULL，SQLite 就把兩列視為互異 ⇒
       那道唯一鍵**從未擋過任何東西**（本專案實得過的坑）。
  ③ **CHECK 真的擋得住**：忘了帶 stage_id 的寫入要**當場失敗**，
     而不是安靜地生出一列不屬於任何版本的資料。
  ④ ★**兩個版本可以並存**：同一個 (model,eolr,segment,zone,seq) 在不同 stage 各一列。
     這正是 M038 之前**做不到**的事 —— 所以還要有一條對照組：
     在 M037 的舊 schema 上做同一件事，**必須失敗**。
     沒有那條對照組，④ 的綠只證明「現在可以」，證不到「以前不行、是我修好的」。

跑法：python _g2_redproof.py
"""
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'flask_backend'))
import migrate as MG                    # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF                   # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def build(upto):
    """建一個新庫並套用 MIGRATIONS 到 `upto`（含）。回 (conn, path)。"""
    path = os.path.join(tempfile.mkdtemp(prefix='g2_'), 'db.sqlite')
    sqlite3.connect(path).close()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    keep = MG.MIGRATIONS
    idx = [m['id'] for m in keep].index(upto)
    MG.MIGRATIONS = keep[:idx + 1]
    try:
        MG.apply_all(conn)
    finally:
        MG.MIGRATIONS = keep
    conn.commit()
    return conn, path


def seed(conn, n=5):
    """種 n 道 + 一個 model。回 (model_id, 指紋)。"""
    # ★照 `model` 的**實得** schema 種：`model_key` 是 NOT NULL（PRAGMA 量到的，
    #   不是猜的）。第一版猜成 `model_name` → IntegrityError 當場炸 ——
    #   那不是壞事：種不進去就沒有東西可驗，寧可炸也不要在空表上跑出一排假綠。
    conn.execute("INSERT INTO model (id, model_key, display_name) "
                 "VALUES (1, 'SIM-M-KEY', 'SIM-M')")
    for s in range(1, n + 1):
        conn.execute(
            'INSERT INTO model_ie_process '
            '(model_id, eolr, segment, zone, seq, part_name, standard_time) '
            "VALUES (1, 60, 'stitching', 'ATOM', ?, ?, ?)",
            (s, 'P-%d' % s, s * 1.5))
    conn.commit()
    return 1


def cols_of(conn, t):
    return [c[1] for c in conn.execute('PRAGMA table_info("%s")' % t)]


def fingerprint(conn, cols):
    """只對**M038 之前就存在的欄位**取指紋（新欄本來就會變，納入會是假紅）。"""
    import hashlib
    h = hashlib.sha256()
    q = 'SELECT %s FROM model_ie_process ORDER BY id' % ','.join(
        '"%s"' % c for c in cols)
    n = 0
    for row in conn.execute(q):
        h.update(repr(tuple(row)).encode('utf-8'))
        n += 1
    return n, h.hexdigest()


def main():
    print('=' * 92)
    print('G2-1 紅向：M038 Model 路版本維（帶資料）')
    print('=' * 92)

    # ── 先在 M037 的舊 schema 上種資料、取指紋 ─────────────────────────
    conn, path = build('M037')
    seed(conn, 5)
    old_cols = cols_of(conn, 'model_ie_process')
    ck('P-0 前提：M037 的 model_ie_process **沒有** stage_id（不然本支無事可證）',
       'stage_id' not in old_cols, '欄數 %d' % len(old_cols))
    n0, fp0 = fingerprint(conn, old_cols)
    ck('P-1 前提：真的有種到資料（空表上做零損失斷言是恆綠）', n0 == 5, '%d 列' % n0)

    # ── ★對照組：舊 schema 上「同位置的第二版」必須失敗 ────────────────
    #    這條先做，因為它證的是「M038 之前真的不行」。
    try:
        conn.execute(
            'INSERT INTO model_ie_process '
            '(model_id, eolr, segment, zone, seq, part_name) '
            "VALUES (1, 60, 'stitching', 'ATOM', 1, '第二版的第1道')")
        conn.commit()
        blocked, why = False, '竟然插進去了'
    except sqlite3.IntegrityError as e:
        blocked, why = True, str(e)[:80]
    ck('★對照 M037 舊 schema：同位置的第二版**插不進去**（證明舊 UNIQUE 就是那道牆）',
       blocked, why)

    # ── 套用 M038 ────────────────────────────────────────────────────
    keep = MG.MIGRATIONS
    idx = [m['id'] for m in keep].index('M038')
    MG.MIGRATIONS = keep[:idx + 1]
    try:
        MG.apply_all(conn)
    finally:
        MG.MIGRATIONS = keep
    conn.commit()

    # ── ① 零損失 ─────────────────────────────────────────────────────
    n1, fp1 = fingerprint(conn, old_cols)
    ck('① ★零損失：列數相同', n1 == n0, '%d → %d' % (n0, n1))
    ck('① ★零損失：**舊欄逐格 sha256 一字不差**（只比 M038 之前就有的欄）',
       fp1 == fp0, '%s vs %s' % (fp0[:16], fp1[:16]))

    # ── ② 回填不留 NULL ──────────────────────────────────────────────
    nulls = conn.execute(
        'SELECT COUNT(*) FROM model_ie_process WHERE stage_id IS NULL').fetchone()[0]
    ck('② ★回填後 stage_id **零個 NULL**（唯一鍵含 NULL 欄＝從未擋過任何東西）',
       nulls == 0, '%d 個 NULL' % nulls)
    stages = conn.execute('SELECT id, model_id, stage_name FROM model_ie_stage').fetchall()
    ck('② 初版真的被建出來，且道都掛在它底下',
       len(stages) == 1 and conn.execute(
           'SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?',
           (stages[0]['id'],)).fetchone()[0] == 5,
       [tuple(s) for s in stages])

    # ── 新舊 UNIQUE ──────────────────────────────────────────────────
    ddl = conn.execute(
        "SELECT sql FROM sqlite_master WHERE name='model_ie_process'").fetchone()[0]
    flat = ' '.join(ddl.split())
    ck('新 UNIQUE 已就位（含 stage_id）',
       'UNIQUE(model_id, eolr, segment, zone, seq, stage_id)' in flat)
    ck('舊 UNIQUE 已移除（不然兩版還是互斥）',
       'UNIQUE(model_id, eolr, segment, zone, seq)' not in flat.replace(
           'UNIQUE(model_id, eolr, segment, zone, seq, stage_id)', ''))

    # ── ③ CHECK 真的擋得住 ───────────────────────────────────────────
    try:
        conn.execute(
            'INSERT INTO model_ie_process '
            '(model_id, eolr, segment, zone, seq, part_name) '
            "VALUES (1, 60, 'stitching', 'ATOM', 99, '忘了帶 stage_id')")
        conn.commit()
        checked, why3 = False, '竟然插進去了（NULL stage_id 沒被擋）'
    except sqlite3.IntegrityError as e:
        conn.rollback()
        checked, why3 = True, str(e)[:80]
    ck('③ ★忘了帶 stage_id → **當場失敗**（不是安靜生出無主的列）', checked, why3)

    # ── ④ 兩個版本並存 ───────────────────────────────────────────────
    conn.execute("INSERT INTO model_ie_stage (model_id, stage_name) VALUES (1, 'v2')")
    v2 = conn.execute('SELECT id FROM model_ie_stage WHERE stage_name=?',
                      ('v2',)).fetchone()['id']
    try:
        conn.execute(
            'INSERT INTO model_ie_process '
            '(model_id, eolr, segment, zone, seq, part_name, stage_id) '
            "VALUES (1, 60, 'stitching', 'ATOM', 1, 'v2 的第1道', ?)", (v2,))
        conn.commit()
        ok4, why4 = True, ''
    except sqlite3.IntegrityError as e:
        ok4, why4 = False, str(e)[:80]
    ck('④ ★同位置的第二版**插得進去了**（M038 之前這一步是失敗的，見上方對照組）',
       ok4, why4 or '已寫入')
    # 紅向框架:本檔唯一的紅向 = 上方「對照組」—— 拿掉 M038(只套到 M037)再做同一個插入。
    #   觀測值 = 資料庫對同一個 INSERT 的實際回應(寫入 / IntegrityError 原文);被測斷言 = ④
    VERDICTS.append(RF.judge('對照:拿掉 M038(停在 M037 舊 schema)', '④',
                             RF.observations([('④', ok4, why4 or '已寫入')]),
                             [('④', not blocked, '已寫入' if not blocked else why)]))

    # ── ④b 兩版互不影響（改新版，舊版一字不動）─────────────────────
    before = conn.execute(
        'SELECT part_name FROM model_ie_process WHERE stage_id=? AND seq=1',
        (stages[0]['id'],)).fetchone()['part_name']
    conn.execute(
        "UPDATE model_ie_process SET part_name='v2 改過了' WHERE stage_id=? AND seq=1",
        (v2,))
    conn.commit()
    after = conn.execute(
        'SELECT part_name FROM model_ie_process WHERE stage_id=? AND seq=1',
        (stages[0]['id'],)).fetchone()['part_name']
    ck('④b ★改新版一格 → **舊版一字不動**（05 部二節 #5「原版不動」）',
       before == after == 'P-1', '舊版 %r → %r' % (before, after))

    conn.close()
    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 92)
    return 0 if r == 0 else 1





# ══════════════════════════════════════════════════════════════════════════
# G2-2：另存新檔 ＝ 複製【整組】。獨立 main，可單獨跑。
# ══════════════════════════════════════════════════════════════════════════
def main2():
    print('=' * 92)
    print('G2-2 紅向：Model 路另存新檔（複製整組，含 post 值的 row_id 重對應）')
    print('=' * 92)
    R.clear()
    conn, path = build('M038')
    # ★M038 之後 `stage_id` 有 CHECK ⇒ 種資料**必須**帶版本。
    #   第一版沿用 G2-1 的 `seed()`（不帶 stage_id）→ 當場
    #   `CHECK constraint failed: stage_id IS NOT NULL`。
    #   那不是測試壞了，是守衛在做它該做的事 —— 順手又證了一次 ③。
    conn.execute("INSERT INTO model (id, model_key, display_name) "
                 "VALUES (1, 'SIM-M-KEY', 'SIM-M')")
    conn.execute("INSERT INTO model_ie_stage (model_id, stage_name) VALUES (1, '初版')")
    st0 = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    for s_ in range(1, 5):
        conn.execute(
            'INSERT INTO model_ie_process '
            '(model_id, eolr, segment, zone, seq, part_name, standard_time, stage_id) '
            "VALUES (1, 60, 'stitching', 'ATOM', ?, ?, ?, ?)",
            (s_, 'P-%d' % s_, s_ * 1.5, st0))
    conn.commit()
    conn.close()

    os.environ['ATLAS_DB'] = path
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    'flask_backend'))
    import importlib
    import database as DB
    importlib.reload(DB)

    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    src = c.execute('SELECT id FROM model_ie_stage WHERE model_id=1').fetchone()['id']
    # 種 post 工序與 post 值（不種的話「複製 post 值」那條是空的＝恆綠）
    c.execute("INSERT INTO model_post_op (model_id, segment, zone, seq, name_zh) "
              "VALUES (1,'stitching','ATOM',1,'車縫')")
    op = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    rows = [r['id'] for r in c.execute(
        'SELECT id FROM model_ie_process WHERE stage_id=? ORDER BY seq', (src,))]
    for i, rid in enumerate(rows, 1):
        c.execute('INSERT INTO model_ie_post_value (row_id, post_op_id, std, act) '
                  'VALUES (?,?,?,?)', (rid, op, i * 2.0, i * 3.0))
    c.commit()

    N = c.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
    K = c.execute('SELECT COUNT(*) FROM model_ie_post_value').fetchone()[0]
    ck('P-0 前提：來源版真的有道、也有 post 值（空的話下面全是恆綠）',
       N == 4 and K == 4, 'process %d 列／post_value %d 列' % (N, K))
    c.close()

    res = DB.create_model_ie_stage(1, '我自己取的名字', source_stage_id=src, user='ed1')
    ck('★另存回報成功，且用的是 **editor 自己取的名字**（C-021，非流水號）',
       res.get('ok') and res.get('stage_name') == '我自己取的名字', res)

    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    N2 = c.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
    K2 = c.execute('SELECT COUNT(*) FROM model_ie_post_value').fetchone()[0]
    ck('★D 判準：model_ie_process  N → 2N', N2 == 2 * N, '%d → %d' % (N, N2))
    ck('★D 判準：model_ie_post_value K → 2K（★舊路漏的就是這一類表）',
       K2 == 2 * K, '%d → %d' % (K, K2))

    new = res['stage_id']
    # ── ★核心：新版的 post 值必須指向**新版自己的列**，不是舊版的列 ──────
    bad = c.execute(
        'SELECT COUNT(*) FROM model_ie_post_value v '
        '  JOIN model_ie_process p ON p.id = v.row_id '
        ' WHERE p.stage_id != ? AND v.id > (SELECT MAX(id) FROM model_ie_post_value '
        '                                     WHERE row_id IN (SELECT id FROM '
        '                                     model_ie_process WHERE stage_id=?))',
        (new, src)).fetchone()[0]
    newpv = c.execute(
        'SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process p '
        'ON p.id=v.row_id WHERE p.stage_id=?', (new,)).fetchone()[0]
    ck('★新版的 post 值**掛在新版自己的列**上（row_id 有依 id_map 重對應）',
       newpv == K, '新版底下的 post 值 %d 筆（期望 %d）' % (newpv, K))

    # ── 「原版不動」：改新版一格 → 舊版一字不動（含 post 值）─────────────
    b_row = c.execute('SELECT part_name FROM model_ie_process '
                      'WHERE stage_id=? AND seq=1', (src,)).fetchone()['part_name']
    b_pv = c.execute(
        'SELECT v.std FROM model_ie_post_value v JOIN model_ie_process p '
        'ON p.id=v.row_id WHERE p.stage_id=? AND p.seq=1', (src,)).fetchone()['std']
    c.execute("UPDATE model_ie_process SET part_name='新版改過' "
              'WHERE stage_id=? AND seq=1', (new,))
    c.execute('UPDATE model_ie_post_value SET std=999 WHERE row_id=('
              'SELECT id FROM model_ie_process WHERE stage_id=? AND seq=1)', (new,))
    c.commit()
    a_row = c.execute('SELECT part_name FROM model_ie_process '
                      'WHERE stage_id=? AND seq=1', (src,)).fetchone()['part_name']
    a_pv = c.execute(
        'SELECT v.std FROM model_ie_post_value v JOIN model_ie_process p '
        'ON p.id=v.row_id WHERE p.stage_id=? AND p.seq=1', (src,)).fetchone()['std']
    ck('★改新版的道 → 舊版**一字不動**（05 部二節 #5）',
       b_row == a_row == 'P-1', '%r → %r' % (b_row, a_row))
    ck('★改新版的 post 值 → 舊版的 post 值**一字不動**'
       '（沒重對應的話這裡會被改到，且畫面看不出來）',
       b_pv == a_pv == 2.0, '%r → %r' % (b_pv, a_pv))

    c.close()
    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    # 兩段各自獨立：G2-1 驗 schema，G2-2 驗另存。任一段紅就非 0。
    rc1 = main()
    try:
        rc2 = main2()
    except Exception:                     # 紅向框架:G2-2 崩了也要把 G2-1 的紅向判定印出來(崩潰照記紅)
        import traceback
        traceback.print_exc()
        rc2 = 1
    # G2-2 只有正向斷言、沒有任何破壞 ⇒ 不產生紅向判定(照實記,不替它補)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(0 if (rc1 == 0 and rc2 == 0 and all(v.counted for v in VERDICTS)) else 1)
