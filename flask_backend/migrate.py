"""
Schema migration manager — ALL schema changes must go through here.

Rules:
  ALLOWED   : ADD COLUMN / CREATE TABLE / CREATE INDEX
  FORBIDDEN : DROP TABLE / DROP COLUMN / ALTER TABLE ... RENAME COLUMN

Usage:
  python flask_backend/migrate.py

Add migrations to the MIGRATIONS list below (append only, never remove).
Each migration is a dict: {'id': 'M001', 'desc': '...', 'sql': ['...']}
"""
import os, re, shutil, sqlite3
from datetime import datetime

BASE   = os.path.dirname(os.path.abspath(__file__))
# ATLAS_DB：與 database.py / db_backup.py 一致的覆寫方式。IE-VER 遷移要能在隔離副本上跑，
# 不能只認死 data/atlas.db（正式庫/基準庫都不該被開發流程直接動到）。
DB     = os.environ.get('ATLAS_DB') or os.path.join(BASE, 'data', 'atlas.db')
# ATLAS_BACKUP_DIR：備份目錄也要能覆寫。理由是 R1——在**真形狀庫副本**上演練時，
# 備份若固定寫進 `flask_backend/backup/`，就等於把真資料放進工作區，只靠 .gitignore 擋著。
# 預設值一字未動（129 現場行為完全不變），只是多一條覆寫路徑。
BACKUP = os.environ.get('ATLAS_BACKUP_DIR') or os.path.join(BASE, 'backup')

# ── Safety: reject forbidden SQL patterns ─────────────────────────────────────
FORBIDDEN = re.compile(
    r'\b(DROP\s+TABLE|DROP\s+COLUMN|ALTER\s+TABLE\s+\S+\s+RENAME\s+COLUMN|TRUNCATE)\b',
    re.IGNORECASE
)

def _check_safe(sql: str):
    m = FORBIDDEN.search(sql)
    if m:
        raise ValueError(f'Forbidden operation: {m.group(0)}')

# ── machine_type（M020）源頭參考表：唯一真相常數 ─────────────────────────────────
# D-25 源頭參考表 / D-42（R25）帳本單一表述律：這 63 列（Stitching 20 + Assembly 29 +
# Stockfitting 14）是機種二階字典的**唯一權威來源**。兩個消費者都吃這一份，永不各存一份：
#   ① 本檔 M020 的 INSERT 由 _mt_insert_statements() 從此常數生成（見下方 M020）。
#   ② database.list_machine_types() 的「永不空單降級」回退（表缺失/空時）亦讀此常數。
# 為什麼要單源：seed 若在兩處各寫一份，日後改一處另一處腐爛，下拉會給出與 DB 不一致的機種。
# ★seq 21/22 中文同為「打磨机」、越文不同 → 靠全名鍵(含 name_vi)並存，兩列都是不同機器、都要在。
MACHINE_TYPE_SEED = [
    # Stitching（20 列）
    ('Stitching', 1, '高单机', 'Máy 1 kim'),
    ('Stitching', 2, '高双机', 'Máy 2 kim'),
    ('Stitching', 3, '中型电脑针车', 'Máy vi tính trung'),
    ('Stitching', 4, '小型电脑针车', 'Máy vi tính nhỏ'),
    ('Stitching', 5, '折边机', 'Máy gấp biên'),
    ('Stitching', 6, '滚边机', 'Máy cuộn biên'),
    ('Stitching', 7, '翼锁边机', 'Máy vắt sổ'),
    ('Stitching', 8, '拼缝机', 'Máy ZZ'),
    ('Stitching', 9, '开边机', 'Máy khai biên'),
    ('Stitching', 10, '锤平机', 'Máy là phẳng'),
    ('Stitching', 11, '四针六线机', 'Máy 4 kim 6 chỉ'),
    ('Stitching', 12, '喷胶冷机', 'Máy phun keo lạnh'),
    ('Stitching', 13, '喷胶机', 'Máy phun keo'),
    ('Stitching', 14, '過胶机', 'Máy lăn keo'),
    ('Stitching', 15, '冲孔机', 'Máy đục lỗ'),
    ('Stitching', 16, '打扣机', 'Máy dập khuy'),
    ('Stitching', 17, '后跟定型机', 'Máy định hình gót'),
    ('Stitching', 18, '自动折织带机', 'Máy cắt nhiệt tự động'),
    ('Stitching', 19, '烘箱', 'Hòm sấy'),
    ('Stitching', 20, '手工', 'Thủ công'),
    # Assembly（29 列）
    ('Assembly', 1, '高单机', 'Máy 1 kim'),
    ('Assembly', 2, '缩鞋头机', 'Máy may rút mũi'),
    ('Assembly', 3, '车大底机', 'Máy may chỉ đế'),
    ('Assembly', 4, '定型中底', 'Máy định hình đế giữa'),
    ('Assembly', 5, '后跟热定型', 'Máy định hình gót nóng'),
    ('Assembly', 6, '后跟冷定型', 'Máy định hình gót lạnh'),
    ('Assembly', 7, '喷胶机', 'Máy phun keo'),
    ('Assembly', 8, '防水压胶机', 'Máy ép keo'),
    ('Assembly', 9, '无模压合机', 'Máy ép hơi'),
    ('Assembly', 10, '鞋头热压机', 'Máy ép nóng mũi'),
    ('Assembly', 11, '鞋头软化机/鞋头定型机', 'Ép nóng mũi giày/Định hình mũi giày'),
    ('Assembly', 12, '锤平机', 'Máy là phẳng'),
    ('Assembly', 13, '后跟软化机', 'Máy hấp gót'),
    ('Assembly', 14, '后跟帮脚软化机', 'Máy hấp gót chân gò'),
    ('Assembly', 15, '鞋面蒸湿机', 'Máy hấp giày'),
    ('Assembly', 16, '拉帮机', 'Máy may đế giữa'),
    ('Assembly', 17, '前帮机', 'Máy gò mũi'),
    ('Assembly', 18, '后帮机', 'Máy gò gót'),
    ('Assembly', 19, '画线机', 'Máy vẽ chì'),
    ('Assembly', 20, 'ARO磨机', 'Máy mài thô'),
    ('Assembly', 21, '打磨机', 'Máy mài thô'),
    ('Assembly', 22, '打磨机', 'Máy mài thô (mài keo mũi)'),
    ('Assembly', 23, '墙式压机', 'Máy ép toàn phần'),
    ('Assembly', 24, '热风除皱机', 'Máy hơ nếp nhăn'),
    ('Assembly', 25, '过胶机', 'Máy lăn keo'),
    ('Assembly', 26, '旋转烘箱', 'Hòm sấy xoay'),
    ('Assembly', 27, '烘箱', 'Hòm sấy'),
    ('Assembly', 28, '冷冻机', 'Hòm lạnh'),
    ('Assembly', 29, '手工', 'Thủ công'),
    # Stockfitting（14 列）
    ('Stockfitting', 1, '打粗机', 'Máy mài thô'),
    ('Stockfitting', 2, 'Auto Buffing', 'Auto Buffing'),
    ('Stockfitting', 3, 'ARO 磨', 'Máy mài thô'),
    ('Stockfitting', 4, '水洗机', 'Máy rửa đế'),
    ('Stockfitting', 5, '水洗机(洗CMEVA)', 'Máy rửa CMEVA'),
    ('Stockfitting', 6, 'UV照射机', 'Máy chiếu xạ UV'),
    ('Stockfitting', 7, '過胶机', 'Máy lăn keo'),
    ('Stockfitting', 8, '无模压机', 'Máy ép hơi'),
    ('Stockfitting', 9, '水压机', 'Máy ép thủy lực'),
    ('Stockfitting', 10, '墙式压机', 'Máy ép toàn phần'),
    ('Stockfitting', 11, '拳头压机', 'Máy ép dập đế'),
    ('Stockfitting', 12, '烘箱', 'Hòm sấy'),
    ('Stockfitting', 13, '冷冻机', 'Hòm lạnh'),
    ('Stockfitting', 14, '手工', 'Thủ công'),
]

def _mt_insert_statements(seed=MACHINE_TYPE_SEED):
    """由 MACHINE_TYPE_SEED 生成 M020 的 INSERT 陳述（依 segment 分組，維持原結構）。
    INSERT OR IGNORE：既有庫重跑為 no-op。名稱以 SQL 字面量嵌入並跳脫單引號(防禦性)。"""
    from collections import OrderedDict
    groups = OrderedDict()
    for seg, seq, zh, vi in seed:
        groups.setdefault(seg, []).append((seq, zh, vi))
    stmts = []
    for seg, rows in groups.items():
        vals = ','.join(
            "('%s',%d,'%s','%s')" % (
                seg.replace("'", "''"), seq,
                zh.replace("'", "''"), vi.replace("'", "''"))
            for seq, zh, vi in rows)
        stmts.append(
            'INSERT OR IGNORE INTO machine_type (segment, seq, name_zh, name_vi) VALUES ' + vals)
    return stmts


# ══════════════════════════════════════════════════════════════════════════════
# ★★M042 的資料遷移:一道工序【兩列】→【一列】
#
#   ★挑本尊:★120 版優先(Jim:「兩版源頭欄若原本就不一致 → 以 120 版為準」),
#     ★沒有 120 版就取現有 eolr 最大的那一列。
#   ★兩版源頭欄不一致的每一格 → ★逐格寫進 `model_ie_eolr_merge_log`
#     （★不得靜默取一邊 —— 靜默取一邊等於把 Jim 填過的東西弄不見而沒有人知道）。
#   ★實際人數:兩版各自搬進 `model_ie_row_actual`。
#   ★本尊的 `eolr` 改成 **0** ＝「這一列不屬於任何一版,它是源頭」。
# ══════════════════════════════════════════════════════════════════════════════
CANON_EOLR = 0
_M042_KEYS = ('id', 'model_id', 'eolr', 'segment', 'zone', 'seq', 'stage_id',
              'updated_by', 'updated_at', 'row_version')
_M042_ACTUAL = ('actual_operators',)
# ★兩種舊命名都在 schema 裡（`_act` 與 `_actual`）——★兩種都要搬,漏一種就漏一半人數。
_M042_POST_ACT = ('post_marking_actual', 'post_skiving_actual', 'post_attach_actual',
                  'post_edge_actual', 'post_heat_actual', 'post_polish_actual',
                  'post_marking_act', 'post_skiving_act', 'post_attach_act',
                  'post_edge_act', 'post_heat_act', 'post_polish_act')


# ── M058(C-1381/C-1382,中樞 2026-10-10):依「實際有值的組」回填 model_post_op ──────────────────────────────
# post 清單從此【只讀 model_post_op】(沒有寫死預設,BT-28~BT-32)。沒設 post_op、卻在舊寬欄 `post_*_std/_act` 填過值的 Model,
# 若不先回填,切換後那些值會從畫面消失但留在庫裡(靜默資料遺失)。本遷移是 `tools\\backfill_post_ops.py` 的同一份邏輯,
# 讓【每一顆庫】(含 129 升級時)過同一道:有值才建組、沒值不建;值搬進長表;舊寬欄一格不動(只加不改);冪等。
_M058_LABEL = {'post_marking': '印线/画线', 'post_skiving': '削皮', 'post_attach': '贴补强',
               'post_edge': '涂边', 'post_heat': '热压', 'post_polish': '打磨'}
_M058_LABEL_D = {'post_marking': '烘鞋垫', 'post_skiving': '轉印鞋垫'}
_M058_ORDER = ['post_marking', 'post_skiving', 'post_attach', 'post_edge', 'post_heat', 'post_polish']
# 舊寬欄對照(= database.legacy_post_keys 的鏡像:A=6 組、B=前 5 組、D=前 2 組)
_M058_ZONES = {('cutting', '裁斷機'): (_M058_ORDER, _M058_LABEL),
               ('cutting', 'EMMA'): (_M058_ORDER[:5], _M058_LABEL),
               ('cutting', 'YINGHUI'): (['post_marking', 'post_skiving'], _M058_LABEL_D)}


def _m058_backfill_post_ops(conn, verbose=False):
    _rf = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        _m058_run(conn, verbose)
    finally:
        conn.row_factory = _rf


def _m058_run(conn, verbose):
    tabs = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {'model_post_op', 'model_ie_post_value', 'model_ie_process'} <= tabs:
        raise sqlite3.OperationalError('no such table: model_post_op / model_ie_post_value / model_ie_process')
    cols = {r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')}
    made_ops = made_vals = 0
    for (seg, zone), (keys, labels) in _M058_ZONES.items():
        use = [k for k in keys if (k + '_std') in cols or (k + '_act') in cols]
        if not use:
            continue
        rows = conn.execute('SELECT * FROM model_ie_process WHERE segment=? AND zone=?', (seg, zone)).fetchall()
        by_model = {}
        for r in rows:
            by_model.setdefault(r['model_id'], []).append(r)
        for mid, rs in by_model.items():
            val = lambda r, c: (r[c] if c in r.keys() else None)
            has = [k for k in use if any((val(r, k + '_std') is not None or val(r, k + '_act') is not None) for r in rs)]
            ids = {}
            for k in has:
                ex = conn.execute('SELECT id FROM model_post_op WHERE model_id=? AND segment=? AND zone=? AND name_zh=?',
                                  (mid, seg, zone, labels[k])).fetchone()
                if ex:
                    ids[k] = ex[0]
                    continue
                seq = conn.execute('SELECT COALESCE(MAX(seq),0)+1 FROM model_post_op WHERE model_id=? AND segment=? AND zone=?', (mid, seg, zone)).fetchone()[0]
                cur = conn.execute("INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,name_vi,legacy_key,active,created_by) VALUES(?,?,?,?,?,NULL,?,1,'M058_backfill')",
                                   (mid, seg, zone, seq, labels[k], k))
                ids[k] = cur.lastrowid
                made_ops += 1
            for r in rs:
                for k in has:
                    sv, av = val(r, k + '_std'), val(r, k + '_act')
                    if sv is None and av is None:
                        continue
                    if conn.execute('SELECT 1 FROM model_ie_post_value WHERE row_id=? AND post_op_id=?', (r['id'], ids[k])).fetchone():
                        continue
                    conn.execute("INSERT INTO model_ie_post_value(row_id,post_op_id,std,act,updated_by) VALUES(?,?,?,?,'M058_backfill')", (r['id'], ids[k], sv, av))
                    made_vals += 1
    if verbose:
        print('[migrate]   M058 回填 post_op:建 %d 組、搬 %d 格' % (made_ops, made_vals))



def _m042_canonicalize(conn, verbose=False):
    conn.row_factory = sqlite3.Row
    cols = [r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')]
    src_cols = [c for c in cols
                if c not in _M042_KEYS and c not in _M042_ACTUAL and c not in _M042_POST_ACT]
    rows = conn.execute(
        'SELECT * FROM model_ie_process WHERE eolr <> ? ORDER BY model_id, stage_id, '
        'segment, zone, seq, eolr', (CANON_EOLR,)).fetchall()
    groups = {}
    for r in rows:
        groups.setdefault((r['model_id'], r['stage_id'], r['segment'], r['zone'], r['seq']),
                          []).append(r)
    n_group = n_drop = n_log = n_act = 0
    for key, rs in groups.items():
        canon = None
        for r in rs:
            if int(r['eolr'] or 0) == 120:
                canon = r
                break
        if canon is None:
            canon = max(rs, key=lambda r: int(r['eolr'] or 0))
        n_group += 1
        for r in rs:
            # ★兩版都要留一組實際人數(★即使是 None ——「這一版沒填」也是一個事實)
            conn.execute(
                'INSERT OR REPLACE INTO model_ie_row_actual'
                '(row_id, eolr, actual_operators, updated_by, updated_at)'
                " VALUES(?,?,?,?,datetime('now'))",
                (canon['id'], int(r['eolr'] or 0), r['actual_operators'],
                 r['updated_by'] or ''))
            n_act += 1
            for pc in _M042_POST_ACT:
                if pc in cols and r[pc] is not None:
                    conn.execute(
                        'INSERT OR REPLACE INTO model_ie_post_actual'
                        '(row_id, post_op_id, legacy_key, eolr, act, updated_by, updated_at)'
                        " VALUES(?,NULL,?,?,?,?,datetime('now'))",
                        (canon['id'], pc.replace('_actual', '').replace('_act', ''),
                         int(r['eolr'] or 0),
                         r[pc], r['updated_by'] or ''))
            if r['id'] == canon['id']:
                continue
            # ★逐格對帳:不一致的每一格都留下紀錄
            for c in src_cols:
                if r[c] != canon[c]:
                    conn.execute(
                        'INSERT INTO model_ie_eolr_merge_log'
                        '(model_id,stage_id,segment,zone,seq,col,kept,dropped,'
                        ' kept_eolr,dropped_eolr,created_at)'
                        " VALUES(?,?,?,?,?,?,?,?,?,?,datetime('now'))",
                        (key[0], key[1], key[2], key[3], key[4], c,
                         None if canon[c] is None else str(canon[c]),
                         None if r[c] is None else str(r[c]),
                         int(canon['eolr'] or 0), int(r['eolr'] or 0)))
                    n_log += 1
            # ★動態 post 值:把分身的 std 併到本尊(★本尊沒有那一格才補,不覆蓋)
            try:
                conn.execute(
                    'INSERT OR IGNORE INTO model_ie_post_value'
                    '(row_id, post_op_id, std, act, updated_by, updated_at)'
                    ' SELECT ?, post_op_id, std, act, updated_by, updated_at'
                    ' FROM model_ie_post_value WHERE row_id=?', (canon['id'], r['id']))
                conn.execute(
                    'INSERT OR REPLACE INTO model_ie_post_actual'
                    '(row_id, post_op_id, legacy_key, eolr, act, updated_by, updated_at)'
                    " SELECT ?, post_op_id, '', ?, act, updated_by, datetime('now')"
                    ' FROM model_ie_post_value WHERE row_id=? AND act IS NOT NULL',
                    (canon['id'], int(r['eolr'] or 0), r['id']))
                conn.execute('DELETE FROM model_ie_post_value WHERE row_id=?', (r['id'],))
            except sqlite3.OperationalError:
                pass                     # 舊庫還沒有動態 post 表 → 沒事可做
            conn.execute('DELETE FROM model_ie_process WHERE id=?', (r['id'],))
            n_drop += 1
        # ★本尊自己的動態 post act 也要進 per-eolr 表
        try:
            conn.execute(
                'INSERT OR REPLACE INTO model_ie_post_actual'
                '(row_id, post_op_id, legacy_key, eolr, act, updated_by, updated_at)'
                " SELECT ?, post_op_id, '', ?, act, updated_by, datetime('now')"
                ' FROM model_ie_post_value WHERE row_id=? AND act IS NOT NULL',
                (canon['id'], int(canon['eolr'] or 0), canon['id']))
        except sqlite3.OperationalError:
            pass
        conn.execute('UPDATE model_ie_process SET eolr=? WHERE id=?',
                     (CANON_EOLR, canon['id']))
    if verbose:
        print('[migrate]   M042:工序 %d 道;刪掉分身 %d 列;實際人數搬 %d 筆;'
              '★兩版不一致逐格記錄 %d 格' % (n_group, n_drop, n_act, n_log))


def _m046_dedupe_post_actual(conn, verbose=False):
    """C-895：清掉 `model_ie_post_actual` 的重複列，再把 `post_op_id` 的 NULL 正規化成 0。

    ★根因（10_SPEC 第 34 部）：`UNIQUE(row_id, post_op_id, legacy_key, eolr)` 裡
      `post_op_id` **可空**，而舊六組 post 走的正是 `post_op_id=None` 那一條；
      SQL 裡 `NULL` ≠ `NULL` ⇒ 那個 UNIQUE **永遠撞不上** ⇒ `ON CONFLICT` 永遠不觸發
      ⇒ **每存一次 INSERT 一列新的**。
    ★∴ 只刪不修 ＝ 下一次存檔又長回來。順序寫死：**先清 → 再正規化 → 再上 CHECK**
      （CHECK 由本支後面的 `rebuild` 掛上；不先正規化，rebuild 搬資料當場違反 CHECK）。
    ★留哪一列：`id` 最大那一列 ＝ **最後寫進去的那一份** ＝ 使用者最後看到的值。
      （不是留最小的：那會把畫面上的值倒退成第一次存檔那一版，而且不會報錯。）
    ★冪等：跑第二次時重複列 0、NULL 0 ⇒ 兩條 SQL 都動 0 列，安全重跑。
    """
    if _table_ddl(conn, 'model_ie_post_actual') is None:
        raise sqlite3.OperationalError('no such table: model_ie_post_actual')

    n_before = conn.execute('SELECT COUNT(*) FROM model_ie_post_actual').fetchone()[0]
    # ★鍵要用 COALESCE 折平：NULL 在 GROUP BY 裡才會被歸成同一組
    #   （GROUP BY 把 NULL 當同一組，但 UNIQUE 不會 —— 兩邊語意不同，正是本病的根）。
    n_key = conn.execute(
        'SELECT COUNT(*) FROM (SELECT 1 FROM model_ie_post_actual '
        'GROUP BY row_id, COALESCE(post_op_id,-1), legacy_key, eolr)').fetchone()[0]

    conn.execute(
        'DELETE FROM model_ie_post_actual WHERE id NOT IN ('
        '  SELECT MAX(id) FROM model_ie_post_actual '
        '  GROUP BY row_id, COALESCE(post_op_id,-1), legacy_key, eolr)')
    n_after = conn.execute('SELECT COUNT(*) FROM model_ie_post_actual').fetchone()[0]
    if n_after != n_key:
        raise RuntimeError(
            '[migrate:M046] 清完之後列數 %d ≠ 去重後鍵數 %d（★不繼續，庫沒有動 CHECK）'
            % (n_after, n_key))

    n_null = conn.execute(
        'SELECT COUNT(*) FROM model_ie_post_actual WHERE post_op_id IS NULL').fetchone()[0]
    conn.execute('UPDATE model_ie_post_actual SET post_op_id=0 WHERE post_op_id IS NULL')
    left = conn.execute(
        'SELECT COUNT(*) FROM model_ie_post_actual WHERE post_op_id IS NULL').fetchone()[0]
    if left:
        raise RuntimeError('[migrate:M046] 正規化之後仍有 %d 列是 NULL' % left)

    if verbose:
        print('[migrate]   M046：%d 列 → %d 列（★刪掉重複 %d 列）；'
              'NULL 正規化成 0 共 %d 列'
              % (n_before, n_after, n_before - n_after, n_null))


# ── Migration list (append-only) ──────────────────────────────────────────────
MIGRATIONS = [
    {
        'id': 'M001',
        'desc': 'Add is_deleted to ds04_orders (soft delete)',
        'sql': [
            "ALTER TABLE ds04_orders ADD COLUMN is_deleted INTEGER DEFAULT 0",
        ]
    },
    {
        'id': 'M002',
        'desc': 'Create alloc_edit_log table',
        'sql': [
            '''CREATE TABLE IF NOT EXISTS alloc_edit_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id     INTEGER,
                action      TEXT NOT NULL,
                old_value   TEXT DEFAULT '',
                new_value   TEXT DEFAULT '',
                user_name   TEXT DEFAULT '',
                created_at  TEXT NOT NULL
            )'''
        ]
    },
    {
        'id': 'M003',
        'desc': 'Create bianche_edit_log table',
        'sql': [
            '''CREATE TABLE IF NOT EXISTS bianche_edit_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                target_type TEXT NOT NULL,
                target_key  TEXT NOT NULL,
                old_value   TEXT DEFAULT '',
                new_value   TEXT DEFAULT '',
                user_name   TEXT DEFAULT '',
                created_at  TEXT NOT NULL
            )'''
        ]
    },
    {
        'id': 'M004',
        'desc': 'Add ie_assignments, ie_review tables + is_approved on ie_stage',
        'sql': [
            '''CREATE TABLE IF NOT EXISTS ie_assignments (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id  INTEGER NOT NULL,
                user_id    INTEGER NOT NULL,
                assigned_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(header_id, user_id)
            )''',
            '''CREATE TABLE IF NOT EXISTS ie_review (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id    INTEGER NOT NULL,
                stage_id     INTEGER,
                submitted_by TEXT NOT NULL,
                submitted_at TEXT NOT NULL DEFAULT (datetime('now')),
                status       TEXT NOT NULL DEFAULT 'pending',
                reviewer     TEXT,
                reviewed_at  TEXT,
                reject_reason TEXT
            )''',
            "ALTER TABLE ie_stage ADD COLUMN is_approved INTEGER DEFAULT 0",
        ]
    },
    {
        'id': 'M005',
        'desc': 'Add post_polish_std/ops to ie_process (裁斷機 6th post-process 磨皮)',
        'sql': [
            "ALTER TABLE ie_process ADD COLUMN post_polish_std REAL",
            "ALTER TABLE ie_process ADD COLUMN post_polish_ops REAL",
        ]
    },
    {
        'id': 'M006',
        'desc': 'Add equipment_type to ie_process (stitching/assembly/STF 設備種類下拉)',
        'sql': [
            "ALTER TABLE ie_process ADD COLUMN equipment_type TEXT",
        ]
    },
    {
        'id': 'M007',
        'desc': '版本控制 Step 1: ie_process.stage_id + ie_stage.is_approved (真正資料分版；'
                '資料回填 v1 由 versioning_step1.py 或 init_db self-heal 執行)',
        'sql': [
            "ALTER TABLE ie_process ADD COLUMN stage_id INTEGER",
            "ALTER TABLE ie_stage ADD COLUMN is_approved INTEGER DEFAULT 0",
        ]
    },
    {
        'id': 'M008',
        'desc': '版本控制 Step 2: lock_history 鎖定版變更歷史表',
        'sql': [
            '''CREATE TABLE IF NOT EXISTS lock_history (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id    INTEGER NOT NULL,
                stage_id     INTEGER NOT NULL,
                stage_name   TEXT,
                effective_at TEXT NOT NULL,
                set_by       TEXT,
                note         TEXT
            )''',
        ]
    },
    {
        'id': 'M009',
        'desc': '設備種類可管理選項清單 equipment_types + 先塞兩筆(單針/雙針針車機)',
        'sql': [
            '''CREATE TABLE IF NOT EXISTS equipment_types (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT    NOT NULL UNIQUE,
                sort_order INTEGER NOT NULL DEFAULT 0,
                active     INTEGER NOT NULL DEFAULT 1,
                created_at TEXT    NOT NULL DEFAULT (datetime('now'))
            )''',
            "INSERT OR IGNORE INTO equipment_types (name, sort_order, active) VALUES ('單針針車機', 10, 1)",
            "INSERT OR IGNORE INTO equipment_types (name, sort_order, active) VALUES ('雙針針車機', 20, 1)",
        ]
    },
    {
        'id': 'M010',
        'desc': '送審審核 workflow：ie_review 補 stage_name/reviewed_by 欄 + 狀態索引（M004 已建基本表）',
        'sql': [
            '''CREATE TABLE IF NOT EXISTS ie_review (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id     INTEGER NOT NULL,
                stage_id      INTEGER,
                stage_name    TEXT,
                status        TEXT NOT NULL DEFAULT 'pending',
                submitted_by  TEXT,
                submitted_at  TEXT,
                reviewed_by   TEXT,
                reviewed_at   TEXT,
                reject_reason TEXT
            )''',
            "ALTER TABLE ie_review ADD COLUMN stage_name TEXT",
            "ALTER TABLE ie_review ADD COLUMN reviewed_by TEXT",
            "CREATE INDEX IF NOT EXISTS idx_ie_review_status ON ie_review(status)",
            "CREATE INDEX IF NOT EXISTS idx_ie_review_header ON ie_review(header_id)",
        ]
    },
    {
        'id': 'M011',
        'desc': 'IE-VER B2: ob_header.lean —— 基準庫(C槽血脈)沒有這欄，但現行程式的廠務編制'
                '會 SELECT DISTINCT lean FROM ob_header → 不補會直接炸「no such column: lean」。'
                '（此欄原先是被 _migrate_lean.py 這類臨時腳本繞過管理器加的，故 M001-M010 沒有它，'
                '這正是兩條血脈 schema 分歧的成因；補進管理器讓它成為正式遷移。）',
        'sql': [
            "ALTER TABLE ob_header ADD COLUMN lean TEXT",
        ]
    },
    {
        'id': 'M012',
        'desc': 'IE-VER B3：實際人數/合併人數改為「版本×ART×EOLR 分格」存儲。'
                '中樞裁決 2026-07-15：識別單位＝版本×ART（鞋型名僅顯示分組），遷移不合併任何 header；'
                '同一 ART 的 60/120 共用標時/工序 → 標時/工序留在 ie_process（一份），'
                '只有「實際人數/合併人數」拆成 EOLR 兩格存到子表。'
                '★為什麼不是在 ie_process 上加 actual_60/actual_120 兩欄：'
                '那會把「格」寫死成兩欄，將來多一個 EOLR 就要改 schema；子表 (process_id, eolr) '
                '是一格一列，加 EOLR 不動 schema。'
                '★ie_process.actual_operators 保留不動：B3 只加不改（DROP COLUMN 本來就禁），'
                '舊欄留著才能拿來對帳（零丟值斷言＝子表 vs 舊欄逐格比對），也才回得去。',
        'sql': [
            # 實際人數：一格一列。(process_id, eolr) 唯一 → 同一工序同一 EOLR 不可能有兩個值。
            '''CREATE TABLE IF NOT EXISTS ie_process_actual (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                process_id       INTEGER NOT NULL REFERENCES ie_process(id) ON DELETE CASCADE,
                eolr             INTEGER NOT NULL,
                actual_operators REAL,
                updated_at       TEXT,
                UNIQUE(process_id, eolr)
            )''',
            "CREATE INDEX IF NOT EXISTS idx_ie_process_actual_pid  ON ie_process_actual(process_id)",
            "CREATE INDEX IF NOT EXISTS idx_ie_process_actual_eolr ON ie_process_actual(eolr)",
            # 合併人數：群組定義（哪幾列合併）仍在 ie_process_group（＝跟工序走，共用一份），
            # 只有 headcount 分 EOLR 格。基準庫 group 是 0 列、ME129 活庫有 149 列 → 雙源合併時才有值。
            '''CREATE TABLE IF NOT EXISTS ie_group_headcount (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id   INTEGER NOT NULL REFERENCES ie_process_group(id) ON DELETE CASCADE,
                eolr       INTEGER NOT NULL,
                headcount  REAL,
                updated_at TEXT,
                UNIQUE(group_id, eolr)
            )''',
            "CREATE INDEX IF NOT EXISTS idx_ie_group_headcount_gid ON ie_group_headcount(group_id)",
            # 現場確認清單（裁決①）：eolr 欄與標題矛盾、靠裁決落格的 header 要留痕，
            # 不是「落完格就當真」。status=pending 直到現場確認。
            '''CREATE TABLE IF NOT EXISTS ie_eolr_confirm (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id     INTEGER NOT NULL,
                assigned_eolr INTEGER NOT NULL,
                eolr_column   INTEGER,
                eolr_title    INTEGER,
                ruling        TEXT,
                status        TEXT NOT NULL DEFAULT 'pending',
                note          TEXT,
                created_at    TEXT,
                UNIQUE(header_id)
            )''',
            # 裁決②「格子必有、空格留空不繼承」的結構保證：
            # 用 view 生格子，而不是在子表塞 NULL 佔位列。塞佔位列的話，
            # 「漏塞一列」＝格子不見了；view 是算出來的，漏不掉，也不必在每次新增工序時補塞。
            # 60/120 寫死＝裁決②的兩格；若日後新增 EOLR，改這支 view 即可（子表不動）。
            '''CREATE VIEW IF NOT EXISTS v_ie_process_cell AS
                SELECT p.id        AS process_id,
                       p.header_id AS header_id,
                       p.art       AS art,
                       e.eolr      AS eolr,
                       a.actual_operators AS actual_operators
                FROM ie_process p
                CROSS JOIN (SELECT 60 AS eolr UNION ALL SELECT 120 AS eolr) e
                LEFT JOIN ie_process_actual a
                       ON a.process_id = p.id AND a.eolr = e.eolr''',
        ]
    },
    {
        'id': 'M013',
        'desc': 'ie_process / bianche_lean_hc 納入單一真相來源（原只存在於匯入腳本與執行期建表）',
        # ★為什麼要有這支（坑3：兩條血脈的最後兩塊）：
        #   ie_process ＝ 標時／實際人數的核心表，但它的 DDL 從來不在 schema.sql、也不在
        #   MIGRATIONS——只寫在 ie_import_cutting.py:create_table（一支匯入腳本）裡。
        #   後果：expected_schema()＝schema.sql＋MIGRATIONS **不含 ie_process** →
        #   開機守門從來沒守過核心表；全新 DB 不跑那支匯入就永遠沒這張表，而守門說一切正常。
        #   bianche_lean_hc 同病：只由 database._ensure_bianche_ext 在執行期 CREATE IF NOT EXISTS，
        #   守門不知道它存在 → 指到缺表的庫會被靜默補一張空表 → 編制表回 0（坑2-3）。
        #   收進來之後：建庫、守門期望、執行期要求 三者共用同一份定義。
        #
        # 欄位以現場正式庫的實際 DDL 為準（本表歷年由 ALTER 長出來，非臆造）。
        # IF NOT EXISTS：既有庫已有此表 → no-op，不動任何現場資料。
        'sql': [
            '''CREATE TABLE IF NOT EXISTS ie_process (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id        INTEGER NOT NULL,
                art              TEXT    NOT NULL,
                segment          TEXT    NOT NULL,
                zone             TEXT    NOT NULL,
                stage            INTEGER NOT NULL DEFAULT 1,
                seq              INTEGER,
                process_name     TEXT,
                process_name_vi  TEXT,
                process_name_zh  TEXT,
                part_name        TEXT,
                flag             TEXT,
                normal_time      REAL,
                allowance_pct    REAL,
                standard_time    REAL,
                actual_operators REAL,
                machine          TEXT,
                cut_per_hour     REAL,
                qty_per_pair     REAL,
                layers_per_cut   REAL,
                tct              REAL,
                value_type       TEXT,
                is_locked        INTEGER DEFAULT 0,
                source_sheet     TEXT,
                source_row       INTEGER,
                formula          TEXT,
                mat_cat          TEXT,
                post_marking_std REAL,
                post_marking_ops REAL,
                post_skiving_std REAL,
                post_skiving_ops REAL,
                post_attach_std  REAL,
                post_attach_ops  REAL,
                post_edge_std    REAL,
                post_edge_ops    REAL,
                post_heat_std    REAL,
                post_heat_ops    REAL,
                post_polish_std  REAL,
                post_polish_ops  REAL,
                theory_operators REAL,
                group_info       TEXT,
                equipment_type   TEXT,
                stage_id         INTEGER
            )''',
            'CREATE INDEX IF NOT EXISTS idx_iep_hdr ON ie_process(header_id)',
            'CREATE INDEX IF NOT EXISTS idx_iep_seg ON ie_process(segment, zone)',
            # ★上面的 CREATE TABLE IF NOT EXISTS 只救得了「全新 DB」——對**既有** ie_process
            #   是 no-op，一根欄位都不會補。這件事很致命，因為 ie_process 一旦進了
            #   expected_schema，守門就會逐欄檢查它：既有庫只要少一欄就當場拒絕開機，
            #   而 migrate.py 又補不出來 → 現場升級後直接變磚，且沒有前進的路。
            #   （實測 2026-07-16：樣本庫的 ie_process 少 group_info/theory_operators，
            #     只有 CREATE IF NOT EXISTS 時 serve.py exit 3，migrate.py 跑完照樣 exit 3。）
            #   所以這裡把「後來長出來的欄」逐欄補上。ie_process 歷年是靠 ALTER 長大的，
            #   欄位順序不重要、缺哪欄才重要。
            #   重複欄位會丟 duplicate column → apply_all 已統一吞掉，故可安全重跑。
            'ALTER TABLE ie_process ADD COLUMN process_name_vi TEXT',
            'ALTER TABLE ie_process ADD COLUMN process_name_zh TEXT',
            'ALTER TABLE ie_process ADD COLUMN normal_time REAL',
            'ALTER TABLE ie_process ADD COLUMN allowance_pct REAL',
            'ALTER TABLE ie_process ADD COLUMN standard_time REAL',
            'ALTER TABLE ie_process ADD COLUMN actual_operators REAL',
            'ALTER TABLE ie_process ADD COLUMN machine TEXT',
            'ALTER TABLE ie_process ADD COLUMN cut_per_hour REAL',
            'ALTER TABLE ie_process ADD COLUMN qty_per_pair REAL',
            'ALTER TABLE ie_process ADD COLUMN layers_per_cut REAL',
            'ALTER TABLE ie_process ADD COLUMN is_locked INTEGER DEFAULT 0',
            'ALTER TABLE ie_process ADD COLUMN mat_cat TEXT',
            'ALTER TABLE ie_process ADD COLUMN post_marking_std REAL',
            'ALTER TABLE ie_process ADD COLUMN post_marking_ops REAL',
            'ALTER TABLE ie_process ADD COLUMN post_skiving_std REAL',
            'ALTER TABLE ie_process ADD COLUMN post_skiving_ops REAL',
            'ALTER TABLE ie_process ADD COLUMN post_attach_std REAL',
            'ALTER TABLE ie_process ADD COLUMN post_attach_ops REAL',
            'ALTER TABLE ie_process ADD COLUMN post_edge_std REAL',
            'ALTER TABLE ie_process ADD COLUMN post_edge_ops REAL',
            'ALTER TABLE ie_process ADD COLUMN post_heat_std REAL',
            'ALTER TABLE ie_process ADD COLUMN post_heat_ops REAL',
            'ALTER TABLE ie_process ADD COLUMN post_polish_std REAL',
            'ALTER TABLE ie_process ADD COLUMN post_polish_ops REAL',
            'ALTER TABLE ie_process ADD COLUMN theory_operators REAL',
            'ALTER TABLE ie_process ADD COLUMN group_info TEXT',
            'ALTER TABLE ie_process ADD COLUMN equipment_type TEXT',
            'ALTER TABLE ie_process ADD COLUMN stage_id INTEGER',
            '''CREATE TABLE IF NOT EXISTS bianche_lean_hc (
                lean       TEXT NOT NULL,
                month      TEXT NOT NULL,
                headcount  REAL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(lean, month)
            )''',
        ]
    },
    {
        'id': 'M014',
        'desc': 'schema 單一真相補洞：ie_stage/ie_edit_log/ie_process_group/'
                'bianzhi_unit_manual/bianzhi_monthly_manual/sys_users/recalc_lock '
                '收進 MIGRATIONS（原只存在於匯入腳本、init_db 命令式建表、或執行期 lazy create）',
        # ★為什麼要有這支（接續 M013：把剩下沒進單一真相的表全收乾淨）：
        #   全庫掃差集（程式碼引用到的表 vs schema.sql+MIGRATIONS 能建出的）後，
        #   下列表**建不出來**卻被程式碼實際讀寫：
        #     ie_stage / ie_edit_log / ie_process_group —— 只由 ie_import_header_full.py（匯入腳本）
        #        與測試建；全新 DB 不跑匯入就永遠沒有，版本/合併/稽核一用就炸。
        #        （expected_schema 也不含它們 → 開機守門從來沒守過這三張。）
        #     bianzhi_unit_manual / bianzhi_monthly_manual —— 只由 database._ensure_bianzhi_ext
        #        執行期 lazy create（坑2-3 同型：守門不知道 → 指到缺表的庫被靜默補空表）。
        #     sys_users / recalc_lock —— 只由 init_db 命令式建；expected_schema 不含 → 守門不守。
        #   收進來後：建庫(init_db 末段 apply_all)、既有庫升級(migrate.py)、開機守門期望 三者共用同一份定義。
        #
        # 欄位以現場正式庫實際 DDL 為準（本批由 test_isolated 副本的 sqlite_master 讀出，非臆造）。
        # IF NOT EXISTS：既有庫已有此表 → no-op，不動任何現場資料。
        # 後長出來的欄（ie_stage.is_approved / sys_users.permissions 原本靠 ALTER）逐欄補上；
        # 既有庫缺欄才補得到，重複欄位由 apply_all 統一吞掉 duplicate column，可安全重跑。
        'sql': [
            '''CREATE TABLE IF NOT EXISTS ie_stage (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id  INTEGER NOT NULL,
                stage_name TEXT    NOT NULL,
                created_at TEXT    DEFAULT CURRENT_TIMESTAMP,
                is_approved INTEGER DEFAULT 0
            )''',
            'ALTER TABLE ie_stage ADD COLUMN is_approved INTEGER DEFAULT 0',
            'CREATE INDEX IF NOT EXISTS idx_ie_stage_hdr ON ie_stage(header_id)',
            '''CREATE TABLE IF NOT EXISTS ie_edit_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                process_id INTEGER NOT NULL,
                stage_id   INTEGER,
                field      TEXT NOT NULL,
                old_value  TEXT,
                new_value  TEXT,
                user       TEXT,
                status     TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''',
            'CREATE INDEX IF NOT EXISTS idx_ie_edit_log_pid ON ie_edit_log(process_id)',
            '''CREATE TABLE IF NOT EXISTS ie_process_group (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id   INTEGER NOT NULL,
                segment     TEXT    NOT NULL,
                zone        TEXT    NOT NULL,
                stage_id    INTEGER,
                process_ids TEXT,
                headcount   REAL,
                note        TEXT
            )''',
            'CREATE INDEX IF NOT EXISTS idx_ie_pgroup_hdr ON ie_process_group(header_id)',
            '''CREATE TABLE IF NOT EXISTS bianzhi_unit_manual (
                month   TEXT NOT NULL,
                unit    TEXT NOT NULL,
                field   TEXT NOT NULL,
                value   REAL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (month, unit, field)
            )''',
            '''CREATE TABLE IF NOT EXISTS bianzhi_monthly_manual (
                month   TEXT NOT NULL,
                key     TEXT NOT NULL,
                value   REAL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (month, key)
            )''',
            '''CREATE TABLE IF NOT EXISTS sys_users (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                username     TEXT    NOT NULL UNIQUE,
                display_name TEXT    NOT NULL DEFAULT '',
                role         TEXT    NOT NULL DEFAULT 'read_only',
                password_hash TEXT   NOT NULL DEFAULT '',
                active       INTEGER NOT NULL DEFAULT 1,
                locked       INTEGER NOT NULL DEFAULT 0,
                created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
                updated_at   TEXT    NOT NULL DEFAULT (datetime('now')),
                permissions  TEXT DEFAULT NULL
            )''',
            'ALTER TABLE sys_users ADD COLUMN permissions TEXT DEFAULT NULL',
            'CREATE TABLE IF NOT EXISTS recalc_lock (id INTEGER PRIMARY KEY, ts TEXT)',
        ]
    },
    {
        'id': 'M016',
        'desc': ('IE-VER B3-4：ie_version —— 鞋型顯示名的單一真相來源（中樞裁准 D8，2026-07-16）。'
                 '★為什麼要一張新表、而不是直接改 ob_header.model_name：'
                 'model_name 是匯入來源的原文（含 EOLR/Target Output 尾巴），改掉它＝把來源證據抹掉，'
                 '之後對不回帳、也回不去。ie_version 存「清理後的顯示名」，原文原樣留在 ob_header。'
                 '★鍵是 header_id（＝版本×ART，header↔ART 嚴格 1:1）而**不是鞋型名**：'
                 '中樞裁定 2026-07-16「鞋型名只是顯示層分組，不是儲存鍵」；17 群名稱收斂鞋型本來就同名，'
                 '拿名字當鍵就會把不同 ART 的不同產品併成一列（那正是 B3 停過一次的原因）。'
                 '★M015 跳號：中樞 2026-07-16 指示 M015 保留給 IE 真快照那批（實測目前程式碼中為空號，'
                 '批次代號與 migration id 撞名所致），避免該批落地時撞號。')
        ,
        'sql': [
            '''CREATE TABLE IF NOT EXISTS ie_version (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                header_id    INTEGER NOT NULL REFERENCES ob_header(id) ON DELETE CASCADE,
                display_name TEXT    NOT NULL,
                source_name  TEXT,
                cleaned_by   TEXT,
                updated_at   TEXT,
                UNIQUE(header_id)
            )''',
            'CREATE INDEX IF NOT EXISTS idx_ie_version_hdr ON ie_version(header_id)',
            'CREATE INDEX IF NOT EXISTS idx_ie_version_name ON ie_version(display_name)',
        ]
    },
    {
        'id': 'M020',
        'desc': ('機種二階字典 machine_type —— 機器（機種）改為兩階：'
                 '第一階＝製程段(Stitching/Assembly/Stockfitting)、第二階＝機器(中文+越文)。'
                 '本表為 D-25「源頭參考表 / 源頭欄」：由 Jim 原始檔逐字匯入(segment/seq/name_zh/name_vi 全為源頭欄)，'
                 '日後增減由管理者操作並留審計軌跡；灰底衍生欄一個都沒有(純字典)。'
                 '★M 編號 M020：main 既有最大 ＝ M016，但 M017/M018/M019 已由 unit-mapping-j05／d24-order-form／'
                 'b3-finish-569 三批跨分支占用(HUB_PROTOCOL R19：M 號跨分支唯一，非分支內唯一)，故本批取下一個'
                 '全庫未占用號 M020(已跨全分支 migrate.py 掃描確認)。'
                 '★唯一鍵＝UNIQUE(segment, name_zh, name_vi)＝Jim 指定的「(製程段 + 全名)」，全名＝中文+越文。'
                 '為什麼不是 UNIQUE(segment, name_zh)：Assembly seq 21 與 22 中文同為「打磨机」、越文不同'
                 '(Máy mài thô vs Máy mài thô (mài keo mũi))——21/22 是不同機器、都必須匯入。若以 (segment,name_zh) '
                 '為鍵，seq 22 會被當重複剔除(63→62)＝違反「逐字、不合併」。全名鍵(含 name_vi)可容納全部 63 列。'
                 'seq 保留段內排序(不作唯一鍵，因排序不用來去重)。'
                 '★只加不改(D-25/零丟值)：本遷移純加法——CREATE 一張新表 machine_type，'
                 '完全不 ALTER/DROP/改動 ie_process 或任何既有表/資料。'
                 'INSERT OR IGNORE：既有庫已含此表資料時重跑為 no-op，不重複、不動現場。')
        ,
        'sql': [
            '''CREATE TABLE IF NOT EXISTS machine_type (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                segment  TEXT    NOT NULL,
                seq      INTEGER NOT NULL,
                name_zh  TEXT    NOT NULL,
                name_vi  TEXT    NOT NULL,
                UNIQUE(segment, name_zh, name_vi)
            )''',
            'CREATE INDEX IF NOT EXISTS idx_machine_type_seg ON machine_type(segment, seq)',
            # M020 seed 由唯一真相常數 MACHINE_TYPE_SEED 生成（單源；見檔頭）。
            # 逐字匯入、不合併、不改名；INSERT OR IGNORE → 既有庫重跑 no-op。
            *_mt_insert_statements(),
        ]
    },
    {
        'id': 'M022',
        'desc': ('Model 車 v2：鞋型名(顯示,可同名) → Model(唯一鍵,如 OQR44/NJL61) → Article。'
                 '對應一律 Model↔ART，儲存鍵 版本(stage_id)×ART×EOLR 不變。'
                 '★純 schema 增量、資料列零觸碰：新建 model 表 + model_transfer_log 審計表 + '
                 'ob_articles ADD COLUMN model_id(可空,邏輯FK→model.id)。既有 ob_articles.model_id 全 NULL '
                 '(＝未分配,照常顯示運作)，不匯入不遷移不去重(Jim 的人自建自搬)。'
                 'D-25：model_key/display_name 為源頭欄(人建)；model_id 為歸屬指標(人搬,留審計軌跡)；無衍生欄。'
                 '★M 編號 M022：M021 已由 car-versioning(ds04_version)占用(R19：M 號跨分支唯一)，故取下一未占用號。'
                 '移轉只 UPDATE ob_articles.model_id(歸屬指標)，ie_process 內容原地不動不複製不改寫(bit 指紋不變)。')
        ,
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                model_key    TEXT    NOT NULL UNIQUE,
                display_name TEXT    NOT NULL DEFAULT '',
                created_by   TEXT    DEFAULT '',
                created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
                updated_at   TEXT    NOT NULL DEFAULT (datetime('now'))
            )''',
            'ALTER TABLE ob_articles ADD COLUMN model_id INTEGER',
            'CREATE INDEX IF NOT EXISTS idx_ob_articles_model ON ob_articles(model_id)',
            '''CREATE TABLE IF NOT EXISTS model_transfer_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                art        TEXT    NOT NULL,
                header_id  INTEGER,
                from_model INTEGER,
                to_model   INTEGER,
                action     TEXT    NOT NULL,
                changed_by TEXT    DEFAULT '',
                changed_at TEXT    NOT NULL DEFAULT (datetime('now'))
            )''',
            'CREATE INDEX IF NOT EXISTS idx_model_transfer_art ON model_transfer_log(art)',
        ]
    },
    {
        'id': 'M023',
        'desc': ('編製表手填值改以**合併群鍵**為鍵（中樞令 2026-07-24：取數鍵＝Model）。'
                 '★為什麼要新表而不是改舊表：舊 bianche_model_manual 的鍵是 (lean, 鞋型名, month)，'
                 '而鞋型名**已不是鍵**（一個鞋名會依 Model 分成多列）→ 再用它存，多列會互相覆蓋，'
                 '而且看起來完全正常。依 R2「只加不改」新建 bianzhi_group_manual，舊表原地保留'
                 '（才有東西對帳、也回得去）；讀取時新表優先、舊值僅在該鞋名仍只有一列時沿用。'
                 'group_key 由合併鍵決定：M:<model_key>|csa:c/s/a ／ M?:<model_key>|art:<art> ／ U:<art>。'
                 '★2026-07-31 A2（中樞裁定①「合併鍵拿掉 FOB」）後群鍵格式改為 '
                 'M:<model_key>|out:<0|1> ／ U:<art>（M? 形狀消失）。本 desc 是 M023 當時的記載，'
                 '刻意不改寫（歷史就是歷史）；**現行格式以 database.model_merge_groups() 的 docstring 為準**。'
                 '舊格式落格的手填值由 get_bianzhi_detail 回頭比對沿用（唯一才沿用，多列則標 '
                 'manual_ambiguous 要求重填，不猜不平均分）。'
                 'D-25：manager_mp/headcount 為源頭欄（人填，手填色底）；group_key 為衍生鍵（由資料算出）。'
                 '★M 編號 M023：跨全部分支盤點後未占用（R19 跨分支唯一）。')
        ,
        'sql': [
            '''CREATE TABLE IF NOT EXISTS bianzhi_group_manual (
                lean       TEXT NOT NULL,
                group_key  TEXT NOT NULL,
                month      TEXT NOT NULL,
                manager_mp REAL DEFAULT 0,
                headcount  REAL DEFAULT 0,
                updated_by TEXT DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (lean, group_key, month)
            )''',
            'CREATE INDEX IF NOT EXISTS idx_bzgm_month ON bianzhi_group_manual(month)',
        ]
    },
    {
        'id': 'M021',
        'desc': ('DS-04 版本化（1b／Jim 2026-07-20 本人推翻 Decision①「不做版本化」，升級全版本化）：'
                 '匯入寫名稱＝建立一個版本（不再整表覆蓋，七月被蓋的坑從根消失）。'
                 'ds04_version（版本＝月份資料集）＋ ds04_orders.version_id 標記每列屬哪版。'
                 '★月度參數隨版本存（Jim 規格）：working_days（當月工作天）／daily_hours（每日工時）為 '
                 'ds04_version 的**源頭欄**，NULL＝未填 → 衍生鏈 fail-loud（紅點+指名缺項，絕不靜默預設，R12/D-51 精神）。'
                 '★既有單一資料集自動補標為一個版本（零損失）：僅當 ds04_orders 有未標版本的列時建「既有匯入(補標)」'
                 '並 is_current=1、把那些列的 version_id 指過去；逐列不改內容、只補 version_id（純加法，D-25 零丟值）。'
                 '★單源建表（D-25/R25：建表責任在 migrate.py，非 schema.sql）。'
                 '★M 編號 M021：車分支既有最大 M020，M021 為下一未占用號（跨分支唯一 R19，取號前已掃）。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS ds04_version (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                name         TEXT    NOT NULL UNIQUE,
                working_days REAL,
                daily_hours  REAL,
                created_at   TEXT    NOT NULL,
                created_by   TEXT    DEFAULT '',
                is_current   INTEGER DEFAULT 0
            )''',
            'CREATE INDEX IF NOT EXISTS idx_ds04_version_current ON ds04_version(is_current)',
            'ALTER TABLE ds04_orders ADD COLUMN version_id INTEGER',
            'CREATE INDEX IF NOT EXISTS idx_ds04_orders_version ON ds04_orders(version_id)',
            # 既有單一資料集 → 自動補標為一個現用版本（零損失；僅在有未標版本的既有列時觸發，冪等）
            "INSERT INTO ds04_version (name, working_days, daily_hours, created_at, created_by, is_current) "
            "SELECT '既有匯入(補標)', NULL, NULL, datetime('now'), 'migration', 1 "
            "WHERE EXISTS (SELECT 1 FROM ds04_orders WHERE version_id IS NULL) "
            "AND NOT EXISTS (SELECT 1 FROM ds04_version WHERE name='既有匯入(補標)')",
            "UPDATE ds04_orders SET version_id = "
            "(SELECT id FROM ds04_version WHERE name='既有匯入(補標)') "
            "WHERE version_id IS NULL "
            "AND EXISTS (SELECT 1 FROM ds04_version WHERE name='既有匯入(補標)')",
        ]
    },
    {
        'id': 'M024',
        'desc': ('月度參數單一設定處（中樞紅字令 2026-07-24：與版本制**脫鉤**，立刻出貨）：'
                 'month_params(month 唯一) 存**當月工作天 working_days／每日工時 daily_hours**——'
                 '需求人數＝ΣIE秒×數量÷3600 ÷(工作天×日工時) 的分母來源。'
                 '★NULL＝未填 → 全鏈 fail-loud（紅點＋指名缺項，絕不靜默預設，R12/D-51 精神）。'
                 '★脫鉤理由：Jim 被擋在勾選表無法填工作天/日工時 → 先出單一資料集版，'
                 '版本制接線後再遷為隨版本存（ds04_version 已有同名欄，屆時零損失遷移）。'
                 'D-25：working_days/daily_hours 為源頭欄（人填,手填色底）；無衍生欄。'
                 '★M 編號 M024：跨分支盤點後未占用（R19 跨分支唯一）。')
        ,
        'sql': [
            '''CREATE TABLE IF NOT EXISTS month_params (
                month        TEXT PRIMARY KEY,
                working_days REAL,
                daily_hours  REAL,
                updated_by   TEXT DEFAULT '',
                updated_at   TEXT NOT NULL DEFAULT (datetime('now'))
            )''',
        ]
    },
    {
        'id': 'M025',
        'desc': ('d24 製令四源頭欄之一「小時排量」（中樞總單 item#2；FIELD_LINEAGE §3 已分類）：'
                 'ds04_orders 增 **per_hour_output（小時排量，源頭欄，人填色底）**。'
                 '★衍生欄「完成時數＝數量÷小時排量」「累積完成時數＝逐筆累加」**不落表**——'
                 '一律於讀取端（ds04_get_orders）即算，避免衍生值靜態化後與源頭脫節（D-25 灰底鎖死、'
                 '永不手改的正解是「不存」而非「存了鎖 UI」——存了就有腐爛的可能）。'
                 '★fail-loud：per_hour_output NULL/≤0 → 完成時數回 None＋指名 pending，絕不靜默填 0/預設。'
                 '★M 編號 M025：跨分支盤點後未占用（R19 跨分支唯一）。')
        ,
        'sql': [
            'ALTER TABLE ds04_orders ADD COLUMN per_hour_output REAL',
        ]
    },
    {
        'id': 'M026',
        'desc': ('MP 掛在 Model 層（中樞裁定 2026-07-29，Jim 兩次確認）：model 表加製程明細 '
                 'C/S/A 的 MP 欄——cutting_mp / stitching_mp / assembly_mp（源頭欄，人填色底）。'
                 '★結構定案：MP 是 Model 的屬性，**不掛 ART、不掛鞋名**。取數方向 ART→model_id→Model.MP：'
                 '同 Model 所有 ART 共用同一組 MP；同鞋名異 Model ＝ 不同 MP。'
                 '★D-25：cutting_mp/stitching_mp/assembly_mp 為**源頭欄**（manager 人填、手填色底）；無衍生欄。'
                 '★只加不改（D-25／零丟值）：純加 3 欄到既有 model 表，不 ALTER/DROP 既有欄、不動任何資料列。'
                 '舊的「MP 從 ie_process 算、掛在鞋名/header」在讀取程式改綁 Model 後退場（本遷移只加欄，程式另改）。'
                 '★M 編號 M026：跨全分支盤點後未占用（R19 跨分支唯一；全 remote 最大 ＝ M025）。')
        ,
        'sql': [
            'ALTER TABLE model ADD COLUMN cutting_mp REAL',
            'ALTER TABLE model ADD COLUMN stitching_mp REAL',
            'ALTER TABLE model ADD COLUMN assembly_mp REAL',
        ]
    },
    {
        'id': 'M027',
        'desc': ('MP 掛 Model 補第四段【貼底 stock_mp】（Jim 真機驗出 2026-07-31）：'
                 'M026 只加了 C/S/A 三段，但舊的 `ob_epph` 一直是**四段**（cutting/stitching/assembly/**stock**）。'
                 '缺這一段 → 貼底 MP 無處可填，Model 層永遠補不齊，使用者只能退回舊的鞋名+EOLR 層填。'
                 '★D-25：stock_mp 與其餘三段同類——**源頭欄**（manager 人填、手填色底）；NULL＝未填（下游 fail-loud 指名），'
                 '0 合法（該段真的 0 人）。**未填≠0**。'
                 '★只加不改（R2 零丟值）：純加 1 欄到既有 model 表，不 ALTER/DROP 既有欄、不動任何資料列；'
                 '既有列該欄一律 NULL（ADD COLUMN 無 DEFAULT）。'
                 '★M 編號 M027：跨全分支機械盤點後未占用（R19 跨分支唯一；實得全 remote 最大 ＝ M026 於 aline-mp-on-model）。')
        ,
        'sql': [
            'ALTER TABLE model ADD COLUMN stock_mp REAL',
        ]
    },
    {
        'id': 'M028',
        'desc': ('★MP 儲存鍵改為 **model_id + EOLR**（Jim 手繪母本定案 2026-07-31，一格不可改）：'
                 '每個 Model 各自一組 MP，且**每組再分 EOLR 60/120**。'
                 '舊法「鞋名+EOLR」（`ob_epph`，鍵＝header）會讓同鞋名底下多個 Model 被迫共用；'
                 'M026/M027 的 `model.<seg>_mp` 則是「每 Model 一組、不分 EOLR」——**兩者都不夠**：'
                 '前者分不開 Model，後者分不開 EOLR。本表兩軸都分得開。'
                 '★D-25：cutting/stitching/assembly/stock_mp 皆為**源頭欄**（manager 人填、手填色底）；'
                 'NULL＝未填（下游 fail-loud 指名），0 合法（該段真的 0 人）。**未填≠0**。'
                 '★只加不改（R2）：純新增一張表 ＋ 一個索引；`ob_epph` 與 `model.<seg>_mp` **原地保留不動**，'
                 '舊欄留著才有東西逐格對帳、才回得去。資料搬移**不在本 migration 內**'
                 '（見 `split_legacy_mp_to_models()`：拆不開的一律列出來，**不硬分、不硬猜**）。'
                 '★M 編號 M028：跨全分支機械盤點後未占用（R19；實得全 remote 最大 ＝ M026，本批續加 M027/M028）。')
        ,
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model_mp (
                   id           INTEGER PRIMARY KEY AUTOINCREMENT,
                   model_id     INTEGER NOT NULL,
                   eolr         INTEGER NOT NULL,
                   cutting_mp   REAL,
                   stitching_mp REAL,
                   assembly_mp  REAL,
                   stock_mp     REAL,
                   updated_by   TEXT,
                   updated_at   TEXT,
                   UNIQUE(model_id, eolr)
               )''',
            'CREATE INDEX IF NOT EXISTS idx_model_mp_model ON model_mp(model_id)',
        ]
    },
    {
        'id': 'M029',
        'desc': ('★IE 秒層：**MP 改成衍生值，手填的是每道的 IE 秒**（Jim 定案 2026-08-01）。'
                 '結構 段(segment) → 分區(zone) → 道(part)，鍵 ＝ **model_id + EOLR + 段 + 分區 + 道序**。'
                 '★**MP 不存**：`MP = Σ(該範圍的 IE 秒) ÷ (3600 ÷ EOLR)`，讀取時算。'
                 '公式出處（非自創）：`database.py` `cut = sum(standard_time) * eolr / 3600.0`；'
                 '`00_HANDOFF/27_WORKING_RULES.md` 「理論人數 = 標時 ÷ (3600 ÷ eolr)」。'
                 '★D-25：`standard_time`（IE 秒）＝**源頭欄**（人填、黃底）；'
                 '`part_name`／`mat_cat`（分類）亦為源頭欄。**MP ＝ 衍生欄，灰底鎖死、永不可手改**'
                 '（本表刻意**沒有** MP 欄位——存了就會有人去改它）。'
                 '★只加不改（R2）：純新增一張表＋索引；`ie_process`（鍵＝header_id）與 `model_mp`(M028) '
                 '**原地保留不動**，舊層留著才有東西逐格對帳、才回得去。'
                 '★M 編號 M029：跨全分支機械盤點（實得全 remote 最大 M026，本批續加 M027/M028/M029）。')
        ,
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model_ie_process (
                   id            INTEGER PRIMARY KEY AUTOINCREMENT,
                   model_id      INTEGER NOT NULL,
                   eolr          INTEGER NOT NULL,
                   segment       TEXT    NOT NULL,
                   zone          TEXT    NOT NULL,
                   seq           INTEGER NOT NULL DEFAULT 1,
                   part_name     TEXT,
                   mat_cat       TEXT,
                   standard_time REAL,
                   updated_by    TEXT,
                   updated_at    TEXT,
                   UNIQUE(model_id, eolr, segment, zone, seq)
               )''',
            'CREATE INDEX IF NOT EXISTS idx_mie_model_eolr '
            'ON model_ie_process(model_id, eolr)',
            'CREATE INDEX IF NOT EXISTS idx_mie_seg '
            'ON model_ie_process(model_id, eolr, segment)',
        ]
    },
    {
        'id': 'M030',
        'desc': ('★補齊 IE 表的真實欄位鏈（Jim 校正 2026-08-01）：'
                 '`normal_time`（正常時間，**手工源頭**）、`allowance_pct`（寬放率%，**手工源頭**，默認 10）、'
                 '`actual_operators`（**實際人數，人工判斷欄，可手動調整**）。'
                 '★欄位鏈出處（規格書原文，非自創）：`00_HANDOFF/27_WORKING_RULES.md:178`——'
                 '「正常時間(手工)|寬放率%(手工)|標時(公式=正常×1.1)|生産目標(公式=3600÷標時)|'
                 '理論人數(公式=標時÷eolrDiv)|實際人數(手工)」；'
                 '`21_CURRENT_STATUS.md:142` 佐證 `正常時間×(1+寬放/100)`；'
                 '`database.py` 佐證寬放預設 10。'
                 '★D-25 分類：`normal_time`／`allowance_pct`／`actual_operators` ＝**源頭欄**（人填）；'
                 '**標時／生産目標／理論人數 ＝ 衍生欄，一律讀取時算、不落庫**'
                 '（落庫就會有人去改它，改了就跟源頭對不上）。'
                 '★**段的實際人數 ＝ 各筆 `actual_operators` 的活加總**，也不落庫——'
                 '寫死或只取第一筆都會讓畫面看起來正常而數字是錯的。'
                 '★只加不改（R2）：純加 3 欄；`standard_time`（M029）保留，'
                 '沒填正常時間時仍可直接當標時用（舊路徑不斷）。')
        ,
        'sql': [
            'ALTER TABLE model_ie_process ADD COLUMN normal_time REAL',
            'ALTER TABLE model_ie_process ADD COLUMN allowance_pct REAL',
            'ALTER TABLE model_ie_process ADD COLUMN actual_operators REAL',
        ]
    },
    {
        'id': 'M031',
        'desc': ('★C-007 照起點補回遺失欄位（Jim 令 2026-08-01；起點真檔 ＝ 單鞋型 IE 工作簿）。'
                 '**病**：我建 `model_ie_process` 時只開了 6 欄，把地基版「每分區各自欄位」'
                 '整套抹掉換成一套統一的——尤其**裁斷是橫向多工序欄群**'
                 '（裁断｜印线/画线｜削皮｜贴补强｜涂边｜热压，每工序各有標時＋理論人數，'
                 '同列部件橫跨各填各的、**不一定都有**），被我做成單一套欄 ＝ 遺失。'
                 '**只補缺的 23 欄，已對的一個不動**（各 Model 獨立 MP／逐筆活加總／統計格不可填／'
                 '只能 Model 進編輯／更新鈕移除 全部保留）。'
                 '★欄位來源（四方互證，非臆測）：Jim 訊息逐欄列出；`27_WORKING_RULES.md:178` 原文；'
                 '地基版 `cea4a81` 的 `getZoneCols`/`postFieldsOf`/`CUTTING_ZONE_TYPE`/`_rowStd`；'
                 '真庫 `ie_process` 實得（`post_*` 只在 裁斷機/EMMA 有值，其餘 18 區一列都沒有 → '
                 '證實「不一定都有」，見 `00_HANDOFF/IE表真實地基_工序與欄位.md`）。'
                 '★D-25：`*_std`／正常時間／寬放／片數／層數／刀數／連刀／機器名稱數量／備註 ＝ **源頭欄**（人填）；'
                 '`*_ops`（各工序理論人數）與 標準時間／生産目標／理論人數 ＝ **衍生欄**——'
                 '`*_ops` 欄**建但不由人填**（沿用地基版 `ie_process` 同名欄形狀，保持兩表可逐格對帳）。'
                 '★只加不改（R2）：純加 23 欄，既有 6 欄與所有資料零觸碰。'
                 '★M 編號 M031：跨全分支機械盤點（本批續加 M027〜M031）。')
        ,
        'sql': [
            # 流程名稱（中越雙語）
            'ALTER TABLE model_ie_process ADD COLUMN process_name TEXT',
            'ALTER TABLE model_ie_process ADD COLUMN process_name_vi TEXT',
            'ALTER TABLE model_ie_process ADD COLUMN process_name_zh TEXT',
            # 裁斷專屬源頭欄（片數／層數／刀數／連刀）
            'ALTER TABLE model_ie_process ADD COLUMN qty_per_pair REAL',
            'ALTER TABLE model_ie_process ADD COLUMN layers_per_cut REAL',
            'ALTER TABLE model_ie_process ADD COLUMN cut_per_hour REAL',
            'ALTER TABLE model_ie_process ADD COLUMN interlock_cut INTEGER',
            # 機器與備註
            'ALTER TABLE model_ie_process ADD COLUMN machine TEXT',
            'ALTER TABLE model_ie_process ADD COLUMN equipment_type TEXT',
            'ALTER TABLE model_ie_process ADD COLUMN machine_qty REAL',
            'ALTER TABLE model_ie_process ADD COLUMN remark TEXT',
            # ★裁斷橫向多工序欄群：每工序各有 標時(源頭) + 理論人數(衍生)
            'ALTER TABLE model_ie_process ADD COLUMN post_marking_std REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_marking_ops REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_skiving_std REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_skiving_ops REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_attach_std REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_attach_ops REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_edge_std REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_edge_ops REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_heat_std REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_heat_ops REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_polish_std REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_polish_ops REAL',
        ]
    },
    {
        'id': 'M032',
        'desc': ('★錯一（class-1，Jim 2026-08-03）：**post 橫向工序欄群缺【實際人數】欄**。'
                 '**病**：M031 給每個 post 工序開了 `_std`（標時，源頭）＋ `_ops`（理論人數，衍生）'
                 '兩欄，唯獨漏了**實際人數**。而 F-003 的每道欄位鏈明文含「實際人數」、'
                 'F-006「實際人數 ＝ 明細表人工可調 + 系統活加總」、'
                 'F-052「ART 段 MP ＝ IE 該段的**實際人數**加總」——'
                 'post 工序是裁斷段人力的主體（F-047：裁斷機 225.6 秒裡 180 秒在 post 欄群），'
                 '它沒有實際人數欄 ＝ **段實際人數結構上就少算掉整個橫向工序群**，'
                 '編製表的 ART 段 MP 跟著錯。與 F-047 是同一個病的另一半：'
                 'F-047 補的是**理論人數**那一半，本條補**實際人數**那一半。'
                 '★D-25 分類：`post_*_act` ＝ **人工可調欄**（F-004 第三類，與 `actual_operators` '
                 '同類；黃底可填、placeholder「人工判斷」），**不是衍生欄**——'
                 '人數合併無固定規則，是人工判斷（F-006）。NULL ＝ 未填，**未填 ≠ 0**。'
                 '★六欄一次補齊（裁斷機 type A 用滿 6 組；YINGHUI type D 借用前 2 組'
                 '＝烘鞋垫／轉印鞋垫，所以同一批 6 欄就同時覆蓋這兩個分區，不另開欄）。'
                 '★兩張表都加：`model_ie_process`（編輯面，員工實際填的地方）與 '
                 '`ie_process`（舊層，保持兩表可逐格對帳——`materialize_model_ie_from_art()` '
                 '就是逐欄搬兩表的交集，少一邊那一欄就搬不過去）。'
                 '★只加不改（R2）：純加 6+6 欄，既有欄與所有資料列零觸碰；'
                 '既有列該欄一律 NULL（ADD COLUMN 無 DEFAULT）。'
                 '★M 編號 M032：跨全分支機械盤點後未占用（R19 跨分支唯一；實得最大 ＝ M031）。')
        ,
        'sql': [
            'ALTER TABLE model_ie_process ADD COLUMN post_marking_act REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_skiving_act REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_attach_act REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_edge_act REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_heat_act REAL',
            'ALTER TABLE model_ie_process ADD COLUMN post_polish_act REAL',
            'ALTER TABLE ie_process ADD COLUMN post_marking_act REAL',
            'ALTER TABLE ie_process ADD COLUMN post_skiving_act REAL',
            'ALTER TABLE ie_process ADD COLUMN post_attach_act REAL',
            'ALTER TABLE ie_process ADD COLUMN post_edge_act REAL',
            'ALTER TABLE ie_process ADD COLUMN post_heat_act REAL',
            'ALTER TABLE ie_process ADD COLUMN post_polish_act REAL',
        ]
    },
    {
        'id': 'M033',
        'desc': ('R12-D1：IE 核心關聯補外鍵（孤兒列先前寫得進去）＋ ie_stage 唯一鍵。'
                 '★病（實得，非推論）：`PRAGMA foreign_keys=ON` 在 App 連線上是開的，'
                 '但 52 張表只有 9 張**有 FK 定義**——沒有定義的，開不開都不擋。'
                 '實測 `model_ie_process.model_id=999999`（Model 不存在）與 '
                 '`ie_stage.header_id=999999` **都寫得進去** ＝ 孤兒 IE 列、孤兒鎖定版可產生。'
                 '★129 真形狀庫已經有 **180 筆孤兒列**（ie_process 58／allocation_item 116／'
                 'ie_stage 2／ie_assignments 2／ie_edit_log 2），**全部源自 header 42、85**；'
                 '根因 ＝ `database.delete_ob_record()` 只刪 ob_articles/ob_epph/ob_rows/ob_header，'
                 '**沒刪 IE 側**（同檔的 `_purge_header()` 是完整的，那條路徑沒用它）。'
                 '★既有孤兒**原地保留不刪**（R2 只加不改：刪掉＝抹掉證據、對不回帳、也回不去）。'
                 'SQLite 對既有列不回溯檢查外鍵 → **舊孤兒留著當證據，新孤兒寫不進來**。'
                 '★`ob_articles`／`ob_epph`／`ob_rows` 也列入：schema.sql 明明寫了 FK，'
                 '但 129 實得 DDL 是 `CREATE TABLE "ob_articles"`（引號＝曾被 RENAME 重建）'
                 '**FK 已經掉了** —— 全新庫有、129 沒有，是 R21「換環境視同未測」的形狀。'
                 '★按類別掃不按點名掃（R25）：交接單只點名 2 條，本批把 IE 核心**全部**'
                 '子→父關聯一次盤完（逐條在真形狀庫查過孤兒數才決定 ON DELETE 動作）。'
                 '★唯一鍵只加 `ie_stage(header_id, stage_name)`（真形狀庫重複組 ＝ 0，'
                 '且 `create_stage()` 本來就在程式裡做同名自動加序號 ＝ 把既有的應然變成結構保證）。'
                 '**其餘 5 張不加，理由逐條寫在 `00_HANDOFF/R12_D1_CONSTRAINTS.md`**，'
                 '不是漏做：ob_header 加了會違反 D-14（同名鞋型永不去重）且真庫 27 組重複；'
                 'ie_process 真庫 1957 組重複；ds04_orders 98 組；'
                 'ie_review／lock_history 是歷史表，重複列本來就是它們的正常樣貌。'
                 '★M 編號 M033：跨全 remote 分支機械盤點 `git show <branch>:flask_backend/migrate.py` '
                 '實得最大 ＝ M032（M015 為空號），取下一未占用號（R19）。')
        ,
        # sql：把 129 現場已存在、卻沒進單一真相來源的唯一索引收進來（R4）。
        # 實得：129 的 ie_process 有 `idx_iep_unique`，而 schema.sql／MIGRATIONS 都沒有它
        # → 全新庫沒有這條索引，兩條血脈分歧。收進來，之後只有一個真相來源。
        'sql': [
            'CREATE UNIQUE INDEX IF NOT EXISTS idx_iep_unique '
            'ON ie_process(header_id, segment, source_sheet, source_row)',
        ],
        'down': [
            'DROP INDEX IF EXISTS idx_iep_unique',
        ],
        # rebuild：(表, [表級約束])。順序 ＝ 依賴順序，**父先於子**。
        'rebuild': [
            ('ob_articles', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE']),
            ('ob_epph', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE']),
            ('ob_rows', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE']),
            ('ie_stage', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE',
                'UNIQUE(header_id, stage_name)']),
            ('ie_process', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE',
                'FOREIGN KEY(stage_id)  REFERENCES ie_stage(id)  ON DELETE CASCADE']),
            ('ie_process_group', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE',
                'FOREIGN KEY(stage_id)  REFERENCES ie_stage(id)  ON DELETE CASCADE']),
            ('ie_edit_log', [
                'FOREIGN KEY(process_id) REFERENCES ie_process(id) ON DELETE CASCADE',
                'FOREIGN KEY(stage_id)   REFERENCES ie_stage(id)   ON DELETE CASCADE']),
            ('ie_review', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE',
                'FOREIGN KEY(stage_id)  REFERENCES ie_stage(id)  ON DELETE SET NULL']),
            ('lock_history', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE',
                'FOREIGN KEY(stage_id)  REFERENCES ie_stage(id)  ON DELETE CASCADE']),
            ('ie_assignments', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE',
                'FOREIGN KEY(user_id)   REFERENCES sys_users(id) ON DELETE CASCADE']),
            ('allocation_item', [
                'FOREIGN KEY(header_id) REFERENCES ob_header(id) ON DELETE CASCADE']),
            ('model_ie_process', [
                'FOREIGN KEY(model_id) REFERENCES model(id) ON DELETE CASCADE']),
        ],
    },
    {
        'id': 'M034',
        'desc': ('F-077 鞋名拆解：`ie_version` 補 `needs_review` 旗標。'
                 '★中樞 2026-08-05 裁定：拆不乾淨的那幾筆**保留原文為 display_name、'
                 '標記 needs_review=1**，畫面上以淡色徽章「待確認」呈現，'
                 '讓 manager 建 Model 時自己處置——**不得自動猜測、不得靜默截斷**。'
                 '★「這是資料品質問題不是程式問題；系統的責任是【標示出來】不是【猜對】。」'
                 '★129 現場實得只有 2 筆需要標（header 47 拆完剩 3 字元／'
                 'header 140 無 Target Output 且長度已達欄寬上限 50 疑似來源即截斷）。'
                 '★只加不改（R2）：純 ADD COLUMN，既有列一律預設 0；'
                 '`ob_header.model_name` 原文**一個字都不動**（可逆＝清空 ie_version 即退回）。'
                 '★M 編號 M034：跨全 remote 分支＋工作區機械盤點實得最大 ＝ M033（R19）。')
        ,
        'sql': [
            'ALTER TABLE ie_version ADD COLUMN needs_review INTEGER NOT NULL DEFAULT 0',
            'ALTER TABLE ie_version ADD COLUMN review_reason TEXT',
            'CREATE INDEX IF NOT EXISTS idx_ie_version_review '
            'ON ie_version(needs_review)',
        ],
        'down': [
            'DROP INDEX IF EXISTS idx_ie_version_review',
        ],
    },
    {
        'id': 'M035',
        'desc': ('D-4 post 工序欄群動態化（中樞 2026-08-05 裁定四題，'
                 '規格 ＝ `00_HANDOFF/SPEC_S1_POST_DYNAMIC.md` §四之二 定版）。'
                 '★問題（class-1，非理論風險）：post 欄群**寫死六組**'
                 '（`POST_ALL` 六個 key ＋ `ie_process`/`model_ie_process` 各六個固定 `_std` 欄），'
                 '而真庫**已有 6 個 header 把六組用滿**，中樞掃到的 MODEL-D 需要 7 組 '
                 '（印线画线｜磨皮｜强式片皮｜削皮｜擦膠｜贴补强｜涂边洪毛邊）→ **結構上無處可放**。'
                 '★方案【甲】長表：清單表 `model_post_op` ＋ 值表 `model_ie_post_value`，'
                 '加第 7、第 8 組只是多一列，**不動 schema**。'
                 '★★第 4 題裁定：清單的鍵 ＝ **(model_id, segment, zone)**，不是 model_id —— '
                 'type 掛在**分區**不在 Model，同一個 Model 可能同時有 YINGHUI 與其他分區，'
                 '掛 Model 層時「這個 Model 的 post 清單該叫什麼名字」**不唯一**，'
                 '遷移會把「烘鞋垫」搬成「印线/画线」。'
                 '★第 2 題裁定：`ie_process`（舊層）**不改**，留作對帳基準（實得它只有 `_std` 沒有 `_act`）。'
                 '★第 3 題裁定：`post_fields_of` 的 A/B/D 分支角色改為「**預設種子**」，**不是上限**。'
                 '★只加不改（R2／F-103①）：**既有六欄一律保留不刪**，過渡期雙寫；'
                 '  舊欄要不要停用，等中樞說停才停 —— 舊欄留著才有東西對帳、才回得去。'
                 '★稀疏友善：真庫 198 個 header 裡 **180 個一組都沒用**，'
                 '  長表不會為它們產生任何列（現況是 198×6 個永遠 NULL 的格子）。'
                 '★M 編號 M035：**跨全 remote 分支機械盤點**實得最大 ＝ M034（R19，'
                 '  已確認 `mp-on-model-fill` 與 `bianzhi-line` 的 M034 是同一支、非撞號；'
                 '  且全 remote 分支掃 M035 為 0 命中）。')
        ,
        'sql': [
            # ── 清單表：每個 (Model, 段, 分區) 自己一組 post 工序，可增刪排序 ──
            'CREATE TABLE IF NOT EXISTS model_post_op ('
            '  id          INTEGER PRIMARY KEY AUTOINCREMENT,'
            '  model_id    INTEGER NOT NULL REFERENCES model(id) ON DELETE CASCADE,'
            '  segment     TEXT    NOT NULL,'
            '  zone        TEXT    NOT NULL,'
            '  seq         INTEGER NOT NULL,'
            '  name_zh     TEXT    NOT NULL,'
            '  name_vi     TEXT,'
            '  legacy_key  TEXT,'
            '  active      INTEGER NOT NULL DEFAULT 1,'
            '  created_by  TEXT,'
            "  created_at  TEXT DEFAULT (datetime('now')),"
            '  UNIQUE(model_id, segment, zone, seq),'
            '  UNIQUE(model_id, segment, zone, name_zh)'
            ')',
            # ── 值表：每一道 IE 工序 × 每一個 post 工序 一格 ──
            #    row_id 已隱含 segment/zone（它指向某一列 model_ie_process），故值表不重複存
            'CREATE TABLE IF NOT EXISTS model_ie_post_value ('
            '  id          INTEGER PRIMARY KEY AUTOINCREMENT,'
            '  row_id      INTEGER NOT NULL REFERENCES model_ie_process(id) ON DELETE CASCADE,'
            '  post_op_id  INTEGER NOT NULL REFERENCES model_post_op(id)    ON DELETE CASCADE,'
            '  std         REAL,'
            '  act         REAL,'
            '  updated_by  TEXT,'
            '  updated_at  TEXT,'
            '  UNIQUE(row_id, post_op_id)'
            ')',
            'CREATE INDEX IF NOT EXISTS idx_model_post_op_key '
            'ON model_post_op(model_id, segment, zone, seq)',
            'CREATE INDEX IF NOT EXISTS idx_model_ie_post_value_row '
            'ON model_ie_post_value(row_id)',
        ],
        'down': [
            # ★只 DROP 本 M 建的東西；**既有六欄一個都不碰**（它們不是本 M 建的）
            'DROP INDEX IF EXISTS idx_model_ie_post_value_row',
            'DROP INDEX IF EXISTS idx_model_post_op_key',
            'DROP TABLE IF EXISTS model_ie_post_value',
            'DROP TABLE IF EXISTS model_post_op',
        ],
    },
    {
        'id': 'M036',
        'desc': (
            'Q4 補 80 欄 B 批 ＋ F-169 欄名收斂（Jim 2026-08-10）。'
            '★前提怎麼變的：Q4 原判「B 批 ＝ 0 格，一次 ALTER TABLE 都不用」，'
            '那是在「`IE_標準格式.csv` 在本機找不到」時做的。基準到齊後前提垮 → '
            'F-168 通則「前提被推翻，跳過的裁定自動失效」→ Q4 回隊列。'
            '★★但**不是十欄，是七欄**：標準格式列為缺、schema 也沒有的共 10 個，'
            '其中 **3 個是公式欄**（`bobbin_change_time`＝32/雙每次、'
            '`machine_efficiency`＝3600/機器切割時間、`total_machine_time`＝換線芯+換夾板+機器時間）。'
            '**衍生欄不落庫**（D-25：落庫就會有人去改它，改了就跟源頭對不上）→ 不建欄，'
            '由取值鏈讀取時算。∴ 本遷移只加 **7 個手工源頭欄**。'
            '★F-169：欄名權威 ＝ 標準格式的「欄位名(系統)」→ 備註 `note`、設備種類 `machine_type`。'
            '**舊欄 `remark`／`equipment_type` 不刪、資料不動**（Jim 定：標為過渡態），'
            '本遷移把舊欄的值**複製**進新欄，之後讀取一律走新欄名。'
            '★為什麼是複製不是改名：`ALTER TABLE ... RENAME COLUMN` 在本檔 `FORBIDDEN` 裡，'
            '而且改名會讓所有還在讀舊名的呼叫端**當場壞掉且是安靜的**（欄不見 → 取值回 None）。'
            '複製 ＋ 過渡態可以一邊換一邊驗，任何時點兩邊都讀得到。'
            '★`down` 只還原「複製進去的值」（把新欄清成 NULL）——**欄本身不刪**：'
            '`DROP COLUMN` 在 `FORBIDDEN` 裡（R2 只加不改），未被讀取的空欄是惰性的。'
            '這是據實的部分回退，不是「回退成功但沒事做」；要整個退回去只能走備份還原。'),
        'sql': [
            # ── B 批 7 個手工源頭欄（性質＝手工，取自 IE_標準格式.csv）──────────────
            # cutting/ATOM
            'ALTER TABLE model_ie_process ADD COLUMN machine_speed REAL',
            'ALTER TABLE model_ie_process ADD COLUMN machine_cut_time REAL',
            # cutting/裁斷機
            'ALTER TABLE model_ie_process ADD COLUMN cut_machine_operators REAL',
            # stitching/電腦針車
            'ALTER TABLE model_ie_process ADD COLUMN pairs_per_bobbin REAL',
            'ALTER TABLE model_ie_process ADD COLUMN manual_time REAL',
            'ALTER TABLE model_ie_process ADD COLUMN clamp_change_time REAL',
            'ALTER TABLE model_ie_process ADD COLUMN machine_time REAL',
            # ── F-169 欄名收斂：新欄 ＋ 把舊欄的值搬過來（舊欄留著當過渡態）─────────
            'ALTER TABLE model_ie_process ADD COLUMN note TEXT',
            'ALTER TABLE model_ie_process ADD COLUMN machine_type TEXT',
            'UPDATE model_ie_process SET note = remark '
            'WHERE note IS NULL AND remark IS NOT NULL',
            'UPDATE model_ie_process SET machine_type = equipment_type '
            'WHERE machine_type IS NULL AND equipment_type IS NOT NULL',
        ],
        'down': [
            # 只還原資料，不動欄（DROP COLUMN 是 FORBIDDEN）。舊欄從頭到尾沒被碰過。
            'UPDATE model_ie_process SET note = NULL',
            'UPDATE model_ie_process SET machine_type = NULL',
        ],
    },
    {
        'id': 'M037',
        'desc': (
            'PR-Q6a：post 欄名收斂（Jim 2026-08-10 裁定，照 F-169 先例）。'
            '★Q6 的 diff 逐欄比對後只剩這一項：'
            '基準 `IE_標準格式.csv` 用 `post_<key>_theory`／`post_<key>_actual`，'
            'schema 現有 `post_<key>_ops`／`post_<key>_act`。`_std` 兩邊同名，不動。'
            '涉及 cutting/EMMA 10 格、YINGHUI 4 格、裁斷機 12 格，共 26 格。'
            '★做法與 F-169 完全相同：ADD 新欄 → 複製值 → 讀取改走新名 → '
            '**舊欄留過渡態不刪**（`RENAME COLUMN`／`DROP COLUMN` 都在 `FORBIDDEN` 裡）。'
            '為什麼不改名：改名會讓所有還在讀舊名的呼叫端**當場壞掉且是安靜的**'
            '（欄不見 → 取值回 None）。複製＋過渡態可以一邊換一邊驗。'
            '★`down` 只把新欄清成 NULL，欄本身不刪 —— 據實的部分回退。'),
        'sql': [s for key in ('post_marking', 'post_skiving', 'post_attach',
                              'post_edge', 'post_heat', 'post_polish')
                for s in (
                    f'ALTER TABLE model_ie_process ADD COLUMN {key}_theory REAL',
                    f'ALTER TABLE model_ie_process ADD COLUMN {key}_actual REAL',
                    f'UPDATE model_ie_process SET {key}_theory = {key}_ops '
                    f'WHERE {key}_theory IS NULL AND {key}_ops IS NOT NULL',
                    f'UPDATE model_ie_process SET {key}_actual = {key}_act '
                    f'WHERE {key}_actual IS NULL AND {key}_act IS NOT NULL',
                )],
        'down': [s for key in ('post_marking', 'post_skiving', 'post_attach',
                               'post_edge', 'post_heat', 'post_polish')
                 for s in (f'UPDATE model_ie_process SET {key}_theory = NULL',
                           f'UPDATE model_ie_process SET {key}_actual = NULL')],
    },
    {
        'id': 'M038',
        'desc': (
            'G2-1（ORDERS_20260813_1230）：Model 路補上**版本維**。'
            '★根因（G1 實得，見 FIND_版本功能_20260813.md）：版本機制在 header 路是**完整**的'
            '（ie_stage + ie_process.stage_id），但 model 路的 model_ie_process **從來沒有** stage_id'
            '——不是被移除，是沒建過（git log --all 零命中）。'
            '∴ 另存新版本時 ie_stage 多一列、下拉看得到，而 model_ie_process 一列都沒複製，'
            '兩版共用同一份資料 → 在「新版」改一格，舊版當場跟著變。這就是 A7/A8/A10 的 BLOCKED 根因。'
            '★為什麼一定要換掉 UNIQUE 而不是只加欄：舊的 UNIQUE(model_id,eolr,segment,zone,seq) '
            '會讓「同一個位置的兩個版本」互相排斥 —— 欄加了也放不進第二版。'
            '實測 PRAGMA index_list：sqlite_autoindex_model_ie_process_1 origin=u（inline UNIQUE），'
            'DROP INDEX 動不了它，只能走 rebuild_table（先驗零損失再換，見下方 R12-D1 段）。'
            '★stage_id 不得為 NULL：唯一鍵含 NULL 欄在 SQLite 視為互異 ⇒ 那道唯一鍵會**從未擋過任何東西**'
            '（本專案實得過的坑）。∴ 回填後再以 CHECK 釘死，忘了帶 stage_id 的寫入會**當場失敗**，'
            '而不是安靜地生出一列不屬於任何版本的資料。'
        ),
        'sql': [
            # ① 版本清單（對應 header 路的 ie_stage；欄位刻意對齊，好逐項比對）
            '''CREATE TABLE IF NOT EXISTS model_ie_stage (
                   id          INTEGER PRIMARY KEY AUTOINCREMENT,
                   model_id    INTEGER NOT NULL REFERENCES model(id) ON DELETE CASCADE,
                   stage_name  TEXT    NOT NULL,
                   is_approved INTEGER NOT NULL DEFAULT 0,
                   approved_at TEXT,
                   approved_by TEXT,
                   created_by  TEXT,
                   created_at  TEXT DEFAULT (datetime('now')),
                   UNIQUE(model_id, stage_name)
               )''',
            # ② 欄位（先可空，回填後才由 rebuild 釘 CHECK；ADD COLUMN 不能直接 NOT NULL）
            'ALTER TABLE model_ie_process ADD COLUMN stage_id INTEGER',
            # ③ 回填：每個「已經有道」的 model 各建一個初版
            #    ★用 INSERT OR IGNORE ＋ UNIQUE(model_id,stage_name) 保證冪等（重跑不會多建）
            '''INSERT OR IGNORE INTO model_ie_stage
                   (model_id, stage_name, is_approved, created_by)
               SELECT DISTINCT model_id, '初版', 0, 'M038'
                 FROM model_ie_process''',
            # ④ 回填：把現有的道全部掛到該 model 的初版（不得留 NULL）
            '''UPDATE model_ie_process
                  SET stage_id = (SELECT s.id FROM model_ie_stage s
                                   WHERE s.model_id = model_ie_process.model_id
                                     AND s.stage_name = '初版')
                WHERE stage_id IS NULL''',
            'CREATE INDEX IF NOT EXISTS idx_mie_stage ON model_ie_process(stage_id)',
            'CREATE INDEX IF NOT EXISTS idx_mie_stage_model ON model_ie_stage(model_id)',
        ],
        # ★rebuild 的 3-tuple：(表, 要加的, 要移除的)。移除舊 UNIQUE 是本支的核心。
        #   rebuild_table() 會先驗「列數相同 ＋ 逐格 sha256 相同」才換 —— 零損失斷言在前。
        'rebuild': [
            ('model_ie_process',
             ['UNIQUE(model_id, eolr, segment, zone, seq, stage_id)',
              'CHECK (stage_id IS NOT NULL)',
              'FOREIGN KEY(stage_id) REFERENCES model_ie_stage(id) ON DELETE CASCADE'],
             ['UNIQUE(model_id, eolr, segment, zone, seq)']),
        ],
        # ★down 只清掉本支建的東西；**stage_id 欄本身不刪**（DROP COLUMN 在 FORBIDDEN 裡，
        #   而且「舊欄一律保留」正是 R2 的要求）。約束的反向由 rebuild 自動處理。
        'down': [
            'DROP INDEX IF EXISTS idx_mie_stage',
            'DROP INDEX IF EXISTS idx_mie_stage_model',
            'UPDATE model_ie_process SET stage_id = NULL',
        ],
    },
    {
        'id': 'M039',
        'desc': (
            'C-103（ORDERS_20260815_1700 B1 / G-37）：Model 路補上**實際人數合併**的兩張表。'
            '★根因：合併在 header 路是完整的（ie_process_group + ie_group_headcount），'
            'model 路 **從來沒有** —— 不是被移除，是沒建過'
            '（`grep model_ie_process_group` 全庫 0 命中）。'
            '∴ 規格 3-4／14-2 寫了、15-2 由 C-063 補了端點，但**資料層是空的** → G-37。'
            '★為什麼群組表【不含 eolr】而人數表【含 eolr】：'
            '規格 14-2 逐字「合併後 group +1、headcount +EOLR 數（兩版就 +2）」'
            '⇒ **一個群組跨兩版共用，各版各有自己的合計人數**。'
            '把 eolr 放進群組表會變成兩版兩個群組，8-3「同群填另一版」就無從表達。'
            '★為什麼存 `seqs` 不存 `row_id`：model_ie_process 是**每個 eolr 一列**，'
            '同一道在兩版是**兩個不同的 id**；而 `seq` 兩版相同。'
            '存 row_id 會讓群組只能綁住其中一版（另一版對不上），'
            '而那正是「兩版分岔且是安靜的」的形狀。'
            '★`stage_id NOT NULL`：同 M038 的理由 —— 唯一鍵含 NULL 在 SQLite 視為互異，'
            '忘了帶版本的寫入會安靜地生出不屬於任何版本的群組。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model_ie_process_group (
                   id         INTEGER PRIMARY KEY AUTOINCREMENT,
                   model_id   INTEGER NOT NULL REFERENCES model(id) ON DELETE CASCADE,
                   stage_id   INTEGER NOT NULL,
                   segment    TEXT    NOT NULL,
                   zone       TEXT    NOT NULL,
                   seqs       TEXT    NOT NULL,
                   note       TEXT,
                   created_by TEXT,
                   created_at TEXT DEFAULT (datetime('now'))
               )''',
            '''CREATE TABLE IF NOT EXISTS model_ie_group_headcount (
                   id         INTEGER PRIMARY KEY AUTOINCREMENT,
                   group_id   INTEGER NOT NULL
                              REFERENCES model_ie_process_group(id) ON DELETE CASCADE,
                   eolr       INTEGER NOT NULL,
                   headcount  REAL,
                   updated_by TEXT,
                   updated_at TEXT,
                   UNIQUE(group_id, eolr)
               )''',
            'CREATE INDEX IF NOT EXISTS idx_mipg_scope '
            'ON model_ie_process_group(model_id, stage_id, segment, zone)',
        ],
        'down': [
            # ★只 DROP 本 M 建的東西（R2）。舊表一個字沒碰過，無須還原。
            'DROP INDEX IF EXISTS idx_mipg_scope',
            'DROP TABLE IF EXISTS model_ie_group_headcount',
            'DROP TABLE IF EXISTS model_ie_process_group',
        ],
    },
    {
        'id': 'M043',
        'desc': (
            'C-513（ORDERS_20260818_1300 S6-3,Jim 2026-08-18 口述）：'
            '★★「審核通過的那一版顯示綠色字體,★只有一個,★60 一個 120 一個」。'
            '★先前 Model 的鎖定掛在 header 路的 `ie_stage.is_approved` 上,'
            '★那一層★沒有 EOLR 這個維度 ⇒ 「60 一個、120 一個」★存不下來。'
            '★★本表用 **UNIQUE(model_id, eolr)** 讓「一個 EOLR 只能有一個通過版」'
            '★成為結構保證 —— ★不是靠「設新的之前記得清舊的」這種流程約定'
            '（流程約定漏一次就出現兩個綠,而且不會報錯）。'
            '★只加不改、可回退。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model_ie_stage_approved (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                model_id    INTEGER NOT NULL,
                eolr        INTEGER NOT NULL,
                stage_id    INTEGER NOT NULL,
                approved_by TEXT DEFAULT '',
                approved_at TEXT,
                UNIQUE(model_id, eolr)
            )''',
        ],
        'down': [
            'DROP TABLE IF EXISTS model_ie_stage_approved',
        ],
    },
    {
        'id': 'M042',
        'desc': (
            'C-511（ORDERS_20260818_1200 S0,Jim 2026-08-18）：'
            '★★EOLR 60/120 兩版【同源】—— ★源頭欄只存一份。'
            '★★根因:兩個「eolr」同名不同義 —— ①`model_ie_process.eolr` 是【版本鍵】'
            '（這一列屬於 60 版還是 120 版）②頁面 EOLR 是【TT = 3600/EOLR 的參數】'
            '（只影響理論人數怎麼算）。系統把切版做成【換一整組列】'
            '⇒ 60 版與 120 版是兩組獨立的列 ⇒ 源頭欄可以各填各的'
            '⇒ ★Jim 一切過去就看到不一樣。'
            '★★Jim 逐字:「不接受兩版各存一份再同步(漏一次就永遠不一樣且不報錯);'
            '只接受源頭欄只存一份,結構上就不可能不一樣」。'
            '★做法:①`model_ie_process` 一道工序只留【一列】,`eolr` 設為 0（＝本尊,不屬於任何一版）'
            '②實際人數移到 `model_ie_row_actual(row_id, eolr)`'
            '③post 實際人數移到 `model_ie_post_actual(row_id, eolr)`'
            '④理論人數算出來、不落庫。'
            '★兩版源頭欄原本就不一致時,★以 120 版為準,★並逐格記進 `model_ie_eolr_merge_log`'
            '（★不得靜默取一邊）。'
            '★只加不改、可回退:`down` 只刪新表與 log,★不動 `model_ie_process` 的欄。'
            '★遷移前自動備份:`_backup()` 已在 `run()` 內建。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model_ie_row_actual (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                row_id           INTEGER NOT NULL,
                eolr             INTEGER NOT NULL,
                actual_operators REAL,
                updated_by       TEXT DEFAULT '',
                updated_at       TEXT,
                UNIQUE(row_id, eolr)
            )''',
            '''CREATE TABLE IF NOT EXISTS model_ie_post_actual (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                row_id      INTEGER NOT NULL,
                post_op_id  INTEGER,
                legacy_key  TEXT DEFAULT '',
                eolr        INTEGER NOT NULL,
                act         REAL,
                updated_by  TEXT DEFAULT '',
                updated_at  TEXT,
                UNIQUE(row_id, post_op_id, legacy_key, eolr)
            )''',
            '''CREATE TABLE IF NOT EXISTS model_ie_eolr_merge_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                model_id   INTEGER, stage_id INTEGER,
                segment    TEXT, zone TEXT, seq INTEGER,
                col        TEXT,
                kept       TEXT,          -- 以 120 版為準留下來的值
                dropped    TEXT,          -- 另一版原本的值（★據實留存,不是丟掉）
                kept_eolr  INTEGER, dropped_eolr INTEGER,
                created_at TEXT
            )''',
        ],
        'py': lambda conn, verbose=False: _m042_canonicalize(conn, verbose),
        'down': [
            'DROP TABLE IF EXISTS model_ie_post_actual',
            'DROP TABLE IF EXISTS model_ie_row_actual',
            'DROP TABLE IF EXISTS model_ie_eolr_merge_log',
        ],
    },
    {
        'id': 'M041',
        'desc': (
            'C-321（ORDERS_20260817_1900 S6 / BT-23）：★逐列 EOLR 用【自己的欄】`row_eolr`,'
            '★★不得共用版本鍵 `eolr`。'
            '★★為什麼(★這是差一步就寫壞資料的那一個坑):'
            '`model_ie_process.eolr` 是★【那一列屬於哪一個版本】的鍵 —— M039 逐字'
            '「model_ie_process 是★每個 eolr 一列」,同一道在兩版是兩個 id。'
            '⇒ ★把 Jim 的逐列 EOLR(190)寫進 `eolr`,★那一列會★同時離開 60 版與 120 版,'
            '★在兩個頁面上都消失,★而且不會報錯。'
            '★∴ 版本鍵與工序目標產能是★兩個概念,★各自一欄。'
            '★依據 BT-23(Jim 2026-08-17:「我有新增 EOLR,表示這幾個區 eolr 不同,照做」);'
            '★默認 190(Excel 分區合計列 C 欄逐字「默認190」,五處)。'
            '★只加不改、可回退(同 M040 的理由:加一欄對舊查詢無感)。'),
        'sql': [
            'ALTER TABLE model_ie_process ADD COLUMN row_eolr REAL',
        ],
        'down': [
            'UPDATE model_ie_process SET row_eolr = NULL',
        ],
    },
    {
        'id': 'M040',
        'desc': (
            'C-310（ORDERS_20260817_1900 S6 / BT-21）：★`電腦針車` 的「換線芯時間」'
            '★由【衍生欄】改成【手填欄】⇒ 需要一個真欄位存它。'
            '★★依據 BT-21（Jim 2026-08-17 逐字「★如我規格,改手工填,★不是公式」）：'
            'Excel `針車` R31 那一欄的第一資料列 `C32 = 4` ＝ ★一個數字，★不是公式。'
            '★原本它是 `row_bobbin_change_time()` 算的（`32 / 雙每次`），'
            '★而 D-25 明訂衍生欄不落庫 ⇒ ★schema 裡從來沒有這一欄。'
            '⇒ ★性質一改，就★必須有欄位 —— 這不是「補一個漏掉的欄」，'
            '  是★【性質改變帶出來的新欄】，∴ 需要 migration（F-032 的反面案例）。'
            '★★同輪一起移除的不是欄而是【顯示】:`雙每次 pairs_per_bobbin` 依 BT-21 '
            '★不得出現在畫面（Excel 沒有這一欄）—— ★但欄位與資料★一個位元不動'
            '（★只加不改;129 舊路那些列還在用它）。'
            '★★只加不改、可回退:`down` 用【表重建】把欄拿掉'
            '（SQLite 3.35 之前沒有 DROP COLUMN;本機 3.4x 有，但 129 版本未知 ⇒ 不賭）。'
            '★★migration 前自動備份:`_backup()` 已在 `run()` 內建（S9-4④ 判準②）。'),
        'sql': [
            'ALTER TABLE model_ie_process ADD COLUMN bobbin_change_time REAL',
        ],
        'down': [
            # ★★不用 `DROP COLUMN`（SQLite < 3.35 沒有）：★改成「新建無該欄的表 →
            #   逐列搬 → 換名」。★搬的是 `SELECT *` 以外的具名欄嗎？不是 ——
            #   ★這裡刻意用 `CREATE TABLE AS SELECT` 的反面做法會弄丟 PK/FK，
            #   ∴ 回退只把該欄的值清成 NULL 並記一行，★不重建表。
            # ★★為什麼這樣就夠（★不是偷懶，是判準）：本 M 的 up 只做「加一欄」，
            #   ★而「加一欄」對舊路徑是**無感的**（既有 SELECT 具名欄，不吃 `*`）。
            #   ⇒ 回退的目標是「★資料庫逐格與更新前相同」——
            #     ★欄留著且全為 NULL，與「欄不存在」在★所有既有查詢下★輸出相同。
            #   ★S10-3 的回退演練會逐格比對驗這一條，★不是靠這段註解成立。
            'UPDATE model_ie_process SET bobbin_change_time = NULL',
        ],
    },
    {
        'id': 'M044',
        'desc': (
            'C-631（ORDERS_20260818_1700 幕 7 的 7-11／S12,Jim 2026-08-18 口述）：'
            '★★「★同一版本(通過的是 V1,反審核後又送 V1)= 只改某些欄位 → '
            '★★記錄改了哪些欄位:★分區 | 第幾列 | 欄位名 | ★舊值 → 新值。'
            '★基準 = ★下拉框裡那一版(綠字那一版)的內容。'
            '★理由(Jim):★關係到未來責任的追查。」'
            '★★2026-08-18 實得(C-630):★審核歷史 9 欄裡沒有差異欄、整段文字「→」0 次、'
            '★全庫連一張 diff/audit/cell 類的表都沒有 ⇒ ★這件事★不存在。'
            '★★兩張表各管一件事,★不合併:'
            '  ① `model_ie_stage_snapshot` = ★【基準】—— 通過的那一刻把那一版的內容留一份。'
            '     ★UNIQUE(model_id, eolr, stage_id):★一版一個 EOLR 只留最新那一份基準'
            '     (★下一次比對的基準就是【上一次通過時】的樣子)。'
            '  ② `ie_review_cell_diff` = ★【結果】—— 那一次通過相對於基準改了哪幾格。'
            '★★為什麼不把差異塞進 `ie_review` 的欄位:★一次通過可能改了 N 格,'
            '  ★塞成一個字串就再也查不動(★「哪一列的層數被誰改過」問不出來)。'
            '★只加不改、可回退。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model_ie_stage_snapshot (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                model_id  INTEGER NOT NULL,
                eolr      INTEGER NOT NULL,
                stage_id  INTEGER NOT NULL,
                payload   TEXT NOT NULL,
                taken_by  TEXT DEFAULT '',
                taken_at  TEXT,
                UNIQUE(model_id, eolr, stage_id)
            )''',
            '''CREATE TABLE IF NOT EXISTS ie_review_cell_diff (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                review_id   INTEGER NOT NULL,
                model_id    INTEGER,
                eolr        INTEGER,
                stage_id    INTEGER,
                zone        TEXT,
                seq         INTEGER,
                field_key   TEXT,
                field_label TEXT,
                old_value   TEXT,
                new_value   TEXT,
                created_at  TEXT
            )''',
            'CREATE INDEX IF NOT EXISTS idx_ircd_review ON ie_review_cell_diff(review_id)',
        ],
        'down': [
            'DROP INDEX IF EXISTS idx_ircd_review',
            'DROP TABLE IF EXISTS ie_review_cell_diff',
            'DROP TABLE IF EXISTS model_ie_stage_snapshot',
        ],
    },
    {
        'id': 'M045',
        'desc': (
            'C-643(裁定 1 後半,Jim 2026-08-18:「manager ★只看到 editor 送審的那一版」):'
            '★★送審要記下【他送的是哪一版】—— ★而現在★沒有這個值。'
            '★★2026-08-18 實得(C-642 逐格量測):editor 明明停在【初版】按送審'
            '(前端探針 STAGE_ID=1),★而 `ie_review` 那一列是 `stage_id=`★NULL、'
            '`stage_name=`★「草稿版」(★最新那一版的名字)⇒ ★記錄指向的是另一版。'
            '★★為什麼不塞進既有的 `ie_review.stage_id`(★C-629 已經裁過同一題):'
            '  ★那一欄的語意是【header 路 `ie_stage` 的 id】,★而且 schema 上就是'
            '  `FOREIGN KEY(stage_id) REFERENCES ie_stage(id)`,★`PRAGMA foreign_keys = ON`。'
            '  ⇒ ★把 `model_ie_stage` 的 id 塞進去:★同一欄兩種 id(D-42),'
            '    ★而且會撞外鍵 —— ★不撞的時候更糟:★剛好對到 `ie_stage` 另一列,'
            '    ★於是「哪一版被送審」指到一個★不相干的版本,★而且不會報錯。'
            '★★為什麼不靠 `stage_name` 認:★實得同一個 Model 底下★有兩列都叫「初版」'
            '  (`model_ie_stage` id 1 與 2)⇒ ★名字不是鍵。'
            '★∴ ★另立一欄 `model_stage_id`,★語意單一:【Model 路那一版的 id】。'
            '★只加不改、可回退(同 M040／M041:加一欄對既有具名查詢無感)。'),
        'sql': [
            'ALTER TABLE ie_review ADD COLUMN model_stage_id INTEGER',
        ],
        'down': [
            # ★同 M040 的判準:up 只做「加一欄」⇒ 回退把值清成 NULL 即與「欄不存在」
            #   在所有既有查詢下輸出相同(★不重建表,SQLite < 3.35 沒有 DROP COLUMN)。
            'UPDATE ie_review SET model_stage_id = NULL',
        ],
    },
    {
        'id': 'M046',
        'desc': (
            'C-895(Jim 2026-09-04 `01_IN_只做產品五件` 一之 2 逐字:'
            '「★實際人數表★每存一次多一批重複列(同一格 29 份、990 列)」):'
            '★★根因 —— `model_ie_post_actual` 的 `UNIQUE(row_id,post_op_id,legacy_key,eolr)` 裡 '
            '`post_op_id` ★可空,★而【舊六組 post】走的正是 `post_actual_set(..., post_op_id=None)` '
            '那一條;★SQL 裡 `NULL` ≠ `NULL` ⇒ ★那個 UNIQUE ★★永遠撞不上 ⇒ '
            '`ON CONFLICT … DO UPDATE` ★永遠不觸發 ⇒ ★★每存一次就 INSERT 一列全新的。'
            '★★對照組(★證明是 NULL 造成的,★不是 upsert 本來就不會動):'
            '隔壁 `model_ie_row_actual` ★同一支檔、★同樣的 upsert 寫法,'
            '★而 `UNIQUE(row_id,eolr)` ★兩欄都 NOT NULL ⇒ ★實得 39 列 · 重複 0。'
            '★★開場實查 station.db:總列數 1,609 / 去重後鍵數 169 / ★多出來 1,440 列 / '
            '重複的鍵 90 個 / 同一格最多 48 份 / `post_op_id` 是 NULL 的 1,609 之 1,609。'
            '★★處置(★順序寫死,★不得反):①先清重複(同鍵只留 `id` 最大 ＝ 最後寫進去那一份)'
            '②再把 NULL 正規化成 `0`(★`0` 是 falsy ⇒ 讀取端 `r[1] if r[1] else …` 一行都不必改;'
            '★真 id 是 AUTOINCREMENT 正整數 ⇒ 不會撞號)'
            '③再上表級 `CHECK (post_op_id IS NOT NULL)` ⇒ ★★往後結構上不可能再寫進 NULL。'
            '★★只刪不修 = 下一次存檔又長回來 ⇒ ★三件缺一不可。'
            '★寫入端 `post_actual_set()` 另外收口成 `int(post_op_id or 0)`(★同一個 C 號)。'
            '★可回退:`down` 把 CHECK 拆掉(★被清掉的重複列★救不回來 —— '
            '★而那正是本支要清的東西,★`_backup()` 已在 `run()` 內建)。'),
        # ★本支沒有手寫 SQL(清理走 `py`、上約束走 `rebuild`),★而 `apply_all()` 是
        #   `for sql in m['sql']` ⇒ ★少這個鍵會 `KeyError`,★不是「沒事做」。
        'sql': [],
        'py': lambda conn, verbose=False: _m046_dedupe_post_actual(conn, verbose),
        'rebuild': [
            ('model_ie_post_actual', ['CHECK (post_op_id IS NOT NULL)']),
        ],
    },
    {
        'id': 'M047',
        'desc': (
            'C-1296(規格 `M1_IE\\10_SPEC` **51-2c**,中樞【第十二則】【一】裁定第 2 條逐字):'
            '★★「送審」與「鎖定」兩件記錄★加上 `ART` 這一鍵 ⇒ ★鎖定判斷單位 = '
            '`Model` + `ART` + `EOLR`。★★只改這兩張表(★**加欄,不刪欄**);'
            '★`ob_articles`(ART 表)與 `model_ie_stage`(IE 版本表)★★一個字不動(★同 51-2b)。'
            '★★為什麼 `UNIQUE` 也要換:★舊的 `UNIQUE(model_id,eolr)` 讓'
            '【同一個 Model 下兩個不同 ART 各自鎖定】★★結構上放不進去(★第二筆會把第一筆換掉)'
            '—— ★而 51-2c 驗收② 要的正是【核准 A 那一筆 ⇒ B 不受影響】。'
            '★走既有 `rebuild` 口:`rebuild_table()` ★先驗零損失(列數相同＋逐格 sha256 相同)'
            '★才 DROP ⇒ ★既有 8 列搬得過去。'
            '★★舊列的 `art` ★一律是空字串 `\'\'`(★**不猜**:現行結構沒有這一維,'
            '★而 `model` 1 實得有 **2** 個 `art` ⇒ ★舊列該算哪個 `art` ★要中樞裁,'
            '★已寫 `02_OUT`)—— ★空字串★不與任何真 `art` 相撞,★∴ 現行唯一性★一個字沒變。'
            '★可回退:`down` 把 `UNIQUE` 換回兩鍵並 `DROP COLUMN art`;'
            '★★據實:回退那一步用 `INSERT OR IGNORE` ⇒ ★★升級後【同一個 '
            '`model`+`eolr` 底下有多個 `art`】的話,★回退會★丟掉除第一筆以外的列。'),
        'sql': [
            "ALTER TABLE ie_review ADD COLUMN art TEXT",
            "ALTER TABLE model_ie_stage_approved ADD COLUMN art TEXT NOT NULL DEFAULT ''",
        ],
        'rebuild': [
            ('model_ie_stage_approved',
             ['UNIQUE(model_id, art, eolr)'], ['UNIQUE(model_id, eolr)']),
        ],
        'down': [
            ("CREATE TABLE IF NOT EXISTS _m047_down_tmp ("
             "id INTEGER PRIMARY KEY AUTOINCREMENT, model_id INTEGER NOT NULL, "
             "eolr INTEGER NOT NULL, stage_id INTEGER NOT NULL, "
             "approved_by TEXT DEFAULT '', approved_at TEXT, UNIQUE(model_id, eolr))"),
            ("INSERT OR IGNORE INTO _m047_down_tmp "
             "(id,model_id,eolr,stage_id,approved_by,approved_at) "
             "SELECT id,model_id,eolr,stage_id,approved_by,approved_at "
             "FROM model_ie_stage_approved"),
            'DROP TABLE model_ie_stage_approved',
            'ALTER TABLE _m047_down_tmp RENAME TO model_ie_stage_approved',
            'ALTER TABLE ie_review DROP COLUMN art',
        ],
    },
    {
        'id': 'M048',
        'desc': (
            'C-1298(規格 `M1_IE\\10_SPEC` **51-4**,修正單條 4 逐字):'
            '★★按【是】之後【★原鎖定版解除 + 這一筆成為鎖定版】兩件事★要一起進★審核記錄 '
            '—— ★而審核記錄那一列(`ie_review`)原本★記不下【原版本】是哪一版 '
            '⇒ ★加兩欄(★**加欄,不刪欄**):`lock_prev_stage_id` / `lock_prev_stage_name`。'
            '★★為什麼要連名字一起存:★【原版本】那一版之後可能被改名或刪掉,'
            '★只存 `id` 的話審核記錄上那一格★日後印不出字 —— '
            '★而 51-4 驗收③ 要的正是【同一筆看得到 原版本 → 新版本】。'
            '★★`model_ie_stage`(IE 版本表)與 `model_ie_stage_approved`(通過帳)'
            '★一個字不動(★同 51-2b/51-2c)。★可回退:`down` 把兩欄 DROP 掉。'),
        'sql': [
            'ALTER TABLE ie_review ADD COLUMN lock_prev_stage_id INTEGER',
            'ALTER TABLE ie_review ADD COLUMN lock_prev_stage_name TEXT',
        ],
        'down': [
            'ALTER TABLE ie_review DROP COLUMN lock_prev_stage_name',
            'ALTER TABLE ie_review DROP COLUMN lock_prev_stage_id',
        ],
    },
    {
        'id': 'M049',
        'desc': (
            '2026-10-06 修正單 ⑤⑥(鎖定版 = Model + ART + EOLR):送審那一筆要記【送的是哪個 EOLR】,'
            '核准時只鎖那一個 EOLR(同一個 Model 的 60 鎖定不影響 120 送審)。'
            '加欄不刪欄:`ie_review.eolr`(舊列為 NULL = 沿用舊行為:核准時鎖該 Model 所有 EOLR)。'
            '可回退:`down` DROP COLUMN。'),
        'sql': [
            'ALTER TABLE ie_review ADD COLUMN eolr INTEGER',
        ],
        'down': [
            'ALTER TABLE ie_review DROP COLUMN eolr',
        ],
    },
    {
        'id': 'M050',
        'desc': (
            '2026-10-07 規格書修正單_20261007_機器名稱 第二、三節:機器名稱維護畫面。'
            '加欄不刪欄:`machine_type.active`(1=啟用、0=停用;停用後新資料選不到,已引用的舊資料照常顯示)。'
            '新表 `machine_type_log`:新增/改名/停用/啟用/排序/刪除各記一筆(誰/何時/動了哪一筆/改前改後)。'
            '可回退:`down` DROP 該欄與該表。'),
        'sql': [
            'ALTER TABLE machine_type ADD COLUMN active INTEGER NOT NULL DEFAULT 1',
            '''CREATE TABLE IF NOT EXISTS machine_type_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now')),
                by_user TEXT NOT NULL DEFAULT '',
                action TEXT NOT NULL,
                machine_id INTEGER,
                before_json TEXT,
                after_json TEXT)''',
        ],
        'down': [
            'DROP TABLE IF EXISTS machine_type_log',
            'ALTER TABLE machine_type DROP COLUMN active',
        ],
    },
    {
        'id': 'M051',
        'desc': (
            '2026-10-07 規格書修正單_20261007_機器名稱 第一節(④):「所用工具/機器名稱」改兩個下拉,第一層可切到別段。'
            '機器只存中文名時分不出它屬於哪一段(8 個中文名跨段重複,例:高单機 Stitching#1 / Assembly#1),'
            '所以工序列多存【這台機器實際所屬的段】:加欄不刪欄 `model_ie_process.machine_segment`(舊列為 NULL = 沿用舊行為:依本頁那一段)。'
            '可回退:`down` DROP COLUMN。'),
        'sql': [
            'ALTER TABLE model_ie_process ADD COLUMN machine_segment TEXT',
        ],
        'down': [
            'ALTER TABLE model_ie_process DROP COLUMN machine_segment',
        ],
    },
    {
        'id': 'M052',
        'desc': (
            '2026-10-07 規格書修正單_20261007_129取包 條 7:共享資料夾連不上要「寫進系統記錄給 manager / admin 查」。'
            '現有的各種 log 表都是某一件事專用的,沒有通用的系統記錄 ⇒ 新表 `system_log`(時間 / 等級 / 來源 / 一句話)。'
            '加表不刪表。可回退:`down` DROP TABLE。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS system_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                level TEXT NOT NULL DEFAULT 'info',
                source TEXT NOT NULL DEFAULT '',
                message TEXT NOT NULL DEFAULT '')''',
        ],
        'down': [
            'DROP TABLE IF EXISTS system_log',
        ],
    },
    {
        'id': 'M053',
        'desc': (
            '2026-10-07 規格書修正單_20261007_帳號管理 條 8~11:帳號只停用不刪除;密碼首次登入強制改;帳號操作一律留記錄。'
            '加欄不刪欄:`sys_users.must_change_password`(1=下次登入必須先改密碼;舊帳號預設 0 = 沿用舊行為)、'
            '`sys_users.created_by`(誰建的;舊帳號為空)。'
            '新表 `account_log`:建帳 / 停用 / 啟用 / 重設密碼 / 自己改密碼 各記一筆(誰、何時、對誰、對方角色)。'
            '可回退:`down` DROP 該表與兩欄。'),
        'sql': [
            'ALTER TABLE sys_users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0',
            "ALTER TABLE sys_users ADD COLUMN created_by TEXT NOT NULL DEFAULT ''",
            '''CREATE TABLE IF NOT EXISTS account_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                actor TEXT NOT NULL DEFAULT '',
                actor_role TEXT NOT NULL DEFAULT '',
                action TEXT NOT NULL,
                target TEXT NOT NULL DEFAULT '',
                target_role TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '')''',
        ],
        'down': [
            'DROP TABLE IF EXISTS account_log',
            'ALTER TABLE sys_users DROP COLUMN created_by',
            'ALTER TABLE sys_users DROP COLUMN must_change_password',
        ],
    },
    {
        'id': 'M054',
        'desc': (
            '2026-10-07 規格書修正單_20261007_帳號管理 條 7a、13、驗收 (i):刪除 tongcai / dianno / dacu 三個「不用密碼即可登入」的系統帳號'
            '(連同程式裡的免密碼登入機制一併移除)。條 8 例外:屬機制缺陷,直接刪除、不走停用;'
            '安全閘:只刪【locked=1 且沒有任何指派記錄】的那三列(`ie_assignments` 有引用的不刪,留給人處理);'
            '其餘帳號一個都不動。可回退:`down` 把三列放回去(locked=1,仍然登不進去——程式已拒絕 locked 帳號登入)。'),
        'sql': [
            """DELETE FROM sys_users WHERE username IN ('tongcai','dianno','dacu') AND locked=1
                AND id NOT IN (SELECT user_id FROM ie_assignments WHERE user_id IS NOT NULL)""",
        ],
        'down': [
            """INSERT OR IGNORE INTO sys_users (username, display_name, role, locked) VALUES
                ('tongcai','同材共裁自動化','read_only',1),('dianno','電腦針車折邊','read_only',1),('dacu','打粗水洗照射','read_only',1)""",
        ],
    },
    {
        'id': 'M055',
        'desc': (
            '2026-10-07 規格書修正單_20261006_agent角色 條 4、5:每筆資料與審核記錄加一欄「來源」(人做的寫帳號名,agent 做的寫 agent);'
            'agent 每次查詢記一筆(何時 / 誰觸發 / 問什麼 / 讀了哪些資料 / 回答摘要)。'
            '加欄不刪欄:`ie_review.source`、`model_ie_process.source`(舊列由現有的 reviewed_by / submitted_by / updated_by 回填,不改其他欄);'
            '用觸發器在寫入時自動填(帳號角色是 agent ⇒ 寫「agent」,否則寫帳號名),所以所有寫入路徑一次到位、不必逐處改碼。'
            '新表 `agent_query_log`。本階段 agent 不寫任何資料,此欄為將來預留。可回退:`down` 拿掉觸發器、表與兩欄。'),
        'sql': [
            "ALTER TABLE ie_review ADD COLUMN source TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE model_ie_process ADD COLUMN source TEXT NOT NULL DEFAULT ''",
            """UPDATE ie_review SET source = COALESCE(NULLIF(reviewed_by,''),NULLIF(reviewer,''),submitted_by,'')""",
            """UPDATE model_ie_process SET source = COALESCE(updated_by,'')""",
            """CREATE TABLE IF NOT EXISTS agent_query_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                triggered_by TEXT NOT NULL DEFAULT '',
                question TEXT NOT NULL DEFAULT '',
                data_read TEXT NOT NULL DEFAULT '',
                answer_summary TEXT NOT NULL DEFAULT '')""",
            """CREATE TRIGGER IF NOT EXISTS trg_ie_review_source_ins AFTER INSERT ON ie_review
               BEGIN UPDATE ie_review SET source = CASE WHEN EXISTS(SELECT 1 FROM sys_users u WHERE u.username=COALESCE(NULLIF(NEW.reviewed_by,''),NULLIF(NEW.reviewer,''),NEW.submitted_by,'') AND u.role='agent') THEN 'agent' ELSE COALESCE(NULLIF(NEW.reviewed_by,''),NULLIF(NEW.reviewer,''),NEW.submitted_by,'') END WHERE id = NEW.id; END""",
            """CREATE TRIGGER IF NOT EXISTS trg_ie_review_source_upd AFTER UPDATE OF status, reviewed_by, reviewer ON ie_review
               BEGIN UPDATE ie_review SET source = CASE WHEN EXISTS(SELECT 1 FROM sys_users u WHERE u.username=COALESCE(NULLIF(NEW.reviewed_by,''),NULLIF(NEW.reviewer,''),NEW.submitted_by,'') AND u.role='agent') THEN 'agent' ELSE COALESCE(NULLIF(NEW.reviewed_by,''),NULLIF(NEW.reviewer,''),NEW.submitted_by,'') END WHERE id = NEW.id; END""",
            """CREATE TRIGGER IF NOT EXISTS trg_mip_source_ins AFTER INSERT ON model_ie_process
               BEGIN UPDATE model_ie_process SET source = CASE WHEN EXISTS(SELECT 1 FROM sys_users u WHERE u.username=COALESCE(NEW.updated_by,'') AND u.role='agent') THEN 'agent' ELSE COALESCE(NEW.updated_by,'') END WHERE id = NEW.id; END""",
            """CREATE TRIGGER IF NOT EXISTS trg_mip_source_upd AFTER UPDATE OF updated_by ON model_ie_process
               BEGIN UPDATE model_ie_process SET source = CASE WHEN EXISTS(SELECT 1 FROM sys_users u WHERE u.username=COALESCE(NEW.updated_by,'') AND u.role='agent') THEN 'agent' ELSE COALESCE(NEW.updated_by,'') END WHERE id = NEW.id; END""",
        ],
        'down': [
            'DROP TRIGGER IF EXISTS trg_mip_source_upd',
            'DROP TRIGGER IF EXISTS trg_mip_source_ins',
            'DROP TRIGGER IF EXISTS trg_ie_review_source_upd',
            'DROP TRIGGER IF EXISTS trg_ie_review_source_ins',
            'DROP TABLE IF EXISTS agent_query_log',
            'ALTER TABLE model_ie_process DROP COLUMN source',
            'ALTER TABLE ie_review DROP COLUMN source',
        ],
    },
    {
        'id': 'M056',
        'desc': (
            '2026-10-07 規格 `日誌.md`、`錯誤處理.md`、`資料保存期限.md`:新表 `activity_log`(日誌:時間 / 誰 / 做了什麼 / 對象 / 成功或失敗,保存 90 天自動刪)'
            '與 `error_log`(「其他錯誤」那一類:畫面只給白話一句 + 錯誤編號,細節寫這裡,用編號查)。加表不刪表;可回退:`down` DROP 兩張表。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                category TEXT NOT NULL DEFAULT '',
                actor TEXT NOT NULL DEFAULT '',
                actor_role TEXT NOT NULL DEFAULT '',
                action TEXT NOT NULL,
                target TEXT NOT NULL DEFAULT '',
                result TEXT NOT NULL DEFAULT '成功',
                detail TEXT NOT NULL DEFAULT '')''',
            'CREATE INDEX IF NOT EXISTS idx_activity_log_at ON activity_log(at)',
            '''CREATE TABLE IF NOT EXISTS error_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                method TEXT NOT NULL DEFAULT '',
                path TEXT NOT NULL DEFAULT '',
                actor TEXT NOT NULL DEFAULT '',
                detail TEXT NOT NULL DEFAULT '')''',
        ],
        'down': [
            'DROP TABLE IF EXISTS error_log',
            'DROP TABLE IF EXISTS activity_log',
        ],
    },
    {
        'id': 'M057',
        'desc': (
            '2026-10-08 規格書修正單_20261008_總表頁簽與總結欄位 第六節(導入表):'
            '`model_art_info`(一列 = 一個 Model + ART:季度/材料類/Category/顏色/中碼數/大底碼/編制人數三組/Labor count;'
            '不含 EOLR、不屬於任何版本、不受鎖定影響);`summary_import_log`(匯入記錄:誰/何時/檔名/對上幾列/改了哪幾格);'
            '`summary_import_pending`(上傳後、確認前的預覽暫存)。加表不刪表、不動既有欄;可回退:`down` DROP 三張表。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS model_art_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_id INTEGER NOT NULL REFERENCES model(id) ON DELETE CASCADE,
                art TEXT NOT NULL,
                season TEXT, material TEXT, category TEXT, color TEXT,
                mid_size TEXT, outsole_size TEXT,
                hc_cs REAL, hc_assembly REAL, hc_stf REAL,
                labor_count TEXT,
                updated_at TEXT, updated_by TEXT,
                UNIQUE (model_id, art))''',
            '''CREATE TABLE IF NOT EXISTS summary_import_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                actor TEXT NOT NULL DEFAULT '',
                actor_role TEXT NOT NULL DEFAULT '',
                filename TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL DEFAULT '',
                total_rows INTEGER NOT NULL DEFAULT 0,
                matched_rows INTEGER NOT NULL DEFAULT 0,
                unmatched_rows INTEGER NOT NULL DEFAULT 0,
                changed_cells INTEGER NOT NULL DEFAULT 0,
                detail TEXT NOT NULL DEFAULT '')''',
            '''CREATE TABLE IF NOT EXISTS summary_import_pending (
                token TEXT PRIMARY KEY,
                actor TEXT NOT NULL DEFAULT '',
                filename TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                payload TEXT NOT NULL DEFAULT '')''',
        ],
        'down': [
            'DROP TABLE IF EXISTS summary_import_pending',
            'DROP TABLE IF EXISTS summary_import_log',
            'DROP TABLE IF EXISTS model_art_info',
        ],
    },
    {
        'id': 'M058',
        'desc': (
            '2026-10-10(C-1381/C-1382,中樞處置順序一、二):post 工序清單從此【只讀 model_post_op】,拿掉寫死預設(BT-28~BT-32:掛 Model 層、動態、不得寫死)。'
            '★本支把「沒設 post_op、卻在舊寬欄 post_*_std/_act 已填過值」的 Model 先回填:只替【有值的組】建 model_post_op、值搬進 model_ie_post_value;'
            '沒值的組不建。舊寬欄一格不動(只加不改);冪等(重跑不重複);沒有手寫 SQL(走 py)。無損驗證見 tools/backfill_post_ops.py --dump/--compare。'
            '★不回退資料:down 為空(model_post_op 列與長表值留著,不刪;刪了才會丟東西)。'),
        'sql': [],
        'py': lambda conn, verbose=False: _m058_backfill_post_ops(conn, verbose),
        'down': [],
    },
    {
        'id': 'M059',
        'desc': (
            '2026-10-12(唯一值重複修正單 v2 條 6;Jim 13:56「未來要做防呆」):資料庫層兜底——Model + ART + EOLR 唯一值不得出現第二筆。'
            '三個觸發器:ob_articles 新增 / 改 art、header_id、model_id / ob_header 改 eolr,若會造成同 Model 同 ART 同 EOLR 兩筆,RAISE ABORT「UNIQUE_DUP」。'
            '只擋此後的寫入,不回溯改既有列(既有重複資料原樣留著,不刪不改)。model_id 為空(未歸屬)的 ART 不在唯一值範圍。'
            '可回退:down 拿掉三個觸發器。'),
        'sql': [
            """CREATE TRIGGER IF NOT EXISTS trg_ob_articles_unique_ins BEFORE INSERT ON ob_articles
               WHEN NEW.model_id IS NOT NULL AND EXISTS (
                 SELECT 1 FROM ob_articles a JOIN ob_header h ON h.id=a.header_id
                 WHERE a.model_id=NEW.model_id AND UPPER(TRIM(a.art))=UPPER(TRIM(NEW.art))
                   AND h.eolr=(SELECT eolr FROM ob_header WHERE id=NEW.header_id))
               BEGIN SELECT RAISE(ABORT,'UNIQUE_DUP: Model+ART+EOLR 已存在'); END""",
            """CREATE TRIGGER IF NOT EXISTS trg_ob_articles_unique_upd BEFORE UPDATE OF art, header_id, model_id ON ob_articles
               WHEN NEW.model_id IS NOT NULL AND EXISTS (
                 SELECT 1 FROM ob_articles a JOIN ob_header h ON h.id=a.header_id
                 WHERE a.id<>NEW.id AND a.model_id=NEW.model_id AND UPPER(TRIM(a.art))=UPPER(TRIM(NEW.art))
                   AND h.eolr=(SELECT eolr FROM ob_header WHERE id=NEW.header_id))
               BEGIN SELECT RAISE(ABORT,'UNIQUE_DUP: Model+ART+EOLR 已存在'); END""",
            """CREATE TRIGGER IF NOT EXISTS trg_ob_header_unique_eolr BEFORE UPDATE OF eolr ON ob_header
               WHEN EXISTS (
                 SELECT 1 FROM ob_articles s JOIN ob_articles o
                   ON o.model_id=s.model_id AND UPPER(TRIM(o.art))=UPPER(TRIM(s.art)) AND o.header_id<>s.header_id
                 JOIN ob_header oh ON oh.id=o.header_id
                 WHERE s.header_id=NEW.id AND s.model_id IS NOT NULL AND oh.eolr=NEW.eolr)
               BEGIN SELECT RAISE(ABORT,'UNIQUE_DUP: Model+ART+EOLR 已存在'); END""",
        ],
        'down': [
            'DROP TRIGGER IF EXISTS trg_ob_header_unique_eolr',
            'DROP TRIGGER IF EXISTS trg_ob_articles_unique_upd',
            'DROP TRIGGER IF EXISTS trg_ob_articles_unique_ins',
        ],
    },
    {
        'id': 'M060',
        'desc': (
            '2026-10-12(規格書修正單_20261012_Model欄匯空值_規格缺1結案;Jim 15:07「原始資料 Model 欄是空的,你該匯入空值」):'
            '`model.model_key` 允許【空字串】(= Model 欄沒有值),且可以有很多筆空的;非空的仍然不得重複。'
            '做法:把 `model_key TEXT NOT NULL UNIQUE` 換成 `model_key TEXT NOT NULL` + 部分唯一索引 `uq_model_key_nonblank`(只管 model_key<>\'\')。'
            '走表重建(先驗零損失:列數相同 + 逐格指紋相同才 DROP;外鍵暫關,id 不變)。冪等。'
            '唯一值(Model + ART + EOLR)的 Model 是 model.id,不是 model_key,所以防呆觸發器 M059 不受影響。'
            '可回退:down 為空(放寬約束,回退會讓已有多筆空值的庫放不回去,不做)。'),
        'sql': [],
        'py': lambda conn, verbose=False: _m060_model_key_blank_ok(conn, verbose),
        'down': [],
    },
    {
        'id': 'M061',
        'desc': (
            '2026-10-13(規格書修正單_20261013_合併群組位移缺陷與群組per_EOLR 條 2;Jim 08:12「EOLR=60 與 120,同一鞋型內容均相同,但實際人數合併方式不同…'
            '切換時順序也變化…總流程數量不會變,但順序會變,這才是對的」):`model_ie_process_group` 加 `eolr` 欄——合併群的【成員】也改成每個 EOLR 各一份'
            '(人數表 `model_ie_group_headcount` 本來就每版一列)。'
            '做法:舊群(eolr=0,兩版共用)每一個拆成兩個:原 id 留給 120(它的 120 人數列原地不動),新建一個 60 的副本(同成員、同備註),'
            '把這個群的 60 人數列改掛到副本上。★工序本體 `model_ie_process.seq` 仍只存一份(C-511、CANON_EOLR=0),本 M 不碰;不新增任何 per-EOLR 的 seq 欄或第二份工序列。'
            '零損失斷言:群數 ×2、人數列總數不變、每個 EOLR 的(Model,版,段,分區,成員)集合與搬前逐筆相同、沒有人數列掛在 EOLR 不同的群上;不符 ⇒ 整個 M 回滾。冪等(只處理 eolr=0 的舊群)。'
            '可回退:down 為空(回退會丟掉兩版各自的群,不做)。'),
        'sql': [],
        'py': lambda conn, verbose=False: _m061_group_per_eolr(conn, verbose),
        'down': [],
    },
    {
        'id': 'M062',
        'desc': (
            '2026-10-17(工單_20261017_B線 第三項「現有歷史資料的來源欄要有明確處置(填入原帳號或標明不可考),不得留空白讓人誤判」;'
            '規格書修正單_20261006_agent角色 條 4):M055 回填來源欄時,找不到任何經手帳號的列會留空字串。'
            '本 M 只把【來源欄是空白】的舊列標成「不可考」,有值的一格不碰(人做的仍是帳號名、agent 做的仍是 agent)。'
            '冪等(只動空白列)。5140 庫實得:model_ie_process 8530 列全有值(系統導入)、ie_review 0 列 ⇒ 本 M 在該庫影響 0 列。'
            '可回退:down 為空(「不可考」與原本的空白對人而言同義,回退沒有意義)。'),
        'sql': [
            "UPDATE ie_review SET source='不可考' WHERE TRIM(COALESCE(source,''))=''",
            "UPDATE model_ie_process SET source='不可考' WHERE TRIM(COALESCE(source,''))=''",
        ],
        'down': [],
    },
    {
        'id': 'M063',
        'desc': (
            '2026-10-17(工單_20261017_編制表72格分批修正 第二批第 9 條;M2 v3 `b §⑮DS-04明細與確認視窗` A167 狀態 / C167「★下拉:未確認 / 已確認 / 已鎖定」):'
            'DS-04 每個版本加一欄 `status`(三態,預設「未確認」)。加欄不刪欄;只存狀態,★不改既有的月份鎖定(ds04_lock)行為 —— 規格沒寫三態各自觸發什麼。'
            '可回退:down 拿掉該欄。'),
        'sql': [
            "ALTER TABLE ds04_version ADD COLUMN status TEXT NOT NULL DEFAULT '未確認'",
        ],
        'down': [
            'ALTER TABLE ds04_version DROP COLUMN status',
        ],
    },
    {
        'id': 'M064',
        'desc': (
            '2026-10-17(工單_20261017_編制表72格分批修正 第三批第 10、11 條;M2 v3 `e1 §全檔`(定案_20261015 IE EOLR 欄)與 `b §②區塊B_鞋型明細` O 欄「上月實際人數」):'
            '① 新表 `bianzhi_row_eolr`:編制表明細每一列的 IE EOLR **手動切換值**(只收 60 / 120;沒有列 = 用預設,預設由該列 ART 在進度表的每小時產出算,≥120→120、<120→60)。'
            '鍵 = (month, lean, group_key),與編制格 bianzhi_group_manual 同一把鍵 —— EOLR 是列的屬性,不是線的屬性(e1 條 5),★不維護線別↔EOLR 對應。'
            '② `bianzhi_group_manual` 加欄 `last_actual`(上月實際人數,手填;NULL = 未填)。'
            '只加不改:舊表 lean_eolr_settings 原地保留不刪(只是編制表明細不再讀它)。可回退:down 拿掉新表與新欄。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS bianzhi_row_eolr (
                   month      TEXT NOT NULL,
                   lean       TEXT NOT NULL,
                   group_key  TEXT NOT NULL,
                   eolr       INTEGER NOT NULL CHECK (eolr IN (60, 120)),
                   updated_by TEXT,
                   updated_at TEXT,
                   PRIMARY KEY (month, lean, group_key)
               )''',
            'ALTER TABLE bianzhi_group_manual ADD COLUMN last_actual REAL',
        ],
        'down': [
            'DROP TABLE IF EXISTS bianzhi_row_eolr',
            'ALTER TABLE bianzhi_group_manual DROP COLUMN last_actual',
        ],
    },
    {
        'id': 'M065',
        'desc': (
            '2026-10-19(往來 008 / 009 / 010;2-10 第六節 條 7 改版、12-LC、13-LC):LC 成本表 —— 外部資料第二張表(條 7 改版:可多張,上傳格式與流程只有一套)。'
            '① `lc_cost`:一列 = 一個 Model + ART(**文字鍵,不掛 model.id**:12-LC 系統裡還沒有這個 Model 也照樣存,等 Model 建起來才接得上);'
            '欄 = 原檔 A~L(Update Outsole Tooling 存文字,保留前導零;八個數值欄存 REAL 完整精度,不四捨五入);不進版本、不受鎖定影響(條 16)。'
            '② `lc_import_log`:匯入記錄(誰 / 何時 / 檔名 / sha256 / 新增幾列 / 更新幾列 / 無變動幾列 / 本次未提供幾列 / 改了哪幾格;**上傳檔本體不存**,010 第四節)。'
            '③ `lc_import_pending`:上傳後、確認前的預覽暫存(存解析結果,不存檔案;確認後刪該筆)。'
            '加表不刪表、不動既有欄;可回退:`down` DROP 三張表。'),
        'sql': [
            '''CREATE TABLE IF NOT EXISTS lc_cost (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model TEXT NOT NULL,
                art TEXT NOT NULL,
                tooling TEXT, art_desc TEXT,
                total_lc REAL, bottom REAL, treatment REAL, ctb REAL,
                cut REAL, stitching REAL, stockfitting REAL, assembly REAL,
                created_at TEXT, created_by TEXT,
                updated_at TEXT, updated_by TEXT,
                UNIQUE (model, art))''',
            '''CREATE TABLE IF NOT EXISTS lc_import_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                actor TEXT NOT NULL DEFAULT '',
                actor_role TEXT NOT NULL DEFAULT '',
                filename TEXT NOT NULL DEFAULT '',
                sha256 TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL DEFAULT '',
                total_rows INTEGER NOT NULL DEFAULT 0,
                added_rows INTEGER NOT NULL DEFAULT 0,
                updated_rows INTEGER NOT NULL DEFAULT 0,
                unchanged_rows INTEGER NOT NULL DEFAULT 0,
                not_provided_rows INTEGER NOT NULL DEFAULT 0,
                changed_cells INTEGER NOT NULL DEFAULT 0,
                detail TEXT NOT NULL DEFAULT '')''',
            '''CREATE TABLE IF NOT EXISTS lc_import_pending (
                token TEXT PRIMARY KEY,
                actor TEXT NOT NULL DEFAULT '',
                filename TEXT NOT NULL DEFAULT '',
                sha256 TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                payload TEXT NOT NULL DEFAULT '')''',
        ],
        'down': [
            'DROP TABLE IF EXISTS lc_import_pending',
            'DROP TABLE IF EXISTS lc_import_log',
            'DROP TABLE IF EXISTS lc_cost',
        ],
    },
    {
        'id': 'M066',
        'desc': (
            '2026-12-12 Jim 鞋型資訊四欄硬鎖：`model_art_info.last_no`（楦号・手填）；'
            '颜色沿用 `color` 手填；底模模号＝LC `Update Outsole Tooling`（lc_cost.tooling）自動；'
            'IE編號＝Model+ART+EOLR+版本號自動（不存欄）。可回退：DROP COLUMN last_no。'),
        'sql': [
            'ALTER TABLE model_art_info ADD COLUMN last_no TEXT',
        ],
        'down': [
            # SQLite <3.35 無 DROP COLUMN；重建縮回舊欄集
            '''CREATE TABLE model_art_info__m066 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_id INTEGER NOT NULL REFERENCES model(id) ON DELETE CASCADE,
                art TEXT NOT NULL,
                season TEXT, material TEXT, category TEXT, color TEXT,
                mid_size TEXT, outsole_size TEXT,
                hc_cs REAL, hc_assembly REAL, hc_stf REAL,
                labor_count TEXT,
                updated_at TEXT, updated_by TEXT,
                UNIQUE (model_id, art))''',
            '''INSERT INTO model_art_info__m066
                (id, model_id, art, season, material, category, color, mid_size, outsole_size,
                 hc_cs, hc_assembly, hc_stf, labor_count, updated_at, updated_by)
               SELECT id, model_id, art, season, material, category, color, mid_size, outsole_size,
                      hc_cs, hc_assembly, hc_stf, labor_count, updated_at, updated_by
                 FROM model_art_info''',
            'DROP TABLE model_art_info',
            'ALTER TABLE model_art_info__m066 RENAME TO model_art_info',
        ],
    },
]

# ── R12-D1／D2：表重建（補 FK/UNIQUE）與 migration 回退 ────────────────────────
#
# ★為什麼非得「重建」不可：SQLite **沒有** `ALTER TABLE ADD FOREIGN KEY`。
#   要讓一張既有表長出外鍵，官方唯一做法就是「建新表 → 搬資料 → 換名」。
#
# ★為什麼沒有動 FORBIDDEN 那道守衛（R17／D-32）：`_check_safe()` 管的是 `m['sql']` 裡的
#   **手寫 SQL 字串**，那道守衛一個字都沒改，仍然照舊套用在每一條 sql 上。
#   本函式是另一條**有前置零損失斷言**的路徑：搬完先驗「列數相同 **且** 逐格 sha256 指紋
#   逐位元相同」，不相同就 raise，而且**舊表原地不動**（DROP 在斷言之後才發生）。
#   門檻沒有降低——降低門檻的做法是「把 DROP TABLE 從 FORBIDDEN 拿掉」，本檔沒有那麼做。
#
# ★為什麼搬運期間 `foreign_keys=OFF`：129 現場**已經有 180 筆孤兒列**
#   （實得：ie_process 58／allocation_item 116／ie_stage 2／ie_assignments 2／ie_edit_log 2，
#   全部源自 header 42、85 —— 根因見 `database.delete_ob_record()`，D-R12-01）。
#   R2「只加不改」要求這些列**原樣保留**（刪掉＝抹掉證據、對不回帳、也回不去）。
#   SQLite 對既有列**不回溯檢查**外鍵，所以 FK 只約束**此後的寫入**——這正是要的行為：
#   **舊的孤兒留著當證據，新的孤兒寫不進來。**
#
# ★為什麼 `legacy_alter_table=ON`：現代 SQLite 的 `ALTER TABLE ... RENAME TO` 會順手改寫
#   **別張表 DDL 裡對本表的參照**。重建期間那是錯的行為（暫存表沒有人參照它），
#   而且會安靜地改到不相干的表。關掉它，換名就只是換名。

_REBUILD_TMP = '__r12_rebuild_'


def _table_ddl(conn, table):
    r = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return r[0] if r else None


def _table_fingerprint(conn, table):
    """(列數, 逐格 sha256) —— 零損失斷言用。

    ★為什麼不只比列數（R2）：**列數相等可能是兩邊互相抵消**。
      指紋逐列逐格文字化後雜湊，任何一格變了都會變。
    """
    import hashlib
    cols = [r[1] for r in conn.execute('PRAGMA table_info("%s")' % table)]
    h = hashlib.sha256()
    h.update(('|'.join(cols) + '\n').encode('utf-8'))
    n = 0
    q = 'SELECT %s FROM "%s" ORDER BY rowid' % (
        ','.join('"%s"' % c for c in cols), table)
    for row in conn.execute(q):
        h.update(repr(tuple(row)).encode('utf-8'))
        h.update(b'\x1e')
        n += 1
    return n, h.hexdigest()


def _split_ddl(ddl, table):
    """把 `CREATE TABLE x (...)` 拆成 (欄位/約束區塊內文, 尾巴)。找不到就 raise。"""
    m = re.match(r'^\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?("?)(.+?)\1\s*\(',
                 ddl, re.IGNORECASE | re.DOTALL)
    if not m:
        raise ValueError('無法解析 %s 的 CREATE TABLE：%r' % (table, ddl[:120]))
    body = ddl[m.end():]
    i = body.rindex(')')
    return body[:i], body[i:]


def _norm(s):
    return re.sub(r'\s+', ' ', s).strip().rstrip(',').lower()


def rebuild_table(conn, table, add=(), remove=(), verbose=False):
    """把 `table` 重建成帶 `add` 這些表級約束的版本（並移除 `remove` 那些）。

    回傳 True ＝ 真的重建了；False ＝ 無事可做（表不存在／約束已是想要的樣子）。
    ★冪等：已經有的約束不會重複加，全部都已到位就直接 no-op（重跑安全）。
    """
    ddl = _table_ddl(conn, table)
    if ddl is None:
        return False

    body, tail = _split_ddl(ddl, table)
    have = {_norm(x) for x in body.split('\n')}
    have_flat = _norm(body)

    add_need = [c for c in add if _norm(c) not in have and _norm(c) not in have_flat]
    rm_need = [c for c in remove if _norm(c) in have or _norm(c) in have_flat]
    if not add_need and not rm_need:
        return False

    new_body = body
    for c in rm_need:
        # 逐行剔除（連同它前面那個逗號），比整段字串取代安全
        lines = [ln for ln in new_body.split('\n') if _norm(ln) != _norm(c)]
        if len(lines) != len(new_body.split('\n')):
            new_body = '\n'.join(lines)
        else:
            new_body = re.sub(r',\s*' + re.escape(c.strip()), '', new_body,
                              flags=re.IGNORECASE)
    new_body = new_body.rstrip().rstrip(',')
    if add_need:
        new_body += ',\n    ' + ',\n    '.join(add_need) + '\n'

    tmp = _REBUILD_TMP + table
    idx = [r[0] for r in conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name=? "
        "AND sql IS NOT NULL", (table,))]

    conn.commit()
    prev_fk = conn.execute('PRAGMA foreign_keys').fetchone()[0]
    conn.execute('PRAGMA foreign_keys=OFF')
    conn.execute('PRAGMA legacy_alter_table=ON')
    try:
        conn.execute('DROP TABLE IF EXISTS "%s"' % tmp)          # 前一次中斷的殘留
        conn.execute('CREATE TABLE "%s" (%s%s' % (tmp, new_body, tail))
        conn.execute('INSERT INTO "%s" SELECT * FROM "%s"' % (tmp, table))

        n_old, fp_old = _table_fingerprint(conn, table)
        n_new, fp_new = _table_fingerprint(conn, tmp)
        if n_old != n_new or fp_old != fp_new:
            # ★零損失斷言失敗 → 舊表**還在原地**，這裡直接放棄，不刪任何東西
            conn.execute('DROP TABLE IF EXISTS "%s"' % tmp)
            conn.commit()
            raise RuntimeError(
                '[rebuild:%s] 零損失斷言失敗：列數 %d→%d、指紋 %s→%s（舊表未動，已放棄重建）'
                % (table, n_old, n_new, fp_old[:16], fp_new[:16]))

        conn.execute('DROP TABLE "%s"' % table)
        conn.execute('ALTER TABLE "%s" RENAME TO "%s"' % (tmp, table))
        for s in idx:
            conn.execute(s)                                       # DROP TABLE 會連索引一起帶走
        conn.commit()
    finally:
        conn.execute('PRAGMA legacy_alter_table=OFF')
        conn.execute('PRAGMA foreign_keys=%s' % ('ON' if prev_fk else 'OFF'))

    n_after, fp_after = _table_fingerprint(conn, table)
    if n_after != n_old or fp_after != fp_old:
        raise RuntimeError(
            '[rebuild:%s] 換名後指紋對不上：%d/%s vs %d/%s'
            % (table, n_after, fp_after[:16], n_old, fp_old[:16]))
    if verbose:
        print('[migrate]   rebuild %s：%d 列，指紋 %s 不變；+%d 約束 -%d 約束'
              % (table, n_after, fp_after[:16], len(add_need), len(rm_need)))
    return True


def _m060_model_key_blank_ok(conn, verbose=False):
    """M060:model_key 拿掉【欄位層級 UNIQUE】,改成部分唯一索引(只管非空的);空字串 = 沒有值,可以很多筆。"""
    ddl = _table_ddl(conn, 'model')
    if ddl is None:
        return False
    new = re.sub(r'(model_key\s+TEXT\s+NOT\s+NULL)\s+UNIQUE', r'\1', ddl, flags=re.I)
    rebuilt = False
    if new != ddl:
        tmp = _REBUILD_TMP + 'model'
        idx = [r[0] for r in conn.execute("SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='model' AND sql IS NOT NULL")]
        conn.commit()
        prev_fk = conn.execute('PRAGMA foreign_keys').fetchone()[0]
        conn.execute('PRAGMA foreign_keys=OFF')
        conn.execute('PRAGMA legacy_alter_table=ON')
        try:
            conn.execute('DROP TABLE IF EXISTS "%s"' % tmp)
            conn.execute(re.sub(r'CREATE\s+TABLE\s+"?model"?', 'CREATE TABLE "%s"' % tmp, new, count=1, flags=re.I))
            conn.execute('INSERT INTO "%s" SELECT * FROM "model"' % tmp)
            n_old, fp_old = _table_fingerprint(conn, 'model')
            n_new, fp_new = _table_fingerprint(conn, tmp)
            if n_old != n_new or fp_old != fp_new:
                conn.execute('DROP TABLE IF EXISTS "%s"' % tmp)
                conn.commit()
                raise RuntimeError('[M060] 零損失斷言失敗:列數 %d→%d、指紋 %s→%s(舊表未動)' % (n_old, n_new, fp_old[:16], fp_new[:16]))
            conn.execute('DROP TABLE "model"')
            conn.execute('ALTER TABLE "%s" RENAME TO "model"' % tmp)
            for x in idx:
                conn.execute(x)
            conn.commit()
            n_after, fp_after = _table_fingerprint(conn, 'model')
            if n_after != n_old or fp_after != fp_old:
                raise RuntimeError('[M060] 換名後指紋對不上')
            rebuilt = True
        finally:
            conn.execute('PRAGMA legacy_alter_table=OFF')
            conn.execute('PRAGMA foreign_keys=%s' % ('ON' if prev_fk else 'OFF'))
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_model_key_nonblank ON model(model_key) WHERE model_key <> ''")
    conn.commit()
    if verbose:
        print('[migrate]   M060 model_key:%s;部分唯一索引 uq_model_key_nonblank 已在' % ('已重建(拿掉欄位層級 UNIQUE)' if rebuilt else '本來就沒有欄位層級 UNIQUE'))
    return rebuilt


def _m061_group_per_eolr(conn, verbose=False):
    """M061:合併群組成員 per EOLR(見上面 desc)。回搬了幾個舊群。"""
    import collections
    cols = [r[1] for r in conn.execute('PRAGMA table_info(model_ie_process_group)')]
    if not cols:
        return 0                                    # 舊庫沒有 M039 那兩張表:沒事可做
    if 'eolr' not in cols:
        conn.execute('ALTER TABLE model_ie_process_group ADD COLUMN eolr INTEGER NOT NULL DEFAULT 0')
    legacy = [dict(zip(('id', 'model_id', 'stage_id', 'segment', 'zone', 'seqs', 'note', 'created_by', 'created_at'), r)) for r in conn.execute(
        'SELECT id, model_id, stage_id, segment, zone, seqs, note, created_by, created_at FROM model_ie_process_group WHERE eolr=0 ORDER BY id')]
    moved = 0
    if legacy:
        n_hc0 = conn.execute('SELECT COUNT(*) FROM model_ie_group_headcount').fetchone()[0]
        odd = conn.execute('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id '
                           'WHERE g.eolr=0 AND h.eolr NOT IN (60,120)').fetchone()[0]
        if odd:
            raise RuntimeError('[M061] 人數表裡有 %d 列的 EOLR 不是 60/120,不敢自己決定掛到哪一版——停手' % odd)
        sig0 = collections.Counter((g['model_id'], g['stage_id'], g['segment'], g['zone'], g['seqs']) for g in legacy)
        hc0 = collections.Counter(r[0] for r in conn.execute(
            'SELECT h.eolr FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.eolr=0'))
        for g in legacy:
            conn.execute('UPDATE model_ie_process_group SET eolr=120 WHERE id=?', (g['id'],))
            cur = conn.execute('INSERT INTO model_ie_process_group (model_id, stage_id, segment, zone, seqs, note, created_by, created_at, eolr) '
                               'VALUES (?,?,?,?,?,?,?,?,60)',
                               (g['model_id'], g['stage_id'], g['segment'], g['zone'], g['seqs'], g['note'], g['created_by'], g['created_at']))
            conn.execute('UPDATE model_ie_group_headcount SET group_id=? WHERE group_id=? AND eolr=60', (cur.lastrowid, g['id']))
            moved += 1
        # ── 零損失斷言 ──
        n_grp1 = conn.execute('SELECT COUNT(*) FROM model_ie_process_group WHERE eolr IN (60,120)').fetchone()[0]
        n_hc1 = conn.execute('SELECT COUNT(*) FROM model_ie_group_headcount').fetchone()[0]
        mism = conn.execute('SELECT COUNT(*) FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id=h.group_id WHERE h.eolr<>g.eolr').fetchone()[0]
        ok = (n_hc1 == n_hc0 and mism == 0)
        for e in (60, 120):
            sig1 = collections.Counter((r[0], r[1], r[2], r[3], r[4]) for r in conn.execute(
                'SELECT model_id, stage_id, segment, zone, seqs FROM model_ie_process_group WHERE eolr=?', (e,)))
            ok = ok and (sig1 - sig0 == collections.Counter() and sig0 - sig1 == collections.Counter())
            hc1 = conn.execute('SELECT COUNT(*) FROM model_ie_group_headcount WHERE eolr=?', (e,)).fetchone()[0]
            ok = ok and hc1 == hc0.get(e, 0)
        ok = ok and n_grp1 >= 2 * len(legacy)
        if not ok:
            conn.rollback()
            raise RuntimeError('[M061] 零損失斷言失敗:群 %d→%d(應 ×2)、人數列 %d→%d、EOLR 不符 %d——已回滾' % (len(legacy), n_grp1, n_hc0, n_hc1, mism))
    conn.execute('CREATE INDEX IF NOT EXISTS idx_mipg_scope_eolr ON model_ie_process_group(model_id, stage_id, segment, zone, eolr)')
    conn.commit()
    if verbose:
        print('[migrate]   M061 合併群 per EOLR:舊群 %d 個 → 兩版各一(共 %d 個)' % (moved, moved * 2))
    return moved


def _ensure_migration_table(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS schema_migrations (
        id         TEXT PRIMARY KEY,
        applied_at TEXT NOT NULL
    )''')
    conn.commit()

def _applied(conn, mid):
    r = conn.execute('SELECT id FROM schema_migrations WHERE id=?', (mid,)).fetchone()
    return r is not None

def _backup():
    if not os.path.exists(DB):
        return
    os.makedirs(BACKUP, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    dest  = os.path.join(BACKUP, f'pre_migrate_{stamp}.db')
    shutil.copy2(DB, dest)
    print(f'[migrate] Backup: {dest}')

def apply_all(conn, verbose=False):
    """把 MIGRATIONS 套到既有連線上；回傳是否有套用任何一支。

    ★為什麼要有這支（而不是只有 run()）：
      新建 DB 走的是 database.init_db()（schema.sql + 自我修復），**完全沒經過 MIGRATIONS**，
      而開機守門的期望 schema ＝ schema.sql ＋ MIGRATIONS。兩條路不交會 →
      全新安裝的 DB 一開機就被自己的守門擋掉（實測：缺 ob_header.lean、ie_review.reviewer → exit 3）。
      解法不是把每支遷移「順便也抄一份到 schema.sql」——那正是兩條血脈分歧的老毛病，
      下一支遷移又會再犯。解法是讓建庫流程**呼叫同一份 MIGRATIONS**，只留一個真相來源。

    不做備份、不自己開檔：呼叫端（init_db）已經握著這個 conn 和它的交易。
    """
    _ensure_migration_table(conn)
    applied_any = False
    for m in MIGRATIONS:
        mid = m['id']
        if _applied(conn, mid):
            if verbose:
                print(f'[migrate] {mid} already applied — skip')
            continue
        if verbose:
            print(f'[migrate] Applying {mid}: {m["desc"]}')
        deferred = False
        for sql in m['sql']:
            _check_safe(sql)
            try:
                conn.execute(sql)
            except Exception as e:
                msg = str(e).lower()
                if 'duplicate column' in msg or 'already exists' in msg:
                    if verbose:
                        print('[migrate]   (already exists, skipping)')
                elif 'no such table' in msg:
                    # ie_process / ie_stage 這些不是 schema.sql 建的，是匯入時才建 →
                    # 全新 DB 還沒有它們，這支遷移現在無事可做。
                    # ★不可標記成 applied：標了就永遠不會再跑，等匯入把表建出來時
                    #   這支遷移已經「假裝做完了」，欄位永遠缺著。留 pending 讓它下次開機自己補上
                    #   （init_db 每次開機都會呼叫 apply_all，故會自我痊癒）。
                    deferred = True
                    if verbose:
                        print(f'[migrate]   (表還不存在，延後到該表建出來後再跑: {e})')
                else:
                    raise
        # ── 表重建（補 FK/UNIQUE）：sql 之後才跑，因為前面的 sql 可能才剛把表建出來 ──
        # ★2026-08-13（M038）：項目可以是 `(表, [要加的約束])` **或**
        #   `(表, [要加的], [要移除的])`。原本只支援「加」，而 M038 要做的是
        #   **換掉**一個既有的 `UNIQUE` —— 舊的 `UNIQUE(model_id,eolr,segment,zone,seq)`
        #   會讓「同一個位置的兩個版本」互相排斥，版本維根本放不進去。
        #   `rebuild_table()` 本來就有 `remove=` 參數（且它是**先驗零損失再 DROP**：
        #   列數相同 ＋ 逐格 sha256 相同才繼續），這裡只是把它接到 migration 宣告上。
        #   ★向下相容：既有的 2-tuple 一個字都不用改。
        # ★★C-510(2026-08-18):★支援 `py` —— ★需要【逐列判斷】的資料遷移。
        #   ★為什麼要加這個口:M042 要把「一道兩列」併成「一道一列」,
        #     ★而挑哪一列當本尊、兩版源頭欄不一致時記哪幾格,★用純 SQL 寫得出來但沒有人讀得懂,
        #     ★而讀不懂的遷移在出事的那一天沒有人敢回退。
        #   ★`py` 拿到的是【同一條連線、同一個交易】,與 `sql` 完全同一條路。
        if m.get('py') and not deferred:
            try:
                m['py'](conn, verbose)
            except Exception as e:
                msg = str(e).lower()
                if 'no such table' in msg:
                    deferred = True
                    if verbose:
                        print('[migrate]   (表還不存在，延後: %s)' % e)
                else:
                    raise
        for item in m.get('rebuild', []):
            tbl, add_clauses = item[0], item[1]
            rm_clauses = item[2] if len(item) > 2 else ()
            if _table_ddl(conn, tbl) is None:
                # 與上面 'no such table' 同一個道理：表還沒出生 → 這支保持 pending，
                # **不可標記 applied**（標了就永遠不會再跑，約束永遠缺著）。
                deferred = True
                if verbose:
                    print(f'[migrate]   (rebuild 目標 {tbl} 還不存在，延後)')
                break
            rebuild_table(conn, tbl, add=add_clauses, remove=rm_clauses,
                          verbose=verbose)

        if deferred:
            conn.commit()
            if verbose:
                print(f'[migrate] {mid} deferred — 保持 pending，待相依的表存在後自動重跑。')
            continue
        conn.execute(
            'INSERT OR IGNORE INTO schema_migrations (id, applied_at) VALUES (?,?)',
            (mid, datetime.now().isoformat())
        )
        conn.commit()
        applied_any = True
        if verbose:
            print(f'[migrate] {mid} done.')
    return applied_any


# ── R12-D2：migration 回退（down）────────────────────────────────────────────────
#
# ★先前**完全沒有這個東西**（實查：只有 `_applied`／`apply_all`／`_ensure_migration_table`；
#   `rollback_cutting_x10.py` 是一支特定資料修復腳本，不是 migration 級回退）。
#   ∴「可前進可回退」在本專案先前只有前進那一半。
#
# ★設計上的三個「不」，每一個都是為了擋一種安靜的壞法：
#   ① **只准回退最後一支已套用的**。migration 是有序的；跳號回退會讓夾在中間的那幾支
#      站在一個它們沒見過的 schema 上——那種壞法不會報錯，只會算錯。
#   ② **沒有 `down` 的一律明講拒絕**，不做「沒事可做 ＝ 成功」。
#      靜默成功會讓呼叫端以為退回去了，而 schema 其實原封不動。
#   ③ **回退前一定先備份**（走既有 `_backup()`，不另外造一套）。
#      回退本身也是寫入，也需要能回頭。

def applied_ids(conn):
    """已套用的 migration id，依套用順序（＝ MIGRATIONS 的宣告順序）。"""
    _ensure_migration_table(conn)
    done = {r[0] for r in conn.execute('SELECT id FROM schema_migrations')}
    return [m['id'] for m in MIGRATIONS if m['id'] in done]


def rollback_one(conn, mid=None, verbose=False):
    """回退最後一支已套用的 migration。回傳 (ok: bool, msg: str)。

    `mid` 給了就必須**正好是**最後一支，否則拒絕（見上面 ①）。
    """
    done = applied_ids(conn)
    if not done:
        return False, '沒有任何已套用的 migration 可回退'
    last = done[-1]
    if mid is not None and mid != last:
        return False, ('拒絕：只能回退最後一支已套用的（＝%s），指名的是 %s。'
                       '要退到更早的版本請用備份還原（restore.py）。' % (last, mid))

    m = next((x for x in MIGRATIONS if x['id'] == last), None)
    if m is None:
        return False, '%s 不在 MIGRATIONS 裡（帳與碼不同步）' % last
    down = m.get('down')
    rb = m.get('rebuild')
    if not down and not rb:
        return False, ('%s 沒有宣告 down，無法回退。'
                       '（此為據實回報，不是「回退成功但沒事做」。'
                       '這支要退回去只能走備份還原：restore.py）' % last)

    if verbose:
        print('[migrate] rollback %s: %s' % (last, m['desc'][:60]))
    # 先把重建過的表退回沒有那些約束的樣子（rebuild 的天然反向）
    # ★M038 起項目可能是 3-tuple `(表, 加, 移除)`：回退時方向對調 ——
    #   把當初「加」的拿掉、把當初「移除」的**放回去**。少了後半段，
    #   回退會留下一張既沒有新 UNIQUE、也沒有舊 UNIQUE 的表 ——
    #   那比不回退更糟（它看起來成功了，而唯一性從此無人把關）。
    for item in (rb or []):
        tbl, add_clauses = item[0], item[1]
        rm_clauses = item[2] if len(item) > 2 else ()
        rebuild_table(conn, tbl, add=rm_clauses, remove=add_clauses,
                      verbose=verbose)
    for sql in (down or []):
        _check_safe(sql)
        conn.execute(sql)
    conn.execute('DELETE FROM schema_migrations WHERE id=?', (last,))
    conn.commit()
    return True, '%s 已回退' % last


def run():
    if not os.path.exists(DB):
        print(f'[migrate] DB not found: {DB}')
        return
    _backup()
    conn = sqlite3.connect(DB)
    try:
        applied_any = apply_all(conn, verbose=True)
    finally:
        conn.close()
    if not applied_any:
        print('[migrate] All migrations already applied. DB is up to date.')


def run_rollback(mid=None):
    if not os.path.exists(DB):
        print(f'[migrate] DB not found: {DB}')
        return 2
    _backup()                      # 回退也是寫入，也要能回頭
    conn = sqlite3.connect(DB)
    try:
        ok, msg = rollback_one(conn, mid, verbose=True)
    finally:
        conn.close()
    print('[migrate] %s%s' % ('' if ok else '拒絕：', msg))
    return 0 if ok else 1


if __name__ == '__main__':
    import sys as _sys
    if len(_sys.argv) > 1 and _sys.argv[1] == '--rollback':
        _sys.exit(run_rollback(_sys.argv[2] if len(_sys.argv) > 2 else None))
    run()
