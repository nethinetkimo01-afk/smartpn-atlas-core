import sqlite3
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

DB_PATH = os.environ.get('ATLAS_DB') or os.path.join(os.path.dirname(__file__), 'data', 'atlas.db')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), 'schema.sql')

DEFAULT_LOOKUP = {
    'mui giày':'鞋头','đầu mũi':'鞋头','thân giày':'鞋面','lưỡi gà':'舌片',
    'hậu giày':'后跟片','hậu trong':'内跟片','lót mũi':'头内衬','lót hậu':'跟内衬',
    'lót lưỡi':'舌内衬','cổ giày':'鞋领','viền cổ':'领口绑带','đệm cổ':'领口衬垫',
    'lót cổ':'领内衬','dây giày':'鞋带','vải lót':'内衬布','đế trong':'内底',
    'lót trong':'内里','đế ngoài':'外底','đế giữa':'中底','tăng cường':'加强片',
    'miếng đệm':'衬垫','phần gót':'后跟部分','phần mũi':'前端部分',
    'da thật':'真皮','da tổng hợp':'合成皮','vải mesh':'网布','cao su':'橡胶',
    'xốp':'泡棉',
}

def now_iso():
    return datetime.now(timezone.utc).isoformat()


# ── F-077 鞋名拆解（顯示與新結構歸屬層；**不改寫原始資料，可逆**）─────────────────
#
# 病（129 現場實得，不是推論）：`ob_header.model_name` 被舊系統寫成
#   「<鞋名> Target Output: 480 Prs / 8H (120 Prs / H」——而且**欄位硬截在 50 字元**。
#   實得：199 筆裡 **194 筆含 Target Output**、**195 筆長度剛好 50**、**177 筆括號未閉合**。
#   後果三個：①鞋名不是鞋名 ②同一鞋型因 60/120 被當成兩個鞋名 ③欄位被截斷。
#
# ★**EOLR 一律取 `ob_header.eolr` 欄，不從名字裡的數字取**（這條是實得逼出來的）：
#   124 筆名字裡有「(N Prs」可比對，其中 **21 筆與 `eolr` 欄矛盾**
#   （11 筆名字寫 60 而欄位是 120；10 筆反過來）。
#   **名字裡的數字是舊系統寫壞的殘留，不是資料來源。**
#
# ★**可逆**：本函式是**純函式**，只回傳拆解結果；`ob_header.model_name` **一個字都不動**。
#   清理後的顯示名落在 `ie_version.display_name`（M016 就是為這件事建的表，
#   它的 desc 原文：「model_name 是匯入來源的原文…改掉它＝把來源證據抹掉」）。
#   要退回原狀 ＝ 清空 `ie_version`，原文一直都在。

_TARGET_OUTPUT_RX = re.compile(r'\s*target\s*output', re.IGNORECASE)
_DIRTY_LEFTOVER_RX = re.compile(r'\bprs\b|\b8\s*h\b|\(\s*\d+\s*$', re.IGNORECASE)
MODEL_NAME_MAXLEN = 50          # 實得：195/199 筆長度剛好 50 ＝ 來源欄寬截斷


def split_shoe_name(raw):
    """把 129 的鞋名原文拆成 `{display_name, tail, clean, reasons}`。**純函式，不碰 DB。**

    回傳：
      `display_name` 清理後的鞋名（＝ Target Output **之前**的部分）
      `tail`         被切掉的尾巴（留著當證據，證明可逆）
      `clean`        這一筆拆得乾不乾淨
      `reasons`      **拆不乾淨的理由清單**（機械判準，逐條；不猜）

    ★注意本函式**不回傳 EOLR**——EOLR 只認 `ob_header.eolr` 欄（見上面註解）。
      提供「名字裡寫的數字」只是為了**對帳與回報**，見 `name_eolr_hint()`。
    """
    s = (raw or '')
    m = _TARGET_OUTPUT_RX.search(s)
    if m:
        head, tail = s[:m.start()], s[m.start():]
    else:
        head, tail = s, ''
    disp = head.strip().rstrip('·-—:：,，').strip()

    reasons = []
    if not m and len(s) >= MODEL_NAME_MAXLEN:
        # 沒找到 Target Output，而且長度剛好頂到欄寬 → 名字段本身可能就被截掉了
        reasons.append('無 Target Output 且長度已達欄寬上限 %d，疑似鞋名段即被截斷'
                       % MODEL_NAME_MAXLEN)
    if not disp:
        reasons.append('拆完是空字串')
    elif len(disp) <= 3:
        reasons.append('拆完只剩 %d 個字元，短到無法判斷是不是完整鞋名' % len(disp))
    if _DIRTY_LEFTOVER_RX.search(disp):
        reasons.append('拆完仍殘留產量字樣（Prs／8H／未閉合括號）')
    return {'display_name': disp, 'tail': tail, 'clean': not reasons,
            'reasons': reasons, 'raw_len': len(s)}


def name_eolr_hint(raw):
    """名字裡「(N Prs」的 N。**只供對帳與回報，永遠不當 EOLR 來源。**"""
    m = re.search(r'\((\d+)\s*Prs', raw or '', re.IGNORECASE)
    return int(m.group(1)) if m else None


def backfill_ie_version(conn, user='system:F-077', overwrite=False):
    """把拆解結果寫進 `ie_version`（顯示層）。**`ob_header` 零觸碰。**

    冪等：預設**只補沒有的**（`overwrite=False`）——已經有人手動改過顯示名的不覆蓋。
    回傳 `{'scanned', 'written', 'skipped_existing', 'unclean': [...]}`；
    `unclean` 是**拆不乾淨的清單**（header_id ＋ 理由），**不猜、不硬拆**。
    """
    have = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='ie_version'")}
    if not have:
        return {'ok': False, 'error': 'ie_version 表不存在（M016 未套用）'}
    existing = {r[0] for r in conn.execute('SELECT header_id FROM ie_version')}
    scanned = written = skipped = 0
    unclean = []
    ts = now_iso()
    for r in conn.execute('SELECT id, model_name, eolr FROM ob_header ORDER BY id'):
        scanned += 1
        info = split_shoe_name(r[1])
        if not info['clean']:
            unclean.append({'header_id': r[0], 'eolr': r[2],
                            'raw_len': info['raw_len'],
                            'display_name': info['display_name'],
                            'reasons': info['reasons']})
        if r[0] in existing and not overwrite:
            skipped += 1
            continue
        # ★中樞 2026-08-05 裁定：**拆不乾淨的一律保留原文為 display_name、標 needs_review=1**，
        #   畫面上以徽章「待確認」呈現，讓 manager 自己處置。
        #   **不得自動猜測、不得靜默截斷** —— 寫拆到一半的結果就是靜默截斷。
        #   ★「這是資料品質問題不是程式問題；系統的責任是【標示出來】不是【猜對】。」
        if info['clean']:
            disp, nr, reason = info['display_name'], 0, None
        else:
            disp, nr, reason = (r[1] or ''), 1, '；'.join(info['reasons'])
        conn.execute(
            'INSERT INTO ie_version (header_id, display_name, source_name, cleaned_by,'
            ' updated_at, needs_review, review_reason) VALUES (?,?,?,?,?,?,?)'
            ' ON CONFLICT(header_id) DO UPDATE SET'
            ' display_name=excluded.display_name, source_name=excluded.source_name,'
            ' cleaned_by=excluded.cleaned_by, updated_at=excluded.updated_at,'
            ' needs_review=excluded.needs_review, review_reason=excluded.review_reason',
            (r[0], disp, r[1], user, ts, nr, reason))
        written += 1
    conn.commit()
    return {'ok': True, 'scanned': scanned, 'written': written,
            'skipped_existing': skipped, 'unclean': unclean,
            'needs_review': len(unclean)}


def display_shoe_name(conn, header_id, raw_fallback=None):
    """顯示層要用的鞋名：**先讀 `ie_version`，沒有才當場拆**（不落庫）。

    ★為什麼要有 fallback：`ie_version` 還沒 backfill 的庫（例如剛升級的現場）
      不能因此在畫面上顯示原文那串含 Target Output 的東西。
    """
    return shoe_name_info(conn, header_id, raw_fallback)['display_name']


def shoe_name_info(conn, header_id, raw_fallback=None):
    """顯示層要的完整資訊：`{display_name, needs_review, review_reason}`。

    ★`needs_review` 要一路帶到畫面（F-077 裁定：徽章「待確認」）——
      **只回名字，畫面就沒有東西可以標**，而「標示出來」正是系統在這件事上的全部責任。
    """
    cols = {r[1] for r in conn.execute('PRAGMA table_info(ie_version)')}
    sel = 'display_name' + (', needs_review, review_reason'
                            if 'needs_review' in cols else '')
    r = conn.execute('SELECT %s FROM ie_version WHERE header_id=?' % sel,
                     (header_id,)).fetchone()
    if r and (r[0] or '').strip():
        return {'display_name': r[0],
                'needs_review': int(r[1]) if len(r) > 1 and r[1] is not None else 0,
                'review_reason': (r[2] if len(r) > 2 else None)}
    if raw_fallback is None:
        h = conn.execute('SELECT model_name FROM ob_header WHERE id=?',
                         (header_id,)).fetchone()
        raw_fallback = h[0] if h else ''
    info = split_shoe_name(raw_fallback)
    # 尚未 backfill 的庫：當場拆，但**拆不乾淨的一樣要標**，口徑與 backfill 完全一致
    if info['clean']:
        return {'display_name': info['display_name'] or (raw_fallback or ''),
                'needs_review': 0, 'review_reason': None}
    return {'display_name': raw_fallback or '', 'needs_review': 1,
            'review_reason': '；'.join(info['reasons'])}

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA journal_mode = WAL')
    # WAL 下 NORMAL 只在 checkpoint 時 fsync：斷電最多丟最後幾筆交易，不會壞庫（FULL 才是每筆 fsync）。
    # 匯入 50 萬列時 FULL 會慢一個量級，NORMAL 是 WAL 的標準搭配。
    conn.execute('PRAGMA synchronous = NORMAL')
    # waitress 多線程後寫入並發升高，等鎖 15s 再放棄，避免 'database is locked'
    # （中樞規格寫 5000；此處保留既有 15000 — 更寬鬆的等待只會更不容易撞檔，不會更差）
    conn.execute('PRAGMA busy_timeout = 15000')
    return conn

def get_ro_conn(path=None):
    """唯讀連線（PRAGMA query_only + mode=ro）——中樞看 ME129 最新資料用，防誤改。
    雙保險：URI mode=ro 讓 SQLite 拒絕任何寫入；query_only 讓誤下的寫入語句當場報錯。"""
    p = path or DB_PATH
    uri = 'file:' + p.replace('\\', '/').replace('?', '%3f').replace('#', '%23') + '?mode=ro'
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA query_only = ON')
    conn.execute('PRAGMA busy_timeout = 5000')
    return conn


def get_setting(key, default=None):
    conn = get_conn()
    try:
        r = conn.execute('SELECT value FROM app_settings WHERE key=?', (key,)).fetchone()
        return r['value'] if r else default
    finally:
        conn.close()


def set_setting(key, value, user=''):
    conn = get_conn()
    try:
        with conn:
            conn.execute(
                'INSERT INTO app_settings(key,value,updated_at,updated_by) VALUES(?,?,?,?) '
                'ON CONFLICT(key) DO UPDATE SET value=excluded.value, '
                'updated_at=excluded.updated_at, updated_by=excluded.updated_by',
                (key, '' if value is None else str(value), now_iso(), user))
    finally:
        conn.close()


def all_settings(prefix=''):
    conn = get_conn()
    try:
        rows = conn.execute('SELECT key,value FROM app_settings WHERE key LIKE ?',
                            (prefix + '%',)).fetchall()
        return {r['key']: r['value'] for r in rows}
    finally:
        conn.close()


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    _existed = os.path.exists(DB_PATH)
    conn = get_conn()   # 注意：這行會把檔案建出來，所以 _existed 必須在它之前算
    # 「全新的 DB」＝檔案本來不存在，或存在但一張使用者表都沒有（建到一半/空殼）。
    # 只有全新 DB 才會在本函式最後套用 MIGRATIONS（原因見該處註解）。
    _is_new = True
    if _existed:
        _is_new = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0] == 0
    with open(SCHEMA_PATH, encoding='utf-8') as f:
        conn.executescript(f.read())
    # Migration: add source column to ob_epph if missing
    cols = [r[1] for r in conn.execute("PRAGMA table_info(ob_epph)").fetchall()]
    if 'source' not in cols:
        conn.execute("ALTER TABLE ob_epph ADD COLUMN source TEXT DEFAULT 'ie_file'")
        conn.commit()
    # Migration: add post_polish_std/ops to ie_process (裁斷機 6th post-process 磨皮)
    iep_cols = [r[1] for r in conn.execute("PRAGMA table_info(ie_process)").fetchall()]
    if iep_cols:  # table exists (created by cutting import); guard fresh DB
        if 'post_polish_std' not in iep_cols:
            conn.execute("ALTER TABLE ie_process ADD COLUMN post_polish_std REAL")
        if 'post_polish_ops' not in iep_cols:
            conn.execute("ALTER TABLE ie_process ADD COLUMN post_polish_ops REAL")
        # Migration: add equipment_type to ie_process (stitching/assembly/STF 設備種類下拉)
        if 'equipment_type' not in iep_cols:
            conn.execute("ALTER TABLE ie_process ADD COLUMN equipment_type TEXT")
        # 版本控制 Step 1: add stage_id (真正綁版本；舊的 stage 欄位是假的固定=1)
        if 'stage_id' not in iep_cols:
            conn.execute("ALTER TABLE ie_process ADD COLUMN stage_id INTEGER")
        # Task H (2026-07-13): 裁斷機「連刀」欄 — 標時公式 ÷連刀；default 1，既有資料全補 1
        if 'interlock_cut' not in iep_cols:
            conn.execute("ALTER TABLE ie_process ADD COLUMN interlock_cut INTEGER DEFAULT 1")
            conn.execute("UPDATE ie_process SET interlock_cut=1 WHERE interlock_cut IS NULL")
        conn.commit()
    # 版本控制 Step 1: ie_stage.is_approved（鎖定版旗標，供 effective-stage 排序）
    ist_cols = [r[1] for r in conn.execute("PRAGMA table_info(ie_stage)").fetchall()]
    if ist_cols and 'is_approved' not in ist_cols:
        conn.execute("ALTER TABLE ie_stage ADD COLUMN is_approved INTEGER DEFAULT 0")
        conn.commit()
    # 版本控制 Step 1: self-heal 回填 — 任何有工序但 stage_id=NULL 的 header 綁到初版
    # （讓 ME129 等未跑 versioning_step1.py 的機器在重啟後自動分版；idempotent）
    if iep_cols and 'stage_id' in [r[1] for r in conn.execute("PRAGMA table_info(ie_process)").fetchall()]:
        null_hdrs = [r[0] for r in conn.execute(
            'SELECT DISTINCT header_id FROM ie_process WHERE stage_id IS NULL').fetchall()]
        for hid in null_hdrs:
            srow = conn.execute(
                'SELECT id FROM ie_stage WHERE header_id=? ORDER BY id ASC LIMIT 1', (hid,)).fetchone()
            if srow:
                sid = srow[0]
            else:
                conn.execute("INSERT INTO ie_stage (header_id, stage_name, is_approved) VALUES (?,'初版',0)", (hid,))
                sid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            conn.execute('UPDATE ie_process SET stage_id=? WHERE header_id=? AND stage_id IS NULL', (sid, hid))
            conn.execute('UPDATE ie_process_group SET stage_id=? WHERE header_id=? AND (stage_id IS NULL OR stage_id=0)', (sid, hid))
        if null_hdrs:
            conn.commit()
    # 版本控制 Step 2: 鎖定版變更歷史表
    conn.execute('''CREATE TABLE IF NOT EXISTS lock_history (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        header_id    INTEGER NOT NULL,
        stage_id     INTEGER NOT NULL,
        stage_name   TEXT,
        effective_at TEXT NOT NULL,
        set_by       TEXT,
        note         TEXT
    )''')
    conn.commit()
    # 設備種類「可管理選項清單」表（不寫死；未來直接 INSERT 一筆或做管理介面即可增減）
    conn.execute('''CREATE TABLE IF NOT EXISTS equipment_types (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT    NOT NULL UNIQUE,
        sort_order INTEGER NOT NULL DEFAULT 0,
        active     INTEGER NOT NULL DEFAULT 1,
        created_at TEXT    NOT NULL DEFAULT (datetime('now'))
    )''')
    if conn.execute('SELECT COUNT(*) FROM equipment_types').fetchone()[0] == 0:
        # 先塞兩筆供 Jim 驗收；之後增減不必改碼（INSERT 表或未來管理介面）
        conn.executemany(
            'INSERT OR IGNORE INTO equipment_types (name, sort_order, active) VALUES (?,?,1)',
            [('單針針車機', 10), ('雙針針車機', 20)])
    conn.commit()
    # 送審審核 workflow：ie_review 表（狀態機 pending/approved/rejected/withdrawn）。
    # 送審審核 ≠ 鎖定版(ie_stage.is_approved)——兩件獨立的事。
    # ★這裡**不建表**：ie_review 由 migrate.py 的 M004（建表，含 reviewer 欄）＋ M010
    #   （補 stage_name/reviewed_by ＋索引）擁有，本函式最後的 apply_all 會建。
    #   原本這裡另外寫了一份 CREATE TABLE，欄位與 M004 不同（少了 reviewer）→
    #   先建的那份贏，之後所有 CREATE TABLE IF NOT EXISTS 全部 no-op →
    #   全新 DB 永遠缺 ie_review.reviewer，開機守門直接擋掉（實測 2026-07-15）。
    #   同一張表兩份定義＝遲早分歧，故刪掉這份，只留 MIGRATIONS 一個真相來源。
    # ie_assignments（指派表，M004）：確保存在，供 delete_ie_header 連帶清除不報錯
    conn.execute('''CREATE TABLE IF NOT EXISTS ie_assignments (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        header_id   INTEGER NOT NULL,
        user_id     INTEGER NOT NULL,
        assigned_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(header_id, user_id)
    )''')
    conn.commit()
    # Seed default lookup if empty
    count = conn.execute('SELECT COUNT(*) FROM lookup_viet_zh').fetchone()[0]
    if count == 0:
        ts = now_iso()
        conn.executemany(
            'INSERT OR IGNORE INTO lookup_viet_zh (viet, zh, created_at) VALUES (?,?,?)',
            [(v, z, ts) for v, z in DEFAULT_LOOKUP.items()]
        )
    conn.commit()
    # Migration: sys_users table
    utbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if 'sys_users' not in utbls:
        conn.execute('''CREATE TABLE IF NOT EXISTS sys_users (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            username     TEXT    NOT NULL UNIQUE,
            display_name TEXT    NOT NULL DEFAULT '',
            role         TEXT    NOT NULL DEFAULT 'read_only',
            password_hash TEXT   NOT NULL DEFAULT '',
            active       INTEGER NOT NULL DEFAULT 1,
            locked       INTEGER NOT NULL DEFAULT 0,
            created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
            updated_at   TEXT    NOT NULL DEFAULT (datetime('now'))
        )''')
        # ★2026-10-07(帳號管理條 7a):不再種「不用密碼的單位帳號」(tongcai / dianno / dacu)。
        conn.commit()
    # Migration (Task T): sys_users.permissions — 功能權限矩陣（JSON array of unit keys）。
    # NULL = 舊帳號（依角色預設，遷移零變化）; 非 NULL = admin 明確設定的矩陣（權威）。
    cols_su = [r[1] for r in conn.execute("PRAGMA table_info(sys_users)").fetchall()]
    if 'permissions' not in cols_su:
        conn.execute("ALTER TABLE sys_users ADD COLUMN permissions TEXT DEFAULT NULL")
        conn.commit()
    # Migration (GATE-1 CAT3): recalc_lock — DB 層原子鎖（並發第二發 409）
    conn.execute("CREATE TABLE IF NOT EXISTS recalc_lock (id INTEGER PRIMARY KEY, ts TEXT)")
    conn.commit()
    # Migration: is_deleted soft-delete for ds04_orders
    cols_ds04 = [r[1] for r in conn.execute("PRAGMA table_info(ds04_orders)").fetchall()]
    if 'is_deleted' not in cols_ds04:
        conn.execute("ALTER TABLE ds04_orders ADD COLUMN is_deleted INTEGER DEFAULT 0")
        conn.commit()
    # Migration: alloc_edit_log and bianche_edit_log tables
    log_tbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if 'alloc_edit_log' not in log_tbls:
        conn.execute('''CREATE TABLE alloc_edit_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id     INTEGER,
            action      TEXT NOT NULL,
            old_value   TEXT DEFAULT '',
            new_value   TEXT DEFAULT '',
            user_name   TEXT DEFAULT '',
            created_at  TEXT NOT NULL
        )''')
        conn.commit()
    if 'bianche_edit_log' not in log_tbls:
        conn.execute('''CREATE TABLE bianche_edit_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            target_type TEXT NOT NULL,
            target_key  TEXT NOT NULL,
            old_value   TEXT DEFAULT '',
            new_value   TEXT DEFAULT '',
            user_name   TEXT DEFAULT '',
            created_at  TEXT NOT NULL
        )''')
        conn.commit()

    # ── 建庫流程的最後一步：**只有全新 DB** 才套用 migrate.py 的 MIGRATIONS ──────
    # 為什麼要有這段：開機守門的期望 schema ＝ schema.sql ＋ migrate.py MIGRATIONS，
    #   但建庫只走 schema.sql ＋上面這串自我修復，從不經過 MIGRATIONS →
    #   全新安裝的 DB 一開機就被自己的守門擋掉（實測 2026-07-15：缺 ob_header.lean、
    #   ie_review.reviewer → guard_or_die exit 3）。既有機器（ME129/正式庫）剛好都有這些欄，
    #   所以這個洞一直沒被踩到——閘門也沒踩到，因為閘門的隔離副本全是從正式庫 clone 的。
    #   修法選「讓建庫呼叫同一份 MIGRATIONS」而不是「把遷移內容再抄一份進 schema.sql」：
    #   抄一份＝又生出第二條血脈，下一支遷移照樣再犯一次。
    #
    # ★為什麼限定「全新 DB」（_is_new）：
    #   對**既有** DB 每次開機自動遷移 ＝ app 一啟動就偷改現場的正式庫。這牴觸 R4：
    #   「回滾只回滾程式碼，不碰 DB；DB 是現場的真實輸入，程式碼可逆、DB 不可逆」，
    #   也會架空 deploy_gate D3（半新程式+舊 schema 必須被守門擋住 → 實測會變成自動遷移後照常啟動）。
    #   既有 DB 要升級，一律走人工的 `python flask_backend/migrate.py`（那支會先備份）。
    #   全新 DB 沒有資料可毀、也沒有「退回配得上這份 DB 的舊程式」這回事，故可安全自動套用。
    if _is_new:
        import migrate as _migrate
        _migrate.apply_all(conn)

    conn.close()

    # ── 全新 DB 自動烙印身分（坑2-2 的配套）────────────────────────────────────
    # ★為什麼一定要有這段：
    #   db_identity 守門對「沒有烙印」一律擋（I1，fail-closed：不知道這是誰 ≠ 這是對的）。
    #   但全新安裝建出來的 DB 當然沒有烙印 → 一開機就被自己的身分守門擋掉 → 裝不起來。
    #   這正是 a06de1e 修過的「全新DB開不了機」同一個形狀：守門的期望與建庫流程不交會。
    #   實測 2026-07-16：沒有這段時，全新 DB 起 serve.py → I1 → exit 3。
    #
    # ★為什麼限定 _is_new（跟上面 apply_all 同一個理由）：
    #   對既有 DB 自動烙印 ＝ 把「這份 DB 是誰」這件事偷偷蓋掉，那守門就永遠不會響——
    #   樣本庫頂替上來也會被自動烙成 production。全新 DB 沒有資料、也沒有身分可冒充，
    #   烙的是「這台機器自己剛建的空庫」，安全。既有 DB 要（重）烙印一律人工：
    #   python flask_backend/db_identity.py --brand <kind> [--force]
    if _is_new:
        try:
            import db_identity as _ident
            _ident.brand(DB_PATH, _ident.expected_kind())
        except Exception:
            # 烙印失敗不該擋住建庫本身（守門會在下一步把話講清楚並給出 --brand 指令）。
            pass

# ── User management ──────────────────────────────────────────────────────────

def _legacy_hash(pw: str) -> str:
    """舊格式(無鹽 sha256)。只用來【驗證】舊帳號的舊密碼;驗證成功當下就換成加鹽的新格式。"""
    import hashlib
    return hashlib.sha256(pw.encode()).hexdigest()


_PBKDF2_ITERS = 200000


def _hash_pw(pw: str) -> str:
    """★規格書修正單_20261007_帳號管理 條 9:密碼不得以明文存放 ⇒ 加鹽 PBKDF2-SHA256(每個密碼各自一把隨機鹽)。
    格式 `pbkdf2$次數$鹽(hex)$雜湊(hex)`;任何人(含 admin)都只能重設、不可能讀回。"""
    import hashlib, os as _os
    salt = _os.urandom(16)
    h = hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), salt, _PBKDF2_ITERS)
    return 'pbkdf2$%d$%s$%s' % (_PBKDF2_ITERS, salt.hex(), h.hex())


def _check_pw(pw: str, stored: str) -> bool:
    import hashlib, hmac
    stored = stored or ''
    if stored.startswith('pbkdf2$'):
        try:
            _, n, salt, h = stored.split('$')
            got = hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), bytes.fromhex(salt), int(n))
            return hmac.compare_digest(got.hex(), h)
        except Exception:
            return False
    return hmac.compare_digest(_legacy_hash(pw), stored)

# ── Task T：功能權限矩陣 ───────────────────────────────────────────────────────
# 單元（unit）＝可細分授權的功能。admin 不受矩陣限（永遠全部）。
UNITS = ['ie_edit', 'select_parts', 'allocate', 'import', 'export', 'audit', 'base_data']
UNIT_LABELS = {
    'ie_edit': 'IE編輯', 'select_parts': '勾選部件', 'allocate': '撥人',
    'import': '匯入', 'export': '導出', 'audit': '審核', 'base_data': '基礎資料',
}
# 遷移零變化：現有角色自動映射等效矩陣（舊帳號 permissions=NULL → 用這份預設）。
ROLE_DEFAULT_UNITS = {
    'admin':      set(UNITS),                 # 不受限
    'manager':    {'audit', 'base_data'},     # 審核 + 基礎資料
    'data_entry': {'ie_edit'},                # IE編輯（＝editor）
    'read_only':  set(),                      # 全空
}

def get_user_units(user):
    """回傳帳號的有效單元集合（set）。
    admin → 全部；permissions 已明確設定（非 NULL）→ 該矩陣（權威）；否則 → 角色預設（遷移零變化）。"""
    if not user:
        return set()
    if user.get('role') == 'admin':
        return set(UNITS)
    perm = user.get('permissions')
    if perm is not None:
        try:
            import json as _j
            return {u for u in _j.loads(perm) if u in UNITS}
        except Exception:
            pass
    return set(ROLE_DEFAULT_UNITS.get(user.get('role'), set()))

def set_user_permissions(uid, units):
    """儲存帳號的功能權限矩陣（units=list[unit]）。管理員帳號不套矩陣（永遠全部）。"""
    import json as _j
    conn = get_conn()
    row = conn.execute('SELECT id, role FROM sys_users WHERE id=?', (uid,)).fetchone()
    if not row:
        conn.close()
        return {'ok': False, 'error': '帳號不存在'}
    if row['role'] == 'admin':
        conn.close()
        return {'ok': False, 'error': 'admin 帳號不受矩陣限制（永遠全部）'}
    clean = sorted({u for u in (units or []) if u in UNITS})
    conn.execute("UPDATE sys_users SET permissions=?, updated_at=datetime('now') WHERE id=?",
                 (_j.dumps(clean), uid))
    conn.commit()
    conn.close()
    return {'ok': True, 'permissions': clean}

def list_users():
    conn = get_conn()
    rows = conn.execute(
        'SELECT id,username,display_name,role,active,locked,created_at,permissions FROM sys_users ORDER BY id'
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        d = dict(r)
        d['units'] = sorted(get_user_units(d))   # 有效單元（含角色預設）供矩陣 UI 預填
        out.append(d)
    return out

def create_user(username, display_name, role, password, active=1):
    if not username or not display_name or not password:
        return {'ok': False, 'error': '帳號、名稱、密碼不能空白'}
    if role not in ('admin','manager','data_entry','read_only','agent'):
        return {'ok': False, 'error': '角色無效'}
    conn = get_conn()
    try:
        conn.execute(
            '''INSERT INTO sys_users (username, display_name, role, password_hash, active, updated_at)
               VALUES (?,?,?,?,?,datetime('now'))''',
            (username.strip().lower(), display_name.strip(), role, _hash_pw(password), int(active))
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def update_user(uid, display_name=None, role=None, password=None, active=None):
    conn = get_conn()
    row = conn.execute('SELECT * FROM sys_users WHERE id=?', (uid,)).fetchone()
    if not row:
        conn.close()
        return {'ok': False, 'error': '帳號不存在'}
    if row['locked']:
        conn.close()
        return {'ok': False, 'error': '系統帳號不可修改'}
    sets, vals = [], []
    if display_name is not None: sets.append('display_name=?'); vals.append(display_name.strip())
    if role is not None:
        if role not in ('admin','manager','data_entry','read_only'):
            conn.close()
            return {'ok': False, 'error': '角色無效'}
        sets.append('role=?'); vals.append(role)
    if password:
        sets.append('password_hash=?'); vals.append(_hash_pw(password))
    if active is not None:
        sets.append('active=?'); vals.append(int(active))
    if not sets:
        conn.close()
        return {'ok': True}
    sets.append("updated_at=datetime('now')")
    vals.append(uid)
    conn.execute(f'UPDATE sys_users SET {", ".join(sets)} WHERE id=?', vals)
    conn.commit()
    conn.close()
    return {'ok': True}

def delete_user(uid):
    conn = get_conn()
    row = conn.execute('SELECT locked FROM sys_users WHERE id=?', (uid,)).fetchone()
    if not row:
        conn.close()
        return {'ok': False, 'error': '帳號不存在'}
    if row['locked']:
        conn.close()
        return {'ok': False, 'error': '系統帳號不可刪除'}
    conn.execute('DELETE FROM sys_users WHERE id=?', (uid,))
    conn.commit()
    conn.close()
    return {'ok': True}

def verify_login(username, password):
    """Returns user dict if credentials valid, else None."""
    uname = username.strip().lower()
    conn = get_conn()
    row = conn.execute(
        'SELECT id,username,display_name,role,active,locked,password_hash FROM sys_users WHERE username=?',
        (uname,)
    ).fetchone()
    conn.close()
    if not row or not row['active']:
        return None
    if row['locked']:
        # ★帳號管理條 13:沒有任何「不用密碼就能登入」的例外。locked(系統帳號)一律拒絕登入。
        return None
    if not _check_pw(password, row['password_hash']):
        return None
    # 舊格式密碼驗證成功 ⇒ 順手換成加鹽的新格式(不改變密碼本身)
    if not str(row['password_hash']).startswith('pbkdf2$'):
        try:
            c2 = get_conn()
            c2.execute('UPDATE sys_users SET password_hash=? WHERE id=?', (_hash_pw(password), row['id']))
            c2.commit()
            c2.close()
        except Exception:
            pass
    out = {k: row[k] for k in ('id','username','display_name','role','active','locked')}
    try:
        c3 = get_conn()
        r3 = c3.execute('SELECT must_change_password FROM sys_users WHERE id=?', (row['id'],)).fetchone()
        c3.close()
        out['must_change_password'] = int(r3[0]) if r3 else 0
    except Exception:
        out['must_change_password'] = 0     # 舊庫(還沒跑 M053)沒有這一欄
    return out

def get_user_by_id(uid):
    conn = get_conn()
    row = conn.execute(
        'SELECT id,username,display_name,role,active,permissions FROM sys_users WHERE id=? AND active=1', (uid,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None

# ═══════════════════════════════════════════════════════════════════════════
# 帳號管理(規格書修正單_20261007_帳號管理)
#   · admin 只建/停用 manager 與 agent;manager 只建/停用 editor(data_entry) 與 viewer(read_only)
#   · 任何人不得建立同級或更高;admin 角色不由畫面產生
#   · 帳號只停用不刪除(過去的送審/核准/編輯記錄存的是帳號名,照原樣保留)
#   · 密碼首次登入強制改;加鹽雜湊;上層只能重設、看不到
#   · 建帳/停用/啟用/重設/自己改密碼 一律寫 account_log
# ═══════════════════════════════════════════════════════════════════════════
ACCOUNT_MANAGES = {'admin': ('manager', 'agent'), 'manager': ('data_entry', 'read_only')}
ROLE_ZH = {'admin': '管理員', 'manager': '主管', 'data_entry': '編輯員', 'read_only': '唯讀', 'agent': 'agent'}
PW_BLOCKLIST = {'sim2026', 'password', '12345678', '123456789', 'admin1234', 'abcd1234'}


def can_manage_role(actor_role, target_role):
    return target_role in ACCOUNT_MANAGES.get(actor_role, ())


def pw_problem(pw, username=''):
    """密碼不合格就回一句原因,合格回 None。"""
    pw = pw or ''
    if len(pw) < 8:
        return '密碼至少 8 個字元'
    if pw.lower() in PW_BLOCKLIST or pw.lower() == (username or '').lower():
        return '這個密碼太好猜,請換一個'
    return None


_ACCT_ZH = {'create': '建帳號', 'disable': '停用帳號', 'enable': '啟用帳號', 'reset_password': '重設密碼',
            'change_own_password': '自己改密碼', 'rename': '改顯示名稱', 'admin_password_emergency_reset': 'admin 密碼緊急重設'}


def log_account(actor, actor_role, action, target, target_role, note='', conn=None):
    own = conn is None
    c = conn or get_conn()
    try:
        c.execute('INSERT INTO account_log(actor,actor_role,action,target,target_role,note) VALUES(?,?,?,?,?,?)',
                  (actor or '', actor_role or '', action, target or '', target_role or '', note or ''))
        # ★日誌規格:建/改帳號一律也記進日誌(帳號操作記錄本身永久;日誌那份受 90 天限制)
        log_activity('account', actor, actor_role, _ACCT_ZH.get(action, action), target, True, note or '', conn=c)
        if own:
            c.commit()
    finally:
        if own:
            c.close()


# ═══════════════════════════════════════════════════════════════════════════
# 日誌(規格 `日誌.md`)· 保存 90 天(`資料保存期限.md`)· 錯誤編號(`錯誤處理.md`)
# ═══════════════════════════════════════════════════════════════════════════
ACTIVITY_KEEP_DAYS = 90
_LAST_PURGE = {'day': None}


def log_activity(category, actor, actor_role, action, target='', ok=True, detail='', conn=None):
    """寫一筆日誌:時間(自動)/ 誰 / 做了什麼 / 對象 / 成功或失敗。寫不進去也不得拖垮呼叫端。"""
    own = conn is None
    try:
        c = conn or get_conn()
        try:
            c.execute('INSERT INTO activity_log(category,actor,actor_role,action,target,result,detail) VALUES(?,?,?,?,?,?,?)',
                      (category or '', actor or '', actor_role or '', action, str(target or '')[:200],
                       '成功' if ok else '失敗', str(detail or '')[:300]))
            if own:
                c.commit()
        finally:
            if own:
                c.close()
        _maybe_purge_activity()
    except Exception:
        pass


def purge_activity_log(days=ACTIVITY_KEEP_DAYS, now=None):
    """日誌 90 天自動刪(只動 activity_log 與 error_log;審核記錄、帳號操作記錄、帳號一筆都不碰)。回刪了幾筆。"""
    from datetime import datetime as _d, timedelta as _td
    cutoff = ((now or _d.now()) - _td(days=days)).strftime('%Y-%m-%d %H:%M:%S')
    c = get_conn()
    try:
        n1 = c.execute('DELETE FROM activity_log WHERE at < ?', (cutoff,)).rowcount
        n2 = c.execute('DELETE FROM error_log WHERE at < ?', (cutoff,)).rowcount
        c.commit()
        return n1 + n2
    finally:
        c.close()


def _maybe_purge_activity():
    """每天第一次有人寫日誌時順手清一次(不需要排程)。"""
    from datetime import date as _dt
    t = _dt.today()
    if _LAST_PURGE['day'] == t:
        return
    _LAST_PURGE['day'] = t
    try:
        purge_activity_log()
    except Exception:
        pass


def activity_log_list(actor_role, actor_name, limit=500):
    """admin 看全部;manager 只看自己權責內(自己做的 + editor/viewer 做的 + 系統事件);其他角色不給。"""
    c = get_conn()
    try:
        rows = [dict(r) for r in c.execute(
            'SELECT id,at,category,actor,actor_role,action,target,result,detail FROM activity_log ORDER BY id DESC LIMIT ?', (int(limit) * 4,))]
    finally:
        c.close()
    if actor_role == 'admin':
        return rows[:int(limit)]
    if actor_role != 'manager':
        return []
    # manager = 自己做的 + editor/viewer 做的 + 系統事件(備份、更新、錯誤);看不到 admin / agent 做的、也看不到「(未登入)」的失敗登入
    out = [r for r in rows if r['actor'] == actor_name
           or r['actor_role'] in ('data_entry', 'read_only', 'system')
           or r['category'] in ('backup', 'update', 'error')]
    return out[:int(limit)]


def new_error_code(method, path, actor, detail):
    """「其他錯誤」:給畫面一組編號 E-YYYYMMDD-NNNN,細節寫 error_log(用編號查)。"""
    from datetime import datetime as _d
    day = _d.now().strftime('%Y%m%d')
    try:
        c = get_conn()
        try:
            n = c.execute("SELECT COUNT(*) FROM error_log WHERE code LIKE ?", ('E-' + day + '-%',)).fetchone()[0] + 1
            code = 'E-%s-%04d' % (day, n)
            c.execute('INSERT INTO error_log(code,method,path,actor,detail) VALUES(?,?,?,?,?)',
                      (code, method or '', (path or '')[:200], actor or '', (detail or '')[:4000]))
            c.commit()
        finally:
            c.close()
        log_activity('error', actor or '(未登入)', '', '系統錯誤', code, False, (path or '')[:120])
        return code
    except Exception:
        return 'E-%s-0000' % day


def model_key_of(model_id):
    try:
        c = get_conn()
        try:
            r = c.execute('SELECT model_key FROM model WHERE id=?', (model_id,)).fetchone()
        finally:
            c.close()
        return r[0] if r else None
    except Exception:
        return None


def display_name_of(username):
    try:
        c = get_conn()
        try:
            r = c.execute('SELECT display_name FROM sys_users WHERE username=?', (username,)).fetchone()
        finally:
            c.close()
        return (r[0] or username) if r else username
    except Exception:
        return username


def _acct_actor(conn, actor_id):
    r = conn.execute('SELECT id,username,role FROM sys_users WHERE id=? AND active=1', (actor_id,)).fetchone()
    return dict(r) if r else None


def account_create(actor_id, username, display_name, role, password):
    import re as _re
    conn = get_conn()
    try:
        me = _acct_actor(conn, actor_id)
        if not me:
            return {'ok': False, 'error': '請先登入', 'code': 401}
        if not can_manage_role(me['role'], role):
            if role == 'admin':
                why = '管理員帳號由安裝程序建立,畫面上不能新增'
            elif role == 'agent':
                why = 'agent 帳號只有管理員能建立'
            elif me['role'] in ACCOUNT_MANAGES:
                why = '你的角色不能建立這種帳號(不得建立同級或更高,也不得跨級)'
            else:
                why = '你的角色沒有建立帳號的權限'
            return {'ok': False, 'error': why, 'code': 403}
        username = (username or '').strip().lower()
        display_name = (display_name or '').strip()
        if not _re.match(r'^[a-z0-9_.\-]{3,32}$', username):
            return {'ok': False, 'error': '帳號只能用英文小寫、數字、. _ -,3 到 32 個字', 'code': 400}
        if not display_name:
            return {'ok': False, 'error': '顯示名稱不能空白', 'code': 400}
        bad = pw_problem(password, username)
        if bad:
            return {'ok': False, 'error': bad, 'code': 400}
        if conn.execute('SELECT 1 FROM sys_users WHERE username=?', (username,)).fetchone():
            return {'ok': False, 'error': '這個帳號名稱已經有人用了(同一個人只有一個帳號,離職只能停用,不得轉交)', 'code': 409}
        conn.execute('INSERT INTO sys_users (username, display_name, role, password_hash, active, must_change_password, created_by, updated_at)'
                     " VALUES (?,?,?,?,1,1,?,datetime('now'))",
                     (username, display_name, role, _hash_pw(password), me['username']))
        log_account(me['username'], me['role'], 'create', username, role, '建立;首次登入須改密碼', conn)
        conn.commit()
        return {'ok': True}
    finally:
        conn.close()


def _acct_target(conn, me, uid):
    t = conn.execute('SELECT id,username,role,active,locked FROM sys_users WHERE id=?', (uid,)).fetchone()
    if not t:
        return None, {'ok': False, 'error': '帳號不存在', 'code': 404}
    t = dict(t)
    if t['locked'] or not can_manage_role(me['role'], t['role']) or t['id'] == me['id']:
        return None, {'ok': False, 'error': '你沒有權限管理這個帳號', 'code': 403}
    return t, None


def account_set_active(actor_id, uid, active):
    conn = get_conn()
    try:
        me = _acct_actor(conn, actor_id)
        if not me:
            return {'ok': False, 'error': '請先登入', 'code': 401}
        t, err = _acct_target(conn, me, uid)
        if err:
            return err
        conn.execute("UPDATE sys_users SET active=?, updated_at=datetime('now') WHERE id=?", (1 if active else 0, uid))
        log_account(me['username'], me['role'], 'enable' if active else 'disable', t['username'], t['role'],
                    '啟用' if active else '停用(不刪除;他過去的記錄照原樣保留)', conn)
        conn.commit()
        return {'ok': True}
    finally:
        conn.close()


def account_reset_password(actor_id, uid, new_pw):
    conn = get_conn()
    try:
        me = _acct_actor(conn, actor_id)
        if not me:
            return {'ok': False, 'error': '請先登入', 'code': 401}
        t, err = _acct_target(conn, me, uid)
        if err:
            return err
        bad = pw_problem(new_pw, t['username'])
        if bad:
            return {'ok': False, 'error': bad, 'code': 400}
        conn.execute("UPDATE sys_users SET password_hash=?, must_change_password=1, updated_at=datetime('now') WHERE id=?",
                     (_hash_pw(new_pw), uid))
        log_account(me['username'], me['role'], 'reset_password', t['username'], t['role'], '重設密碼;對方下次登入須再改', conn)
        conn.commit()
        return {'ok': True}
    finally:
        conn.close()


def account_rename(actor_id, uid, display_name):
    display_name = (display_name or '').strip()
    if not display_name:
        return {'ok': False, 'error': '顯示名稱不能空白', 'code': 400}
    conn = get_conn()
    try:
        me = _acct_actor(conn, actor_id)
        if not me:
            return {'ok': False, 'error': '請先登入', 'code': 401}
        t, err = _acct_target(conn, me, uid)
        if err:
            return err
        conn.execute("UPDATE sys_users SET display_name=?, updated_at=datetime('now') WHERE id=?", (display_name, uid))
        log_account(me['username'], me['role'], 'rename', t['username'], t['role'], '改顯示名稱', conn)
        conn.commit()
        return {'ok': True}
    finally:
        conn.close()


def change_own_password(uid, old_pw, new_pw):
    conn = get_conn()
    try:
        row = conn.execute('SELECT id,username,role,password_hash,locked,active FROM sys_users WHERE id=?', (uid,)).fetchone()
        if not row or not row['active'] or row['locked']:
            return {'ok': False, 'error': '這個帳號不能改密碼', 'code': 403}
        if not _check_pw(old_pw or '', row['password_hash']):
            return {'ok': False, 'error': '目前的密碼不對', 'code': 400}
        bad = pw_problem(new_pw, row['username'])
        if bad:
            return {'ok': False, 'error': bad, 'code': 400}
        if _check_pw(new_pw, row['password_hash']):
            return {'ok': False, 'error': '新密碼不能和目前的一樣', 'code': 400}
        conn.execute("UPDATE sys_users SET password_hash=?, must_change_password=0, updated_at=datetime('now') WHERE id=?",
                     (_hash_pw(new_pw), uid))
        log_account(row['username'], row['role'], 'change_own_password', row['username'], row['role'], '自己改密碼', conn)
        conn.commit()
        return {'ok': True}
    finally:
        conn.close()


def list_users_for(actor_role):
    """帳號清單:admin 看全部;manager 只看自己權責內的(編輯員、唯讀)。不含密碼(連雜湊都不回)。"""
    rows = list_users()
    for r in rows:
        r.pop('password_hash', None)
    if actor_role == 'admin':
        scope = rows
    else:
        scope = [r for r in rows if r['role'] in ACCOUNT_MANAGES.get(actor_role, ())]
    conn = get_conn()
    try:
        ex = {r['id']: (r['must_change_password'], r['created_by']) for r in conn.execute(
            'SELECT id, must_change_password, created_by FROM sys_users')}
    finally:
        conn.close()
    for r in scope:
        r['must_change_password'], r['created_by'] = ex.get(r['id'], (0, ''))
        r['can_manage'] = can_manage_role(actor_role, r['role']) and not r['locked']
    return scope


def account_log_list(actor_role, limit=300):
    conn = get_conn()
    try:
        rows = [dict(r) for r in conn.execute('SELECT id,at,actor,actor_role,action,target,target_role,note FROM account_log ORDER BY id DESC LIMIT ?', (int(limit),))]
    finally:
        conn.close()
    if actor_role == 'admin':
        return rows
    scope = ACCOUNT_MANAGES.get(actor_role, ())
    return [r for r in rows if r['target_role'] in scope]


# ═══════════════════════════════════════════════════════════════════════════
# agent 查詢(規格書修正單_20261006_agent角色;雛形:不接 API、不產生任何外部呼叫、不寫任何原始資料)
#   · 只讀:用 list_ie_models()(IE 總表,只認通過版)現算,結果只顯示、不寫回
#   · 每次查詢記一筆 agent_query_log:何時 / 誰觸發 / 問什麼 / 讀了哪些資料 / 回答摘要
#   · 呈現只有「文字」一種樣式(規格 條 10)
# ═══════════════════════════════════════════════════════════════════════════
def agent_answer(question):
    q = _search_norm((question or '').strip())   # 第十六項第 4 件:全系統搜尋統一 NFKC + 小寫(兩邊都過)
    L = list_ie_models()['models']
    hit = [b for b in L if q and (_search_norm(b['model_key']) in q or _search_norm(b['shoe'] or '') in q
                                  or any(_search_norm(a) in q for a in (b['arts'] or [])))]
    def fmt(v):
        return '—' if v is None else ('%.2f' % v)
    if hit:
        lines, read = [], ['IE 總表(通過版數字)']
        for b in hit:
            read.append('Model ' + b['model_key'])
            for r in b['rows']:
                _miss = [(zh, (r.get('actual_missing') or {}).get(sg, 0)) for sg, zh in (('cutting', '裁斷'), ('stitching', '針車'), ('assembly', '成型'))]
                _note = ''.join('；%s有 %d 列未填實際人數' % (zh, n) for zh, n in _miss if n)
                lines.append('%s(%s)ART %s EOLR %s:裁斷 %s／針車 %s／成型 %s(實際人數加總,只認通過版;未填的列不計入、不用理論人數頂替%s)' % (
                    b['model_key'], b['shoe'] or '', '、'.join(b['arts'] or []) or '—', r['eolr'] if r['eolr'] is not None else '—',
                    fmt(r['cutting']), fmt(r['stitching']), fmt(r['assembly']), _note))
        return {'text': '\n'.join(lines), 'style': 'text', 'data_read': read}
    n = len(L)
    n_ver = sum(1 for b in L if b['eolrs'])
    return {'text': '目前 IE 總表有 %d 個 Model,其中 %d 個有版本。要查哪個 Model、鞋名或 ART 的人力,請直接在問題裡寫出名字。(雛形:只做固定的本機查詢,不接 API)' % (n, n_ver),
            'style': 'text', 'data_read': ['IE 總表(通過版數字)']}


def agent_query_log_add(triggered_by, question, data_read, summary):
    conn = get_conn()
    try:
        conn.execute('INSERT INTO agent_query_log(triggered_by,question,data_read,answer_summary) VALUES(?,?,?,?)',
                     (triggered_by or '', (question or '')[:500], '、'.join(data_read or [])[:500], (summary or '')[:300]))
        conn.commit()
    finally:
        conn.close()


def agent_query_log_list(limit=200):
    conn = get_conn()
    try:
        return [dict(r) for r in conn.execute('SELECT id,at,triggered_by,question,data_read,answer_summary FROM agent_query_log ORDER BY id DESC LIMIT ?', (int(limit),))]
    finally:
        conn.close()


def _minutes_ago(ts):
    """資料庫時間戳(UTC 或本地,都是 datetime('now') 系)距現在幾分鐘;解析不了就當 0。"""
    from datetime import datetime as _d
    try:
        t = _d.strptime(str(ts)[:19], '%Y-%m-%d %H:%M:%S')
    except Exception:
        return 0
    now_utc = _d.utcnow()
    now_loc = _d.now()
    # model_ie_process.updated_at 用 datetime('now')(UTC);取兩種解讀中不為負的那個較小者
    cands = [(now_utc - t).total_seconds() / 60.0, (now_loc - t).total_seconds() / 60.0]
    cands = [c for c in cands if c >= -1]
    return int(max(0, min(cands))) if cands else 0


# ── IE Assignments ───────────────────────────────────────────────────────────

def get_ie_assignments(header_id=None, user_id=None):
    conn = get_conn()
    if header_id is not None:
        rows = conn.execute(
            '''SELECT a.id, a.header_id, a.user_id, u.username, u.display_name
               FROM ie_assignments a JOIN sys_users u ON a.user_id=u.id
               WHERE a.header_id=?''', (header_id,)
        ).fetchall()
    elif user_id is not None:
        rows = conn.execute(
            'SELECT header_id FROM ie_assignments WHERE user_id=?', (user_id,)
        ).fetchall()
    else:
        rows = conn.execute('SELECT header_id, user_id FROM ie_assignments').fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ── 指派前置條件(規格書修正單_20261012_指派前置條件_無Model或ART不可指派;Jim 2026-10-12 15:10「manager 在指派時,若沒有 model+article,不可指派」)──
#   Model 或 ART 任一為空 ⇒ 不可指派。★只擋「指派」這個動作;匯入不受影響(Model 匯空值 Jim 15:07 已允許)。
#   ★不得為了「能指派」而自動補一個 Model 值(條 4 的後果不是缺陷)。
#   三道門:① 畫面(列表頁/指派視窗/管理頁:不可選取、說明原因) ② 函式(本段,指名缺 Model 還是 ART) ③ API 回 422(app.py `_assign_json`)。
ASSIGN_BLOCK_TEXT = {
    'model': '不可指派:這一筆沒有 Model(Model 為空)。請先到 Model 管理補上 Model,再指派。',
    'art': '不可指派:這個 Model 底下沒有 ART(ART 為空)。請先新增 ART,再指派。',
}


def _blank_model_key(k):
    return (k or '').strip() in ('', '\u2014')


def assign_block_for_header(conn, header_id):
    """該 header 能不能指派。回 None(可以)或 'art' / 'model'(缺哪一項)。先看 ART、再看 Model。"""
    rows = conn.execute('SELECT a.art, a.model_id, m.model_key FROM ob_articles a LEFT JOIN model m ON m.id=a.model_id WHERE a.header_id=?',
                        (header_id,)).fetchall()
    if not [r for r in rows if (r['art'] or '').strip()]:
        return 'art'
    if not [r for r in rows if r['model_id'] is not None and not _blank_model_key(r['model_key'])]:
        return 'model'
    return None


def assign_block_for_model(conn, model_id):
    m = conn.execute('SELECT id, model_key FROM model WHERE id=?', (model_id,)).fetchone()
    if not m or _blank_model_key(m['model_key']):
        return 'model'
    n = conn.execute("SELECT COUNT(*) FROM ob_articles WHERE model_id=? AND TRIM(COALESCE(art,''))<>''", (model_id,)).fetchone()[0]
    return None if n else 'art'


def _assign_block_error(block, what=''):
    return {'ok': False, 'code': 'ASSIGN_PRECONDITION', 'missing': block, 'error': ASSIGN_BLOCK_TEXT[block] + (('(%s)' % what) if what else '')}

# ── 已指派的 header 不得因「移走 ART」而失去 ART / Model(Jim 2026-10-13;接指派前置條件)────────────────
#   指派前置條件只擋「指派」這個動作;若指派之後再把 ART 移掉,header 會變成「已指派、卻沒有 ART/Model」,等於繞過前置條件。
#   規則:移走 ART 之後,若 ① 這顆 header 沒有 ART 了(整顆會被清掉,連指派一起消失) 或 ② 原本滿足前置條件、移走後不再滿足
#   (ART 被抽離 Model ⇒ 沒有 Model),而它已指派給人 ⇒ 擋(API 422),錯誤訊息指名【已指派給誰】,要先解除指派再移。
#   ★只擋「由合格變不合格」:匯入來的既有指派(Model 本來就空)不在此限,不因此鎖死整批舊資料。
ASSIGNED_ART_CODE = 'ASSIGNED_ART_REMOVE'


def _assignees_of_header(conn, header_id):
    rows = conn.execute("SELECT u.username, u.display_name FROM ie_assignments a JOIN sys_users u ON u.id=a.user_id "
                        "WHERE a.header_id=? ORDER BY u.username", (header_id,)).fetchall()
    return [{'username': r['username'], 'display_name': r['display_name'] or ''} for r in rows]


def _assigned_art_error(art, header_id, users, why):
    names = '、'.join('%s(%s)' % (u['display_name'] or u['username'], u['username']) for u in users)
    return {'ok': False, 'code': ASSIGNED_ART_CODE, 'art': art, 'header_id': header_id, 'assigned_to': users,
            'error': '不可移走 ART「%s」:這一筆已指派給 %s,移走後它會%s。請先解除指派,再移走。' % (art, names, why)}



def assign_check_header(header_id):
    conn = get_conn()
    try:
        b = assign_block_for_header(conn, header_id)
        return {'ok': True, 'can_assign': b is None, 'missing': b, 'reason': ASSIGN_BLOCK_TEXT.get(b, '')}
    finally:
        conn.close()


def set_ie_assignment(header_id, user_id):
    conn = get_conn()
    try:
        _b = assign_block_for_header(conn, header_id)
        if _b:
            return _assign_block_error(_b, 'header #%s' % header_id)
        conn.execute(
            "INSERT OR IGNORE INTO ie_assignments (header_id, user_id, assigned_at) VALUES (?,?,datetime('now'))",
            (header_id, user_id)
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def remove_ie_assignment(header_id, user_id):
    conn = get_conn()
    conn.execute('DELETE FROM ie_assignments WHERE header_id=? AND user_id=?', (header_id, user_id))
    conn.commit()
    conn.close()
    return {'ok': True}

def get_assigned_header_ids(user_id):
    conn = get_conn()
    rows = conn.execute('SELECT header_id FROM ie_assignments WHERE user_id=?', (user_id,)).fetchall()
    conn.close()
    return [r['header_id'] for r in rows]

def get_header_id_by_process(process_id):
    conn = get_conn()
    row = conn.execute('SELECT header_id FROM ie_process WHERE id=?', (process_id,)).fetchone()
    conn.close()
    return row['header_id'] if row else None

def get_header_id_by_group(group_id):
    conn = get_conn()
    row = conn.execute('SELECT header_id FROM ie_process_group WHERE id=?', (group_id,)).fetchone()
    conn.close()
    return row['header_id'] if row else None

# ── IE Review Workflow ───────────────────────────────────────────────────────

def submit_ie_review(header_id, stage_id, submitted_by, stage_name=None,
                     model_stage_id=None, art=None, eolr=None):
    """編輯員送審：把該鞋型的指定版本送審 → 建 ie_review status=pending。
    同鞋型已有 pending → 擋（一次一筆）。送審審核與鎖定版(is_approved)無關、不動它。

    ★★C-629(S12 四欄:時間／誰／動作／**版本名稱**):★`stage_name` 可由呼叫端直接給。
      ★為什麼要多這個參數:★Model 版 IE 的版本在 `model_ie_stage`(下拉框那一份),
        ★而本函式原本只認 header 路的 `ie_stage` ⇒ ★Model 送審一律 stage_id=None
        ⇒ ★審核記錄的【版本】欄實得印出「**#**」(2026-08-18 幕 7 實得)。
      ★★不把 model_ie_stage 的 id 塞進 `stage_id`:★那一欄的語意是 header 路的版本,
        ★塞進去之後同一欄會有兩種 id,★而讀的人分不出來(D-42 兩份判準同型)。
        ★∴ 只補【名稱】—— ★S12 要的就是名稱。"""
    conn = get_conn()
    try:
        existing = conn.execute(
            "SELECT id FROM ie_review WHERE header_id=? AND status='pending'", (header_id,)
        ).fetchone()
        if existing:
            return {'ok': False, 'error': '已有待審核的送審記錄，請先撤回或等待審核結果'}
        sname = stage_name
        if sname is None and stage_id:
            srow = conn.execute('SELECT stage_name FROM ie_stage WHERE id=?', (stage_id,)).fetchone()
            sname = srow['stage_name'] if srow else None
        # ★★C-643(M045):★`model_stage_id` ＝【Model 路那一版的 id】—— ★另一欄,
        #   ★不與 `stage_id`(header 路 `ie_stage` 的 id)共用(★理由見 M045 的 desc:
        #   同一欄兩種 id ＋ 外鍵指的是別張表 ＋ 名字不是鍵(有兩版都叫「初版」))。
        # ★★C-1296(規格 **51-2c**):★送審那一筆記 `art`。
        #   ★`art=None`(★預設)⇒ ★SQL 與 `M047` 之前★逐字相同 —— ★呼叫端
        #   還沒有人傳 `art`(★入口怎麼取得 `ART` ★規格缺,★已寫 `02_OUT` 要中樞裁)
        #   ⇒ ★★不半套:★沒給就★不寫那一欄,★不自己猜一個 `art` 填進帳裡。
        if art is None:
            rid = conn.execute(
                "INSERT INTO ie_review (header_id, stage_id, stage_name, status, submitted_by,"
                " submitted_at, model_stage_id) "
                "VALUES (?,?,?,'pending',?,datetime('now'),?)",
                (header_id, stage_id, sname, submitted_by, model_stage_id)
            ).lastrowid
        else:
            rid = conn.execute(
                "INSERT INTO ie_review (header_id, stage_id, stage_name, status, submitted_by,"
                " submitted_at, model_stage_id, art) "
                "VALUES (?,?,?,'pending',?,datetime('now'),?,?)",
                (header_id, stage_id, sname, submitted_by, model_stage_id, art)
            ).lastrowid
        if eolr is not None:
            # ★M049:送審記【哪個 EOLR】—— 核准時只鎖這一個
            conn.execute('UPDATE ie_review SET eolr=? WHERE id=?', (int(eolr), rid))
        conn.commit()
        return {'ok': True, 'review_id': rid}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def withdraw_ie_review(header_id, user):
    """編輯員取消審核：把該鞋型的 pending 送審設為 withdrawn（離開待審清單）。"""
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM ie_review WHERE header_id=? AND status='pending' ORDER BY id DESC LIMIT 1",
            (header_id,)).fetchone()
        if not row:
            return {'ok': False, 'error': '沒有待審核的送審可取消'}
        conn.execute(
            "UPDATE ie_review SET status='withdrawn', reviewed_by=?, reviewed_at=datetime('now') WHERE id=?",
            (user, row['id']))
        conn.commit()
        return {'ok': True, 'review_id': row['id']}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def review_unique_key(row):
    """CHG-09／R-LOCK：審核列表唯一值鍵 = Model + ART + EOLR。
    鞋名不算鍵。ART 用送審當時記在 ie_review.art 的組成（art_rec／art）；
    EOLR 優先 ie_review.eolr，缺則 header.eolr。"""
    mk = (row.get('model_key') or '').strip()
    if not mk:
        mk = 'header:%s' % (row.get('header_id') if row.get('header_id') is not None else '')
    art = (row.get('art_rec') or row.get('art') or '')
    art = str(art).replace('、', ',').strip()
    eolr = row.get('eolr')
    if eolr is None or eolr == '':
        eolr_s = ''
    else:
        try:
            eolr_s = str(int(eolr))
        except (TypeError, ValueError):
            eolr_s = str(eolr).strip()
    return '%s|%s|%s' % (mk, art, eolr_s)


def collapse_reviews_to_current(rows):
    """同 Model+ART+EOLR 只留現行一列（禁鞋型／ART 堆歷史並排）。
    選現行優先序：pending → 現行通過(approved 且非 approval_void) → 其餘取最新。
    輸入假定已按 submitted_at DESC, id DESC。歷史列掛在 history_rows（不含現行）。"""
    groups = {}
    order = []
    for r in rows or []:
        k = review_unique_key(r)
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(r)
    out = []
    for k in order:
        g = groups[k]
        pend = [x for x in g if x.get('status') == 'pending']
        live = [x for x in g if x.get('status') == 'approved' and not x.get('approval_void')]
        if pend:
            cur = pend[0]
        elif live:
            cur = live[0]
        else:
            cur = g[0]
        cur = dict(cur)
        cur['review_unique_key'] = k
        hist = [dict(x) for x in g if x.get('id') != cur.get('id')]
        cur['history_rows'] = hist
        cur['history_count'] = len(hist)
        out.append(cur)
    return out


def get_reviews(header_id=None, status=None):
    """送審記錄查詢。status 省略 → 全部（審核歷史）；status='pending' → 待審佇列。
    附 model_name + first art 供顯示。LEFT JOIN 讓孤兒記錄仍查得到。
    CHG-09：多回 eolr（COALESCE review／header）供唯一值鍵 Model+ART+EOLR。"""
    conn = get_conn()
    try:
        q = '''SELECT r.id, r.header_id, r.stage_id, r.model_stage_id, r.stage_name, r.status,
                      r.submitted_by, r.submitted_at, r.reviewed_by, r.reviewed_at, r.reject_reason,
                      r.source,
                      h.model_name, r.art AS art_rec,
                      COALESCE(r.eolr, h.eolr) AS eolr,
                      (SELECT art FROM ob_articles WHERE header_id=r.header_id ORDER BY id LIMIT 1) AS art,
                      -- ★★C-1233(規格 10_SPEC 8-4-24):★多回【Model】那一欄(model_key)。
                      --   ★上面 h.model_name 是【鞋名】(= model.display_name),不是 Model;
                      --   ★8-4-24 要的三個查詢鍵與 5-2 列表頁那三欄逐字同名:鞋名 / Model / ART。
                      --   ★取法與上面那一欄 art 完全對稱(同一張 ob_articles、同一個 ORDER BY id LIMIT 1),
                      --   ★不另發明第二種對應法。LEFT JOIN 的精神照舊:掛不到 model 就回 NULL,不濾掉那一列。
                      (SELECT m.model_key FROM ob_articles a JOIN model m ON a.model_id=m.id
                        WHERE a.header_id=r.header_id ORDER BY a.id LIMIT 1) AS model_key,
                      -- ★B-6:多回 model_id,審核佇列的「查看」才開得到新的 Model 編輯頁
                      (SELECT a.model_id FROM ob_articles a
                        WHERE a.header_id=r.header_id AND a.model_id IS NOT NULL ORDER BY a.id LIMIT 1) AS model_id
               FROM ie_review r LEFT JOIN ob_header h ON r.header_id=h.id
               WHERE 1=1'''
        params = []
        if header_id: q += ' AND r.header_id=?'; params.append(header_id)
        if status:    q += ' AND r.status=?';    params.append(status)
        q += ' ORDER BY r.submitted_at DESC, r.id DESC'
        try:
            rows = conn.execute(q, params).fetchall()
        except Exception:
            # 舊庫缺 ie_review.eolr：退回不含 r.eolr 的 SELECT（仍帶 header.eolr）
            q = q.replace('COALESCE(r.eolr, h.eolr) AS eolr,', 'h.eolr AS eolr,')
            rows = conn.execute(q, params).fetchall()
        out = [dict(r) for r in rows]
        # ★★C-631:★同一版再送審再通過的那幾筆,要把【逐格差異】一起帶回去
        #   —— ★畫面不另外打一支 API:★一列記錄與它的差異是同一件事,分兩次拿會對不齊。
        # ★2a:審核記錄上標「ART 組成已變更」—— 這筆記的 ART 組成 ≠ 該 Model 現在掛的全部 ART
        for r in out:
            r['art_changed'] = False
            try:
                if r.get('art_rec'):
                    _m = conn.execute('SELECT DISTINCT model_id FROM ob_articles WHERE header_id=? '
                                      'AND model_id IS NOT NULL', (r['header_id'],)).fetchone()
                    if _m and r['art_rec'] != model_art_key(conn, _m[0]):
                        r['art_changed'] = True
                    r['art'] = r['art_rec'].replace(',', '、')
            except Exception:
                pass
        dmap = review_cell_diffs([r['id'] for r in out], conn=conn)
        for r in out:
            r['cell_diffs'] = dmap.get(r['id'], [])
        # ★★C-985（G-162 · 規格 `10_SPEC` 8-4-8-b-1 條 1／4／5）：
        #   ★【審核記錄】上【已通過】那一列★畫綠 ⟺ ★那一版★**現在**還是這個 Model 的通過版。
        #   ★權威★只有一份 = 通過帳 `model_ie_stage_approved`（★與下拉綠字、與 `8-2-b-1` 條 1
        #     ★同一份）—— ★這裡★不另外算一份，★口徑逐字沿用 `model_stage_approved_any_at()`。
        #   ★`approval_void` = True ★只表示【★這一列記的「通過」現在已經不算數了】——
        #     ★★它★不改帳：`ie_review` ★一列都沒動（★條 3），★畫面上那四欄的字也照舊。
        #   ★★非 `approved` 的列★恆 False（★條 4：★前端只翻譯，★不再判一次）。
        #   ★★header 路（`model_stage_id` 空／掛不到 Model）★恆 False（★條 5 的盲區，
        #     ★那一路沒有通過帳，而【反審核】對它本來就不成立）。
        hmap = {}
        for hr in conn.execute('SELECT header_id, model_id FROM ob_articles'
                               ' WHERE model_id IS NOT NULL'):
            hmap.setdefault(hr[0], hr[1])
        for r in out:
            void = False
            if r.get('status') == 'approved' and r.get('model_stage_id') is not None:
                mid = hmap.get(r['header_id'])
                if mid is not None:
                    void = model_stage_approved_any_at(
                        mid, r['model_stage_id'], conn=conn) is None
            r['approval_void'] = void
        # ★★C-1298(規格 **51-4** 驗收③):★【原版本 → 新版本】那一格的料。
        #   ★★另一趟查,★不塞進上面那一句主 SELECT:★主 SELECT 一旦缺欄
        #     ★**整頁 500**(★M048 之前的庫),★而這兩欄只影響一格 ⇒
        #     ★缺欄時★一律 None(★畫面印【—】),★審核記錄照樣開得起來。
        try:
            _lmap = {x[0]: (x[1], x[2]) for x in conn.execute(
                'SELECT id, lock_prev_stage_id, lock_prev_stage_name FROM ie_review')}
        except Exception:
            _lmap = {}
        for r in out:
            _lp = _lmap.get(r['id'])
            r['lock_prev_stage_id'] = _lp[0] if _lp else None
            r['lock_prev_stage_name'] = _lp[1] if _lp else None
            # CHG-09／R-LOCK：每列附唯一值鍵，供列表收斂／顯示／排序
            r['review_unique_key'] = review_unique_key(r)
        return out
    finally:
        conn.close()

def approve_review(review_id, reviewer, confirm=None, confirm_other=None):
    """經理確認通過：status→approved。只有 pending 可審（防重複審核）。

    ★★C-647(修 K-6,2026-08-18 實得):★★系統裡曾經有【兩個「通過」入口】做不同的事。
      ① 審核頁 `/ie/reviews`「確認通過」→ 本函式:★原本整支只翻 `ie_review.status`
      ② 編輯頁那顆(字面【鎖定】)→ `lock_model()`:綠字 + 逐格差異 + 收掉 pending
      ⇒ ★走 ① 通過的那一版 ★不會變綠字(★C-646 實得:`model_ie_stage_approved` 0 列/要 1、
        ★editor 端下拉 `data-approved=1` 0 個/要 1)。
    ★★而【哪一個才對】系統自己已經定案:`lock_model` 註解逐字寫
      「待審 →**通過 → 設為鎖定版**→ 已通過」是★**同一個轉移**(05 部二節 #9)
      ⇒ ★① 只做了那個轉移的一半。
    ★★∴ 修法 = ★【Model 路】改走既有的 `lock_model()`,★不另發明第二種「通過」——
      ★形狀與 `unapprove_review()` 完全對稱(它已經是 header→model 查 `ob_articles`
      再呼既有的 `unlock_model()`)。
    ★★header 路(`model_stage_id IS NULL`)★一行不動:★那一路沒有 Model、沒有
      `model_ie_stage_approved`,★原本那一句 UPDATE 就是它的全部。
    ★★EOLR 取【這個 Model 真的存在哪幾版】(`model_eolr_versions()` —— ★總表用的
      就是這一份口徑,BT-16/C-100「版本由操作員存檔時選擇」)。★不寫死 60/120:
      ★寫死等於畫面自己生成一個不存在的版本。
      ★★為什麼是【每一版都設】而不是挑一版:★`unapprove_review()` 走的
      `unlock_model(eolr=None)` 是★把這個 Model ★所有 EOLR 的通過版一起收回
      ⇒ ★通過那一邊只設一版的話,兩邊不對稱(收得回、設不滿)。

    ★★C-1298(規格 `M1_IE\10_SPEC` **51-3**/**51-4**,`C-1292` 已變動):
      ★★`confirm` 這一個參數 = ★51-3 那道【先跳提示】——
      ★【同一行】的口徑★照 **51-2d** 逐字 = `Model` + `ART` + `EOLR`
        (★`ART` 取★這一筆送審記錄上的 `art`(M047);★沒有 ⇒ 空字串,
         ★★與 `lock_model()`/`model_stage_approve()` 的預設★同一鍵 ⇒ ★對得上)。
      ★★`confirm` 不給★而那一行★已有鎖定版 ⇒ ★★**什麼都不動**,★回
        `need_lock_confirm` ——★★回應裡★不帶那一句中文:★C-832(D-42)已裁過
        同一題【同一句話兩份權威表述,第二份必然先過期】⇒ ★那一句★只在
        `review_queue.html` 一份(★51-3 的字串★逐字在那裡)。
      ★★`confirm` 給了 ⇒ ★★**不另造一條「換鎖定版」的路**:既有
        `model_stage_approve()` 那一句 `ON CONFLICT(model_id,art,eolr) DO UPDATE`
        ★本身就是【★原鎖定版解除 ＋ 這一筆成為鎖定版】★同一個交易
        (★它的註解逐字:「設新的自動把舊的換掉,不是先跑一句 DELETE 再 INSERT」)
        ⇒ ★51-4 缺的★只有【帳】:★把【原版本】記進 `ie_review` 那一列。
      ★★【否】那一半(**51-5**)★不在這一支:★它逐字是【照一般駁回流程】
        ⇒ ★走既有 `reject_review()`(★原因必填那道閘★一個字不改),
        ★預設那一句由畫面帶進來(★`manager` 改得動)。
    """
    conn = get_conn()
    try:
        r = conn.execute(
            'SELECT id, header_id, status, model_stage_id FROM ie_review WHERE id=?',
            (review_id,)).fetchone()
        if not r: return {'ok': False, 'error': '送審記錄不存在'}
        if r['status'] != 'pending':
            return {'ok': False, 'error': f'此送審已是「{r["status"]}」，不能重複審核'}
        row = dict(r)
        model_id = None
        if row.get('model_stage_id') is not None:
            m = conn.execute(
                'SELECT DISTINCT model_id FROM ob_articles'
                ' WHERE header_id=? AND model_id IS NOT NULL', (row['header_id'],)).fetchone()
            model_id = m[0] if m else None
        if model_id is None:
            # ★header 路 ＝ 原本那一句 UPDATE，一行不動。
            conn.execute(
                "UPDATE ie_review SET status='approved', reviewed_by=?, reviewed_at=datetime('now') WHERE id=?",
                (reviewer, review_id))
            conn.commit()
            return {'ok': True}
        eolrs = model_eolr_versions(conn).get(int(model_id), [])
        # ★★M049(修正單 ⑤⑥):送審那一筆有記 EOLR ⇒ 只審/鎖【那一個 EOLR】,
        #   提示也只看那一個(60 鎖定後 120 送審核准不跳提示);舊列(NULL)沿用舊行為。
        try:
            _re = conn.execute('SELECT eolr FROM ie_review WHERE id=?', (review_id,)).fetchone()
            if _re and _re[0] is not None:
                eolrs = [int(_re[0])]
        except Exception:
            pass
        # ★★C-1298(規格 **51-3**;判斷單位照 **51-2d** = Model + ART + EOLR):
        #   ★★這一行★已有鎖定版嗎 —— ★權威只有一份 = 通過帳
        #     `model_ie_stage_approved`(★與下拉綠字、與 `approval_void` 同一份),
        #     ★這裡★不另外算一份,★口徑逐字沿用 `model_stage_approved_row()`。
        #   ★`art` 取這一筆送審記錄上的那一格(M047 加的欄;★`approve` 這一條路
        #     ★從 `C-1296` 起★本來就要 M047 —— `model_stage_approve()` 的 INSERT
        #     ★已經寫死三鍵 ⇒ ★這裡★不再另加一道容忍)。
        _art = (conn.execute('SELECT art FROM ie_review WHERE id=?',
                             (review_id,)).fetchone() or [''])[0] or ''
        # ★2a:送審之後 ART 組成又變了 ⇒ 這一筆送的是舊的唯一值 ⇒ 不能核准,要重新送審
        if _art and _art != model_art_key(conn, model_id):
            return {'ok': False, 'art_changed': True,
                    'error': 'ART 組成已變更(送審時:%s;現在:%s),請重新送審'
                             % (_art, model_art_key(conn, model_id) or '(無)')}
        _prev = []
        for _e in (eolrs or []):
            _pr = model_stage_approved_row(model_id, _e, conn=conn, art=_art)
            if not _pr:
                continue
            _nm = conn.execute('SELECT stage_name FROM model_ie_stage WHERE id=?',
                               (_pr['stage_id'],)).fetchone()
            _prev.append({'eolr': int(_e), 'stage_id': _pr['stage_id'],
                          'stage_name': (_nm[0] if _nm else None),
                          'approved_at': _pr['approved_at']})
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()
    # ★★C-1298(規格 **51-3** 逐字【先跳提示】):★★沒帶 `confirm` ★而這一行
    #   ★已有鎖定版 ⇒ ★★一個位元都不動(★`lock_model()` 還沒被呼到)。
    #   ★★回應裡★不帶那一句中文(★理由見 docstring:C-832 / D-42)——
    #     ★畫面拿 `need_lock_confirm` 這一格去跳 51-3 那個提示。
    if _prev and not confirm:
        return {'ok': False, 'need_lock_confirm': True,
                'model_id': model_id, 'review_id': review_id,
                'stage_id': row['model_stage_id'], 'art': _art,
                'eolrs': eolrs, 'prev_locked': _prev}
    # ★★Model 路：走既有的 `lock_model()`（★`_close_pending_reviews` 會把這一筆
    #   pending 一起收成 approved ＋ 記 reviewed_by/at ⇒ ★不必再自己 UPDATE 一次）。
    # ★★C-1298:★`art` 往下傳 —— ★不傳的話【量的時候用三鍵、寫的時候用空字串】
    #   ⇒ ★提示跳得出來而換的是另一列(★兩個口徑分開 = 09_失敗紀錄那一型)。
    # ★★第 3a 條(Jim 10-07 ⑨⑩):第 3 條按【是】之後,若【另一個 EOLR】也有鎖定版 ⇒ 再問一次。
    #   工序資料兩個 EOLR 共用一份(eolr=0),改一邊 = 兩邊都變,另一個 EOLR 的鎖定版
    #   已不代表它當初審過的內容。★沒有另一個鎖定版 ⇒ 不問;★兩個提示都沒答完 ⇒ 一個位元都不動。
    _other = []
    if _prev and len(eolrs or []) == 1:
        _oc = get_conn()
        try:
            for _o in _oc.execute(
                    'SELECT eolr, stage_id FROM model_ie_stage_approved '
                    "WHERE model_id=? AND eolr<>? AND (art=? OR art='')",
                    (model_id, int(eolrs[0]), _art)).fetchall():
                if int(_o[1]) == int(row['model_stage_id'] or 0):
                    continue          # 另一個 EOLR 鎖的就是同一版 ⇒ 內容沒變,不用問
                _nm = _oc.execute('SELECT stage_name FROM model_ie_stage WHERE id=?', (_o[1],)).fetchone()
                _other.append({'eolr': int(_o[0]), 'stage_id': int(_o[1]),
                               'stage_name': (_nm[0] if _nm else None)})
        finally:
            _oc.close()
    if _other and confirm_other is None:
        return {'ok': False, 'need_other_confirm': True, 'model_id': model_id,
                'review_id': review_id, 'this_eolr': int(eolrs[0]), 'other': _other}
    res = lock_model(model_id, user=reviewer, note='審核頁「確認通過」',
                     eolr=(eolrs or None), stage_id=row['model_stage_id'], art=_art)
    if not res.get('ok'):
        return res
    _out = {'ok': True, 'model_id': model_id, 'review_id': review_id,
            'stage_id': row['model_stage_id'], 'eolrs': eolrs,
            'locked': res.get('count', 0), 'approved': res.get('approved')}
    if _other and confirm_other:
        _uc = get_conn()
        try:
            for _o in _other:
                model_stage_unapprove(model_id, _o['eolr'])
                # ★審核記錄多一列(誰 / 何時 / 哪一版 / 哪個 EOLR / 原因),狀態 = unapproved(與反審核同一種)
                _uc.execute(
                    "INSERT INTO ie_review (header_id, stage_id, stage_name, status, submitted_by,"
                    " submitted_at, reviewed_by, reviewed_at, reject_reason, model_stage_id, art, eolr)"
                    " VALUES (?,NULL,?,'unapproved',?,datetime('now'),?,datetime('now'),?,?,?,?)",
                    (row['header_id'], _o['stage_name'], reviewer or '', reviewer or '',
                     '因另一 EOLR 換版而解除', _o['stage_id'], _art or None, _o['eolr']))
            _uc.commit()
            _out['other_unlocked'] = [_o['eolr'] for _o in _other]
        except Exception as _ex:
            _out['other_unlock_error'] = '%s: %s' % (type(_ex).__name__, _ex)
        finally:
            _uc.close()
    elif _other:
        _out['other_kept'] = [_o['eolr'] for _o in _other]
    # ★★C-1298(規格 **51-4** 逐字【兩件事一起寫進審核記錄(誰 / 何時 / 原版本 → 新版本)】):
    #   ★【誰 / 何時】`_close_pending_reviews()` 已經寫進同一列(`reviewed_by`/`reviewed_at`);
    #   ★★缺的是【原版本】⇒ ★記在★同一列(★51-4 驗收③ 逐字要【同一筆】看得到)。
    #   ★不吞:記不成要★說出來(★`ok` 仍 True —— 通過本身成立,★與 C-831 同一個方向)。
    if _prev:
        _names = []
        for _p in _prev:
            _n = _p.get('stage_name') or ('#%s' % _p.get('stage_id'))
            if _n not in _names:
                _names.append(_n)
        _out['lock_prev'] = _prev
        _c = get_conn()
        try:
            _c.execute('UPDATE ie_review SET lock_prev_stage_id=?,'
                       ' lock_prev_stage_name=? WHERE id=?',
                       (_prev[0]['stage_id'], '、'.join(_names), review_id))
            _c.commit()
        except Exception as _ex:
            _out['lock_log_error'] = '%s: %s' % (type(_ex).__name__, _ex)
        finally:
            _c.close()
    # ★★C-831(G-79 R-3 ②):★這一支★自己重組一個 dict ⇒
    #   ★★`lock_model()` 帶回來的【帳沒記成】那幾格會在這裡被丟掉
    #   ⇒ ★審核頁那一條路又回到【什麼都看不見】。★∴ 逐格轉過來。
    #   ★C-832:`notice` 已從 `lock_model()` 收掉 ⇒ 這一列也拿掉,
    #     ★留著等於留一條【下次順手把它貼回去】的路。
    for _k in ('error_key', 'error_args', 'spec_error', 'snapshot_errors'):
        if res.get(_k) is not None:
            _out[_k] = res[_k]
    return _out

def reject_review(review_id, reviewer, reason):
    """經理駁回：status→rejected + 原因。只有 pending 可審。不動 is_approved(鎖定版)。

    ★★C-681（Jim M-3 逐字「駁回原因必填（不填按不下去）」）：★原因擋在**這裡**。
      ★2026-08-19 實得：真畫面空白按下去擋得住（`AtlasDialog` 回「請輸入內容」、DB 沒變），
        ★但**直呼 API 帶 `reason:''` → 200，那一筆真的變成 rejected、`reject_reason` 是空字串**
        ⇒ 交付前自檢 A5 三個數字（入口 0／API 403-405-409／DB 沒改）★第二、三個都不成立。
      ★為什麼擋在資料層而不是只擋在路由：`reject_review()` 是「駁回」這件事的唯一入口，
        必填擋在它身上，之後任何新畫面／新路由接上來都自動有；擋在路由上就只保得住那一條路。
      ★空白的駁回原因 ＝ 編輯者收到的只有「被駁回」三個字，無從修起 —— 這正是必填的理由。
    """
    if not str(reason or '').strip():
        return {'ok': False, 'error': '駁回原因必填'}
    conn = get_conn()
    try:
        r = conn.execute("SELECT status FROM ie_review WHERE id=?", (review_id,)).fetchone()
        if not r: return {'ok': False, 'error': '送審記錄不存在'}
        if r['status'] != 'pending':
            return {'ok': False, 'error': f'此送審已是「{r["status"]}」，不能重複審核'}
        conn.execute(
            "UPDATE ie_review SET status='rejected', reviewed_by=?, reviewed_at=datetime('now'), reject_reason=? WHERE id=?",
            (reviewer, reason, review_id))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def unapprove_review(review_id, reviewer=''):
    """★★反審核（Jim 2026-08-18 口述 S12）：manager 從【已審核的明細】把通過收回。

    ★**不重造**：「把通過收回」這件事本身走既有的 `unlock_model()` ——
      它同時清 `model_ie_stage_approved`（★下拉框的綠字讀的就是那張表）、
      解掉各 header 的鎖定、並把還掛著的 pending 收成 withdrawn。
      系統裡只有一種「把通過收回」，不另發明第二種。
    ★本函式只多做一件既有函式沒有的事：★**在審核記錄裡多留一列**
      （時間／誰／反審核／版本名稱，S12 四欄）—— 不留的話「誰在什麼時候
      把哪一版收回」在帳上不存在，而 S12 寫明這關係到未來責任的追查。
    ★留法是 **INSERT 一列**，不是把原本那一列改掉：原本那一列是「通過」這件事
      發生過的證據，改掉它等於改帳（與 `_close_pending_reviews` 只動 pending 同一個方向）。
    ★狀態機：`model_review_state()` 逐 header 取最新那一筆 ——
      最新變成 `unapproved` ⇒ 不是 pending／rejected／approved ⇒ 回到 **draft**
      ＝ 工單 7-6 的「回到可指派的狀況」。
    """
    conn = get_conn()
    try:
        r = conn.execute(
            'SELECT id, header_id, stage_id, model_stage_id, stage_name, status,'
            ' submitted_by, submitted_at FROM ie_review WHERE id=?', (review_id,)).fetchone()
        if not r:
            return {'ok': False, 'error': '送審記錄不存在'}
        if r['status'] != 'approved':
            return {'ok': False,
                    'error': '只有「已通過」的那一筆能反審核（這一筆是「%s」）' % r['status']}
        row = dict(r)
        mrow = conn.execute(
            'SELECT DISTINCT model_id FROM ob_articles'
            ' WHERE header_id=? AND model_id IS NOT NULL', (row['header_id'],)).fetchone()
        model_id = mrow[0] if mrow else None
        # ★★C-986（G-163 · 規格 `10_SPEC` 8-4-8-c-1 條 3）：
        #   ★上面那道 `r['status'] != 'approved'` ★問的是【★這一列的 status】，
        #   ★而【反審核】★不改那一列（8-4-8-b 條 3：★它是帳，★另外插一列）
        #   ⇒ ★★同一列★永遠是 `approved` ⇒ ★★它★永遠攔不住第二次。
        # ★C-986 段 A 實得（沙盒）：對一顆【已經不是通過版】的列再按一次 ⇒
        #   **HTTP 200** · `ok=True` · 帳上★多一列【反審核】，
        #   ★★而它★實際收回 **0** 筆（通過帳 2 列 → 2 列）＝ ★★一列假帳。
        # ★★這一句★不是新的防呆 —— ★★上面那道守衛★本來就在，★而它自己的錯誤訊息
        #   ★逐字寫著【只有「已通過」的那一筆能反審核】⇒ ★它★說的與★它★做的
        #   ★不是同一件事；★這一刀★只把【做的】改成【說的】。
        # ★權威★不另立第三份：★逐字沿用 `model_stage_approved_any_at()`
        #   （★與下拉綠字 `8-2-b`、與審核記錄顏色 `8-4-8-b` ★同一份）。
        # ★★盲區（條 5）：`model_stage_id` 空的那一路★沒有通過帳可讀 ⇒ ★★不判，
        #   ★照舊往下走（★它更早就會回【找不到對應的 Model】）。
        void = False
        if model_id is not None and row.get('model_stage_id') is not None:
            void = model_stage_approved_any_at(
                model_id, row['model_stage_id'], conn=conn) is None
    finally:
        conn.close()
    if not model_id:
        return {'ok': False, 'error': '這一筆送審記錄找不到對應的 Model'}
    if void:
        # ★`conflict` ⇒ `_ie_write_result()` 回 **409**（業務規則擋）——
        #   ★★不是 403：403 是角色閘，★而 manager ★有★這個職權（F-016）。
        return {'ok': False, 'conflict': True,
                'error': '這一版現在已經不是這個 Model 的通過版，不能再反審核一次'}
    res = unlock_model(model_id, user=reviewer)
    if not res.get('ok'):
        return res
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO ie_review (header_id, stage_id, stage_name, status,"
            " submitted_by, submitted_at, reviewed_by, reviewed_at)"
            " VALUES (?,?,?,'unapproved',?,?,?,datetime('now'))",
            (row['header_id'], row['stage_id'], row['stage_name'],
             row['submitted_by'], row['submitted_at'], reviewer or ''))
        new_id = cur.lastrowid
        # ★2a:反審核那一列也要記 ART 組成(與 EOLR)—— ART 欄不得留空
        conn.execute('UPDATE ie_review SET art=(SELECT art FROM ie_review WHERE id=?),'
                     ' eolr=(SELECT eolr FROM ie_review WHERE id=?) WHERE id=?',
                     (review_id, review_id, new_id))
        conn.commit()
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()
    return {'ok': True, 'model_id': model_id, 'review_id': review_id,
            'unapproved_review_id': new_id, 'unlocked': res.get('count', 0)}


# ── IE Stage Approval / 鎖定版 (Step 2) ───────────────────────────────────────

def set_stage_approved(stage_id, header_id, set_by=None, note=''):
    """設鎖定版(對外基準)：同 header 只一個 is_approved=1，設新的自動解舊的，
    並記一筆 lock_history 供追溯。"""
    conn = get_conn()
    try:
        # 確認該 stage 屬於此 header
        srow = conn.execute(
            'SELECT stage_name FROM ie_stage WHERE id=? AND header_id=?',
            (stage_id, header_id)).fetchone()
        if not srow:
            return {'ok': False, 'error': '版本不存在'}
        conn.execute('UPDATE ie_stage SET is_approved=0 WHERE header_id=?', (header_id,))
        conn.execute('UPDATE ie_stage SET is_approved=1 WHERE id=? AND header_id=?', (stage_id, header_id))
        conn.execute(
            'INSERT INTO lock_history (header_id, stage_id, stage_name, effective_at, set_by, note) '
            "VALUES (?,?,?,datetime('now','localtime'),?,?)",
            (header_id, stage_id, srow['stage_name'], set_by or '', note or ''))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def unlock_stage(header_id, user=None):
    """解鎖：把該 header 的鎖定版解除(is_approved 全設 0)。限 admin/manager 呼叫。"""
    conn = get_conn()
    try:
        conn.execute('UPDATE ie_stage SET is_approved=0 WHERE header_id=?', (header_id,))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_lock_history(header_id):
    """鎖定版變更歷史(最新在前)。"""
    conn = get_conn()
    try:
        rows = conn.execute(
            'SELECT id, stage_id, stage_name, effective_at, set_by, note '
            'FROM lock_history WHERE header_id=? ORDER BY id DESC',
            (header_id,)).fetchall()
        return {'ok': True, 'history': [dict(r) for r in rows]}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'history': []}
    finally:
        conn.close()


def ie_stage_ever_approved(stage_id, header_id, conn=None):
    """★★C-1037(規格 10_SPEC 8-4-19【二】【四】順序 3):★這一版【曾經鎖定過】嗎。

    ★【裁定 5】Jim 2026-08-18 第 5 條逐字:「★未審核通過的可刪;★已通過的、
      ★以及★通過後又反審核的版本,★都不能刪」——【功能 29】驗收 ③ 逐字說這一件最易漏。
    ★header 路的【通過】=【鎖定版】(`ie_stage.is_approved=1`,★8-4-17【三】已機械證),
      ★【反審核】=【解鎖】。
    ★★為什麼看 `lock_history`(★這一條是本函式存在的全部理由):
      ★`set_stage_approved()` 每鎖一次 INSERT 一列 `lock_history`;
      ★而 `unlock_stage()` 逐字只做 `UPDATE ie_stage SET is_approved=0`,★一列都不刪
      ⇒ ★★【鎖過、又解鎖】那一種★在 `lock_history` 上★留得住。
      ★只看 `is_approved` 的話,那一種會變成【查無紀錄】⇒ 變成可刪,★而裁定 5 說不能刪。
    ★★本支★★不看 `is_approved` —— ★那是【現在】那一把尺(★delete 的順序 2 在管);
      ★本支管的是【曾經】⇒ ★★兩把尺分開,★不合成一支。
    ★★不共用活路那一支 `model_stage_ever_approved()` —— ★兩張表不同
      (★那一支吃 `model_ie_stage` / `model_ie_stage_approved`);
      ★用一支兼差兩件事,哪天其中一邊動了,★另一邊會安靜地跟著錯(C-1033 逐字)。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        r = c.execute('SELECT 1 FROM lock_history WHERE header_id=? AND stage_id=? LIMIT 1',
                      (header_id, int(stage_id))).fetchone()
        return r is not None
    except Exception:
        return False
    finally:
        if own:
            c.close()


def delete_ie_stage(stage_id, header_id, user=None):
    """版本控制 Step 3: 刪除版本（含保護）。
    保護：鎖定版不能刪(先解鎖)、至少留一個版本。
    乾淨刪：只刪被指定那一版的 工序 + 合併群組 + stage 本體，不動別版。
    權限(admin/manager)由路由 _require_manager 把關。

    ★★C-1035(規格 8-4-17):★上面那一句【權限(admin/manager)…_require_manager】
      ★已被取代 —— ★原文不刪。★現在的閘是 `_require_stage_deleter()`(★只有 data_entry)。
    ★★C-1037(規格 8-4-19【四】):★每一個失敗出口都帶 `code`,★由路由換成 HTTP 狀態 ——
      ★順序寫死:1 不存在 404 / 2 現行鎖定版 409 / 3 ★曾經鎖定過 409(裁定 5)/
      4 至少留一版 409 / 5 例外 400。
      ★★3 排在 4 之前:①裁定 5 是 Jim 的裁定,【至少留一版】查無 Jim 出處 ⇒ 位階高的先判;
      ②排在後面的話,現有那 2 列會永遠先被【至少留一版】擋掉 ⇒ 裁定 5 那一層
      變成【母體 0 的恆綠】,★量不到也證不出來。"""
    conn = get_conn()
    try:
        srow = conn.execute(
            'SELECT stage_name, COALESCE(is_approved,0) AS is_approved '
            'FROM ie_stage WHERE id=? AND header_id=?',
            (stage_id, header_id)).fetchone()
        if not srow:
            # ★★C-1037(8-4-19【四】順序 1):★15-4 逐字【404 資源不存在】;★活路同一口徑。
            #   ★舊那一行(★原文不刪,★整行留成註解,★不得留成活碼):
            #       return {'ok': False, 'error': '版本不存在'}
            return {'ok': False, 'code': 404, 'error': '版本不存在'}
        if srow['is_approved']:
            # ★★C-1037(8-4-19【四】順序 2):★15-4 逐字【409 動鎖定版】＋功能 29 驗收 ②。
            #   ★舊那一行(★原文不刪):
            #       return {'ok': False, 'error': '這是鎖定版，請先解鎖再刪除', 'locked': True}
            return {'ok': False, 'code': 409,
                    'error': '這是鎖定版，請先解鎖再刪除', 'locked': True}
        # ★★C-1037(8-4-19【四】順序 3):★★【裁定 5】那一層 —— ★C-1037 之前整支沒有它
        #   (G-209)。★★這一塊★必須排在下面【至少留一版】之前,★理由見本支 docstring。
        if ie_stage_ever_approved(stage_id, header_id, conn=conn):
            return {'ok': False, 'code': 409, 'ever_approved': True,
                    'error': '「%s」已經鎖定過，不能刪除（解鎖之後也一樣）'
                             % (srow['stage_name'] or stage_id)}
        total = conn.execute(
            'SELECT COUNT(*) FROM ie_stage WHERE header_id=?', (header_id,)).fetchone()[0]
        if total <= 1:
            # ★★C-1037(8-4-19【四】順序 4):★功能 29 驗收 ② 逐字【409 才是業務規則擋】。
            #   ★舊那一行(★原文不刪):
            #       return {'ok': False, 'error': '至少需保留一個版本，不能刪除', 'last_one': True}
            return {'ok': False, 'code': 409,
                    'error': '至少需保留一個版本，不能刪除', 'last_one': True}
        # 乾淨刪：只刪這一版的資料
        n_proc  = conn.execute('DELETE FROM ie_process WHERE stage_id=? AND header_id=?',
                               (stage_id, header_id)).rowcount
        n_group = conn.execute('DELETE FROM ie_process_group WHERE stage_id=? AND header_id=?',
                               (stage_id, header_id)).rowcount
        conn.execute('DELETE FROM ie_stage WHERE id=? AND header_id=?', (stage_id, header_id))
        conn.commit()
        return {'ok': True, 'deleted_stage': stage_id, 'stage_name': srow['stage_name'],
                'deleted_processes': n_proc, 'deleted_groups': n_group}
    except Exception as e:
        # ★★C-1037(8-4-19【四】順序 5):★與活路同一口徑(★例外 = 400)。
        #   ★舊那一行(★原文不刪):
        #       return {'ok': False, 'error': str(e)}
        return {'ok': False, 'code': 400, 'error': str(e)}
    finally:
        conn.close()

# ── IE ART management ────────────────────────────────────────────────────────
# ★`add_art_to_header` 定義在下方「★c-2c 修復」段（與 `add_art_to_model` 同檔、
#   含 IE-O04 跨 Model 擋掛）。此處不留第二份舊實作，避免後定義覆蓋前定義時漏改。

def update_ie_header_season(header_id, season):
    conn = get_conn()
    conn.execute("UPDATE ob_header SET season=?, updated_at=datetime('now') WHERE id=?", (season, header_id))
    conn.commit()
    conn.close()
    return {'ok': True}

def update_ie_header_eolr(header_id, eolr):
    if int(eolr) not in (60, 120):
        return {'ok': False, 'error': 'eolr must be 60 or 120'}
    conn = get_conn()
    try:
        for r in conn.execute('SELECT art, model_id FROM ob_articles WHERE header_id=? AND model_id IS NOT NULL', (header_id,)).fetchall():
            ex = _unique_find(conn, r['model_id'], r['art'], int(eolr), exclude=[(r['art'], header_id)])
            if ex:                                      # 防呆:改 EOLR 會讓同 Model 同 ART 出現兩筆同 EOLR → 擋,指名哪一筆
                return _unique_dup_error(r['art'], ex)
        conn.execute("UPDATE ob_header SET eolr=?, updated_at=datetime('now') WHERE id=?", (int(eolr), header_id))
        conn.commit()
    except sqlite3.IntegrityError as e:
        conn.rollback()
        return {'ok': False, 'code': 'UNIQUE_DUP', 'error': '此 Model + ART + EOLR 已存在(資料庫兜底擋下):%s' % e}
    finally:
        conn.close()
    return {'ok': True}

def update_ie_header_material(header_id, material):
    conn = get_conn()
    conn.execute("UPDATE ob_header SET material=?, updated_at=datetime('now') WHERE id=?", (material, header_id))
    conn.commit()
    conn.close()
    return {'ok': True}

def update_ie_header_meta(header_id, season=None, material=None):
    parts, vals = [], []
    if season  is not None: parts.append("season=?");   vals.append(season)
    if material is not None: parts.append("material=?"); vals.append(material)
    if not parts:
        return {'ok': False, 'error': 'nothing to update'}
    conn = get_conn()
    conn.execute(f"UPDATE ob_header SET {','.join(parts)}, updated_at=datetime('now') WHERE id=?",
                 vals + [header_id])
    conn.commit()
    conn.close()
    return {'ok': True}

# ── DS-03 OB ────────────────────────────────────────────────────────────────

def save_ob_record(data):
    conn = get_conn()
    try:
        h   = data.get('header', {})
        art = h.get('art', '').strip()
        eolr = int(h.get('eolr', 60))
        run  = int(h.get('run', 1))
        if not art:
            return {'ok': False, 'error': 'ART is required'}

        ts = now_iso()
        art_row = conn.execute(
            '''SELECT a.header_id FROM ob_articles a
               JOIN ob_header h ON h.id = a.header_id
               WHERE a.art=? AND h.eolr=? AND h.run=?''',
            (art, eolr, run)
        ).fetchone()

        is_new = art_row is None
        if art_row:
            header_id = art_row['header_id']
            conn.execute(
                '''UPDATE ob_header SET model_name=?, season=?, material=?, category=?, updated_at=?
                   WHERE id=?''',
                (h.get('model',''), h.get('season',''), h.get('material',''),
                 h.get('category',''), ts, header_id)
            )
            conn.execute('DELETE FROM ob_rows WHERE header_id=?', (header_id,))
            conn.execute('DELETE FROM ob_epph  WHERE header_id=?', (header_id,))
        else:
            cur = conn.execute(
                '''INSERT INTO ob_header (model_name, season, material, category, eolr, run, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?)''',
                (h.get('model',''), h.get('season',''), h.get('material',''),
                 h.get('category',''), eolr, run, ts, ts)
            )
            header_id = cur.lastrowid
            conn.execute(
                'INSERT OR IGNORE INTO ob_articles (header_id, art) VALUES (?,?)',
                (header_id, art)
            )

        ep = data.get('epph', {})
        conn.execute(
            'INSERT INTO ob_epph (header_id, cutting, stitching, assembly, stock) VALUES (?,?,?,?,?)',
            (header_id,
             float(ep.get('cutting') or 0), float(ep.get('stitching') or 0),
             float(ep.get('assembly') or 0), float(ep.get('stock') or 0))
        )

        sheets = data.get('sheets', {})
        rows_to_insert = []
        for sheet_key, rows in sheets.items():
            for i, r in enumerate(rows):
                rows_to_insert.append((
                    header_id, sheet_key, i,
                    r.get('partViet',''), r.get('partZh',''), r.get('matCat',''),
                    float(r.get('layers') or 0), float(r.get('qtyPr') or 0),
                    float(r.get('knives') or 0), float(r.get('ct') or 0),
                    float(r.get('allowance') or 10), float(r.get('st') or 0),
                    float(r.get('ops') or 0), float(r.get('marking') or 0),
                    float(r.get('skiving') or 0), float(r.get('attaching') or 0),
                    float(r.get('edgePaint') or 0), float(r.get('heatPress') or 0),
                ))
        conn.executemany(
            '''INSERT INTO ob_rows
               (header_id, sheet_key, row_order, part_viet, part_zh, mat_cat,
                layers, qty_pr, knives, ct, allowance, st, ops,
                marking, skiving, attaching, edge_paint, heat_press)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            rows_to_insert
        )

        conn.commit()
        return {'ok': True, 'header_id': header_id, 'new': is_new}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def load_ob_record(art, eolr, run):
    conn = get_conn()
    try:
        row = conn.execute(
            '''SELECT h.* FROM ob_header h
               JOIN ob_articles a ON a.header_id = h.id
               WHERE a.art=? AND h.eolr=? AND h.run=?''',
            (art, int(eolr), int(run))
        ).fetchone()
        if not row:
            return {'ok': False, 'error': 'Record not found'}

        header_id = row['id']
        header = dict(row)
        header['art'] = art
        header['model'] = header.get('model_name', '')
        arts = [r['art'] for r in conn.execute(
            'SELECT art FROM ob_articles WHERE header_id=? ORDER BY id', (header_id,)
        ).fetchall()]
        header['arts'] = arts

        ep_row = conn.execute('SELECT * FROM ob_epph WHERE header_id=?', (header_id,)).fetchone()
        epph = dict(ep_row) if ep_row else {}

        db_rows = conn.execute(
            'SELECT * FROM ob_rows WHERE header_id=? ORDER BY sheet_key, row_order',
            (header_id,)
        ).fetchall()

        sheets = {}
        for r in db_rows:
            k = r['sheet_key']
            if k not in sheets:
                sheets[k] = []
            sheets[k].append({
                'partViet': r['part_viet'], 'partZh': r['part_zh'], 'matCat': r['mat_cat'],
                'layers': r['layers'], 'qtyPr': r['qty_pr'], 'knives': r['knives'],
                'ct': r['ct'], 'allowance': r['allowance'], 'st': r['st'], 'ops': r['ops'],
                'marking': r['marking'], 'skiving': r['skiving'], 'attaching': r['attaching'],
                'edgePaint': r['edge_paint'], 'heatPress': r['heat_press'],
            })

        return {'ok': True, 'header': header, 'epph': epph, 'sheets': sheets}
    finally:
        conn.close()


def list_ob_records():
    conn = get_conn()
    try:
        rows = conn.execute(
            '''SELECT a.art, h.season, h.model_name AS model, h.eolr, h.run, h.updated_at
               FROM ob_articles a
               JOIN ob_header h ON h.id = a.header_id
               ORDER BY h.updated_at DESC, a.id ASC'''
        ).fetchall()
        return {'ok': True, 'records': [dict(r) for r in rows]}
    finally:
        conn.close()


def delete_ob_record(art, eolr, run):
    conn = get_conn()
    try:
        art_row = conn.execute(
            '''SELECT a.id, a.header_id FROM ob_articles a
               JOIN ob_header h ON h.id = a.header_id
               WHERE a.art=? AND h.eolr=? AND h.run=?''',
            (art, int(eolr), int(run))
        ).fetchone()
        if art_row:
            header_id = art_row['header_id']
            conn.execute('DELETE FROM ob_articles WHERE id=?', (art_row['id'],))
            remaining = conn.execute(
                'SELECT COUNT(*) FROM ob_articles WHERE header_id=?', (header_id,)
            ).fetchone()[0]
            if remaining == 0:
                # ★D-R12-01（實得，非推論）：這裡原本只刪 ob_epph／ob_rows／ob_header，
                #   **IE 側一個都沒刪** → 129 真形狀庫留下 180 筆孤兒列（header 42、85）：
                #   ie_process 58／allocation_item 116／ie_stage 2／ie_assignments 2／ie_edit_log 2。
                #   同一個檔裡的 `_purge_header()` 一直都是完整的，**這條路徑就是沒用它**。
                #   ∴ 修法 ＝ 改用既有那份（不重造第二份刪除清單——兩份遲早再分歧一次）。
                _purge_header(conn, header_id)
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def list_ie_records(header_ids=None):
    """Return ob_header rows with ARTs and MP values. header_ids filters to specific ids."""
    conn = get_conn()
    try:
        # One row per (model_name, eolr): keep the header with the latest created_at.
        # ROW_NUMBER over a CTE — avoids the correlated subquery that mis-filtered
        # against ob_epph on the LEFT JOIN. LEFT JOIN kept so headers without an
        # ob_epph row still appear (cutting/stitching just come back NULL).
        base_q = '''
            WITH ranked AS (
                SELECT h.id, h.model_name, h.eolr, h.season, h.material,
                       ROW_NUMBER() OVER (
                           PARTITION BY h.model_name, h.eolr
                           ORDER BY h.created_at DESC, h.id DESC
                       ) AS rn
                FROM ob_header h
            )
            SELECT r.id, r.model_name, r.eolr, r.season, r.material,
                   e.cutting, e.stitching, e.assembly, e.stock, e.source
            FROM ranked r
            LEFT JOIN ob_epph e ON e.header_id = r.id
            WHERE r.rn = 1
        '''
        if header_ids is not None:
            if not header_ids:
                return {'ok': True, 'records': []}
            placeholders = ','.join('?' * len(header_ids))
            base_q += f' AND r.id IN ({placeholders})'
            rows = conn.execute(base_q + ' ORDER BY r.model_name, r.eolr, r.id', header_ids).fetchall()
        else:
            rows = conn.execute(base_q + ' ORDER BY r.model_name, r.eolr, r.id').fetchall()
        result = []
        for r in rows:
            # Task O-1：一筆 record 代表整組 (model_name, eolr) 兄弟 header（上面 rn=1 收斂），
            # 所以 ART 要取整組兄弟的聯集；只取 rn=1 那顆 header 的話，兄弟 header 上的 ART
            # 在列表與「移除 ART」選單都看不到，使用者永遠刪不掉。
            # model_name/eolr 用 IS 比對（NULL 也要成組），與上面 PARTITION BY 的分組語意一致。
            # M022 Model 車 v2：ART 同時帶出歸屬 Model（model_id/key/display）+ header_id（供左鍵移轉定位）。
            # art~header 於 (model_name,eolr) 組內 1:1，MAX 取一致值；未分配 ART model_* 為 NULL(可空)。
            art_rows = conn.execute(
                '''SELECT a.art AS art, MIN(a.id) AS aid,
                          MAX(a.header_id) AS header_id, MAX(a.model_id) AS model_id,
                          MAX(m.model_key) AS model_key, MAX(m.display_name) AS model_display,
                          MAX(m.cutting_mp)   AS m_cutting_mp,
                          MAX(m.stitching_mp) AS m_stitching_mp,
                          MAX(m.assembly_mp)  AS m_assembly_mp,
                          MAX(m.stock_mp)     AS m_stock_mp
                     FROM ob_articles a
                     JOIN ob_header  h2 ON h2.id = a.header_id
                     LEFT JOIN model m ON m.id = a.model_id
                    WHERE h2.model_name IS ? AND h2.eolr IS ?
                    GROUP BY UPPER(TRIM(a.art))
                    ORDER BY MIN(a.id)''',
                (r['model_name'], r['eolr'])
            ).fetchall()
            arts = [x['art'] for x in art_rows]
            art_models = [{'art': x['art'], 'header_id': x['header_id'], 'model_id': x['model_id'],
                           'model_key': x['model_key'], 'model_display': x['model_display']} for x in art_rows]
            # ★每個 Model 各自一組 MP（Jim 真機驗出 2026-07-31）：
            #   本列的 `cutting/stitching/assembly/stock` 是**舊層**（ob_epph，鍵＝header＝鞋名+EOLR）——
            #   同一個 (鞋名, EOLR) 底下若有多個 Model，它們**被迫共用那一組數字**，這正是要修的病。
            #   `models` 則是**每個 Model 自己的四段 MP**（model 表，M026＋M027），
            #   畫面照這個陣列一個 Model 畫一列，就地填就是填那個 Model 的。
            #   ★未掛 Model 的 ART 不會產生 Model 列（model_id 為 NULL 者略過）——
            #     不無中生有一個「預設 Model」，否則使用者會以為它已經維護好了。
            models_in_row, seen_mid = [], set()
            for x in art_rows:
                mid = x['model_id']
                if mid is None or mid in seen_mid:
                    continue
                seen_mid.add(mid)
                models_in_row.append({
                    'model_id':     mid,
                    'model_key':    x['model_key'],
                    'model_display': x['model_display'],
                    'cutting_mp':   x['m_cutting_mp'],
                    'stitching_mp': x['m_stitching_mp'],
                    'assembly_mp':  x['m_assembly_mp'],
                    'stock_mp':     x['m_stock_mp'],
                    'arts': [y['art'] for y in art_rows if y['model_id'] == mid],
                })
            unmounted_arts = [x['art'] for x in art_rows if x['model_id'] is None]
            result.append({
                'id':         r['id'],
                'assign_block': assign_block_for_header(conn, r['id']),
                'model_name': r['model_name'],
                'eolr':       r['eolr'],
                'season':     r['season'] or '',
                'material':   r['material'] or '',
                'arts':       arts,
                'art_models': art_models,
                # ↓ 舊層（ob_epph，鍵＝header＝鞋名+EOLR）。**保留不動**（R2 只加不改：
                #   舊欄留著才有東西對帳、才回得去）。畫面改吃下面的 models[]。
                'cutting':    r['cutting'],
                'stitching':  r['stitching'],
                'assembly':   r['assembly'],
                'stock':      r['stock'],
                'source':     r['source'] or '',
                # ↓ 新層（model 表，M026＋M027）：每個 Model 自己的四段 MP，各填各的。
                'models':          models_in_row,
                'unmounted_arts':  unmounted_arts,
            })
        return {'ok': True, 'records': result}
    finally:
        conn.close()


def get_ie_sheet_names(header_id):
    """Return ordered list of sheet names stored for this header.

    ★CHG-20261119-07 / WD-IE-SHEETS-01：舊 SQL 用 DISTINCT + ORDER BY MIN(id)
    觸發 SQLite「misuse of aggregate: MIN()」→ `/api/ie/<id>/sheets` 500。
    與同檔 `get_ie_model_detail` 對齊：GROUP BY sheet_name ORDER BY MIN(id)。
    """
    conn = get_conn()
    try:
        rows = conn.execute(
            'SELECT sheet_name FROM ie_sheet_data WHERE header_id=? '
            'GROUP BY sheet_name ORDER BY MIN(id)',
            (header_id,)
        ).fetchall()
        return {'ok': True, 'sheets': [r['sheet_name'] for r in rows]}
    finally:
        conn.close()


def get_ie_matrix():
    """Return ART×Sheet matrix data for /ie/matrix page."""
    conn = get_conn()
    try:
        # Sheet types ordered
        type_rows = conn.execute(
            'SELECT type_key, display_name, sort_order FROM sheet_types ORDER BY sort_order'
        ).fetchall()
        if not type_rows:
            return {'ok': True, 'types': [], 'rows': [], 'no_data_arts': [], 'stats': {}}

        # ARTs whose header has NO ie_sheet_data at all
        no_ie_rows = conn.execute(
            '''SELECT a.art, h.model_name, h.eolr, h.id as header_id
               FROM ob_header h
               JOIN ob_articles a ON a.header_id=h.id
               WHERE h.id NOT IN (SELECT DISTINCT header_id FROM ie_sheet_data)
               ORDER BY a.art'''
        ).fetchall()
        no_data_arts = [{'art': r['art'], 'model': (r['model_name'] or '')[:40],
                          'eolr': r['eolr'], 'header_id': r['header_id']} for r in no_ie_rows]

        # Headers with data + their arts
        h_rows = conn.execute(
            '''SELECT DISTINCT a.header_id, a.art, h.model_name, h.eolr
               FROM ie_sheet_data sd
               JOIN ob_articles a ON a.header_id=sd.header_id
               JOIN ob_header h ON h.id=a.header_id
               ORDER BY a.art'''
        ).fetchall()

        # art_sheet_status
        status_rows = conn.execute(
            'SELECT header_id, art, sheet_type, status FROM art_sheet_status'
        ).fetchall()
        status_map = {}
        for sr in status_rows:
            status_map[(sr['header_id'], sr['art'], sr['sheet_type'])] = sr['status']

        types = [{'key': t['type_key'], 'display': t['display_name']} for t in type_rows]

        matrix_rows = []
        for hr in h_rows:
            hid = hr['header_id']
            art = hr['art']
            cells = []
            for t in type_rows:
                tk = t['type_key']
                st = status_map.get((hid, art, tk))
                cells.append({'status': st or 'na'})
            matrix_rows.append({
                'header_id': hid,
                'art': art,
                'model': (hr['model_name'] or '')[:40],
                'eolr': hr['eolr'],
                'cells': cells,
            })

        # Stats
        total_arts = conn.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
        gaps = sum(1 for r in matrix_rows for c in r['cells'] if c['status'] == 'missing')
        has_cnt = sum(1 for r in matrix_rows for c in r['cells'] if c['status'] == 'has_data')
        completion = round(has_cnt / (has_cnt + gaps) * 100, 1) if (has_cnt + gaps) > 0 else 0

        return {
            'ok': True,
            'types': types,
            'rows': matrix_rows,
            'no_data_arts': no_data_arts,
            'stats': {
                'total_arts': total_arts,
                'no_ie_count': len(no_data_arts),
                'gaps': gaps,
                'has_data': has_cnt,
                'completion_pct': completion,
            },
        }
    finally:
        conn.close()


def get_ie_sheet_grid(header_id, sheet_name):
    """Return all cells for one sheet as a 2-D dict {row: {col: {value, formula, cell_type}}}."""
    conn = get_conn()
    try:
        rows = conn.execute(
            'SELECT row, col, value, formula, cell_type FROM ie_sheet_data WHERE header_id=? AND sheet_name=? ORDER BY row, col',
            (header_id, sheet_name)
        ).fetchall()
        grid = {}
        for r in rows:
            rk = r['row']
            if rk not in grid:
                grid[rk] = {}
            grid[rk][r['col']] = {'v': r['value'], 'f': r['formula'], 't': r['cell_type']}
        max_row = max(grid.keys()) if grid else 0
        max_col = max((max(cols.keys()) for cols in grid.values()), default=0)
        return {'ok': True, 'sheet_name': sheet_name, 'max_row': max_row, 'max_col': max_col, 'grid': grid}
    finally:
        conn.close()


def save_ie_sheet_data(header_id, sheet_rows):
    """Replace all ie_sheet_data for header_id with new rows.
    sheet_rows: list of (sheet_name, row, col, value, formula)
    """
    conn = get_conn()
    try:
        conn.execute('DELETE FROM ie_sheet_data WHERE header_id=?', (header_id,))
        conn.executemany(
            'INSERT INTO ie_sheet_data (header_id, sheet_name, row, col, value, formula) VALUES (?,?,?,?,?,?)',
            [(header_id,) + tuple(r) for r in sheet_rows]
        )
        conn.commit()
        return {'ok': True, 'rows_written': len(sheet_rows)}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def update_ie_mp(header_id, cutting, stitching, assembly, stock):
    """Update ob_epph values for a header (creates row if missing)."""
    conn = get_conn()
    try:
        ts = now_iso()
        existing = conn.execute(
            'SELECT id FROM ob_epph WHERE header_id=?', (header_id,)
        ).fetchone()
        if existing:
            conn.execute(
                '''UPDATE ob_epph SET cutting=?, stitching=?, assembly=?, stock=?,
                   source='manual_ie' WHERE header_id=?''',
                (float(cutting or 0), float(stitching or 0),
                 float(assembly or 0), float(stock or 0), header_id)
            )
        else:
            conn.execute(
                '''INSERT INTO ob_epph (header_id, cutting, stitching, assembly, stock, source)
                   VALUES (?,?,?,?,?,'manual_ie')''',
                (header_id, float(cutting or 0), float(stitching or 0),
                 float(assembly or 0), float(stock or 0))
            )
        conn.execute(
            "UPDATE ob_header SET updated_at=? WHERE id=?", (ts, header_id)
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def add_art_to_header(art, header_id):
    """Add an ART to an existing ob_header.

    ★IE-O04／備查 WD-IE-01：若此 header 已歸屬某 Model，且該 ART 已掛在別的 Model →
      當場擋下並指名現掛哪一個（與 `add_art_to_model` 同口徑）。同 Model 同 ART 亦擋。
      header 尚無 model_id（未歸屬）→ 仍只掛 header，不發明 Model。
    """
    a = (art or '').strip()
    if not a:
        return {'ok': False, 'error': 'ART不能空白'}
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM ob_header WHERE id=?', (header_id,)).fetchone():
            return {'ok': False, 'error': '鞋型不存在'}
        # 此 header 目前掛在哪個 Model（兄弟 ART 的 model_id；無 → 未歸屬）
        row = conn.execute(
            'SELECT model_id FROM ob_articles WHERE header_id=? AND model_id IS NOT NULL '
            'ORDER BY id LIMIT 1', (header_id,)).fetchone()
        mid = row['model_id'] if row else None
        if mid is not None:
            other = _art_other_model(conn, a, mid)
            if other:
                return _art_in_other_model_error(a, other)
            ex = _unique_find(conn, mid, a)
            if ex:
                return _unique_dup_error(a, ex, code='ART_DUP_IN_MODEL')
            conn.execute(
                'INSERT OR IGNORE INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)',
                (header_id, a, mid))
        else:
            # 未歸屬 header：仍擋「此 ART 已掛在任一 Model」(再掛等於第二掛)
            other = _art_other_model(conn, a, None)
            if other:
                return _art_in_other_model_error(a, other)
            conn.execute(
                'INSERT OR IGNORE INTO ob_articles (header_id, art) VALUES (?,?)',
                (header_id, a))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

# ── ★c-2c 修復（129 上線直接阻斷）：掛 ART 的鍵是 **model_id**，不是既有 ob_header ──────
#   病：`ie_list.html` 把「新增 ART／送審／分派」三項都綁在 `hids[0]`（該 Model 底下
#   既有 ob_header 的 id）。**新建的 Model 底下沒有任何 ob_header** → `hids` 是空陣列 →
#   `hids[0]` 是 `undefined` → 內嵌成字串 `'undefined'`（truthy，穿過 `if(!hid)` 守門）→
#   `parseInt('undefined')` ＝ NaN → 送出 `header_id:null`（NOT NULL 拒收）
#   或打到 `/api/ie/NaN/assign`（路由不匹配，405）。
#   ★129 現場 `model=0`，所有 Model 都得 manager 從零建 —— 建完掛不上 ART、也分派不出去，
#     ＝ 系統不能用。∴ 本層改以 Model 為鍵：**沒有 ob_header 就當場建一顆**，
#     不要求現場先存在一顆才給掛。
#
# ★F-064（同一 Model 底下所有 ART 共用同一份 IE 表，衝突以第一個掛上的為準）的實作點：
#   **第一個掛上去的 ART** 的內容成為該 Model 的 IE 表本體（＝把它的 `ie_process`
#   逐列導入 `model_ie_process`）；其餘 ART **只掛歸屬指標，內容不導入**
#   —— 不覆蓋、不合併、不比對、不報衝突視窗。被掛的 ART 原資料**不刪除**。

# 兩表（`ie_process` ／ `model_ie_process`）共有的內容欄，逐欄搬。
# ★不含 `id`／`model_id`／`eolr`／`updated_*`（鍵與稽核欄另外給）。
# ★`post_*_ops` 是衍生欄（讀取時算），這裡照搬只為**兩表可逐格對帳**（形狀一致），
#   `get_model_ie_sheet` 仍會自己重算，不吃這份值。
IE_IMPORT_COLS = (
    'segment', 'zone', 'seq', 'part_name', 'mat_cat',
    'process_name', 'process_name_vi', 'process_name_zh',
    'normal_time', 'allowance_pct', 'standard_time', 'actual_operators',
    'qty_per_pair', 'layers_per_cut', 'cut_per_hour', 'interlock_cut',
    'machine', 'equipment_type',
    'post_marking_std', 'post_marking_theory', 'post_skiving_std', 'post_skiving_theory',
    'post_attach_std', 'post_attach_theory', 'post_edge_std', 'post_edge_theory',
    'post_heat_std', 'post_heat_theory', 'post_polish_std', 'post_polish_theory',
    # ★M032 補的 post 實際人數（人工可調欄）
    'post_marking_actual', 'post_skiving_actual', 'post_attach_actual',
    'post_edge_actual', 'post_heat_actual', 'post_polish_actual',
)


# ★導入時必須做型別收斂的欄（129 舊資料實查：這些欄裡混著**空字串** `''`）。
#   實得（`ie_process` 10295 列全掃）：`allowance_pct` 53 個 ''、`actual_operators` 41 個、
#   `post_marking_std` 31 個、`layers_per_cut` 24 個…共 12 欄有字串值，樣本全部是 `''`。
#   照搬進 `model_ie_process` 後，`get_model_ie_sheet` 的 `sv / div` 會炸
#   `TypeError: unsupported operand type(s) for /: 'str' and 'float'` → **API 500 →
#   編輯頁整片空白**，看起來就像「舊資料不見了」。實測正是 ②-2 的真因。
IE_IMPORT_NUM_COLS = (
    'normal_time', 'allowance_pct', 'standard_time', 'actual_operators',
    'qty_per_pair', 'layers_per_cut', 'cut_per_hour', 'interlock_cut',
    'post_marking_std', 'post_marking_theory', 'post_skiving_std', 'post_skiving_theory',
    'post_attach_std', 'post_attach_theory', 'post_edge_std', 'post_edge_theory',
    'post_heat_std', 'post_heat_theory', 'post_polish_std', 'post_polish_theory',
    'post_marking_actual', 'post_skiving_actual', 'post_attach_actual',
    'post_edge_actual', 'post_heat_actual', 'post_polish_actual',
)


def _import_num(v):
    """導入用的數值收斂：回 (值, 是否收斂過, 是否看不懂)。

    ★空字串 → NULL（「沒填」與「0」是兩件事，不得補 0）。
    ★看不懂的字串 → NULL **並計數回報**，不靜默吞掉（D-51 fail-loud 精神：
      安靜地變成 0 或 NULL 的資料錯誤，沒有人會發現）。

    ★★C-719（N5）：**負數也是「不能用的值」，一樣回 NULL 並計數回報**。
      ★依據不是我自己裁的口徑，是規格書已經寫著的那一條：
        規格 9-4 判準 **7-3** 逐字「負數／文字／全形數字／超長字串 ⇒ **擋下**」。
        ∴ 這裡不是新增防呆，是把**已有的規格套到漏掉的那條路**
        （Jim 的規定逐字：「★系統與規格書不一致 → 一律改系統」）。
      ★★缺口是實測出來的，不是讀碼推測（C-719 三支探針，隔離庫、真路徑）：
        · 存檔口（`save_model_ie_rows`→`_ie_row_prepare`→`_coerce_mp`）**擋**：
          實得 `ok=False / error_key='err.mp.negative'`，庫裡原本的 7.5 一個位元組沒動。
        · **匯入口（`materialize_model_ie_from_art` → 本函式）不擋**：
          ART 母表種 `qty_per_pair=-5` → `imported=1`、**-5.0 真的落進 `model_ie_process`**。
        · 落地之後兩邊各讀各的（**同一格、同一列、同一條裁斷機公式**）：
            後端 `_row_num()` 讀成 -5.0 → `row_normal_time()` ＝ **-30.0**
            畫面 `num()`（`ie_model_edit.html` L2306 `n<0 ? null`）讀成 null → **算不出來**
          ⇒ **API 一個數、畫面另一個數，而畫面不會說它們不一樣**（D-25 的安靜不同步）。
        · 對照組（鑑別力）：同一條路換成 `+5` ⇒ 兩邊都是 **30.0**，逐位元相同。
      ★為什麼是修**這一支**而不是改前端 `num()` 或後端 `_row_num()`：
        ① 改 `num()` 不濾負數 ＝ 讓規格書判定**不合法**的值在畫面上被當合法算；
        ② 改 `_row_num()` 濾負數 ＝ 讓後端**靜默**把不合法值當「沒填」，
           與存檔口 `_coerce_mp` 的 fail-loud 相反，且把資料錯誤蓋掉；
        ③ 只有擋在**入口**才與 `_coerce_mp` 同一口徑（D-42 單一表述律）——
           兩個入口一鬆一緊，「哪一條路比較鬆」正是那種安靜缺陷。
      ★歸進 `unreadable`（不另開回傳欄位）：它的語意就是「**這一格的值不能用，
        已丟棄並計數回報**」，負數逐字符合；另開一欄要動兩個呼叫端的回傳形狀，
        而那超出本輪確認的範圍（變更五步第 2 步：範圍外不准動）。
    """
    if v is None:
        return v, False, False
    if isinstance(v, (int, float)):
        f, chg = float(v), False
    else:
        s = str(v).strip()
        if s == '':
            return None, True, False
        try:
            f, chg = float(s), True
        except ValueError:
            return None, True, True
    if f < 0:
        # ★丟棄並回報（不是靜默改成 0，也不是原樣放進去）。
        return None, True, True
    return (v if not chg else f), chg, False


def _model_header_ids(conn, model_id):
    """該 Model 底下（經 ART 歸屬指標回推）的 ob_header id，去重排序。"""
    return [r['header_id'] for r in conn.execute(
        'SELECT DISTINCT header_id FROM ob_articles '
        'WHERE model_id=? AND header_id IS NOT NULL ORDER BY header_id', (model_id,))]


def _ensure_model_header(conn, model_id, eolr=60):
    """取得（沒有就建）該 Model 的 ob_header。

    ★為什麼要建一顆：`ob_articles.header_id` 是 **NOT NULL**（schema.sql:17），
      而分派（`ie_assignments.header_id`）與送審（`ie_review.header_id`）也都以它為鍵。
      改成可空要重建整張表（migrate.py 禁 DROP TABLE），代價與風險都遠大於當場建一顆。
    ★`model_name` 取 Model 的 display_name（＝鞋型名，F-007 的顯示分組），
      沒有才退回 model_key —— **不留空字串**，否則舊層畫面會出現一列沒有名字的鞋型。
    """
    hids = _model_header_ids(conn, model_id)
    if hids:
        return hids[0], False
    m = conn.execute('SELECT model_key, display_name FROM model WHERE id=?',
                     (model_id,)).fetchone()
    if not m:
        raise ValueError('Model 不存在（model_id=%r）' % (model_id,))
    name = (m['display_name'] or '').strip() or m['model_key']
    run = (conn.execute('SELECT COALESCE(MAX(run),0)+1 FROM ob_header').fetchone()[0]) or 1
    cur = conn.execute(
        "INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) "
        "VALUES (?,?,?,datetime('now'),datetime('now'))", (name, int(eolr), int(run)))
    return cur.lastrowid, True


class PostImportMismatch(ValueError):
    """導入後 post 值『導入前有值格數 ≠ 導入後畫面可見格數』:不得只報成功,整筆導入回滾。"""


def _import_post_groups(conn, model_id, imported, user, art):
    """C-1393(夜間工單 20261010 第五項;中樞 20261010_1620 條 8):導入時依該 Model【實際有值的】舊 post 組自動建 model_post_op。
    界線:①只建有值的組(沒值一律不建) ②自動建的組 created_by='import' ③回傳逐組報告(組名、幾格、來源 ART),不得靜默
          ④逐格對帳:導入前有值格數 == 導入後(長表 × 啟用組)可見格數,不符 → 拋 PostImportMismatch(呼叫端整筆回滾)。
    `imported` = [(新列 id, segment, zone, {舊 key: 值})]。只有 cutting 的 A/B/D 型分區有舊寬欄對照(legacy_post_keys)。
    ★值以長表為準(model_ie_post_value);舊寬欄照原樣留著(只加不改)。
    ★單格寫入(ie_row)不走這裡、不得自動建組(條 9);分區匯入 import_model_ie_zone 也不走這裡(中樞 20261012 條 1:條 8 自動建組只管舊系統導入,
      分區匯入由 S8-3 管『對不到的不自己建組』,但要明示缺的組,見該函式的 post_missing_groups)。"""
    keys_by_zone = {}
    for z, ty in CUTTING_ZONE_TYPE.items():
        ks = legacy_post_keys(ty)
        if ks:
            keys_by_zone[('cutting', z)] = (ks, POST_LABEL_D if ty == 'D' else POST_LABEL)
    have = {}      # (seg, zone, key) -> op id
    cells_src = 0
    made = {}      # (seg, zone, key) -> {'name', 'cells'}
    plan = []      # (row_id, op_key, value)
    not_disp = {}  # zone -> 格數:Jim 的 Excel(C-512,2026-08-18)說這個分區沒有 post 欄群 ⇒ 畫面本來就不顯示這些舊值,不建組(建了也是看不見的空殼)
    for rid, seg, z, d in imported:
        spec = keys_by_zone.get((seg, z))
        if not spec:
            continue
        _xp = excel_post_groups(seg, z)
        if _xp is not None and not _xp:
            for k in spec[0]:
                v = d.get(k + '_std')
                if v is not None and str(v).strip() != '':
                    not_disp[z] = not_disp.get(z, 0) + 1
            continue
        for k in spec[0]:
            v = d.get(k + '_std')
            if v is None or str(v).strip() == '':
                continue
            cells_src += 1
            plan.append((rid, seg, z, k, v))
    for rid, seg, z, k, v in plan:
        gk = (seg, z, k)
        if gk not in have:
            ex = conn.execute('SELECT id FROM model_post_op WHERE model_id=? AND segment=? AND zone=? AND legacy_key=?',
                              (model_id, seg, z, k)).fetchone()
            if ex:
                have[gk] = ex[0]
            else:
                nm = keys_by_zone[(seg, z)][1][k]
                seq = conn.execute('SELECT COALESCE(MAX(seq),0)+1 FROM model_post_op WHERE model_id=? AND segment=? AND zone=?',
                                   (model_id, seg, z)).fetchone()[0]
                cur = conn.execute("INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,name_vi,legacy_key,active,created_by) "
                                   "VALUES(?,?,?,?,?,NULL,?,1,'import')", (model_id, seg, z, seq, nm, k))
                have[gk] = cur.lastrowid
                made[gk] = {'segment': seg, 'zone': z, 'name': nm, 'cells': 0}
        conn.execute('INSERT INTO model_ie_post_value(row_id,post_op_id,std,act,updated_by,updated_at) VALUES(?,?,?,NULL,?,datetime(\'now\')) '
                     'ON CONFLICT(row_id,post_op_id) DO UPDATE SET std=excluded.std',
                     (rid, have[gk], v, user or 'system:import'))
        if gk in made:
            made[gk]['cells'] += 1
    ids = [r[0] for r in imported]
    visible = 0
    if ids:
        ph = ','.join('?' * len(ids))
        visible = conn.execute(
            'SELECT COUNT(*) FROM model_ie_post_value v JOIN model_ie_process p ON p.id=v.row_id '
            'JOIN model_post_op o ON o.id=v.post_op_id '
            'WHERE v.row_id IN (%s) AND v.std IS NOT NULL AND o.active=1 AND o.model_id=p.model_id '
            'AND o.segment=p.segment AND o.zone=p.zone' % ph, ids).fetchone()[0]
    if visible != cells_src:
        raise PostImportMismatch('導入 post 值對帳不符:導入前有值 %d 格,導入後畫面可見 %d 格(來源 ART「%s」)——整筆導入回滾,不報成功'
                                 % (cells_src, visible, art))
    return {'art': art, 'cells_source': cells_src, 'cells_visible': visible,
            'groups_created': sorted(made.values(), key=lambda g: (g['zone'], g['name'])),
            # ★不得靜默:有值卻因 Excel(C-512)該分區無 post 欄群而不顯示的格,逐分區列出(舊值仍在 ie_process 來源列,未動)
            'not_displayable_c512': [{'zone': z, 'cells': n} for z, n in sorted(not_disp.items())]}


def materialize_model_ie_from_art(conn, model_id, header_id, art, user=''):
    """F-064：把**第一個掛上的 ART** 的 `ie_process` 內容導入成 Model 的 IE 表本體。

    ★**只在該 Model 的 `model_ie_process` 完全是空的時候才做**——
      這就是「衝突以第一個掛上的為準」：第二個 ART 進來時本體已非空，一列都不寫。
    ★來源 ART 沒有任何 `ie_process` 列（＝新建的 ART）→ 導入 0 列，**不是錯**，
      員工接下來就是要在空表上一格一格輸入。
    ★seq 衝突：`model_ie_process` 的唯一鍵是 (model_id, eolr, segment, zone, seq)。
      同一 (段,分區) 內若來源 seq 有重複，**不靜默丟列**——改配該分區下一個未占用的 seq，
      並把重編列數回報出去（`reseq`），讓「有東西被動過」看得見。
    回 {'imported': n, 'reseq': k, 'skipped_existing': bool}
    """
    n_have = conn.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                          (model_id,)).fetchone()[0]
    if n_have:
        return {'imported': 0, 'reseq': 0, 'skipped_existing': True,
                'coerced': 0, 'unreadable': [], 'unreadable_n': 0}
    hdr = conn.execute('SELECT eolr FROM ob_header WHERE id=?', (header_id,)).fetchone()
    if not hdr:
        return {'imported': 0, 'reseq': 0, 'skipped_existing': False,
                'coerced': 0, 'unreadable': [], 'unreadable_n': 0}
    eolr = int(hdr['eolr'] or 60)
    have_cols = {r[1] for r in conn.execute('PRAGMA table_info(ie_process)')}
    cols = [c for c in IE_IMPORT_COLS if c in have_cols]
    # ★D-129-05 修（2026-08-04 真畫面實測抓到）：來源**不是** `header_id`。
    #   `header_id` 是 `_ensure_model_header()` 為這個新 Model **當場建的空 header** ——
    #   底下一列 ie_process 都沒有，於是這條查詢永遠回空、導入永遠 0 道。
    #   129 現場每個 Model 都是 manager 從零建的（model=0），∴ **每一次搬 ART 都導入 0 道**：
    #   Model 建好、ART 也掛上了，員工進去卻還是一張空表 —— 而畫面還報「已新增 ART」。
    #   正確來源 ＝ 該 ART 的資料**原本所在**的那個 header。
    # ★F-059（EOLR 60/120 ＝ 兩份不同的 IE）：只取 **eolr 相符**的那一份。
    #   實得：175 個 ie_process.art 裡有 23 個橫跨 2 個 header，正是 60/120 兩份。
    #   搬錯份會安靜地給錯數字，∴ 寧可導入 0 道（員工自己填），也不取另一份充數。
    #
    # ★★D-129-06 修（2026-08-05 二分定位，`b02515d` 綠 →『修好它』的 `0aaeb25` 紅）：
    #   上一版在這裡加了 `AND p.header_id <> ?`，但 **`header_id` 這個參數在兩個呼叫端意義相反**：
    #     · `add_art_to_model()` 傳的是 `_ensure_model_header()` 當場建的**空 header** → 該排除；
    #     · `transfer_art()`     傳的是該 ART **原本資料所在**的 header  → 該**優先採用**。
    #   於是那條排除把「把既有 ART 搬進 Model」整條路打死：129 真形狀複本上
    #   `model_ie_process` 實得 **0 列**（來源 578 列），editor 進去還是一張空表 ——
    #   **正是 `0aaeb25` 宣稱要修好的那個症狀，換一條路徑又長回來。**
    #   ★而且它是**安靜的**：`transfer_art` 照樣回 `ok:true`、畫面照樣說搬好了。
    #
    #   排除條款對它自己宣稱的目的**是多餘的**：本查詢 `FROM ie_process p`，
    #   一個底下沒有該 ART 任何一列的空 header **結構上就不可能被選中**。
    #   ∴ 拿掉排除、改成「**它自己有資料就優先用它**」，兩個呼叫端同時成立。
    srch = conn.execute(
        'SELECT p.header_id, COUNT(*) n FROM ie_process p '
        'JOIN ob_header h ON h.id = p.header_id '
        'WHERE UPPER(TRIM(p.art)) = UPPER(TRIM(?)) AND COALESCE(h.eolr, 60) = ? '
        'GROUP BY p.header_id '
        'ORDER BY (p.header_id = ?) DESC, n DESC, p.header_id LIMIT 1',
        (art, eolr, header_id)).fetchone()
    if not srch:
        return {'imported': 0, 'reseq': 0, 'skipped_existing': False, 'source_header_id': None,
                'coerced': 0, 'unreadable': [], 'unreadable_n': 0}
    src_hid = srch[0]
    src = conn.execute(
        'SELECT %s FROM ie_process WHERE header_id=? AND UPPER(TRIM(art))=UPPER(TRIM(?)) '
        'ORDER BY segment, zone, seq, id' % ','.join(cols), (src_hid, art)).fetchall()
    if not src:
        return {'imported': 0, 'reseq': 0, 'skipped_existing': False, 'source_header_id': src_hid,
                'coerced': 0, 'unreadable': [], 'unreadable_n': 0}
    used = {}                       # (segment, zone) → 已占用的 seq 集合
    # ★G2-3：導進來的道也要有版本可掛（M038 的 `CHECK (stage_id IS NOT NULL)`）。
    #   這個 Model 通常是**全新的**、一版都沒有 → `_model_ensure_stage` 當場建初版。
    #   少了這行，「把第一個 ART 的內容導成 Model 的 IE 表本體」會整條路寫不進去 ——
    #   而 editor 看到的一樣是一張空表（跟修復前的 0 列同一個畫面，卻是另一個病因）。
    sid = _model_ensure_stage(conn, model_id, user)
    ins_cols = ['model_id', 'eolr', 'stage_id'] + cols
    ph = ','.join('?' * (len(ins_cols) + 1))       # +1 ＝ updated_by
    n, reseq, coerced, unreadable = 0, 0, 0, []
    _imp_rows = []                  # C-1393:(新列 id, segment, zone, 該列資料)——導入後依有值的 post 組自動建組
    numcols = [c for c in IE_IMPORT_NUM_COLS if c in cols]
    for r in src:
        d = dict(zip(cols, r))
        # ★型別收斂（見 IE_IMPORT_NUM_COLS 註解）：舊庫這些欄混著空字串，
        #   不收斂就會讓讀取端除法炸 500，畫面整片空白 ＝ 看起來像資料不見了。
        for k in numcols:
            v, chg, bad = _import_num(d.get(k))
            if chg:
                coerced += 1
                d[k] = v
            if bad:
                unreadable.append('%s=%r' % (k, r[cols.index(k)]))
        key = (d.get('segment'), d.get('zone'))
        pool = used.setdefault(key, set())
        try:
            s = int(d.get('seq') or 0)
        except (TypeError, ValueError):
            s = 0
        if s <= 0 or s in pool:
            s = (max(pool) + 1) if pool else 1
            while s in pool:
                s += 1
            reseq += 1
        pool.add(s)
        d['seq'] = s
        conn.execute(
            "INSERT INTO model_ie_process (%s,updated_by,updated_at) "
            "VALUES (%s,datetime('now'))" % (','.join(ins_cols), ph),
            # ★★C-511:★導入的是【源頭欄】⇒ 一律進本尊列(eolr = CANON_EOLR)。
            #   ★來源 header 的 EOLR(`eolr`)★只決定【實際人數算哪一版】。
            [model_id, CANON_EOLR, sid] + [d[c] for c in cols]
            + [user or 'system:F-064-first-art'])
        _newid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        _imp_rows.append((_newid, d.get('segment'), d.get('zone'), d))
        if d.get('actual_operators') is not None:
            row_actual_set(conn, _newid, eolr, d.get('actual_operators'),
                           user or 'system:F-064-first-art')
        n += 1
    # ★★C-100（2026-08-15，J-10 結案）：**導入時不再鏡射另一個 EOLR。**
    #
    #   原行為：導完把源頭欄整批鏡到另一版 → 一個現場只跑 120 的 ART,
    #           搬進 Model 之後會**憑空多出一份 60 版**。
    #   ★Jim 2026-08-15：「取決在操作員…只要抓 manager 核准的所有 IE 表,列出就 OK。」
    #   ⇒ 只建【來源那一版】,另一版等操作員自己存。
    #
    #   ★為什麼連呼叫都拿掉,而不是只靠 `_sync_sibling_eolr` 內部回 0：
    #     留著呼叫 ⇒ 迴圈照跑、`mirrored` 照數,讀碼的人會以為還在鏡射。
    #     ★「行為改了但呼叫還在」正是下一棒誤讀的來源(D-42 單一表述)。
    mirrored = 0
    _pi = _import_post_groups(conn, model_id, _imp_rows, user, art)        # C-1393:有值才建組 + 逐格對帳(不符拋例外→整筆回滾)
    return {'imported': n, 'reseq': reseq, 'skipped_existing': False, 'post_import': _pi,
            'source_header_id': src_hid,          # 留痕：這份本體是從哪個 header 搬來的
            'mirrored_eolr': mirrored,            # ★C-100 起恆為 0（J-10：不自動生成另一版）
            'coerced': coerced, 'unreadable': unreadable[:20],
            'unreadable_n': len(unreadable)}


def _infer_art_eolr(conn, art):
    """推該 ART 的 EOLR ＝ 它的 `ie_process` 資料實際掛在哪個 eolr 的 header 底下。

    ★為什麼要推（D-129-05 的第二半，2026-08-04 真畫面實測抓到）：
      新 Model 的 header 原本硬編 `eolr=60`，而 129 既有 ART 的 IE 不見得是 60
      （實得：某 ART 的 578 道全在 `eolr=120` 的 header 底下）。
      eolr 對不上 → 依 F-059 不搬錯份 → 導入 0 道 → 員工進去還是空表。
      系統自己知道那份 IE 是哪個 eolr，**不該叫人去猜**。
    ★推不出來就回 None，由呼叫端退回預設 60（不臆造）。
    """
    r = conn.execute(
        'SELECT COALESCE(h.eolr, 60) e, COUNT(*) n FROM ie_process p '
        'JOIN ob_header h ON h.id = p.header_id '
        'WHERE UPPER(TRIM(p.art)) = UPPER(TRIM(?)) '
        'GROUP BY e ORDER BY n DESC, e LIMIT 1', (art or '',)).fetchone()
    return int(r[0]) if r else None


def _art_other_model(conn, art, model_id, exclude=()):
    """規格書修正單_20261009_ART一對多Model的處置 條 2:同一個 ART 不得掛在兩個以上 Model。
    回這個 ART 目前掛在【別的】Model 的 (model_id, model_key, display_name);沒有 → None。
    exclude = 本次一起要搬走的 (art, header_id) 列(搬移是換家,不是多掛一個)。"""
    rows = conn.execute(
        "SELECT a.art, a.header_id, m.id AS mid, m.model_key, m.display_name FROM ob_articles a "
        "JOIN model m ON m.id=a.model_id WHERE UPPER(TRIM(a.art))=UPPER(TRIM(?)) AND a.model_id IS NOT NULL AND a.model_id<>?",
        (art, model_id if model_id is not None else -1)).fetchall()
    ex = {(str(x[0]).strip().upper(), x[1]) for x in exclude}
    for r in rows:
        if (str(r['art']).strip().upper(), r['header_id']) in ex:
            continue
        return {'model_id': r['mid'], 'model_key': r['model_key'], 'display_name': r['display_name']}
    return None


def _art_in_other_model_error(art, other):
    """IE-O04／備查 WD-IE-01：擋第二掛時必須指名現掛哪一個 Model。

    ★指名鍵＝model_key（Model 編號）。display_name 是鞋型名，F-007 允許多 Model 同鞋名，
      只報鞋名會指不清是哪一顆 Model。model_key 空（IE-P10 匯空）→ 顯示「—」並帶 model_id。
    """
    key = (other.get('model_key') or '').strip() or '—'
    nm = (other.get('display_name') or '').strip()
    mid = other.get('model_id')
    where = 'Model「%s」%s' % (key, ('(鞋型 %s)' % nm) if nm else '')
    if key == '—' and mid is not None:
        where += '(model_id=%s)' % mid
    return {'ok': False, 'code': 'ART_IN_OTHER_MODEL', 'current_model': other,
            'error': 'ART「%s」已經掛在 %s 底下;同一個 ART 不能掛在兩個 Model。要換請先從那個 Model 搬移,不要重複新增。' % (art, where)}


# ── ★防呆:Model + ART + EOLR 唯一值不得建出第二筆(規格書修正單_20261012_唯一值重複…_v2 條 6;Jim 2026-10-12 13:56「未來要做防呆」)──
#   三道門:① 各寫入路徑先查,指名【已存在於哪一筆】(畫面顯示這句話) ② API 把這類擋下回 409(app.py `_dup_json`)
#   ③ 資料庫觸發器 M059 兜底(任何繞過 ①② 的直接寫入也會被 ABORT)。
UNIQUE_DUP_CODES = ('UNIQUE_DUP', 'ART_DUP_IN_MODEL', 'ART_IN_OTHER_MODEL', 'MODEL_KEY_DUP')


def _unique_find(conn, model_id, art, eolr=None, exclude=()):
    """找【已存在】的 Model+ART(+EOLR)那一筆;eolr=None → 不限 EOLR。exclude=[(art, header_id)] 不算。
    回 {model_id, model_key, display_name, art, header_id, eolr} 或 None。"""
    if model_id is None:
        return None
    q = ("SELECT a.art, a.header_id, h.eolr, m.id AS mid, m.model_key, m.display_name FROM ob_articles a "
         "JOIN ob_header h ON h.id=a.header_id JOIN model m ON m.id=a.model_id "
         "WHERE a.model_id=? AND UPPER(TRIM(a.art))=UPPER(TRIM(?))")
    args = [model_id, art]
    if eolr is not None:
        q += ' AND h.eolr=?'
        args.append(int(eolr))
    q += ' ORDER BY a.header_id'
    ex = {(str(x[0]).strip().upper(), x[1]) for x in exclude}
    for r in conn.execute(q, args).fetchall():
        if (str(r['art']).strip().upper(), r['header_id']) in ex:
            continue
        return {'model_id': r['mid'], 'model_key': r['model_key'], 'display_name': r['display_name'],
                'art': r['art'], 'header_id': r['header_id'], 'eolr': r['eolr']}
    return None


def _unique_dup_error(art, ex, code='UNIQUE_DUP'):
    """★指名已存在於哪一筆(Model / ART / EOLR / header),不得只說失敗。"""
    nm = ex.get('display_name') or ''
    where = 'Model「%s」%s' % ((ex['model_key'] or '').strip() or '—', ('(鞋型 %s)' % nm) if nm else '')      # Model 欄空 ⇒ 顯示「—」,不拿鞋名頂替
    head = ('此 Model + ART + EOLR 已存在(這個 Model 底下已經有 ART「%s」)' % art if code == 'UNIQUE_DUP' else '這個 Model 底下已經有 ART「%s」' % art)
    return {'ok': False, 'code': code, 'existing': ex,
            'error': '%s:%s、ART「%s」、EOLR %s(header #%s)。同一組唯一值不能建兩次。' % (
                head, where, ex['art'], ex['eolr'], ex['header_id'])}


def _model_key_dup_error(conn, key):
    r = conn.execute('SELECT id, display_name FROM model WHERE model_key=?', (key,)).fetchone()
    nm = (r['display_name'] if r else '') or ''
    return {'ok': False, 'code': 'MODEL_KEY_DUP', 'existing_id': r['id'] if r else None,
            'existing': {'model_id': r['id'] if r else None, 'model_key': key, 'display_name': nm},
            'error': 'model_key 已存在:Model「%s」%s(model_id=%s)。同一個 Model 編號不能建兩次。' % (
                key, ('(鞋型 %s)' % nm) if nm else '', r['id'] if r else '?')}



def add_art_to_model(model_id, art, eolr=None, user=''):
    """把一個 ART 掛到某個 Model 底下（**不依賴既有 ob_header**）。

    這是 c-2c 的修復點：畫面右鍵「新增 ART」改走這條，鍵是 model_id。
    回 {'ok', 'model_id', 'header_id', 'art', 'header_created', 'is_first', 'imported', ...}
    """
    a = (art or '').strip()
    if not a:
        return {'ok': False, 'error': 'ART 必填'}
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在（model_id=%r）' % (model_id,)}
        before = conn.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id=?',
                              (model_id,)).fetchone()[0]
        # ★eolr 沒被明確指定時，跟隨**該 ART 自己那份 IE 的 eolr**（見 _infer_art_eolr）。
        #   呼叫端有指定就尊重指定（人的判斷優先），推不出來才退回 60。
        eolr_used = int(eolr) if eolr else (_infer_art_eolr(conn, a) or 60)
        hid, created = _ensure_model_header(conn, model_id, eolr_used)
        ex = _unique_find(conn, model_id, a, eolr_used)              # 防呆:Model+ART+EOLR 已存在 → 擋,指名哪一筆
        if ex:
            conn.rollback()
            return _unique_dup_error(a, ex)
        ex = _unique_find(conn, model_id, a)                          # 既有規則:同 Model 同 ART 不限 EOLR 也擋(同樣指名)
        if ex:
            conn.rollback()
            return _unique_dup_error(a, ex, code='ART_DUP_IN_MODEL')
        other = _art_other_model(conn, a, model_id)
        if other:
            conn.rollback()
            return _art_in_other_model_error(a, other)
        conn.execute('INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)',
                     (hid, a, model_id))
        conn.execute(
            "INSERT INTO model_transfer_log (art, header_id, from_model, to_model, action, changed_by) "
            "VALUES (?,?,NULL,?,'add_art',?)", (a, hid, model_id, user or ''))
        mat = materialize_model_ie_from_art(conn, model_id, hid, a, user=user)
        conn.commit()
        return {'ok': True, 'model_id': model_id, 'header_id': hid, 'art': a,
                'header_created': created, 'is_first': before == 0,
                'imported': mat['imported'], 'reseq': mat['reseq'],
                'source_header_id': mat.get('source_header_id'),
                'skipped_existing': mat['skipped_existing'],
                'coerced': mat['coerced'], 'unreadable_n': mat['unreadable_n'],
                'unreadable': mat['unreadable'],
                'post_import': mat.get('post_import')}      # C-1393:導入報告(建了哪些組、幾格、來源 ART)
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def assign_model_to_user(model_id, user_id, user=''):
    """把某個 **Model** 分派給編輯者（F-031／F-032 的既有分派功能，改以 Model 為入口）。

    ★分派的儲存鍵仍是 `header_id`（F-032：既有功能不重造），這裡只是把 Model 底下
      **所有** header 一次分派過去 —— 同一個 Model 分兩顆 header 卻只分派到其中一顆，
      員工的工作清單就會少一半而沒有人會發現。
    ★Model 底下一個 ART 都還沒掛 → **fail-loud 指名原因**，不是 405/NaN。
    """
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在（model_id=%r）' % (model_id,)}
        hids = _model_header_ids(conn, model_id)
        _b = assign_block_for_model(conn, model_id)
    finally:
        conn.close()
    if _b:
        return _assign_block_error(_b, 'model_id=%s' % model_id)
    if not hids:
        return _assign_block_error('art', 'model_id=%s' % model_id)
    done, errs = [], []
    for hid in hids:
        r = set_ie_assignment(hid, user_id)
        (done if r.get('ok') else errs).append(hid)
    if errs:
        return {'ok': False, 'error': '部分 header 分派失敗：%s' % errs,
                'assigned': done, 'failed': errs}
    return {'ok': True, 'model_id': model_id, 'user_id': user_id,
            'header_ids': done, 'count': len(done)}


def user_is_assigned_model(model_id, user_id):
    """這個使用者身上有沒有這個 Model 的分派（F-032：編輯者**只能編輯派給自己的**）。

    ★判準與 `assign_model_to_user()` 同源：分派的儲存鍵是 `header_id`，
      一個 Model 底下**任一顆** header 派給他，就算派給他了
      （分派本來就是整個 Model 一次派過去，見該函式）。
    ★**fail-closed**：Model 不存在／底下一個 ART 都沒有／user_id 空 → 一律 False。
      這是權限判斷，「查不到」必須當「沒有權限」——反過來寫就是把破洞留在最不顯眼的地方。
    """
    if not user_id:
        return False
    conn = get_conn()
    try:
        hids = _model_header_ids(conn, model_id)
        if not hids:
            return False
        qs = ','.join('?' * len(hids))
        row = conn.execute(
            'SELECT 1 FROM ie_assignments WHERE user_id=? AND header_id IN (%s) LIMIT 1' % qs,
            [user_id] + list(hids)).fetchone()
        return row is not None
    finally:
        conn.close()


SEG_LABEL_ZH = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型', 'stf': 'STF'}


def model_review_precheck(model_id, conn=None, stage_id=None):
    """送審前的**必填檢查** —— 回「**哪一格**沒填」的清單（劇本幕七 7-2）。

    ★判準不是「有沒有資料」，是「**這一道算不算得出標時**」：
      算不出標時的道，理論人數、生産目標、分區小計、段 MP **整條鏈都是空的**，
      而畫面上它看起來只是一列空格 —— 送審過去 manager 也看不出少了什麼。
    ★訊息**必須指名到格**（段／分區／第幾道／哪一欄）。
      只說「有欄位未填」等於叫員工自己在 200 道裡面找（F-026-4 同型）。
    ★★**必填界線 ＝ 中樞 2026-08-06 裁定 PR-123，只有這五欄**（原文）：

    ```
    裁斷機／裁斷手工 ：層數、片數、標準刀數、連刀
    其餘結構         ：正常時間
    ★其餘全部非必填，含實際人數、機器名稱、機器數量、備註、post 各欄
      理由：水蜘蛛列無標時、post 有走的才填、機器欄不一定有
    ```

    ∴ **名稱欄（部件/工序名稱）不再必填**、**水蜘蛛不驗任何欄**、
    **「整列全空」與「填一半」不再分兩類** —— 判準單純化成「該分區的必填欄有沒有值」。

    ★**必填欄要與該分區畫面上真的有的欄取交集**（`get_zone_cols()` 資料驅動，暫定待裁）：
      `裁斷手工` 在 code 是 `type M`，欄組實得 `['process_name','standard_time',…]`
      —— **畫面上根本沒有層/片/刀/連刀四格**。照字面要求那四欄 → 該分區永遠送不出審
      （本輪已踩過同型：名稱欄寫死 `process_name` 讓整個裁斷段送不出審）。
      ∴ 取交集後，裁斷手工實際驗的是它畫面上唯一的時間源頭欄 `standard_time`。
      **已登錄 `PENDING_RULINGS` PR-124 待中樞裁**（規格說四欄 vs 實作只有兩欄）。

    回 `(missing, warnings)`；`missing` 非空才擋送審。`warnings` 目前恆為空（保留欄位）。

    ★`stage_id`（G2-3）：驗**哪一版**的必填。不限版的話，另存過的 Model
      會拿舊版沒填完的那幾格來擋新版送審 —— 員工在畫面上明明每一格都填了，
      卻被指名「第 N 道沒填」，而畫面上根本沒有那一道（它在別的版本裡）。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        sid = _model_active_stage(c, model_id, stage_id)
        # ★Q3：具名。`dict(r)` 會把整列攤成 dict，Q4 一 ALTER TABLE 就多塞鍵。
        rows = [dict(r) for r in c.execute(
            'SELECT ' + mip_sheet_select(c) + ' FROM model_ie_process '
            'WHERE model_id=? AND stage_id=? ORDER BY segment, zone, seq, eolr',
            (model_id, sid))]
        # ★★C-660（裁定 6）:★送審必填檢查也要認得【照規格書算出來的】正常時間 ——
        #   ★不掛 `_next_row` 的話，走 FALSE 分支的那一道會被判成「正常時間沒填」，
        #   ★而畫面上那一格是灰底鎖死、根本填不了（＝ C-050 之三 那個坑的同一形狀）。
        _ie_attach_next(rows)
    finally:
        if own:
            c.close()
    # PR-123 的五欄（欄名 → 畫面上的中文標籤）
    CUT4 = (('layers_per_cut', '層數'), ('qty_per_pair', '片數'),
            ('cut_per_hour', '標準刀數'), ('interlock_cut', '連刀'))
    missing, warnings, seen = [], [], set()
    for r in rows:
        seg, z, seq = r.get('segment'), r.get('zone'), r.get('seq')
        key = (seg, z, seq)
        if key in seen:                      # 兩個 EOLR 是同一道的兩版，只報一次
            continue
        if z == WATER_SPIDER:
            continue                         # ★水蜘蛛無標時、實際人數非必填 → 不驗
        cols = get_zone_cols(seg, z) or []
        # ★必填欄 ＝ PR-123 的界線 ∩ 該分區畫面上真的有的欄
        if z in ('裁斷機', '裁斷手工') and any(k in cols for k, _ in CUT4):
            need = [(k, lab) for k, lab in CUT4 if k in cols]
        elif 'normal_time' in cols:
            need = [('normal_time', '正常時間')]
        elif 'standard_time' in cols:
            # 機台分區（ATOM/EMMA/Laser…）與裁斷手工：畫面上沒有正常時間，
            # 唯一的時間源頭欄是手填標時 → 它就是這一格的「其餘結構」對應欄。
            need = [('standard_time', '標準時間')]
        else:
            need = []
        where = '%s段／%s／第 %s 道' % (SEG_LABEL_ZH.get(seg, seg), z, seq)

        # ★★C-050 之三（2026-08-15，S3 第一趟實得）：**必填檢查要認得【衍生的】正常時間**。
        #   電腦針車的 `normal_time` 自 C-050 起是衍生欄（＝換線芯＋手工＋換夾板），
        #   ★**不落庫**（D-25 衍生欄不落庫）⇒ `r.get('normal_time')` 永遠是 None
        #   ⇒ 這一支會永遠指名「針車段／電腦針車／第 1 道 的『正常時間』沒填」，
        #     而畫面上那一格是**灰底鎖死、根本填不了**。
        #   ⇒ 員工看到「先填完再送審」，卻沒有任何地方可以填 ——**永遠送不出去**。
        #   實得（S3 第一趟）：5-1 送審被擋，訊息逐字指名那一格；第五幕前半全部連鎖失敗。
        #   ★∴ 判準改成「**這一道算不算得出正常時間**」，不是「DB 那一欄有沒有值」——
        #     與本函式 docstring 開頭那句「判準不是有沒有資料，是這一道算不算得出標時」同向。
        def _filled(k):
            v = r.get(k)
            if v is not None and str(v).strip() != '':
                return True
            if k == 'normal_time':
                return row_normal_time(r, seg, z) is not None
            if k == 'standard_time':
                return row_std(r, seg, z) is not None
            return False

        lack = [(k, lab) for k, lab in need if not _filled(k)]
        if lack:
            missing.append({'segment': seg, 'zone': z, 'seq': seq,
                            'field': lack[0][0],
                            'label': '／'.join(lab for _, lab in lack),
                            'fields': [k for k, _ in lack],
                            'where': where})
            seen.add(key)
    return missing, warnings


def submit_model_review(model_id, username='', stage_id=None, eolr=None):
    """把某個 **Model** 送審（F-029：送審是實際存在的動作），底下所有 header 一起送。

    ★**送審前先過必填檢查**（劇本幕七 7-2）：沒填完就送過去，
      manager 那端看到的是一張看不出缺什麼的表，而缺的格子在下游會變成 None。
      擋下時**指名到格**，不是只說「有欄位未填」。
    """
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在（model_id=%r）' % (model_id,)}
        # ★★C-019（Jim 2026-08-12）：**鎖定 ＝ 停止收新版**。
        #   ∴ 鎖定期間連「送審」都要擋 —— 不擋的話待審佇列會出現一筆
        #   主管**審了也不能動**的東西（審過要鎖，可是它已經鎖著），
        #   而佇列上看不出這一筆是這種狀態。擋在這裡，訊息說得出要先解鎖。
        #   ★放在必填檢查**之前**：先講「這張鎖著」比先講「第 3 道少填一格」有用得多
        #     —— 後者會讓人去填完再送一次，然後撞上同一道鎖。
        #   ★★2026-10-06 修正單 ⑥ 修改:鎖定版本身不能再送(它已是鎖定版),
        #   ★但【另存新版的草稿】要能送審 —— 核准時才走 51-3 的「已有鎖定版」提示。
        _lk = _model_locked_error(model_id, conn, stage_id, _staged=True, eolr=eolr)
        if _lk:
            return _lk
        # ══════════════════════════════════════════════════════════════════
        # ★★C-450（Jim 2026-08-17 親答 Q1）：★送審【★完全不擋】。
        #
        #   ★★Jim 逐字:「★**完全不擋**。送審按下去★一定送得出去,
        #     ★**系統只提示不阻止**,★員工自行判斷。」
        #
        #   ★★這一條【★覆蓋】PR-123 / PR-124 記的「保守預設」——
        #     舊行為:名稱空白→擋;水蜘蛛沒填人數→擋;★填一半→擋;整列全空→不擋。
        #     ★而真庫實得:★裁斷機「填一半」的列★大量存在
        #     ⇒ ★一律要求算得出標時 ⇒ ★**約四成裁斷道送不出去**。
        #   ★★為什麼 Jim 這樣裁(★寫下來,★免得下一棒又「善意地」加回去):
        #     ★現場【本來就會有填不完的道】—— ★那不是錯誤,是現況。
        #     ★擋住它 = ★逼員工去編一個數字把格子填滿,★而編出來的數字會進編制表。
        #     ⇒ ★★擋門看起來是在保護資料,★實際上是在製造假資料。
        #
        #   ★★改成【提示不阻止】:`missing` 照算、★照回給畫面(★讓人看得見缺哪幾格),
        #     ★但★**不再 return** —— ★送審照送。
        #   ★`warnings` 與 `missing` 一起帶回,★畫面負責顯示。
        #   ★★紅向:★把下面那個 `return` 加回去 → 該列送不出審 → ★必紅。
        # ══════════════════════════════════════════════════════════════════
        miss, warn = model_review_precheck(model_id, conn)
        _advice = None
        if miss:
            head = '；'.join('%s 的「%s」' % (m['where'], m['label']) for m in miss[:3])
            more = ('，另外還有 %d 格' % (len(miss) - 3)) if len(miss) > 3 else ''
            # ★★只提示,★不阻止(Jim Q1)。★訊息仍然【指名到格】——
            #   ★不擋不代表不講:員工要看得見自己少填了哪幾格,★然後自行判斷。
            _advice = {'incomplete': True, 'missing': miss,
                       'missing_count': len(miss), 'warnings': warn,
                       'notice': '這些格子還沒填（★仍然送得出審，請自行判斷）：%s%s。'
                                 % (head, more),
                       'notice_key': 'note.incomplete',
                       'notice_args': {'cells': head + more, 'n': len(miss)}}
        hids = _model_header_ids(conn, model_id)
        # ★★C-629:★送出去的是【下拉框上那一版】—— ★審核記錄要記得它叫什麼名字
        #   (S12 四欄:時間／誰／動作／★版本名稱)。★沒有名字的話,審核歷史的【版本】欄
        #   ★印出來是「#」,★而「哪一版被通過」正是責任追查要問的第一件事。
        # ★★C-643(裁定 1 後半):★送的是【畫面上那一版】—— ★呼叫端(畫面)給 `stage_id`。
        #   ★★為什麼不能沿用「有效版本」(★這一段就是 C-642 量到的那個缺陷):
        #     `_model_active_stage(conn, model_id)` 不帶 id ＝ `is_approved DESC, id DESC`
        #     ⇒ ★editor 停在【初版】送審,★記到的是【最新那一版】的名字。
        #     ★實得(C-642):畫面 STAGE_ID=1(初版),`ie_review.stage_name`=「草稿版」。
        #   ★帶了就驗:★`_model_active_stage(conn, model_id, stage_id)` 對【不屬於這個
        #     Model】的 id 回 None ⇒ ★擋下並說得出實得,★不是安靜地改用別版。
        #   ★沒帶(舊呼叫端／header 路)＝ 沿用原本行為,★一個都不受影響。
        _sid = None
        if stage_id:
            _sid = _model_active_stage(conn, model_id, stage_id)
            if not _sid:
                return {'ok': False,
                        'error': '要送審的版本不存在，或不屬於這個 Model'
                                 '（實得 stage_id=%r、model_id=%r）' % (stage_id, model_id),
                        'error_key': 'err.stage.notfound',
                        'error_args': {'stage_id': stage_id}}
        else:
            _sid = _model_active_stage(conn, model_id)
        _sname = None
        try:
            if _sid:
                _sr = conn.execute('SELECT stage_name FROM model_ie_stage WHERE id=?',
                                   (_sid,)).fetchone()
                _sname = (_sr['stage_name'] if _sr else None) or None
        except Exception:
            _sname = None
    finally:
        conn.close()
    if not hids:
        return {'ok': False, 'error': '這個 Model 底下還沒有 ART／IE 表，沒有東西可送審'}
    done, errs = [], []
    # ★2a:所有 ART 一起送審,送審記錄記下全部 ART(ART 欄不得留空;沒有任何 ART 才是 None)
    _c2 = get_conn()
    try:
        _akey = model_art_key(_c2, model_id)
    finally:
        _c2.close()
    for hid in hids:
        r = submit_ie_review(hid, None, username, stage_name=_sname,
                             model_stage_id=_sid, eolr=eolr, art=(_akey or None))
        (done if r.get('ok') else errs).append(hid)
    if errs:
        return {'ok': False, 'error': '部分 header 送審失敗：%s' % errs,
                'submitted': done, 'failed': errs}
    # ★★C-450:★送審成功時★把【還沒填的格】一起帶回去(★提示,不阻止)——
    #   ★不帶回去的話「不擋」就變成「不講」,★員工不知道自己少填了什麼。
    _out = {'ok': True, 'model_id': model_id, 'header_ids': done, 'count': len(done)}
    if _advice:
        _out.update(_advice)
    return _out


def remove_art_from_header(art, header_id, confirm_delete=False):
    """Remove one ART from a header (or from any same-(model_name, eolr) sibling header).

    Task O：比對寬鬆（TRIM＋不分大小寫）＋檢查 rowcount（刪到 0 列→回 ok:false，不再靜默成功）。
    Task O-1：list_ie_records 把同 (model_name, eolr) 的兄弟 header 收斂成一筆、ART 取聯集，
    傳進來的 header_id 只是那組的代表；ART 可能掛在兄弟 header 上，所以要跨兄弟找，
    否則選單列得出來、按下去卻回「找不到該 ART」。
    確認關卡：移掉這個 ART 會讓該 header 清空＝連同該鞋型 IE 資料一起刪。
    不再靜默刪 —— 先回 needs_confirm + 實際筆數，由 manager 確認（confirm_delete=True）才執行。
    """
    conn = get_conn()
    try:
        hdr = conn.execute(
            'SELECT model_name, eolr FROM ob_header WHERE id=?', (header_id,)).fetchone()
        if hdr is None:
            return {'ok': False, 'error': '找不到此鞋型'}
        sib_ids = [x[0] for x in conn.execute(
            'SELECT id FROM ob_header WHERE model_name IS ? AND eolr IS ?',
            (hdr['model_name'], hdr['eolr'])).fetchall()]
        # 先找自己，再找兄弟：同一 ART 若同時掛在多顆 header 上，優先刪使用者當下這顆。
        target = next(
            (hid for hid in sorted(sib_ids, key=lambda x: (x != header_id, x))
             if conn.execute(
                 'SELECT 1 FROM ob_articles WHERE UPPER(TRIM(art))=UPPER(TRIM(?)) AND header_id=?',
                 (art, hid)).fetchone()),
            None)
        if target is None:
            return {'ok': False, 'error': '此鞋型中找不到該 ART'}
        # 這顆 header 上除了要移的這個，還有沒有別的 ART？沒有＝移完就清空＝整顆連 IE 資料刪掉。
        others = conn.execute(
            'SELECT COUNT(*) FROM ob_articles '
            'WHERE header_id=? AND UPPER(TRIM(art))<>UPPER(TRIM(?))', (target, art)
        ).fetchone()[0]
        will_delete_header = (others == 0)
        if will_delete_header:                       # 已指派的 header 不得被移到沒有 ART(連帶整顆清掉、指派一起消失)——先解除指派
            _us = _assignees_of_header(conn, target)
            if _us:
                return _assigned_art_error(art, target, _us, '沒有任何 ART(整筆會被清掉)')
        if will_delete_header and not confirm_delete:
            ie_rows = conn.execute(
                'SELECT COUNT(*) FROM ie_process WHERE header_id=?', (target,)).fetchone()[0]
            return {'ok': False, 'needs_confirm': True, 'art': art,
                    'header_id': target, 'model_name': hdr['model_name'],
                    'ie_rows': ie_rows,
                    'error': f'「{art}」是此鞋型最後一個 ART，'
                             f'移除會連同該鞋型 IE 資料一起刪除（{ie_rows} 筆）。'}
        cur = conn.execute(
            'DELETE FROM ob_articles WHERE UPPER(TRIM(art))=UPPER(TRIM(?)) AND header_id=?',
            (art, target))
        if cur.rowcount == 0:
            conn.rollback()
            return {'ok': False, 'error': '此鞋型中找不到該 ART'}
        remaining = conn.execute(
            'SELECT COUNT(*) FROM ob_articles WHERE header_id=?', (target,)
        ).fetchone()[0]
        deleted_header = False
        if remaining == 0:
            # 空 header 連同 IE 資料一併清掉（原本只刪 epph/rows/header，會在
            # ie_process/ie_stage/ie_review… 留下孤兒；跨兄弟刪後更容易踩到）。
            _purge_header(conn, target)
            deleted_header = True
        conn.commit()
        return {'ok': True, 'deleted_header': deleted_header}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def _purge_header(conn, header_id):
    """Delete one ob_header and ALL its related data on an open conn（呼叫端負責 commit）。
    含版本/送審/合併/稽核，避免刪鞋型留孤兒 ie_stage/ie_review/ie_process_group/ie_edit_log/lock_history。"""
    # ie_edit_log 綁 process_id / stage_id：先由本 header 的 process/stage 反查清除
    pids = [r[0] for r in conn.execute('SELECT id FROM ie_process WHERE header_id=?', (header_id,)).fetchall()]
    sids = [r[0] for r in conn.execute('SELECT id FROM ie_stage   WHERE header_id=?', (header_id,)).fetchall()]
    if pids:
        conn.execute(f"DELETE FROM ie_edit_log WHERE process_id IN ({','.join('?'*len(pids))})", pids)
    if sids:
        conn.execute(f"DELETE FROM ie_edit_log WHERE stage_id IN ({','.join('?'*len(sids))})", sids)
    conn.execute('DELETE FROM ie_process_group WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ie_process       WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ie_stage         WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ie_review        WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM lock_history     WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ie_assignments   WHERE header_id=?', (header_id,))
    # allocation_item：129 實得 116 筆孤兒就出在這裡沒被清（本表以 header_id 綁鞋型）
    conn.execute('DELETE FROM allocation_item  WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ob_articles      WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ob_epph          WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ob_rows          WHERE header_id=?', (header_id,))
    conn.execute('DELETE FROM ob_header        WHERE id=?',        (header_id,))


def delete_ie_header(header_id):
    """Delete a single ob_header record and ALL its related data."""
    conn = get_conn()
    try:
        _purge_header(conn, header_id)
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def create_ie_record(art, model_name, eolr):
    """Create a new ob_header + ob_articles record."""
    import datetime
    conn = get_conn()
    try:
        ts = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S')
        header_id = conn.execute(
            'INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at) VALUES (?,?,1,?,?)',
            (model_name, int(eolr), ts, ts)
        ).lastrowid
        conn.execute(
            'INSERT OR IGNORE INTO ob_articles (header_id, art) VALUES (?,?)',
            (header_id, art.strip())
        )
        conn.commit()
        return {'ok': True, 'header_id': header_id}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── Model 車 v2（M022）：鞋型名 → Model(唯一鍵) → ART。只動歸屬指標(ob_articles.model_id)，ie_process 零觸碰。──
# ── MP 掛在 Model 層（中樞裁定 2026-07-29／M026／D-25 源頭欄）───────────────────
#   結構：鞋名(顯示分組) → Model → 【C/S/A MP 是 Model 的屬性】 → ART 掛 Model(model_id 指標)。
#   取數方向：ART → ob_articles.model_id → model.cutting/stitching/assembly_mp。
#   同 Model 所有 ART 共用同一組 MP；同鞋名異 Model ＝ 不同 MP。MP 不掛 ART、不掛鞋名。
#   ★四段（M027，Jim 真機驗出 2026-07-31）：裁斷／針車／成型／**貼底**。
#   舊的 ob_epph 一直是四段，M026 只補了三段 → 貼底無處可填，使用者只能退回鞋名+EOLR 層填。
_MP_SEGMENTS = ('cutting_mp', 'stitching_mp', 'assembly_mp', 'stock_mp')


class IeInputError(ValueError):
    """帶**錯誤代碼**的輸入錯誤（I-B1 §六「錯誤訊息」三語化，隊列 5b）。

    ★**中文句子一個字都不改**（它仍是 `str(ex)`）—— 既有斷言、既有呼叫端零影響。
      本類只是**多帶** `key` ＋ `args`，讓畫面能用使用者的語言把同一句話再講一遍。
    ★為什麼不直接把句子翻譯掉：句子是**後端的權威表述**（帶著哪一段／哪一道／哪一欄，
      前端 `markBadFromError()` 還要靠它找到那一格）。翻掉它 ＝ 同一件事有兩份表述，
      而其中一份會先過期（D-42）。代碼化是「加一層索引」，不是「換掉原文」。
    ★前端拿不到 key（舊路徑、未代碼化的訊息）→ **照顯示後端原句**，不空白、不亂猜。
    """

    def __init__(self, msg, key, args=None):
        ValueError.__init__(self, msg)
        self.key = key
        self.args_map = dict(args or {})


def err_payload(ex, extra=None):
    """把 `IeInputError` 的代碼攤成 API 欄位；普通 ValueError 就只有原句。"""
    out = dict(extra or {})
    k = getattr(ex, 'key', None)
    if k:
        out['error_key'] = k
        out['error_args'] = getattr(ex, 'args_map', {}) or {}
    return out


def _coerce_mp(v, seg, field_key=None):
    """MP 源頭欄值→float 或 None（未填）。fail-loud：負數/非數字 → ValueError（不靜默存 0/NULL）。
    回 None ＝ 未填（下游 fail-loud 指名該段缺 MP，不預設）。0 合法（該段真的 0 人）。

    ★**全形數字要擋**（劇本幕七 7-3；本輪實測的真缺口）：
      Python 的 `float()` **會把全形數字吃下去** —— `float('１２３')` 實得 `123.0`。
      ∴ 員工用全形輸入法打的 `１２`，在畫面上看起來是 `１２`、存進庫變成 `12.0`，
      **兩者長得不一樣而系統不吭聲**（D-25 要防的「安靜地換掉使用者輸入」）。
      判準用 `isascii()`：非 ASCII 的數字字串一律擋，訊息要**告訴他怎麼修**（切半形），
      不是只說「格式錯誤」（F-026-4：說得出為什麼）。
    """
    if v is None or v == '':
        return None
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return None
        if not s.isascii():
            raise IeInputError(
                '%s 請用半形數字（實得「%s」，看起來是全形或含中文字元）。'
                '把輸入法切成半形再打一次。' % (seg, s),
                'err.mp.fullwidth', {'f': seg, 'v': s, 'fk': field_key})
        v = s
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise IeInputError('%s 必須是數字（實得 %r）' % (seg, v),
                           'err.mp.notnumber', {'f': seg, 'v': v, 'fk': field_key})
    if f != f or f in (float('inf'), float('-inf')):
        raise IeInputError('%s 不是有效數字（實得 %r）' % (seg, v),
                           'err.mp.invalid', {'f': seg, 'v': v, 'fk': field_key})
    if f < 0:
        raise IeInputError('%s 不可為負（實得 %s）' % (seg, f),
                           'err.mp.negative', {'f': seg, 'v': f, 'fk': field_key})
    return f


def create_model(model_key, display_name='', user='', cutting_mp=None, stitching_mp=None,
                 assembly_mp=None, stock_mp=None):
    """新增一個 Model（唯一鍵 model_key，如 OQR44）。display_name＝鞋型名(可同名)。manager 由 API 守門。
    ★MP 掛在 Model（M026＋M027／D-25 源頭欄）：**四段** cutting/stitching/assembly/**stock**_mp
    可建時填或事後 set_model_mp。未填＝None（下游 fail-loud 指名缺哪段），不靜默預設。"""
    key = (model_key or '').strip()
    if not key:
        return {'ok': False, 'error': 'model_key 必填'}
    try:
        c_mp = _coerce_mp(cutting_mp, 'cutting_mp')
        s_mp = _coerce_mp(stitching_mp, 'stitching_mp')
        a_mp = _coerce_mp(assembly_mp, 'assembly_mp')
        k_mp = _coerce_mp(stock_mp, 'stock_mp')
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO model (model_key, display_name, created_by, "
            "cutting_mp, stitching_mp, assembly_mp, stock_mp) "
            "VALUES (?,?,?,?,?,?,?)",
            (key, (display_name or '').strip(), user or '', c_mp, s_mp, a_mp, k_mp)
        )
        conn.commit()
        return {'ok': True, 'model_id': cur.lastrowid, 'model_key': key,
                'cutting_mp': c_mp, 'stitching_mp': s_mp, 'assembly_mp': a_mp, 'stock_mp': k_mp}
    except sqlite3.IntegrityError:
        conn.rollback()
        return _model_key_dup_error(conn, key)
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def set_model_mp(model_id, cutting_mp=None, stitching_mp=None, assembly_mp=None,
                 stock_mp=None, user=''):
    """設 Model 的**四段** MP（源頭欄，manager 人填）。只更新有傳進來的段；未傳的段不動。
    fail-loud：負數/非數字拒收（見 _coerce_mp）。傳空字串明確清為未填(NULL)。
    ★這是「每個 Model 各填各的」的寫入端：寫的是 `model.<seg>`（Model 層），
      **不是** `ob_epph.<seg>`（鞋名+EOLR 層）——後者正是三個 Model 被迫共用一組數字的根因。"""
    conn = get_conn()
    try:
        row = conn.execute("SELECT id FROM model WHERE id=?", (model_id,)).fetchone()
        if not row:
            return {'ok': False, 'error': 'Model 不存在'}
        sets, vals = [], []
        for seg, v in (('cutting_mp', cutting_mp), ('stitching_mp', stitching_mp),
                       ('assembly_mp', assembly_mp), ('stock_mp', stock_mp)):
            if v is not None:                       # None ＝ 本次不改該段；'' → 清為 NULL
                try:
                    vv = _coerce_mp('' if v == '' else v, seg)
                except ValueError as e:
                    return {'ok': False, 'error': str(e)}
                sets.append('%s=?' % seg); vals.append(vv)
        if not sets:
            return {'ok': False, 'error': '沒有要更新的 MP 段'}
        vals.append(model_id)
        conn.execute("UPDATE model SET %s, updated_at=datetime('now') WHERE id=?" % ','.join(sets), vals)
        conn.commit()
        m = conn.execute("SELECT cutting_mp, stitching_mp, assembly_mp, stock_mp "
                         "FROM model WHERE id=?", (model_id,)).fetchone()
        return {'ok': True, 'model_id': model_id,
                'cutting_mp': m['cutting_mp'], 'stitching_mp': m['stitching_mp'],
                'assembly_mp': m['assembly_mp'], 'stock_mp': m['stock_mp']}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── ★MP 儲存鍵 ＝ model_id + EOLR（Jim 手繪母本定案 2026-07-31）─────────────────
#   每個 Model 各一組，且每組再分 EOLR（60/120…）。兩個軸都要分得開：
#     舊法一「鞋名+EOLR」(ob_epph)  → 分得開 EOLR，**分不開 Model**（同鞋名多 Model 共用）
#     舊法二「model.<seg>_mp」(M026/M027) → 分得開 Model，**分不開 EOLR**
#   本層（model_mp，M028）兩個都分得開。舊的兩層一律**保留不動**（R2 只加不改）。
_MP_COLS = ('cutting_mp', 'stitching_mp', 'assembly_mp', 'stock_mp')


def _coerce_eolr(v):
    """EOLR 是每筆配置基準（60/120…）。fail-loud：非正整數拒收，不靜默當 0/預設。"""
    try:
        e = int(v)
    except (TypeError, ValueError):
        raise ValueError('EOLR 必須是整數（實得 %r）' % (v,))
    if e <= 0:
        raise ValueError('EOLR 必須為正數（實得 %s）' % e)
    return e


def set_model_mp_eolr(model_id, eolr, cutting_mp=None, stitching_mp=None,
                      assembly_mp=None, stock_mp=None, user=''):
    """設「某個 Model 在某個 EOLR 下」的 MP（源頭欄，manager 人填）。

    ★這是唯一的 MP 寫入口：鍵是 (model_id, eolr)。
      鞋名層與 ART 層**沒有**對應的寫入函式——MP 只能從 Model 進來（母本硬規則）。
    只更新有傳進來的段；未傳的段不動；傳空字串明確清為未填(NULL)。
    """
    try:
        e = _coerce_eolr(eolr)
    except ValueError as ex:
        return {'ok': False, 'error': str(ex)}
    vals = {}
    for seg, v in (('cutting_mp', cutting_mp), ('stitching_mp', stitching_mp),
                   ('assembly_mp', assembly_mp), ('stock_mp', stock_mp)):
        if v is None:
            continue                       # 本次不改該段
        try:
            vals[seg] = _coerce_mp('' if v == '' else v, seg)
        except ValueError as ex:
            return {'ok': False, 'error': str(ex)}
    if not vals:
        return {'ok': False, 'error': '沒有要更新的 MP 段'}
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在'}
        row = conn.execute('SELECT id FROM model_mp WHERE model_id=? AND eolr=?',
                           (model_id, e)).fetchone()
        if row:
            sets = ','.join('%s=?' % k for k in vals)
            conn.execute("UPDATE model_mp SET %s, updated_by=?, updated_at=datetime('now') "
                         "WHERE model_id=? AND eolr=?" % sets,
                         list(vals.values()) + [user or '', model_id, e])
        else:
            cols = ['model_id', 'eolr'] + list(vals)
            conn.execute(
                "INSERT INTO model_mp (%s, updated_by, updated_at) VALUES (%s,?,datetime('now'))"
                % (','.join(cols), ','.join('?' * len(cols))),
                [model_id, e] + list(vals.values()) + [user or ''])
        conn.commit()
        got = conn.execute('SELECT %s FROM model_mp WHERE model_id=? AND eolr=?'
                           % ','.join(_MP_COLS), (model_id, e)).fetchone()
        out = {'ok': True, 'model_id': model_id, 'eolr': e}
        out.update({k: got[k] for k in _MP_COLS})
        return out
    except Exception as ex:
        conn.rollback(); return {'ok': False, 'error': str(ex)}
    finally:
        conn.close()


def list_model_mp(model_id):
    """該 Model 底下所有 EOLR 組的 MP（畫面一個 Model 展開成幾列就照這個）。"""
    conn = get_conn()
    try:
        rows = conn.execute('SELECT eolr, %s FROM model_mp WHERE model_id=? ORDER BY eolr'
                            % ','.join(_MP_COLS), (model_id,)).fetchall()
        return {'ok': True, 'model_id': model_id, 'rows': [dict(r) for r in rows]}
    finally:
        conn.close()


def _model_mp_eolr_map(conn):
    """一次撈出 (model_id, eolr) → 四段 MP（避免逐列開 conn）。"""
    out = {}
    for r in conn.execute('SELECT model_id, eolr, %s FROM model_mp' % ','.join(_MP_COLS)):
        out[(r['model_id'], r['eolr'])] = {k: r[k] for k in _MP_COLS}
    return out


# ── ★IE 秒層：MP 是衍生值（Jim 定案 2026-08-01）──────────────────────────────
#   手填的是**每道的 IE 秒**（源頭欄，黃底）；MP 由公式算出（衍生欄，灰底鎖死）。
#   MP = Σ(IE 秒) ÷ (3600 ÷ EOLR)　　公式出處見 M029 desc（程式碼＋規格書兩處互證）。
#   加總鏈：道 MP → 分區 MP → 段 MP。
IE_SEGMENTS = ('cutting', 'stitching', 'assembly', 'stf')
SEG_LABEL = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型', 'stf': 'STF'}
# 裁斷分區＝Jim 指定清單（母本硬規則）。其餘段**不硬編**，從真庫 ie_process 該段實際結構讀。
# ★★D-3 已【整項回退】（Jim 2026-08-06 更正，F-131）：
#   D-3 曾在此新增第 9 個裁斷分區「同材共裁」，**那是中樞誤判**。
#   ★正解：「同材共裁」是**外移單位**，不是 cutting 的分區。它裝的是
#     ATOM／Laser／EMMA／YINGHUI 這些**機台分區**的部件被勾走之後的明細，
#     只出現在**編制表的勾選表**那一層。IE 表沒有這個東西。
#   ★誤判來源：把真檔某一份的「同材共裁」分頁當成系統分區——
#     那是 IE 人員自己把外移單位做成分頁，**不進系統、系統不照抄**。
#   ★回退安全性（實查為憑，非推定）：真形狀庫 `ie_process` 中
#     `zone='同材共裁'` ＝ **0 列**（全表 20434 列）→ 移除不會丟任何資料。
#     依 F-103① 不刪 Jim 確認過的欄位；本分區是**中樞誤判新建的**，不在該保護範圍。
#   ★分區定版隨之改回 **18 個**：裁斷 8 ＋ 針車 4 ＋ 成型 2 ＋ STF 4。
#     （F-121／F-125 之二的「19 個」以及 F-115／F-119 提到的同材共裁，一併作廢。）
#   ★**不要動編制表側**：`ALLOCATION_UNITS` 的外移單位「同材共裁自動化」是對的，
#     那才是這個名稱真正該在的地方。本次回退只撤 IE 表分區這一面。
# ★★其它直工 —— ★**水蜘蛛在 Jim 的 Excel 裡不是分區，是【其它直工】的一列**。
#   ★逐格實得（`裁斷` R73-R77 / `針車` R36-R40 / `成型` R29-R33 / `STF` R34-R38）：
#       ■ 分區:其它直工　欄 ＝ 序號 | 流程 | 實際人數（★只有三欄）
#       第 1 列「流程」＝ 水蜘蛛，第 2 列「流程」＝ 配色員
#   ⇒ ★系統把「水蜘蛛」做成一個**分區**（三欄，含理論人數）＝ ★與 Excel 不一致
#     ⇒ 依 BT-18 改系統：★**其它直工是分區，水蜘蛛是它的一列**。
#   ★BT-25 逐字:「其它直工…★只取實際人數」「★它沒有標準時間欄」
#   ★BT-26 逐字:合計 ★標時【跳過】水蜘蛛與其它直工;★人數【含入】
#     機械佐證（★不是我推的，是 Excel 自己的公式）：`裁斷` R6 三條鏈 ——
#       標時鏈 `=J14+M14+P14+S14+V14+Y14+AB14+E22+I30+I38+I46+I54+E62+E70`  ★不含其它直工
#       理論鏈 `=K14+N14+…+F62+F70`                                        ★不含其它直工
#       人數鏈 `=L14+O14+…+G70+C78`                                        ★★結尾 `+C78` ＝ 其它直工
OTHER_DIRECT = '其它直工'
OTHER_DIRECT_COLS = ['process_name', 'actual_operators']

# ★★C-320（2026-08-17，S9-1 真畫面實得）：★裁斷段的分區清單★補上【其它直工】。
#   ★★怎麼抓到的（★這一項是 S8 的逐格比對★量不到的）：
#     S8 比的是「★**這 23 個分區的欄**對不對」——★它是【拿著分區名去問系統】。
#     ★而畫面上的分區清單是★**另一條路**：`ie_zones_for()` → 本清單／`ZONES_FALLBACK`。
#     （★C-835：這一支原本叫 `ie_zones_with_source()`，依 21-3 R-4 併成 `ie_zones_for()`。）
#     ⇒ ★欄全對、★而畫面上★根本沒有那個分區的表格。
#     ★S9-1 真畫面實得逐字：「★畫面上找不到這一分區的表格(table.zt[data-zone])」★共 8 個分區。
#   ★★∴ 判準（★寫進 09_失敗紀錄）：★**「欄對得上」不等於「畫面上有那一區」** ——
#     ★逐格比對要多一個維度：★**分區清單本身**。
# ★★2026-10-12(中樞 20261012_1045 條 3):分區清單與區數【不得寫死】——原本這裡的 `CUTTING_ZONES_SPEC`(裁斷 9 區寫死清單)與 `ZONES_FALLBACK`(其餘三段寫死清單)已移除;
#   分區清單的唯一來源是 `ie_excel_source.expected_zones()` / `ie_zones_for(seg)`(⑦對照表 + 已核准修正單覆蓋層,如品包)。
#   外部讀者(測試/工具)仍可用 `db.CUTTING_ZONES_SPEC` / `db.ZONES_FALLBACK` 這兩個名字——現在由檔尾的模組 `__getattr__` 即時從來源導出,不是常數。

# ★其餘段的 fallback：**不是憑空編的**，是 2026-08-01 從真庫機械讀出來的該段實際分區
#   （`SELECT DISTINCT zone FROM ie_process WHERE segment=?` on
#    D:\smartpn-secrets\real_db_for_recon\atlas.db）。
#   使用順序：**優先讀當前庫的真結構**；讀不到（全新安裝、庫裡還沒有 IE 資料）才用這份，
#   否則員工在新機器上會連一個分區都看不到、什麼都輸入不了。
#   ★fallback 會在回傳裡標 `source='fallback'`，畫面要讓人看得出來這不是本機真結構。
# ★★D-2（中樞 2026-08-05 差異表裁定）：**退路內容要與真庫一致**。
#   修之前的落差（2026-08-05 對 129 真形狀庫逐段比對實得）：
#       stitching  真庫 主流/支流/水蜘蛛/電腦針車    退路缺【水蜘蛛】、多【折边】
#       assembly   真庫 成型/成型UV/成型主區/水蜘蛛  退路缺【成型】【水蜘蛛】
#       stf        真庫 打粗/水洗/水蜘蛛/照射/貼底    退路缺【水蜘蛛】
#   ★`成型` 真庫有 **120 列**卻不在退路裡 → 一旦走 fallback，那 120 列的分區
#     **在畫面上根本不存在**；D-1 上線後更嚴重：`get_zone_cols` 直接回 None。
#   ★`折边` 真庫 0 列但**刻意保留**——F-090：它「該有，只是還沒建資料」，
#     不得因 0 列而移除。∴ 退路 ⊇ 真庫，而不是 ＝ 真庫。
# (ZONES_FALLBACK 寫死清單已移除,見上方說明)


# ── ★C-007：地基版（cea4a81）的「每分區各自欄位」四支函式，原樣搬過來 ──────────
#   來源：`ie_cell_detail.html` 的 CUTTING_ZONE_TYPE / postFieldsOf / getZoneCols / _rowStd。
#   ★**複製不重寫**：規則一字不改，只把資料來源從 `header_id` 換成 `model_id + EOLR`。
#   ★為什麼一定要有這層：真庫實得 `post_*` **只在 裁斷機／EMMA 有值，其餘 18 個分區一列都沒有**
#     → 分區真的決定了哪些欄有意義。把所有分區統一成同一組欄，就是把這層結構抹掉。
# ★★F-132（Jim 2026-08-06 更正二）：**EMMA 由 `C` 改 `B`** —— 它需要 post 欄群。
#   實查為憑（真形狀庫 `ie_process`，`segment='cutting'`，逐分區數 `post_*_std` 非空非零）：
#       裁斷機   6031 列 → 4718 列有 post（marking4369/skiving480/attach789/edge669/heat706）
#       EMMA       47 列 →   20 列有 post（skiving4／attach8／edge8／heat4）  ← ★就是它
#       ATOM      166 列 →    0 列有 post          Laser 25 列 → 0 列
#       裁斷手工/YINGHUI/移印/轉印 → 真庫 0 列
#   ∴ 真庫實證「需要 post 欄群」的只有**裁斷機（已是 A）與 EMMA**。EMMA 先前掛 `C`
#     （`post_fields_of('C')` ＝ `[]`）→ **那 20 列 post 資料在畫面上一欄都不會出現**，
#     且不會有任何錯誤訊息 —— D-25 要防的「安靜地不見」。這是真缺陷，非風格問題。
#   ★為什麼是 `B` 不是 `A`：`B` ＝ `POST_ALL[:5]`（不含磨皮），涵蓋 EMMA 實得的四種；
#     `post_polish` 依 F-021 註記**全庫 0 列有值** → 不必為 EMMA 多開一欄空的。
#   ★佐證 `B` 本來就是留給它的：改之前**沒有任何分區掛 `B`**，而 `post_fields_of()`
#     專門為 `B` 寫了一個分支 —— 掛載遺失，不是這個 type 沒用。
# ★★YINGHUI 維持 `D`，**未照「改結構 B」的字面改**（據實記，理由是地基衝突）：
#   `D` ＝ 烘鞋垫／轉印鞋垫 **2 組**（`POST_LABEL_D`），正是 **F-021 明載**的
#   「YINGHUI 另有 2 組（烘鞋垫、轉印鞋垫）」。若照字面改成 `B`，post 會變成
#   `POST_ALL[:5]`（印线/削皮/贴补强/涂边/热压）→ **烘鞋垫與轉印鞋垫兩組直接消失**，
#   與 F-021 正面衝突。中樞令的實質要求是「YINGHUI 要有 post 欄群、不是純機器型」，
#   而 `D` **已經滿足**且比 `B` 精確。∴ 只更正 CSV（把它從 13 欄純機器型改掉），
#   code 不動。此為代號歸屬問題、非內容異議，已列 PENDING_RULINGS 待中樞裁。
CUTTING_ZONE_TYPE = {'裁斷機': 'A', '裁斷手工': 'M', 'ATOM': 'C', 'EMMA': 'B',
                     'Laser': 'C', 'YINGHUI': 'D', '移印': 'E', '轉印': 'E'}
WATER_SPIDER = '水蜘蛛'

# ══════════════════════════════════════════════════════════════════════════════
# ★★C-310（2026-08-17，ORDERS_20260817_1900 S6）：★Jim 的 Excel 成為欄位與公式的【本體】
#
#   ★依據 **BT-17 / BT-18 / BT-19**（`DC\02_確認結果.md` 七之二節，Jim 2026-08-17 逐字）：
#     BT-17 `IE規格書_Jim版.xlsx` 的 裁斷/針車/成型/STF/SUM ＝ ★**規格書本體，一格不動**
#     BT-18 ★**系統與 Excel 不一致 → 一律改系統**，不改 Excel
#     BT-19 往後改動:★先改 Excel → 再改系統
#
#   ★`ie_excel_source.py` 是**執行期直接讀那個 xlsx**（★沒有第二份定義）——
#     ★不是手打的。理由不是省事：手打 **225** 個欄名 ＝ 225 次打錯的機會，
#     ★而打錯了在畫面上看起來完全正常（D-25 要防的「安靜地錯」）。
#     Excel 改了 → 重跑產生器 → 這一層自動跟上（BT-19 的路徑就是這樣落地的）。
#
#   ★**匯入失敗一律 fail-soft 成 None**，不 raise：這一層是**覆寫層**，
#     它掛不上時系統要退回既有行為（19 個舊分區照樣能用），
#     ★而不是整個後端起不來 —— 起不來的話 129 現場會直接掛掉。
#     ★但它掛不上時 `ie_excel_ok()` 回 False，S8 的逐格比對會**當場判不合格**，
#     ∴ 「安靜地退回舊行為」不會被當成通過。
# ══════════════════════════════════════════════════════════════════════════════
# ★★C-508(Jim 2026-08-18,ORDERS_20260818_1100 S1)：★欄位規格改成【執行期讀 Excel】。
#
#   ★★換掉的是什麼:先前 `ie_excel_spec.py` 是【由 Excel 機械產生的靜態表】——
#     ★就算是機械產生的,★它仍然是一份【與 Excel 並存的定義】:
#     ★Jim 改了 Excel 而沒有人重跑產生器 ⇒ ★兩邊分岔,★而分岔是安靜的。
#   ★Jim 2026-08-18 逐字:「★Excel 是執行期讀取的唯一來源,系統不保留第二份欄位定義」
#     「★沒有第二份,就不會有差異,也不需要比對迴圈」
#   ⇒ ★`ie_excel_source` 每次取用都看一次檔案(mtime/size),★變了就重新解析
#     ⇒ ★★改 Excel 一格 → 重整畫面就變了,★程式碼一行都不必動。
#   ★★fail-loud:★讀不到/解析失敗 ★不回退到內建定義 —— `ie_excel_error()` 會回一句話,
#     ★畫面要把它顯示出來(「安靜地退回舊定義」正是這一輪要根治的東西)。
# ══════════════════════════════════════════════════════════════════════════════
try:
    import ie_excel_source as _XLS
except Exception:                     # pragma: no cover - 只在檔案缺失時走到
    _XLS = None


def ie_excel_ok():
    """Excel 規格來源掛上了嗎。"""
    return _XLS is not None and _XLS.ok()


def ie_excel_error():
    """★讀不到 / 解析失敗時的那一句話（★給畫面顯示,不得吞掉）。"""
    if _XLS is None:
        return '規格來源模組載入失敗（ie_excel_source）'
    return _XLS.load_error()


def ie_excel_source_info():
    """★現在讀的是哪一個規格檔（★證據用）。"""
    if _XLS is None:
        return {'path': None, 'ok': False, 'error': '規格來源模組載入失敗'}
    return _XLS.source_info()


def excel_zone_keys():
    """Excel 上定義過的 (segment, zone) 全集。"""
    return set(_XLS.EXCEL_ZONE_COLS) if ie_excel_ok() else set()


# ★Excel 上的分區名 —— ★系統舊名與它不同的，依 BT-18 ★改系統（不是改 Excel）。
#   ★保留舊名可讀（`ZONE_ALIAS`）：129 舊路 `ie_process` 有 10,295 列用舊名，
#   ★改名不得讓那些列讀不出來（F-063 的同一條紀律：既有資料一筆不動）。
ZONE_ALIAS = {('stitching', '主流'): '針車主流',
              ('stitching', '支流'): '針車支流',
              ('assembly', '成型主區'): '成型主流',
              ('assembly', '成型'): '成型主流'}



# ★Excel 的後製組名 → schema 欄名前綴。★這張表是**對照**，不是新定義：
#   六個組名逐字取自 `裁斷` R10 的 M/P/S/V/Y/AB 欄，右邊是 `POST_ALL` 既有欄名。
#   ★「涂边」對 `post_edge`、「打磨」對 `post_polish` —— ★見 POST_LABEL 的改名說明。
_POST_GROUP_KEY = {'印线/画线': 'post_marking', '削皮': 'post_skiving',
                   '贴补强': 'post_attach', '涂边': 'post_edge',
                   '热压': 'post_heat', '打磨': 'post_polish'}

# ★★C-050 之四（2026-08-15）：**結構 C · 機器型的六個分區**（規格 2-3 逐字
#   「六個機器型分區欄位完全相同」）。具名一份，讓「欄清單／衍生欄／公式分派」
#   三處讀同一個集合 —— 三處各寫一份就是 D-42 的「重複即腐爛」，
#   而腐爛的形狀會是「有些區有機器效率、有些沒有」，且畫面上看不出為什麼。
MACHINE_TYPE_ZONES = ('ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印')
# 顯示順序須與表頭一致，各組總計才會對齊該組（地基版原註）
POST_ALL = ['post_marking', 'post_skiving', 'post_attach', 'post_edge',
            'post_heat', 'post_polish']
# ★★C-310：`post_edge` 與 `post_polish` 的顯示名依 Excel 改名（BT-18 + C-277
#   「★使用者看到什麼就顯示什麼」）。★逐格實得（`裁斷` R10 V/AB 欄）：
#       Excel「涂边」    ← 系統原寫「涂边/烘毛边」
#       Excel「打磨」    ← 系統原寫「磨皮」
#   ★只改【顯示名】，★schema 欄名 `post_edge` / `post_polish` ★一個位元不動 ——
#     改欄名要 migration，而 129 舊路那些列會讀不出來（F-032 / F-063）。
#   ★★「磨皮 → 打磨」不是同義換字:★Jim 在 Excel 上打的是「打磨」，
#     ★而現場的人看到的必須是他打的那個字，否則對不上他的表。
POST_LABEL = {'post_marking': '印线/画线', 'post_skiving': '削皮', 'post_attach': '贴补强',
              'post_edge': '涂边', 'post_heat': '热压', 'post_polish': '打磨'}
# type D（YINGHUI）借用前兩組欄位存「烘鞋垫 / 轉印鞋垫」（地基版原註）
POST_LABEL_D = {'post_marking': '烘鞋垫', 'post_skiving': '轉印鞋垫'}


def legacy_post_keys(zone_type):
    """【舊寬欄對照】各 zone type 在 `model_ie_process` 上有哪幾組舊 `post_*` 寬欄(A＝6 組／B＝5 組／D＝2 組／其餘無)。

    ★2026-10-10(C-1382):這**不是**「畫面預設顯示哪幾組」。post 清單只由 `model_post_op` 決定(BT-28~BT-32:
      掛 Model 層、動態、不得寫死);這張對照只用在【把舊寬欄的值對回哪個 key、叫什麼名字】——
      遷移(`migrate_post_to_long`)與回填工具(`tools\\backfill_post_ops.py`)用它,畫面與小計不用。
    """
    if zone_type == 'A':
        return list(POST_ALL)
    if zone_type == 'B':
        return POST_ALL[:5]
    if zone_type == 'D':
        return ['post_marking', 'post_skiving']
    return []


def post_fields_of(zone_type):
    """★已不再有寫死預設(C-1382,中樞 2026-10-10):一律回 `[]`。

    原本這裡回「各 zone type 預設顯示哪幾組」(A＝6 組…),沒有 `model_post_op` 的 Model 就拿它當清單 ——
    與 BT-28~BT-32「post 清單掛 Model 層、動態、不得寫死」直接衝突(Model 125 沒設任何 post 工序,畫面卻顯示 6 個工序名)。
    現在畫面與小計**只讀 `model_post_op`**;函式保留(呼叫端契約不變),但永遠回空。舊寬欄對照見 `legacy_post_keys()`。
    """
    return []


# 地基版把裁斷的「機台分區」交給 _cutHead/renderCuttingRow 渲染（不是 getZoneCols）——
# 那條路才有 連刀／刀數/H。MACHINE_ZONES 之外的裁斷區才走 getZoneCols 的精簡三欄。
MACHINE_ZONES = {'裁斷機', 'ATOM', 'Laser', 'EMMA', 'YINGHUI', '移印', '轉印'}


def known_zone(segment, zone):
    """這個分區在系統裡**真的有定義**嗎（D-1 fail-loud 的判準）。

    ★純結構判斷，不連庫 —— `get_zone_cols()` 本身是純函式，不該為了驗名字去開連線。
      真庫那一份由 `ie_zones_for()` 負責；本函式只認**結構上宣告過**的分區。
    """
    z = (zone or '').strip()
    if not z:
        return False
    if z in (WATER_SPIDER, '_summary'):
        return True
    # ★★C-310：★Excel 上定義過的分區一律認得（BT-17:Excel ＝ 本體）。
    #   ★這一條放在最前面而不是最後:★原本 `其它直工` / `針車主流` / `針車支流` /
    #     `成型主流` / `成型支流` ★五個分區 `get_zone_cols()` 回 **None**（D-1 fail-loud）
    #     ⇒ ★Jim 的 Excel 上有的分區，★系統當成【幽靈分區】擋掉。
    #   ★實得（C-302 逐格比對）:★系統不認的分區 ＝ **9** 個
    #     （四頁的其它直工 ×4 ＋ 針車主流/針車支流 ＋ 成型主流/成型支流…）。
    if ie_excel_ok() and (segment, z) in _XLS.EXCEL_ZONE_COLS:
        return True
    if segment == 'cutting':
        return z in CUTTING_ZONE_TYPE             # ★清單類寫死(SPEC/FALLBACK)已移除:Excel 定義過的分區上面那條已一律認得(1045 條 3)
    # ★★C-829（G-80 / SPEC 第二十一部 21-3 R-2・R-5）：★這裡原本是【讀舊表 `ie_process`】
    #   —— `return z in (ie_zones_for(segment) or [])`（★舊註記 D-2「分區一律以真庫為準」）。
    #   ★★為什麼要拿掉（★不是為了好看）：`ie_zones_for()` 最後讀的是
    #     `SELECT DISTINCT zone FROM ie_process` ⇒ ★★舊表【多一列】就等於【多一個定義】，
    #     ★而 `ie_process` 是**舊路的資料**、不是**分區的定義**。
    #     ★實測（C-828 21-1-b）：只往舊表塞三列從沒定義過的分區名，
    #       `known_zone()` False → True、`get_zone_cols()` None → **8 欄**，★且沒有任何告警
    #       ⇒ ★★D-1 的 fail-loud 被**資料**關掉了。
    #   ★★而這一條本來就與本函式自己的 docstring 相違（★上面逐字：
    #     「純結構判斷，不連庫…本函式只認**結構上宣告過**的分區」）
    #     ⇒ ★本次是讓碼回到它自己那一句，★不是新規矩。
    # ★★舊名【仍然認得】，★改由 `ZONE_ALIAS` **宣告**認得（★不是由**資料**認得）：
    #   ★129 舊路 `ie_process` 那 10,295 列用的是舊名（`主流`/`支流`/`成型主區`/`成型`），
    #   ★規格 `08_環境與已知限制` L180 逐字「不得因無 Model 而消失」
    #   ⇒ ★這四個名字一列都不能讀不出來。
    #   ★★而實查（C-829；母體：全庫 437 個 .py，遮掉註解與字串後的整字比對）：
    #     `ZONE_ALIAS` 【會叫】的呼叫端 = **0**（★唯一那一處是它自己的定義行 L2643）
    #     ⇒ ★★上面三處註解寫著「舊名仍認得，見 `ZONE_ALIAS`」——
    #       ★其實一直是**靠這條讀舊表的路**在認得，★`ZONE_ALIAS` 從來沒有被叫過。
    #   ⇒ ★★本次把那個宣稱**接上去**：舊名改由這張**靜態對照表**認得
    #     ⇒ ★舊表是空的時候它**照樣認得**（★而原來那一條反而認不得），
    #     ★而舊表多一列假分區它**不會**多認一個。
    if (segment, z) in ZONE_ALIAS:
        return True
    return False


# ★★Q1（Jim 2026-08-10）：補 80 欄 A 批 —— **只加欄清單，不動 schema**。
#   來源優先序：`00_HANDOFF/IE_標準格式.csv`（F-147，唯一基準）＞ `IE_80COL_GAP.csv`。
#   兩者衝突時以標準格式為準——gap 表自己寫著「IE_標準格式.csv 在本機找不到 → 不猜欄名」，
#   它是在**沒有基準**的情況下點名的；基準到齊後就該以基準為準。
#
#   ★A 批 51 格 → 實做 **33 格**，另 **18 格不做**（逐格有據，非估計）：
#     ·水蜘蛛 4 分區 × 3 欄 ＝ 12 格：標準格式給水蜘蛛**只有 2 欄**
#       （工序名稱／實際人數），沒有 eolr／備註／設備種類。硬加會讓
#       Q1 自己的紅向①「該分區欄數 ＝ 標準格式欄數」當場轉紅。
#     ·`equipment_type` × 6 個裁斷分區 ＝ 6 格：標準格式的裁斷段
#       **只有 ATOM 有設備種類**，EMMA／Laser／YINGHUI／裁斷手工／裁斷機／轉印都沒有。
#     這 18 格寫進 PENDING_RULINGS，暫定不做、待裁。
#
#   ★欄名用 **schema 名**（`remark`／`equipment_type`），不是標準格式的中文對應名
#     （`note`／`machine_type`）——本函式回的是資料欄 key，且 Q1 明令不動 schema。
#     schema 實得 43 欄（`migrate.py` 遷移鏈掃出）確認 `eolr`／`remark`／
#     `equipment_type`／`seq` 都在，A 批「schema 有」成立。
#   ★**`seq` 不在這裡**（紅向②）：序號是**即時算列序**、渲染層產生，
#     不進資料欄——現況同分區 seq 已重複 1957 組，存欄位等於把錯的鍵固化。
#   ★附加欄的先後 = 標準格式列出這三欄的相對順序（備註→設備種類→EOLR）。
#     標準格式沒給它們「欄序」值，∴ **顯示位置屬暫定、待裁**（已列 PENDING_RULINGS）。
#   ★★2026-08-10 二修（F-158「紅向不准寫死欄數，一律從標準格式算出」）：
#     本表改為**由檔案機械推導**的結果，判準是一條規則、不是一份人挑的清單：
#         標準格式列為缺的欄 ∩ schema 有的欄 ∩ 非 seq ∩ 不在 base 裡
#     ∴ 不再引用 gap 表的「A 批」當範圍 —— gap 表是在沒有基準時點名的，
#       它**漏列**了 cutting/移印 與 stitching/折边 的 eolr、ATOM 的
#       `process_name`／`allowance_pct`、裁斷機的 `normal_time`／`allowance_pct`，
#       而那些全都符合「schema 已有、只改欄清單」的 A 批定義。
#     ★表仍寫成靜態字面，但**它必須等於推導結果**，由 `test_q1_abatch_cols`
#       每次跑時重算比對。寫成執行時讀 CSV 會讓後端多一個
#       `00_HANDOFF/` 檔案的執行期相依（那個目錄不隨後端出貨）。
#     ★`normal_time` 進裁斷機這一格與 F-024（type A 十欄不含正常時間）有張力，
#       **F-170（Jim 2026-08-10）裁定：以 F-147「標準格式＝唯一基準」為準，暫定轉正式。**
#       F-024 不刪，就地標「以 F-147 為準」（見下方 `row_normal_time` 的引用處）。
#     ★F-169：欄名最終以 `IE_標準格式.csv` 的「欄位名(系統)」為準（`note`／`machine_type`），
#       現行 schema 的 `remark`／`equipment_type` 是**過渡態**，收斂屬 Q4（F-168 已放回隊列）。
ZONE_EXTRA_COLS = {
    ('assembly',  '成型UV'):   ['eolr'],
    ('assembly',  '成型主區'):  ['eolr'],
    ('cutting',   'ATOM'):    ['process_name', 'machine_speed',
                               'machine_cut_time', 'allowance_pct',
                               'machine_type', 'eolr'],
    # ★★C-050 之四（2026-08-15，S3 第一趟實得）：**結構 C 的六個機器型分區補
    #   `machine_speed` / `machine_cut_time`**（規格 2-3「六個機器型分區欄位完全相同」）。
    #   實得：EMMA／Laser／YINGHUI／移印／轉印 五區 `缺欄 ['machine_cut_time']`
    #   ⇒ 規格 2-3 #7「機器效率 ＝ 3600 ÷ 機器切割時間」**算不出來**（畫面上是空的）。
    #   ★ATOM 早就有這兩欄（見上面那一列）—— 六區「完全相同」這句話先前只對一區成立。
    #   ★`machine_type`（機器名稱，規格 2-3 #12）一併補齊：同一條「六區相同」。
    #     ★2026-08-10 Q1 當時把它列為「標準格式的裁斷段只有 ATOM 有設備種類」而不做；
    #       那是**標準格式的欄序表**沒列，不是規格 2-3 沒要求。以 DC 規格 2-3 為準（C-029①）。
    ('cutting',   'EMMA'):    ['machine_speed', 'machine_cut_time',
                               'machine_type', 'eolr'],
    ('cutting',   'Laser'):   ['machine_speed', 'machine_cut_time',
                               'machine_type', 'eolr'],
    ('cutting',   'YINGHUI'): ['machine_speed', 'machine_cut_time',
                               'machine_type', 'eolr'],
    ('cutting',   '移印'):     ['machine_speed', 'machine_cut_time',
                               'machine_type', 'eolr'],
    # ★★C-050 之四：**裁斷手工是結構 B**（規格 2-2「B 裁斷橫向：裁斷機、裁斷手工，14+post×3」）。
    #   實得：`缺欄 ['layers_per_cut','qty_per_pair','cut_per_hour','interlock_cut','allowance_pct']`
    #   ⇒ 五個源頭欄都不在畫面上 ⇒ **只能手填標時**，刀數公式整條走不到。
    #   ★與裁斷機補**同一組**（同結構就是同欄），不逐區各挑一份。
    ('cutting',   '裁斷手工'):  ['layers_per_cut', 'qty_per_pair', 'cut_per_hour',
                               'interlock_cut', 'normal_time', 'allowance_pct',
                               'cut_machine_operators', 'eolr'],
    ('cutting',   '裁斷機'):   ['normal_time', 'allowance_pct',
                               'cut_machine_operators', 'eolr'],
    ('cutting',   '轉印'):     ['machine_speed', 'machine_cut_time',
                               'machine_type', 'eolr'],
    ('stf',       '打粗'):     ['eolr'],
    ('stf',       '水洗'):     ['eolr'],
    ('stf',       '照射'):     ['eolr'],
    ('stf',       '貼底'):     ['eolr'],
    ('stitching', '主流'):     ['eolr'],
    ('stitching', '折边'):     ['eolr'],
    ('stitching', '支流'):     ['eolr'],
    # ★★C-097（2026-08-15，G-31 / BT-15）：`電腦針車` 欄清單對齊規格 2-4（18 欄）。
    #   ★兩處改動，各有出處：
    #     ＋`machine_qty`   規格 2-4 **#18 機器數量**（手填，整數）。
    #                       實得：`machine_qty` **早就在 schema 裡**（`PRAGMA` 65 欄含它），
    #                       ★缺的只是「沒列進這個分區的畫面欄清單」——
    #                       ∴ 這是**補清單**，不是補欄，**不需要 migration**（F-032：查不到 ≠ 沒有）。
    #     −`machine_speed`  機器速度是**結構 C（機器型）**的欄（規格 2-3 #5），
    #                       ★規格 2-4 的 18 欄裡**沒有它**。留著會讓本分區多一欄，
    #                       而 Q1 紅向①的判準是「該分區欄數 ＝ 標準格式欄數」→ 多一欄就轉紅。
    #
    #   ★★為什麼本輪【沒有】新增任何 schema 欄（據實記，與工單的假設不同）：
    #     工單 1-3 寫「migrate.py 只加不改，新增八欄」。**逐欄實查後實得：一欄都不用加。**
    #       雙每次   `pairs_per_bobbin`   ✅ schema 已有
    #       手工時間 `manual_time`        ✅ schema 已有
    #       換夾板   `clamp_change_time`  ✅ schema 已有
    #       機器時間 `machine_time`       ✅ schema 已有
    #       機器數量 `machine_qty`        ✅ schema 已有（只是沒列進本分區清單 → 本次補）
    #       換線芯／總共時間／機器效率     ★**衍生欄，D-25 明訂不落庫**
    #                                     → 在 `ZONE_DERIVED_COLS`，由取值鏈算，取 `<欄名>_calc`
    #     ∴ 照工單字面去 ALTER TABLE 會：①重造已存在的四欄（F-032 class-1）
    #       ②把三個衍生欄落庫（★違反 D-25：落庫就會有人去改它，改了就跟源頭對不上）。
    #     ★工單的假設是「這一整套都還沒做」，實得是 **C-050 已經做完計算鏈**，
    #       只差這一個欄清單。**照實得做，不照假設做。**
    ('stitching', '電腦針車'):  ['pairs_per_bobbin', 'manual_time',
                               'clamp_change_time', 'machine_time',
                               'machine_qty', 'eolr'],
}


# ★★衍生欄（性質＝**公式**）的補欄清單 —— 與上面那張表**刻意分開**。
#
#   兩張表的差別是一句話：`ZONE_EXTRA_COLS` 是「schema 有欄、只是沒列進畫面」，
#   本表是「**schema 永遠不會有這一欄**，值由取值鏈讀取時算」。
#   ★分開而不是併成一張的理由（不是風格問題）：
#     `test_q1_abatch_cols` 對 `ZONE_EXTRA_COLS` 的斷言是
#     「＝ 標準格式列為缺的欄 **∩ schema 有的欄**」。把公式欄塞進去，那條斷言只能放寬
#     —— 而放寬之後，「有人不小心 ALTER TABLE 把衍生欄建進庫裡」這件事就再也判不出來。
#     ∴ 公式欄另立一表，兩條斷言各守各的，兩邊都還是機械判準。
#
#   ★本表同樣**由檔案機械推導**（F-158 的同一條理由，判準是規則不是清單）：
#       標準格式列為缺的欄 ∩ 性質＝公式 ∩ **schema 沒有** ∩ 非 seq ∩ 不在 base 裡
#     由 `test_q6_derive_cols.test_1_derived_map_equals_file_derived` 每次重算比對。
#   ★`seq` 的性質也是「公式」（列序自動），但它是**渲染層產生的列序、不落資料欄**
#     （中樞 1-3 裁，`NEVER_A_DATA_COL`）→ 推導規則把它排除，本表不得出現。
#   ★`cutting/裁斷機` 的 `normal_time` 性質也是公式（`3600/標準刀數/層數*片數/1.1/連刀`），
#     但它**在 schema 裡**（M036 之前就有）且已由 F-170／F-147 裁定為
#     裁斷機的**手填源頭欄** → 落在 `ZONE_EXTRA_COLS`，不在本表。
#     推導規則的「∩ schema 沒有」這一刀就是在守這件事，不靠人記得。
#
#   ★M036 為什麼不建這三欄（`migrate.py` 的 M036 `desc` 原文）：
#     **衍生欄不落庫**（D-25：落庫就會有人去改它，改了就跟源頭對不上）。
#     ∴ 這三欄從頭到尾只存在於「畫面欄清單」與「取值鏈的輸出」兩處，DB 裡沒有它們。
ZONE_DERIVED_COLS = {
    # ★★C-050 之四（2026-08-15）：機器效率是**六個機器型分區都有**的欄（規格 2-3 #7），
    #   不是 ATOM 專屬。先前只給 ATOM，是因為只有 ATOM 有 `machine_cut_time`
    #   —— 那是【欄沒補】造成的，不是規格只給一區。兩件事一起補才成立。
    ('cutting',   'ATOM'):    ['machine_efficiency'],
    ('cutting',   'EMMA'):    ['machine_efficiency'],
    ('cutting',   'Laser'):   ['machine_efficiency'],
    ('cutting',   'YINGHUI'): ['machine_efficiency'],
    ('cutting',   '移印'):     ['machine_efficiency'],
    ('cutting',   '轉印'):     ['machine_efficiency'],
    # ★★C-310（BT-21 / BT-18）：★`bobbin_change_time` 移出本表 —— ★它已改成【手填欄】
    #   （M040 建了真欄位）。★留在本表 ＝ 「schema 永遠不會有這一欄」的斷言會反過來爆掉
    #     （本表的推導規則含「★∩ **schema 沒有**」那一刀）。
    # ★★`total_machine_time` / `machine_efficiency` ★仍留在本表 ——
    #   ★它們是【取數鏈】的輸出，編制表側與機器效率報表在用;
    #   ★但 ★**電腦針車的畫面上不再有這兩欄**（Excel 13 欄裡沒有它們）——
    #   ★而畫面欄清單現在由 `get_zone_cols()` 的 Excel 分支決定，★不吃本表。
    #   ⇒ ★「算得出來」與「畫得出來」★本輪起是兩件事,★這正是 BT-18 的要求。
    ('stitching', '電腦針車'):  ['total_machine_time', 'machine_efficiency'],
}


# ══════════════════════════════════════════════════════════════════════════════
# ★★C-507(Jim 2026-08-18,ORDERS_20260818_1000 S2 第 7 項)：★小數位照 Excel。
#
#   ★Jim 逐字:「★逐欄讀 Excel 的 `number_format` 套用;★不得自訂、
#     ★不得四捨五入後再存」⇒ ★兩件事要分開:
#       ★【顯示】幾位小數 → 由 Excel 的 number_format 決定
#       ★【存】的值      → ★永遠完整精度(★存的是 0.36666666…,不是 0.3667)
#   ★先前畫面一律 `Math.round(v*1e6)/1e6`(六位)——★那是自訂的,
#     ★而 Excel 上實得只有三種:4 位(時間/人數)、0 位(序號/寬放/EOLR/機器數量)、
#     ★1 位(電腦針車的手工时间/换夹板/机器时间)。
#   ★`post::<組>::<kind>` 要展開成畫面上的 `post_<組>_<kind>` —— ★與 `get_zone_cols()`
#     同一張對照,★不另抄一份(D-42:第二份表述必然先過期)。
# ══════════════════════════════════════════════════════════════════════════════
def zone_col_decimals(segment, zone):
    """該分區【每一欄在 Excel 上顯示幾位小數】。回 {畫面欄 key: 位數 or None}。"""
    z0 = (zone or '').strip()
    if not (ie_excel_ok() and (segment, z0) in _XLS.EXCEL_ZONE_COLS):
        return {}
    out = {}
    for _nm, key, _nat, _f in _XLS.EXCEL_ZONE_COLS[(segment, z0)]:
        dec = _XLS.excel_col_dec(segment, z0, key)
        k = key
        if key.startswith('post::'):
            grp, kind = key.split('::')[1], key.split('::')[2]
            col = _POST_GROUP_KEY.get(grp)
            if col is None:
                continue
            k = '%s_%s' % (col, kind)
        out[k] = dec
    return out


def excel_post_groups(segment, zone):
    """★這個分區在 Excel 上有哪幾組 post 欄(★回 schema 的 key,依 Excel 的欄序)。

    ★★C-512(Jim 2026-08-18,雙向判準):★回 `None` ＝「Excel 沒定義這一分區」
      （★呼叫端沿用舊行為);★回 `[]` ＝ ★**Excel 說這一區沒有 post 欄群**。
    ★★為什麼要分辨這兩件事:★先前 EMMA 掛 type `B`(五組)、YINGHUI 掛 `D`(兩組),
      ★而 Jim 的 Excel 上這兩區★只有 11 欄、★一組 post 都沒有
      ⇒ ★畫面各多出 5 組與 2 組(共 7 欄)。
      ★單向判準(只看「Excel 有而畫面沒有」)★量不到它 —— ★缺是 0,而它多了 7 欄。
    """
    z0 = (zone or '').strip()
    if not (ie_excel_ok() and (segment, z0) in _XLS.EXCEL_ZONE_COLS):
        return None
    out = []
    for _nm, key, _nat, _f in _XLS.EXCEL_ZONE_COLS[(segment, z0)]:
        if not key.startswith('post::'):
            continue
        col = _POST_GROUP_KEY.get(key.split('::')[1])
        if col and col not in out:
            out.append(col)
    return out


def get_zone_cols(segment, zone):
    """該段該分區實際有哪些欄 ＝ `_zone_cols_base()` ＋ `ZONE_EXTRA_COLS`（Q1 A 批）。

    ★拆成 base ＋ 附加而不是逐個 return 後面手動接：base 有六個 return 分支
      （type A／B,C,D／M／E／泛用八欄／兜底五欄），逐個改要改六處、漏一處就是
      「有些分區補了有些沒補」，而那正好**在畫面上看不出來**。附加在單一出口做，
      漏補在結構上不可能發生。
    ★`None`（未知分區 D-1 fail-loud、`_summary`）**原樣回 None**，不轉成 []：
      呼叫端靠 `None` 分辨「這裡沒有欄」與「這裡有零欄」。
    """
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-310：★Excel 定義過的分區 → ★**欄清單、欄序、欄名一律照 Excel**，
    #   ★不再走下面 base ＋ 附加那條路（BT-18:系統與 Excel 不一致 → 改系統）。
    #
    #   ★★為什麼是「取代」而不是「合併」（★這是本輪最關鍵的一個決定）：
    #     合併（base ∪ Excel）會**只加不減** ⇒ ★Excel 沒有的欄照樣留在畫面上，
    #     而工單逐字寫著「★不創作:Excel ★沒有的不得加、★有的不得刪」。
    #     ★實得那些會被留下的欄（C-302）:`production_target`（生産目標）、
    #       `pairs_per_bobbin`（雙每次，★BT-21 明訂不加）、`machine_efficiency`、
    #       `eolr`（機器型六區）、`cut_machine_operators`、`mat_cat`（機器型六區）…
    #     ⇒ ★合併等於「Excel 說了算」這句話只對一半。∴ ★取代。
    #
    #   ★`seq`（序號）★不進欄清單:它是**渲染層列序**（`NEVER_A_DATA_COL`，中樞 1-3 裁），
    #     同分區 seq 在真庫已重複 1957 組 ⇒ 存欄位等於把錯的鍵固化。
    #     ★但 Excel 上它是第 1 欄 ⇒ ★畫面必須畫出「序號」這一欄（前端列序），
    #       ★這一項的判準落在畫面層，不在本函式。
    #
    #   ★`post::<組>::<std|theory|actual>` 展開成 schema 真欄 `post_<組>_<...>`：
    #     Excel 把六組後製橫向展開成 18 欄，而系統 schema 本來就有那 18 欄。
    # ══════════════════════════════════════════════════════════════════════════
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-830(G-79 R-2,規格 M1_IE/10_SPEC 20-3 R-2 逐字):
    #   ★★【Excel 讀不到 → 不得安靜換成另一份欄位定義】。
    #   ★改之前的形狀(實測,同一顆庫同一支碼只把 Excel 拿掉):
    #     get_zone_cols('cutting','ATOM')  10 欄 → ★**15 欄**
    #     ★多出來的裡面有 `production_target` —— ★那正是 C-505 依 Jim 2026-08-18
    #     逐字令**整欄移除**的那一欄 ⇒ ★Excel 一不在它自己回來了,★而且不報錯。
    #   ★★為什麼回 `None` 而不是丟例外:★呼叫端(`screen_cols()`、payload L6548、
    #     `_extra_keys`)★早就在用 `None` 分辨【這裡沒有欄】—— ★D-1 未知分區走的是
    #     同一個出口 ⇒ ★沿用它,★不新造第二種 fail-loud 形狀。
    #   ★★範圍只到【Excel 讀不到】這一件:★Excel 在、而這個分區不在 Excel 上的,
    #     ★照舊走下面 base(★129 舊名 `主流`/`成型` 那一群靠它)—— ★不在本條的範圍內。
    # ══════════════════════════════════════════════════════════════════════════
    if not ie_excel_ok():
        return None
    z0 = (zone or '').strip()
    if ie_excel_ok() and (segment, z0) in _XLS.EXCEL_ZONE_COLS:
        out = []
        for _nm, key, _nat, _f in _XLS.EXCEL_ZONE_COLS[(segment, z0)]:
            if key == 'seq':
                continue                        # 渲染層列序，不是資料欄
            if key.startswith('post::'):
                grp, kind = key.split('::')[1], key.split('::')[2]
                col = _POST_GROUP_KEY.get(grp)
                if col is None:
                    continue                    # 對不上就跳過，★不猜欄名
                key = '%s_%s' % (col, kind)
            if key not in out:
                out.append(key)
            # ══════════════════════════════════════════════════════════════════
            # ★★C-505(Jim 2026-08-18,ORDERS_20260818_1000 S2 第 1 項)：
            #   ★★`production_target`(生產目標)★整欄移除 —— ★Excel 上沒有這一欄。
            #
            #   ★★這一段先前寫著「F-104 明文要求它存在 ⇒ 留著」,★Jim 2026-08-18 逐字推翻:
            #     「★移除生產目標欄」「★舊 F 條目(F-104 / F-105)★不得覆蓋 Jim 的 Excel」
            #     ⇒ ★依 **BT-18**「Excel 是本體,不一致一律改系統」。
            #   ★★判準的方向也一起改了:先前只驗【Excel 有、系統沒有】(缺),
            #     ★Jim 2026-08-18 補令改成★**雙向**——【★系統有、Excel 沒有】= ★多 → ★移除。
            #     ★先前那 19 個分區各多一欄,★在單向判準下★量不到(缺 = 0 照樣是綠的)。
            #   ★取值鏈 `production_target_for_model()` ★保留 —— ★編制表側仍要用;
            #     ★移除的是【IE 表畫面上的那一欄】,★不是那個概念。
            # ══════════════════════════════════════════════════════════════════

        return out

    base = _zone_cols_base(segment, zone)
    if base is None:
        return None
    z = (zone or '').strip()
    # ★順序：base → schema 補欄 → 公式欄。公式欄排最後而不是插在來源欄旁邊，
    #   是因為標準格式**沒給這三欄「欄序」**（它們正是「無欄序＝系統缺」那一群），
    #   ∴ 顯示位置屬暫定、待裁。
    out = list(base)
    for c in list(ZONE_EXTRA_COLS.get((segment, z), ())) +             list(ZONE_DERIVED_COLS.get((segment, z), ())):
        if c not in out:          # 已經有的不重複加
            out.append(c)
    return out


# ★★C-712（2026-08-20，N21）：**送到畫面的欄清單**——與 `get_zone_cols()` 分家的那條界線。
#
#   ★為什麼要有這一支（而不是各處自己濾一次 `post_`）：
#     `get_zone_cols()` 是**資料層**清單 —— 裁斷機那 18 個 `post_*_std/_theory/_actual`
#     是 `model_ie_process` 上的真欄，`_stage_cells()`、`_extra_keys` 都靠它取值。
#     ★而**畫面**的欄清單不含 post 欄群：規格 `M1_IE/10_SPEC.md` §2-2 第一句逐字是
#     「結構 B ＝ **14 基本欄 ＋ post 欄群**」—— 兩件事，post 走 `post_fields` 那條路。
#   ★C-711 已經在 payload 那一格濾過一次。**若測試再自己濾一次，就是第二份清單**——
#     而「不再有第二份清單」正是本檔 `_extra_keys` 那段註解記過的教訓（手抄清單一定過期）。
#     ∴ 把界線收斂成這一支具名函式，payload 與測試**用同一個字串**。
#   ★★它不是新規則，是把 C-711 那一行搬到有名字的地方；行為逐位元相同。
#   ★`None` 原樣回：未知分區 fail-loud（規格 1-2-d），不得偷偷變成「這一區沒有欄」。
def screen_cols(segment, zone):
    """畫面欄清單 ＝ `get_zone_cols()` 去掉 post 欄群（`post_` / `post::`）。"""
    # ★★C-830(G-79 R-2):★這一支**沒有另加一道守衛** —— ★它靠上游 `get_zone_cols()`
    #   的那一道(Excel 讀不到 → `None`)⇒ ★下面 `cols is None` 這兩行就會原樣回 `None`。
    #   ★實測:Excel 拿掉 ⇒ screen_cols('cutting','裁斷機') ★11 欄 → **None**
    #   (★改之前是 11 欄 → **14 欄**,★而那 14 欄長得完全正常)。
    #   ★★據實記:★這是【一道守衛管兩支】,★不是【兩道】——
    #     ★把上游那一道拿掉,★這一支當場回到 14 欄(★紅向 R03 咬的就是這一件)。
    cols = get_zone_cols(segment, zone)
    if cols is None:
        return None
    return [k for k in cols
            if not (str(k).startswith('post_') or str(k).startswith('post::'))]


def _zone_cols_base(segment, zone):
    """該段該分區實際有哪些欄（地基版 getZoneCols ＋ _cutHead 兩條路徑，欄名一字不改）。

    ★★D-1（中樞 2026-08-05 差異表裁定）：**未知分區一律 fail-loud**。

    修之前的形狀（實證，唯讀呼叫產品碼）：
        get_zone_cols('cutting','同材共裁') → ['mat_cat','part_name','interlock_cut',…] 十欄
        get_zone_cols('stf','贴大底')       → 泛用八欄
        get_zone_cols('stitching','折邊')   → 泛用八欄
    這三個分區**在系統裡根本不存在**，卻都回得出一整組欄
    —— 於是「系統缺這個分區」在任何盤點裡都會長得像「系統有這個分區」。
    ★這正是差異表 D-1 要治的：**缺口看起來像已存在**，比缺口本身更危險。

    改法：不在已宣告清單裡的分區 → **回 None ＋ stderr 指名告警**（不是靜默回預設欄組）。
    `None` 是本函式既有的「這裡沒有欄」訊號（`_summary` 一直是這樣），呼叫端已會處理。
    """
    if not known_zone(segment, zone):
        try:    # ASCII-only：129 是繁中 cp950，stderr 寫中文會 UnicodeEncodeError 吞掉輸出（R7）
            # ★★本輪修（2026-08-05）：上面這句註解**先前是假的**——`%r` 對中文字串的
            #   `repr()` 在 Python 3 會**原樣保留中文**，根本不是 ASCII。實得：子進程把
            #   `zone='同材共裁'` 以 cp950 編出去，父進程照 R7 用 utf-8 讀 → 糊成
            #   `zone='�P���@��'`，**分區名整個消失**。
            #   ∴ 告警還在，但它**指名的那個名字讀不出來** —— 正是 R7 說的
            #   「後果不是字醜，是擷取不到輸出」。在 129（cp950 正式現場）同樣成立，
            #   ∴ 這是真缺陷不是測試環境問題。
            # 改用 `ascii()`：非 ASCII 轉成 \uXXXX 逸出，**任何語系下逐位元不變**，
            #   且仍然唯一指名（逸出碼可逆回原名），fail-loud 的「指名」性質不減反增。
            sys.stderr.write(
                '[get_zone_cols] UNKNOWN ZONE segment=%s zone=%s -> return None '
                '(not in CUTTING_ZONE_TYPE/CUTTING_ZONES_SPEC/ZONES_FALLBACK)\n'
                % (ascii(segment), ascii(zone)))
            sys.stderr.flush()
        except Exception:
            pass
        return None
    if zone == '_summary':
        return None
    if zone == WATER_SPIDER:
        # ★★C-051（2026-08-15，G-28）：補上 `theory_operators`（灰底衍生，見 ie_row_derive）。
        #   規格 2-6 逐字:「理論人數（欄序 999）手工／實際人數（欄序 1000）手工，
        #   ★**與理論人數填同一數**」；規格 3-1「分區理論人數…★水蜘蛛**含入**」。
        #   ⇒ 這一格若不出現，水蜘蛛的理論人數**永遠是 0**，
        #     四頁籤合計少 2/2/2/3 ＝ **9 人**（07_GAP G-28 逐字），而畫面上看不出來。
        #   ★不新增 schema 欄：規格自己說兩者「填同一數」⇒ 由實際人數鏡射即可
        #     （D-25：兩個源頭會漂移，一個源頭不會）。
        #   ★仍**不含** eolr／備註／設備種類 —— 標準格式（F-147）給水蜘蛛就是沒有那三欄，
        #     硬加會讓 Q1 紅向①「該分區欄數 ＝ 標準格式欄數」轉紅。
        # ★2026-10-12 品包修正單 條 1:舊名『水蜘蛛』分區與【其它直工】逐欄相同 ⇒ 只有 流程 + 實際人數(不再帶理論人數欄)
        return ['process_name', 'actual_operators']
    if segment == 'cutting':
        # ★裁斷段一律走 _cutHead(type) 這條路徑（F-034）——地基版 renderCuttingZoneCard
        #   對每個裁斷分區都取 CUTTING_ZONE_TYPE[zone] 再交給 _cutHead，
        #   getZoneCols 的精簡三欄在裁斷段結構上不生效。故此處按 type 分支，
        #   不按 MACHINE_ZONES 集合（集合分不出 M 與 E，會同時弄丟 M 的理論人數
        #   並給 E 多塞三欄；C-007c 地基對照實得）。
        # ★★F-073（Jim 2026-08-04 裁定，依 F-062）：**IE 表全部段、全部分區移除「生産目標」欄**。
        #   生産目標 ＝ 排程表**每月**給的值 ＝ **月度資料**；IE 表是地基永不變。
        #   把月度資料放進 IE 表 ＝ **地基污染**。∴ 它只出現在**編制表側**
        #   （排程表確認視窗與編制表主表），IE 表一欄都不留。
        #   ★**不是改來源，是這一欄根本不該在**：F-051 的「IE 表側改讀
        #     ds04_orders.per_hour_output、未匯入顯示 —」**作廢**；
        #     F-072「裁斷四分區一律補回生産目標欄」**整條失效**；
        #     F-049「裁斷段沒有這一欄」的**方向反而是對的**，現在**擴大到全部段**。
        #   ★取值鏈 `production_target_for_model()` **保留**（編制表側仍要用），
        #     只是 IE 表不再顯示、不再吃它。
        #   欄數：A10→**A9** / C8→**C7** / D8→**D7** / M5→**M4** / E5→**E4**；
        #        針車,成型,STF 8→**7**。（＝回到 F-072 之前的值）
        # ★★F-104（Jim 2026-08-05）：**生産目標欄恢復到全部段、全部分區**。
        #   F-049（裁斷段沒有這一欄）與 F-073（全面移除）**均作廢**
        #   → F-073 之前的 **F-072「裁斷四分區一律補回生産目標欄」隨之復活**。
        #   公式改為 **3600 ÷ 標準時間**（工序層、永不變、灰底衍生），
        #   **不是** F-051 那版的「讀排程表 per_hour_output」——
        #   排程表的小時排量是**訂單層、每月變**，兩者不同層、並存、不互相取代。
        #   欄數回到：A9→**A10** / C7→**C8** / D7→**D8** / M4→**M5** / E4→**E5**；
        #            針車,成型,STF 7→**8**。
        ty = CUTTING_ZONE_TYPE.get(zone, 'A')
        # ★★D-3 的 `type G`（同材共裁 14 欄）**整段已移除**（F-131，Jim 2026-08-06）。
        #   移除而不是留著不呼叫：留一段永遠走不到的欄組定義，下一棒會再把它接回去
        #   —— 這正是本次要根治的形狀（規格明明作廢，程式裡卻還看得到它「存在」）。
        #   同材共裁是**外移單位**，歸編制表勾選表；IE 表 cutting 段沒有這個分區。
        if ty == 'A':
            # _cutHead type A（Task H-1：連刀在層數左邊）
            return ['mat_cat', 'part_name', 'interlock_cut', 'layers_per_cut',
                    'qty_per_pair', 'cut_per_hour', 'standard_time',
                    'theory_operators', 'actual_operators']      # ★2026-10-12(中樞 20261012_1045 條 2;依據 C-505:生產目標欄整欄移除,Jim 2026-08-18):移除 production_target
        if ty in ('B', 'C', 'D'):
            # _cutHead 的 CV/CE/CZ 欄組（無連刀、無刀數/H）
            return ['mat_cat', 'part_name', 'layers_per_cut', 'qty_per_pair',
                    'standard_time',
                    'theory_operators', 'actual_operators']
        if ty == 'M':
            # _cutHead type M 裁斷手工：流程名稱｜標時(手工)｜生産目標｜理論人數(公式)｜要求人數
            return ['process_name', 'standard_time',
                    'theory_operators', 'actual_operators']
        # _cutHead 的 else 分支＝type E（移印/轉印）：材料類別｜部件名稱｜標時｜生産目標｜理論人數
        return ['mat_cat', 'part_name', 'standard_time',
                'theory_operators']
    # Task L：STF 段欄位組與 assembly 完全一致（不另立 STF 版本）——地基版原註
    if segment in ('stitching', 'assembly', 'stf'):
        # ★F-169（Jim 2026-08-10）：設備種類的欄名 ＝ `machine_type`（標準格式「欄位名(系統)」）。
        #   舊名 `equipment_type` 的欄與資料都還在（M036 只加不改），但**讀取一律走新名**。
        return ['process_name', 'machine_type', 'normal_time', 'allowance_pct',
                'standard_time',
                'theory_operators', 'actual_operators']
    return ['process_name', 'standard_time',
            'theory_operators', 'actual_operators']


def _ie_attach_next(rows):
    """★把【同一分區的次一道】掛到每一列的 `_next_row`（★C-660）。

    ★為什麼要有這一支:★裁定 6「電腦針車 IF 照規格書作業」——
      ★規格書那條 IF 的 FALSE 分支★指向【下一列】(`(C33+D33+E33)-F33`)，
      ★∴ 一列算不算得出正常時間，★取決於它下面那一列。
    ★單一表述（D-42）:★排序與「誰是下一列」只在這裡做一次;
      ★`row_normal_time()` 只讀 `row['_next_row']`，★不自己排序、★不查庫。
    ★分組鍵 ＝ (segment, zone) —— ★跨分區不得互相當「下一列」
      （分區之間隔著「分區合計」列，★規格書上也是不同的區塊）。
    ★沒帶 `_next_row` 的呼叫端 ⇒ `row.get('_next_row')` 回 None
      ⇒ ★FALSE 分支回 None ＝ ★C-660 之前的行為（★安全退化，★不會安靜地生出一個數字）。
    ★回傳 `rows` 本身（就地掛鍵），方便呼叫端串接。
    """
    buckets = {}
    for r in rows:
        buckets.setdefault((r.get('segment'), r.get('zone')), []).append(r)
    for _k, rs in buckets.items():
        rs = sorted(rs, key=lambda x: (x.get('seq') is None, x.get('seq')))
        for i, r in enumerate(rs):
            r['_next_row'] = rs[i + 1] if i + 1 < len(rs) else None
    return rows


def row_normal_time(row, segment, zone):
    """一列的**正常時間**——只在它是衍生欄時回值，否則回 `None`（＝沿用手填的存值）。

    ★★C-050（2026-08-15，G-31）：`stitching/電腦針車` 的正常時間**是衍生欄**。

        正常時間（人力）＝ 換線芯時間 ＋ 手工時間 ＋ 換夾板
                          （★**機器時間不進** —— 那是機器佔用，不是人力佔用）

      出處：`01_SPEC_IE_主體.md` 2-4「結構 D · 電腦針車（19 欄）」第 11 欄逐字。
      期望值：`02_GOLDEN_DATASET.md` 1-2 —— 雙每次20／手工25／換夾板8／機器38／寬放10
              ⇒ 換線芯 32÷20 ＝ 1.6；正常 1.6+25+8 ＝ **34.6**；標時 34.6×1.1 ＝ **38.06**；
                理論 38.06÷30 ＝ **1.269**；★總共時間 1.6+8+38 ＝ 47.6（機器佔用，另一條）

    ★★**這一條先前從來沒有接上線**，而症狀不是「報錯」是「安靜地算成 0」：
      2026-08-14 七幕第二幕實得 `normal_time: None` → `standard_time: None`
      → `theory_operators: None` ⇒ 電腦針車整道對針車頁籤貢獻 0，
      針車合計 **61.1／2.0367**（黃金 99.16／5.306）。
      而畫面上那一格是**黃底可填的空格**，看起來只像「還沒填」——
      沒有任何地方顯示「這一格其實該由系統算」。
      ★連鎖到第五幕：送審必填檢查指名「針車段／電腦針車／第 1 道 的『正常時間』」
        ⇒ 那一格填不出正確值 ⇒ **整個第五幕前半癱瘓**（07_GAP 九節第 1 位的理由）。

    ★**三項缺任一即回 `None`**，不把缺項當 0 補 —— 與 `row_total_machine_time()`
      同一條紀律（見該函式 docstring：那四欄在六份真檔裡是**同時出現的一組**）。
      補 0 會算出一個偏小的正常時間，再乘寬放放大成偏小的標時，
      而畫面上完全看不出它是半套資料算出來的。

    ★先前的案例是同材共裁（D-3／F-126），已隨 **F-131 整項回退**
      （同材共裁是外移單位、不是 IE 分區）。
    ★**針車／成型／STF 的正常時間是手填源頭欄**（F-004）→ 回 `None`。
      回 `None` 而不是回存值，是刻意的：呼叫端才分得出「**這欄是衍生、值在這裡**」
      與「**這欄是手填、去看 DB**」。回存值會讓兩者長得一模一樣（D-25 要防的形狀）。
    ★裁斷機（type A）雖然也走刀數公式，但它的畫面**沒有正常時間欄**
      （F-024 type A 十欄不含 `normal_time`）→ 不在此列，回 `None`。
    ★★F-024 **以 F-147 為準**（F-170，Jim 2026-08-10）：標準格式把「正常時間」列為
      裁斷機的缺欄，∴ `ZONE_EXTRA_COLS` 已把它補進裁斷機的欄清單。F-024 不刪，
      但畫面上裁斷機**現在有**這一欄；本函式仍回 `None` ＝ 它是**手填源頭欄**，
      不是衍生欄（與針車／成型／STF 同待遇，F-004）。
    ★**函式保留、不刪**：呼叫端（`ie_row_derive` 的 `normal_time_calc`、
      前端 `rowHtml` 的 der 判斷）契約不變 —— 哪天真有衍生分區，改這裡一處即可。
      刪掉它會讓那條「後端說了算、版面不硬編」的判準鏈斷掉（本檔 :173 原則）。
    """
    z = (zone or '').strip()
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-310：★正常時間【哪些分區是公式】一律照 Excel（BT-17 / BT-18）。
    #   ★★逐格實得（★不是我設計的，是 Excel 儲存格裡的字）：
    #     裁斷機   I11 `=(3600/F11/D11/G11)*E11`  ＝ (3600/標準刀數/層數/連刀)*片數/雙
    #     ATOM     G28 `=F28/C28*E28`             ＝ 機器切割時間/層數*片數/雙
    #     EMMA/Laser/YINGHUI                       ★同一條（G36/G44/G52 逐字相同）
    #     電腦針車 G32 `=IF((C32+E32+F32)>D32,(C32+E32+F32)-D32,(C33+D33+E33)-F33)`
    #     其餘分區                                  ★手填（Excel 第一資料列是數字，不是公式）
    #
    #   ★★★這一段推翻了本函式原本的兩個假設，★兩個都據實記，不掩：
    #     ① 原碼註解逐字寫著「★**針車／成型／STF 的正常時間是手填源頭欄**（F-004）」
    #        與「裁斷機…→ 不在此列，回 `None`」⇒ ★裁斷機的正常時間原本【不是】衍生欄。
    #        ★而 Excel 上它是公式 ⇒ 依 BT-18 ★改系統。
    #     ② 原碼的電腦針車公式 ＝ `換線芯 + 手工 + 換夾板`（★機器時間不進）。
    #        ★★Excel 的公式★不是相加，是【機器側 − 人工側】的取差:
    #           IF(換線芯+換夾板+機器 > 手工, (換線芯+換夾板+機器) − 手工, …)
    #        ★∴ `DC\02_確認結果.md` **BT-22** 那一條寫的「正常時間 ＝ 換線芯+換夾板+機器時間」
    #          ★**是中樞在併檔時的誤述**（來源 `2026-08-17決定總表` A6 的摘要句）——
    #          ★Jim 的原話是「電腦針車那些,★**全部照我的公式做**」，
    #          ★而「我的公式」就是 Excel 儲存格裡那一條 IF。
    #        ⇒ ★已在 `02_確認結果` append **BT-22 的更正**（append-only:不改原條目，另 append）。
    #
    #   ★★Excel 那條 IF 的 FALSE 分支【指向下一列】(`C33+D33+E33)-F33`)：
    #     ★這是 Excel 的**列位移錯誤**（最後一個資料列會指到「分區合計」列 ⇒ 0−0 ＝ 0），
    #     ★不是可實作的規格 —— 一列的正常時間★不該取決於它下面那一列。
    #     ★處置（★不創作、不靜默）：
    #       · TRUE 分支★逐字實作（機器側 > 人工側 ⇒ 取差）
    #       · FALSE 分支 ⇒ ★回 **None**（＝「這一列算不出來」），★不編一個數字出來
    #       · ★已寫進 `_PROCESS\09_JIM_QUESTIONS`，標 BLOCKED，★做下一項（不停）
    #     ★為什麼 FALSE 回 None 而不是回 0:回 0 會讓標時 0、理論人數 0，
    #       ★而那一列在畫面上看起來「填完了、就是 0 個人」—— F-105 要防的正是這個形狀。
    # ══════════════════════════════════════════════════════════════════════════
    if segment == 'cutting' and z == '裁斷機':
        lay, qty = _row_num(row, 'layers_per_cut'), _row_num(row, 'qty_per_pair')
        cph, il = _row_num(row, 'cut_per_hour'), _row_num(row, 'interlock_cut')
        if not (lay and qty and cph):
            return None
        return 3600.0 / cph / lay / (il or 1.0) * qty
    if segment == 'cutting' and z in ('ATOM', 'EMMA', 'Laser', 'YINGHUI'):
        mct, lay = _row_num(row, 'machine_cut_time'), _row_num(row, 'layers_per_cut')
        qty = _row_num(row, 'qty_per_pair')
        if not (mct is not None and lay and qty):
            return None
        return mct / lay * qty
    if (segment, z) != ('stitching', '電腦針車'):
        return None
    # ★電腦針車:★換線芯時間是【手填】(BT-21)⇒ 讀 DB 存值，★不再由 `32/雙每次` 算。
    bob = _row_num(row, 'bobbin_change_time')
    clamp = _row_num(row, 'clamp_change_time')
    mach = _row_num(row, 'machine_time')
    manual = _row_num(row, 'manual_time')
    if any(p is None for p in (bob, clamp, mach, manual)):
        return None            # 四項缺一即 None（不把缺項當 0 補）
    machine_side = bob + clamp + mach
    if machine_side > manual:
        return machine_side - manual
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-660（Jim 2026-08-18 ★裁定 6:「電腦針車 IF ★照規格書作業」）
    #   ★FALSE 分支★不再回 None，★改成【逐字照規格書】。
    #   ★規格書逐格實得（`DC\M1_IE\IE規格書_Jim版.xlsx` ★分頁「針車」G32 儲存格原字串）:
    #       =IF((C32+E32+F32)>D32,(C32+E32+F32)-D32,★(C33+D33+E33)-F33)
    #       C＝換線芯時間  D＝手工时间  E＝换夹板  F＝机器时间
    #   ⇒ ★FALSE ＝ 【★下一列】的(換線芯＋手工＋換夾板) − 【★下一列】的機器時間。
    #   ★「下一列」＝ ★同一分區、★依 seq 排序的次一道 ——
    #     由載入端呼叫 `_ie_attach_next()` 掛在 `row['_next_row']`（★單一表述:
    #     ★算術留在本函式一處，★排序只在載入端做一次，★不讓每個呼叫端各排各的）。
    #   ★★空白格 ＝ 0（★這是 Excel 自己的語意，★不是我補的防呆）:
    #     ★沒有下一列（＝分區的★最後一個資料列;★規格書那一格指到空白的「分區合計」列）
    #     ⇒ 0＋0＋0−0 ＝ ★**0**;★下一列某幾格沒填 ⇒ ★那幾格當 0。
    #   ★★這一段【推翻了本函式先前的處置】，★據實記、★不掩:
    #     先前(C-310)寫的是「FALSE 分支 ⇒ 回 None，★不編一個數字出來」，
    #     ★理由是「回 0 會讓那一列標時 0、理論人數 0，畫面上看起來『填完了、就是 0 個人』
    #     ＝ F-105 要防的形狀」—— ★那是【中樞的判斷】，★已寫成 J-18 送交裁定。
    #     ★★Jim 2026-08-18 裁定 6 逐字「電腦針車 IF ★照規格書作業」⇒ ★以規格書為準，
    #     ★∴ 中樞那個 None 的處置★撤回。★★★本函式★不得再自己補防呆:
    #     ★「最後一列算出 0」是規格書算出來的結果，★不是缺陷，★不得靜默改成 None。
    #   ★★TRUE 分支上方那道「本列四項缺一即 None」的既有守衛★一個位元未動 ——
    #     ★裁定 6 管的是【那條 IF】，★不是【本列缺值時怎麼辦】(C7:一份工單只跨一段)。
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-1289(2026-10-05)：★上面那一整段【FALSE 分支取【下一列】】★已被規格取代，
    #   ★★原文一個字不刪(它是 C-660 那一刻的依據)。★取代它的是:
    #   `DC\1_規格\M1_IE\10_SPEC.md` **2-4-1**(★C-1288 · 中樞 · 2026-10-04)逐字:
    #       ★★「否則」那一半:Excel 原文指到★**下一列(第 33 列)**,★而同一份檔其他公式
    #          都指同一列 ⇒ ★★中樞判定是複製位移,★照【同一列】寫(修正單第 5 條逐字)。
    #   ⇒ ★FALSE ＝ 【★同一列】的(換線芯 + 手工 + 換夾板) − 【★同一列】的機器時間。
    # ★★為什麼照規格不照 C-660:位階【Jim 的規定 → 規格書 → 指令 → 系統】——
    #   ★規格書 2-4-1 已變(C-1288),★系統跟著變;★不是本函式自己判的。
    # ★`_ie_attach_next()` 與 `_next_row` ★不刪:★呼叫端契約不變,
    #   ★而「下一列」那一式★留在上面的註解裡追溯得到(★D-42 單一表述:算術只在這一處)。
    # ★★四項缺一即 None 那道守衛★在本行之前,★一個位元未動 ⇒ 到這裡四項都有值,
    #   ★∴ ★不需要「空白格 ＝ 0」那一支(★那是「下一列可能不存在」才要的)。
    return (bob + manual + clamp) - mach


def row_std(row, segment, zone):
    """一列的標準時間。

    ★★C-310（2026-08-17）：★依 Excel，★**標準時間只有一條公式，全分區共用**：

            標準時間(秒/雙) ＝ 正常時間(秒/雙) × (1 + 寬放率% / 100)

    ★★逐格實得（★Excel 儲存格原字串，★不是我歸納的）：
        裁斷機   J11 `=I11*((1+(H11/100)))`      ← ★裁斷機★也套寬放
        ATOM     I28 `=G28*((1+(H28/100)))`      ← ★ATOM 標時★不再是手填
        裁斷手工 E20 `=C20*((1+(D20/100)))`
        移印/轉印 E60/E68 ★同一條
        針車主流/支流/折边/成型主流/支流/成型UV/打粗/水洗/照射/貼底 ★全部同一條
        ★22 個有標準時間欄的分區，★22 條公式逐字相同。

    ★★這一段推翻了 **F-022「標準時間有三套算法，依分區分派，絕不共用一條」**：
      ★F-022 的三套是 ①裁斷機刀數公式 ②ATOM 手填 ③針車類乘寬放。
      ★Excel 實得:①的刀數公式★下移成【正常時間】，②★不再手填，
        ★而 ③ 那一條★升成全分區唯一的標準時間公式。
      ⇒ ★依 BT-18（系統與 Excel 不一致 → ★一律改系統）★以 Excel 為準。
      ★F-022 ★不刪（append-only 的精神:舊裁定留著）—— ★但它已被 BT-17/BT-18 取代，
        ★取代關係已寫進 `_PROCESS\08_CHANGE_LOG` C-310。
      ★★這一改會動到既有數字（★據實記，不掩）：
        裁斷機 標時 ★由 `6.0` 變 `6.6`（寬放 10% 進來了）；
        ATOM   標時 ★由手填值 變 `機器切割時間/層數*片數 × 1.12`。
        ⇒ `M1_IE\13_GOLDEN_DATASET` 的第二幕期望值★整批過期，
          ★已列 `_PROCESS\任務清單`（★不在本輪工單範圍，★不順手改 —— 改它要另一份工單）。

    ★缺正常時間 → ★回 `None`，★不退回 DB 的 `standard_time` 存值。
      ★為什麼:退回存值 ＝ 那一格若曾被人手填過，★存值會永久蓋掉算出來的值，
      ★而畫面上兩者長得一模一樣（D-25 要防的形狀）。
    """
    def f(k):
        v = row.get(k)
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None
    z0 = (zone or '').strip()
    # ★★Excel 定義過的分區 → 走 Excel 那條唯一公式。
    if ie_excel_ok() and (segment, z0) in _XLS.EXCEL_ZONE_COLS:
        keys = set(_XLS.excel_cols(segment, z0))
        if 'standard_time' not in keys:
            return None                 # ★其它直工:Excel 上★沒有標準時間欄（BT-25）
        nt = row_normal_time(row, segment, z0)
        if nt is None:
            nt = f('normal_time')       # 手填分區:讀存值
        if nt is None:
            return None
        ap = f('allowance_pct')
        return nt * (1.0 + (DEFAULT_ALLOWANCE_PCT if ap is None else ap) / 100.0)
    if segment == 'cutting':
        if zone == '裁斷機':
            lay, qty, cph = f('layers_per_cut'), f('qty_per_pair'), f('cut_per_hour')
            il = f('interlock_cut') or 1
            if lay and qty and cph and lay > 0 and qty > 0 and cph > 0:
                return 3600.0 / cph / lay * qty * 1.0 / il
            return None
        # ★★D-3 曾在此加「同材共裁（type G）＝ F-022 第四套算法：兩步鏈」，
        #   已隨 **F-131 整項回退**（同材共裁是外移單位、不是 IE 分區）。
        #   ∴ 裁斷段回到 F-022 的**三套**算法：裁斷機（刀數公式，上面那支）／
        #   ATOM 等其餘裁斷區（標時手填源頭欄，下面這行）／裁斷手工（同為手填）。
        return f('standard_time')
    if segment in ('stitching', 'assembly', 'stf'):
        # ★★C-050（2026-08-15，G-31）：正常時間**先問衍生鏈**，沒有才用 DB 存值。
        #   `row_normal_time()` 只在「這一欄是衍生欄」時回值（目前唯一：電腦針車，
        #   ＝ 換線芯＋手工＋換夾板）；其餘分區一律回 None ⇒ 走原本那條 `f('normal_time')`。
        #   ★∴ **既有分區的公式一個位元都沒動**（主流/支流/折边/成型/成型UV/STF 四區）——
        #     這不是「改公式」，是把規格 2-4 早就定義、卻從來沒接上線的那一條接上。
        #   ★順序不可換：先讀存值再 `or` 衍生值 ⇒ 那一格若曾經被人手填過，
        #     存值會**永久蓋掉**算出來的值，而畫面上兩者長得一模一樣（D-25 要防的形狀）。
        nt = row_normal_time(row, segment, zone)
        if nt is None:
            nt = f('normal_time')
        if nt is not None:
            ap = f('allowance_pct')
            return nt * (1.0 + (10.0 if ap is None else ap) / 100.0)
        return f('standard_time')
    return f('standard_time')


def zone_type_of(segment, zone):
    if segment == 'cutting':
        return CUTTING_ZONE_TYPE.get(zone, 'C')
    return None


# ★★C-053（2026-08-15，G-30）：STF 段的 EOLR 是**固定 190**，不隨 Model 的 60/120 走。
#   規格 1-3 逐字：「CSA 三頁籤（裁斷/針車/成型）＝ 120 或 60 ★每 Model 兩版；
#                    STF 頁籤 ＝ **190 固定**」「理論人數除數 ＝ 3600 ÷ 該段 EOLR
#                    —— CSA 120 → 30、CSA 60 → 60、**STF 190 → 18.947**」
#   ★規格 1-3 同段還寫著一句後果：「**系統若用單一 EOLR 算 STF，整段人力會錯 58%**」。
#   ★A6b（`03_功能需求FRS.md`）要把它做成 `app_settings` 可設定值（🔴 未做，全廠一個值）。
#     本輪照規格 1-3 先落地「190 固定」並具名；改成可設定時只動這一個常數的來源。
STF_EOLR = 190.0

# ★★C-908（2026-09-04，規格 `10_SPEC` 第 37 部 37-1 / 37-2；Jim 15:18 逐字
#   「eolr 出現了 190,錯誤,永遠只有 120 跟 60」）：
#   ★★EOLR 是【兩層】—— 上面 `STF_EOLR` 是★**製程層**（37-3 那五個製程，190）；
#     這一個是★**Model 層**（37-1：`model_eolr` ＝ 版本鍵）★只准 60 或 120。
#   ★具名而不是就地寫 `(60, 120)`：37-2 的驗收句要的是「這一份母體」，
#     散在各處等於同一個值兩份實作（`09_失敗紀錄` 第 37 條）。
MODEL_EOLR = (60, 120)


def coerce_model_eolr(v):
    """★【Model 層版本鍵】專用的收斂(規格 `10_SPEC` 37-8-2,C-958)。

    ★★與 `_coerce_eolr()` **不是同一支**,★而這正是 37-1 的重點:
      `_coerce_eolr()` 收的是【任何一層】的 EOLR —— ★★製程層那個 **190** 走的就是它
      (`mp_divisor()` 的 `3600 ÷ 190`)⇒ ★★在那一支收緊 = ★把 STF 段整個算爆。
      本支收的是【★版本鍵】:★這一列屬於哪一版 ⇒ ★★只准 `MODEL_EOLR`。
    ★★fail-loud:★不在名單 → ★拒收,★並★把實得那個值印出來 ——
      ★★不得靜默改成 60 或 120(★那等於把使用者的數字寫到別的版本去,★而畫面看不出來)。
    ★實得(C-958 探針,★改之前):`PUT /api/model/4/ie_row` 送 `eolr=999`
      ⇒ ★HTTP 200 . `ok=true` . `model_ie_row_actual` ★真的多一列。
    """
    e = _coerce_eolr(v)                     # ★先過共用那一關(整數 . 正數),★訊息不重寫
    if e not in MODEL_EOLR:
        raise IeInputError(
            'EOLR 版本只有 %s（實得 %s）' % ('／'.join(str(x) for x in MODEL_EOLR), e),
            'err.row.badeolr', {'v': e, 'allow': list(MODEL_EOLR)})
    return e


def mp_divisor(eolr, segment=None):
    """3600 ÷ **該段** EOLR。CSA 120→30、CSA 60→60；★`stf` 段一律 190→18.947。

    ★★C-053：`segment` 是本輪新增的參數，**預設 None ＝ 維持原行為**
      —— 既有呼叫端一個位元都不用改就仍然正確（它們算的都是 CSA 段）。
      不給預設值會讓四個呼叫端全部 TypeError，那是把一個算術修正變成一次改版。

    ★★2026-08-14 七幕實得（G-30）：本函式簽名裡**沒有 segment**，
      ∴ STF 段整段用除數 30 在算 —— 打粗 標時 44 → 理論 **1.466667**（＝44÷30），
      應為 **2.322**（＝44÷18.947）。第二幕 STF 段理論 **3.667 vs 應 5.805**。
      ★它不會報錯、不會空白，就是**安靜地少算 37%** —— 而人力數字是拿去做決策的。
    """
    if (segment or '').strip() == 'stf':
        return 3600.0 / STF_EOLR
    return 3600.0 / _coerce_eolr(eolr)


class IeSpecUnavailable(RuntimeError):
    """★分區清單問不出來 —— ★丟它,★不得回一份【看起來很正常的清單】。

    ★★C-836(10_SPEC 第二十一部 21-3 **R-3**「fail-loud 一路到底」,★承 20-3 R-2):
      ★R-3 逐字:「Excel 讀不到時,★★不得回退到 ② 那一份碼裡的清單、★也不得回退到
      ③ 舊表」⇒ ★★而【回 `[]`】也是一種安靜的答案(★空白會被讀成「這一段沒有分區」)
      ⇒ ★∴ 問不出來的時候★丟例外,★由呼叫端翻成 `err.spec.unreadable` 那一句話。
    """


def ie_zones_for(segment):
    """該段有哪些分區 —— ★★一律以那一份 Excel 為準(BT-17 / BT-18 / BT-19)。

    ★★C-836(21-3 **R-3** fail-loud 一路到底):★本支★★不再有第二個來源。
      ★★改前實得(★同一顆複本、同一支碼,★量出來的,★不是看碼推):
        ① Excel 在  ⇒ 四段(9/5/4/5)與 `EXCEL_ZONE_ORDER` ★逐格相同
        ② ★把 Excel 拿掉(`ATLAS_IE_SPEC_XLSX` 指到不存在的檔)⇒ ★★它照樣回
           **一模一樣的四份清單** —— cutting 來自 `CUTTING_ZONES_SPEC`、
           其餘三段來自 `ZONES_FALLBACK` ⇒ ★★這正是 R-3 明文禁止的
           【安靜地換成另一份看起來很正常的清單】。
        ③ ★往舊表 `ie_process` 塞**一列**從沒有定義過的分區 ⇒
           `ie_zones_for('stitching')` ★★整份被換成 `['ZZ假分區戊']`
           ⇒ ★★【資料】變成了【定義】(21-3 R-2 / R-5 的那一面)。
      ★★∴ 改成:★Excel 掛不上 ⇒ 丟 `IeSpecUnavailable`;
        ★Excel 掛得上而★這一段它沒有定義過 ⇒ ★也丟(★不得回退到舊表,★也不回空清單)。
      ★★`CUTTING_ZONES_SPEC` / `ZONES_FALLBACK` ★本輪★沒有刪 —— ★`known_zone()`
        L2728/L2729 與 `list_all_zone_cols()` 還在用它們;★動它們是 R-2 那一件,
        ★★不是本輪的範圍(★逐字記在 10_SPEC 29-9)。
    """
    seg = (segment or '').strip()
    if not ie_excel_ok():
        raise IeSpecUnavailable(ie_excel_error())
    zs = list((getattr(_XLS, 'EXCEL_ZONE_ORDER', None) or {}).get(seg) or [])
    if not zs:
        raise IeSpecUnavailable('規格檔上沒有這一段的分區定義（實得段別 %r）' % (segment,))
    return zs

DEFAULT_ALLOWANCE_PCT = 10.0     # 寬放率預設 10（database.py 既有行為／21_CURRENT_STATUS.md:142）

# ★★C-310（BT-23）：逐列 EOLR 的默認值。★Excel 「分區合計」列的 C 欄逐字寫著「默認190」
#   （成型 `C27`／STF `C12`/`C19`/`C26`/`C32` 五處，逐格確認）。
#   ★具名而不是就地寫 190：紅向要抽掉的是【這個默認】，具名之後抽掉它是一個明確的動作。
ROW_EOLR_DEFAULT = 190.0


def _row_eolr_divisor(row, segment, zone):
    """★該列自己的 `3600 ÷ EOLR`；★這個分區沒有逐列 EOLR 欄 → 回 `None`。

    ★回 `None`（不是回段層除數）是刻意的：呼叫端才分得出
      「★這一列有自己的 EOLR」與「★這一分區走段層那一個」——
      回段層值會讓兩者長得一模一樣，而 BT-23 要落地的正是那個差別。
    ★EOLR 為 0 或非數字 → 用 `ROW_EOLR_DEFAULT`，★不得除以 0（F-105）。
    """
    z = (zone or '').strip()
    if not (ie_excel_ok() and (segment, z) in _XLS.EXCEL_ZONE_COLS):
        return None
    if 'row_eolr' not in _XLS.excel_cols(segment, z):
        return None
    e = _row_num(row, 'row_eolr') or ROW_EOLR_DEFAULT
    return 3600.0 / e


# ══════════════════════════════════════════════════════════════════════════════
# ★★C-909(2026-09-04)——規格 `DC\1_規格\M1_IE\10_SPEC.md` **第 37 部 37-4**
#   (★C-907 已先把規格改完;★本段是照它改碼,★順序 = Jim 2026-09-04 15:18【四】逐字)
#
#   ★Jim 原話(逐字,★不摘要):
#     「假設貼底 eolr=190,MP=95,等於 PPH=2,所以換回到 EOLR=120,表示需要 MP 需要 60,
#      所以整個 model 的 MP,是用 60 加回,而不是用 95 加回,但這 5 個製程設定為 190,
#      是因為 MP 跟機台固定,所以無法減人,故用 EOLR=190 讓生產去安排 MP 及機台」
#
#   ⇒ ★兩式★逐字照抄規格 37-4(★等價式只記在規格裡,★不在碼裡取代 Jim 的原式):
#         PPH       = 該製程 EOLR ÷ 該製程 MP
#         換算後 MP = Model EOLR ÷ PPH
#
#   ★★該製程【自己那個 MP】★一格都不動(Jim:MP 跟機台固定,無法減人)——
#     ★變的只有【加進 Model 總 MP 的那一個數】。∴ 逐格比對那 460 格★不受影響。
#   ★★除以 0(該製程 MP 為 0 或空)⇒ ★【量不到】,★★不得當成 0 加進去(37-4 逐字)。
#   ★★精度 = 完整精度,★不得先四捨五入再相加 ⇒ 這三支★一個 round 都沒有。
# ══════════════════════════════════════════════════════════════════════════════
def process_eolr_zones():
    """★37-3 那五個製程的【母體】—— ★機械枚舉,★★不手打名單。

    ★機械定義 ＝ Excel 欄清單裡有 `row_eolr`(＝規格層的 `process_eolr`)的分區。
    ★手打的名單一定會漏(★漏的正好是手打的人想不到的那一支);
    ★而這一份與 `_row_eolr_divisor` 用的是★**同一個判斷** ⇒
      「★哪幾列用 190 算」與「★哪幾列要換算」★★不可能對不上(D-42 單一表述律)。
    ★實得(2026-09-04 機械枚舉):**5** ＝ 成型UV／打粗／水洗／照射／貼底 ＝ 37-3 那五個。
    """
    if not ie_excel_ok():
        return set()
    return {(seg, z) for (seg, z) in _XLS.EXCEL_ZONE_COLS
            if 'row_eolr' in _XLS.excel_cols(seg, z)}


def row_process_eolr(row, segment, zone):
    """★該列的【製程層 EOLR】(規格層欄名 `process_eolr` ＝ 表欄 `row_eolr`)。

    ★這一分區沒有這一層 → 回 `None`,★與 `_row_eolr_divisor` 同一條紀律:
      呼叫端才分得出「★這一列有製程層 EOLR ⇒ 要換算」與
      「★這一列本來就走 Model 層那個 ⇒ ★不換算」(規格 37-4:★其餘製程不換算)。
    ★★取值走 `_row_eolr_divisor` 反推,★不另外讀一次那一欄 ——
      ★兩份實作必然漂移,而【算 MP 用的 EOLR】與【換算用的 EOLR】必須是同一個。
    """
    div = _row_eolr_divisor(row, segment, zone)
    return None if div is None else 3600.0 / div


def mp_pph(process_eolr, process_mp):
    """★規格 37-4 第一式:`PPH ＝ 該製程 EOLR ÷ 該製程 MP`。

    ★★該製程 MP 為 0 或空 ⇒ 除不了 ⇒ 回 `None` ＝【★量不到】,
      ★★★不得當成 0 加進去(37-4 逐字;★0 會讓「沒填」看起來像「真的 0 個人」)。
    """
    if process_eolr is None or process_mp is None:
        return None
    try:
        mp = float(process_mp)
    except (TypeError, ValueError):
        return None
    if mp == 0.0:
        return None
    return float(process_eolr) / mp


def mp_converted(model_eolr, pph):
    """★規格 37-4 第二式:`換算後 MP ＝ Model EOLR ÷ PPH`。

    ★`PPH` 是 `None`(上一式量不到)或 0 ⇒ ★仍是【量不到】,★不回 0。
    """
    if model_eolr is None or pph is None:
        return None
    try:
        p = float(pph)
    except (TypeError, ValueError):
        return None
    if p == 0.0:
        return None
    return float(model_eolr) / p


def ie_row_derive(row, eolr, segment=None, zone=None):
    """一筆工序的**衍生欄**（讀取時算，不落庫）。

    欄位鏈（`00_HANDOFF/27_WORKING_RULES.md:178` 原文，非自創）：
      正常時間(手工) × (1 + 寬放%/100) = **標時**
      **生産目標** = 3600 ÷ 標時
      **理論人數** = 標時 ÷ (3600 ÷ eolr)
    ★`實際人數` **不在這裡算**——它是人工判斷欄（手填），只是預設可由理論人數起步。
    ★沒填正常時間但有直接填標時（M029 舊路徑）→ 就用那個標時，不硬要人重填。
    """
    nt = row.get('normal_time')
    ap = row.get('allowance_pct')
    st = row.get('standard_time')
    if segment and zone:
        # ★F-022：標準時間有三套算法，**依分區**分派，絕不共用一條——
        #   裁斷機＝3600÷刀數÷層數×片數÷連刀／針車類＝正常時間×(1+寬放%)／ATOM＝手填。
        #   `row_std()` 是那三套的唯一實作；本函式原本只寫了針車那一條，
        #   於是裁斷機（沒有 normal_time，走刀數公式）一律算出 None
        #   ＝ 取數 API 的標時衍生鏈對整個裁斷段失效（C-007c Q5 實得）。
        st = row_std(row, segment, zone)
    elif nt is not None:
        # 舊呼叫端沒有分區資訊時維持原行為（針車那條），不改變既有語意。
        ap_eff = DEFAULT_ALLOWANCE_PCT if ap is None else float(ap)
        st = float(nt) * (1.0 + ap_eff / 100.0)
    # ★★F-104（Jim 2026-08-05）：**生産目標欄恢復**，公式 ＝ `3600 ÷ 標準時間`。
    #   F-049（裁斷段沒有這一欄）與 F-073（全面移除）**均作廢**
    #   —— 六份真檔逐字確認：Stitching／Assembly／STF 各分頁**皆有**「生产目标」欄。
    #   ★它是**工序層、永不變**的衍生欄（灰底鎖死）；
    #     排程表的「小時排量」是**訂單層、每月變**，兩者**不同層、並存、不互相取代**
    #     （後者仍由 `production_target_for_model()` 供編制表側使用，本函式不碰）。
    #
    # ★F-105：**沒有標時的列**（水蜘蛛等，真庫實得四段共 515 列＋其他分區 60 列）
    #   —— `st is None` 或 `st == 0` 時 `production_target` 一律 **None**，
    #   **不得除以 0、不得填 0 頂替**。填 0 會讓那一列在段合計裡看起來「有值但為零」，
    #   而它真正的語意是「這一列沒有標時這回事」。
    # ★D-3 曾為「同材共裁的正常時間是衍生」而加 `normal_time_calc` 這個衍生鍵，
    #   該分區已隨 **F-131 整項回退** → **目前所有分區的 `normal_time` 都是手填源頭欄**，
    #   `row_normal_time()` 一律回 None，呼叫端沿用 DB 存值（不覆蓋人填的，D-25 二分律）。
    #   ★**鍵本身保留**：它是「後端說了算、版面不硬編」那條判準鏈的一環
    #     （前端靠 `normal_time_calc` 非 null 才把該格翻成灰底衍生）。哪天真有衍生分區，
    #     只改 `row_normal_time()` 一處即可，不必兩邊各改一次。
    # ★2026-10-12(中樞 20261012_1045 條 2;依據 C-505:生產目標欄整欄移除,Jim 2026-08-18):回傳不再帶 `production_target`(原 F-104 的 3600÷標時)——留著這個鍵,下游(編製表、匯出、agent、新頁面)讀到就會以為它還在規格裡,
    #   生產目標欄會從 API 這個洞長回來。(排程表『小時排量』那條 `production_target_for_model()` 是編製表側、不同層,不在此列。)
    out = {'standard_time_calc': st, 'theory_operators': None,
           'normal_time_calc': row_normal_time(row, segment, zone)}
    if st is not None:
        # ★★C-053：除數一律走 `mp_divisor(eolr, segment)` —— **不再就地寫 3600÷EOLR**。
        #   就地那一份是 G-30 的根因：它拿不到 segment，∴ STF 段永遠用 CSA 的除數在算。
        #   收斂成一支之後，「哪一段用哪個 EOLR」只有一個地方說了算（D-42 單一表述律）。
        # ★★C-310（2026-08-17，BT-23）：★**逐列 EOLR** —— 該分區的 Excel 欄清單裡
        #   有 `EOLR` 這一欄時，★除數用【該列自己的 EOLR】，★不是該頁那一個。
        #   ★逐格實得:成型UV `C24`;STF 打粗/水洗/照射/貼底 `C9/C16/C23/C29`;
        #     理論人數公式 `=F10/(3600/C10)` ＝ ★標時 ÷ (3600 ÷ 該列 EOLR)。
        #   ★Jim 原話（BT-23）:「我有新增 EOLR,表示這幾個區 eolr 不同,照做」；默認 **190**。
        #   ★★為什麼不能沿用 `mp_divisor(eolr,'stf')` 的固定 190（C-053 那條）：
        #     C-053 說的是「STF 段一律 190」—— ★那是【段層】一個值;
        #     ★BT-23 說的是【列層】各自一個值。★兩者不同層:
        #     段層固定 190 ⇒ ★改某一列的 EOLR 畫面不會變（那一列的裁定就落不了地）。
        #     ⇒ ★有逐列 EOLR 的分區走逐列;★沒有的分區★仍走 `mp_divisor`（一個位元未動）。
        div = _row_eolr_divisor(row, segment, zone)
        out['theory_operators'] = st / (div if div is not None
                                        else mp_divisor(eolr, segment))
    # ★★C-051（2026-08-15，G-28）：水蜘蛛**沒有標時**（F-105），∴ 上面那條算不出理論人數。
    #   規格 2-6 逐字：實際人數「★**與理論人數填同一數**」；規格 3-1：段理論人數「★水蜘蛛**含入**」。
    #   ⇒ 由**實際人數鏡射**過來，而不是要人在兩格填同一個數字：
    #     兩個源頭必然漂移（D-25／D-42），一個源頭不會。填錯只會錯一次，不會出現
    #     「理論 2、實際 3」這種在畫面上看起來完全正常、但兩欄意義相同卻不等的狀態。
    #   ★沒有實際人數 → 仍是 `None`（不是 0）：沒填是「還沒填」，補 0 會讓
    #     沒填的水蜘蛛看起來像「這一段真的 0 個人」（zone_rollup 的 has_theory 同一條紀律）。
    #   ★**不新增 schema 欄**：`model_ie_process` 沒有 `theory_operators`，
    #     而規格說兩者填同一數 ⇒ 鏡射即可，不必為此開一欄（D-25：衍生欄不落庫）。
    if (zone or '').strip() == WATER_SPIDER:
        # ★★2026-10-12(規格書修正單_20261012_裁斷新增品包分區與MP加總定義 條 1,依據 Jim 09:45『MP 加總只有一個公式,全部是加總所有的實際人數』+
        #   『其他人員我不是只有設計一個實際人數嗎』):其它直工類分區(水蜘蛛列、品包)【只有實際人數】——結構上沒有理論人數 ⇒
        #   理論人數合計【不含】它們。★原本這裡把理論人數鏡射成實際人數(C-051,依 ⑪/F-105『理論=實際』,非基準)⇒ 已移除:
        #   留著會讓『Model 層 MP(編製表取數)』理論合計比『編輯頁 seg_theory』多出水蜘蛛那幾個人(實量 2.0 vs 0.0)。
        #   實際人數合計【含入】(MP = 全部實際人數加總)不受影響。
        out['theory_operators'] = None
    # ★★C-321（2026-08-17，BT-21）：★`bobbin_change_time` ★不再進衍生輸出。
    #   ★★這一行是「性質改變會連鎖」的★第三個環節,★而它★最難抓:
    #     ① schema(M040 建欄) ② 畫面欄清單(COL_META 改 src) ③ 寫入白名單(IE_ROW_NUM_SRC)
    #     ★★④ ←── ★**衍生輸出**:本函式回的 dict 會【蓋在存值上面】。
    #   ★不拿掉的後果(★S9-1 真畫面實得,★不是推論):
    #     `row_bobbin_change_time()` 現在一律回 **None**(它已改成手填)
    #     ⇒ 取數 API 回 `bobbin_change_time: None` ⇒ ★**蓋掉 DB 裡剛存進去的 4**
    #     ⇒ 畫面重繪後那一格是空的 ⇒ ★下一次存檔把【空的】寫回去 ⇒ ★值被清掉
    #     ⇒ 正常時間算不出來 ⇒ ★電腦針車的 正常/標準/理論 ★三欄全是「—」。
    #   ★★症狀完全不像根因:看起來是「公式壞了」,★實際是【衍生輸出蓋掉手填值】。
    #   ★判準(★寫進 09_失敗紀錄):★**一欄從公式改成手填,要追四個地方,不是三個** ——
    #     ★第四個是「★它還在不在衍生輸出裡」。★前三個做完畫面就「看起來對了」,
    #     ★第四個要等【存了再重載】才看得出來。
    out.update({'total_machine_time': row_total_machine_time(row, segment, zone),
                'machine_efficiency': row_machine_efficiency(row, segment, zone)})
    return out


# ══════════════════════════════════════════════════════════════════════════════
# 三個公式欄的取值鏈（M036 刻意不建這三欄，D-25 衍生欄不落庫）
#
#   ★★本段採 **B 線（derive-cols）的實作**（Jim 2026-08-10 兩線收斂裁定：
#     以 A 線為準，但 B 線有的東西手動挑進來）。逐項對過，B 線有三件 A 線沒有的：
#     ① `ZONE_DERIVED_COLS` —— 把三欄放進 `get_zone_cols()` 的輸出。
#        A 線只在取值鏈算、`get_zone_cols` 沒列它們 →**畫面上根本不會出現那三欄**
#        （實得：ATOM／電腦針車 各 15 欄，三欄都不在）。Q6 的 diff 那時是靠
#        工具端補算才歸零 —— 等於「帳對上了，畫面沒有」。這是真缺口。
#     ② **一欄一支函式、依分區分派** —— 與 `row_std()`／`row_normal_time()` 同形狀。
#        紅向「抽掉任一條公式 → 該欄回 None」要成立，前提是每條公式各有一個
#        可單獨抽掉的位置；混在一支裡，「抽掉一條」會變成「順手改壞別條」。
#     ③ 三項缺一即 None 的**證據**：`Change bobbin time`／`Clamp change-over`／
#        `Machine time`／`Prs/time` 在六份真檔裡都是 20 格，是同時出現的一組。
#        A 線只論證「補 0 不對」，B 線指得出為什麼。
#   ★A 線原本的 `machine_derive()` 由本段取代；`ie_row_derive` 改呼叫三支函式。
# ══════════════════════════════════════════════════════════════════════════════

# 換一次線芯的秒數。★不是「可調參數」，是標準格式公式 `32 / 雙每次` 的分子原文。
#   具名而不是就地寫 32：紅向②要抽掉的是**這條公式**，具名之後抽掉它是一個明確的動作。
BOBBIN_CHANGE_SECONDS = 32.0

# 一小時的秒數（機器效率 ＝ 3600 ÷ 時間 ⇒ 每小時做幾次）。
SECONDS_PER_HOUR = 3600.0


def _row_num(row, key):
    """取一格並轉 float（原名 `_num`，挑進 A 線時改名——本檔別處已有一個吃值的區域 `_num`）；空值／非數字一律 `None`（不是 0）。

    ★`None` 與 `0` 在這一段是**兩件事**：`None` ＝ 這一格沒填，`0` ＝ 填了零。
      混成 0 會讓「沒填」在下游長出一個看起來正常的數字（F-105 的同一個坑）。
    """
    v = row.get(key)
    try:
        return float(v) if v is not None and v != '' else None
    except (TypeError, ValueError):
        return None


def row_bobbin_change_time(row, segment, zone):
    """換線芯時間 —— ★★C-310（BT-21）：★**它已經不是公式，是手填欄** ⇒ 一律回 `None`。

    ★★Jim 2026-08-17 逐字（BT-21）:「★如我規格,★改手工填,★不是公式」。
      機械佐證:Excel `針車` R31「換線芯時間(秒/雙)」的第一資料列 `C32 = 4`
      ★是一個數字,★不是 `=` 開頭的公式。
    ★★舊行為（★已作廢,原文留在這裡供追溯）:`32 / 雙每次`（`BOBBIN_CHANGE_SECONDS / ppb`）
      —— 而「雙每次」`pairs_per_bobbin` 這一欄★Jim 明訂【不加】(BT-21) ⇒
      ★公式的分母在 Excel 上根本不存在,★那條公式★結構上就算不出來。

    ★回 `None` 的語意（★與本函式群其餘各支一致,★不是「算不出來」）：
      `None` ＝ ★**這一欄不是衍生欄,去讀 DB 存值** —— 呼叫端（`ie_row_derive` 的
      `bobbin_change_time` 鍵、前端 `rowHtml` 的灰底判斷）靠 `None` 分辨
      「衍生、值在這裡」與「手填、去看 DB」。
    ★★函式★不刪:① 呼叫端契約不變（`row_total_machine_time` 仍呼叫它）
      ② ★哪天 Jim 又把它改回公式,★只改這一支（BT-19 的路徑:先改 Excel → 再改系統）。
    ★`BOBBIN_CHANGE_SECONDS` 常數★保留不刪 —— 它是標準格式公式的分子原文,
      ★留著才追溯得到「這一欄曾經是怎麼算的」。
    """
    return None


def row_total_machine_time(row, segment, zone):
    """總共時間 ＝ `換線芯時間 + 換夾板 + 機器時間`（`stitching/電腦針車`）。

    ★**三項缺任一即回 `None`**，不把缺項當 0 補。
      判準不是偏好，是標準格式「真庫列數」那一欄的實得：
      `Change bobbin time`／`Clamp change-over`／`Machine time`／`Prs/time`
      在六份真檔裡**都是 20 格** —— 這四欄在真資料裡是**同時出現的一組**。
      ∴「缺一項」在真資料裡代表那一列還沒填完，不代表那一項是零；
      補 0 會算出一個偏小的總時間，再經 `3600 ÷ 總時間` 放大成一個偏大的效率，
      而畫面上完全看不出它是半套資料算出來的。
    ★`換線芯時間` 取的是**本檔算出來的值**，不是 DB 存值（DB 裡根本沒有這一欄）——
      ∴ 抽掉 `row_bobbin_change_time` 那條公式，這一欄會跟著回 `None`（紅向②的連鎖）。
    """
    if (segment, (zone or '').strip()) != ('stitching', '電腦針車'):
        return None
    # ★★C-310（BT-21）：★換線芯時間改成手填 ⇒ ★這裡改讀 **DB 存值**，
    #   ★不再呼叫 `row_bobbin_change_time()`（它現在一律回 None）。
    #   ★★不改的話後果是【安靜地全部變 None】:總共時間 None → 機器效率 None
    #     ⇒ 兩欄在編制表側整段消失,★而畫面上看不出為什麼（D-25 要防的形狀）。
    #   ★這一行就是「性質改變會連鎖」的具體證據 —— ★改一欄的性質要追它的下游。
    parts = (_row_num(row, 'bobbin_change_time'),
             _row_num(row, 'clamp_change_time'),
             _row_num(row, 'machine_time'))
    if any(p is None for p in parts):
        return None
    return sum(parts)


def row_machine_efficiency(row, segment, zone):
    """機器效率 —— **兩條公式，依分區分派**（標準格式原文）：

      `cutting/ATOM`        ＝ `3600 / 機器切割時間`（`machine_cut_time`）
      `stitching/電腦針車`   ＝ `3600 / 總共時間`（`row_total_machine_time()`）

    ★兩條**絕不共用一個分母**（F-022 對標準時間的同一條紀律）：
      ATOM 沒有「總共時間」這一組欄、電腦針車沒有「機器切割時間」——
      寫成一條再 `or` 起來，會在其中一邊拿另一邊的欄去算，而結果看起來是個正常數字。
    ★分母 `None` 或 0 → `None`（F-105：不得除以 0、不得填 0 頂替）。
    """
    key = (segment, (zone or '').strip())
    # ★★C-050 之四（2026-08-15）：**六個機器型分區走同一條**（規格 2-3「欄位完全相同」），
    #   不是只有 ATOM。先前只列 ATOM，是因為另外五區根本沒有 `machine_cut_time` 這一欄
    #   —— 欄補上了，公式就該一起適用，否則畫面有那一格而永遠是空的。
    if key[0] == 'cutting' and key[1] in MACHINE_TYPE_ZONES:
        denom = _row_num(row, 'machine_cut_time')
    elif key == ('stitching', '電腦針車'):
        denom = row_total_machine_time(row, segment, zone)
    else:
        return None
    if not denom:
        return None
    return SECONDS_PER_HOUR / denom





# ══════════════════════════════════════════════════════════════════════════════
# D-4 post 工序欄群動態化（中樞 2026-08-05 四題裁定；M035 建表）
# 規格 ＝ 00_HANDOFF/SPEC_S1_POST_DYNAMIC.md §四之二 定版
# ══════════════════════════════════════════════════════════════════════════════

def post_seed_for(zone_type):
    """該 zone type 的**預設種子**（第 3 題裁定：種子，**不是上限**）。

    ★語意變更請看清楚：`post_fields_of()` 先前的角色是「這個 type **只能有**幾組」，
      D-4 之後它退化成「**新建時先給幾組**」——之後 manager 想加第 7、第 8 組，
      只是多一列 `model_post_op`，**不動 schema、不改任何常數**。
    ★回的是 (legacy_key, name_zh) 配對，因為遷移要靠 `legacy_key` 對回舊欄。
    """
    keys = legacy_post_keys(zone_type) or []          # 舊寬欄對照(不是預設顯示清單,見 legacy_post_keys)
    label = POST_LABEL_D if zone_type == 'D' else POST_LABEL
    # ★type D（YINGHUI）借用前兩欄存「烘鞋垫／轉印鞋垫」——**這是欄位借用，不是兩個獨立工序**
    #   （Jim 已明示）。∴ 種子的 name_zh 必須用 POST_LABEL_D，
    #   否則遷移會把「烘鞋垫」搬成「印线/画线」（第 4 題裁定理由的核心）。
    return [(k, label.get(k) or POST_LABEL.get(k) or k) for k in keys]


def model_post_ops(model_id, segment, zone, conn=None):
    """某 (Model, 段, 分區) 的 post 工序清單（依 seq）。

    ★鍵 ＝ **(model_id, segment, zone)**（第 4 題裁定），不是 model_id ——
      type 掛在**分區**不在 Model，同一個 Model 可能同時有 YINGHUI 與其他分區，
      掛 Model 層時「這個 Model 的 post 清單該叫什麼名字」**不唯一**。
    ★表不存在（尚未 migrate）→ 回 **[]**，呼叫端會退回舊的六欄路徑。
      **不是拋例外**：舊庫（129 現場升級前）本來就沒有這張表，那不是故障。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        rows = c.execute(
            'SELECT id, seq, name_zh, name_vi, legacy_key, active FROM model_post_op '
            'WHERE model_id=? AND segment=? AND zone=? AND active=1 ORDER BY seq',
            (model_id, segment, zone)).fetchall()
        return [dict(r) for r in rows]
    except Exception:
        return []                      # 表不存在 ＝ 還沒 migrate，不是錯誤
    finally:
        if own:
            c.close()


def ensure_post_seeded(model_id, segment, zone):
    """★把該 (Model,段,分區) 的【預設幾組】種進 `model_post_op`（★冪等）。

    ★★C-451（2026-08-18）:★本段★原本內嵌在 `add_model_post_op` 裡 ——
      ★而【刪除】也需要它(★預設六組在長表裡沒有列 ⇒ 沒有 `op_id` ⇒ 刪不掉)。
      ★∴ 抽成具名函式,★讓「加」與「刪」★走同一支種子(D-42:同一件事只有一份表述)。
    ★已經種過就不再種 —— 判準是 `model_post_ops()` 非空。
    ★回傳:有沒有真的種(True/False)。
    """
    # ★★2026-10-10(C-1382,中樞處置順序二):【不再種預設】。post 清單只由 `model_post_op` 決定、不得寫死(BT-28~BT-32):
    #   新增一組就只建那一組;沒有任何組的 Model 就沒有 post 欄。(舊行為:第一次按「＋工序組」先種整組預設六組。)
    return False
    seg = (segment or '').strip()
    z = (zone or '').strip()
    if not seg or not z or model_post_ops(model_id, seg, z):
        return False
    _seed = post_seed_for(zone_type_of(seg, z)) or []
    if not _seed:
        return False
    _c0 = get_conn()
    try:
        for _i, (_lk, _nm) in enumerate(_seed, 1):
            _c0.execute(
                'INSERT OR IGNORE INTO model_post_op'
                '(model_id,segment,zone,seq,name_zh,name_vi,legacy_key,active)'
                ' VALUES(?,?,?,?,?,NULL,?,1)',
                (model_id, seg, z, _i, _nm, _lk))
        _c0.commit()
    except Exception:
        return False                  # 表不存在（尚未 migrate）＝ 舊庫，不是故障
    finally:
        _c0.close()
    try:
        migrate_post_to_long()        # 把舊六欄已填的值搬進長表（無損、冪等）
    except Exception:
        pass
    return True


def add_model_post_op(model_id, segment, zone, name_zh, name_vi=None):
    """★★C-052（2026-08-15，G-29）：**新增一組 post 工序**（第 7、第 8… 組）。

    D-4 的第 3 題裁定逐字：`post_fields_of()` 之後只是「**新建時先給幾組**」——
    「之後 manager 想加第 7、第 8 組，**只是多一列 `model_post_op`，
      不動 schema、不改任何常數**」。

    ★**這一句從來沒有落地。** 2026-08-14 七幕實得：裁斷機畫面上固定 6 組
      （印线/画线、削皮、贴补强、涂边/烘毛边、热压、磨皮），第 7 組「涂边 20」
      **結構上填不進去** —— 資料層是齊的（本函式下面那條 INSERT 的同款 SQL
      在 M035 遷移裡早就有），`model_post_op` 在 `app.py` 卻是 **0 命中**：
      ★**沒有任何 HTTP 路徑走得到它**。缺的從頭到尾只有「入口」這一段。

    ★回 `{'ok':True,'id':…,'seq':…}`；表不存在（尚未 migrate）→ `{'ok':False,…}`，
      **不拋例外**：舊庫本來就沒這張表，那不是故障（同 `model_post_ops()`）。
    ★`seq` 由後端算（現有最大 +1），**不由前端給** —— 前端給會在兩人同時加時撞號。
    ★`legacy_key` 一律 `None`：舊六組才有 legacy_key（對回舊欄用），
      新加的組沒有舊欄可對，`get_model_ie_sheet()` 會自動用 `op<id>` 當 key。
    """
    name_zh = (name_zh or '').strip()
    if not name_zh:
        return {'ok': False, 'error': '工序名稱不可空白'}
    seg = (segment or '').strip()
    z = (zone or '').strip()
    if not seg or not z:
        return {'ok': False, 'error': '缺 segment 或 zone（實得 %r／%r）' % (segment, zone)}
    # ★★C-052 之二（2026-08-15，S3 第四趟實得）：**加第 7 組之前，先把既有那幾組種進長表。**
    #
    #   病灶（★本輪當場踩到，而且是資料形狀的損失，不是版面問題）：
    #     `get_model_ie_sheet()` 的口徑是「**該分區有動態清單就以它為準**」
    #     （`if not _ops: continue` —— 清單為空才走舊六欄）。
    #     ⇒ 只要 `model_post_op` 多了**一列**，畫面的 post 欄群就整組換成那一列，
    #       ★**原本的六組當場從畫面上消失**。
    #   實得（S3 第四趟）：用「＋工序組」加了「强式片皮」「擦膠」兩組之後，
    #     裁斷機 post 欄群實得 **2 組** `['强式片皮','擦膠']` —— 六組不見了；
    #     裁斷頁籤標時 571.1 → **371.1**（少 200 ＝ 那六組裡已填的兩格）。
    #   ★這一段先前不存在，是 C-052 第一版的缺陷：只想著「多一列」，
    #     沒想到「多了一列之後，那份清單就變成唯一權威」。
    #
    #   修法：第一次替某個 (Model,段,分區) 建組時，**先照 `post_seed_for()` 把該 zone type
    #   本來就有的那幾組種進去**（帶 `legacy_key`，∴ 畫面/payload/存檔口的 key 一個字不變），
    #   再呼叫 `migrate_post_to_long()` 把舊六欄裡**已經填過的值**搬進長表（無損、冪等）。
    #   ⇒ 使用者按下「＋工序組」看到的是「原本六組 ＋ 新的一組」，不是「只剩新的一組」。
    # ★★C-451:★改呼叫具名的 `ensure_post_seeded()` —— ★原本這一整段內嵌在這裡,
    #   ★而【刪除】也要種同一批(預設六組在長表裡沒有列 ⇒ 沒有 op_id ⇒ 刪不掉)。
    #   ★兩份表述必有一份先腐爛(D-42)⇒ ★抽成一支,兩邊共用。
    # ★C-1382:不再先種預設(沒有預設可種);新增一組就只建那一組。
    c = get_conn()
    try:
        dup = c.execute(
            'SELECT id FROM model_post_op WHERE model_id=? AND segment=? AND zone=? '
            'AND name_zh=? AND active=1', (model_id, seg, z, name_zh)).fetchone()
        if dup:
            # ★同名不重複建：重複的 post 組會讓段小計把同一件事算兩次，
            #   而畫面上是兩個長得一樣的欄群 —— 看得出來重複，看不出來哪一個才算數。
            return {'ok': False, 'error': '這個分區已經有「%s」這一組了' % name_zh,
                    'id': dup['id'] if hasattr(dup, 'keys') else dup[0]}
        nxt = c.execute(
            'SELECT COALESCE(MAX(seq),0)+1 FROM model_post_op '
            'WHERE model_id=? AND segment=? AND zone=?', (model_id, seg, z)).fetchone()[0]
        cur = c.execute(
            'INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,name_vi,'
            'legacy_key,active) VALUES(?,?,?,?,?,?,NULL,1)',
            (model_id, seg, z, nxt, name_zh, (name_vi or '').strip() or None))
        c.commit()
        return {'ok': True, 'id': cur.lastrowid, 'seq': nxt, 'name_zh': name_zh}
    except Exception as ex:
        return {'ok': False, 'error': '新增 post 工序失敗（實得 %s）' % (ex,)}
    finally:
        c.close()


def delete_model_post_op(model_id, post_op_id, segment=None, zone=None, legacy_key=None):
    """停用一組 post 工序（`active=0`，★**不實刪**）。

    ★★C-451（Jim 2026-08-17 親答 Q2）:★**預設六組也要刪得掉**。
      ★病灶(★與 `add_model_post_op` 的 C-052 之二 ★同一個):
        ★預設六組在 `model_post_op` 裡★根本沒有列(它們是 `POST_LABEL` 的常數),
        ★∴ `get_model_ie_sheet()` 回的 `op_id` 是 **None**
        ⇒ ★畫面上那顆刪除 × ★拿不到 id ⇒ ★★「可增可刪」只對【加出來的那幾組】成立。
      ★修法:★刪之前★先把該 (Model,段,分區) 的既有組★種進長表(★與「加」走同一支種子),
        ★再依 `legacy_key` 找出那一列來停用。
      ★★冪等:已經種過就不再種(`if not model_post_ops(...)`),★與 add 同一條。
    """
    # ★★C-451:★種子(★冪等;★與「加」走同一支 `ensure_post_seeded`)。
    #   ★第一版寫成 `add_model_post_op(..., _seed_only=True)` 再 `except TypeError: pass`
    #   —— ★那是【靜默失敗】:參數不存在時什麼都沒做,★而刪除照樣回 ok。
    #   ★∴ 改成呼叫具名種子函式,★失敗要看得見。
    if legacy_key and segment and zone:                 # ★C-1382:不再種預設;只在既有的 model_post_op 裡依 legacy_key 找
        _c = get_conn()
        try:
            r = _c.execute('SELECT id FROM model_post_op WHERE model_id=? AND segment=? '
                           'AND zone=? AND legacy_key=? AND COALESCE(active,1)=1',
                           (model_id, segment, zone, legacy_key)).fetchone()
            if r:
                post_op_id = r[0]
        finally:
            _c.close()
    return _delete_model_post_op_raw(model_id, post_op_id)


def _delete_model_post_op_raw(model_id, post_op_id):
    """停用一組 post 工序（`active=0`，★**不實刪**）。

    ★不實刪的理由：`model_ie_post_value` 上掛著各道填過的值。
      實刪會讓那些值變成孤兒 —— 而孤兒不會報錯，只會在下次有人加一組時
      被新的 `post_op_id` 撿走（同一個 id 被重用），變成「別人填的數字出現在我的欄裡」。
    """
    c = get_conn()
    try:
        cur = c.execute(
            'UPDATE model_post_op SET active=0 WHERE id=? AND model_id=?',
            (post_op_id, model_id))
        c.commit()
        if not cur.rowcount:
            return {'ok': False, 'error': '找不到這一組（實得 id=%r）' % (post_op_id,)}
        return {'ok': True, 'id': post_op_id}
    except Exception as ex:
        return {'ok': False, 'error': '停用 post 工序失敗（實得 %s）' % (ex,)}
    finally:
        c.close()


def post_values_for_rows(row_ids, conn=None):
    """一批 `model_ie_process.id` 的 post 值：{row_id: {post_op_id: {'std':…, 'act':…}}}。

    ★一次查完，**不是 N+1**（每列各查一次會讓一個 200 道的段打 200 次庫）。
    """
    if not row_ids:
        return {}
    own = conn is None
    c = conn or get_conn()
    try:
        q = ('SELECT row_id, post_op_id, std, act FROM model_ie_post_value '
             'WHERE row_id IN (%s)' % ','.join('?' * len(row_ids)))
        out = {}
        for r in c.execute(q, list(row_ids)):
            out.setdefault(r['row_id'], {})[r['post_op_id']] = {
                'std': r['std'], 'act': r['act']}
        return out
    except Exception:
        return {}                      # 表不存在 ＝ 還沒 migrate
    finally:
        if own:
            c.close()


def migrate_post_to_long(conn=None, dry_run=False):
    """把既有六個固定 `_std`/`_act` 欄搬進長表（**無損**，逐格 bit 比對在測試側）。

    照 SPEC §三：
      1. 建新表（M035 已做，本函式不建表）
      2. **只為「該 (Model,段,分區) 真的有非空值」的組建 `model_post_op` 列**
         —— 不替 180 個一組都沒用的 header 造垃圾（真庫 198 個 header 裡 180 個全空）
      3. 非 NULL 的格子才 INSERT `model_ie_post_value`
      4. 舊欄**一列未動**（R2／F-103①：只加不改，過渡期雙寫，等中樞說停才停用舊欄）

    回 {'ops': 建了幾列清單, 'values': 搬了幾格, 'skipped_existing': 已存在略過幾格}。
    ★冪等：重跑不會重複建（清單有 UNIQUE(model_id,segment,zone,name_zh)，值有 UNIQUE(row_id,post_op_id)）。
    """
    own = conn is None
    c = conn or get_conn()
    made_ops = made_vals = skipped = 0
    try:
        rows = c.execute(
            'SELECT id, model_id, segment, zone FROM model_ie_process').fetchall()
        # (model_id, segment, zone) → {legacy_key → post_op_id}
        op_cache = {}
        for r in rows:
            key = (r['model_id'], r['segment'], r['zone'])
            # ★★Q3 例外（Jim 2026-08-10 裁定的唯一允許處）：
            #   **此處 `SELECT *` 的欄集由本遷移自己定義，不受後續加欄影響。**
            #   理由：下面要取的是 `post_seed_for(ztype)` 動態算出的
            #   `<legacy_key>_std`／`_act`，欄名在編譯期不存在，具名列不出來；
            #   且它只在「把舊六欄搬進長表」這一次遷移裡跑，跑完就不再讀。
            #   ★取值前一律 `in fullk` 檢查（下面兩行），∴ 未來加欄不會改變它的行為。
            full = c.execute('SELECT * FROM model_ie_process WHERE id=?',
                             (r['id'],)).fetchone()
            fullk = full.keys()
            ztype = zone_type_of(r['segment'], r['zone'])
            for legacy_key, name_zh in post_seed_for(ztype):
                sv = full[legacy_key + '_std'] if (legacy_key + '_std') in fullk else None
                av = full[legacy_key + '_act'] if (legacy_key + '_act') in fullk else None
                if sv is None and av is None:
                    continue                      # 這一組這一列全空 → 不建、不搬
                if key not in op_cache:
                    op_cache[key] = {}
                    # ★2026-10-10(C-1382):不再「整組種齊」—— 只替【有值的那幾組】建列(沒值的組不建;BT-28~BT-32)。
                    #   (原本整組種齊是為了防「清單變唯一權威、其餘預設組消失」;預設組已不存在,這個理由不再成立。)
                if legacy_key not in op_cache[key]:
                    exist = c.execute(
                        'SELECT id FROM model_post_op WHERE model_id=? AND segment=? '
                        'AND zone=? AND name_zh=?',
                        (r['model_id'], r['segment'], r['zone'], name_zh)).fetchone()
                    if exist:
                        op_cache[key][legacy_key] = exist['id']
                    elif dry_run:
                        op_cache[key][legacy_key] = -1
                        made_ops += 1
                    else:
                        seq = (c.execute(
                            'SELECT COALESCE(MAX(seq),0)+1 FROM model_post_op '
                            'WHERE model_id=? AND segment=? AND zone=?',
                            (r['model_id'], r['segment'], r['zone'])).fetchone()[0])
                        cur = c.execute(
                            'INSERT INTO model_post_op'
                            '(model_id,segment,zone,seq,name_zh,legacy_key,active,created_by)'
                            " VALUES(?,?,?,?,?,?,1,'migrate_post_to_long')",
                            (r['model_id'], r['segment'], r['zone'], seq, name_zh, legacy_key))
                        op_cache[key][legacy_key] = cur.lastrowid
                        made_ops += 1
                op_id = op_cache[key][legacy_key]
                if dry_run:
                    made_vals += 1
                    continue
                dup = c.execute(
                    'SELECT id FROM model_ie_post_value WHERE row_id=? AND post_op_id=?',
                    (r['id'], op_id)).fetchone()
                if dup:
                    skipped += 1
                    continue
                c.execute(
                    'INSERT INTO model_ie_post_value(row_id,post_op_id,std,act,updated_by)'
                    " VALUES(?,?,?,?,'migrate_post_to_long')",
                    (r['id'], op_id, sv, av))
                made_vals += 1
        if not dry_run:
            c.commit()
    finally:
        if own:
            c.close()
    return {'ops': made_ops, 'values': made_vals, 'skipped_existing': skipped}


# ★★`list_ie_models()` 的分區小計批量查詢用的**具名欄清單**（中樞 2026-08-07 裁定）。
#
#   ★**中樞給的理由要更正**：那裡原本是 `SELECT *`，裁定說「不要靠欄序」——
#     但 `get_conn()` 設了 `conn.row_factory = sqlite3.Row`（`database.py:177/194`），
#     存取一律 **by name**（`r['zone']`），∴ **欄序從來就不是那裡的風險**。
#   ★**真的風險是下一行的 `dict(r)`**：它把**整列 43 欄**攤成 dict 餵進 `zone_rollup()`。
#     加一欄 → 那個 dict 就多一個鍵，而 `ie_row_derive`／`row_std`／`zone_rollup`
#     都是 `row.get(k)` 取值 —— 新欄若剛好與某個既有鍵同名或同語意，
#     會**安靜地**改變算出來的數字，沒有任何錯誤訊息。具名之後這條路被關掉。
#   ★順帶：10,295 列 × 43 欄 → 25 欄，批量查詢的傳輸量也降下來。
#
#   ★**清單怎麼保證不漏**：不靠人背。`test_mip_named_cols.py` 用 AST 掃
#     `ie_row_derive`／`row_std`／`zone_rollup` 實際讀了哪些鍵，
#     與 `PRAGMA table_info(model_ie_process)` 取交集，斷言本清單**涵蓋**它們。
#     少列一欄 → 那支守衛紅。∴ 這份清單是**被斷言守著的**，不是碰巧對。
MIP_ROLLUP_COLS = (
    # 分組鍵與排序
    # ★★C-511:★`id` 進清單 —— ★實際人數現在掛在 `model_ie_row_actual(row_id, eolr)`,
    #   ★沒有 row_id 就對不回那一版的人數(★而對不回來只會顯示成「這一段沒人填」)。
    'id',
    'model_id', 'eolr', 'segment', 'zone', 'seq',
    # row_std 的三套算法要的源頭欄
    'layers_per_cut', 'qty_per_pair', 'cut_per_hour', 'interlock_cut',
    'standard_time', 'normal_time', 'allowance_pct',
    # ★★2026-10-07 補:正常時間的衍生鏈(`row_normal_time`)讀的五欄——ATOM/EMMA/Laser/YINGHUI 與電腦針車。
    #   ★漏了它們 ⇒ 這幾區在總表上正常時間=None ⇒ 理論人數=0、預設實際人數=None,整區安靜地從總表消失
    #   (實得 GD-M4 裁斷:編輯頁 4.76、總表 2.02;120 差 3.36)。上面註解說的 AST 守衛從未存在,改由自檢「數字一致性」守。
    'machine_cut_time', 'bobbin_change_time', 'clamp_change_time', 'machine_time', 'manual_time',
    # zone_rollup 直接讀的
    'actual_operators',
    # post 欄群舊六欄的退路（`_post_dyn` 沒掛上時走這條）
    'post_marking_std', 'post_skiving_std', 'post_attach_std',
    'post_edge_std', 'post_heat_std', 'post_polish_std',
    'post_marking_actual', 'post_skiving_actual', 'post_attach_actual',
    'post_edge_actual', 'post_heat_actual', 'post_polish_actual',
)
MIP_ROLLUP_SELECT = ', '.join(MIP_ROLLUP_COLS)


# ★★Q3 第二段（Jim 2026-08-10）：`get_model_ie_sheet()` 是上面那條的**雙胞胎**。
#   `list_ie_models()`（列表頁）已具名，但編輯頁這條還是 `SELECT *` → `dict(r)`，
#   同一個病原封不動留著：整列攤成 dict 餵進 `ie_row_derive`／`row_std`，
#   而那些函式都是 `row.get(k)` 取值 —— 加一欄若與既有鍵同名或同語意，
#   **安靜地**改掉算出來的數字。D-42 說的「重複即腐爛」，這次腐的是修補本身。
#
# ★清單**不手抄**（F-158 的同一條理由：手抄的清單會腐爛）：
#   由「所有靜態宣告分區的 `_zone_cols_base` ＋ `ZONE_EXTRA_COLS` ＋ post 欄群 ＋ 鍵欄」
#   取聯集算出來。Q1 那種補欄只要改 `ZONE_EXTRA_COLS`，這裡自動跟上。
# ★再與 `PRAGMA table_info` 取交集才進 SQL：
#   欄清單裡有衍生欄（`production_target`／`theory_operators` 是算出來的、不落庫），
#   直接塞進 SELECT 會 `no such column` 當場炸掉。交集是機械的，不必有人記得哪些是衍生欄。
def _mip_sheet_cols_wanted():
    """編輯頁一列**想要**哪些欄（尚未與真實 schema 取交集）。純函式，不連庫。"""
    want = {'id', 'model_id', 'eolr', 'segment', 'zone', 'seq',
            'updated_by', 'updated_at'}
    # ★1045 條 3:分區清單從來源讀(Excel 掛不上就只剩型別表的名字;不再有第二份寫死清單)
    zones = []
    try:
        for _seg, _zs in (getattr(_XLS, 'EXCEL_ZONE_ORDER', None) or {}).items():
            zones += [(_seg, z) for z in _zs]
    except Exception:
        pass
    zones += [('cutting', z) for z in CUTTING_ZONE_TYPE]
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        zones.append((seg, WATER_SPIDER))
    for seg, z in zones:
        want.update(_zone_cols_base(seg, z) or ())
        want.update(ZONE_EXTRA_COLS.get((seg, z), ()))
    # post 欄群舊六欄的退路（`_post_dyn` 沒掛上時走這條），與 MIP_ROLLUP_COLS 同源
    want.update(c for c in MIP_ROLLUP_COLS if c.startswith('post_'))
    # ★★不只「畫面上看得到的欄」——**下游函式讀什麼也要一起帶**。
    #   本輪實得（`test_q3_named_cols_only` ④ 當場判紅）：版本戳 `ie_row_version()`
    #   還吃 `machine`／`machine_qty`／`process_name_vi`／`process_name_zh`，
    #   那四欄不在任何分區的顯示欄裡。少帶它們 → 戳算在**缺欄的列**上、值恆定，
    #   **併發偵測結構上失效**，而失效是安靜的（看起來一切正常，同事的值就是不見了）。
    #   ∴ 三個來源全部聯集：顯示欄 ∪ 版本戳欄 ∪ 小計鏈欄。
    want.update(IE_ROW_VERSION_COLS)
    want.update(MIP_ROLLUP_COLS)
    return want


_MIP_SHEET_SELECT_CACHE = None


def mip_sheet_select(conn):
    """回 `get_model_ie_sheet()` 用的具名欄字串（想要的 ∩ 真的有的）。

    ★與真實 schema 取交集，而不是相信 `_mip_sheet_cols_wanted()`：
      衍生欄不落庫（D-25），塞進 SELECT 會 `no such column`。
    ★整個 process 只算一次；schema 在執行期不會變（改 schema 要重啟）。
    """
    global _MIP_SHEET_SELECT_CACHE
    if _MIP_SHEET_SELECT_CACHE is None:
        have = {r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')}
        cols = sorted(_mip_sheet_cols_wanted() & have)
        if not cols:                      # 交集為空 ＝ 環境不對，fail-loud 不要靜默回 SELECT *
            raise RuntimeError('mip_sheet_select: 欄清單與 schema 交集為空')
        _MIP_SHEET_SELECT_CACHE = ', '.join(cols)
    return _MIP_SHEET_SELECT_CACHE


def zone_rollup(rows, eolr, segment, zone, groups=None):
    """一個分區的小計：理論人數／實際人數／IE 秒 —— **全系統唯一實作**（D-42 單一表述律）。

    ★本函式的存在理由就是它要治的病：同一個算術先前有**兩份**實作——
      `get_model_ie_sheet()`（編輯頁）一份、`list_ie_models()`（列表頁）一份。
      F-047／M032 只修了編輯頁那份，列表頁那份原封不動 →
      **同一個段的人數在兩個畫面給出不同答案**（D-42 說的「重複即腐爛」）。
      ∴ 修法不是「把補丁抄第二遍」，是把算術收斂成一份，讓它**結構上不可能再分岔**。

    口徑（三條都是既有裁定，本函式只是把它們收在一起）：
      · 理論人數 ＝ Σ 各道理論人數 ＋ Σ post 欄群 `_std ÷ (3600÷EOLR)`   （F-047）
      · 實際人數 ＝ Σ 各道 `actual_operators` ＋ Σ post 欄群 `_act`      （M032）
      · IE 秒    ＝ Σ 各道標時 ＋ Σ post 欄群 `_std`                     （F-047）
      · 標時走 `ie_row_derive(..., segment, zone)` ＝ **帶分區**，才分派得到 F-022 的三套算法；
        不帶分區的舊呼叫法會讓裁斷機（走刀數公式、沒有 normal_time）一律算出 None。

    回 {theory, actual, ie_sec, has_actual, has_theory}；`actual` 在**完全沒人填過**時是 None
    （None ≠ 0：沒填是「還沒填」，補 0 會讓沒填的段看起來像 0 個人）。
    ★`has_theory` 同理：一個算得出東西的欄位都沒有 → 呼叫端要顯示「—」而不是 0。
    """
    # ★★C-053：帶 segment —— post 欄群的理論人數也要用**該段**的除數。
    #   漏帶這裡的後果只出現在「STF 段有 post 的分區」，比逐道那條更難發現。
    div = mp_divisor(eolr, segment)
    zposts = post_fields_of(zone_type_of(segment, zone))
    theory = actual = ie_sec = 0.0
    has_actual = has_theory = False
    actual_missing = 0           # 未填實際人數的列數(★禁止頂替:不計入 actual,另外數出來給畫面標示)
    # ★★C-103（2026-08-15，B1／G-37）：**合併群的實際人數只計一次**。
    #
    #   規格 3-4 逐字：「同群組小計【只計一次】(讀群組的合計人數);未入群的照自己的」。
    #   `groups` = [{'seqs': {…}, 'headcount': x}, …]（由呼叫端依 eolr 取好,本函式不查庫）。
    #   ★為什麼不在這裡查庫：`zone_rollup()` 是純函式,被畫面與編制表兩條路共用；
    #     在裡面開連線會讓它變成 N+1,而且測試要餵 DB 才跑得動（07_HUB_RULES 8-7:
    #     判斷要從 I/O 抽成純函式,才能在不上路的情況下把所有組合走完）。
    #   ★`groups=None` ＝ 呼叫端沒有合併資訊 → 行為與 C-103 之前**逐位元相同**
    #     （既有呼叫端一個都不必改就仍然正確,只是不會有群組折抵）。
    grouped_seqs = set()
    group_sum = 0.0
    has_group = False
    for g in (groups or []):
        hc = g.get('headcount')
        grouped_seqs |= set(g.get('seqs') or [])
        if hc is not None:
            group_sum += float(hc); has_group = True
    for r in rows:
        d = ie_row_derive(r, eolr, segment, zone)
        if d['theory_operators'] is not None:
            theory += d['theory_operators']; has_theory = True
        if d['standard_time_calc'] is not None:
            ie_sec += float(d['standard_time_calc'])
        ac = r.get('actual_operators')
# ★★2026-10-12(中樞 20261012_1045 條 1,最高優先;依據 Jim 09:45『MP 加總只有一個公式,全部是加總所有的實際人數』+ ⑨第 6 條
#   『算不出來顯示待填/—並指名缺什麼,絕不顯示 0、絕不用舊值頂替』):【禁止頂替】——實際人數未填的列,不得拿理論人數(或任何別的值)補;
#   未填的列不計入、並計入 `actual_missing`(畫面標示『有 N 列未填實際人數』);一列都沒填 ⇒ `actual` = None(顯示『—』,不是 0)。
#   取代 C-620(Jim 2026-08-18『實際人數預設=理論人數』):更晚的 Jim 裁示(2026-10-12 09:45)與中樞 1045 條 1 已取代。
        row_missing = False
        # ★入群的道:它的 actual_operators **不進小計**（改由群組的合計人數代表）。
        #   ★但那一格的值**原地保留不動**（規格 8-9:解除合併後各道原值一字不動）。
        if r.get('seq') not in grouped_seqs:
            if ac is not None:
                actual += float(ac); has_actual = True
            else:
                row_missing = True
        # ★★D-4（中樞 2026-08-05）：post 值優先讀**長表**（動態清單），沒有才退回舊六欄。
        #   `_post_dyn` 由 `get_model_ie_sheet()` 掛上（一次查完，非 N+1）。
        #   ★口徑一字不改（F-047／M032）：IE 秒 ＋= std、理論人數 ＋= std÷(3600÷EOLR)、
        #     實際人數 ＋= act —— 換的只是**值從哪裡來**，算法完全相同。
        #     ∴ 「六組」與「七組」在這裡沒有差別，迴圈跑幾次由清單長度決定，不由常數決定。
        #   ★過渡期雙寫（F-103①）：`_post_dyn` 是 **list**（可能空 list ＝ 這列沒有 post 值），
        #     `None`／缺鍵才代表「還沒 migrate」→ 走舊路。**空 list 與 None 意義不同**，
        #     用 `is None` 判而不是用真假值判（`[]` 是 falsy，寫成 `if not dyn` 會把
        #     「已遷移且這列沒有 post」誤判成「還沒遷移」而去讀舊欄 ＝ 值被算兩次）。
        dyn = r.get('_post_dyn')
        if dyn is not None:
            for pv in dyn:
                sv = pv.get('std')
                if sv is not None:
                    ie_sec += float(sv)
                    theory += float(sv) / div
                    has_theory = True
                pa = pv.get('act')
                if pa is not None:
                    actual += float(pa); has_actual = True
                elif sv is not None:
                    row_missing = True          # post 組有標時卻沒填實際人數 ⇒ 這一列有未填
            if row_missing:
                actual_missing += 1
            continue
        for base in zposts:
            sv = r.get(base + '_std')
            if sv is not None:
                ie_sec += float(sv)
                theory += float(sv) / div
                has_theory = True
            pa = r.get(base + '_act')
            if pa is not None:
                actual += float(pa); has_actual = True
            elif sv is not None:
                row_missing = True
        if row_missing:
            actual_missing += 1
    # ★合併群的合計人數加在最後（只加一次,不隨群內道數變動）
    if has_group:
        actual += group_sum
        has_actual = True
    return {'theory': theory, 'actual': actual if has_actual else None,
            'ie_sec': ie_sec, 'has_actual': has_actual, 'has_theory': has_theory,
            'actual_missing': actual_missing}


def model_lock_state(model_id, conn=None):
    """該 Model 是不是**鎖定版**（R11／F-062：鎖定版 ＝ trusted source，下游全靠它）。

    ★**復用既有那把鎖，不另造第二把**：判準就是這個 Model 底下任一 header 的
      `ie_stage.is_approved=1` —— 與 `submit_model_review()` 把 Model 動線接到
      header 機制的既有做法同一條路。系統裡只准有一種「鎖定」的定義（D-42 單一表述）。

    回 `{'locked': bool, 'header_ids': [...], 'locked_header_ids': [...],
         'stage_names': [...]}`。
    """
    own = conn is None
    conn = conn or get_conn()
    try:
        hids = _model_header_ids(conn, model_id)
        if not hids:
            return {'locked': False, 'header_ids': [], 'locked_header_ids': [],
                    'stage_names': []}
        qs = ','.join('?' * len(hids))
        rows = conn.execute(
            'SELECT header_id, stage_name FROM ie_stage '
            ' WHERE header_id IN (%s) AND COALESCE(is_approved,0)=1' % qs, hids).fetchall()
        return {'locked': bool(rows), 'header_ids': hids,
                'locked_header_ids': sorted({r['header_id'] for r in rows}),
                'stage_names': [r['stage_name'] for r in rows]}
    finally:
        if own:
            conn.close()


def model_art_key(conn, model_id):
    """★修正單 2a(2026-10-07 Jim 新裁):一個 Model 的所有 ART 一起送審、一起鎖定。
    唯一值的 ART 那一段 = 該 Model【當下掛的全部 ART】,排序後以逗號串起來(例 `A-101,A-102`)。
    沒有任何 ART ⇒ 空字串。ART 組成一變(增/減)⇒ 這個字串就變 ⇒ 視為新的唯一值、要重新送審。"""
    rows = conn.execute('SELECT DISTINCT TRIM(art) FROM ob_articles '
                        'WHERE model_id=? AND art IS NOT NULL AND TRIM(art)<>""', (model_id,)).fetchall()
    return ','.join(sorted({r[0] for r in rows}))


def _stage_lock_row(conn, model_id, stage_id, eolr=None):
    """★2026-10-06 修正單 ⑥:鎖定掛在【那一版】上(model_ie_stage_approved 的 stage_id),
    不再是整個 Model 一起凍。回該版的鎖定列(有幾個 EOLR/ART 鎖著它),沒鎖回 []。"""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='model_ie_stage_approved'").fetchone():
        return []
    _q = ('SELECT eolr, art FROM model_ie_stage_approved WHERE model_id=? AND stage_id=? '
          'AND (art=? OR art=\'\')')
    _a = [model_id, stage_id, model_art_key(conn, model_id)]
    if eolr is not None:
        _q += ' AND eolr=?'; _a.append(int(eolr))
    return conn.execute(_q, _a).fetchall()


def stage_lock_state(model_id, stage_id, conn=None, eolr=None):
    """某一版是不是鎖定版(修正單 ⑥)。回 {'locked', 'stage_names', 'header_ids':[], 'locked_header_ids':[]}。"""
    own = conn is None
    conn = conn or get_conn()
    try:
        rows = _stage_lock_row(conn, model_id, stage_id, eolr)
        nm = conn.execute('SELECT stage_name FROM model_ie_stage WHERE id=? AND model_id=?',
                          (stage_id, model_id)).fetchone()
        return {'locked': bool(rows), 'stage_names': [nm[0]] if (rows and nm) else [],
                'header_ids': [], 'locked_header_ids': [],
                'locked_eolr': sorted({r[0] for r in rows}), 'stage_id': stage_id}
    finally:
        if own:
            conn.close()


def _model_locked_error(model_id, conn=None, stage_id=None, _staged=False, eolr=None):
    """鎖定時回一個**說得出為什麼**的錯誤；沒鎖回 None。

    ★訊息要指名是哪個版本鎖著、要找誰解 —— 只回「不能改」會讓員工以為系統壞了
      （F-026-4 同型：沒有值顯示「—」還要說得出為什麼）。
    """
    if _staged:
        # ★修正單 ⑥:只有【被鎖的那一版】本身不能存;同 Model 的草稿版照常可改。
        _own = conn is None
        _c = conn or get_conn()
        try:
            _sid = stage_id if stage_id else _model_active_stage(_c, model_id)
            if not _sid or not _stage_lock_row(_c, model_id, _sid, eolr):
                return None
            _nm = _c.execute('SELECT stage_name FROM model_ie_stage WHERE id=?', (_sid,)).fetchone()
            _v = (_nm[0] if _nm else '') or '(未命名版本)'
        finally:
            if _own:
                _c.close()
        return {'ok': False, 'locked': True,
                'error': '這一版已核准鎖定，不能存檔覆蓋；修改請用另存新版。鎖定的版本：%s' % _v,
                'error_key': 'err.locked', 'error_args': {'v': _v}}
    st = model_lock_state(model_id, conn)
    if not st['locked']:
        return None
    _v = '／'.join(st['stage_names']) or '(未命名版本)'
    return {'ok': False, 'locked': True,
            'error': '這是**鎖定版**，不能改（鎖定版 ＝ 下游編制表的取數來源）。'
                     '要修改請先請主管解鎖。鎖定的版本：%s' % _v,
            # ★I-B1 §六：代碼化（原句一字未動，見 `IeInputError` 的註解）
            'error_key': 'err.locked', 'error_args': {'v': _v},
            'locked_header_ids': st['locked_header_ids']}


def model_review_state(model_id, conn=None):
    """該 Model 目前的**送審狀態**（05 部一節的狀態機，掛在版本上、由 `ie_review` 記）。

    回 `{'status': 'draft'|'pending'|'rejected'|'approved', 'header_ids': [...],
         'pending_header_ids': [...], 'submitted_by':…, 'submitted_at':…,
         'reject_reason':…}`

    ★口徑：**逐 header 取「最新那一筆」再合併**。
      只要有任何一個 header 還 pending，整個 Model 就是「待審」——
      Model 是分派與送審的單位（F-029／D2），底下 header 各自一半的狀態
      在畫面上表現不出來，而表現不出來的狀態就是**沒有人會發現的狀態**。
    ★只看最新那一筆（`ORDER BY id DESC LIMIT 1`）：撤回後再送審，最新是 pending；
      用「有沒有出現過 rejected」去判，會讓改完重送的表**永遠掛著駁回**
      （`ie_model_edit.html::loadReviewState` 的註解點名過同一個形狀）。
    """
    own = conn is None
    conn = conn or get_conn()
    try:
        hids = _model_header_ids(conn, model_id)
        out = {'status': 'draft', 'header_ids': hids, 'pending_header_ids': [],
               'submitted_by': None, 'submitted_at': None, 'reject_reason': None}
        if not hids:
            return out
        latest = []
        for h in hids:
            r = conn.execute(
                'SELECT status, submitted_by, submitted_at, reject_reason '
                ' FROM ie_review WHERE header_id=? ORDER BY id DESC LIMIT 1', (h,)).fetchone()
            if r:
                latest.append((h, dict(r)))
        pend = [h for h, r in latest if r['status'] == 'pending']
        if pend:
            r0 = [r for h, r in latest if r['status'] == 'pending'][0]
            out.update(status='pending', pending_header_ids=pend,
                       submitted_by=r0['submitted_by'], submitted_at=r0['submitted_at'])
            return out
        rej = [r for h, r in latest if r['status'] == 'rejected']
        if rej:
            out.update(status='rejected', reject_reason=rej[0]['reject_reason'])
            return out
        if latest and all(r['status'] == 'approved' for h, r in latest):
            out.update(status='approved')
        return out
    finally:
        if own:
            conn.close()


def _model_pending_error(model_id, conn=None):
    """**待審版凍結**（05 部二節 #13、03 部 C5：「四角色皆不可改」）。沒送審回 None。

    ★**為什麼這道閘非有不可**：A5 補上「送審」鈕之後，`pending` 這個狀態**真的會出現**。
      狀態機說待審版四角色皆不可改，而修這一批之前 `pending` 對寫入端**完全沒有效力**
      —— 實得：送審後 editor 照樣改得動、`manager` 那端看到的表與他按下審核時
      看到的**不是同一張**。審核通過的是一份會動的東西 ＝ 審核這件事失去意義。
    ★與鎖定版走**同一個形狀**（`ok:False` ＋ 說得出為什麼 ＋ `_ie_write_result` 轉 409），
      不另發明一種擋法；差別只在解法不同（待審要撤回或等審，鎖定要主管解鎖）。
    ★fail-open 的方向是刻意的：`ie_review` 表不在（舊庫）→ 當作沒送審。
      這道閘是**狀態機的效力**，不是資安閘；讓一個舊庫整個寫不進去比放行更糟。
    """
    own = conn is None
    conn = conn or get_conn()
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                            "AND name='ie_review'").fetchone():
            return None
        st = model_review_state(model_id, conn)
        if st['status'] != 'pending':
            return None
        who = st['submitted_by'] or '(未署名)'
        when = st['submitted_at'] or '(無時間)'
        return {'ok': False, 'pending': True,
                'error': '這一版**正在送審中**，不能改（待審版四角色皆不可改）。'
                         '要修改請先「撤回送審」，或等主管審完。'
                         '送審者：%s，時間：%s' % (who, when),
                'error_key': 'err.pending', 'error_args': {'who': who, 'when': when},
                'pending_header_ids': st['pending_header_ids']}
    finally:
        if own:
            conn.close()


def _model_frozen_error(model_id, conn=None, stage_id=None, eolr=None):
    """**這張表現在能不能改**？不能就回一個說得出為什麼的錯誤；能改回 None。

    兩種凍結，**同一個入口**：
      ① 已通過(鎖定版) → `_model_locked_error`（05 部 #12：任何修改回 409）
      ② 待審中          → `_model_pending_error`（05 部 #13：四角色皆不可改）

    ★★**為什麼要合成一支**：寫入端有四條路（改一格／整批存／刪道／插道），
      每條各自 `if 鎖定 … if 待審 …` ＝ 同一條規則有四份表述，而漏掉一條是**安靜的**
      —— R11 那次就是「只擋改不擋刪」，鎖定版被 editor 整張刪空而 HTTP 回 200。
      合成一支之後，「哪些狀態不能改」只有一個地方寫得出來，
      將來多一種凍結狀態（例如「已作廢」），四條路自動跟上。
    ★順序：鎖定優先。兩者同時成立時，鎖定的解法（找主管解鎖）才是使用者真正要做的事。
    """
    own = conn is None
    conn = conn or get_conn()
    try:
        return (_model_locked_error(model_id, conn, stage_id, _staged=True, eolr=eolr)
                or _model_pending_error(model_id, conn))
    finally:
        if own:
            conn.close()


def withdraw_model_review(model_id, username=''):
    """把某個 **Model** 的送審整批撤回（05 部二節 #7：待審 → 草稿）。

    ★**為什麼要有 Model 版**：`withdraw_ie_review` 是 header 層的，而送審
      （`submit_model_review`）是**整個 Model 底下所有 header 一起送**。
      撤回若留給畫面逐 header 打一次，中途失敗就會出現「一半撤回、一半還在待審」
      —— 而 `model_review_state` 對「有任何一個 pending」的判定是 pending，
      於是畫面顯示還在待審、佇列裡卻少了幾筆，兩邊都對不起來。
    ★沒有任何待審 → 回 `ok:False` 並說清楚（不是靜默成功：靜默成功會讓
      「撤回了」與「本來就沒送審」長得一樣）。
    """
    conn = get_conn()
    try:
        hids = _model_header_ids(conn, model_id)
    finally:
        conn.close()
    if not hids:
        return {'ok': False, 'error': '這個 Model 底下還沒有 ART／IE 表，沒有東西可撤回'}
    done, skipped = [], []
    for hid in hids:
        r = withdraw_ie_review(hid, username)
        (done if r.get('ok') else skipped).append(hid)
    if not done:
        return {'ok': False, 'error': '沒有待審核的送審可取消'}
    return {'ok': True, 'model_id': model_id, 'header_ids': done,
            'count': len(done), 'skipped': skipped}


def model_stage_approve(model_id, eolr, stage_id, user='', art=''):
    """★把【這個 EOLR 的通過版】設成 `stage_id`。★同一個 EOLR 只會有一個。

    ★「只有一個」由 `UNIQUE(model_id, eolr)` 保證 —— ★設新的自動把舊的換掉,
      ★不是先跑一句 DELETE 再 INSERT（那樣中間那一瞬間是 0 個,而且漏跑就變 2 個）。
    """
    conn = get_conn()
    try:
        # ★★C-1296(規格 **51-2c**):★`art` 進鍵 —— ★`ON CONFLICT` 跟著換成
        #   三鍵(`M047` 的 `UNIQUE(model_id,art,eolr)`)。★`art` 不給 ⇒ 空字串
        #   ⇒ ★與 `M047` 之前★同一列、★同一個行為(★舊列的 `art` 也是空字串)。
        if art:
            conn.execute("DELETE FROM model_ie_stage_approved WHERE model_id=? AND eolr=? AND art=''",
                         (model_id, int(eolr)))
        conn.execute(
            'INSERT INTO model_ie_stage_approved'
            '(model_id,art,eolr,stage_id,approved_by,approved_at)'
            " VALUES(?,?,?,?,?,datetime('now'))"
            ' ON CONFLICT(model_id,art,eolr) DO UPDATE SET stage_id=excluded.stage_id,'
            " approved_by=excluded.approved_by, approved_at=datetime('now')",
            (model_id, art or '', int(eolr), int(stage_id), user or ''))
        conn.commit()
        return {'ok': True, 'model_id': model_id, 'eolr': int(eolr),
                'stage_id': int(stage_id), 'art': art or ''}
    except Exception as ex:
        return {'ok': False, 'error': str(ex)}
    finally:
        conn.close()


def model_stage_approved_id(model_id, eolr, conn=None, art=None):
    """★這個 EOLR 現在的通過版是哪一版(★沒有就回 None)。"""
    own = conn is None
    c = conn or get_conn()
    try:
        # ★★C-1296(規格 `M1_IE\10_SPEC` **51-2c**):★`art` 這一鍵 ——
        #   ★`art=None` ⇒ ★**不帶這個條件**(★行為與 `M047` 之前★逐字相同);
        #   ★給了 ⇒ ★鎖定判斷單位 = `Model` + `ART` + `EOLR`。
        _sql = ('SELECT stage_id FROM model_ie_stage_approved '
                'WHERE model_id=? AND eolr=?')
        _a = [model_id, int(eolr)]
        if art is not None:
            _sql += ' AND art=?'
            _a.append(art)
        r = c.execute(_sql, _a).fetchone()
        return r[0] if r else None
    except Exception:
        return None
    finally:
        if own:
            c.close()


def model_stage_approved_row(model_id, eolr, conn=None, art=None):
    """★★C-984(G-83 · 規格 `10_SPEC` 8-2-b-1 條 1):★這個 EOLR 的通過版★那一整列。

    ★`model_stage_approved_id()` 只回 `stage_id`,★而 8-2-b-1 條 1 要的
      `badge_date` = ★同一列的 `approved_at` —— ★★同一次查詢一起拿回去,
      ★不是綠字查一次、日期再查一次(★各查一次 = 兩個口徑,★那正是條 1 在擋的)。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        # ★★C-1296(規格 `M1_IE\10_SPEC` **51-2c**):★`art` 這一鍵 ——
        #   ★`art=None` ⇒ ★**不帶這個條件**(★行為與 `M047` 之前★逐字相同);
        #   ★給了 ⇒ ★鎖定判斷單位 = `Model` + `ART` + `EOLR`。
        _sql = ('SELECT stage_id, approved_at FROM model_ie_stage_approved '
                'WHERE model_id=? AND eolr=?')
        _a = [model_id, int(eolr)]
        if art is not None:
            # ★2a:舊資料的 art 是空字串 ⇒ 視同現行 ART 組成(新鎖定一律寫完整組成,不留空)
            _sql += ' AND (art=? OR art=\'\')'
            _a.append(art)
        r = c.execute(_sql, _a).fetchone()
        return {'stage_id': r[0], 'approved_at': r[1]} if r else None
    except Exception:
        return None
    finally:
        if own:
            c.close()


def model_stage_approved_any_at(model_id, stage_id, conn=None):
    """★★C-984(規格 8-2-b-1 條 `1-a`):★不帶 `eolr` 的時候 ——
    ★這一版是不是【★任何一個 EOLR】的通過版;★是就回★最新那一筆 `approved_at`。

    ★回 `None` = 【不是任何一個 EOLR 的通過版】(★★不是「查不到」)——
      ★呼叫端拿它當三態的第一關,★∴ 這裡★不得把例外吞成「是」。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        r = c.execute('SELECT MAX(approved_at) FROM model_ie_stage_approved '
                      'WHERE model_id=? AND stage_id=?',
                      (model_id, int(stage_id))).fetchone()
        return r[0] if (r and r[0] is not None) else None
    except Exception:
        return None
    finally:
        if own:
            c.close()


def model_stage_ever_approved_at(model_id, stage_id, conn=None):
    """★★C-984(規格 8-2-b-1 條 2):★這一版【曾經通過過】的那一天。

    ★口徑★逐字沿用 `model_stage_ever_approved()`(★不另立第二份判準):
      ①通過帳 `model_ie_stage_approved` 有這一版 → 那一列的 `approved_at`;
      ②`ie_review` 有一列 `status='approved'` 且 `model_stage_id` = 這一版
        → `reviewed_at`;★`reviewed_at` 是空就退回 `submitted_at`。
    ★★為什麼要第二個來源:★反審核走 `unapprove_review()` → `unlock_model()`,
      ★它會把通過帳那一列★清掉 —— ★只看①的話,★【通過後又反審核】的版本
      ★會變成【查無通過紀錄】⇒ ★徽章退回【草稿】,★而 8-2 逐字要它是【曾通過】。
    ★回 `None` = 【從來沒通過過】。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        r = c.execute('SELECT MAX(approved_at) FROM model_ie_stage_approved '
                      'WHERE model_id=? AND stage_id=?',
                      (model_id, int(stage_id))).fetchone()
        if r and r[0] is not None:
            return r[0]
        r = c.execute("SELECT reviewed_at, submitted_at FROM ie_review "
                      "WHERE model_stage_id=? AND status='approved' "
                      "ORDER BY id DESC LIMIT 1", (int(stage_id),)).fetchone()
        if r:
            return r[0] or r[1]
        return None
    except Exception:
        return None
    finally:
        if own:
            c.close()


def model_submitted_stage_id(model_id, conn=None):
    """★★C-644(裁定 1 後半,Jim 2026-08-18:「manager ★只看到 editor 送審的那一版」):
    ★這個 Model ★被送審的那一版是哪一版(★沒有就回 None)。

    ★取的是【最近一筆 review 記錄】上記的 `model_stage_id`(★C-643／M045 那一欄)——
      ★`pending` 優先(★現在正在等審的那一版);★沒有 pending 就退回【最後一筆有記版本的】
      ⇒ ★manager 通過之後要能從【已審核明細】回到同一版按反審核(幕 7-5),
        ★∴ 通過之後不能當作「沒有送審那一版」。
    ★★回 None 的情形(★一次也沒送審過)★刻意不擋:★那時候 manager 看到什麼★工單沒有寫,
      ★於是沿用既有行為(有效版本)—— ★不加工單沒寫的規則。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        hids = _model_header_ids(c, model_id)
        if not hids:
            return None
        q = ('SELECT model_stage_id FROM ie_review '
             'WHERE model_stage_id IS NOT NULL AND header_id IN (%s) '
             % ','.join('?' * len(hids)))
        r = c.execute(q + "AND status='pending' ORDER BY id DESC LIMIT 1", hids).fetchone()
        if r is None:
            r = c.execute(q + 'ORDER BY id DESC LIMIT 1', hids).fetchone()
        if r is None:
            return None
        sid = r[0]
        # ★那一版還在不在(★刪版之後不要指到一個不存在的 id)
        ok = c.execute('SELECT 1 FROM model_ie_stage WHERE id=? AND model_id=?',
                       (sid, model_id)).fetchone()
        return sid if ok else None
    except Exception:
        return None
    finally:
        if own:
            c.close()


def model_stage_approved_all(model_id, conn=None, art=None):
    """★這個 Model 每個 EOLR 各自的通過版:{eolr: stage_id}。"""
    own = conn is None
    c = conn or get_conn()
    try:
        # ★★C-1296(規格 `M1_IE\10_SPEC` **51-2c**):★`art` 這一鍵 ——
        #   ★`art=None` ⇒ ★**不帶這個條件**(★行為與 `M047` 之前★逐字相同);
        #   ★給了 ⇒ ★鎖定判斷單位 = `Model` + `ART` + `EOLR`。
        _sql = 'SELECT eolr, stage_id FROM model_ie_stage_approved WHERE model_id=?'
        _a = [model_id]
        if art is not None:
            _sql += ' AND art=?'
            _a.append(art)
        return {int(r[0]): r[1] for r in c.execute(_sql, _a)}
    except Exception:
        return {}
    finally:
        if own:
            c.close()


def _stage_cells(conn, model_id, eolr, stage_id):
    """★這一版【現在】的內容:{(zone, seq): {欄位 key: 值}}。

    ★★只收【手填欄】(★Excel 上性質是手填的那些)+ ★這個 EOLR 的實際人數:
      ★公式欄(標準時間／理論人數)是★算出來的 —— ★源頭欄改了它一定跟著改,
      ★記它等於同一件事記兩遍,★而讀的人會以為有人動了兩個地方。
    ★實際人數掛在 `model_ie_row_actual(row_id, eolr)`(C-511)⇒ ★兩版各自,★各比各的。
    """
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-830(G-79 R-2):★★這一支要**自己有一道**,★不能只靠 `get_zone_cols()` ——
    #   ★下面那一行是 `for k in (get_zone_cols(seg, z) or []):` ⇒ ★★`or []` 會把
    #   上游的 `None`(fail-loud)★吃成【這一區零欄】,★而且★不報錯。
    #   ★★那樣比原本更難看見:★逐格比對會拿到一份【只剩 actual_operators】的內容,
    #     ★而 `stage_snapshot_put()` 會把它**存成下一次的基準** ⇒ ★假基準會留在帳上。
    #   ★改之前的形狀(實測,只把 Excel 拿掉):★欄集 **26 欄 → 12 欄** ——
    #     ★少的 18 欄全部是後製六組×3;★多出來的 4 欄含 `normal_time`/`standard_time`
    #     ★兩個**公式欄**(★Excel 不在時連【公式欄要排除】那一條也一起失效)。
    #   ★★為什麼是丟例外而不是回 `{}`:★`{}` 正是它現在會回的東西之一(沒有列),
    #     ★拿它當【壞掉】的訊號★分不出【真的沒有列】與【欄清單取不到】。
    #   ★★據實記:★呼叫端 L4743 外面包著 `except Exception: pass` ⇒ ★這一丟
    #     **不會**冒到畫面上;★它擋掉的是【把假基準寫進帳】,★不是【讓人看見】。
    #     ★那一層要不要放行,★不在 R-2 的三支之內 ⇒ ★本輪沒有動它。
    # ══════════════════════════════════════════════════════════════════════════
    if not ie_excel_ok():
        raise RuntimeError(
            '規格來源(Excel)讀不到,逐格比對的欄清單無法成立,不得改用內建定義:%s'
            % ie_excel_error())
    try:
        rows = conn.execute(
            'SELECT id, segment, zone, seq FROM model_ie_process'
            ' WHERE model_id=? AND stage_id=? ORDER BY segment, zone, seq',
            (model_id, stage_id)).fetchall()
    except Exception:
        return {}
    if not rows:
        return {}
    ids = [r['id'] for r in rows]
    act = row_actual_map(conn, ids, eolr)
    # ★★Q3(Jim 2026-08-10)★具名查詢:★這裡原本是 `SELECT *` → `dict(r)`(C-631 加的)。
    #   ★真欄集改由 `PRAGMA table_info` 取一次 —— ★它取代的是原本靠 `SELECT *` 的鍵集
    #   來判「k 是不是真欄(虛擬欄要跳過)」那一件事。
    #   ★實得(C-713 probe,★量過才改):`SELECT *` 的鍵集與 `PRAGMA` 的欄集
    #   ★★67 欄逐欄相同 ⇒ ★換判準不會多挑或少挑任何一欄。
    #   ★★不用 `mip_sheet_select()`:那是【畫面那一份】具名 46 欄,★套進來會在
    #   cutting/裁斷機 ★掉 6 個 post_*_theory ★而且不會報錯(N15 那一格量過)。
    real = {c[1] for c in conn.execute('PRAGMA table_info(model_ie_process)')}
    out = {}
    for r in rows:
        seg, z, seq = r['segment'], r['zone'], r['seq']
        cols = []
        for k in (get_zone_cols(seg, z) or []):
            if str(k).startswith('post::'):
                continue
            try:
                if ie_excel_ok() and _XLS.excel_col_nature(seg, z, k) == '公式':
                    continue
            except Exception:
                pass
            if k in real:                     # ★不是真欄(虛擬欄)→ 跳過
                cols.append(k)
        cell = {}
        if cols:
            # ★一列一次撈完(★不是逐欄各查一次 —— 那是 N×M 次查詢)
            got = conn.execute(
                'SELECT %s FROM model_ie_process WHERE id=?'
                % ','.join('"%s"' % k for k in cols), (r['id'],)).fetchone()
            cell = {k: got[k] for k in cols}
        cell['actual_operators'] = act.get(r['id'])
        out['%s\x1f%s\x1f%s' % (seg, z, seq)] = cell
    return out


def _fmt_cell(v):
    """★比對與顯示用的字面值。★None ＝ 空;★整數不要印成 6.0(★人看的是「6」)。"""
    if v is None or v == '':
        return ''
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def stage_snapshot_get(model_id, eolr, stage_id, conn=None):
    """★上一次通過那一刻留下的【基準】;★沒有就回 None(★＝這一版還沒通過過)。"""
    own = conn is None
    c = conn or get_conn()
    try:
        r = c.execute('SELECT payload FROM model_ie_stage_snapshot'
                      ' WHERE model_id=? AND eolr=? AND stage_id=?',
                      (model_id, int(eolr), stage_id)).fetchone()
        return json.loads(r[0]) if r else None
    except Exception:
        return None
    finally:
        if own:
            c.close()


def stage_snapshot_put(model_id, eolr, stage_id, cells, user='', conn=None):
    """★把【現在這一版的內容】存成下一次的基準(★一版一個 EOLR 只留最新那一份)。"""
    own = conn is None
    c = conn or get_conn()
    try:
        c.execute(
            'INSERT INTO model_ie_stage_snapshot(model_id,eolr,stage_id,payload,'
            "taken_by,taken_at) VALUES(?,?,?,?,?,datetime('now'))"
            ' ON CONFLICT(model_id,eolr,stage_id) DO UPDATE SET payload=excluded.payload,'
            " taken_by=excluded.taken_by, taken_at=datetime('now')",
            (model_id, int(eolr), stage_id, json.dumps(cells, ensure_ascii=False), user or ''))
        if own:
            c.commit()
        return True
    except Exception:
        return False
    finally:
        if own:
            c.close()


def stage_cells_diff(old, new):
    """★逐格比對 → [{zone, seq, field_key, old, new}]。

    ★★只比【兩版都有的那一列】的格 —— ★工單 7-11 逐字要的是「改了哪些欄位」。
      ★新增／刪除【整列】★本輪不記:★工單沒寫,★不自行擴充(★不加 Jim 沒說的東西)。
      ★★這一句是【已知界線】,不是漏掉 —— 下一棒要加要先問 Jim。
    """
    out = []
    for key in sorted(set(old or {}) & set(new or {})):
        o, n = (old or {}).get(key) or {}, (new or {}).get(key) or {}
        seg, zone, seq = key.split('\x1f')
        for k in sorted(set(o) | set(n)):
            ov, nv = _fmt_cell(o.get(k)), _fmt_cell(n.get(k))
            if ov != nv:
                out.append({'segment': seg, 'zone': zone, 'seq': seq,
                            'field_key': k, 'old': ov, 'new': nv})
    return out


def _diff_field_label(segment, zone, key):
    """★欄位名 = ★Jim 在 Excel 上打的那個字(★使用者看到什麼,記錄就寫什麼)。"""
    try:
        if ie_excel_ok():
            lab = _XLS.excel_col_label(segment, zone, key)
            if lab:
                return lab
    except Exception:
        pass
    return {'actual_operators': '實際人數', 'layers_per_cut': '層數',
            'qty_per_pair': '片數', 'cut_per_hour': '標準刀數',
            'interlock_cut': '連刀', 'normal_time': '正常時間',
            'allowance_pct': '寬放率', 'standard_time': '標準時間'}.get(key, key)


def review_cell_diffs(review_ids=None, conn=None):
    """★審核歷史要顯示的逐格差異:{review_id: [列…]}。"""
    own = conn is None
    c = conn or get_conn()
    try:
        q = ('SELECT review_id, zone, seq, field_label, old_value, new_value'
             ' FROM ie_review_cell_diff')
        args = []
        if review_ids:
            q += ' WHERE review_id IN (%s)' % ','.join('?' * len(review_ids))
            args = list(review_ids)
        q += ' ORDER BY id'
        out = {}
        for r in c.execute(q, args):
            out.setdefault(r[0], []).append(
                {'zone': r[1], 'seq': r[2], 'field': r[3], 'old': r[4], 'new': r[5]})
        return out
    except Exception:
        return {}
    finally:
        if own:
            c.close()


def model_stage_unapprove(model_id, eolr, conn=None, art=None):
    """★把這個 EOLR 的通過版收回(解鎖)。"""
    own = conn is None
    c = conn or get_conn()
    try:
        # ★★C-1296(規格 `M1_IE\10_SPEC` **51-2c**):★`art` 這一鍵 ——
        #   ★`art=None` ⇒ ★**不帶這個條件**(★行為與 `M047` 之前★逐字相同);
        #   ★給了 ⇒ ★鎖定判斷單位 = `Model` + `ART` + `EOLR`。
        _sql = 'DELETE FROM model_ie_stage_approved WHERE model_id=? AND eolr=?'
        _a = [model_id, int(eolr)]
        if art is not None:
            _sql += ' AND art=?'
            _a.append(art)
        c.execute(_sql, _a)
        if own:
            c.commit()
        return True
    except Exception:
        return False
    finally:
        if own:
            c.close()


def lock_model(model_id, user='', note='', eolr=None, stage_id=None, art=None):
    """把整個 Model 鎖成 trusted source（manager 專屬；R11 動線的「鎖定」那一步）。

    ★不重造：逐 header 走既有的 `set_stage_approved()`（它同時寫 `lock_history` 留痕）。
      該 header 若還沒有任何 stage（Model 版 IE 的常態 —— IE 在 `model_ie_process`，
      `ie_stage` 只當版本錨點），就用既有的 `create_ie_stage()` 先建一個錨點再鎖。

    ★★C-647:★`eolr` 可以是【一個】(編輯頁那顆鈕:畫面上就停在某一個 EOLR)
      ★也可以是【一串】(審核頁「確認通過」:manager 那一頁沒有 EOLR 這個維度 ⇒
      ★把這個 Model 真的存在的每一版都設成通過版)。
      ★★只有【每個 EOLR 各一份】的那半段跟著跑一輪 —— ★逐 header 的鎖定、
      ★收 pending、抓 `_rids` ★都與 EOLR 無關,★跑一次即可
      (★跑兩次會多寫一份 `lock_history`,★而那是「鎖了兩次」的意思,不是實情)。
      ★★`_rids` 在 `_close_pending_reviews` ★之前抓一次、給每一版共用:
      ★收掉之後那幾筆就不是 pending 了,★第二版再抓會抓到空的 ⇒ 逐格差異會漏掉那一版。
    """
    _eolrs = ([] if eolr is None else
              [int(x) for x in eolr] if isinstance(eolr, (list, tuple, set))
              else [int(eolr)])
    conn = get_conn()
    try:
        hids = _model_header_ids(conn, model_id)
    finally:
        conn.close()
    if not hids:
        return {'ok': False, 'error': '這個 Model 底下還沒有 ART／IE 表，沒有東西可鎖'}
    locked, errs = [], []
    for hid in hids:
        conn = get_conn()
        try:
            row = conn.execute(
                'SELECT id FROM ie_stage WHERE header_id=? ORDER BY id LIMIT 1',
                (hid,)).fetchone()
            sid = row['id'] if row else None
        finally:
            conn.close()
        if sid is None:
            cr = create_ie_stage(hid, '鎖定版')
            sid = cr.get('stage_id') or cr.get('id')
            if not cr.get('ok') or not sid:
                errs.append((hid, cr.get('error') or '建版本錨點失敗'))
                continue
        r = set_stage_approved(sid, hid, set_by=user, note=note or 'R11 鎖定動線')
        (locked if r.get('ok') else errs).append(hid if r.get('ok') else (hid, r.get('error')))
    if errs:
        return {'ok': False, 'error': '部分 header 鎖定失敗：%s' % errs,
                'locked': locked}
    # ★★05 部二節 #9：「待審 →**通過 → 設為鎖定版**→ 已通過」是**同一個轉移**。
    #   修這一批之前，鎖定只動 `ie_stage.is_approved`，**`ie_review` 那一筆留在 pending**
    #   —— 兩份狀態各走各的。A5 把「待審＝凍結」接上寫入端之後，這個裂縫立刻變成真缺陷：
    #   送審 → 鎖定 → 解鎖之後，`ie_review` 還是 pending ⇒ **解了鎖照樣改不動**，
    #   而畫面說的是「已解鎖」（`test_r11_lock_flow` ⑥-b/⑥-c 當場判紅，實得）。
    #   ∴ 鎖定 ＝ 通過：把還掛著的 pending 一起結掉。
    # ★★C-631(7-11):★【通過】這一刻是唯一能算逐格差異的時點 ——
    #   ★基準 = 上次通過時留的那一份快照(★＝下拉框裡綠字那一版的內容)。
    #   ★要先把【這一次通過的是哪幾筆送審記錄】抓下來:
    #     `_close_pending_reviews()` 一跑,那幾筆就不是 pending 了,★事後認不出來。
    _rids = []
    if _eolrs:
        _c = get_conn()
        try:
            _hids = _model_header_ids(_c, model_id)
            if _hids:
                _rids = [r[0] for r in _c.execute(
                    "SELECT id FROM ie_review WHERE status='pending' AND header_id IN (%s)"
                    % ','.join('?' * len(_hids)), _hids)]
        except Exception:
            _rids = []
        finally:
            _c.close()
    _close_pending_reviews(model_id, user, 'approved')
    # ★★C-513(S6-3):★同時記下「★這個 EOLR 的通過版是哪一版」——
    #   ★下拉框的綠色字體讀的就是它;★UNIQUE(model_id,eolr) 保證只有一個。
    _appr = None
    # ★★C-831(G-79 R-3 ②):★下面那一段原本是 `except Exception: pass` ——
    #   ★C-830 讓 `_stage_cells()` 在 Excel 讀不到時丟 `RuntimeError`
    #     (★不再安靜換成內建欄位定義),★★而那個例外★就是被這裡吃掉的:
    #     ★逐格差異沒算、★新基準沒寫,★★而回給畫面的東西★一個字都沒提
    #     ⇒ 【有人看得見】這一半 = 0(★C-830 實測、★C-831 重量過)。
    #   ★★∴ 不吞:★收集起來,★隨回應帶回去。
    #   ★★而【准不准過】★一個字都沒改 —— `model_stage_approve()` 在那個 `try`
    #     之外,★C-830 四格實測都 `ok:true`;★★這一段管的是【帳】,★不是【閘】。
    _snap_errs = []
    for _e in _eolrs:
        _sid = stage_id
        if not _sid:
            _c = get_conn()
            try:
                _sid = _model_active_stage(_c, model_id)
            finally:
                _c.close()
        if _sid:
            # ★★C-631:★比對 → 記錄 → 換基準,★三件在同一個時點做完。
            #   ★順序不能換:★先比(拿舊基準)★再換(存新基準)——
            #     ★反過來的話新舊變成同一份,★差異永遠是 0,★而且不會報錯。
            _c = get_conn()
            try:
                _prev = stage_snapshot_get(model_id, _e, _sid, conn=_c)
                _cur = _stage_cells(_c, model_id, _e, _sid)
                # ★★上一次通過的【不是同一版】(例:上次 V1、這次 V2)⇒ `_prev` 是 None
                #   ⇒ ★不記逐格差異,★只記「這一版何時通過」(★工單 S12 情況②／7-12)。
                _diffs = stage_cells_diff(_prev, _cur) if _prev is not None else []
                for _rid in (_rids or []):
                    for _df in _diffs:
                        _c.execute(
                            'INSERT INTO ie_review_cell_diff(review_id,model_id,eolr,'
                            'stage_id,zone,seq,field_key,field_label,old_value,new_value,'
                            "created_at) VALUES(?,?,?,?,?,?,?,?,?,?,datetime('now'))",
                            (_rid, model_id, int(_e), _sid, _df['zone'], _df['seq'],
                             _df['field_key'],
                             _diff_field_label(_df['segment'], _df['zone'], _df['field_key']),
                             _df['old'], _df['new']))
                _c.commit()
                stage_snapshot_put(model_id, _e, _sid, _cur, user, conn=_c)
                _c.commit()
            except Exception as _ex:      # ★★C-831:★不再 `pass`(理由見上面)
                _snap_errs.append({'eolr': int(_e), 'stage_id': _sid,
                                   'error': '%s: %s' % (type(_ex).__name__, _ex)})
            finally:
                _c.close()
            # ★★C-1296(規格 **51-2c**):★`art` 往下傳(★不給 ⇒ 空字串,行為不變)。
            _appr = model_stage_approve(model_id, _e, _sid, user, art=art or '')
    _ret = {'ok': True, 'model_id': model_id, 'locked_header_ids': locked,
            'count': len(locked), 'approved': _appr, 'approved_eolrs': _eolrs}
    # ★★C-831(G-79 R-3 ②):★通過了,★而【逐格差異 + 下一次的基準】沒有寫成
    #   ⇒ ★★要說出來。★`ok` 仍是 True(★通過本身成立),
    #   ★而回應裡★必須有一格看得見的話。
    #   ★兩個代碼分開:★規格來源讀不到是一件事(★有人能處理),
    #     ★其他例外是另一件(★要帶原因)。
    #   ★★C-832(收尾 L-5):C-831 還另外帶了一格 `notice`(中文原句),
    #     理由是【`review_queue.html` 沒有語言表】。★而那一句與語言表的
    #     zh 欄逐字相同 ＝ 同一句話兩份權威表述(D-42:第二份必然先過期)。
    #   ★★C-832 把那一頁接上語言表 ⇒ ★這裡**不再產 `notice`**：
    #     ★後端只負責【是哪一件】(`error_key` + `error_args`),
    #     ★【要怎麼講】一律在 `atlas_i18n.js` 那一份。
    if _snap_errs:
        _ret['snapshot_errors'] = _snap_errs
        if not ie_excel_ok():
            _ret['spec_error'] = ie_excel_error()
            _ret['error_key'] = 'err.spec.snapshot'
        else:
            _ret['error_key'] = 'err.snapshot.failed'
            _ret['error_args'] = {'why': _snap_errs[0]['error']}
    return _ret


def _close_pending_reviews(model_id, user='', to='approved'):
    """把這個 Model 底下**還掛著 pending** 的送審記錄一起結掉。回結掉的筆數。

    ★只動 `pending`：已 approved／rejected／withdrawn 的是歷史，改它等於改帳。
    ★`ie_review` 表不在（舊庫）→ 什麼都不做（與 `_model_pending_error` 同一個方向）。
    """
    conn = get_conn()
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                            "AND name='ie_review'").fetchone():
            return 0
        hids = _model_header_ids(conn, model_id)
        if not hids:
            return 0
        cur = conn.execute(
            "UPDATE ie_review SET status=?, reviewed_by=?, reviewed_at=datetime('now')"
            " WHERE status='pending' AND header_id IN (%s)" % ','.join('?' * len(hids)),
            [to, user or ''] + hids)
        conn.commit()
        return cur.rowcount
    except Exception:
        return 0
    finally:
        conn.close()


def unlock_model(model_id, user='', eolr=None, art=None):
    """解鎖整個 Model（manager 專屬）。逐 header 走既有的 `unlock_stage()`。"""
    conn = get_conn()
    try:
        hids = _model_header_ids(conn, model_id)
    finally:
        conn.close()
    if not hids:
        return {'ok': False, 'error': '這個 Model 底下還沒有 ART／IE 表'}
    done, errs = [], []
    for hid in hids:
        r = unlock_stage(hid, user)
        (done if r.get('ok') else errs).append(hid)
    if errs:
        return {'ok': False, 'error': '部分 header 解鎖失敗：%s' % errs, 'unlocked': done}
    # ★05 部二節 #11：解鎖 → **草稿**。草稿 ＝ 改得動 —— ∴ 解鎖必須把還掛著的 pending
    #   一起收掉，否則畫面說「已解鎖」而寫入端還被待審凍結擋著（改不動且看不出為什麼）。
    #   收成 `withdrawn` 不是 `approved`：解鎖是**把通過收回**，不是又通過一次。
    _close_pending_reviews(model_id, user, 'withdrawn')
    # ★★C-513:★解鎖 = 把【這個 EOLR】的通過版收回;★沒指定 EOLR 就全部收回。
    if eolr is not None:
        # ★★C-1296(規格 **51-2c**):★`art` 往下傳(★`None` ⇒ 不帶,行為不變)。
        model_stage_unapprove(model_id, eolr, art=art)
    else:
        _c = get_conn()
        try:
            _sql = 'DELETE FROM model_ie_stage_approved WHERE model_id=?'
            _a = [model_id]
            if art is not None:
                _sql += ' AND art=?'
                _a.append(art)
            _c.execute(_sql, _a)
            _c.commit()
        except Exception:
            pass
        finally:
            _c.close()
    return {'ok': True, 'model_id': model_id, 'unlocked_header_ids': done,
            'count': len(done)}


# ★F-059／F-076：EOLR 60 與 120 ＝ **同一份 IE 的兩種佈線**，
#   「兩份**除了實際人數之外其餘完全相同**」（F-059 原文，地基）。
#   ∴ 源頭欄只准填一次；只有**實際人數**那一組各配各的。
EOLR_PAIR = {60: 120, 120: 60}

# ══════════════════════════════════════════════════════════════════════════════
# ★★C-511(ORDERS_20260818_1200 S0,Jim 2026-08-18)：★EOLR 兩版【同源】。
#
#   ★★先前的形狀:一道工序在 60 版與 120 版是★兩列(`eolr` 是列的一部分),
#     ★靠 `_sync_sibling_eolr()` 把源頭欄同步過去。
#     ★Jim 逐字否掉這個做法:「★同步漏一次就永遠不一樣,★而且不會報錯」。
#   ★★現在的形狀:★一道工序【一列】,★`eolr = CANON_EOLR(0)` ＝「這一列是源頭,
#     ★不屬於任何一版」⇒ ★源頭欄★結構上不可能兩版不一樣。
#   ★隨版本走的只有兩種值:
#       ★實際人數        `model_ie_row_actual(row_id, eolr)`
#       ★post 實際人數   `model_ie_post_actual(row_id, post_op_id, eolr)`
#   ★理論人數 ★算出來、不落庫(TT = 3600 / 該版 EOLR)。
# ══════════════════════════════════════════════════════════════════════════════
CANON_EOLR = 0


def row_actual_map(conn, row_ids, eolr):
    """一批列在【這一版】的實際人數:{row_id: 實際人數}。★一次查完,不是 N+1。"""
    if not row_ids:
        return {}
    try:
        q = ('SELECT row_id, actual_operators FROM model_ie_row_actual '
             'WHERE eolr=? AND row_id IN (%s)' % ','.join('?' * len(row_ids)))
        return {r[0]: r[1] for r in conn.execute(q, [int(eolr)] + list(row_ids))}
    except Exception:
        return {}                      # 表還沒建 ＝ 還沒 migrate


def row_actual_set(conn, row_id, eolr, value, user=''):
    """寫這一列在【這一版】的實際人數。"""
    conn.execute(
        'INSERT INTO model_ie_row_actual(row_id,eolr,actual_operators,updated_by,updated_at)'
        " VALUES(?,?,?,?,datetime('now'))"
        ' ON CONFLICT(row_id,eolr) DO UPDATE SET actual_operators=excluded.actual_operators,'
        " updated_by=excluded.updated_by, updated_at=datetime('now')",
        (int(row_id), int(eolr), value, user or ''))


def post_actual_map(conn, row_ids, eolr):
    """一批列在【這一版】的 post 實際人數:{row_id: {post_op_id: act, legacy_key: act}}。"""
    if not row_ids:
        return {}
    try:
        q = ('SELECT row_id, post_op_id, legacy_key, act FROM model_ie_post_actual '
             'WHERE eolr=? AND row_id IN (%s)' % ','.join('?' * len(row_ids)))
        out = {}
        for r in conn.execute(q, [int(eolr)] + list(row_ids)):
            k = r[1] if r[1] else (r[2] or '')
            out.setdefault(r[0], {})[k] = r[3]
        return out
    except Exception:
        return {}


def post_actual_set(conn, row_id, eolr, act, post_op_id=None, legacy_key='', user=''):
    """★★C-895(10_SPEC 第 34 部):`post_op_id` ★一律不得寫進 `NULL`。

    ★理由:本表的 `UNIQUE(row_id,post_op_id,legacy_key,eolr)` 裡 `post_op_id` 可空,
      ★而 SQL 裡 `NULL` ≠ `NULL` ⇒ ★只要它是 NULL,★那個 UNIQUE ★永遠撞不上
      ⇒ ★下面那句 `ON CONFLICT … DO UPDATE` ★永遠不觸發
      ⇒ ★★每存一次就 INSERT 一列全新的(★實得:同一格疊到 48 份、1,440 列冗餘)。
    ★★∴ 呼叫端仍可以傳 `None`(★舊六組 post 本來就沒有長表 id),★而落庫一律折成 `0`。
      ★`0` 是 falsy ⇒ 讀取端 `k = r[1] if r[1] else (r[2] or '')` ★走的仍是 legacy_key 那條,
      ★行為逐字不變;★而真的 `post_op_id` 是 AUTOINCREMENT 正整數 ⇒ ★不可能撞號。
    ★另有結構閂:`M046` 給本表掛了 `CHECK (post_op_id IS NOT NULL)` ——
      ★這一行要是哪天被改回去寫 NULL,★★資料庫會當場擋下來,★不會再安靜地長。
    """
    conn.execute(
        'INSERT INTO model_ie_post_actual'
        '(row_id,post_op_id,legacy_key,eolr,act,updated_by,updated_at)'
        " VALUES(?,?,?,?,?,?,datetime('now'))"
        ' ON CONFLICT(row_id,post_op_id,legacy_key,eolr) DO UPDATE SET act=excluded.act,'
        " updated_by=excluded.updated_by, updated_at=datetime('now')",
        (int(row_id), int(post_op_id or 0), legacy_key or '', int(eolr), act, user or ''))


def model_eolr_versions(conn, model_id, stage_id=None):
    """★這個 Model 目前【真的存在】哪幾個 EOLR 版本(★由操作員存出來的,BT-16)。"""
    try:
        q = ('SELECT DISTINCT a.eolr FROM model_ie_row_actual a '
             'JOIN model_ie_process p ON p.id=a.row_id WHERE p.model_id=?')
        args = [model_id]
        if stage_id:
            q += ' AND p.stage_id=?'
            args.append(stage_id)
        return sorted(int(r[0]) for r in conn.execute(q, args))
    except Exception:
        return []
# 這些是「各配一組」的欄（F-076：兩種佈線各配一組實際人數）——同步時**不碰**
ACTUAL_ONLY_COLS = (
    'actual_operators',
    'post_marking_actual', 'post_skiving_actual', 'post_attach_actual',
    'post_edge_actual', 'post_heat_actual', 'post_polish_actual',
)


# ── ★G2-3：Model 路的「當前有效版本」（M038 之後每一列都屬於某一版）───────────
#
# ★口徑**與 header 路的 `_effective_stage_id()` 對齊**（D-42：同一個問題不得有兩種答案）：
#     指定了 → 用指定的；否則 → 鎖定版(is_approved=1)；再否則 → 最新版(id 最大)。
#   為什麼鎖定版排在最新版前面：鎖定版是下游編制表的取數來源（trusted source）。
#   若照「一律最新」，editor 一按另存（新版是草稿），下游當場改吃**沒人審過的草稿** ——
#   而且畫面不會有任何提示。header 路 2026-08 已經是這個口徑，兩條路不同步就是下一個坑。
SCRATCH_PREFIX = '~scratch~'      # ★2026-10-07 修正單 7a:鎖定版上用工具(合併/匯入/+工序組…)時的【暫存版】——
                                  #   工具照常動作,但寫在暫存版上;按「另存新版」才改名成正式草稿,不按就丟掉。鎖定版一個字不動。


def _model_active_stage(conn, model_id, stage_id=None):
    """回有效版本的 id；**指定了但那一版不屬於這個 Model → 回 None**（不退而求其次）。

    ★指定錯了就回 None、由呼叫端擋下，不是安靜地改用別版：
      「我以為在改 A 版，其實寫進了 B 版」是這整支功能最貴的失敗形狀。
    """
    if stage_id:
        r = conn.execute('SELECT id FROM model_ie_stage WHERE id=? AND model_id=?',
                         (stage_id, model_id)).fetchone()
        return r[0] if r else None
    r = conn.execute('SELECT id FROM model_ie_stage WHERE model_id=? '
                     "AND stage_name NOT LIKE '~scratch~%' "
                     'ORDER BY COALESCE(is_approved,0) DESC, id DESC LIMIT 1',
                     (model_id,)).fetchone()
    return r[0] if r else None


def _model_eff_stage_clause(a='model_ie_process'):
    """聚合查詢用的相關子查詢：把 `model_ie_process` 限制在**該列自己那個 Model** 的有效版本。

    ★**沒有這一條會怎樣**（不是理論風險，是 G2-2 直接造出來的形狀）：
      另存一版 ＝ `model_ie_process` 從 N 列變 2N 列。`list_ie_models()` 是
      **整張表一次撈**再分組加總的 → 列表頁每一個 MP 當場**翻倍**。
      而翻倍是安靜的：沒有錯誤、沒有紅字，只是每個數字都變兩倍。
    ★用相關子查詢（不是先查一次再帶參數）：一次查詢裡有很多個 model_id，
      每一列要各自對到**自己 Model** 的有效版本。
    """
    return (f"{a}.stage_id = (SELECT s.id FROM model_ie_stage s "
            f"WHERE s.model_id = {a}.model_id AND s.stage_name NOT LIKE '~scratch~%' "
            f"ORDER BY COALESCE(s.is_approved,0) DESC, s.id DESC LIMIT 1)")


def _model_ensure_stage(conn, model_id, user=''):
    """**寫入路**用：取有效版本；一版都沒有就當場建「初版」。**在呼叫端的交易裡做。**

    ★為什麼非有這支不可：M038 給 `model_ie_process.stage_id` 釘了
      `CHECK (stage_id IS NOT NULL)` —— 一個**還沒有任何版本**的 Model
      （新建的 Model 就是這樣）第一次寫入時沒有 stage 可掛，寫入會**當場失敗**。
      這支等於把 M038 對既有資料做的回填（每個 model 建一個「初版」）
      延伸到「未來才出現的 Model」上，口徑一致。
    """
    sid = _model_active_stage(conn, model_id)
    if sid:
        return sid
    conn.execute('INSERT INTO model_ie_stage (model_id, stage_name, is_approved, created_by) '
                 "VALUES (?, '初版', 0, ?)", (model_id, user or 'system:G2-3'))
    return conn.execute('SELECT last_insert_rowid()').fetchone()[0]


def _model_stage_or_error(conn, model_id, stage_id, user=''):
    """寫入路的版本解析：帶了就驗、沒帶就取（必要時建）。回 `(sid, err)`。"""
    if stage_id:
        sid = _model_active_stage(conn, model_id, stage_id)
        if not sid:
            return None, {'ok': False,
                          'error': '指定的版本不存在，或不屬於這個 Model（實得 stage_id=%r）'
                                   % (stage_id,),
                          'error_key': 'err.stage.notfound',
                          'error_args': {'stage_id': stage_id}}
        return sid, None
    return _model_ensure_stage(conn, model_id, user), None


def _sync_sibling_eolr(conn, model_id, eolr, segment, zone, seq, user='', stage_id=None):
    """★★C-511(2026-08-18):★這一支已經【沒有事情可做】,★回 0。

    ★★為什麼留著空殼而不刪掉:★它的呼叫點與這一段歷史★要留給下一棒看得見 ——
      ★先前的做法是「兩版各存一份源頭欄,★存檔時同步過去」,
      ★Jim 2026-08-18 逐字否決:「★同步漏一次就永遠不一樣,★而且不會報錯」。
      ⇒ ★改成【源頭欄只存一份】(`eolr = CANON_EOLR`)之後,★根本沒有第二份要同步。
    ★★紅向:★把源頭欄改回兩版各存一份 → ★改一版另一版不變 → ★必紅。
    """
    return 0


def _sync_sibling_eolr_obsolete(conn, model_id, eolr, segment, zone, seq, user='',
                                stage_id=None):
    """（★已停用,原文留存）把這一道的**源頭欄**同步到另一個 EOLR 的同一道（F-059）。

    ★為什麼要有這支（實得，非推論）：先前 `model_ie_process` 的鍵含 eolr，
      而 `upsert_model_ie_row()` 只寫被指定的那個 eolr → 在 60 填完，**120 是空的**。
      實測：60 填 1 列源頭欄後，`get_model_ie_sheet(m,120,'stitching')` 回 **0 筆**。
      後果不是「少一個功能」，是**員工每一道要填兩次源頭欄**，
      而且兩邊一旦填得不一樣，下游沒有任何地方看得出來是哪一邊對。

    ★同步的是**源頭欄**，不是全部：`actual_operators` 與 `post_*_act` 一律不碰
      （F-076：兩種佈線各配一組實際人數）。
    ★~~對側不存在該道 → 建一列~~ **★C-100（2026-08-15，J-10）此句已失效**：
      Jim 裁定「EOLR 版本由操作員存檔時選擇」⇒ 對側不存在時**直接回 0,不建列**。
      F-059 講的是兩版【之間的關係】,不是「兩版都必須存在」的義務。
    ★**G2-3：同步限定在同一版之內。** 不限的話，在新版改一格會把值同步到
      **舊版的 120**（舊版的那一列同樣符合 model/eolr/seg/zone/seq）——
      「改新版不動舊版」當場破功，而且只有切 EOLR 才看得出來。
      `stage_id` 由呼叫端（`_ie_row_write`）給；`None` 代表沒有版本可掛，直接不同步。
    """
    other = EOLR_PAIR.get(int(eolr))
    if other is None:
        return 0
    if not stage_id:
        return 0
    cols = [r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')]
    KEYS = ('id', 'model_id', 'eolr', 'segment', 'zone', 'seq',
            'stage_id', 'updated_by', 'updated_at')
    src_cols = [c for c in cols if c not in KEYS and c not in ACTUAL_ONLY_COLS]
    row = conn.execute(
        'SELECT %s FROM model_ie_process WHERE model_id=? AND eolr=? '
        'AND segment=? AND zone=? AND seq=? AND stage_id=?'
        % ','.join('"%s"' % c for c in src_cols),
        (model_id, int(eolr), segment, zone, int(seq), stage_id)).fetchone()
    if row is None:
        return 0
    vals = [row[c] for c in src_cols]
    tgt = conn.execute(
        'SELECT id FROM model_ie_process WHERE model_id=? AND eolr=? '
        'AND segment=? AND zone=? AND seq=? AND stage_id=?',
        (model_id, other, segment, zone, int(seq), stage_id)).fetchone()
    if tgt:
        conn.execute(
            'UPDATE model_ie_process SET %s, updated_by=?, updated_at=datetime(\'now\') '
            'WHERE id=?' % ','.join('"%s"=?' % c for c in src_cols),
            vals + [user or '', tgt['id']])
    else:
        # ★★C-100（2026-08-15，J-10 結案）：**對側不存在時,不再建一列。**
        #
        #   Jim 2026-08-15 逐字：「取決在操作員。操作員選擇存檔時,可以選擇存 eolr=60,
        #   也可以是 eolr=120。所以只要抓 manager 核准的所有 IE 表,列出就 OK。」
        #   ⇒ ★**版本存在與否 = 操作員的選擇**,不是系統補出來的。
        #
        #   ★F-059 沒有被推翻,是被【補上前提】:
        #     F-059 講的是「兩份【之間】的關係:除實際人數外其餘完全相同」,
        #     ★它從來沒說「兩份必須都存在」。★系統先前把【關係】讀成了【義務】。
        #   ∴ 這一支保留 UPDATE 分支(兩版都在時維持源頭欄一致 = F-059 的關係),
        #     ★只拿掉 INSERT 分支(不再替操作員決定要有幾版)。
        #
        #   ★原本這裡的 INSERT 註解寫「對側不存在該道 → 建一列(結構要一致,
        #     否則『除實際人數外完全相同』就不成立)」——★那句推理本身是對的,
        #     但它的前提是「兩版都該存在」,而那個前提現在被 Jim 否掉了。
        return 0
    # ★★C-052 之三（2026-08-15，S3 第四趟實得）：**動態 post 的 `std` 也是源頭欄,也要同步。**
    #
    #   舊六組的 std 是 `model_ie_process` 上的**欄**（`post_marking_std`…）
    #   ⇒ 上面那一段 `src_cols` 天然涵蓋它們，F-059 成立。
    #   ★但 D-4 之後,**動態組的值住在長表** `model_ie_post_value`（鍵是 `row_id`），
    #     而兩個 EOLR 是**兩列不同的 row_id** ⇒ 同步整個漏掉那一半。
    #   實得（S3 第四趟 3-1）：兩版逐格比對，源頭欄不同的有 2 處 ——
    #     `cutting/裁斷機/1 ps-op1：120=120 60=`、`ps-op2：120=80 60=`
    #     ⇒ 在 120 版填的第 7、第 8 組,切到 60 版是**空的**。
    #   ★這個缺口先前看不到,是因為**動態組從來沒有值**（沒有入口建得出來）——
    #     C-052 把入口補上,它才第一次現形。★同 11_ 第 25 次:沒走到過的路等於沒寫過。
    #
    #   ★同步 `std` **不同步 `act`**：與上面 `ACTUAL_ONLY_COLS` 同一條紀律
    #     （F-076：兩種佈線各配一組實際人數）。∴ 對側已有的 `act` 一律保留。
    #   ★★實作放在 `_sync_post_values_to_sibling()`，由 `_ie_row_write()`
    #     在**寫完 post_values 之後**呼叫 —— 見該函式的順序註解。
    _sync_post_values_to_sibling(conn, model_id, eolr, segment, zone, seq, user, stage_id)
    return 1


def _sync_post_values_to_sibling(conn, model_id, eolr, segment, zone, seq,
                                 user='', stage_id=None):
    """把這一道的**動態 post `std`** 同步到另一個 EOLR 的同一道（F-059）。

    ★★C-052 之三（2026-08-15，S3 第四／第五趟實得）：**這一半先前整個漏掉。**
      舊六組的 std 是 `model_ie_process` 上的**欄** ⇒ `_sync_sibling_eolr()` 的
      `src_cols` 天然涵蓋，F-059 成立。
      而 D-4 之後動態組的值住在長表 `model_ie_post_value`（鍵是 `row_id`），
      兩個 EOLR 是**兩列不同的 row_id** ⇒ 同步整個漏掉那一半。

    ★實得的擴大過程（值得留著看）：
        第四趟  不同的 **2 處**（只有新加的 op1／op2）
        第五趟  不同的 **7 處** —— C-052 之二 把舊六組也種進長表之後，
                它們就從「欄」變成「長表的列」，★**一起掉進同一個破口**。
        ⇒ 修一個缺口會讓另一個缺口變大，如果那兩個缺口共用同一條沒補的路。

    ★★**呼叫時機**：必須在 `_ie_row_write()` 把 `post_values` 寫完**之後**。
      放在 `_sync_sibling_eolr()` 裡面會在寫入**之前**執行 —— 同步到的是舊值，
      而畫面看起來完全正常（本輪第一版就是這樣寫的，跑一趟才看出來）。

    ★只同步 `std` 不同步 `act`（F-076：兩種佈線各配一組實際人數）。
    ★表不存在（尚未 migrate）＝ 舊庫，不是故障 → 靜默略過。
    """
    other = EOLR_PAIR.get(int(eolr))
    if other is None or not stage_id:
        return 0
    try:
        q = ('SELECT id FROM model_ie_process WHERE model_id=? AND eolr=? '
             'AND segment=? AND zone=? AND seq=? AND stage_id=?')
        src = conn.execute(q, (model_id, int(eolr), segment, zone,
                               int(seq), stage_id)).fetchone()
        tgt = conn.execute(q, (model_id, other, segment, zone,
                               int(seq), stage_id)).fetchone()
        if not (src and tgt):
            return 0
        n = 0
        for pv in conn.execute(
                'SELECT post_op_id, std FROM model_ie_post_value WHERE row_id=?',
                (src['id'],)).fetchall():
            conn.execute(
                'INSERT INTO model_ie_post_value(row_id,post_op_id,std,act,'
                "updated_by,updated_at) VALUES(?,?,?,NULL,?,datetime('now'))"
                ' ON CONFLICT(row_id,post_op_id) DO UPDATE SET'
                " std=excluded.std, updated_by=excluded.updated_by,"
                " updated_at=datetime('now')",
                (tgt['id'], pv['post_op_id'], pv['std'], user or ''))
            n += 1
        return n
    except Exception:
        return 0


def upsert_model_ie_row(model_id, eolr, segment, zone, seq,
                        part_name=None, mat_cat=None, standard_time=None,
                        normal_time=None, allowance_pct=None, actual_operators=None,
                        extra=None, user='', base_row_version=None, stage_id=None):
    """設「某 Model 某 EOLR 某段某分區某道」的**源頭欄**。

    源頭欄（可寫）：`normal_time`（正常時間）／`allowance_pct`（寬放%）／
                    `standard_time`（直接填標時的舊路徑）／`actual_operators`（**實際人數，人工判斷**）。
    ★**衍生欄沒有參數**：標時（由正常時間×寬放算的那個）／生産目標／理論人數
      一律讀取時算，不接受寫入——存了就會有人去改它。
    ★`actual_operators` **刻意可寫**：它是人工判斷欄，不是公式鎖死的。
      鎖死它才是錯的（本批突變測試會驗這件事）。
    """
    try:
        e, seg, z, vals, pvals = _ie_row_prepare(eolr, segment, zone, standard_time, normal_time,
                                                 allowance_pct, actual_operators, extra)
    except ValueError as ex:
        return {'ok': False, 'error': str(ex)}
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在'}
        # ★R11（S1）：**鎖定版擋在後端**，不是靠前端灰底。
        #   實測（`test_r11_lock_flow.py`，修復前實得）：鎖定後 editor 繞過前端直打
        #   `PUT /api/model/<id>/ie_row` → **HTTP 200 且真的寫進去**（2.0 → 999.0）。
        #   鎖定版是下游編制表的取數來源（trusted source）——鎖不住，下游每個數字都不算數。
        _lk = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _lk:
            return _lk
        # ★G2-3：先把「寫到哪一版」定下來。帶了就驗（不屬於這個 Model → 擋），
        #   沒帶就取有效版本（一版都沒有 → 建初版，見 `_model_ensure_stage`）。
        sid, serr = _model_stage_or_error(conn, model_id, stage_id, user)
        if serr:
            return serr
        bad = _ie_row_write(conn, model_id, e, seg, z, seq, part_name, mat_cat, vals, user,
                            base_row_version=base_row_version, post_values=pvals,
                            stage_id=sid)
        if bad:
            conn.rollback()
            return bad
        conn.commit()
        # ★★回讀要**整列 ＋ 帶分區**，否則衍生欄一律 None（本輪實得的真缺口）：
        #   先前只 SELECT 四個欄、且 `ie_row_derive()` **沒帶 segment/zone** →
        #   走的是針車那條「正常時間×寬放」，而裁斷機根本沒有 normal_time
        #   → 存好之後回應裡的 `standard_time_calc`／`theory_operators` 全是 `None`。
        #   庫裡的值是對的（下一次 GET 就看得到 36），**只有這個回應在說謊** ——
        #   呼叫端若信它，畫面存完會閃一下「—」。同 F-022／C-007c Q5 的形狀。
        # ★Q3：具名。這一行的結果會整列灌進回應（下面的 `out.update`），
        #   `SELECT *` 等於「schema 加什麼欄，API 回應就多什麼欄」——
        #   呼叫端看不出多了什麼，也沒有任何測試會發現。
        # ★★C-511:★回讀的是【本尊那一列】(源頭欄只存一份);
        #   ★實際人數再從【這一版】那張表補回來 —— ★回應要與畫面看到的一致。
        got = conn.execute('SELECT ' + mip_sheet_select(conn) +
                           ' FROM model_ie_process WHERE model_id=? AND eolr=? '
                           'AND segment=? AND zone=? AND seq=? AND stage_id=?',
                           (model_id, CANON_EOLR, seg, z, int(seq), sid)).fetchone()
        if got is None:
            return {'ok': False,
                    'error': '寫入後找不到該道（%s／%s／第 %s 道）' % (seg, z, seq)}
        gd = dict(got)
        gd['actual_operators'] = row_actual_map(conn, [gd['id']], e).get(gd['id'])
        d = ie_row_derive(gd, e, seg, z)
        out = {'ok': True, 'model_id': model_id, 'eolr': e, 'segment': seg,
               'zone': z, 'seq': int(seq), 'stage_id': sid}
        out.update(gd)
        out.update(d)
        return out
    except Exception as ex:
        conn.rollback(); return {'ok': False, 'error': str(ex)}
    finally:
        conn.close()


# ── 源頭欄白名單（★單一表述，D-42：單筆與整批共用這一份，不得各列各的）───────────
# 衍生欄（post_*_ops、target_output、theory_operators）**不在白名單裡**——
# 就算前端夾帶也寫不進去（不是靜默忽略，是根本沒有那個欄可寫）。C-007b。
IE_ROW_NUM_SRC = ('qty_per_pair', 'layers_per_cut', 'cut_per_hour', 'interlock_cut',
                  'machine_qty', 'post_marking_std', 'post_skiving_std', 'post_attach_std',
                  'post_edge_std', 'post_heat_std', 'post_polish_std',
                  # ★M032：post 工序的**實際人數**（人工可調欄，F-004 第三類）。
                  #   漏收這一組 → 員工在畫面上填得進去、按存檔沒報錯、重載卻不見了
                  #   （＝靜默失敗，F-035 已踩過同一個坑）。
                  # ★M037（PR-Q6a）：欄名 `_act` → `_actual`（標準格式為準）。
                  'post_marking_actual', 'post_skiving_actual', 'post_attach_actual',
                  'post_edge_actual', 'post_heat_actual', 'post_polish_actual',
                  # ★★Q4 B 批（M036）的七個手工源頭欄（Jim 2026-08-10 點名先修）。
                  #   它們在 `COL_META` 是 `k:'src'`（黃底可填），但**先前不在本清單裡** ——
                  #   ＝ 員工填得進去、按存檔不報錯、重載卻不見了。
                  #   這正是上面那段註解記過的同一個坑（F-035／M032），只是換一批欄再犯一次。
                  #   ∴ 補欄這件事有三段，缺一段就是靜默失敗：
                  #     ① schema（M036）② 畫面欄清單（ZONE_EXTRA_COLS ＋ COL_META ＋ 語言表）
                  #     ③ **寫入白名單**（本清單）—— ③ 最容易漏，因為前兩段做完畫面就「看起來對了」。
                  'machine_speed', 'machine_cut_time', 'cut_machine_operators',
                  'pairs_per_bobbin', 'manual_time', 'clamp_change_time', 'machine_time',
                  # ★★C-321(2026-08-17):★兩個新的手填源頭欄。
                  #   ★`bobbin_change_time` 換線芯時間(BT-21,公式改手填,M040 建欄)
                  #   ★`row_eolr`           逐列 EOLR(BT-23,M041 建欄;★不是版本鍵 `eolr`)
                  # ★★漏這一段的後果★本輪【真的踩到了】(★據實記,不掩):
                  #   兩欄已經在 `COL_META`(黃底可填)與 `get_zone_cols`(畫得出來),
                  #   ★S9-1 真畫面 234 格★全部打得進去、★存檔不報錯 ——
                  #   ★而重載之後那兩欄★是空的 ⇒ 取值鏈拿不到輸入 ⇒
                  #   ★電腦針車與五個逐列 EOLR 分區的★正常/標準/理論★三欄全變「—」。
                  #   ★這就是上面那段註解記過三次的同一個坑(F-035／M032／Q4 B 批),
                  #   ★★第四次:「①schema ②畫面欄清單 ③**寫入白名單**」——★③ 最容易漏,
                  #   ★因為前兩段做完★畫面就「看起來對了」。
                  'bobbin_change_time', 'row_eolr')
# ★F-169（M036）：`equipment_type` → `machine_type`、`remark` → `note`。
#   舊名的欄與資料都還在（過渡態），但**寫入一律走新名** ——
#   繼續寫舊名 → 畫面讀新名、存檔寫舊名，兩邊永遠對不上，且完全不報錯。
IE_ROW_TXT_SRC = ('process_name', 'process_name_vi', 'process_name_zh',
                  'machine', 'machine_type', 'machine_segment', 'note')

# ★★C-054（2026-08-15，G-32）：連刀的六個合法值（規格 2-2 #8）。
#   ★具名常數而不是散在三處的字面清單：畫面的 datalist、後端白名單、錯誤訊息
#   都讀同一份 —— 哪天 Jim 加一個值，只改這裡（D-42 單一表述律）。
INTERLOCK_CUT_CHOICES = (1.0, 2.0, 4.0, 6.0, 8.0, 16.0)

# ★★C-056①（2026-08-15，G-35）：文字欄上限。
#   2026-08-14 七幕 7-3 實得:`part_name` 打 300 字 → 畫面回「已儲存」、紅框 0 格 ＝ 沒擋。
#   ★200 的來源不是拍腦袋：`IE_標準格式.csv` 的工序名稱欄實得最長 38 個字，
#     真檔六份最長 41 字。200 給了近五倍餘裕，同時擋掉「整段文章貼進格子」那一類。
#     ★寧可略寬也不要略窄:擋掉合法輸入比放行超長字串更擾民（F-026-4）。
IE_TEXT_MAXLEN = 200


def _fmtnum(v):
    """數字轉可讀字串：整數不帶 `.0`（錯誤訊息裡的 `3.0` 讀起來像另一個值）。"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return str(int(f)) if f == int(f) else str(f)


def _ie_row_prepare(eolr, segment, zone, standard_time, normal_time,
                    allowance_pct, actual_operators, extra):
    """把一道的鍵與源頭欄整理好；不合法一律 `raise ValueError`（訊息人看得懂）。

    ★抽出來的理由（D-42 單一表述律）：`upsert_model_ie_row`（單筆）與
      `save_model_ie_rows`（整批）**必須用同一份驗證**。各驗各的 ＝ 整批那條路
      會長出一組比較鬆的判準，而「哪一條路比較鬆」是安靜的。
    """
    # ★★C-958(規格 37-8):★這裡的 `eolr` 是【Model 層★版本鍵】 ⇒ ★只准 60/120。
    #   ★先前叫的是 `_coerce_eolr()`(★任何正整數都收)⇒ ★製程層的 190 進得來,
    #   ★實得:站上 6 列 `model_ie_row_actual.eolr=190`(`s7ed` 2026-09-03 10:59)。
    e = coerce_model_eolr(eolr)
    seg = (segment or '').strip()
    if seg not in IE_SEGMENTS:
        raise IeInputError('段別不合法（實得 %r）' % (segment,),
                           'err.row.badsegment', {'v': segment})
    z = (zone or '').strip()
    if not z:
        raise IeInputError('分區必填', 'err.row.nozone')
    vals = {}
    for key, raw, lab in (('standard_time', standard_time, '標時'),
                          ('normal_time', normal_time, '正常時間'),
                          ('allowance_pct', allowance_pct, '寬放率'),
                          ('actual_operators', actual_operators, '實際人數')):
        if raw is None:
            continue
        vals[key] = _coerce_mp('' if raw == '' else raw, lab, key)
    extra = extra or {}
    for k in IE_ROW_NUM_SRC:
        if extra.get(k) is None:
            continue
        vals[k] = _coerce_mp('' if extra[k] == '' else extra[k], k, k)
    # ★★C-609：舊六欄 post 實際人數有【三個名字】，而沒有任何兩個對得上。
    #   ★畫面（舊六欄那條路）送出的是 `<key>_act`；
    #   ★寫入白名單 `IE_ROW_NUM_SRC`（M037 改名後）只認 `<key>_actual`；
    #   ★C-511 把實際人數搬進【每版表】的那段比對的又是 `_act`。
    #   ⇒ `_act` 在這一行就被丟掉，而搬家碼永遠看不到它要搬的東西
    #   ⇒ ★★填得進去、存檔不報錯、★重整就沒了（F-035／M032 同一個坑）。
    #   ★修法：在【入口】就歸一，`_act` 一律收成標準名 `_actual`；
    #   ★只收白名單裡真的有的那六個（★不讓任意欄名借這條路寫進來）。
    for _k in list(extra):
        if not (_k.startswith('post_') and _k.endswith('_act')):
            continue
        _canon = _k[:-len('_act')] + '_actual'
        if _canon not in IE_ROW_NUM_SRC or _canon in vals or extra.get(_k) is None:
            continue
        vals[_canon] = _coerce_mp('' if extra[_k] == '' else extra[_k], _k, _canon)
    # ★★C-054（2026-08-15，G-32）：連刀是**固定六選一**，不是任意數字。
    #   規格 2-2 #8 逐字：「連刀｜下拉｜1/2/4/6/8/16｜預設 1」。
    #   2026-08-14 七幕實得：DOM 是 `{'tag':'INPUT','list':'','type':'text'}`，
    #   ★**打錯字沒有擋** —— 而連刀是標時公式的**除數**（`…÷連刀`）：
    #   打成 3 不會報錯，只會讓那一道的標時**安靜地少三分之一**。
    #   ∴ 白名單擋在**資料層**（畫面下拉只是方便，繞過畫面直打 API 一樣要被擋）。
    if vals.get('interlock_cut') is not None:
        il = vals['interlock_cut']
        if il not in INTERLOCK_CUT_CHOICES:
            raise IeInputError(
                '連刀只能是 %s 其中之一（實得 %s）'
                % ('／'.join(str(int(x)) for x in INTERLOCK_CUT_CHOICES), _fmtnum(il)),
                'err.row.interlock', {'v': il,
                                      'choices': [int(x) for x in INTERLOCK_CUT_CHOICES]})
    for k in IE_ROW_TXT_SRC:
        if extra.get(k) is not None:
            s = str(extra[k]).strip()
            # ★★C-056①（2026-08-15，G-35）：**超長字串要擋**。
            #   2026-08-14 七幕 7-3 實得：`part_name` 打 300 字 →
            #   畫面訊息「已儲存 4 道」、紅框 **0 格** ＝ **完全沒擋**。
            #   規格 9-4 7-3 要求「擋下，錯誤訊息人看得懂」。
            #   ★訊息要說得出**實得幾個字**與**上限**（F-026-4：說得出為什麼），
            #     不是只說「太長了」——員工要知道該砍多少。
            if len(s) > IE_TEXT_MAXLEN:
                raise IeInputError(
                    '%s 太長了：上限 %d 個字，實得 %d 個字。請縮短再存一次。'
                    % (k, IE_TEXT_MAXLEN, len(s)),
                    'err.row.toolong', {'f': k, 'max': IE_TEXT_MAXLEN, 'n': len(s)})
            vals[k] = (s or None)
    # ★★PR-125 之三：動態 post 的值走**長表**（`model_ie_post_value`），不走那六個固定欄。
    #   payload 形狀：`post_values: [{op_id, std, act}, …]`。
    #   ★驗證走**同一支** `_coerce_mp`（D-42）：全形／負數／文字在這條路上一樣擋得住 ——
    #     新開一條寫入口卻用另一套驗證，就是「哪一條路比較鬆」的那種安靜缺陷。
    pvals = []
    for i, pv in enumerate(extra.get('post_values') or []):
        if not isinstance(pv, dict):
            raise IeInputError('post_values 第 %d 項格式不對' % (i + 1),
                               'err.post.badshape', {'i': i + 1})
        try:
            oid = int(pv.get('op_id'))
        except (TypeError, ValueError):
            raise IeInputError('post_values 第 %d 項缺 op_id' % (i + 1),
                               'err.post.noopid', {'i': i + 1})
        lab = str(pv.get('label') or ('工序 #%d' % oid))
        pvals.append({'op_id': oid,
                      'std': _coerce_mp('' if pv.get('std') == '' else pv.get('std'),
                                        lab + ' 標時'),
                      'act': _coerce_mp('' if pv.get('act') == '' else pv.get('act'),
                                        lab + ' 實際人數')})
    return e, seg, z, vals, pvals


# ★內容版本戳要涵蓋哪些欄：**所有源頭欄 ＋ 署名**（衍生欄不含 —— 它們由源頭欄決定，
#   放進去只是把同一件事算兩遍）。單一表述（D-42）：白名單就是上面那兩組 ＋ 這裡三個。
IE_ROW_VERSION_COLS = (('part_name', 'mat_cat') + IE_ROW_NUM_SRC + IE_ROW_TXT_SRC
                       + ('normal_time', 'allowance_pct', 'standard_time',
                          'actual_operators', 'updated_at', 'updated_by'))


def ie_row_version(row):
    """一道的**內容版本戳**（劇本幕七 7-4 的併發判準）—— 源頭欄的 sha256 前 16 碼。

    ★**為什麼不直接用 `updated_at`**（本輪實測踩到的）：它是 SQLite 的
      `datetime('now')`，**只有秒精度**。兩個人在**同一秒內**先後存同一道時，
      兩次寫入的 `updated_at` 字串完全相同 → 併發偵測**結構上失效**，
      而失效是安靜的（看起來一切正常，同事的值就是不見了）。
      內容雜湊沒有這個問題：值變了戳就變，跟時鐘精度無關。
    ★**內容沒變的重存不算衝突**，這是刻意的：兩個人存了同樣的值，本來就沒有東西被蓋掉。
    ★零 schema 變更：不加欄、不加 migration，**回得去**。
    """
    keys = row.keys() if hasattr(row, 'keys') else ()
    parts = []
    for k in IE_ROW_VERSION_COLS:
        v = row[k] if k in keys else (row.get(k) if isinstance(row, dict) else None)
        parts.append('%s=%r' % (k, v))
    return hashlib.sha256('\n'.join(parts).encode('utf-8')).hexdigest()[:16]


def _post_group_check(conn, model_id, seg, z, vals, post_values):
    """C-1390(中樞 20261010_1620 條 9,⑨ 第 5 條):寫入一個『這個 Model 在這個分區沒有的 post 組』的值 → 擋下,指名缺哪一組。
    修之前:`PUT ie_row` 帶 `post_*_std` 到沒有該組的 Model 回 HTTP 200,值存進寬欄卻永遠不顯示(回應碼說謊,資料靜默消失)。
    ★只擋『有值的寫入』(清空 None 不擋);★不自動建組(自動建組只在導入路徑,有報告有對帳;單格寫入不得悄悄改 Model 的工序結構)。
    回 None=通過;回 dict=擋下(呼叫端 rollback 並當回應;app 層轉 422)。"""
    have_keys, have_ids = set(), set()
    for r in conn.execute("SELECT id, legacy_key FROM model_post_op WHERE model_id=? AND segment=? AND zone=? AND active=1",
                          (model_id, seg, z)):
        have_ids.add(r[0])
        if r[1]:
            have_keys.add(r[1])
    missing = []
    wide = set()
    for c, v in vals.items():
        m = re.match(r'^(post_[a-z]+)_(?:std|actual|act)$', c)
        if m and v is not None:
            wide.add(m.group(1))
    for k in sorted(wide):
        if k not in have_keys:
            missing.append(POST_LABEL.get(k, k))
    for pv in (post_values or []):
        if (pv.get('std') is not None or pv.get('act') is not None) and pv.get('op_id') not in have_ids:
            missing.append('工序組 #%s' % pv.get('op_id'))
    if not missing:
        return None
    names = '、'.join(missing)
    return {'ok': False, 'missing_post_group': missing,
            'error': '寫入失敗:這個 Model 的「%s」分區沒有「%s」這幾個工序組,值不會顯示,所以不寫入。請先在該分區按「＋工序組」建立,再填值。' % (z, names),
            'error_key': 'err.post.nogroup', 'error_args': {'z': z, 'names': names},
            'segment': seg, 'zone': z}


def _ie_row_write(conn, model_id, e, seg, z, seq, part_name, mat_cat, vals, user,
                  base_row_version=None, post_values=None, stage_id=None):
    """在**呼叫端給的交易**裡寫一道。**不 commit、不 close、不 rollback**。

    回 `None` ＝ 寫好了；回 `dict` ＝ 擋下（呼叫端負責 rollback 並把它當回應）。

    ★`base_row_version`（劇本幕七 7-4 併發）：呼叫端**讀到這一道時**的 `row_version`
      （由 `get_model_ie_sheet()` 一起帶出來）。傳了就比對 ——
      對不上代表**在你編輯的這段時間裡有別人存過**，這時候寫下去就是
      「安靜地覆蓋掉同事剛存的東西」。∴ 擋下並**說得出是誰、什麼時候、現在的值是什麼**，
      不是只回「衝突」（F-026-4：說得出為什麼）。
      **不傳（None）＝ 沿用舊行為**（後到者覆蓋），既有呼叫端一個都不受影響。

    ★`stage_id`（G2-3）：這一道要寫進**哪一版**。由呼叫端先用
      `_model_stage_or_error()` 解析好再傳進來 —— 這裡不再自己解析，
      因為整批存檔的 N 道**必須全部落在同一版**（每道各自解析的話，
      中途剛好有人按了通過，前幾道與後幾道會分屬兩版，而那是安靜的）。
    ★沒有 `stage_id` 就**不寫**：M038 的 `CHECK (stage_id IS NOT NULL)` 會擋，
      但擋在 SQLite 層的訊息人看不懂 —— 在這裡先擋，說得出是哪一道。
    """
    seq = int(seq)
    _pg = _post_group_check(conn, model_id, seg, z, vals, post_values)     # C-1390:寫不存在的 post 組 → 422 指名缺組
    if _pg:
        return _pg
    if not stage_id:
        return {'ok': False,
                'error': '這一道沒有指定版本（%s段／%s／第 %d 道）——'
                         'Model 路每一列都必須屬於某一版' % (SEG_LABEL_ZH.get(seg, seg), z, seq),
                'error_key': 'err.stage.missing',
                'error_args': {'seg': SEG_LABEL_ZH.get(seg, seg), 'z': z, 'seq': seq}}
    # ★Q3：具名。版本戳只吃 `IE_ROW_VERSION_COLS`，但 `SELECT *` 會讓
    #   「未來新增的欄」也進到這一列 —— 戳本身不受影響，可是同一個 row 物件
    #   還會被下游拿去用，多出來的鍵一樣是安靜的。守衛斷言涵蓋關係。
    # ★★C-511:★源頭欄只存一份 ⇒ ★找的是【本尊那一列】(eolr = CANON_EOLR),
    #   ★不是「這一版的那一列」。★`e` 只用在【實際人數要寫進哪一版】。
    row = conn.execute('SELECT ' + mip_sheet_select(conn) +
                       ' FROM model_ie_process '
                       'WHERE model_id=? AND eolr=? AND segment=? AND zone=? AND seq=? '
                       'AND stage_id=?',
                       (model_id, CANON_EOLR, seg, z, seq, stage_id)).fetchone()
    # ★實際人數★不進源頭列 —— 它是【每一版各一組】的值(S0-2)。
    act_val = vals.pop('actual_operators', '__NOT_GIVEN__')
    # ★舊六欄的 post 實際人數同理(★`post_marking_act` 這一族)——
    #   ★留在本尊列上就會變成【兩版共用一個數字】,★而它是每版各一組。
    post_act_vals = {}
    for _c in list(vals):
        # ★★C-609：白名單裡的標準名是 `_actual`（M037）——
        #   ★先前這裡只比 `_act`，★而 `post_marking_actual` 不以 `_act` 結尾
        #   ⇒ ★這個迴圈★一次也沒命中過 ⇒ 實際人數留在本尊列（★兩版共用一個數字）。
        for _sfx in ('_actual', '_act'):
            if _c.startswith('post_') and _c.endswith(_sfx):
                post_act_vals[_c[:-len(_sfx)]] = vals.pop(_c)
                break
    if base_row_version is not None:
        # ★★C-511 之二(★本輪驗證當場抓到的真缺陷):★版本戳兩邊要用【同一份資料】算。
        #   ★`ie_row_version()` 吃 `actual_operators` —— ★而它現在★不在本尊列上,
        #     ★是 `model_ie_row_actual(row_id, eolr)` 那一版的值。
        #   ★讀那一頭(`get_model_ie_sheet`)算的是【overlay 之後】的列,
        #     ★寫這一頭若拿【原始表列】算 ⇒ ★兩個戳永遠不一樣
        #     ⇒ ★★每一次存檔都被自己的併發偵測擋成「有人改過了」,
        #        ★而畫面上的訊息指著【上一個分區的第 1 道】,★離根因很遠。
        #   ★實得:第一個分區存得進去,★第二個分區起★一列都建不出來。
        _rv = dict(row) if row else None
        if _rv is not None:
            _rv['actual_operators'] = row_actual_map(conn, [_rv['id']], e).get(_rv['id'])
        cur = ie_row_version(_rv) if _rv else None
        if cur != base_row_version:
            _who = display_name_of((row['updated_by'] if row else None) or '') if (row and row['updated_by']) else '(未署名)'
            _mins = _minutes_ago(row['updated_at'] if row else None)
            return {'ok': False, 'conflict': True,
                    # ★規格 `錯誤處理.md` 條 3:兩人同改同一版,後存的被擋,一句白話
                    'error': '這一版已被 %s 在 %s 分前改過,請重整' % (_who, _mins),
                    # ★I-B1 §六：代碼化（原句一字未動）
                    'error_key': 'err.conflict',
                    'error_args': {'seg': SEG_LABEL_ZH.get(seg, seg), 'z': z, 'seq': seq, 'mins': _mins,
                                   'what': ('deleted' if not row else 'saved'),
                                   'who': _who,
                                   'when': ((row['updated_at'] if row else None) or '—')},
                    'segment': seg, 'zone': z, 'seq': seq,
                    'their_row_version': cur, 'your_base_row_version': base_row_version,
                    'their_updated_at': (row['updated_at'] if row else None),
                    'their_updated_by': (row['updated_by'] if row else None)}
    if row:
        sets = ['part_name=COALESCE(?,part_name)', 'mat_cat=COALESCE(?,mat_cat)']
        args = [part_name, mat_cat]
        for k, v in vals.items():
            sets.append('%s=?' % k); args.append(v)
        args += [user or '', row['id']]
        conn.execute("UPDATE model_ie_process SET %s, updated_by=?, "
                     "updated_at=datetime('now') WHERE id=?" % ','.join(sets), args)
    else:
        cols = (['model_id', 'eolr', 'segment', 'zone', 'seq', 'stage_id',
                 'part_name', 'mat_cat'] + list(vals))
        args = ([model_id, CANON_EOLR, seg, z, seq, stage_id, part_name, mat_cat]
                + list(vals.values()))
        conn.execute("INSERT INTO model_ie_process (%s,updated_by,updated_at) "
                     "VALUES (%s,?,datetime('now'))"
                     % (','.join(cols), ','.join('?' * len(cols))), args + [user or ''])
    # ★F-059：源頭欄同步到另一個 EOLR（實際人數不同步）。
    #   放在同一個交易裡 —— 兩版分岔是「安靜的」，不能有一半成功的可能。
    # ★G2-3：同步**限定同一版**，否則會把新版的值寫進舊版的孿生列。
    _sync_sibling_eolr(conn, model_id, e, seg, z, seq, user, stage_id=stage_id)
    # ★★C-511:★實際人數寫進【這一版】。★源頭欄在上面那一列(本尊),兩者分開。
    _rid = conn.execute('SELECT id FROM model_ie_process WHERE model_id=? AND eolr=? '
                        'AND segment=? AND zone=? AND seq=? AND stage_id=?',
                        (model_id, CANON_EOLR, seg, z, seq, stage_id)).fetchone()
    if _rid is not None and act_val != '__NOT_GIVEN__':
        row_actual_set(conn, _rid[0], e, act_val, user)
    if _rid is not None and post_act_vals:
        for _base, _v in post_act_vals.items():
            post_actual_set(conn, _rid[0], e, _v, post_op_id=None,
                            legacy_key=_base, user=user)
    # ★★PR-125 之三：動態 post 值寫長表。**同一個交易**（跟本列一起成功或一起回滾）——
    #   分開寫會出現「道存了、post 沒存」的半套，而畫面看起來完全正常。
    if post_values:
        rid = conn.execute('SELECT id FROM model_ie_process WHERE model_id=? AND eolr=? '
                           'AND segment=? AND zone=? AND seq=? AND stage_id=?',
                           (model_id, CANON_EOLR, seg, z, seq, stage_id)).fetchone()
        if rid is None:
            return {'ok': False, 'error': '寫入後找不到該道（%s／%s／第 %d 道）' % (seg, z, seq)}
        for pv in post_values:
            # ★`std`／`act` 皆為 None ＝ 這一格被清空 → 刪掉該格，**不留 (NULL, NULL) 的殼**
            #   （留著會讓「沒填」與「填過又清掉」在庫裡長得不一樣，而下游分不出來）。
            if pv['std'] is None and pv['act'] is None:
                conn.execute('DELETE FROM model_ie_post_value WHERE row_id=? AND post_op_id=?',
                             (rid[0], pv['op_id']))
                continue
            # ★★C-511:★`std` 是源頭欄(只存一份);★`act` 是每版一組 → 另一張表。
            post_actual_set(conn, rid[0], e, pv['act'], post_op_id=pv['op_id'],
                            user=user)
            conn.execute(
                'INSERT INTO model_ie_post_value(row_id,post_op_id,std,act,updated_by,updated_at)'
                " VALUES(?,?,?,?,?,datetime('now'))"
                ' ON CONFLICT(row_id,post_op_id) DO UPDATE SET'
                ' std=excluded.std, act=excluded.act, updated_by=excluded.updated_by,'
                " updated_at=datetime('now')",
                (rid[0], pv['op_id'], pv['std'], pv['act'], user or ''))
        # ★★C-052 之三：post 值寫完**之後**才同步到另一個 EOLR（F-059）。
        #   ★順序不可換：`_sync_sibling_eolr()` 在上面、post 值在這裡 ——
        #     把同步寫在那支裡面，同步到的會是**這一次寫入之前**的舊值，
        #     而畫面看起來完全正常（本輪第一版就是這樣寫的，跑一趟才看出來）。
        _sync_post_values_to_sibling(conn, model_id, e, seg, z, seq, user, stage_id)
    return None


def save_model_ie_rows(model_id, eolr, segment, rows, user='', fault_at=None, stage_id=None):
    """★**整批存檔：全部成功才落庫，任一道失敗整筆 rollback**（劇本幕七 7-5）。

    **為什麼非有這條不可**（實得，不是理論風險）：畫面 `ie_model_edit.html::save()`
    是 `for(const r of rows) await api(...PUT ie_row)` —— **一道一個交易**。
    ∴ 存到第 5 道時斷線／伺服器重啟，前 4 道**已經落庫**、後面沒有，
    畫面上那張表在庫裡變成**一半新一半舊**，而員工看到的只是一句「沒有存進去」。
    這正是劇本 7-5「存檔中途斷線 → 整筆 rollback，庫內零殘留」要防的形狀。

    口徑：
      · **先全部驗完再寫**（任何一道的值不合法 → 一個字都不寫，並**指名第幾道哪一欄**）
      · 一個 `conn`、一個交易；中途任何例外 → `rollback()` → 庫內零殘留
      · `base_updated_at` 逐道可帶（7-4 併發）；任一道衝突 → 整批擋下，不是只跳過那一道
    ★`fault_at`：**測試專用**的注入點（第幾道時故意炸），用來實證 rollback 真的會回滾。
      正式呼叫端一律不傳；傳了就當它是「模擬斷線」。
    """
    if not isinstance(rows, (list, tuple)) or not rows:
        return {'ok': False, 'error': '沒有要存的道', 'error_key': 'err.norows'}
    # ── 第一關：全部驗完再說。**驗不過就一個字都不寫**（不是寫到一半才發現）─────
    prepared = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            return {'ok': False, 'error': '第 %d 道格式不對（實得 %r）' % (i + 1, type(r).__name__),
                    'error_key': 'err.row.badshape',
                    'error_args': {'i': i + 1, 'v': type(r).__name__}}
        try:
            e, seg, z, vals, pvals = _ie_row_prepare(
                r.get('eolr', eolr), r.get('segment', segment), r.get('zone'),
                r.get('standard_time'), r.get('normal_time'),
                r.get('allowance_pct'), r.get('actual_operators'), r)
        except ValueError as ex:
            # ★I-B1：`row_prefix` 是**外層那句**「第 N 道：」的代碼；內層代碼由 `err_payload`
            #   帶出（沒有代碼的舊訊息 → 前端照顯示 `error` 原句，不空白）。
            return dict({'ok': False, 'error': '第 %d 道：%s' % (i + 1, ex),
                         'row_index': i, 'zone': r.get('zone'), 'seq': r.get('seq'),
                         'row_prefix': i + 1},
                        **err_payload(ex))
        prepared.append((e, seg, z, r, vals, pvals))
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在'}
        _lk = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _lk:
            return _lk
        conn.execute('BEGIN')
        # ★G2-3：**整批只解析一次版本**，所有道共用同一個 `sid`。
        #   逐道各自解析的話，中途剛好有人按了通過／另存，前幾道與後幾道會分屬兩版 ——
        #   而那是安靜的（存檔照樣回 ok，畫面上那張表在庫裡卻被切成兩半）。
        sid, serr = _model_stage_or_error(conn, model_id, stage_id, user)
        if serr:
            conn.rollback()
            return serr
        for i, (e, seg, z, r, vals, pvals) in enumerate(prepared):
            if fault_at is not None and i == int(fault_at):
                raise RuntimeError('模擬存檔中途斷線（第 %d 道）' % (i + 1))
            bad = _ie_row_write(conn, model_id, e, seg, z, r.get('seq', 1),
                                r.get('part_name'), r.get('mat_cat'), vals, user,
                                base_row_version=r.get('base_row_version'),
                                post_values=pvals, stage_id=sid)
            if bad:
                conn.rollback()
                bad['row_index'] = i
                bad['error'] = '第 %d 道：%s' % (i + 1, bad['error'])
                bad['row_prefix'] = i + 1        # ★I-B1：外層「第 N 道：」的代碼參數
                return bad
        conn.commit()
        return {'ok': True, 'model_id': model_id, 'saved': len(prepared), 'stage_id': sid}
    except Exception as ex:
        # ★整筆回滾：庫內零殘留。前面已經寫進交易的那幾道**一起消失**。
        try:
            conn.rollback()
        except Exception:
            pass
        return {'ok': False, 'rolled_back': True,
                'error': '存檔沒有完成，**整筆已還原**，庫裡沒有留下半套資料。'
                         '原因：%s。請重新載入後再存一次。' % ex,
                'error_key': 'err.rolledback', 'error_args': {'why': str(ex)}}
    finally:
        conn.close()


def delete_model_ie_row(model_id, eolr, segment, zone, seq, user='', stage_id=None):
    """刪掉某 Model／某 EOLR／某段／某分區的**一道**（F-028：編輯者可新增**/刪除**道）。

    ★C-007c Q5 實得：Model 層原本只有 `upsert_model_ie_row`，**沒有任何刪道的路**——
      D-57 的 CRUD 六件因此結構上缺「可刪除／刪後無殘影」兩腿，
      而 F-028 明文「編輯者可以編輯製程明細表（含新增/刪除道）」。本函式即補該腿。

    ★回傳 `deleted` ＝ 實際刪掉的列數（不是只回 ok:True）——
      呼叫端要能斷言「真的刪掉了」，而不是「呼叫沒報錯」（R6 綠燈不等於證據）。
    ★回傳 `renumbered` ＝ 序號重排時往前移的列數（03 部 A4「序號重排」）。
    """
    conn = get_conn()
    try:
        # ★R11（S1）：改與刪是**同一把鎖的兩條路**——只擋改不擋刪，等於沒鎖。
        #   實測（修復前實得）：鎖定後 editor 刪道 → `HTTP 200 {'deleted': 1}`，
        #   逐格指紋變成 `e3b0c442…`（＝空字串的 sha256）＝**整張鎖定版被刪空**。
        _lk = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _lk:
            return _lk
        # ★F-059：刪道要**兩個 EOLR 一起刪**。只刪一版 → 60 有這道、120 沒有，
        #   「除實際人數外完全相同」當場不成立，而且畫面上切個 EOLR 才看得出來
        #   （＝安靜的分岔）。同一個交易，不留一半成功的可能。
        eolrs = _eolr_both(eolr)
        seq = int(seq)
        conn.execute('BEGIN')
        # ★★G2-3：刪道**必須限定版本**。不限的話，在草稿版按一下「刪」會把
        #   **每一版**同一個位置的那道一起刪掉 —— 包含已通過鎖定的版本。
        #   而且畫面只會回 `deleted: 2`（看起來就是兩個 EOLR），
        #   要切到舊版才看得出來被刪空了（＝安靜的越版破壞，比擋不住更難查）。
        sid, serr = _model_stage_or_error(conn, model_id, stage_id, user)
        if serr:
            conn.rollback()
            return serr
        # ★★工單 20261013 第一項(Jim 2026-10-13 11:44/11:45;規格書修正單_20261013_刪道不跳框…_v2 條 3):
        #   刪的那一道若在合併群裡 ⇒ 【不跳框、直接刪】,同一個交易內三件事:
        #     一 該合併群解除合併(重用「解除合併」那條已驗過的路 `_dissolve_group`:兩張表 DELETE)
        #     二 剩餘各道恢復顯示自己原本的實際人數(★不需推算:解除合併本來就一字不動 `actual_operators`,原值還在)
        #     三 刪掉被按「×」的那一道(下面)
        #   ★不得自動重算任何人數;★不得只刪成員而留著殘缺的群;★不得靜默(回傳 dissolved,畫面在訊息列說明,不是對話框)。
        #   (C-1451 的 group_confirm / 409 做法作廢,拿掉。)
        _gin = _groups_containing_seq(conn, model_id, sid, segment, zone, seq)
        dissolved = []
        if _gin:
            # 群組是 per EOLR:這一道若在 60 的群與 120 的群裡,兩個都解除(序號是兩版共用的那一份工序本體);標籤各用自己那一版的編號
            for gid in _gin:
                _ge = conn.execute('SELECT eolr FROM model_ie_process_group WHERE id=?', (gid,)).fetchone()[0]
                _lab = _group_labels_for_zone(conn, model_id, sid, segment, zone, eolr=_ge)
                dissolved.append({'id': gid, 'label': _lab.get(gid, '#%s' % gid), 'eolr': _ge})
                _dissolve_group(conn, gid)
        # ★D-9(2026-10-14 中樞裁):刪道要【同一個交易內】連動清掉掛在這幾列上的兩張「實際人數」表,
        #   否則留孤兒(實測:刪第 3 道後 model_ie_row_actual / model_ie_post_actual 各留 1 筆),
        #   而且 row_id 若被重用,孤兒會安靜地掛到別的道上變成別人的實際人數。與「刪版」(下方)同一做法。
        _rids = [x[0] for x in conn.execute(
            'SELECT id FROM model_ie_process '
            ' WHERE model_id=? AND segment=? AND zone=? AND seq=? AND stage_id=? '
            '   AND eolr IN (%s)' % ','.join('?' * len(eolrs)),
            [model_id, segment, zone, seq, sid] + eolrs)]
        for _rid in _rids:
            conn.execute('DELETE FROM model_ie_row_actual WHERE row_id=?', (_rid,))
            conn.execute('DELETE FROM model_ie_post_actual WHERE row_id=?', (_rid,))
        cur = conn.execute(
            'DELETE FROM model_ie_process '
            ' WHERE model_id=? AND segment=? AND zone=? AND seq=? AND stage_id=? '
            '   AND eolr IN (%s)'
            % ','.join('?' * len(eolrs)),
            [model_id, segment, zone, seq, sid] + eolrs)
        # ★★03 部 A4「序號重排」：刪掉第 3 道之後，第 4、5 道要變成 3、4 ——
        #   不重排的話畫面上會留下 `1 2 4 5` 這種**跳號**，而 `seq` 在 Model 層
        #   同時是**顯示序號**與**儲存鍵**：跳號不只難看，還會讓「第幾道」這句話
        #   在人與庫之間對不起來（後端的驗證訊息就是用「第 N 道」指名的）。
        moved = _shift_model_ie_seq(conn, model_id, eolrs, segment, zone, seq, -1,
                                    stage_id=sid)
        conn.commit()
        return {'ok': True, 'deleted': cur.rowcount, 'renumbered': moved, 'stage_id': sid, 'dissolved_groups': dissolved}
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── 合併群組跟著道序號位移(規格書修正單_20261013_合併群組位移缺陷與群組per_EOLR 條 1;Jim 2026-10-13)──────────
#   `model_ie_process_group.seqs` 存的是【道序號 JSON】(例 "[5, 6]"),不是 row id。
#   插道 / 刪道把 `model_ie_process.seq` 位移之後,群組的 seqs 若不一起位移,就會指到別的道:
#   合計人數套到錯的工序,而畫面完全正常、不報錯(實測:在 120 第 2 道後插一道,群組 [5,6] 的成員由
#   「Phối phom、Nhồi phom」變成「May đế giữa、Phối phom」)。
#   ★位移【與道序號的位移在同一個交易、同一個函式裡做】(`_shift_model_ie_seq`):不事後補償、不靠重算。
#   ★該分區(同 model / stage / segment / zone)的【所有】群組都位移,不分 EOLR(群組成員改 per EOLR 之後兩版都要動)。
def _parse_group_seqs(raw):
    """群組 seqs 的讀法:正式格式是 JSON 清單;舊的 reorder 曾寫過 '5,6' 逗號格式,兩種都收(只讀;寫一律 JSON)。"""
    import json as _json
    s = str(raw or '').strip()
    if not s:
        return []
    try:
        v = _json.loads(s)
        if isinstance(v, list):
            return [int(x) for x in v]
    except (ValueError, TypeError):
        pass
    return [int(x) for x in s.strip('[]').split(',') if x.strip()]


def _shift_group_seqs(conn, model_id, stage_id, segment, zone, from_seq, delta):
    """把該分區所有合併群裡 `seq > from_seq` 的成員位移 `delta`;回被改到的群數。呼叫端給的交易,不 commit。"""
    import json as _json
    n = 0
    for g in conn.execute('SELECT id, seqs FROM model_ie_process_group '
                          'WHERE model_id=? AND stage_id=? AND segment=? AND zone=?',
                          (model_id, stage_id, segment, zone)).fetchall():
        old = _parse_group_seqs(g['seqs'])
        new = sorted(q + delta if q > int(from_seq) else q for q in old)
        if new != sorted(old):
            conn.execute('UPDATE model_ie_process_group SET seqs=? WHERE id=?', (_json.dumps(new), g['id']))
            n += 1
    return n


def _groups_containing_seq(conn, model_id, stage_id, segment, zone, seq):
    """該分區裡含有第 `seq` 道的合併群 id 清單(不分 EOLR)。"""
    return [g['id'] for g in conn.execute(
        'SELECT id, seqs FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?',
        (model_id, stage_id, segment, zone)).fetchall() if int(seq) in _parse_group_seqs(g['seqs'])]



def _headcount_problem(headcount):
    """★A-3(中樞 2026-10-13 10:15):群組合計人數只收「空(清掉這一版)」或「非負的有限數字」。回一句對應當下操作的原因,合格回 None。"""
    if headcount is None or (isinstance(headcount, str) and headcount.strip() == ''):
        return None
    try:
        v = float(headcount)
    except (TypeError, ValueError):
        return '合計人數要填數字(你填的是「%s」),沒有存。留空 = 清掉這一版的合計人數。' % (headcount,)
    if v != v or v in (float('inf'), float('-inf')):
        return '合計人數要填一般的數字(你填的是「%s」),沒有存。' % (headcount,)
    if v < 0:
        return '合計人數不能是負數(你填的是 %s),沒有存。' % (headcount,)
    return None


def _group_labels_for_zone(conn, model_id, stage_id, segment, zone, eolr=None):
    """該分區的合併群標籤:依群內最小序號排序,G1、G2…(畫面與訊息共用同一個編法;群組是 per EOLR,所以編號也是每個 EOLR 各自從 G1 起)。
    `eolr` 不給 ⇒ 不分版全部一起編(舊行為,只給沒有 EOLR 概念的呼叫端)。回 {group_id: 'G2'}。"""
    gs = []
    _w, _a = ('', [])
    if eolr is not None:
        _w, _a = (' AND eolr=?', [int(eolr)])
    for g in conn.execute('SELECT id, seqs FROM model_ie_process_group WHERE model_id=? AND stage_id=? AND segment=? AND zone=?' + _w,
                          [model_id, stage_id, segment, zone] + _a).fetchall():
        s = _parse_group_seqs(g['seqs'])
        gs.append((min(s) if s else 10 ** 9, g['id']))
    gs.sort()
    return {gid: 'G%d' % (i + 1) for i, (_m, gid) in enumerate(gs)}


def _dissolve_group(conn, group_id):
    """解除合併的那條路(兩張表 DELETE;★各道原 `actual_operators` 一字不動,規格 8-9)。
    不開連線、不 commit——呼叫端給交易。`model_delete_ie_group`(畫面「解除」鈕)與 `delete_model_ie_row`(刪合併群內的道)共用同一段,不另寫第二套拆群邏輯。
    回被刪的人數列數。"""
    n_hc = conn.execute('SELECT COUNT(*) FROM model_ie_group_headcount WHERE group_id=?', (group_id,)).fetchone()[0]
    conn.execute('DELETE FROM model_ie_group_headcount WHERE group_id=?', (group_id,))
    conn.execute('DELETE FROM model_ie_process_group WHERE id=?', (group_id,))
    return n_hc


def _eolr_both(eolr):
    """★結構性動作(插道/刪道/位移)要動的列 ＝ ★本尊那一列,★就一列。

    ★★C-511:先前一道工序在兩版各一列,∴ 這裡要回 `[60, 120]` 才不會只刪一半。
      ★現在源頭欄只存一份(`eolr = CANON_EOLR`)⇒ ★動一列就是動全部,
      ★而「兩版的結構會不會不一致」這個問題★結構上不存在了。
    """
    return [CANON_EOLR]


def _shift_model_ie_seq(conn, model_id, eolrs, segment, zone, from_seq, delta,
                        stage_id=None):
    """把該分區內 `seq > from_seq` 的道整段位移 `delta`（+1 插入／-1 刪除後重排）。

    **在呼叫端給的交易裡做，不 commit。** 回傳實際移動的列數。

    ★★為什麼要**兩段式**（先搬進負數區、再搬回來）：
      `UNIQUE(model_id, eolr, segment, zone, seq)` 在單一句 `SET seq=seq+1` 的
      **中途**就會被撞到 —— SQLite **不保證** UPDATE 掃列的順序，升冪時
      第一列 `2→3` 就會撞上還沒動的 `3`。負數區保證是空的（seq 恆 ≥ 1），
      ∴ 先全部搬進去再搬回來，**結構上不可能撞號**，不是「多半不會撞」。
    ★`model_ie_post_value` 掛的是 `row_id`（不是 seq）→ 位移不必也不可以動它；
      動了反而會讓 post 值跟錯道（PR-125 的長表就是為此才用 row_id）。
    ★**G2-3：位移一律限定在同一版之內**（`stage_id` 由呼叫端給）。
      不限的話，在草稿版插一道會把**所有版本**該分區的序號一起往下推 ——
      鎖定版的 `seq` 被動到，而 `seq` 在 Model 層同時是儲存鍵與顯示序號：
      鎖定版沒有任何欄位的值改變，「第幾道」卻整段偏移了（＝最難查的那種變動）。
    """
    if delta == 0:
        return 0
    if not stage_id:
        return 0
    # ★條 1:合併群的 seqs 與列的 seq 在【同一個交易】一起位移(見 `_shift_group_seqs` 的說明)。
    _shift_group_seqs(conn, model_id, stage_id, segment, zone, from_seq, delta)
    ph = ','.join('?' * len(eolrs))
    base = (' FROM model_ie_process WHERE model_id=? AND segment=? AND zone=?'
            ' AND seq>? AND stage_id=? AND eolr IN (%s)' % ph)
    args = [model_id, segment, zone, int(from_seq), stage_id] + eolrs
    n = conn.execute('SELECT COUNT(*)' + base, args).fetchone()[0]
    if not n:
        return 0
    conn.execute('UPDATE model_ie_process SET seq=-(seq+(?))'
                 ' WHERE id IN (SELECT id' + base + ')', [delta] + args)
    conn.execute('UPDATE model_ie_process SET seq=-seq'
                 ' WHERE model_id=? AND segment=? AND zone=? AND seq<0 AND stage_id=?'
                 ' AND eolr IN (%s)' % ph,
                 [model_id, segment, zone, stage_id] + eolrs)
    return n


def reorder_model_ie_rows(model_id, eolr, segment, zone, order, user='',
                          stage_id=None):
    """★把一個分區的道重新排序(★拖拉之後把新順序整批寫回)。

    `order` ＝ 這個分區【現在畫面上由上到下】的舊序號清單,例如 `[3, 1, 2]`
    ⇒ 原本第 3 道排到第 1 位。回 `{'ok':True, 'moved': n, 'map': {舊:新}}`。

    ★★兩段式寫回(先搬進負數區再搬回來):`UNIQUE(model_id, eolr, segment, zone, seq)`
      在單句 UPDATE 的★中途★就會被撞到(SQLite 不保證掃列順序)。
      ★負數區保證是空的(seq 恆 ≥ 1)⇒ ★結構上不可能撞號,不是「多半不會撞」。
    ★★合併群存的是 `seqs`(★不是 row_id)⇒ ★重排之後★群的鍵會指到別的道。
      ⇒ ★同一個交易裡把群的 `seqs` 一起換成新號碼,★不然合併群會安靜地跟錯道。
    """
    try:
        e0, seg, z, _v, _p = _ie_row_prepare(eolr, segment, zone, None, None, None, None, None)
    except ValueError as ex:
        return {'ok': False, 'error': str(ex)}
    try:
        want = [int(x) for x in (order or [])]
    except (TypeError, ValueError):
        return {'ok': False, 'error': '排序清單裡有不是數字的項目'}
    if not want:
        return {'ok': False, 'error': '排序清單是空的'}
    if len(set(want)) != len(want):
        return {'ok': False, 'error': '排序清單裡有重複的序號'}
    conn = get_conn()
    try:
        conn.execute('BEGIN')
        sid, serr = _model_stage_or_error(conn, model_id, stage_id, user)
        if serr:
            conn.rollback()
            return serr
        cur = [r[0] for r in conn.execute(
            'SELECT seq FROM model_ie_process WHERE model_id=? AND eolr=? '
            'AND segment=? AND zone=? AND stage_id=? ORDER BY seq',
            (model_id, CANON_EOLR, seg, z, sid))]
        if sorted(want) != sorted(cur):
            conn.rollback()
            return {'ok': False,
                    'error': '排序清單與這個分區現在的道對不起來（畫面 %s／目前 %s）'
                             % (want, cur)}
        newmap = {old: i + 1 for i, old in enumerate(want)}
        # 先全部搬進負數區
        for old, new in newmap.items():
            conn.execute(
                'UPDATE model_ie_process SET seq=? WHERE model_id=? AND eolr=? '
                'AND segment=? AND zone=? AND stage_id=? AND seq=?',
                (-new, model_id, CANON_EOLR, seg, z, sid, old))
        conn.execute(
            'UPDATE model_ie_process SET seq=-seq WHERE model_id=? AND eolr=? '
            'AND segment=? AND zone=? AND stage_id=? AND seq<0',
            (model_id, CANON_EOLR, seg, z, sid))
        # 合併群的 seqs 跟著換號
        try:
            for g in conn.execute(
                    'SELECT id, seqs FROM model_ie_process_group '
                    'WHERE model_id=? AND stage_id=? AND segment=? AND zone=?',
                    (model_id, sid, seg, z)).fetchall():
                # ★條 1 同一類病(規格書修正單_20261013):群組 seqs 的正式格式是 JSON 清單('[5, 6]'),
                #   這裡原本用逗號格式讀寫 ⇒ 讀 '[5, 6]' 會 ValueError(整個排序被回滾),寫出的 '5,6' 又讓其他讀者(json.loads)壞掉。
                #   改成與其他讀寫同一支格式(讀:`_parse_group_seqs`;寫:JSON)。
                old_seqs = _parse_group_seqs(g['seqs'])
                if not old_seqs:
                    continue
                new_seqs = sorted(newmap.get(q, q) for q in old_seqs)
                import json as _json
                conn.execute('UPDATE model_ie_process_group SET seqs=? WHERE id=?',
                             (_json.dumps(new_seqs), g['id']))
        except sqlite3.OperationalError:
            pass                      # 舊庫沒有合併群表 → 沒事可做
        conn.commit()
        return {'ok': True, 'moved': len(want), 'stage_id': sid,
                'map': {str(k): v for k, v in newmap.items()}}
    except Exception as ex:
        try:
            conn.rollback()
        except Exception:
            pass
        return {'ok': False, 'error': str(ex)}
    finally:
        conn.close()


def insert_model_ie_row_after(model_id, eolr, segment, zone, after_seq, user='',
                              stage_id=None):
    """在第 `after_seq` 道的**下方**插入一道空白道（03 部 A4「插入在下方、序號重排」）。

    ★**為什麼非有這條後端不可**（本輪實得，不是理論）：Model 層原本只有
      `upsert_model_ie_row`（寫指定 seq）與 `delete_model_ie_row`（刪指定 seq），
      **沒有任何位移 seq 的路**。前端若自己「把下面幾道改號後整批存回去」，
      有兩個結構性破口：
        ① `upsert` 一次只寫**一個 EOLR**，而位移必須兩版一起（F-059）——
           在 60 插一道，120 的序號不動 ⇒ 兩版當場分岔，切 EOLR 才看得出來。
        ② 位移過的道其 `base_row_version`（7-4 併發戳）對的是**舊 seq 的內容**，
           送回去必然 409；拿掉戳又等於把併發保護關掉。
      ∴ 位移是**後端的一個交易**，不是前端的一串寫入。

    ★插進去的是**空白道**（除了 seq 什麼都沒有），不是複製上一道 ——
      複製會憑空生出一組看起來正常的數字，而看起來正常的錯誤沒有人會發現。
    ★`after_seq=0` ＝ 插在最前面（第 1 道之前）。

    回 `{'ok':True,'seq':新道序號,'inserted':列數,'renumbered':下移的列數}`
    """
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在'}
        # ★R11：插道也是改這張表 —— 鎖定版三條路（改／刪／插）要同一把鎖，
        #   漏一條等於沒鎖（刪那條就是這樣被抓到的）。
        _lk = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _lk:
            return _lk
        # ★鍵的驗證走**與存檔同一支**（D-42）：段別／分區在這條新路上一樣要擋得住，
        #   不然「插道」會變成一條比較鬆的寫入口，而哪一條比較鬆是安靜的。
        try:
            e0, seg, zone, _v, _p = _ie_row_prepare(eolr, segment, zone,
                                                    None, None, None, None, None)
        except ValueError as ex:
            return dict({'ok': False, 'error': str(ex)}, **err_payload(ex))
        eolrs = _eolr_both(e0)
        try:
            after = int(after_seq)
        except (TypeError, ValueError):
            return {'ok': False, 'error': '插入位置不合法（實得 %r）' % (after_seq,)}
        if after < 0:
            return {'ok': False, 'error': '插入位置不合法（實得 %r）' % (after_seq,)}
        conn.execute('BEGIN')
        # ★G2-3：插道與位移都只作用在**這一版**（見 `_shift_model_ie_seq` 的說明）。
        sid, serr = _model_stage_or_error(conn, model_id, stage_id, user)
        if serr:
            conn.rollback()
            return serr
        # ★★C-104(2026-08-15,BT-16 第二條路徑):把 `eolrs` 收斂成
        #   【這個 (model, stage, segment, zone) 底下**已經存在**的 EOLR 版本】。
        #
        #   ★實得(未修前):操作員只存了 eolr=120 一版,插一道之後
        #     `model_ie_process` 變成 `[(60,1),(120,2)]` —— ★憑空多出一份 60 版。
        #   ★這違反 BT-16「EOLR 版本由操作員存檔時選擇,系統不自動生成」。
        #   ★C-100 只修了 `materialize_model_ie_from_art()` 那條路;
        #     這一條是【第二條路】,是 B3 的 F-059 破口盤點才翻出來的。
        #
        #   ★為什麼不直接改 `_eolr_both()`:它同時被【位移 seq】用,
        #     而位移用 `eolr IN (...)` 只動得到**已存在的列**,本來就沒問題。
        #     改那裡會擴大影響面(改 A 弄壞 B);收斂在這一個呼叫點最小。
        #   ★保底:操作員當下正在編的那一版一定留著(即使此刻 0 列 —— 那是新建的第一道)。
        _exist = {r[0] for r in conn.execute(
            'SELECT DISTINCT eolr FROM model_ie_process '
            'WHERE model_id=? AND stage_id=? AND segment=? AND zone=?',
            (model_id, sid, seg, zone))}
        eolrs = [x for x in eolrs if x in _exist] or [e0]
        moved = _shift_model_ie_seq(conn, model_id, eolrs, seg, zone, after, +1,
                                    stage_id=sid)
        new_seq = after + 1
        for e in eolrs:
            conn.execute(
                'INSERT INTO model_ie_process(model_id,eolr,segment,zone,seq,stage_id,'
                "updated_by,updated_at) VALUES(?,?,?,?,?,?,?,datetime('now'))",
                (model_id, e, seg, zone, new_seq, sid, user or ''))
        conn.commit()
        return {'ok': True, 'seq': new_seq, 'inserted': len(eolrs), 'renumbered': moved,
                'stage_id': sid}
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── ★★Model 路 · 分區匯入(S8,Jim 2026-08-18 逐字;C-633)────────────────────
#
#   ★★為什麼不能直接用 header 路那一支(`import_ie_zone()`)—— ★C-632 查過才寫:
#     那一支寫的是 `ie_process`(header 路,★沒有 stage_id/EOLR 版本觀念),
#     ★而【最終界面 = Model 路】的 IE 在 `model_ie_process`
#     (★鍵含 stage_id;★源頭欄只存一份 `eolr = CANON_EOLR`;★實際人數在另一張表)。
#     ★C-632 實得:★分區上的「匯入」鍵命中 **0/23**,★而同頁看得見的可點節點
#     45/23/21/23 ⇒ ★不是抓不到東西,★是【★只有這個入口不存在】。
#   ★★語意★照 header 路那一支的形狀寫,★不另發明第二種「匯入」——
#     ★但★插入規則★依 Jim 逐字(S8-3)是【★接在後面】,★不是覆蓋:
#     header 路那一支是 soft-delete 目標分區後整批覆蓋,
#     ★Jim 這次逐字:「★原本已經有的資料不要去動,★從後面開始插入」。
#     ⇒ ★兩支的【插入規則】不同是★工單指定的,★不是漏了對齊。

MIP_IMPORT_SKIP_COLS = (
    # ★鍵欄與稽核欄:由【目前這一版】自己決定,★不從來源帶
    'id', 'model_id', 'eolr', 'segment', 'zone', 'seq', 'stage_id',
    'updated_by', 'updated_at', 'row_eolr',
    # ★★S8-4 逐字:【公式欄(標準時間/理論人數)★不複製值】——
    #   ★由目前這一版的公式自己算。理由(工單原文):目標版的 TT 可能不同(60 vs 120),
    #   ★複製值會把來源版的算法帶進來,★而畫面上兩者長得一模一樣(D-25 要防的形狀)。
    'standard_time',
    # ★理論人數不落庫(衍生欄);post 欄群的理論人數同理 —— ★列在這裡是為了讓
    #   「哪些欄不帶」在★一個地方看得完,★不必去別處推。
    'post_marking_theory', 'post_skiving_theory', 'post_attach_theory',
    'post_edge_theory', 'post_heat_theory', 'post_polish_theory',
    # ★每一版各一組的值(F-076/C-511):★不走欄,★走 `model_ie_row_actual`
    #   與 `model_ie_post_actual` —— 見 `import_model_ie_zone()` 裡那一段。
    'actual_operators',
    'post_marking_actual', 'post_skiving_actual', 'post_attach_actual',
    'post_edge_actual', 'post_heat_actual', 'post_polish_actual',
    'post_marking_act', 'post_skiving_act', 'post_attach_act',
    'post_edge_act', 'post_heat_act', 'post_polish_act',
)


def _mip_import_copy_cols(conn):
    """匯入要逐欄搬的欄 ＝ `model_ie_process` 真實欄 − `MIP_IMPORT_SKIP_COLS`。

    ★★不手抄清單(F-158 同一條理由:★手抄的清單會腐爛)——
      ★schema 之後多一欄,★匯入自動跟著搬;★要【不搬】才必須有人明寫進 skip 清單。
      ★反過來(白名單)的話,★新增欄會【安靜地】不被匯入,★而畫面上看不出來少了什麼。
    """
    have = [r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')]
    return [c for c in have if c not in MIP_IMPORT_SKIP_COLS]


def _search_norm(s):
    """搜尋比對用:NFKC + 小寫(大小寫、全半形都不分;工單第十五項第 2 件,與 IE 總表 ie_list.html 的 norm() 同一套)。"""
    import unicodedata
    return unicodedata.normalize('NFKC', s or '').lower()


def _reg_search_norm(conn):
    """在這條連線上註冊 nfkc_lower():SQLite 的 LIKE 只對 ASCII 不分大小寫(越文 Đ/đ 等照分),所以改用正規化後 instr 比對。"""
    conn.create_function('nfkc_lower', 1, lambda s: _search_norm(s) if s is not None else '', deterministic=True)


def search_ie_model_sources(q, segment=None, zone=None, exclude_model_id=None):
    """★匯入來源的【三種找法】(S8-2 逐字:★鞋名 或 ART 或 Model)。

    回 `[{model_id, model_key, display_name, arts, match:[…], n_rows}]`
      `match`  ＝ 這一筆是被哪一種找法命中的(★鞋名/ART/Model)——
                 ★畫面要說得出「為什麼它出現在清單上」。
      `n_rows` ＝ ★該來源【這個分區】有幾筆(★給了 segment/zone 才算)。
                 ★S8-2 的例子是「選一個★有 8 筆的來源」⇒ ★筆數要在【選之前】就看得到,
                 ★否則使用者只能選了才知道是 0 筆(★S8-5「來源 0 筆要明白提示」的前一步)。
    ★空字串 → 回 `[]`(★不回整庫):Jim 逐字是「★用鞋名 或 art 或 model 去找」。
    """
    q = (q or '').strip()
    if not q:
        return []
    conn = get_conn()
    try:
        # 工單第十五項第 2 件:原 `LIKE '%q%'` 對非 ASCII 字母分大小寫、全形對不上 → 兩邊都 NFKC + 小寫後 instr 比對
        _reg_search_norm(conn)
        qn = _search_norm(q)
        rows = conn.execute(
            'SELECT m.id AS model_id, m.model_key, m.display_name FROM model m '
            ' WHERE (instr(nfkc_lower(m.display_name), ?) > 0 OR instr(nfkc_lower(m.model_key), ?) > 0 '
            '        OR EXISTS(SELECT 1 FROM ob_articles a '
            '                  WHERE a.model_id = m.id AND instr(nfkc_lower(a.art), ?) > 0)) '
            '   AND (? IS NULL OR m.id != ?) '
            ' ORDER BY m.display_name, m.model_key LIMIT 50',
            (qn, qn, qn, exclude_model_id, exclude_model_id)).fetchall()
        out = []
        ql = qn
        for r in rows:
            arts = [a[0] for a in conn.execute(
                'SELECT art FROM ob_articles WHERE model_id=? ORDER BY art LIMIT 20',
                (r['model_id'],))]
            match = []
            if ql in _search_norm(r['display_name']):
                match.append('鞋名')
            if ql in _search_norm(r['model_key']):
                match.append('Model')
            if any(ql in _search_norm(a) for a in arts):
                match.append('ART')
            n_rows = None
            if segment and zone:
                _sid = _model_active_stage(conn, r['model_id'])
                n_rows = conn.execute(
                    'SELECT COUNT(*) FROM model_ie_process '
                    ' WHERE model_id=? AND eolr=? AND segment=? AND zone=? AND stage_id=?',
                    (r['model_id'], CANON_EOLR, segment, zone,
                     _sid)).fetchone()[0] if _sid else 0
            out.append({'model_id': r['model_id'], 'model_key': r['model_key'] or '',
                        'display_name': r['display_name'] or '',
                        'arts': arts, 'match': match, 'n_rows': n_rows})
        return out
    finally:
        conn.close()


def import_model_ie_zone(model_id, eolr, segment, zone, source_model_id, user='',
                         stage_id=None):
    """★把【來源 Model 的同一個分區】那幾筆,★接在目標分區★現有那幾筆的★後面。

    ★★S8-3 逐字(★這一段是重點):
      「★原本已經有的資料 → ★不要去動(★一格都不動);★新的從後面開始插入;
        ★原本 2 筆 + 來源 8 筆 → ★執行後 10 筆,★那 8 筆在原本 2 筆的後面。」
    ⇒ ★機械形狀:`new_seq = max(現有 seq) + i + 1`,★★對舊列一句 UPDATE 都不下 ——
      ★不是「先算好新序號再重排」,★是【★根本不碰舊列】。
      ∴ 8-4「★前 X 筆逐格 bit 相同」在★結構上成立,★不必靠測試守著。

    ★不帶過來的三件(★兩件工單明寫、★一件是結構決定的):
      ① ★公式欄(標準時間) —— ★見 `MIP_IMPORT_SKIP_COLS`
      ② ★合併群 —— ★`model_ie_process_group` ★一列都不寫。
         ★理由(工單 S8-4):★群存的是【來源的序號】,★帶過來會指到錯的列。
      ③ ★來源那一版的 stage/EOLR 鍵 —— ★新列一律掛【目標這一版】。

    ★每一版各一組的值照樣帶:★實際人數走 `model_ie_row_actual`(★這一版),
      ★post 的 std 走 `model_ie_post_value`、act 走 `model_ie_post_actual` ——
      ★★post 組是【掛在 (model, 段, 分區) 上】的,★來源的 `post_op_id`
      ★在目標 Model 上不存在 ⇒ ★以【名稱】對映;
      ★★對不到的★不自己建組 —— ★建組會改動目標分區的【欄結構】,
      ★而那會連帶動到「原本那幾筆」的畫面(★S8-3 說的是一格都不動)。
      ⇒ ★改成回一個 `post_unmatched` 計數,★畫面說得出來,★不是靜默丟掉。
      ★2026-10-12(中樞 20261012 條 1,C-1397):另回 `post_missing_groups`(缺的組名逐一列出),畫面明列『有 N 格未匯入/缺的組/先建組再重匯』;
        仍不自動建組(S8-3 不變;條 8 自動建組只管舊系統導入)。

    回 `{'ok':True,'inserted':n,'before':X,'after':X+n,'first_seq':…,'last_seq':…,
         'source_model_id':…,'post_unmatched':k}`
    """
    conn = get_conn()
    try:
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():
            return {'ok': False, 'error': 'Model 不存在'}
        try:
            src_mid = int(source_model_id)
        except (TypeError, ValueError):
            return {'ok': False, 'error': '沒有選來源(實得 %r)' % (source_model_id,)}
        if not conn.execute('SELECT 1 FROM model WHERE id=?', (src_mid,)).fetchone():
            return {'ok': False, 'error': '找不到來源 Model(實得 id=%r)' % (src_mid,)}
        # ★R11/C-323:匯入也是【改這張表】—— ★鎖定版與待審版走★與改/刪/插★同一把鎖。
        #   ★漏一條等於沒鎖(★刪那一條就是這樣被抓到的)。
        _lk = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _lk:
            return _lk
        # ★鍵的驗證走【與存檔同一支】(D-42):★段別/分區在這條新路上一樣要擋得住,
        #   ★不然「匯入」會變成一條比較鬆的寫入口,★而哪一條比較鬆是安靜的。
        try:
            e0, seg, z, _v, _p = _ie_row_prepare(eolr, segment, zone,
                                                 None, None, None, None, None)
        except ValueError as ex:
            return dict({'ok': False, 'error': str(ex)}, **err_payload(ex))
        conn.execute('BEGIN')
        sid, serr = _model_stage_or_error(conn, model_id, stage_id, user)
        if serr:
            conn.rollback()
            return serr
        # ★來源那一版:★與畫面同口徑(通過版優先、否則最新)——`_model_active_stage`。
        src_sid = _model_active_stage(conn, src_mid)
        if not src_sid:
            conn.rollback()
            return {'ok': False,
                    'error': '來源 Model 還沒有任何 IE 版本(實得 stage 0 個)'}
        cols = _mip_import_copy_cols(conn)
        src_rows = conn.execute(
            'SELECT id, %s FROM model_ie_process '
            ' WHERE model_id=? AND eolr=? AND segment=? AND zone=? AND stage_id=? '
            ' ORDER BY seq' % ','.join(cols),
            (src_mid, CANON_EOLR, seg, z, src_sid)).fetchall()
        if not src_rows:
            # ★S8-5:★來源該分區 0 筆 → ★明白提示,★不得靜默什麼都不做。
            conn.rollback()
            return {'ok': False,
                    'error': '來源那個 Model 的【%s】分區一筆都沒有(實得 0 筆)——'
                             '沒有東西可以匯入' % z,
                    'inserted': 0}
        before = conn.execute(
            'SELECT COUNT(*) FROM model_ie_process '
            ' WHERE model_id=? AND eolr=? AND segment=? AND zone=? AND stage_id=?',
            (model_id, CANON_EOLR, seg, z, sid)).fetchone()[0]
        maxseq = conn.execute(
            'SELECT COALESCE(MAX(seq),0) FROM model_ie_process '
            ' WHERE model_id=? AND eolr=? AND segment=? AND zone=? AND stage_id=?',
            (model_id, CANON_EOLR, seg, z, sid)).fetchone()[0]

        # ★post 組以【名稱】對映(來源 op_id → 目標 op_id);★對不到的計數回報。
        def _ops_of(mid):
            out = {}
            try:
                for r in conn.execute(
                        'SELECT id, name_zh, legacy_key FROM model_post_op '
                        ' WHERE model_id=? AND segment=? AND zone=?', (mid, seg, z)):
                    out[r['id']] = (r['name_zh'] or r['legacy_key'] or '').strip()
            except sqlite3.OperationalError:
                pass                    # ★舊庫沒有 post 組表 → ★沒有 post 值可搬
            return out

        src_ops = _ops_of(src_mid)
        tgt_ops = {v: k for k, v in _ops_of(model_id).items()}
        src_ids = [r['id'] for r in src_rows]
        act_map = row_actual_map(conn, src_ids, e0)
        pv_map = post_values_for_rows(src_ids, conn)
        pact_map = post_actual_map(conn, src_ids, e0)
        post_unmatched = 0
        post_missing = []      # C-1397(中樞 20261012 條 1):缺的組名逐一列出(不得只報數字)
        ph = ','.join('?' * (len(cols) + 6))
        for i, r in enumerate(src_rows):
            new_seq = maxseq + i + 1
            conn.execute(
                'INSERT INTO model_ie_process'
                '(model_id,eolr,segment,zone,seq,stage_id,%s,updated_by,updated_at) '
                "VALUES(%s,?,datetime('now'))" % (','.join(cols), ph),
                [model_id, CANON_EOLR, seg, z, new_seq, sid]
                + [r[c] for c in cols] + [user or ''])
            nid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            # ★實際人數:★每一版各一組 ⇒ ★寫進【目前這一版】那張表,★不是欄。
            if r['id'] in act_map:
                row_actual_set(conn, nid, e0, act_map[r['id']], user)
            for pid, v in (pv_map.get(r['id']) or {}).items():
                tid = tgt_ops.get(src_ops.get(pid, '\x00'))
                if not tid:
                    post_unmatched += 1
                    _nm = src_ops.get(pid) or '(未命名)'
                    if _nm not in post_missing:
                        post_missing.append(_nm)
                    continue
                conn.execute(
                    'INSERT INTO model_ie_post_value(row_id,post_op_id,std,act,'
                    "updated_by,updated_at) VALUES(?,?,?,NULL,?,datetime('now'))",
                    (nid, tid, v.get('std'), user or ''))
            for k, av in (pact_map.get(r['id']) or {}).items():
                if isinstance(k, int):
                    tid = tgt_ops.get(src_ops.get(k, '\x00'))
                    if tid:
                        post_actual_set(conn, nid, e0, av, post_op_id=tid, user=user)
                elif k:
                    post_actual_set(conn, nid, e0, av, post_op_id=None,
                                    legacy_key=k, user=user)
        conn.commit()
        return {'ok': True, 'inserted': len(src_rows), 'before': before,
                'after': before + len(src_rows),
                'first_seq': maxseq + 1, 'last_seq': maxseq + len(src_rows),
                'source_model_id': src_mid, 'source_stage_id': src_sid,
                'stage_id': sid, 'segment': seg, 'zone': z, 'eolr': e0,
                'post_unmatched': post_unmatched, 'post_missing_groups': post_missing}
    except Exception as ex:
        # ★S8-5:★匯入是【一個交易】—— ★任一筆失敗全回滾(★不得只插一半)。
        try:
            conn.rollback()
        except Exception:
            pass
        return {'ok': False, 'error': str(ex), 'rolled_back': True}
    finally:
        conn.close()


def production_target_for_model(model_id):
    """該 Model 的**生産目標**（F-051：排程表取值，鍵 ＝ 部門 + ART）。

    來源 ＝ `ds04_orders.per_hour_output`（畫面 `/ds04` 的 `#fPerHour` 欄）。
    「已確認」＝ 排程表確認視窗按過（`#btnConfirm` → `toggleLock` → `ds04_lock` 有列）。

    回 {'value': float|None, 'state': str, 'detail': [...], 'note': str}
      state ＝ `ok` / `not_imported` / `not_confirmed` / `ambiguous`

    ★三條硬規則（Jim 2026-08-03）：
      1. **排程表未匯入或未確認 → 顯示「—」**，不顯示 0、不算公式。
         「還沒有這個數字」與「這個數字是 0」是兩件事，混在一起沒有人會發現。
      2. 同一 ART 在**不同部門可有不同生産目標**（F-051）。這個 Model 底下的 ART
         若在排程表上撈到**多個不同值**，回 `ambiguous` 並把 (部門, ART, 值) 逐筆列出，
         **不取第一筆、不取平均、不硬挑** —— 硬挑會憑空生出一個看起來正常的數字，
         而看起來正常的錯誤沒有人會發現（同 `split_legacy_mp_to_models` 的處置）。
      3. IE 表**不因此存下任何月度資料**（F-062：月度資料一律不得寫回 IE 表）——
         本函式是**讀取時取值**，一格都不落庫。
    """
    conn = get_conn()
    try:
        have = {r['name'] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name IN ('ds04_orders','ds04_lock','ob_articles')")}
        if not {'ds04_orders', 'ds04_lock', 'ob_articles'} <= have:
            return {'value': None, 'state': 'not_imported', 'detail': [],
                    'note': '此庫還沒有排程表（缺 %s）'
                            % '、'.join(sorted({'ds04_orders', 'ds04_lock',
                                                'ob_articles'} - have))}
        confirmed = conn.execute('SELECT COUNT(*) FROM ds04_lock').fetchone()[0] > 0
        arts = [r['art'] for r in conn.execute(
            'SELECT art FROM ob_articles WHERE model_id=?', (model_id,))]
        if not arts:
            return {'value': None, 'state': 'not_imported', 'detail': [],
                    'note': '這個 Model 底下還沒有 ART，排程表無從對應'}
        q = ('SELECT dept, art, per_hour_output FROM ds04_orders '
             ' WHERE per_hour_output IS NOT NULL AND COALESCE(is_deleted,0)=0 '
             '   AND UPPER(TRIM(art)) IN (%s)' % ','.join('?' * len(arts)))
        rows = [dict(r) for r in conn.execute(q, [a.strip().upper() for a in arts])]
    finally:
        conn.close()
    if not rows:
        return {'value': None, 'state': 'not_imported', 'detail': [],
                'note': '排程表還沒有這些 ART 的小時排量（生産目標）'}
    if not confirmed:
        return {'value': None, 'state': 'not_confirmed', 'detail': rows,
                'note': '排程表還沒按過「確認本月資料」—— 未確認的數字不往 IE 表帶'}
    vals = sorted({float(r['per_hour_output']) for r in rows})
    if len(vals) > 1:
        return {'value': None, 'state': 'ambiguous', 'detail': rows,
                'note': '這個 Model 底下的 ART 在排程表上有 %d 個不同的生産目標'
                        '（F-051：同一 ART 在不同部門可不同）—— 逐筆列出，不硬挑一個'
                        % len(vals)}
    return {'value': vals[0], 'state': 'ok', 'detail': rows, 'note': ''}


def get_model_ie_sheet(model_id, eolr, segment, stage_id=None):
    """畫面 B 一個段頁籤要畫的東西：分區 → 道，每道帶 IE 秒與**算出來的** MP。

    回 {zones:[{zone, rows:[{seq,part_name,mat_cat,standard_time,mp}], zone_mp}], seg_mp, divisor}
    ★MP 一律在這裡算，不從 DB 讀——**存了就會有人去改它**。

    ★`stage_id`（G2-3）：要看哪一版。**不帶 ＝ 有效版本**（鎖定版優先，沒有就最新）。
      沒有這一條，另存新版之後這張表會把**兩版的道混在一起畫** ——
      同一個 (分區, seq) 出現兩列，畫面看起來像「重複了」，
      而員工在上面改的那一列究竟是哪一版，沒有人說得出來。
    ★回應一律帶 `stage_id`：前端要能斷言「我看到的就是我要的那一版」
      （C-016 同型：重整後讀值前先確認帶對段）。
    """
    try:
        e = _coerce_eolr(eolr)
    except ValueError as ex:
        return {'ok': False, 'error': str(ex)}
    seg = (segment or '').strip()
    if seg not in IE_SEGMENTS:
        return {'ok': False, 'error': '段別不合法（實得 %r）' % (segment,)}
    # ★★C-509(ORDERS_20260818_1100 S1 ④)：★規格檔讀不到 / 解析失敗 → ★fail-loud。
    #   ★★不得回退到內建定義:回退之後畫面照樣畫得出一張表,★而那張表不是 Jim 的規格
    #     ⇒ ★員工在一份【錯的欄位定義】上填了一整天,★而畫面上看不出來。
    #   ★★也不得畫空白表格:空白會被讀成「這個 Model 還沒有資料」。
    #   ⇒ ★回一句看得懂的話,★由畫面顯示出來。
    if not ie_excel_ok():
        # ★★C-831(G-79 R-3):★這一句是【使用者眼睛看到的那一句】。
        #   ★C-831 實測(★拿產品那一份 `atlas_i18n.js` 與本頁 `errText()` 真的跑起來,
        #     ★不是靜態掃):語言表沒有 `err.spec.unreadable` ⇒ `errText()` 退回原句
        #     ⇒ ★★三語都顯示同一句,★而它帶著一個 Windows 路徑與 `FileNotFoundError`。
        #   ★R-3 逐字:「★譯文要講【怎麼辦】,★不是講【哪個檔開不起來】」。
        #   ★★∴ 原句改成【怎麼辦】,★而技術細節★一個字都沒有丟 ——
        #     ★它仍逐字在 `spec_error` 那一格(★給紀錄與工程用,★不上畫面)。
        #   ★`atlas_i18n.js` 的 `err.spec.unreadable` zh 欄與這一句★逐字相同(D-42)。
        return {'ok': False, 'spec_error': ie_excel_error(),
                'error': '規格來源目前讀不到,IE 欄位表暫時不能顯示。系統不會改用另一份欄位定義。請通知管理員把規格檔放回位置;放好之後重新整理本頁即可,不必重開系統。',
                'error_key': 'err.spec.unreadable'}
    # ★★C-053 之二（2026-08-15，S3 第一趟實得）：**這一行是 G-30 的第三個頭**。
    #   後端逐列的 `theory_operators` 已經對了（打粗 44 → 2.322222），
    #   ★但這個 `divisor` 回給前端之後，`recalc()` 拿它即時重算 → 畫面顯示 44÷30 ＝ 1.466667。
    #   ⇒ **API 是對的、畫面是錯的**，而使用者看的是畫面。
    #   實得（S3 第一趟）：`GET /ie?segment=stf` 回 `divisor=30.0`，而同一份回應裡
    #   每一列的 `theory_operators` 都是用 18.947 算的 —— 同一個回應**自己不自洽**。
    #   ★這正是 D-42「同一個算術有兩份實作」的第三次:mp_divisor / 就地算 / 這一行。
    div = mp_divisor(e, seg)
    # ★F-073：IE 表不再取生産目標（月度資料只屬編制表側）——連查詢都不做，
    #   留著查詢就等於留著一條「下次順手貼回去」的路。
    conn = get_conn()
    try:
        # ★★Q3 主標的：這條是 `list_ie_models()` 的雙胞胎。那條 2026-08-07 已具名，
        #   這條原封不動留著 `SELECT *` → `dict(r)` → `ie_row_derive`／`row_std`。
        #   D-42「重複即腐爛」，這次腐的是修補本身。
        sid = _model_active_stage(conn, model_id, stage_id)
        if stage_id and not sid:
            return {'ok': False,
                    'error': '指定的版本不存在，或不屬於這個 Model（實得 stage_id=%r）'
                             % (stage_id,),
                    'error_key': 'err.stage.notfound',
                    'error_args': {'stage_id': stage_id}}
        # ★★C-511:★讀的是【本尊那一列】—— ★源頭欄不隨版本分身。
        rows = conn.execute(
            'SELECT ' + mip_sheet_select(conn) + ' FROM model_ie_process '
            'WHERE model_id=? AND eolr=? AND segment=? AND stage_id=? ORDER BY zone,seq',
            (model_id, CANON_EOLR, seg, sid)).fetchall()
        # ★隨版本走的兩種值:實際人數 / post 實際人數 —— ★這裡才帶【這一版】的。
        _ids = [r['id'] for r in rows]
        _amap = row_actual_map(conn, _ids, e)
        _pamap = post_actual_map(conn, _ids, e)
    finally:
        conn.close()
    by_zone = {}
    for r in rows:
        d = dict(r)
        d['actual_operators'] = _amap.get(d['id'])
        d['_post_actual'] = _pamap.get(d['id'], {})
        # ★★C-918（G-122／10_SPEC 39-3）：★post【實際人數】隨版本走 ⇒ 出處一律是
        #   `model_ie_post_actual`，★**不是** `model_ie_process` 那一列上的 `post_*_act`。
        #   ★病灶：`model_post_op` 全庫 0 列 ⇒ `_post_dyn` 一列都掛不上 ⇒ `zone_rollup()`
        #     走【舊六欄退路】讀 `r['post_*_act']` ⇒ ★而那一欄在庫上是 NULL
        #     ⇒ ★post 的實際人數整組不見（實得：`裁斷機`／`eolr 120` 後端 4.0、畫面 4.7）。
        #   ★★【退回舊六欄】退的是**欄位清單**（哪六組），★不是**值的出處** —— 兩件事。
        #   ★這一段與 `list_ie_models()` 裡那一段**同一個形狀**（那邊早就這樣掛了）：
        #     ★∴ 修法是把兩條路對齊，★不是在 `zone_rollup()` 裡多一條分支。
        #   ★`_post_dyn` 掛得上時 `zone_rollup()` 會 `continue` 掉舊六欄那一段
        #     ⇒ ★結構上不會算兩次。
        for _k, _v in (d['_post_actual'] or {}).items():
            if isinstance(_k, str) and _k.startswith('post_'):
                d[_k + '_act'] = _v
        by_zone.setdefault(r['zone'], []).append(d)
    # ★★C-660（裁定 6）:★掛【同一分區的次一道】—— ★電腦針車那條 IF 的 FALSE 分支要用。
    #   ★上面的 SELECT 已 `ORDER BY zone,seq`;`_ie_attach_next()` 仍自己再排一次
    #   （★不依賴呼叫端的排序 —— ★依賴排序的東西一旦有人改 SQL 就會安靜地錯）。
    for _rs in by_zone.values():
        _ie_attach_next(_rs)
    # ★★D-4：掛上動態 post 值（`_post_dyn`）。**一次查完**：先撈這一段全部列的值，
    #   再依分區取各自的清單 —— 不是每列各查一次（一個 200 道的段會打 200 次庫）。
    #   ★清單為空（該分區還沒建任何 post 工序）→ **不掛 `_post_dyn`**，
    #     讓 `zone_rollup` 走舊六欄（過渡期雙寫；129 現場升級前這張表根本不存在）。
    # ★★PR-125（中樞 2026-08-06）：**畫面的 post 清單也要走動態長表**，不是只有小計走。
    #   先前 `post_fields` 讀的是 `post_fields_of(ztype)` ＝ **固定六個 key** →
    #   算得對（七組有進小計）**但畫面只畫得出六組** → 員工建七組的鞋型時
    #   **第 7 組結構上填不進去**（class-1，不是版面優化）。
    #   ∴ 這裡把每個分區的動態清單一併留下來給下面的 `post_fields` 用。
    zone_ops = {}
    if by_zone:
        _c2 = get_conn()
        try:
            _allids = [r['id'] for rs in by_zone.values() for r in rs]
            _vals = post_values_for_rows(_allids, _c2)
            for _z, _rs in by_zone.items():
                _ops = model_post_ops(model_id, seg, _z, _c2)
                if not _ops:
                    continue                      # 還沒 migrate → 舊路
                zone_ops[_z] = _ops
                for _r in _rs:
                    _rv = _vals.get(_r['id']) or {}
                    _r['_post_dyn'] = [
                        {'post_op_id': o['id'], 'seq': o['seq'], 'name_zh': o['name_zh'],
                         'name_vi': o['name_vi'], 'legacy_key': o['legacy_key'],
                         'std': (_rv.get(o['id']) or {}).get('std'),
                         # ★★C-511:★act 取【這一版】那一組,★不取本尊列上的舊值。
                         # ★op_id 找不到就用 legacy_key 再找一次 ——
                         #   ★存檔可能走舊六欄那條路(payload 沒有 op_id),
                         #   ★而它存的是同一件事。★兩條路一份輸出。
                         'act': ((_r.get('_post_actual') or {}).get(o['id'])
                                 if (_r.get('_post_actual') or {}).get(o['id']) is not None
                                 else (_r.get('_post_actual') or {}).get(
                                     o['legacy_key'] or ''))}
                        for o in _ops]
        finally:
            _c2.close()
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-506(Jim 2026-08-18,ORDERS_20260818_1000 S1)：★分區清單★一律照 Excel。
    #
    #   ★★這一段先前有三個來源在搶同一件事,★而它們互相不知道對方存在:
    #     ① `ie_zones_for(seg)` —— ★非裁斷段讀的是【舊路 `ie_process` 的 DISTINCT zone】
    #        ⇒ ★129 現場那 10,295 列用的是舊名(主流/支流/成型主區…)
    #        ⇒ ★畫面上長出來的是【舊分區名】,★而不是 Jim 的 Excel 上那 23 個。
    #     ② `for z in by_zone` 補漏 —— 真庫有列、清單沒有的分區也畫出來(★不吞資料)
    #     ③ ★`WATER_SPIDER` 無條件 append(C-051)—— ★每一頁籤都憑空多一個「水蜘蛛」分區
    #   ★★Jim 2026-08-18 逐字:「★水蜘蛛不是分區,是【其它直工】底下的一列」
    #     「★系統若有獨立水蜘蛛分區,★移除」⇒ ★③ ★整條刪掉。
    #
    #   ★改法(★不是把 ③ 註解掉就算):★Excel 定義過的段 ⇒ ★清單 = Excel 的分區與順序,
    #     ★順序也是規格(Jim 的表由上到下就是那個順序)。
    #   ★★② 保留 —— ★但★排除水蜘蛛:它不是分區,★不得因為有舊列就長回一張分區卡。
    #     ★舊列★不刪、★不吞:它們的欄(流程/實際人數)與【其它直工】逐欄相同,
    #     ★由下面的 `_fold` 併進【其它直工】顯示 ⇒ ★★資料看得到,★而分區數 = 23。
    # ══════════════════════════════════════════════════════════════════════════
    # ★★C-836(21-3 **R-3**):★原本這裡是 `if Excel 有這一段 … else ie_zones_for(seg)`
    #   —— ★而 `else` 那一條讀的是**舊表 `ie_process`**(21-3 ③)。
    #   ★21-4 說它【現在走不到】,★而【走不到】要三道守衛同時成立
    #     ⇒ ★Jim 的 Excel 少掉任何一段,★它★當場活起來。
    #   ★★∴ 兩條路★併成一條:★清單一律問 `ie_zones_for()`(★它現在只認 Excel),
    #     ★問不出來 ⇒ ★★fail-loud,★★與 L6311 那一句★同一句話、同一個 `error_key`。
    try:
        zones_order = ie_zones_for(seg)
    except IeSpecUnavailable as _zerr:
        return {'ok': False, 'spec_error': str(_zerr),
                'error': '規格來源目前讀不到,IE 欄位表暫時不能顯示。系統不會改用另一份欄位定義。請通知管理員把規格檔放回位置;放好之後重新整理本頁即可,不必重開系統。',
                'error_key': 'err.spec.unreadable'}
    # ★水蜘蛛的舊列 → 併進【其它直工】(★它在 Excel 上就是那一區的一列)
    if WATER_SPIDER in by_zone:
        _ws = by_zone.pop(WATER_SPIDER)
        _tgt = by_zone.setdefault(OTHER_DIRECT, [])
        _base = max([r.get('seq') or 0 for r in _tgt] or [0])
        for _k, _r in enumerate(_ws):
            _r['zone'] = OTHER_DIRECT
            _r['seq'] = _base + _k + 1
            _tgt.append(_r)
    for z in by_zone:
        if z not in zones_order and z != WATER_SPIDER:
            zones_order.append(z)          # 真庫有、清單沒有的分區也要出現，不吞掉
    out = []
    seg_theory = seg_actual = 0.0
    seg_actual_missing = 0          # 禁止頂替(1045 條 1):未填實際人數的列數
    seg_ie_sec = 0.0
    seg_has_actual = False
    # ★★C-103（B1／G-37）：一次查好這一版的合併群,迴圈內只查表不查庫（避免 N+1）。
    #   ★取不到版本（stage 為 None）→ 空 dict,行為與 C-103 之前逐位元相同。
    _mgroups = {}
    if sid:
        # ★`conn` 在本函式前段(取工序列那一段)已經 close ——
        #   ★這裡★不能沿用它,照本檔既有的 `_c2 = get_conn()` 形狀自己開一條。
        _c3 = get_conn()
        try:
            for _g in model_ie_groups(_c3, model_id, sid, eolr=e):
                _mgroups.setdefault((_g['segment'], _g['zone']), []).append(_g)
        except sqlite3.OperationalError:
            # ★只吞【舊庫沒有 M039 兩張表】這一種(no such table),其餘一律往上拋。
            #   ★★第一版寫成 `except Exception` ＋ 變數名打錯(`eff_stage` 這個名字
            #     在本函式裡★根本不存在)⇒ NameError 被吞掉 ⇒ 合併【安靜地不生效】:
            #     8-2/8-3 都過(群與人數真的寫進去了),★只有 8-4 小計不動 ——
            #     而 8-9「小計回 X0」還因此變成【假過】(它從頭到尾就沒離開過 X0)。
            #   ★這正是本輪剛立的鐵則 7 要防的形狀,而我自己當場又犯一次:
            #     ★bare except 把「我寫錯變數名」偽裝成「這個庫沒有這張表」。
            _mgroups = {}
        finally:
            _c3.close()

    for z in zones_order:
        rs = []
        ztype = zone_type_of(seg, z)
        zcols = get_zone_cols(seg, z)
        zposts = post_fields_of(ztype)
        # ★★PR-125：這個分區有沒有動態 post 清單？有就**以它為準**（可以是 7、8 組）。
        #   ★key 的取法：優先用 `legacy_key`（前 6 組沿用 `post_marking` 等舊 key，
        #     既有畫面/測試/存檔路徑零影響），**沒有 legacy_key 的新組才用 `op<id>`**。
        #     這一條就是「新舊並存不分岔」的關鍵：同一個 key 在畫面、payload、存檔口
        #     **是同一個字串**，不會出現「畫面填的與庫裡存的對不起來」（本裁定的紅向①）。
        dyn_ops = zone_ops.get(z) or []
        # ★★C-512:★Excel 說了這一區有哪幾組 post —— ★沒有就一組都不畫。
        _xp = excel_post_groups(seg, z)
        if _xp is not None and not _xp:
            dyn_ops = []              # Excel 說這一區沒有 post 欄群(EMMA/YINGHUI…)⇒ 不畫(結構,不是預設)
        if dyn_ops:
            zpost_meta = [{'key': (o['legacy_key'] or ('op%d' % o['id'])),
                           'label': o['name_zh'], 'label_vi': o['name_vi'],
                           'op_id': o['id'], 'seq': o['seq']} for o in dyn_ops]
        else:
            zpost_meta = []           # ★C-1382:沒有 model_post_op ⇒ 沒有 post 欄(不再退回寫死預設)
        # ★F-047：分區 IE 秒 ＝ 各道標時 ＋ post 橫向工序欄群的標時；
        #   ★小計一律走 `zone_rollup()`（D-42 單一表述律）——本迴圈只負責「每一格畫什麼」，
        #     **不再自己累加**。先前這裡有一份累加、`list_ie_models()` 有另一份，
        #     於是 F-047／M032 修了這裡、那裡原封不動 → 同一個段在兩個畫面數字不同。
        # ★C-103：合併群的合計人數【只計一次】(規格 3-4);未入群的照自己的。
        roll = zone_rollup(by_zone.get(z, []), e, seg, z,
                           groups=_mgroups.get((seg, z)))
        z_theory = roll['theory']
        z_actual = roll['actual'] if roll['actual'] is not None else 0.0
        z_ie_sec = roll['ie_sec']
        z_has_actual = roll['has_actual']
        for r in by_zone.get(z, []):
            d = ie_row_derive(r, e, seg, z)   # ★帶分區才分派得到 F-022 的三套算法
            th = d['theory_operators']
            ac = r['actual_operators']
            row = {
                'seq': r['seq'], 'part_name': r['part_name'], 'mat_cat': r['mat_cat'],
                # 源頭欄（人填）
                'normal_time': r['normal_time'], 'allowance_pct': r['allowance_pct'],
                'standard_time': r['standard_time'],
                'actual_operators': ac,                 # ★人工判斷欄
                # 衍生欄（讀取時算，不落庫）
                'standard_time_calc': d['standard_time_calc'],
                # ★F-131 回退後**目前一律 None**（＝所有分區的正常時間都是手填，
                #   呼叫端沿用上面的 `normal_time` 存值）。呼叫端一律 `_calc or 存值`。
                'normal_time_calc': d['normal_time_calc'],
                # ★★生産目標：**帶鍵**（中樞 2026-08-06 裁 PR-122）。
                #   理由（中樞原文）：它是取值欄，F-051 已作廢、改為 **F-104 的 `3600÷標時`**
                #   （工序層衍生），**前端要顯示就要拿得到**。
                #   ★**帶鍵但值可為 `null`**：標時空或 0 時 `ie_row_derive()` 回 None
                #   （F-105：不得除以 0、不得填 0 頂替）→ 畫面顯示「—」。
                #   ★`F-073`（整欄移出）在此正式失效；原文一字未動，以 F-104 ＋ PR-122 為準。
                #   ★與排程表的「小時排量」**不同層**：後者訂單層、每月變，
                #     仍由 `production_target_for_model()` 供編制表側，這裡不碰。
                'theory_operators': th,
            }
            # ★★C-050 之五（2026-08-15，S3 第二趟實得）：這裡原本是一份**手抄的鍵清單**，
            #   它漏掉了 M036／Q4 B 批補的七個源頭欄與三個衍生欄。
            #
            #   ★病灶形狀（比「畫面上沒有」更糟，是**靜默資料遺失**）：
            #     ①第一次存檔:值真的寫進 DB（後端沒問題，本輪已逐格實證）
            #     ②讀回來時這一份清單沒帶那幾個鍵 ⇒ 畫面那幾格渲染成**空的**
            #     ③使用者按第二次存檔 ⇒ 空格被當成「清空」送回去 ⇒ **DB 那幾欄被寫成 NULL**
            #   ⇒ 員工填的東西在第二次存檔時安靜地不見了，而畫面上完全看不出來。
            #   實得（S3 第二趟）：ATOM 的 `machine_cut_time`、電腦針車的四個源頭欄
            #   在跑完之後 DB 全是 NULL，而直接呼叫 `save_model_ie_rows()` 明明存得進去。
            #
            #   ★這與 `saveAll()` 那一段註解記的是**同一種病的另一半**：
            #     那邊是「送不出去」，這邊是「讀不回來」。兩邊都靠手抄清單，兩邊都會過期。
            #     ∴ 修法一樣：**不再有第二份清單** —— 由 `get_zone_cols()` 機械推導。
            #   ★`zcols` 就是這一區畫面上真的要畫的欄（含 `ZONE_EXTRA_COLS` 與
            #     `ZONE_DERIVED_COLS`）。欄一旦畫得出來就帶得出去，
            #     「補一欄要記得改這裡」這件事**結構上消失**。
            #   ★衍生欄（`ZONE_DERIVED_COLS`）不在 DB 裡 → 從 `d`（取值鏈輸出）取；
            #     其餘從 DB 列 `r` 取。兩者都拿不到才給 None。
            _extra_keys = set(zcols or ()) | {
                'process_name', 'process_name_vi', 'process_name_zh',
                'machine', 'equipment_type', 'machine_qty', 'remark',
                'machine_segment',          # ★2026-10-07:這台機器實際所屬的段(兩個下拉的第一層)
                # ★★併發用的版本戳（劇本幕七 7-4）：畫面讀到這一道時是哪一版。
                #   存檔時原樣送回 `base_updated_at`，後端比對 → 對不上代表
                #   **在你編輯的期間有別人存過**，這時候寫下去就是無聲覆蓋同事的東西。
                #   ★不帶出來就沒有判準：先前這兩欄整個不在回應裡，
                #     ∴「兩人同時改」在結構上**不可能**被偵測到（只能後到者贏）。
                'updated_at', 'updated_by'}
            for k in _extra_keys:
                if k in row:                      # 上面已經給過值的（標時/理論…）不覆蓋
                    continue
                if k in d:                        # 衍生欄：取值鏈算出來的
                    row[k] = d[k]
                else:
                    row[k] = r[k] if k in r.keys() else None
            # ★併發判準本體：內容版本戳。存檔時原樣送回 `base_row_version`。
            #   `updated_at` 只有秒精度，同一秒內的兩次寫入判不出來（本輪實測踩過）。
            row['row_version'] = ie_row_version(r)
            # ★裁斷橫向多工序欄群：每工序 _std（源頭，手填）＋ _ops（衍生＝_std÷eolrDiv，鎖死）
            #   ★只帶該分區真的有的那幾組（post_fields_of）——沒有的組**不出現在資料裡**，
            #     畫面才畫得出「不一定都有」的空白格，而不是渲染成 0 或空輸入框。
            # ★★PR-125：值的來源跟著清單走 —— 有動態清單就讀 `_post_dyn`（長表），
            #   沒有才讀舊六欄。**兩條路的輸出鍵完全一樣**（`<key>_std/_ops/_act`），
            #   畫面因此不必知道自己在哪一條路上（版面不硬編，本檔 :173 原則）。
            dyn_by_key = {}
            if dyn_ops:
                for pv in (r.get('_post_dyn') or []):
                    k = pv.get('legacy_key') or ('op%d' % pv['post_op_id'])
                    dyn_by_key[k] = pv
            for meta_p in zpost_meta:
                base = meta_p['key']
                if dyn_ops:
                    pv = dyn_by_key.get(base) or {}
                    sv = pv.get('std')
                    row[base + '_act'] = pv.get('act')
                else:
                    sv = r[base + '_std'] if (base + '_std') in r.keys() else None
                row[base + '_std'] = sv
                p_ops = (sv / div) if sv is not None else None
                row[base + '_ops'] = p_ops
                # ★錯一（class-1，M032）：post 工序也有**實際人數**（人工判斷欄）。
                #   先前每個 post 工序只有 標時＋理論人數 兩欄，沒有實際人數 →
                #   分區/段的實際人數**結構上就漏掉整個橫向工序群**（裁斷段 225.6 秒裡
                #   180 秒在 post 欄群），而 F-052 的「ART 段 MP ＝ 該段實際人數加總」
                #   正是吃這個數字 → 編製表跟著錯。這是 F-047 那個病的另一半：
                #   F-047 補理論人數那一半，本條補實際人數那一半。
                # ★這裡只**帶出這一格要畫什麼**；`_std`／`_act` 進不進小計由
                #   `zone_rollup()` 一家決定（紅向也改抽那裡，見該函式）。
                if not dyn_ops:          # 動態路的 `_act` 已在上面由 `_post_dyn` 填好
                    # ★★C-511:★舊六欄的實際人數也是【每版一組】⇒ 先讀每版表,
                    #   ★讀不到才退回本尊列上的舊值(★129 舊資料還沒搬過來時走這條)。
                    _pa = (r.get('_post_actual') or {}).get(base)
                    # ★★C-609：退路讀的是【本尊列上的舊值】——
                    #   ★庫裡那一欄叫 `<key>_actual`（M037），★不叫 `<key>_act`；
                    #   ★而 `r` 是 `sqlite3.Row` 不是 dict ⇒ ★舊寫法永遠取到 None
                    #   ⇒ ★這條退路從來沒有生效過（129 舊資料還沒搬過來時就靠它）。
                    if _pa is None:
                        _lk = base + '_actual'
                        try:
                            _pa = r[_lk] if _lk in r.keys() else None
                        except Exception:
                            _pa = r.get(_lk) if isinstance(r, dict) else None
                    row[base + '_act'] = _pa
            rs.append(row)
        seg_theory += z_theory
        seg_ie_sec += z_ie_sec
        if z_has_actual:
            seg_actual += z_actual; seg_has_actual = True
        seg_actual_missing += roll.get('actual_missing', 0)
        out.append({'zone': z, 'rows': rs,
                    # ★★C-507:★這一區每一欄在 Excel 上顯示幾位小數(★畫面照它顯示)。
                    'col_dec': zone_col_decimals(seg, z),
                    # ★欄位規格隨分區走（C-007b）：畫面照這個畫，**不得硬編欄數**。
                    #   分區決定欄，不是版面決定欄。
                    'zone_type': ztype,
                    # ★★C-711（2026-08-20，N14）：**畫面欄清單不帶 post 欄群**。
                    #   規格 `M1_IE/10_SPEC.md` §2-2 寫的是「結構 B ＝ **14 基本欄 ＋ post 欄群**」
                    #   —— 兩件事，不是一份清單。而 `get_zone_cols()` 是**資料層**清單，
                    #   裁斷機那 18 個 `post_*_std/_theory/_actual` 是 `model_ie_process` 上的真欄，
                    #   資料層要它們（`_stage_cells()` L4437、`_extra_keys` 下面那一段都靠它取值）
                    #   ∴ **不動 `zcols` 本身**，只在送去畫面的這一格濾掉。
                    # ★為什麼是缺陷不是風格：畫面畫 post 欄群走的是 `post_fields`（另一條路），
                    #   `cols` 裡那 18 個 key **沒有 `COL_META`** → 被 `if(!m) return;` 靜默丟掉，
                    #   而 `ie_model_edit.html` L1186
                    #   `total = SEQ_COL_COUNT + cols.length + posts.length*POST_SUB.length`
                    #   **把它們算了兩次**（一次在 `cols.length`、一次在 post 群），只畫得出一次。
                    #   ⇒ 分區標題列 `colspan` 多 18。
                    # ★D1 真畫面實得（C-710，站 5140、editor 真登入、真 DOM）：
                    #   裁斷機 `tr.zone-h` 48 / `tr.hdr1` 48 / `tr.hdr2` **30** / tbody 30；
                    #   分區小計「理論人數」離它該對齊的欄 **1,780px**、「實際人數」**1,758px**；
                    #   ★對照組同頁另外 8 個分區差全部 **0**（`get_zone_cols` 帶 post_ 的**只有裁斷機**）。
                    # ★`post::` 一併濾：`_stage_cells()` L4437 對同一份清單已經是這樣處理的，
                    #   兩個消費者對同一個來源用同一條界線，不是各自加防呆。
                    # ★★C-712（N21）：界線收斂成具名的 `screen_cols()`，**測試與這裡用同一支**
                    #   —— 原本這裡是就地濾（C-711），測試若自己再濾一次就成了第二份清單。
                    #   ★`None` 原樣送出去，**不轉成 `[]`**：`get_zone_cols()` 對未知分區
                    #   是 fail-loud 回 `None`（規格 1-2-d），把它變成空清單就等於把
                    #   「這一區我不認得」偷偷改寫成「這一區沒有欄」—— 那正是 1-2-d 要防的。
                    'cols': screen_cols(seg, z),
                    # ★★PR-125：清單以**動態長表**為準（可 7、8 組），沒有才退回靜態六組。
                    #   `op_id` 一併帶出來 —— 存檔口要靠它寫 `model_ie_post_value`，
                    #   前端才不必自己去猜「這一組對應庫裡哪一列」。
                    'post_fields': zpost_meta,
                    'post_source': 'dynamic' if dyn_ops else 'none',
                    # ★C-1382:這一區「結構上可以有 post 組」(Excel 資料頁籤有 post 欄群)—— 沒有任何組時畫面仍要給「＋工序組」入口,
                    #   否則沒有清單的 Model 永遠加不出第一組。
                    'post_capable': bool(_xp),
                    # ★★C-320（2026-08-17，BT-17／BT-18）：★`std_source` 重新定義。
                    #   ★★改前:裁斷機 `formula_cut`、★其餘裁斷區一律 `manual`、其他段 `formula_allowance`
                    #     ⇒ ★前端看到 `manual` 就把【標準時間】畫成★**黃底手填格**
                    #       (`if(c==='standard_time' && stdSrc==='manual') m={k:'src'}`)
                    #     ⇒ ★★裁斷手工／移印／轉印／ATOM 等 7 個分區的標時★是【人填的】。
                    #   ★★而 Excel 上★**沒有任何一個分區的標準時間是手填** ——
                    #     22 個有標時欄的分區,★22 條公式逐字都是 `正常時間 ×(1+寬放率/100)`
                    #     （機械證據:執行期讀 Excel 的性質欄,公式數逐區對得上）
                    #   ★實得(S9-1 真畫面):移印 標準時間 ★畫面讀回空白,★而理論人數 0.333333
                    #     (= 正常時間 10 ÷ 30,★寬放沒進來)／ Excel 應為 11.0 與 0.366667。
                    #   ★∴ ★`manual` 這個值★對 Excel 定義過的分區不再成立。
                    # ★三個值的分工（★差別只在【正常時間怎麼來】,★標時一律乘寬放）:
                    #   `formula_cut`     裁斷機:正常 = (3600/標準刀數/層數/連刀)*片數/雙
                    #   `formula_machine` ATOM/EMMA/Laser/YINGHUI:正常 = 機器切割時間/層數*片數/雙
                    #   `formula_allowance` 其餘:正常 = ★手填（或電腦針車的取差公式）
                    # ★★舊值 `manual` ★保留在前端（`zoneStdSource` 的分支還在）——
                    #   ★129 舊路 header 那條線還在用它,★拔掉會動到不該動的東西（F-032）。
                    'std_source': (
                        'formula_cut' if (seg == 'cutting' and z == '裁斷機')
                        else 'formula_machine' if (seg == 'cutting'
                                                   and z in ('ATOM', 'EMMA', 'Laser', 'YINGHUI'))
                        else 'formula_allowance' if (seg, z) in excel_zone_keys()
                        else 'manual' if seg == 'cutting'
                        else 'formula_allowance'),
                    # ★2026-10-09 夜間工單 1-2:這一分區的【正常時間】在規格是手填還是公式(依據 10_SPEC_欄位.csv「性質」欄,
                    #   = Excel 四頁籤;D-25:公式欄灰底鎖死)。給畫面判斷「該不該鎖」,不在版面硬編分區名(同 :173 原則)。
                    #   不在 Excel 上的舊名分區回 None ⇒ 畫面維持原行為。
                    'normal_time_nature': (_XLS.excel_col_nature(seg, z, 'normal_time') if ie_excel_ok() and (seg, z) in _XLS.EXCEL_ZONE_COLS else None),
                    'zone_theory': z_theory,       # ★C-951/42-2:輸出不取位
                    # ★F-047：分區 IE 秒／雙（各道標時＋post 欄群標時）——編製表倒推的輸入口徑。
                    #   zone_theory ＝ zone_ie_sec ÷ (3600÷EOLR)，兩者同源，畫面兩格都要對得上。
                    'zone_ie_sec': z_ie_sec,       # ★C-951/42-2:輸出不取位
                    # ★分區實際人數 ＝ 該分區各筆實際人數的**活加總**
                    'zone_actual': z_actual if z_has_actual else None,   # ★C-951/42-2
                    'zone_actual_missing': roll.get('actual_missing', 0),   # 1045 條 1:這一區有幾列未填實際人數(不頂替、不計入)
                    # ★★C-110（2026-08-16，B1／G-37）：**把合併群一起回給畫面**。
                    #   實得：`_mgroups` 早就算出來了（本函式 L4692-4699），也已經餵給
                    #   `zone_rollup(groups=…)` 讓小計只計一次（C-103）——
                    #   ★但它**沒有出現在回應裡**，∴ 畫面畫不出「這個分區有哪些群」，
                    #   更畫不出「解除合併」的入口（規格 8-9 要的那個）。
                    #   ⇒ 後端算對了、前端看不到 —— 正是 09_失敗紀錄 第 21 次的形狀
                    #     （同一件事後端有、前端沒有 ⇒ 員工做不到）。
                    #   ★只是把**已經算好**的值放進回應：不新增查詢、不動小計、不改任何公式。
                    'groups': _mgroups.get((seg, z)) or [],
                    'zone_mp': z_theory})              # 舊欄名保留（相容既有畫面/測試）★C-951/42-2
    return {'ok': True, 'model_id': model_id, 'eolr': e, 'segment': seg,
            # ★G2-3：**回應一定要說出這是哪一版**。少了它，前端切版後
            #   只能相信「我送了什麼就拿到什麼」——而 C-016 已經踩過一次
            #   「以為帶對段、其實沒帶」的坑（重整後讀到的是別的東西）。
            'stage_id': sid,
            'divisor': div, 'zones': out,
            # ★F-073：生産目標的值與狀態**不再隨 IE 表回去**（月度資料不進地基側）。
            #   需要它的是編制表側，那邊自己呼叫 production_target_for_model()。
            'seg_theory': seg_theory,       # ★C-951/42-2:輸出不取位
            'seg_ie_sec': seg_ie_sec,       # ★C-951/42-2:輸出不取位
            # ★段實際人數 ＝ 各筆實際人數的**活加總**（不落庫、不寫死、不取第一筆）
            'seg_actual': seg_actual if seg_has_actual else None,   # ★C-951/42-2
            'seg_actual_missing': seg_actual_missing,              # 1045 條 1:段內未填實際人數的列數
            'seg_mp': seg_theory}                      # 舊欄名保留 ★C-951/42-2


def get_model_mp_derived(model_id, eolr, stage_id=None):
    """該 Model 該 EOLR 的四段 MP —— **全部由 IE 秒算出來**（衍生，不存）。

    ★沒有任何一道 IE 秒的段 → 該段回 None（未填），**不回 0**：
      「0 個人力」與「還沒輸入」是兩件事，混在一起沒有人會發現。
    ★`stage_id`（G2-3）：不帶 ＝ 有效版本。**這是加總，不限版就是直接翻倍**
      （另存一版 → 每段 MP ×2，而且沒有任何錯誤訊息）。
    """
    try:
        e = _coerce_eolr(eolr)
    except ValueError:
        return None
    div = mp_divisor(e)
    conn = get_conn()
    try:
        sid = _model_active_stage(conn, model_id, stage_id)
        # ★★C-053／C-050／C-051（2026-08-15）：**要帶 `zone`**。
        #   下面 `ie_row_derive()` 先前只餵 `(row, eolr)` —— 沒有 segment、沒有 zone ⇒
        #     · STF 段用 CSA 除數（G-30）
        #     · 電腦針車的正常時間衍生鏈拿不到分區 → 整道算 None（G-31）
        #     · 水蜘蛛的理論人數鏡射拿不到分區 → 段合計少 9 人（G-28）
        #   ★三個缺口在這一支**同時**發作，而它是【段層 MP】的來源 ——
        #     也就是編制表取數會讀到的那個數字。∴ 這一行漏帶參數的代價最大。
        # ★★C-511:★本尊列 + 這一版的實際人數(★不再各讀各的那一組列)。
        # ★★C-720（N3）：★這一支的具名欄清單★少了電腦針車那條 IF 要讀的
        #   `machine_time` / `bobbin_change_time`，也少了排序用的 `seq`。
        #   ★缺欄的症狀不是報錯，是【安靜地換一條鏈】：
        #     `row_normal_time()` 的守衛「四項缺一即 None」→ 回 None
        #     → `row_std()` 退回 `f('normal_time')` 讀 **DB 存值**
        #     → 段層 MP 拿到的是【手填殘值】算出來的數字，
        #       而編輯頁那條路（`get_model_ie_sheet()` 走 `mip_sheet_select()`，欄是齊的）
        #       算的是【規格書那條 IF】—— ★同一個 Model 的同一段，兩個畫面兩個數字。
        #   ★實得（C-720 隔離庫，真列 id=17 補上唯一缺的 `bobbin_change_time`）：
        #     段層 MP `theory['stitching']` = **4.65**　／　編輯頁 `seg_theory` = **0.9975**
        #   ★而【段層 MP 就是編制表取數會讀到的那個數字】（見上方 C-053 原註），
        #     ∴ 錯的是拿去排人力的那一個。
        # ★`_ie_attach_next()`：C-660 那條 IF 的 FALSE 分支指向【同分區依 seq 的次一道】，
        #   本支先前★沒有掛 `_next_row` ⇒ FALSE 分支永遠當「沒有下一列」。
        #   ★掛法與 `get_model_ie_sheet()` 同形（分區各排各的），★算術仍只在
        #   `row_normal_time()` 一處（D-42 單一表述律）。
        rows = [dict(r) for r in conn.execute(
            'SELECT id,segment,zone,seq,normal_time,allowance_pct,standard_time,'
            'actual_operators,pairs_per_bobbin,manual_time,clamp_change_time,'
            # ★★C-909(37-4):★補上 `row_eolr` —— ★這一支要換算,就得拿得到【該製程 EOLR】。
            #   ★缺這一欄的症狀不是報錯,是【安靜地換一條鏈】(C-720 同一個病):
            #     `_row_eolr_divisor()` 讀不到 → 一律退回 `ROW_EOLR_DEFAULT`(190),
            #     ★哪天有人把某一列的 `row_eolr` 改成別的值,★這一支算出來的還是 190。
            #   ★實得(2026-09-04 station.db):`row_eolr` 非 NULL **10** 列,★值全是 190
            #     ⇒ ★★補這一欄★不改變任何一格現有數字(★段層 MP 一位小數都沒動)。
            'machine_time,bobbin_change_time,row_eolr '
            'FROM model_ie_process WHERE model_id=? AND eolr=? AND stage_id=?',
            (model_id, CANON_EOLR, sid)).fetchall()]
        _am = row_actual_map(conn, [r['id'] for r in rows], e)
        for r in rows:
            r['actual_operators'] = _am.get(r['id'])
    finally:
        conn.close()
    _by_zone = {}
    for r in rows:
        _by_zone.setdefault((r['segment'], r['zone']), []).append(r)
    for _rs in _by_zone.values():
        _ie_attach_next(_rs)
    # ★逐筆算再加總——不是把整段的秒數 SUM 起來除一次。
    #   兩者在「每筆寬放率不同」時**結果不一樣**，而逐筆才是規格書那條鏈。
    th_sum, th_n = {}, {}
    ac_sum, ac_n = {}, {}
    # ★★C-909(規格 37-4):★Model 總 MP —— ★★那五個製程加的是【換算後 MP】,★不是它自己那個。
    #   ★★逐【列】換算,★不是逐【段】:成型UV 在 `assembly` 段裡面 ⇒ 段層的粒度切不出它
    #     ⇒ ★段層換算會把差額報得比實際小(★C-907 探針就是卡在這一點)。
    #   ★兩個口徑各算各的(理論／實際)—— ★兩者本來就是兩欄,★不互相頂替。
    tot = {'theory': 0.0, 'actual': 0.0}
    tot_n = {'theory': 0, 'actual': 0}
    tot_missing = []                 # ★量不到的那幾列(★指名,★不補 0)
    ac_miss = {}                     # 1045 條 1:各段未填實際人數的列數
    for r in rows:
        seg = r['segment']
        d = ie_row_derive(dict(r), e, seg, r['zone'])     # ★C-053：帶段與分區
        if d['theory_operators'] is not None:
            th_sum[seg] = th_sum.get(seg, 0.0) + d['theory_operators']
            th_n[seg] = th_n.get(seg, 0) + 1
        if r['actual_operators'] is not None:
            ac_sum[seg] = ac_sum.get(seg, 0.0) + r['actual_operators']
            ac_n[seg] = ac_n.get(seg, 0) + 1
        else:
            ac_miss[seg] = ac_miss.get(seg, 0) + 1       # 1045 條 1:未填的列不計入,另外數出來(指名缺什麼)
        # ── ★37-4:這一列要不要換算,由【它有沒有製程層 EOLR】決定(★母體見 `process_eolr_zones()`)
        pe = row_process_eolr(dict(r), seg, r['zone'])
        for kind, mp_row in (('theory', d['theory_operators']),
                             ('actual', r['actual_operators'])):
            if pe is None:                       # ★其餘製程:★不換算,原值加進去
                if mp_row is not None:
                    tot[kind] += float(mp_row)
                    tot_n[kind] += 1
                continue
            conv = mp_converted(e, mp_pph(pe, mp_row))
            if conv is None:                     # ★★量不到:★不得當成 0 加進去
                tot_missing.append({'kind': kind, 'row_id': r['id'], 'segment': seg,
                                    'zone': r['zone'], 'process_eolr': pe,
                                    'process_mp': mp_row})
            else:
                tot[kind] += conv
                tot_n[kind] += 1
    out = {'model_id': model_id, 'eolr': e, 'divisor': div, 'stage_id': sid,
           'theory': {}, 'actual': {}, 'actual_missing': {}}
    for seg in IE_SEGMENTS:
        th = th_sum.get(seg) if th_n.get(seg) else None
        ac = ac_sum.get(seg) if ac_n.get(seg) else None
        out['theory'][seg] = th
        out['actual'][seg] = ac
        out['actual_missing'][seg] = ac_miss.get(seg, 0)
        # 舊欄名保留：段層級的「人數」對外仍以段名為 key。
        # ★2026-10-12(1045 條 1):原本『實際人數優先,沒填才給理論』= 頂替,已移除;舊欄名一律就是實際人數(None = 沒填)。
        out[seg] = ac
    # ★★C-909(37-4):★★Model 總 MP —— ★加的是【換算後 MP】。
    #   ★一列都加不進去(母體全空)⇒ ★回 `None`,★★不是 0(★「沒有資料」與「0 個人」是兩件事)。
    #   ★`round(...,6)` 只在★最後輸出那一刻做一次 —— ★★加總過程是完整精度(37-4 逐字)。
    #   ★★與 `D-23` 的關係:`F-102` 已把 D-23 釐清成【★滿載率不納入 STF】,
    #     ★而 `C2B ＝ CSA ＋ Stockfitting`(F-102 逐字)⇒ ★MP 總數本來就含 STF,
    #     ★本鍵不與 D-23 牴觸;★段層四個值★一個都沒動。
    out['total_mp'] = round(tot['theory'], 6) if tot_n['theory'] else None
    out['total_mp_actual'] = round(tot['actual'], 6) if tot_n['actual'] else None
    out['total_mp_unmeasurable'] = tot_missing      # ★量不到的逐列指名(fail-loud)
    return out


# ═════════════════════════════════════════════════════════════════════════════
# ★★C-637（S14 幕 9 的 9-3；Jim 2026-08-18 逐字：「60 與 120 都有 → 兩列；只有一個 → 一列」）
#   ★依據 BT-16／C-100（已定案）：「EOLR 版本★由【操作員存檔時選擇】，★系統不自動生成」
#   ⇒ ★總表★不得再寫死兩列 —— 那等於畫面自己生成了一個【不存在的版本】。
#   ★★「真的存在」的機械定義 = ★該 Model 底下【隨版本走】的資料裡出現過的 eolr：
#       model_ie_row_actual / model_ie_post_actual        （C-511：版本只剩這兩種值）
#       model_ie_group_headcount                          （合併群的人數，逐版各配各）
#       model_ie_stage_approved / model_ie_stage_snapshot  （通過版是每個 EOLR 各一個）
#       model_mp                                          （段層 MP，逐版）
#       model_ie_process.eolr（★排除 CANON_EOLR）        （★舊庫：C-511 之前 eolr 是列的一部分）
#   ★一版都沒有 → ★回 []；★呼叫端畫【一列、EOLR 欄空白、三欄空白】，
#     ★★不是 0 列 —— 0 列會讓 Model 整個從總表上消失，而 9-2 要求它
#     【看得見且三欄空白】（沒有審核版本的 Model → 三欄空白）。
# ═════════════════════════════════════════════════════════════════════════════
def model_eolr_versions(conn):
    """{model_id: [真的存在的 eolr, ...]}。

    ★缺表（舊庫還沒 migrate）★只跳過那一個來源，不整支炸掉 ——
    ★否則一個舊庫整張總表畫不出來（與 `_has_appr` fail-open 同一個方向）。
    """
    out = {}

    def _q(sql, args=()):
        try:
            for r in conn.execute(sql, args):
                if r[0] is None or r[1] is None:
                    continue
                out.setdefault(int(r[0]), set()).add(int(r[1]))
        except Exception:
            pass
    _q('SELECT p.model_id, a.eolr FROM model_ie_row_actual a '
       'JOIN model_ie_process p ON p.id = a.row_id')
    _q('SELECT p.model_id, a.eolr FROM model_ie_post_actual a '
       'JOIN model_ie_process p ON p.id = a.row_id')
    _q('SELECT g.model_id, h.eolr FROM model_ie_group_headcount h '
       'JOIN model_ie_process_group g ON g.id = h.group_id')
    _q('SELECT model_id, eolr FROM model_ie_stage_approved')
    _q('SELECT model_id, eolr FROM model_ie_stage_snapshot')
    _q('SELECT model_id, eolr FROM model_mp')
    _q('SELECT model_id, eolr FROM model_ie_process WHERE eolr <> ?', (CANON_EOLR,))
    # ★★C-908（規格 `10_SPEC` 第 37 部 37-2；Jim 2026-09-04 15:18 逐字
    #   「eolr 出現了 190,錯誤,永遠只有 120 跟 60」）：
    #   ★★Model 層的版本清單★只准 `MODEL_EOLR`。
    #   ★★根因（★實查，不是推的）：上面那幾個來源裡，`model_ie_row_actual.eolr`
    #     是【Model 層的版本鍵】，★而它★撿到了製程層的 190
    #     （實得：`model_id=4` 的 stf 段 6 列，`s7ed` 2026-09-03 10:59 寫的）
    #     ⇒ `DISTINCT` 出來就多一版 ⇒ ★IE 總表多畫一列 `eolr=190`、
    #        雙擊帶 `?eolr=190` 進編輯頁（★而那一頁的切換鈕只有 60／120）。
    #   ★★這正是 37-1 要防的【同名不同義】：兩層共用一個欄名，
    #     ∴ 這裡★過濾的是【Model 層這一份口徑】，★不動製程層那個 190
    #     （`model_ie_process.row_eolr` ＝ 規格層的 `process_eolr`，★一格都不碰）。
    #   ★★不順手刪那 6 列：★它們是站上真的資料（STF 段的實際人數），
    #     ★刪資料不在 Jim 那一則的範圍裡 —— ★據實記進 SESSION，★不掩蓋。
    return {k: sorted(e for e in v if e in MODEL_EOLR) for k, v in out.items()}


def list_ie_models(eolrs=(60, 120)):
    """畫面 A（IE 鞋型列表）的資料：一個 Model 一塊，★【真的存在的】每個 EOLR 一列。

    ★★C-637：`eolrs` 參數★只為相容保留，★列出來的是 `model_eolr_versions()`
    算出來的【真的存在的那幾版】—— ★不再寫死 60/120 兩列（BT-16）。

    欄序（Jim 母本）：鞋名 | model | ART | eolr | cutting | stitching | Assembly。
    ★MP 全部是**算出來的**（Σ IE 秒 ÷ 除數），不從任何地方讀死值。
    ★一個 Model 收一塊、不重複：ART 清單掛在 Model 上，不隨 EOLR 重複列。
    """
    conn = get_conn()
    try:
        models = conn.execute(
            'SELECT id, model_key, display_name FROM model '
            'ORDER BY display_name, model_key').fetchall()
        arts = {}
        # ★F-031：列表頁要標「manager 分派了哪些型體給我」。分派以 header_id 為鍵
        #   （F-032：既有功能，不重造），Model 層要看得出來就得帶著它的 header_id 一起回去。
        #   只加不改（R2）：`arts` 原樣保留，`header_ids` 是新增欄。
        hids = {}
        for r in conn.execute(
                'SELECT model_id, art, header_id FROM ob_articles '
                'WHERE model_id IS NOT NULL ORDER BY art'):
            arts.setdefault(r['model_id'], []).append(r['art'])
            if r['header_id'] is not None and r['header_id'] not in hids.setdefault(r['model_id'], []):
                hids[r['model_id']].append(r['header_id'])
        # ★逐筆算再加總，不是 SUM(standard_time)：
        #   源頭已改成「正常時間 + 寬放%」，`standard_time` 多半是 NULL——
        #   照舊 SUM 那一欄的話，員工一輸入，列表就整片變「—」（實得，本輪抓到）。
        #   而且每筆寬放率可能不同，先加總再除一次本來就會算錯。
        # ★D-42 單一表述：段小計一律走 `zone_rollup()` ——**與編輯頁 `get_model_ie_sheet()`
        #   同一份實作**。先前這裡是**另一份**手寫累加，犯了兩個結構性的錯：
        #     ① `ie_row_derive(dict(r), r['eolr'])` **沒帶 segment/zone** → 分派不到 F-022
        #        的三套算法 → 裁斷機（走刀數公式、沒有 normal_time）標時一律 None，
        #        整個裁斷段的理論人數在列表頁是 None
        #        （實得：同一份資料 編輯頁 seg_theory=3.6／列表頁 theory[cutting]=None）。
        #     ② SELECT 根本沒撈 `post_*_std` → post 欄群的理論人數結構上進不來（F-047）。
        #   ★維持**單次批量查詢**再分組：129 實得 199 顆 ob_header／588 個 ART，
        #     若改成逐段呼叫 `get_model_ie_sheet()` 是 199×2×4 ≈ 1592 次查詢＋1592 次
        #     排程表取值，列表頁會垮。單一表述要的是「算術一份」，不是「查詢方式一份」。
        # ★★G2-3：**整張表一次撈 → 必須帶版本條件**。這裡是本輪最危險的一處：
        #   G2-2 的另存把 `model_ie_process` 從 N 列變成 2N 列，而這條查詢
        #   原本沒有任何版本限制 → 列表頁每一個 MP **當場翻倍**，
        #   而翻倍是安靜的（沒有錯、沒有紅字，只是每個數字都變兩倍）。
        #   用相關子查詢（`_model_eff_stage_clause`）而不是先查一次再帶參數：
        #   一次查詢裡有很多個 model_id，每一列要各自對到**自己 Model** 的有效版本。
        # ★★C-511:★源頭欄只有【一份】(本尊列,eolr = CANON_EOLR)。
        #   ★∴ 列表頁不能再用「列自己的 eolr」分組 —— ★那個欄現在恆為 0。
        #   ★改法:★本尊列撈一次,★對每一個 EOLR 版本【各套一次那一版的實際人數】。
        #   ★理論人數與 IE 秒本來就只跟【除數】有關,∴ 同一批列算兩次即可。
        # ★★C-628(S12 逐字,Jim 2026-08-18):★★IE 總表【只顯示審核通過的版本】的數字;
        #   ★沒有審核版本的 Model → ★三欄★空白。
        #   ★★先前這裡走的是 `_model_eff_stage_clause()`(有效版本 = 通過版優先,
        #     ★否則最新那一版)⇒ ★**沒送審過的草稿數字照樣出現在總表上**。
        #     ★實得(2026-08-18 幕 7):editor 填完 5 道、★還沒送審,總表就有 2.2/4.4;
        #     ★manager 按反審核之後,那兩個數字★一格都沒變 —— ★因為它們本來就不是
        #     「通過版的數字」。⇒ ★總表在說一件它證明不了的事(哪些數字是被審過的)。
        #   ★★改成【只認 `model_ie_stage_approved`】:那張表 UNIQUE(model_id, eolr),
        #     ★通過寫進去、反審核刪掉 —— ★總表跟著它走,★不再有第二份判準。
        #   ★★相關子查詢帶 `eolr` 參數:通過版是【每個 EOLR 各一個】(60 一個、120 一個),
        #     ★∴ 每個 EOLR 各撈一次自己那一版,★不能共用同一批列。
        _has_appr = bool(conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='model_ie_stage_approved'").fetchone())
        _appr_clause = ("model_ie_process.stage_id = (SELECT a.stage_id FROM"
                        " model_ie_stage_approved a"
                        " WHERE a.model_id = model_ie_process.model_id AND a.eolr = ?)")
        # ★★C-637：先算【每個 Model 真的存在哪幾版】——
        #   ★聚合也只跑這些版（沒有人存過的版本，撈了也只會是空的）。
        _ver = model_eolr_versions(conn)
        # ★2026-10-08 總表頁簽:哪幾個 (Model, EOLR) 有【已核准鎖定版】(只認 model_ie_stage_approved,與上面撈列同一條判準)
        _appr_set = set()
        if _has_appr:
            _appr_set = {(r_[0], int(r_[1])) for r_ in conn.execute('SELECT model_id, eolr FROM model_ie_stage_approved')}
        _agg_eolrs = sorted({e for v in _ver.values() for e in v})
        grp = {}
        # ★★C-918（G-121／10_SPEC 39-2）：★合併群也要帶進來 —— ★總表這一條路★漏了。
        #   ★規格 3-4 逐字「同群組小計【只計一次】…未入群的照自己的」，
        #     ★而 `zone_rollup()` 的 `groups` ★預設是 `None`，
        #     ★`groups=None` 的行為是【逐位元回到 C-103 之前】（那是它自己的 docstring）
        #     ⇒ ★★「收斂成一份函式」★不等於「兩條路算出同一個數」：
        #       ★呼叫端少帶一個具名參數，★函式不會報錯，★只是**安靜地不折抵**。
        #   ★實得（C-917 幕 9，真畫面）：`裁斷機`／`eolr 120` 總表 3.883333、
        #     編輯頁 4.0／4.7 —— ★同一個 Model 同一版同一段，★三個地方三個數字。
        #   ★★版本口徑★與上面撈列那一段★同一條（通過版優先／退回有效版本）——
        #     ★群與列**不得走兩套版本判準**，★否則會把 A 版的群套到 B 版的列上。
        _gmap = {}
        _post_ops_cache = {}
        for e_ in _agg_eolrs:
            # ★舊庫沒有這張表(migration 還沒跑)→ ★退回舊口徑,★不是整張總表變空白
            #   （與 `_model_pending_error` 對舊庫 fail-open 同一個方向：
            #     讓一個舊庫整片顯示不出來，比顯示得寬鬆更糟）。
            if _has_appr:
                _base_rows = [dict(r) for r in conn.execute(
                    'SELECT %s FROM model_ie_process WHERE %s'
                    % (MIP_ROLLUP_SELECT, _appr_clause), (int(e_),))]
            else:
                _base_rows = [dict(r) for r in conn.execute(
                    'SELECT %s FROM model_ie_process WHERE %s'
                    % (MIP_ROLLUP_SELECT, _model_eff_stage_clause()))]
            _all_ids = [r['id'] for r in _base_rows if r.get('id') is not None]
            _am = row_actual_map(conn, _all_ids, e_)
            _pm = post_actual_map(conn, _all_ids, e_)
            # ★2026-10-12 夜間工單(summary_tab_check 在真資料上抓到):總表與編輯頁的【標時】對不上——
            #   編輯頁 `get_model_ie_sheet()` 會把動態 post 組的值(長表 model_ie_post_value)掛成 `_post_dyn` 再進 `zone_rollup()`,
            #   本函式原本沒掛 ⇒ `zone_rollup()` 退回舊六欄(清空重匯後值都在長表、舊六欄是空的)⇒ 有 post 組的 Model 裁斷段標時少算
            #   (實得 Model 的裁斷段:編輯頁 722.3、總表 289.8)。同一個 rollup、同一份輸入:這裡照編輯頁掛上 `_post_dyn`。
            _vals_post = post_values_for_rows(_all_ids, conn)
            for r in _base_rows:
                rr = dict(r)
                rr['actual_operators'] = _am.get(rr.get('id'))
                _pa = _pm.get(rr.get('id')) or {}
                _kz = (rr['model_id'], rr['segment'], rr['zone'])
                if _kz not in _post_ops_cache:
                    _post_ops_cache[_kz] = model_post_ops(rr['model_id'], rr['segment'], rr['zone'], conn)
                if _post_ops_cache[_kz]:
                    _rv = _vals_post.get(rr.get('id')) or {}
                    rr['_post_dyn'] = [
                        {'post_op_id': o['id'], 'seq': o['seq'], 'name_zh': o['name_zh'], 'name_vi': o['name_vi'],
                         'legacy_key': o['legacy_key'], 'std': (_rv.get(o['id']) or {}).get('std'),
                         'act': (_pa.get(o['id']) if _pa.get(o['id']) is not None else _pa.get(o['legacy_key'] or ''))}
                        for o in _post_ops_cache[_kz]]
                for _b in ('post_marking', 'post_skiving', 'post_attach',
                           'post_edge', 'post_heat', 'post_polish'):
                    if _b in _pa:
                        rr[_b + '_act'] = _pa[_b]
                k = (rr['model_id'], int(e_), rr['segment'])
                grp.setdefault(k, {}).setdefault(rr['zone'], []).append(rr)
            # ★★C-918：這一版的合併群 —— ★版本判準與上面撈列那一段★同一條。
            #   ★`LEFT JOIN` 不是 `JOIN`（沿用 `model_ie_groups()` 的理由,M039 desc）：
            #     ★用 JOIN 會讓「群建了但這一版還沒填人數」的群★整個消失,
            #     ★而畫面上看起來就像沒合併過（★安靜地不見）。
            #   ★`headcount is None` 的群：`zone_rollup()` 只把它的 `seqs` 記進
            #     `grouped_seqs`（那幾道不重複計）、★不加人數 —— ★口徑與編輯頁逐字相同。
            _gq = ('SELECT g.model_id, g.segment, g.zone, g.seqs, h.headcount'
                   '  FROM model_ie_process_group g'
                   '  %s'
                   '  LEFT JOIN model_ie_group_headcount h'
                   '    ON h.group_id = g.id AND h.eolr = g.eolr'
                   '  WHERE g.eolr = ?')            # ★M061:群組 per EOLR——只取這一版自己的群
            if _has_appr:
                _gq = _gq % ('  JOIN model_ie_stage_approved a'
                             '    ON a.model_id = g.model_id'
                             '   AND a.stage_id = g.stage_id AND a.eolr = ?')
                _gargs = (int(e_), int(e_))
            else:
                _gq = _gq % ('  JOIN (SELECT s.model_id AS mid,'
                             '  (SELECT s2.id FROM model_ie_stage s2'
                             '    WHERE s2.model_id = s.model_id'
                             "    AND s2.stage_name NOT LIKE '~scratch~%'"
                             '    ORDER BY COALESCE(s2.is_approved,0) DESC, s2.id DESC'
                             '    LIMIT 1) AS sid FROM model_ie_stage s GROUP BY s.model_id) v'
                             '    ON v.mid = g.model_id AND v.sid = g.stage_id')
                _gargs = (int(e_),)
            try:
                for _g in conn.execute(_gq, _gargs):
                    _gk = (_g['model_id'], int(e_), _g['segment'], _g['zone'])
                    _gmap.setdefault(_gk, []).append(
                        {'seqs': [int(x) for x in json.loads(_g['seqs'])],
                         'headcount': _g['headcount']})
            except sqlite3.OperationalError:
                # ★只吞【舊庫沒有 M039 那兩張表】這一種;★其餘一律往上拋
                #   （與 `get_model_ie_sheet()` 裡那一段同一條,★不寫 bare except）。
                pass
        th_sum, ac_sum, th_n, ac_n = {}, {}, {}, {}
        miss_sum = {}    # 1045 條 1:各 (model,eolr,seg) 未填實際人數的列數
        ie_sum = {}      # ★2026-10-08 總表頁簽「標時」:各段 IE 秒合計,與編輯頁 seg_ie_sec 同走 zone_rollup()(D-42 單一表述)
        for k, zmap in grp.items():
            for z, zrows in zmap.items():
                # ★★C-918（G-121／10_SPEC 39-2）：★把該版的合併群帶進去 ——
                #   ★先前這裡是 `zone_rollup(zrows, k[1], k[2], z)`（★少帶 `groups=`）
                #   ⇒ 規格 3-4【只計一次】★在總表這一條路上★從來沒生效過。
                roll = zone_rollup(zrows, k[1], k[2], z,
                                   groups=_gmap.get((k[0], k[1], k[2], z)))
                miss_sum[k] = miss_sum.get(k, 0) + roll.get('actual_missing', 0)
                if roll['has_theory']:
                    th_sum[k] = th_sum.get(k, 0.0) + roll['theory']
                    th_n[k] = th_n.get(k, 0) + 1
                    ie_sum[k] = ie_sum.get(k, 0.0) + roll['ie_sec']
                if roll['has_actual']:
                    ac_sum[k] = ac_sum.get(k, 0.0) + roll['actual']
                    ac_n[k] = ac_n.get(k, 0) + 1
    finally:
        conn.close()
    out = []
    for m in models:
        blk = {'model_id': m['id'], 'model_key': m['model_key'],
               'shoe': m['display_name'] or '', 'arts': arts.get(m['id'], []),
               'header_ids': hids.get(m['id'], []), 'rows': [],
               # 指派前置條件:Model 為空 → 'model';Model 底下沒有 ART → 'art';可指派 → None(畫面據此顯示不可用與原因)
               'assign_block': ('model' if _blank_model_key(m['model_key']) else (None if arts.get(m['id']) else 'art'))}
        # ★★C-637（9-3）：★60 與 120 都有 → 兩列；★只有一個 → ★一列；
        #   ★★一版都沒有（剛新建的 Model）→ ★仍然畫【一列】，★EOLR 欄 None（畫面「—」）、
        #     三欄空白 —— ★不畫 0 列，★否則 Model 從總表上整個消失（9-2 要它看得見）。
        _es = _ver.get(m['id']) or []
        blk['eolrs'] = _es
        for e in (_es or [None]):
            row = {'eolr': e, 'theory': {}, 'actual': {}, 'std': {}, 'actual_missing': {},
                   'locked': (e is not None and (m['id'], int(e)) in _appr_set)}
            for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                k = (m['id'], e, seg)
                th = th_sum.get(k) if th_n.get(k) else None
                ac = ac_sum.get(k) if ac_n.get(k) else None
                row['theory'][seg] = th
                row['actual'][seg] = ac
                row['actual_missing'][seg] = miss_sum.get(k, 0)
                row['std'][seg] = ie_sum.get(k) if th_n.get(k) else None
                # ★★Jim 2026-08-19 M-2 逐字：「★三欄 ＝ **實際人數加總**，★不得減移出」。
                #   ★先前這裡是「實際人數優先，**沒填才退回理論人數**」——
                #   ★那讓總表在一格裡混了兩種東西：有人填過的是實際、沒人填過的是理論，
                #     ★而畫面上**看不出來是哪一種** ⇒ 那正是 C-628 要治的同一個形狀
                #     （總表在說一件它證明不了的事）。
                #   ★∴ 改成只認實際人數：沒人填過 → None → 畫面空白（★fmtMP()），
                #     ★不拿理論人數頂替。「不得減移出」本來就成立——本函式不碰 allocation。
                row[seg] = ac
            blk['rows'].append(row)
        out.append(blk)
    # ★④（Jim 2026-08-03 追加驗收）：**未指派 Model 的 ART 也要照原樣顯示，Model 欄空白**。
    #   病：本函式只走 `model` 表、ART 只取 `ob_articles WHERE model_id IS NOT NULL`
    #   → 129 現場 588 個 ART 有 587 個未指派、199 個既有鞋型**在列表頁上整批消失**，
    #     員工連自己要找的鞋型都搜不到（實測：拿一個未指派的 ART 去搜，命中 0 列）。
    #   ★只加不改：`models` 原樣不動，`unassigned` 是新增欄；畫面另外畫一區。
    conn = get_conn()
    try:
        un = {}
        for r in conn.execute(
                'SELECT h.id AS hid, h.model_name AS shoe, h.eolr AS eolr, a.art AS art '
                '  FROM ob_articles a JOIN ob_header h ON h.id = a.header_id '
                ' WHERE a.model_id IS NULL '
                ' ORDER BY h.model_name, h.id, a.art'):
            b = un.setdefault(r['hid'], {'header_id': r['hid'], 'shoe': r['shoe'] or '',
                                         'eolr': r['eolr'], 'arts': [], 'assign_block': 'model'})
            b['arts'].append(r['art'])
    finally:
        conn.close()
    return {'ok': True, 'models': out, 'unassigned': list(un.values())}


def split_legacy_mp_to_models(dry_run=True, user='system:split_legacy_mp'):
    """把舊層「鞋名+EOLR」(`ob_epph`) 的 MP **依 Model 拆開**搬進 `model_mp`。

    ★判準（機械，不靠人判斷）：對每一筆 (鞋名, EOLR)——
      · 底下**恰好 1 個 Model** → 可以拆：那組數字就是它的，搬過去。
      · 底下 **0 個 Model**    → 沒有對象可搬，列為 `no_model`。
      · 底下 **≥2 個 Model**   → **拆不開**，列為 `ambiguous`，**不硬分、不硬猜、不平均分**。
        *理由*：那組數字是「幾個 Model 混在一起」的結果，硬拆會**憑空生出看起來正常的數字**，
        而看起來正常的錯誤沒有人會發現——那正是這次要根治的病。
    ★**已經有值的 (model_id, eolr) 不覆蓋**：人填過的優先，搬移只補空的。
    回 {ok, moved[], ambiguous[], no_model[], skipped_existing[]}；dry_run=True 只報告不寫。
    """
    conn = get_conn()
    try:
        # ★全新安裝的庫沒有舊層表（ob_header/ob_epph 由 init_db 建，不由 migration 建）——
        #   那代表「沒有舊資料要拆」，是**正常狀態**，據實回報空報告，不是丟例外。
        have = {r['name'] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name IN ('ob_header','ob_epph','ob_articles')")}
        if not {'ob_header', 'ob_epph', 'ob_articles'} <= have:
            return {'ok': True, 'dry_run': dry_run, 'moved': [], 'ambiguous': [],
                    'no_model': [], 'skipped_existing': [],
                    'note': '此庫沒有舊層表（%s）＝全新安裝，沒有舊 MP 要拆'
                            % ('、'.join(sorted({'ob_header', 'ob_epph', 'ob_articles'} - have))),
                    'summary': {'moved': 0, 'ambiguous': 0, 'no_model': 0, 'skipped_existing': 0}}
        rows = conn.execute('''
            SELECT h.model_name AS shoe, h.eolr AS eolr,
                   e.cutting, e.stitching, e.assembly, e.stock
              FROM ob_header h JOIN ob_epph e ON e.header_id = h.id
             WHERE h.eolr IS NOT NULL''').fetchall()
        # (鞋名, eolr) → 該組底下有哪些 Model（經 ART 的歸屬指標回推）
        mdl = {}
        for r in conn.execute('''
                SELECT h.model_name AS shoe, h.eolr AS eolr, a.model_id AS mid
                  FROM ob_articles a JOIN ob_header h ON h.id = a.header_id
                 WHERE a.model_id IS NOT NULL'''):
            mdl.setdefault((r['shoe'], r['eolr']), set()).add(r['mid'])
        existing = {(r['model_id'], r['eolr'])
                    for r in conn.execute('SELECT model_id, eolr FROM model_mp')}
        moved, ambiguous, no_model, skipped = [], [], [], []
        for r in rows:
            key = (r['shoe'], r['eolr'])
            mids = sorted(mdl.get(key, ()))
            payload = {'cutting_mp': r['cutting'], 'stitching_mp': r['stitching'],
                       'assembly_mp': r['assembly'], 'stock_mp': r['stock']}
            if not mids:
                no_model.append({'eolr': r['eolr'], 'why': '該 (鞋名,EOLR) 底下沒有任何 Model'})
                continue
            if len(mids) > 1:
                ambiguous.append({'eolr': r['eolr'], 'model_ids': mids,
                                  'why': '底下有 %d 個 Model，這組數字是混在一起的，**拆不開**' % len(mids)})
                continue
            mid = mids[0]
            if (mid, r['eolr']) in existing:
                skipped.append({'model_id': mid, 'eolr': r['eolr'], 'why': '已有人填過，不覆蓋'})
                continue
            if not dry_run:
                cols = ['model_id', 'eolr'] + list(payload)
                conn.execute(
                    "INSERT INTO model_mp (%s, updated_by, updated_at) "
                    "VALUES (%s,?,datetime('now'))"
                    % (','.join(cols), ','.join('?' * len(cols))),
                    [mid, r['eolr']] + list(payload.values()) + [user])
            moved.append({'model_id': mid, 'eolr': r['eolr']})
        if not dry_run:
            conn.commit()
        return {'ok': True, 'dry_run': dry_run, 'moved': moved, 'ambiguous': ambiguous,
                'no_model': no_model, 'skipped_existing': skipped,
                'summary': {'moved': len(moved), 'ambiguous': len(ambiguous),
                            'no_model': len(no_model), 'skipped_existing': len(skipped)}}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_model_mp_for_art(art, eolr=None):
    """★取數核心（中樞定案 2026-07-29）：ART → ob_articles.model_id → 該 Model 的 C/S/A MP。
    同 Model 所有 ART 共用同一組 MP。回 None（找不到 ART/未掛 Model）；MP 各段可為 None（未填→下游 fail-loud）。
    ★不再從 ie_process 算 MP、不掛鞋名。"""
    a = (art or '').strip()
    if not a:
        return None
    conn = get_conn()
    try:
        row = conn.execute('''
            SELECT m.id AS model_id, m.model_key, m.display_name,
                   m.cutting_mp, m.stitching_mp, m.assembly_mp, m.stock_mp
            FROM ob_articles oa JOIN model m ON m.id = oa.model_id
            WHERE oa.art = ? LIMIT 1''', (a,)).fetchone()
        if not row:
            return None
        out = dict(row)
        # ★取數方向（母本定案）：ART → 所屬 Model → **該 Model 該 EOLR** 的 MP。
        #   給了 eolr 就走 (model_id, eolr) 這一組；**取不到就是取不到**，
        #   絕不回退去拿「不分 EOLR 的那組」頂替——那會讓 60 的畫面顯示 120 的數字，
        #   而畫面上看起來完全正常（正是這次要根治的病）。
        if eolr is not None:
            try:
                e = _coerce_eolr(eolr)
            except ValueError:
                return None
            mp = conn.execute('SELECT %s FROM model_mp WHERE model_id=? AND eolr=?'
                              % ','.join(_MP_COLS), (out['model_id'], e)).fetchone()
            out['eolr'] = e
            out['mp_source'] = 'model_mp' if mp else None
            for k in _MP_COLS:
                out[k] = mp[k] if mp else None
        return out
    finally:
        conn.close()


def _model_mp_map(conn):
    """★取數改接（中樞總單 A1）：一次撈出 art → 所屬 Model 的 C/S/A MP。

    等同對每個 ART 呼叫 `get_model_mp_for_art`，但共用呼叫端的 conn、只查一次
    （編製表一次要算數百列，逐列開 conn 會把取數變成 N 次連線）。
    ★未掛 Model 的 ART **不在** map 裡 → 下游拿不到值就是拿不到（fail-loud），
      **絕不回 0 頂替**：0 個人力與「還沒維護」是兩件事，混在一起沒有人會發現。
    """
    rows = conn.execute('''
        SELECT oa.art AS art, m.id AS model_id, m.model_key, m.display_name,
               m.cutting_mp, m.stitching_mp, m.assembly_mp, m.stock_mp
        FROM ob_articles oa JOIN model m ON m.id = oa.model_id''').fetchall()
    out = {}
    for r in rows:
        out.setdefault(r['art'], dict(r))
    return out


# 編製表取數用的 MP 欄名對照。
# ★刻意只有三段：編製表區塊 B 的欄就是「裁斷／針車／成型／协理给」，**沒有貼底欄**
#   （貼底走大底課，是另一條）。Model 層本身是四段（M027 補了 stock_mp，見 _MP_SEGMENTS），
#   兩者段數不同**不是矛盾**——一個是「Model 能填幾段」，一個是「編製表這張表顯示哪幾段」。
_MP_SEG_OF = {'cutting': 'cutting_mp', 'stitching': 'stitching_mp', 'assembly': 'assembly_mp'}


def _model_mp_for(mp_map, art):
    """回 (values, source, missing)：
       values  = {'cutting':v|None, 'stitching':v|None, 'assembly':v|None}
       source  = 'model'（三段都有值）／'model_partial'（掛了但有段未填）／'unmounted'（ART 未掛 Model）
       missing = fail-loud 指名清單，如 ['未掛 Model'] 或 ['cutting_mp 未填', ...]
    """
    mm = mp_map.get(art)
    if not mm:
        return {'cutting': None, 'stitching': None, 'assembly': None}, 'unmounted', ['ART 未掛 Model']
    vals, missing = {}, []
    for seg, col in _MP_SEG_OF.items():
        v = mm.get(col)
        vals[seg] = float(v) if v is not None else None
        if v is None:
            missing.append('Model %s 的 %s 未填' % (mm.get('model_key') or '?', col))
    return vals, ('model' if not missing else 'model_partial'), missing


def list_shoe_names():
    """鞋名層清單（SPEC_bianche_IE §1.4）：鞋名＝model.display_name 的分組值，非獨立表。
    回每個鞋名下的 Model 數與 ART 數（供三層 CRUD 的鞋名層列表；空鞋名不落 DB→不在此列）。"""
    conn = get_conn()
    try:
        rows = conn.execute('''
            SELECT COALESCE(m.display_name,'') AS shoe_name,
                   COUNT(DISTINCT m.id) AS model_count,
                   COUNT(DISTINCT a.id) AS art_count
            FROM model m LEFT JOIN ob_articles a ON a.model_id = m.id
            GROUP BY COALESCE(m.display_name,'') ORDER BY shoe_name
        ''').fetchall()
        return {'ok': True, 'shoe_names': [dict(r) for r in rows]}
    finally:
        conn.close()


def rename_shoe_name(old_name, new_name, user=''):
    """改鞋名（三層 CRUD 鞋名層 Edit）：該鞋名下**所有 Model** 的 display_name 一起改 old→new。
    MP 掛 Model 不掛鞋名 → 改名不動任何 MP（見 test R4）。改到既有鞋名＝顯示層併組（MP 各自保留，不合併）。"""
    o = (old_name or '').strip(); n = (new_name or '').strip()
    if not o or not n:
        return {'ok': False, 'error': '鞋名不可為空'}
    if o == n:
        return {'ok': False, 'error': '新舊鞋名相同'}
    conn = get_conn()
    try:
        cnt = conn.execute("SELECT COUNT(*) c FROM model WHERE COALESCE(display_name,'')=?", (o,)).fetchone()['c']
        if cnt == 0:
            return {'ok': False, 'error': f'鞋名「{o}」下無任何 Model'}
        conn.execute("UPDATE model SET display_name=?, updated_at=datetime('now') WHERE COALESCE(display_name,'')=?", (n, o))
        conn.commit()
        return {'ok': True, 'old': o, 'new': n, 'models_renamed': cnt}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def delete_shoe_name(name, user=''):
    """刪鞋名（三層 CRUD 鞋名層 Delete）：**空鞋名才可刪**（底下有 Model 擋，先搬/刪 Model）。
    鞋名非獨立表→空鞋名本就無 DB 列；本函式的作用是**把關**（有 Model 時明確拒絕，不靜默）。"""
    nm = (name or '').strip()
    if not nm:
        return {'ok': False, 'error': '鞋名不可為空'}
    conn = get_conn()
    try:
        cnt = conn.execute("SELECT COUNT(*) c FROM model WHERE COALESCE(display_name,'')=?", (nm,)).fetchone()['c']
        if cnt > 0:
            return {'ok': False, 'error': f'鞋名「{nm}」底下尚有 {cnt} 個 Model，請先搬走或刪除再刪鞋名', 'model_count': cnt}
        return {'ok': True, 'deleted': nm, 'note': '空鞋名（無 Model）＝已無殘留'}
    finally:
        conn.close()


def list_models():
    """所有 Model + 各自已歸屬的 ART 數（供列表/移轉目標選單；同鞋名優先由前端排序）。"""
    conn = get_conn()
    try:
        rows = conn.execute('''
            SELECT m.id, m.model_key, m.display_name, m.created_at,
                   m.cutting_mp, m.stitching_mp, m.assembly_mp, m.stock_mp,
                   (SELECT COUNT(*) FROM ob_articles a WHERE a.model_id = m.id) AS art_count
            FROM model m ORDER BY m.display_name, m.model_key
        ''').fetchall()
        # ★母本（Jim 手繪 2026-07-31）：每個 Model 底下**每個 EOLR 各一組 MP**。
        #   畫面一個 Model 展開成幾列，就照 mp_by_eolr 有幾組畫幾列。
        by_model = {}
        for r in conn.execute('SELECT model_id, eolr, %s FROM model_mp ORDER BY eolr'
                              % ','.join(_MP_COLS)):
            d = {'eolr': r['eolr']}
            d.update({k: r[k] for k in _MP_COLS})
            by_model.setdefault(r['model_id'], []).append(d)
        out = []
        for r in rows:
            m = dict(r)
            m['mp_by_eolr'] = by_model.get(m['id'], [])
            out.append(m)
        return {'ok': True, 'models': out}
    finally:
        conn.close()


def list_all_arts(unassigned_only=False):
    """所有 ART（art, header_id, 現 model_id / model_key / 鞋名）——供三層 CRUD UI 的掛 ART 選單。
    unassigned_only=True → 只回未掛 Model 的 ART。"""
    conn = get_conn()
    try:
        q = ('''SELECT a.art, a.header_id, a.model_id, m.model_key, m.display_name
                FROM ob_articles a LEFT JOIN model m ON m.id = a.model_id''')
        if unassigned_only:
            q += ' WHERE a.model_id IS NULL'
        q += ' ORDER BY a.art, a.header_id'
        rows = conn.execute(q).fetchall()
        return {'ok': True, 'arts': [dict(r) for r in rows]}
    finally:
        conn.close()


def get_model_arts(model_id):
    """某 Model 目前歸屬的 ART 清單（live 讀 ob_articles.model_id → 移轉後即時反映＝報表歸屬即換）。"""
    conn = get_conn()
    try:
        rows = conn.execute('''
            SELECT a.art, a.header_id, h.model_name, h.eolr
            FROM ob_articles a JOIN ob_header h ON h.id = a.header_id
            WHERE a.model_id = ? ORDER BY a.art
        ''', (model_id,)).fetchall()
        return {'ok': True, 'model_id': model_id, 'arts': [dict(r) for r in rows]}
    finally:
        conn.close()


def transfer_arts(items, to_model_id=None, new_model=None, user=''):
    """把一批 ART 的歸屬指標(model_id)移到目標 Model（可批次/可跨/可新建）。
    items = [{art, header_id}, ...]；to_model_id＝既有目標，或 new_model={model_key,display_name}＝新建。
    ★只 UPDATE ob_articles.model_id，ie_process 完全不動(bit 指紋不變)；每筆寫 model_transfer_log(可逆)。
    to_model_id=None 且 new_model=None → 解除歸屬(model_id=NULL)。"""
    if not items:
        return {'ok': False, 'error': 'items 空'}
    conn = get_conn()
    try:
        target = to_model_id
        created = None
        if new_model and (new_model.get('model_key') or '').strip():
            key = new_model['model_key'].strip()
            try:
                target = conn.execute(
                    "INSERT INTO model (model_key, display_name, created_by) VALUES (?,?,?)",
                    (key, (new_model.get('display_name') or '').strip(), user or '')
                ).lastrowid
                created = {'model_id': target, 'model_key': key}
            except sqlite3.IntegrityError:
                conn.rollback()
                return _model_key_dup_error(conn, key)        # 防呆:建 Model 撞名 → 擋,不再默默改用既有的那個
        if target is not None:
            if not conn.execute("SELECT 1 FROM model WHERE id=?", (target,)).fetchone():
                return {'ok': False, 'error': f'目標 model_id {target} 不存在'}
        moved = []
        _ex = [((i.get('art') or '').strip(), i.get('header_id')) for i in items]
        for it in items:
            art = (it.get('art') or '').strip()
            hid = it.get('header_id')
            if not art or hid is None:
                continue
            if target is not None:
                _o = _art_other_model(conn, art, target, _ex)
                if _o:                       # 搬過去會變成同時掛兩個 Model ⇒ 整批擋下,指名現在掛在哪
                    conn.rollback()
                    return _art_in_other_model_error(art, _o)
            cur_row = conn.execute("SELECT model_id FROM ob_articles WHERE art=? AND header_id=?", (art, hid)).fetchone()
            if not cur_row:
                continue
            frm = cur_row['model_id']
            if frm == target:
                continue  # 無變動
            if target is not None:                       # 防呆:搬過去會讓目標 Model 出現第二筆 Model+ART+EOLR → 擋,指名已存在的那筆
                _eo = conn.execute('SELECT eolr FROM ob_header WHERE id=?', (hid,)).fetchone()
                _dx = _unique_find(conn, target, art, _eo['eolr'] if _eo else None)
                if _dx:
                    conn.rollback()
                    return _unique_dup_error(art, _dx)
            _b0 = assign_block_for_header(conn, hid)
            conn.execute("UPDATE ob_articles SET model_id=? WHERE art=? AND header_id=?", (target, art, hid))
            if _b0 is None and assign_block_for_header(conn, hid) is not None:      # 原本合格、移後不合格 + 已指派 ⇒ 整批擋下
                _us = _assignees_of_header(conn, hid)
                if _us:
                    conn.rollback()
                    return _assigned_art_error(art, hid, _us, '沒有 Model(ART 被抽離或移到沒有 Model 鍵的 Model)')
            action = 'assign' if frm is None and target is not None else ('unassign' if target is None else 'transfer')
            conn.execute(
                "INSERT INTO model_transfer_log (art, header_id, from_model, to_model, action, changed_by) VALUES (?,?,?,?,?,?)",
                (art, hid, frm, target, action, user or '')
            )
            # ★F-064：把一個**既有的** ART 搬進 Model，它就是「第一個掛上去的 ART」——
            #   它的內容成為該 Model 的 IE 表本體。不導入的話，`get_model_ie_sheet` 只查
            #   `model_ie_process`（本函式原本一列都不寫），editor 雙擊進去看到的是**空表**，
            #   而 129 現場那 10295 筆 ie_process 在新編輯頁上完全看不到 ＝ 兩個月的資料白累積。
            #   ★仍然「`ie_process` 完全不動」（本函式的原承諾）：這是**加寫一份 Model 層本體**，
            #     來源列一格都沒改，bit 指紋不變；第二個 ART 進來時本體已非空，一列都不寫。
            mat = {'imported': 0, 'reseq': 0, 'skipped_existing': True,
                   'coerced': 0, 'unreadable': [], 'unreadable_n': 0}
            if target is not None:
                mat = materialize_model_ie_from_art(conn, target, hid, art, user=user)
            moved.append({'art': art, 'header_id': hid, 'from_model': frm, 'to_model': target,
                          'ie_imported': mat['imported'], 'ie_reseq': mat['reseq'],
                          'ie_coerced': mat['coerced'], 'ie_unreadable': mat['unreadable_n'],
                          'post_import': mat.get('post_import')})
        conn.commit()
        return {'ok': True, 'moved': moved, 'to_model_id': target, 'created': created, 'count': len(moved)}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def update_model(model_id, model_key=None, display_name=None, user=''):
    """改名 Model（CRUD 的 Edit 腿）：可改 model_key（唯一）與/或 display_name。manager 由 API 守門。留痕。
    ★只動 model 元資料，ob_articles / ie_process 完全不碰（歸屬指標 model_id 不變）→ 資料零損失。"""
    conn = get_conn()
    new_key = None
    try:
        row = conn.execute("SELECT id, model_key, display_name FROM model WHERE id=?", (model_id,)).fetchone()
        if not row:
            return {'ok': False, 'error': f'model_id {model_id} 不存在'}
        new_key = row['model_key'] if model_key is None else (model_key or '').strip()
        if not new_key:
            return {'ok': False, 'error': 'model_key 不可為空'}
        new_disp = row['display_name'] if display_name is None else (display_name or '').strip()
        if new_key != row['model_key']:
            dup = conn.execute("SELECT id FROM model WHERE model_key=? AND id!=?", (new_key, model_id)).fetchone()
            if dup:
                _r = _model_key_dup_error(conn, new_key)
                _r['error'] = f'model_key「{new_key}」已存在（不可撞名）:' + _r['error'].split(':', 1)[1]
                return _r
        conn.execute("UPDATE model SET model_key=?, display_name=?, updated_at=datetime('now') WHERE id=?",
                     (new_key, new_disp, model_id))
        conn.execute("INSERT INTO model_transfer_log (art, header_id, from_model, to_model, action, changed_by) "
                     "VALUES ('', NULL, ?, ?, 'model_rename', ?)", (model_id, model_id, user or ''))
        conn.commit()
        return {'ok': True, 'model_id': model_id, 'model_key': new_key, 'display_name': new_disp}
    except sqlite3.IntegrityError:
        conn.rollback()
        _r = _model_key_dup_error(conn, new_key)         # 兜底(部分唯一索引)也要指名撞到哪一筆、帶 code 讓 API 回 409
        _r['error'] = f'model_key「{new_key}」已存在（不可撞名）:' + _r['error'].split(':', 1)[1]
        return _r
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def delete_model(model_id, user=''):
    """刪除 Model（CRUD 的 Delete 腿）：★僅允許刪**沒有任何 ART 歸屬**的空 Model——
    有 ART 先搬走再刪，否則會留下懸空的 ob_articles.model_id（＝安靜的資料損壞，D-25 要防的形狀）。
    manager 由 API 守門。留痕（可對帳誰刪了什麼）。"""
    conn = get_conn()
    try:
        row = conn.execute("SELECT id, model_key FROM model WHERE id=?", (model_id,)).fetchone()
        if not row:
            return {'ok': False, 'error': f'model_id {model_id} 不存在'}
        n = conn.execute("SELECT COUNT(*) c FROM ob_articles WHERE model_id=?", (model_id,)).fetchone()['c']
        if n > 0:
            return {'ok': False, 'error': f'此 Model 尚有 {n} 個 ART 歸屬，請先搬走再刪（不可留懸空歸屬）', 'art_count': n}
        conn.execute("INSERT INTO model_transfer_log (art, header_id, from_model, to_model, action, changed_by) "
                     "VALUES ('', NULL, ?, NULL, 'model_delete', ?)", (model_id, user or ''))
        conn.execute("DELETE FROM model WHERE id=?", (model_id,))
        conn.commit()
        return {'ok': True, 'deleted_id': model_id, 'model_key': row['model_key']}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── Model 為「取數鍵」（中樞令 2026-07-24）：對照來源 → 解析入口 → 合併鍵 ─────────
#
# ★三條規則（中樞令原文，實作一字對一字）：
#   ① 編製表取數/對應鍵改 **Model**（ART→Model；鞋型名只是顯示）
#   ② 合併規則改「**同 Model 且 FOB 的 C/S/A 相同**」；不同 Model 即使同鞋名**絕不合併**
#   ③ 未指派 Model 的 ART **獨立列出標「未分類」**，不與任何列合併——**寧可不合併，不可錯合併**
#
# ★為什麼「錯合併」比「不合併」嚴重得多（這是本次改動的全部理由）：
#   合併後兩顆不同 Model 的訂單數量被加在同一列、共用同一份 IE 人力 → 數字看起來完全正常，
#   **沒有人會發現算錯了**。不合併只是多幾列，看得見、也改得回來。
#   （同 D-25 的形狀：把「算出來的」和「有人弄錯的」變得一模一樣，而且是安靜地。）

FOB_CSA_COLS = ('lc_cutting', 'lc_stitching', 'lc_assembly')


def _fob_csa_index(conn):
    """ART → FOB 的 (C, S, A) 三元組；缺任一欄 → None（＝**不可用於證明相同**）。"""
    idx = {}
    try:
        rows = conn.execute('SELECT art, %s FROM ds02_fob' % ', '.join(FOB_CSA_COLS)).fetchall()
    except sqlite3.Error:
        return idx
    for r in rows:
        vals = tuple(r[c] for c in FOB_CSA_COLS)
        idx[r['art']] = None if any(v is None for v in vals) else vals
    return idx


def model_index(conn):
    """**ART → Model 的唯一解析入口**（報表一律呼叫它，不各自 join；D-42 一份事實一份表述）。

    優先序（機械，刻意只有兩級）：
      ① `ob_articles.model_id` —— 人建／人搬的**權威歸屬**（左鍵移轉後即時反映；人永遠贏）
      ② `ds02_fob.model_no` 對到的 `model` 列 —— 該 ART **根本不在 ob_articles**（沒有 IE 側身分）
         時的來源檔對照。★口徑：這是「來源檔說它屬於哪個 Model」，不是有人指派過。
      ③ 兩者皆無 → **未分類**（不猜、不與任何列合併）

    回傳 art → {model_id, model_key, display_name, source}；source ∈ assigned / ds02_fob。
    """
    idx = {}
    try:
        for r in conn.execute('''
                SELECT a.art, a.model_id, m.model_key, m.display_name
                FROM ob_articles a JOIN model m ON m.id = a.model_id
                WHERE a.model_id IS NOT NULL'''):
            idx[r['art']] = {'model_id': r['model_id'], 'model_key': r['model_key'],
                             'display_name': r['display_name'], 'source': 'assigned'}
    except sqlite3.Error:
        return idx      # 舊庫還沒套 M022 → 全部走「未分類」，不假裝有 Model
    try:
        for r in conn.execute('''
                SELECT f.art, m.id AS model_id, m.model_key, m.display_name
                FROM ds02_fob f JOIN model m ON m.model_key = f.model_no
                WHERE f.model_no IS NOT NULL AND TRIM(f.model_no) <> \'\''''):
            idx.setdefault(r['art'], {'model_id': r['model_id'], 'model_key': r['model_key'],
                                      'display_name': r['display_name'], 'source': 'ds02_fob'})
    except sqlite3.Error:
        pass
    return idx


def model_merge_groups(conn):
    """**編製表的合併鍵**（中樞令②③）——唯一實作，畫面與匯出共用（D-42：一份事實一份表述）。

    回傳 (order_seq, groups, name_groups)：
      groups[(lean, gkey)] = {lean, arts[], qty, is_out, model_id/key/source/display,
                              ds04_names(set), csa, note, unclassified}
      name_groups[(lean, 鞋名)] = [該鞋名分到的 gkey…]（供判斷舊手填值是否還對得上）

    ★合併鍵 gkey 只有**兩**種形狀（中樞裁定① 2026-07-28「合併鍵拿掉 FOB」）：
      ('M',  model_id, is_out)   同 Model **且同外包狀態** → 併
      ('U',  art)                沒有 Model 歸屬 → **未分類**，一顆一列

    ＝ 中樞總單 A2 的「**(ART→所屬 Model) ＋ 是否外包 ＋ EOLR 設定，就這三個**」：
      - 第一個成分 `model_id` 走 `model_index()`；
      - 第二個成分 `is_out` **本次新進鍵**（改前只是群內 `MAX` 聚合，不影響分列）；
      - 第三個成分 EOLR 由**外層鍵 `lean`** 承載——EOLR 是 `(lean, month)` 的設定
        （`lean_eolr_settings`，產品端一律 `eolr_map.get(lean, 120)`），不是 ART 的屬性。
        群鍵外層本來就是 `(lean, gkey)` → **同一列必然同 EOLR**，該條件已被滿足。
        反向的「不同 lean 但 EOLR 相同就該併」**不採**：那會把不同產線併成一列（錯合併），
        且本函式不接 `month` 參數、拿不到 EOLR。保守預設，已記錄（D-31）。

    ★★ 改前的 `('M?', model_id, art)` 形狀**已刪除**：它只為「FOB 的 C/S/A 查不到」而存在，
    FOB 一退出合併鍵就沒有理由讓一顆 ART 自己一列。改前／改後對照見 `A2_合併鍵拿掉FOB_對照表.md`
    （§2 受控輸入：`M?` 3 列 → 0 列，同 Model 同外包的 3 顆 ART 由 3 列併成 1 列，Σqty 不變）。

    ★FOB 不再進鍵，但 `_fob_csa_index()` 與端點欄 `fob_csa` **原地保留**（R2 只加不改）：
    FOB 是未來分析層的題目，欄位留著才接得回去、也才有東西對帳。
    """
    # ★現用版驅動（中樞裁定 2026-07-24#4）：編製表只看**現用版**的訂單。
    #   無版本制的舊庫 → `version_where` 回空片段，行為與上線前相同（相容，不會空畫面）。
    vclause, vparams = version_where(conn)
    order_rows = conn.execute(
        '''SELECT lean, art, MAX(model_name) AS model_name,
                  SUM(qty) AS qty, MAX(is_outsource_upper) AS is_outsource
           FROM ds04_orders WHERE COALESCE(is_deleted,0)=0''' + vclause +
        ''' GROUP BY lean, art ORDER BY lean, art''', vparams).fetchall()
    midx = model_index(conn)
    # ★FOB 已退出合併鍵（裁定①），這份索引只為端點顯示欄 `fob_csa` 而留，**不參與分列**。
    csa_idx = _fob_csa_index(conn)
    groups, order_seq = {}, []
    for row in order_rows:
        lean, art = row['lean'], row['art']
        mi = midx.get(art)
        # ★`is_out` 取自 SQL 已按 (lean, art) 收斂的 MAX——**維持既有口徑，本批不動**。
        #   刻意不改成「依外包分列」：那會讓同一顆 ART 出現在同一條線的兩列，而下游
        #   `_mv()`／`p_ext` 等是**逐 ART 加總**（本檔 5176 / 5625），一分列就變重複計算。
        #   真資料實得有 22 組 (lean, ART) 的外包旗標不一致 → 已列 JIM_QUESTIONS，不在本批擅定。
        is_out = int(row['is_outsource'] or 0)
        if mi is None:
            gkey, note = ('U', art), '未分類：此 ART 尚未指派 Model'
            gstr = 'U:%s' % art
        else:
            gkey, note = ('M', mi['model_id'], is_out), ''
            gstr = 'M:%s|out:%d' % (mi['model_key'], is_out)
        k = (lean, gkey)
        if k not in groups:
            groups[k] = {'lean': lean, 'arts': [], 'qty': 0, 'is_out': 0, 'group_key': gstr,
                         'model_id': (mi or {}).get('model_id'),
                         'model_key': (mi or {}).get('model_key') or '',
                         'model_source': (mi or {}).get('source') or '',
                         'model_display': (mi or {}).get('display_name') or '',
                         'ds04_names': set(), 'csa': None, '_csa_set': set(), 'note': note,
                         'unclassified': mi is None}
            order_seq.append(k)
        g = groups[k]
        g['arts'].append(art)
        g['qty'] += (row['qty'] or 0)
        g['is_out'] = max(g['is_out'], is_out)
        g['_csa_set'].add(csa_idx.get(art))
        if (row['model_name'] or '').strip():
            g['ds04_names'].add(row['model_name'].strip())
    # ★端點顯示欄 `fob_csa`：**只有全群一致才給值**，否則 None。
    #   FOB 退出合併鍵之後，一列裡本來就可能混著不同 FOB 值的 ART——
    #   這時若沿用「第一顆 ART 的 FOB」當整列的值，畫面會顯示一個**看起來完全正常、
    #   其實只代表其中一顆**的數字，而沒有人會發現（D-25／本節開頭那段的同一形狀）。
    for g in groups.values():
        s = g.pop('_csa_set')
        g['csa'] = s.pop() if len(s) == 1 else None
    # ★編制表第三批第 11 條(v3 e1 條 3):IE EOLR 預設由「該列 ART 在進度表上的 EOLR(每小時產出)」決定
    #   → 每個群帶上群內 ART 在現用版訂單的每小時產出(逐筆,不先聚合;跨 120 兩側要能被看出來)。
    for g in groups.values():
        g['prog_eolr'] = []
    if 'per_hour_output' in {c[1] for c in conn.execute('PRAGMA table_info(ds04_orders)')}:
        _gk_of = {}
        for gk in order_seq:
            for a in groups[gk]['arts']:
                _gk_of[(groups[gk]['lean'], a)] = gk
        for r in conn.execute('SELECT lean, art, per_hour_output FROM ds04_orders WHERE COALESCE(is_deleted,0)=0'
                              + vclause, vparams):
            gk = _gk_of.get((r['lean'], r['art']))
            if gk is not None:
                groups[gk]['prog_eolr'].append(r['per_hour_output'])
    name_groups = {}
    for gk in order_seq:
        g = groups[gk]
        for nm in (g['ds04_names'] or {g['model_display']}):
            name_groups.setdefault((g['lean'], nm), []).append(gk)
    return order_seq, groups, name_groups


# ── 編制表第三批第 10、11 條:每列 IE EOLR(v3 e1 §全檔 = 定案_20261015_編制表IE_EOLR欄位_取MP依據)──
IE_EOLR_CHOICES = (60, 120)
LEAN_ROW_KEY = '#LEAN'     # 線別層手填格(上月實際)在 bianzhi_group_manual 的列鍵;Model 列的鍵一律是 M:/U: 開頭,不會撞


def ie_eolr_default(per_hour_values):
    """e1 條 3:進度表 EOLR ≥ 120 → 120、< 120 → 60(邊界 120 取 120,Jim 2026-10-15 09:18)。
    回 (預設值 | None, 為什麼沒有預設)。
    ★保守預設(已記錄):同一列(一個合併群)裡的 ART 若落在 120 兩側 → 不替人挑一邊,回 None 要人切換;
      沒有每小時產出 → 也回 None(不拿 120 頂替)。"""
    vals = []
    for v in per_hour_values or []:
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if f > 0:
            vals.append(f)
    if not vals:
        return None, '進度表沒有這一列 ART 的每小時產出'
    ds = sorted({120 if f >= 120 else 60 for f in vals})
    if len(ds) > 1:
        return None, '同一列的 ART 進度表 EOLR 落在 120 兩側(%s),預設無法決定,請手動切換' % '、'.join('%g' % f for f in sorted(set(vals)))
    return ds[0], ''


def _row_ie_eolr_map(conn, month):
    """(lean, group_key) → 手動切換的 IE EOLR(沒有列 = 用預設)。舊庫沒有 M064 → 空。"""
    try:
        return {(r['lean'], r['group_key']): r['eolr'] for r in conn.execute(
            'SELECT lean, group_key, eolr FROM bianzhi_row_eolr WHERE month=?', (month,))}
    except sqlite3.Error:
        return {}


def row_ie_mp(g, row_eolr, cache):
    """一列的 IE EOLR 與 IE MP(e1 條 2/4、e2 §四「IE MP = 從 IE 該 Model、該 EOLR 版本取到的值,編制表不自己算」)。
    回 dict:ie_eolr(實際用的;IE 沒資料時 None)、ie_eolr_default、ie_eolr_manual、ie_eolr_why、ie_eolr_missing、mp{cutting,stitching,assembly}。
    ★e1 中樞裁定:預設算出的那一版在 IE 沒有資料 → 該列紅底、IE EOLR 欄留空、不擋單、**不自動改成有資料的那一版**。"""
    dflt, why = ie_eolr_default(g.get('prog_eolr'))
    manual = row_eolr.get((g['lean'], g['group_key']))
    chosen = manual or dflt
    mp = {'cutting': None, 'stitching': None, 'assembly': None}
    missing = ''
    if chosen is None:
        missing = why
    elif not g.get('model_id'):
        missing = 'ART 未掛 Model,取不到 IE MP'
    else:
        key = (g['model_id'], chosen)
        if key not in cache:
            cache[key] = get_model_mp_derived(g['model_id'], chosen)
        d = cache[key] or {}
        mp = {seg: d.get(seg) for seg in mp}
        if all(v is None for v in mp.values()):
            missing = 'IE 該 Model 沒有 EOLR %d 版的資料(不自動改取另一版,請確認或手動切換)' % chosen
    return {'ie_eolr': (chosen if not missing else None), 'ie_eolr_chosen': chosen, 'ie_eolr_default': dflt,
            'ie_eolr_manual': manual, 'ie_eolr_why': why, 'ie_eolr_missing': missing, 'mp': mp}


def set_bianzhi_row_eolr(month, lean, group_key, eolr, user=''):
    """e1 條 4:手動切換某一列的 IE EOLR(只收 60 / 120;None/空 = 回到預設)。只影響這一列(e1 驗收 7)。"""
    if not (month and lean and group_key):
        return {'ok': False, 'error': '缺月份 / 線別 / 列鍵'}
    conn = get_conn()
    try:
        old = conn.execute('SELECT eolr FROM bianzhi_row_eolr WHERE month=? AND lean=? AND group_key=?',
                           (month, lean, group_key)).fetchone()
        if eolr in (None, ''):
            conn.execute('DELETE FROM bianzhi_row_eolr WHERE month=? AND lean=? AND group_key=?', (month, lean, group_key))
            new = None
        else:
            try:
                new = int(eolr)
            except (TypeError, ValueError):
                return {'ok': False, 'error': 'IE EOLR 只能是 60 或 120'}
            if new not in IE_EOLR_CHOICES:
                return {'ok': False, 'error': 'IE EOLR 只能是 60 或 120'}
            conn.execute('''INSERT INTO bianzhi_row_eolr (month, lean, group_key, eolr, updated_by, updated_at)
                            VALUES (?,?,?,?,?,?)
                            ON CONFLICT(month, lean, group_key) DO UPDATE SET eolr=excluded.eolr,
                            updated_by=excluded.updated_by, updated_at=excluded.updated_at''',
                         (month, lean, group_key, new, user, now_iso()))
        conn.execute('INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
                     ('bianzhi_row_eolr', '%s:%s:%s' % (lean, group_key, month),
                      '' if not old else str(old['eolr']), '' if new is None else str(new), user, now_iso()))
        conn.commit()
        return {'ok': True, 'eolr': new}
    except sqlite3.Error as ex:
        conn.rollback()
        return {'ok': False, 'error': str(ex)}
    finally:
        conn.close()


def derive_models_from_fob(user='system:ds02_fob', dry_run=False):
    """從 DS-02 報價表（`ds02_fob`）挖出 Model↔ART 對照並落格（D-54③「先挖原始檔，缺才問 Jim」）。

    做什麼：
      1. `ds02_fob.model_no`（形狀 AAA99，如 OQR44）→ 建 `model` 列（display_name＝該表的鞋型名）
      2. `ob_articles.model_id` **仍是 NULL** 的 ART → 指派過去，並寫 `model_transfer_log`（可逆、留痕）
      3. **已被指派過的一律不動**（人搬優先）；若來源檔與現況不同 → 只**回報衝突**，不覆蓋

    ★為什麼不覆蓋既有指派：`model_id` 是 D-25 的「歸屬指標（人搬）」。自動流程覆蓋人的決定，
      會讓「Jim 搬過的」與「程式猜的」長得一模一樣——那正是 D-25 要防的形狀。
    """
    conn = get_conn()
    try:
        try:
            src = conn.execute(
                "SELECT art, TRIM(COALESCE(model_no,'')) AS mno, COALESCE(model_name,'') AS mname "
                "FROM ds02_fob WHERE TRIM(COALESCE(model_no,'')) <> ''").fetchall()
        except sqlite3.Error as e:
            return {'ok': False, 'error': '讀不到 ds02_fob（DS-02 報價表尚未匯入？）：%s' % e}
        if not src:
            return {'ok': False, 'error': 'ds02_fob 沒有任何 model_no → 無對照可挖（屬 JIM_QUESTIONS，不自行推定）'}

        existing = {r['model_key']: r['id'] for r in conn.execute('SELECT id, model_key FROM model')}
        created = []
        art2key = {}
        for r in src:
            art2key[r['art']] = r['mno']
            if r['mno'] not in existing:
                if not dry_run:
                    cur = conn.execute(
                        'INSERT INTO model (model_key, display_name, created_by) VALUES (?,?,?)',
                        (r['mno'], r['mname'], user))
                    existing[r['mno']] = cur.lastrowid
                else:
                    existing[r['mno']] = -1
                created.append(r['mno'])

        assigned, conflicts, no_source, already = [], [], [], 0
        unique_dup = []
        for r in conn.execute('SELECT art, header_id, model_id FROM ob_articles'):
            key = art2key.get(r['art'])
            if r['model_id'] is not None:
                already += 1
                if key and existing.get(key) != r['model_id']:
                    conflicts.append({'art': r['art'], 'header_id': r['header_id'],
                                      'current_model_id': r['model_id'], 'fob_model_key': key})
                continue
            if not key:
                no_source.append(r['art'])
                continue
            target = existing[key]
            _eo = conn.execute('SELECT eolr FROM ob_header WHERE id=?', (r['header_id'],)).fetchone()
            _dx = _unique_find(conn, target, r['art'], _eo['eolr'] if _eo else None) if target and target > 0 else None
            if _dx:                                      # 防呆:唯一值已存在 → 這一筆不掛(先到先留),列入回報
                unique_dup.append({'art': r['art'], 'header_id': r['header_id'], 'existing': _dx})
                continue
            if not dry_run:
                conn.execute('UPDATE ob_articles SET model_id=? WHERE art=? AND header_id=?',
                             (target, r['art'], r['header_id']))
                conn.execute('INSERT INTO model_transfer_log (art, header_id, from_model, to_model,'
                             ' action, changed_by) VALUES (?,?,?,?,?,?)',
                             (r['art'], r['header_id'], None, target, 'auto_ds02_fob', user))
            assigned.append({'art': r['art'], 'header_id': r['header_id'], 'model_key': key})
        if not dry_run:
            conn.commit()
        return {'ok': True, 'dry_run': bool(dry_run),
                'models_created': len(created), 'arts_assigned': len(assigned),
                'arts_already_assigned': already, 'arts_without_fob_source': len(set(no_source)),
                'conflicts': conflicts[:50], 'conflict_count': len(conflicts),
                'unique_dup_skipped': unique_dup[:50], 'unique_dup_count': len(unique_dup)}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_ie_model_detail(header_id):
    """Return single header with arts, epph, and ie_sheet_data sheet name list."""
    conn = get_conn()
    try:
        h = conn.execute('SELECT * FROM ob_header WHERE id=?', (header_id,)).fetchone()
        if not h:
            return {'ok': False, 'error': 'Header not found'}
        arts = [r['art'] for r in conn.execute(
            'SELECT art FROM ob_articles WHERE header_id=? ORDER BY id', (header_id,)
        ).fetchall()]
        ep = conn.execute('SELECT * FROM ob_epph WHERE header_id=?', (header_id,)).fetchone()
        sheet_rows = conn.execute(
            'SELECT sheet_name FROM ie_sheet_data WHERE header_id=? GROUP BY sheet_name ORDER BY MIN(id)',
            (header_id,)
        ).fetchall()
        sheets = [r['sheet_name'] for r in sheet_rows]
        return {
            'ok': True,
            'header': {
                'id':         h['id'],
                'model_name': h['model_name'] or '',
                'season':     h['season'] or '',
                'eolr':       h['eolr'],
                'run':        h['run'],
                'material':   h['material'] or '',
                'category':   h['category'] or '',
                'arts':       arts,
                'epph':       dict(ep) if ep else {},
                'sheets':     sheets,
            }
        }
    finally:
        conn.close()


# ── Lookup ───────────────────────────────────────────────────────────────────

def get_all_lookup():
    conn = get_conn()
    try:
        rows = conn.execute('SELECT viet, zh FROM lookup_viet_zh ORDER BY viet').fetchall()
        return {'ok': True, 'lookup': {r['viet']: r['zh'] for r in rows}}
    finally:
        conn.close()


def add_lookup_entry(viet, zh):
    conn = get_conn()
    try:
        viet = viet.lower().strip()
        if not viet or not zh:
            return {'ok': False, 'error': 'viet and zh are required'}
        conn.execute(
            'INSERT INTO lookup_viet_zh (viet, zh, created_at) VALUES (?,?,?) '
            'ON CONFLICT(viet) DO UPDATE SET zh=excluded.zh',
            (viet, zh.strip(), now_iso())
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

# ── DS-02 E-PPH lookup (cross-table join helper) ─────────────────────────────

def get_epph_by_art(art):
    conn = get_conn()
    try:
        row = conn.execute(
            '''SELECT lc_cutting, lc_stitching, lc_stockfitting, lc_assembly
               FROM ds02_fob WHERE art=?''', (art,)
        ).fetchone()
        if not row:
            return {'ok': False, 'error': 'ART not found in DS-02'}
        return {
            'ok': True,
            'cutting':     row['lc_cutting'],
            'stitching':   row['lc_stitching'],
            'assembly':    row['lc_assembly'],
            'stockfitting': row['lc_stockfitting'],
        }
    finally:
        conn.close()


# ── DS-02 / DS-01 Import ─────────────────────────────────────────────────────

def _flt(rec, field):
    v = rec.get(field)
    try:
        return float(v) if v is not None and str(v).strip() != '' else None
    except (TypeError, ValueError):
        return None


def import_ds02_records(records):
    conn = get_conn()
    ts = now_iso()
    stats = {'new': 0, 'updated': 0, 'unchanged': 0, 'errors': 0, 'error_details': []}
    track_fields = ['model_no', 'model_name', 'silhouette_no', 'factory', 'season', 'category',
                    'lc_total', 'lc_ctb', 'lc_cutting', 'lc_stitching', 'lc_stockfitting',
                    'lc_assembly', 'stage', 'valid_from']
    try:
        for rec in records:
            art = str(rec.get('art', '') or '').strip()
            if not art:
                stats['errors'] += 1
                continue
            try:
                existing = conn.execute('SELECT * FROM ds02_fob WHERE art=?', (art,)).fetchone()
                if existing:
                    changes = [(f, existing[f], rec.get(f)) for f in track_fields
                               if str(existing[f] if existing[f] is not None else '')
                               != str(rec.get(f) if rec.get(f) is not None else '')]
                    if changes:
                        for f, ov, nv in changes:
                            conn.execute(
                                'INSERT INTO change_log (table_name,record_key,field_name,old_value,new_value,changed_at) VALUES (?,?,?,?,?,?)',
                                ('ds02_fob', art, f, str(ov), str(nv), ts))
                        conn.execute(
                            '''UPDATE ds02_fob SET model_no=?,model_name=?,silhouette_no=?,
                               factory=?,season=?,category=?,lc_total=?,lc_ctb=?,lc_cutting=?,
                               lc_stitching=?,lc_stockfitting=?,lc_assembly=?,stage=?,
                               valid_from=?,raw_data=?,updated_at=? WHERE art=?''',
                            (rec.get('model_no'), rec.get('model_name'), rec.get('silhouette_no'),
                             rec.get('factory'), rec.get('season'), rec.get('category'),
                             _flt(rec, 'lc_total'), _flt(rec, 'lc_ctb'), _flt(rec, 'lc_cutting'),
                             _flt(rec, 'lc_stitching'), _flt(rec, 'lc_stockfitting'),
                             _flt(rec, 'lc_assembly'), rec.get('stage'), rec.get('valid_from'),
                             rec.get('raw_data'), ts, art))
                        stats['updated'] += 1
                    else:
                        stats['unchanged'] += 1
                else:
                    conn.execute(
                        '''INSERT INTO ds02_fob (art,model_no,model_name,silhouette_no,factory,
                           season,category,lc_total,lc_ctb,lc_cutting,lc_stitching,
                           lc_stockfitting,lc_assembly,stage,valid_from,raw_data,imported_at,updated_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                        (art, rec.get('model_no'), rec.get('model_name'), rec.get('silhouette_no'),
                         rec.get('factory'), rec.get('season'), rec.get('category'),
                         _flt(rec, 'lc_total'), _flt(rec, 'lc_ctb'), _flt(rec, 'lc_cutting'),
                         _flt(rec, 'lc_stitching'), _flt(rec, 'lc_stockfitting'),
                         _flt(rec, 'lc_assembly'), rec.get('stage'), rec.get('valid_from'),
                         rec.get('raw_data'), ts, ts))
                    stats['new'] += 1
            except Exception as e:
                stats['errors'] += 1
                stats['error_details'].append(f'{art}: {e}')
        conn.commit()
        return {'ok': True, 'stats': stats}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e), 'stats': stats}
    finally:
        conn.close()


def import_ds01_records(records):
    conn = get_conn()
    ts = now_iso()
    stats = {'new': 0, 'updated': 0, 'unchanged': 0, 'errors': 0, 'error_details': []}
    try:
        for rec in records:
            art    = str(rec.get('article_id', '') or '').strip()
            ptdesc = str(rec.get('product_type_desc', '') or '').strip()
            month  = str(rec.get('calendar_month', '') or '').strip()
            if not (art and ptdesc and month):
                stats['errors'] += 1
                continue
            try:
                existing = conn.execute(
                    'SELECT * FROM ds01_sp WHERE article_id=? AND product_type_desc=? AND calendar_month=?',
                    (art, ptdesc, month)).fetchone()
                qty = _flt(rec, 'quantity')
                raw = rec.get('raw_data')
                if existing:
                    old_qty = existing['quantity']
                    if str(old_qty or '') != str(qty or ''):
                        conn.execute(
                            'INSERT INTO change_log (table_name,record_key,field_name,old_value,new_value,changed_at) VALUES (?,?,?,?,?,?)',
                            ('ds01_sp', f'{art}|{ptdesc}|{month}', 'quantity', str(old_qty), str(qty), ts))
                        conn.execute(
                            'UPDATE ds01_sp SET quantity=?,raw_data=?,updated_at=? WHERE article_id=? AND product_type_desc=? AND calendar_month=?',
                            (qty, raw, ts, art, ptdesc, month))
                        stats['updated'] += 1
                    else:
                        stats['unchanged'] += 1
                else:
                    conn.execute(
                        'INSERT INTO ds01_sp (article_id,product_type_desc,calendar_month,quantity,raw_data,imported_at,updated_at) VALUES (?,?,?,?,?,?,?)',
                        (art, ptdesc, month, qty, raw, ts, ts))
                    stats['new'] += 1
            except Exception as e:
                stats['errors'] += 1
                stats['error_details'].append(f'{art}|{ptdesc}|{month}: {e}')
        conn.commit()
        return {'ok': True, 'stats': stats}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e), 'stats': stats}
    finally:
        conn.close()


def list_ds02_records(limit=200, offset=0):
    conn = get_conn()
    try:
        rows = conn.execute(
            '''SELECT art,model_name,factory,season,category,lc_total,
               lc_cutting,lc_stitching,lc_stockfitting,lc_assembly,updated_at
               FROM ds02_fob ORDER BY updated_at DESC LIMIT ? OFFSET ?''',
            (limit, offset)).fetchall()
        total = conn.execute('SELECT COUNT(*) FROM ds02_fob').fetchone()[0]
        return {'ok': True, 'records': [dict(r) for r in rows], 'total': total}
    finally:
        conn.close()


def list_ds01_records(limit=200, offset=0):
    conn = get_conn()
    try:
        rows = conn.execute(
            '''SELECT article_id,product_type_desc,calendar_month,quantity,updated_at
               FROM ds01_sp ORDER BY updated_at DESC LIMIT ? OFFSET ?''',
            (limit, offset)).fetchall()
        total = conn.execute('SELECT COUNT(*) FROM ds01_sp').fetchone()[0]
        return {'ok': True, 'records': [dict(r) for r in rows], 'total': total}
    finally:
        conn.close()


def get_ie_cutting_process(art=None, flag=None, limit=2000):
    conn = get_conn()
    try:
        where_parts = ["segment='cutting'"]
        params = []
        if art:
            where_parts.append("art=?")
            params.append(art)
        if flag:
            where_parts.append("flag=?")
            params.append(flag)
        where_parts.append(_eff_stage_clause('ie_process'))  # 版本控制: 只計有效版本
        where = ' AND '.join(where_parts)
        rows = conn.execute(
            f'''SELECT id, header_id, art, zone, seq, process_name, part_name,
                       tct, value_type, formula, source_sheet, source_row, flag
               FROM ie_process WHERE {where}
               ORDER BY art, source_row LIMIT ?''',
            params + [limit]).fetchall()
        # Stats
        stats_row = conn.execute(
            '''SELECT COUNT(*) as total,
                      COUNT(DISTINCT art) as arts,
                      SUM(CASE WHEN value_type='formula' THEN 1 ELSE 0 END) as formula_cnt,
                      SUM(CASE WHEN value_type='manual' THEN 1 ELSE 0 END) as manual_cnt,
                      SUM(CASE WHEN flag='待分區' THEN 1 ELSE 0 END) as pending_cnt,
                      SUM(CASE WHEN tct IS NOT NULL AND tct > 0 THEN 1 ELSE 0 END) as tct_cnt
               FROM ie_process WHERE segment='cutting' AND ''' + _eff_stage_clause('ie_process')).fetchone()
        stats = dict(stats_row) if stats_row else {}
        return {
            'ok': True,
            'records': [dict(r) for r in rows],
            'stats': stats,
        }
    except Exception as e:
        return {'ok': False, 'error': str(e), 'records': [], 'stats': {}}
    finally:
        conn.close()


def get_ie_cutting_arts():
    conn = get_conn()
    try:
        rows = conn.execute(
            '''SELECT art, COUNT(*) as row_cnt,
                      SUM(CASE WHEN value_type='formula' THEN 1 ELSE 0 END) as formula_cnt,
                      SUM(CASE WHEN flag='待分區' THEN 1 ELSE 0 END) as pending_cnt,
                      SUM(CASE WHEN tct IS NOT NULL AND tct > 0 THEN 1 ELSE 0 END) as tct_cnt
               FROM ie_process WHERE segment='cutting' AND ''' + _eff_stage_clause('ie_process') + '''
               GROUP BY art ORDER BY art''').fetchall()
        return {'ok': True, 'arts': [dict(r) for r in rows]}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'arts': []}
    finally:
        conn.close()


def get_ie_process_by_header(header_id, segment='cutting'):
    conn = get_conn()
    try:
        rows = conn.execute(
            '''SELECT zone, seq, process_name, part_name, tct, value_type, formula, flag, source_sheet
               FROM ie_process
               WHERE header_id=? AND segment=? AND ''' + _eff_stage_clause('ie_process') + '''
               ORDER BY zone, seq, source_sheet, id''',
            (header_id, segment)).fetchall()
        zones = {}
        for r in rows:
            z = r['zone'] if not r['flag'] else '待分區'
            if z not in zones:
                zones[z] = []
            zones[z].append(dict(r))
        stats_row = conn.execute(
            '''SELECT COUNT(*) as total,
                      SUM(CASE WHEN value_type='formula' THEN 1 ELSE 0 END) as formula_cnt,
                      SUM(CASE WHEN value_type='manual'  THEN 1 ELSE 0 END) as manual_cnt,
                      SUM(CASE WHEN flag='待分區'        THEN 1 ELSE 0 END) as pending_cnt
               FROM ie_process WHERE header_id=? AND segment=? AND ''' + _eff_stage_clause('ie_process'),
            (header_id, segment)).fetchone()
        stats = dict(stats_row) if stats_row else {}
        return {'ok': True, 'segment': segment, 'zones': zones, 'stats': stats}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'zones': {}, 'stats': {}}
    finally:
        conn.close()


ZONE_ORDER = {
    'cutting':  ['裁斷機', '裁斷手工', 'ATOM', 'Laser', 'EMMA', 'YINGHUI', '移印', '轉印', '水蜘蛛', '_summary', '待分區'],
    'stitching':['主流', '支流', '電腦針車', '折边', '水蜘蛛', '待分區'],
    'assembly': ['成型主區', '成型UV', '水蜘蛛', '待分區'],
    'stf':      ['打粗', '照射', '水洗', '貼底', '水蜘蛛', '待分區'],
}
# Offline zones excluded from SUM C2B per-segment totals
OFFLINE_ZONES = {
    'cutting':   ['水蜘蛛'],
    'stitching': ['電腦針車', '折边', '水蜘蛛'],
    'assembly':  ['水蜘蛛', '成型UV'],
    'stf':       ['水蜘蛛'],
}


def get_ie_stages(header_id, locked_only=False):
    """locked_only=True（唯讀帳號）：只回鎖定版(is_approved=1)。"""
    conn = get_conn()
    try:
        q = ('SELECT id, stage_name, created_at, COALESCE(is_approved,0) AS is_approved '
             'FROM ie_stage WHERE header_id=?')
        if locked_only:
            q += ' AND COALESCE(is_approved,0)=1'
        q += ' ORDER BY id'
        rows = conn.execute(q, (header_id,)).fetchall()
        return {'ok': True, 'stages': [dict(r) for r in rows]}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── 版本控制 Step 1: effective-stage 解析 ─────────────────────────────────────
# 「當前有效版本」規則：指定 stage_id → 用它；否則該 header 的鎖定版(is_approved=1)；
# 沒鎖定版 → 最新版(id 最大)。單一版本資料下等同回傳唯一的 v1（本步驟為 no-op）。
def _effective_stage_id(conn, header_id, stage_id=None):
    if stage_id:
        return int(stage_id)
    r = conn.execute(
        'SELECT id FROM ie_stage WHERE header_id=? '
        'ORDER BY COALESCE(is_approved,0) DESC, id DESC LIMIT 1',
        (header_id,)
    ).fetchone()
    return r[0] if r else None

# 相關子查詢：把某 header 的 ie_process 限制在其 effective stage。
# 對「每 header 恰一版本」的現況是 no-op；一旦出現多版本可防止聚合重複計算。
# {a} = ie_process 的別名（例如 'ip' / 'ip2' / 'ie_process'）。
def _eff_stage_clause(a='ie_process'):
    return (f"{a}.stage_id = (SELECT s.id FROM ie_stage s "
            f"WHERE s.header_id = {a}.header_id "
            f"ORDER BY COALESCE(s.is_approved,0) DESC, s.id DESC LIMIT 1)")


# 版本控制 Step 4a: 只取「鎖定版(is_approved=1)」的相關子查詢。
# 沒鎖定版 → 子查詢回 NULL → stage_id=NULL 無列匹配 → 該 header 沒 IE 數據(不 fallback 最新版)。
# 只用在編制表/allocation 讀 IE，不可取代 _eff_stage_clause(那個給 IE 編輯輔助視圖用)。
def _locked_stage_clause(a='ie_process'):
    return (f"{a}.stage_id = (SELECT s.id FROM ie_stage s "
            f"WHERE s.header_id = {a}.header_id AND COALESCE(s.is_approved,0)=1 LIMIT 1)")

def _table_exists(conn, name):
    r = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return bool(r)


def _col_exists(conn, table, col):
    try:
        return any(r[1] == col for r in conn.execute(
            f'PRAGMA table_info({table})').fetchall())
    except Exception:
        return False


# 有鎖定版的 ART 集合（header ie_stage 鎖定，或 tip Model IE 鎖定）。
def _locked_arts(conn):
    arts = {r[0] for r in conn.execute(
        'SELECT DISTINCT oa.art FROM ob_articles oa '
        'JOIN ie_stage s ON s.header_id=oa.header_id AND COALESCE(s.is_approved,0)=1'
    ).fetchall()}
    # tip 主路：model_ie_stage_approved（IE 顯示／移出同袋）
    if (_table_exists(conn, 'model_ie_stage_approved')
            and _col_exists(conn, 'ob_articles', 'model_id')):
        arts |= {r[0] for r in conn.execute(
            'SELECT DISTINCT oa.art FROM ob_articles oa '
            'JOIN model_ie_stage_approved a ON a.model_id=oa.model_id '
            'WHERE oa.model_id IS NOT NULL'
        ).fetchall()}
    elif (_table_exists(conn, 'model_ie_stage')
            and _col_exists(conn, 'ob_articles', 'model_id')):
        arts |= {r[0] for r in conn.execute(
            'SELECT DISTINCT oa.art FROM ob_articles oa '
            'JOIN model_ie_stage s ON s.model_id=oa.model_id '
            ' AND COALESCE(s.is_approved,0)=1 '
            'WHERE oa.model_id IS NOT NULL'
        ).fetchall()}
    return arts


# 版本控制 Step 4c: 外移(撥人)人力改用「實際人數」基礎。
# 對已勾選承接(is_checked=1)的 allocation_item，即時 join 對應鎖定版 IE 袋，
# 取 actual_operators 加總（NULL 當 0），取代 allocation_item.theory_mp 舊快照。
# tip：IE人數走 model_ie_process（+ approved／row_actual）；ie_process 常為 0 →
# 移出必須同袋，不可只 join header ie_process。
# 勾選邏輯(is_checked)不變——只有承接的才算；只換「人力數字」的來源。
def _moved_actual_by_art_zone(conn, month):
    has_mip = (_table_exists(conn, 'model_ie_process')
               and _col_exists(conn, 'ob_articles', 'model_id'))
    has_mra = has_mip and _table_exists(conn, 'model_ie_row_actual')
    has_msa = has_mip and _table_exists(conn, 'model_ie_stage_approved')
    has_mis = has_mip and _table_exists(conn, 'model_ie_stage')
    mip_has_actual_col = has_mip and _col_exists(conn, 'model_ie_process', 'actual_operators')
    mip_has_flag = has_mip and _col_exists(conn, 'model_ie_process', 'flag')

    # model actual: prefer model_ie_row_actual at approved EOLR; else mip.actual_operators if col
    if has_mip and (has_msa or has_mis):
        if has_msa:
            stage_ok = (
                'mip.stage_id IN (SELECT a.stage_id FROM model_ie_stage_approved a '
                'WHERE a.model_id=oa.model_id)'
            )
            eolr_pick = (
                '(SELECT a.eolr FROM model_ie_stage_approved a '
                ' WHERE a.model_id=oa.model_id ORDER BY a.eolr DESC LIMIT 1)'
            )
        else:
            stage_ok = (
                'mip.stage_id IN (SELECT s.id FROM model_ie_stage s '
                'WHERE s.model_id=oa.model_id AND COALESCE(s.is_approved,0)=1)'
            )
            # no approved-eolr table → match any single row_actual via subquery LIMIT 1
            eolr_pick = (
                '(SELECT mra2.eolr FROM model_ie_row_actual mra2 '
                ' WHERE mra2.row_id=mip.id ORDER BY mra2.eolr DESC LIMIT 1)'
            )
        flag_ok = (" AND (mip.flag IS NULL OR mip.flag != 'deleted')"
                   if mip_has_flag else '')
        # tip CANON_EOLR=0 工序體；若列無 eolr 欄則略過
        eolr0 = ''
        if _col_exists(conn, 'model_ie_process', 'eolr'):
            eolr0 = ' AND COALESCE(mip.eolr,0)=0'

        if has_mra:
            model_act = (
                '(SELECT mra.actual_operators FROM model_ie_row_actual mra '
                ' WHERE mra.row_id=mip.id AND mra.eolr=' + eolr_pick + ' LIMIT 1)'
            )
        elif mip_has_actual_col:
            model_act = 'mip.actual_operators'
        else:
            model_act = 'NULL'
        if has_mra and mip_has_actual_col:
            model_act = f'COALESCE({model_act}, mip.actual_operators)'

        sql = (
            'SELECT ai.art AS art, ai.zone AS zone, '
            '       SUM(COALESCE(' + model_act + ', ip.actual_operators, 0)) AS moved '
            'FROM allocation_item ai '
            'LEFT JOIN ob_articles oa '
            '  ON oa.art=ai.art AND (ai.header_id IS NULL OR oa.header_id=ai.header_id) '
            'LEFT JOIN model_ie_process mip '
            '  ON oa.model_id IS NOT NULL AND mip.model_id=oa.model_id '
            ' AND mip.zone=ai.zone AND mip.seq=ai.seq '
            ' AND mip.process_name=ai.process_name '
            + eolr0 + flag_ok + ' AND ' + stage_ok + ' '
            'LEFT JOIN ie_process ip '
            '  ON ip.header_id=ai.header_id AND ip.zone=ai.zone AND ip.seq=ai.seq '
            ' AND ip.process_name=ai.process_name '
            " AND (ip.flag IS NULL OR ip.flag != 'deleted') AND "
            + _locked_stage_clause('ip') + ' '
            'WHERE ai.is_checked=1 AND ai.month=? '
            'GROUP BY ai.art, ai.zone'
        )
        rows = conn.execute(sql, (month,)).fetchall()
    else:
        # legacy：僅 header ie_process 鎖定版
        rows = conn.execute(
            'SELECT ai.art AS art, ai.zone AS zone, '
            '       SUM(COALESCE(ip.actual_operators,0)) AS moved '
            'FROM allocation_item ai '
            'LEFT JOIN ie_process ip '
            '  ON ip.header_id=ai.header_id AND ip.zone=ai.zone AND ip.seq=ai.seq '
            '  AND ip.process_name=ai.process_name '
            "  AND (ip.flag IS NULL OR ip.flag != 'deleted') AND "
            + _locked_stage_clause('ip') + ' '
            'WHERE ai.is_checked=1 AND ai.month=? '
            'GROUP BY ai.art, ai.zone', (month,)).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r['art'], {})[r['zone']] = r['moved'] or 0
    return out


def _moved_buckets_from_actual(moved_av):
    """P／Q／R buckets from art→zone moved map. 成型移出恒由呼叫端硬碼 0。"""
    moved_p, moved_q, moved_r = {}, {}, {}
    for a, zmap in (moved_av or {}).items():
        for z, mp in zmap.items():
            z = z or ''
            if z in AUTO_ZONES or z in {'同材共裁', '折邊', '自動化'}:
                moved_p[a] = moved_p.get(a, 0) + mp
            elif z in {'電腦針車', 'CNC', '电脑针车', '折边'}:
                moved_q[a] = moved_q.get(a, 0) + mp
            elif z in {'成型', '貼底', '大底課'}:
                moved_r[a] = moved_r.get(a, 0) + mp
    return moved_p, moved_q, moved_r


# 版本控制 Step 2: 某 stage 是否為鎖定版(對外基準，不可覆蓋)。
def _stage_locked(conn, stage_id):
    if not stage_id:
        return False
    r = conn.execute('SELECT COALESCE(is_approved,0) FROM ie_stage WHERE id=?',
                     (stage_id,)).fetchone()
    return bool(r and r[0])

# 由 process_id 反查其所屬 stage 是否鎖定（存工序時用 process 自己的 stage，client 不可偽造）。
def _process_stage_locked(conn, process_id):
    r = conn.execute('SELECT stage_id FROM ie_process WHERE id=?', (process_id,)).fetchone()
    return _stage_locked(conn, r[0]) if r else False

LOCKED_MSG = '鎖定版不能覆蓋，請另存新版本'


def _calc_theory(standard_time, eolr):
    if standard_time is None:
        return None
    divisor = 3600.0 / eolr
    return round(standard_time / divisor, 4) if divisor else None


def get_ie_cell_data(header_id, segment='cutting', eolr=120, stage_id=None, locked_only=False):
    conn = get_conn()
    try:
        eolr = int(eolr)
        # 唯讀帳號(locked_only)：只讀鎖定版；沒鎖定版→回 no_locked 提示、不給看一般版
        if locked_only:
            lrow = conn.execute(
                'SELECT id FROM ie_stage WHERE header_id=? AND COALESCE(is_approved,0)=1 LIMIT 1',
                (header_id,)).fetchone()
            if not lrow:
                return {'ok': True, 'no_locked': True, 'header_id': header_id,
                        'segment': segment, 'eolr': eolr,
                        'stage': {'id': None, 'stage_name': '無鎖定版', 'is_approved': 0},
                        'zones': [], 'hand_total': 0}
            eff_stage = lrow[0]
        else:
            # 版本控制 Step 1: 解析當前有效版本，只讀該版工序
            eff_stage = _effective_stage_id(conn, header_id, stage_id)
        stage_row = conn.execute(
            'SELECT id, stage_name, COALESCE(is_approved,0) AS is_approved '
            'FROM ie_stage WHERE id=?', (eff_stage,)
        ).fetchone() if eff_stage else None
        stage = dict(stage_row) if stage_row else {'id': None, 'stage_name': '無', 'is_approved': 0}

        stage_filter = ' AND stage_id=?' if eff_stage else ''
        stage_param  = [eff_stage] if eff_stage else []

        rows = conn.execute('''
            SELECT id, zone, seq, process_name, part_name, flag,
                   normal_time, allowance_pct, standard_time, tct,
                   actual_operators, machine, cut_per_hour, qty_per_pair,
                   layers_per_cut, process_name_vi, process_name_zh, mat_cat,
                   equipment_type, interlock_cut,
                   post_marking_std, post_marking_ops,
                   post_skiving_std, post_skiving_ops,
                   post_attach_std, post_attach_ops,
                   post_edge_std, post_edge_ops,
                   post_heat_std, post_heat_ops,
                   post_polish_std, post_polish_ops,
                   value_type, is_locked, source_sheet, formula, stage
            FROM ie_process
            WHERE header_id=? AND segment=? AND (flag IS NULL OR flag != 'deleted')''' + stage_filter + '''
            ORDER BY zone, seq ASC, id
        ''', [header_id, segment] + stage_param).fetchall()

        # Also load process groups for this segment (同版過濾)
        group_rows = conn.execute('''
            SELECT id, zone, process_ids, headcount, note
            FROM ie_process_group
            WHERE header_id=? AND segment=?''' + stage_filter + '''
            ORDER BY id
        ''', [header_id, segment] + stage_param).fetchall()
        # Build map: process_id -> (group_id, headcount)
        group_map = {}
        for gr in group_rows:
            import json as _json
            pids = _json.loads(gr['process_ids'])
            for pid in pids:
                group_map[pid] = {'group_id': gr['id'], 'headcount': gr['headcount'], 'note': gr['note']}

        zone_map = {}
        hand_total = 0.0

        for r in rows:
            z = r['zone']
            if not z:
                z = '待分區'

            rec = dict(r)
            # Recalculate theory from standard_time if not locked
            if r['is_locked']:
                rec['theory_operators'] = r['tct']  # fixed value
            else:
                rec['theory_operators'] = _calc_theory(r['standard_time'], eolr)

            # Attach group info if this process is grouped
            if r['id'] in group_map:
                rec['group_info'] = group_map[r['id']]
            else:
                rec['group_info'] = None

            if z not in zone_map:
                zone_map[z] = []
            zone_map[z].append(rec)

            # Accumulate hand total (non-裁斷機 + non-offline zones, non-summary)
            offline = OFFLINE_ZONES.get(segment, [])
            if segment == 'cutting' and z not in ('裁斷機', '_summary') and z not in offline and rec['theory_operators']:
                hand_total += rec['theory_operators']

        # Build ordered list of zones — always include 水蜘蛛 even if empty
        order = list(ZONE_ORDER.get(segment, []))
        seen = set(order)
        for z in zone_map:
            if z not in seen:
                order.append(z)

        zones = []
        for z in order:
            if z in ('_summary', '待分區'):
                # _summary / 待分區：只有真的有資料(孤兒工序)才顯示
                if z in zone_map:
                    zones.append({'zone': z, 'rows': zone_map[z], 'always_show': False})
            elif z in seen:
                # ZONE_ORDER 內的標準區(主流/支流/電腦針車/折边/水蜘蛛/成型主區/成型UV/
                # 打粗/照射/水洗/貼底/裁斷機…)：空的也固定顯示框架(表頭 + ＋號)，
                # 讓所有鞋型結構一致，差異只在有無資料
                zones.append({'zone': z, 'rows': zone_map.get(z, []), 'always_show': True})
            elif z in zone_map:
                # ZONE_ORDER 之外、僅存在於資料的額外 zone：有資料才顯示
                zones.append({'zone': z, 'rows': zone_map[z], 'always_show': False})

        # Update _summary row theory_operators with computed hand_total
        for z_entry in zones:
            if z_entry['zone'] == '_summary':
                for row in z_entry['rows']:
                    row['theory_operators'] = round(hand_total, 4)

        return {
            'ok': True, 'header_id': header_id, 'segment': segment,
            'eolr': eolr, 'stage': stage, 'zones': zones,
            'hand_total': round(hand_total, 4),
        }
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── Task E (2026-07-12): IE 產能彙總表導出（規格回源，欄名讀自真實來源，非臆造）──────
# 來源 = data/source_files/IE編製/廠務編製自動計算.xlsx 之「數據源-IE标准」sheet 表頭（36 欄）。
# 註：原規格檔 IE产能导入格式规格_20260625.md 不存在；回源後實際欄數為 36（非 29）→ 待 Jim 定案
#     要 36 全欄或指定 29 欄子集。這裡照「真實 36 欄」輸出，不臆造欄位。
IE_CAPACITY_COLS = [
    '輔助值', '季度', 'Layout时产能', 'Layout类型', 'Article', '鞋型名称', '标准PPH',
    '贴底CT', '电脑针车CT', '折边自动裁断CT', '同材共裁CT', '移印YingHuiCT', '贴补强转印CT',
    '打粗水洗UV照射CT', 'StockfittingEOLR', 'Stockfitting贴底人数',
    'Stockfitting打粗水洗UV照射人数', 'StockfittingSTF标准人数',
    '裁断标准产能', '裁断标准人数', '针车标准产能', '针车标准人数',
    '成型标准产能', '成型标准人数', '贴底标准产能', '贴底标准人数',
    '同材共裁标准产能', '同材共裁标准人数', '自动化标准产能', '自动化标准人数',
    '电脑针车标准产能', '电脑针车标准人数', 'STF标准产能', 'STF标准人数',
    'CSA标准人数', 'C2B标准人数',
]

def export_ie_capacity():
    """回傳 {columns, rows}。columns = 真實來源 36 欄名（Task G 定案：36 全欄，
    與 廠務編製自動計算.xlsx「數據源-IE标准」sheet 逐欄一致；先前『29 欄』出自已丟失
    規格檔，作廢）。rows = 每個型體一列。
    取值來源定案（Task G）：IE 鎖定版 + offline 撥人（照 39_VERSION_CONTROL_DESIGN /
    28_BIANCHE_SPEC 主流程）。
    目前只落地「可從本系統確定推得」的欄位（季度/Article/鞋型名称/StockfittingEOLR）；
    其餘產能/人數欄依賴 IE 鎖定版 SUM.C2B 與 offline 撥人資料 → 值維持 BLOCKED、留空、
    不臆造。解鎖條件（二擇一）：在 ME129 執行（有真實 IE 鎖定資料），或把 IE 來源 xlsx
    匯入 Code 機後填值驗收。"""
    conn = get_conn()
    try:
        hdrs = conn.execute(
            'SELECT id, model_name, season, eolr FROM ob_header ORDER BY id').fetchall()
        locked_hdr = {r[0] for r in conn.execute(
            'SELECT DISTINCT header_id FROM ie_stage WHERE COALESCE(is_approved,0)=1').fetchall()}
        rows = []
        for h in hdrs:
            arts = [r[0] for r in conn.execute(
                'SELECT art FROM ob_articles WHERE header_id=? ORDER BY art', (h['id'],)).fetchall()]
            row = {c: '' for c in IE_CAPACITY_COLS}
            row['季度'] = h['season'] or ''
            row['Article'] = ', '.join(arts)
            row['鞋型名称'] = (h['model_name'] or '').replace(' Target Output', '').strip()
            row['StockfittingEOLR'] = h['eolr']
            # Task V：邏輯層已驗證欄位——有鎖定版 IE 時，填「已知公式」人數欄（與編制表 Step6 同源）。
            # 裁断=理論(Σstd×EOLR/3600)、針車/成型=實際人數(Σactual_operators)、CSA=三者和。
            # 產能/CT/PPH/Layout 等欄公式出自已丟失的『數據源-IE标准』規格 → 仍留空（不臆造）。
            if h['id'] in locked_hdr:
                # ★★2026-10-12(中樞 20261012_1045 條 1:禁止頂替;Jim 09:45『MP 加總只有一個公式,全部是加總所有的實際人數』):
                #   原本『裁斷 = 理論(Σstd×EOLR/3600)、針車/成型 = 實際人數且 NULL 當 0』:裁斷用理論頂替實際、未填當 0 = 兩個都違規。
                #   改成:三段都是【實際人數】加總(按列的 segment 欄,不再靠寫死的分區名集合——品包、其它直工、移印、轉印都含入);
                #   未填的列不計入、也不當 0;一列都沒填 ⇒ 留空(不是 0);部分未填 ⇒ 填已填列的加總,並在 `_missing` 指名有幾列未填
                #   (匯出時寫成儲存格註解,不新增欄,36 欄不動)。
                prc = conn.execute(
                    'SELECT segment, zone, actual_operators FROM ie_process '
                    "WHERE header_id=? AND (flag IS NULL OR flag!='deleted')", (h['id'],)).fetchall()
                sums, filled, miss = {}, {}, {}
                for p in prc:
                    sg = p['segment']
                    if p['actual_operators'] is None:
                        miss[sg] = miss.get(sg, 0) + 1
                    else:
                        sums[sg] = sums.get(sg, 0.0) + float(p['actual_operators'])
                        filled[sg] = filled.get(sg, 0) + 1
                for col, sg in (('裁断标准人数', 'cutting'), ('针车标准人数', 'stitching'), ('成型标准人数', 'assembly')):
                    row[col] = round(sums[sg], 1) if filled.get(sg) else ''
                got = [sg for sg in ('cutting', 'stitching', 'assembly') if filled.get(sg)]
                row['CSA标准人数'] = round(sum(sums[sg] for sg in got), 1) if got else ''
                row['_missing'] = {col: miss.get(sg, 0) for col, sg in (('裁断标准人数', 'cutting'), ('针车标准人数', 'stitching'), ('成型标准人数', 'assembly')) if miss.get(sg)}
                if len(got) < 3 and row['CSA标准人数'] != '':
                    row['_missing']['CSA标准人数'] = 3 - len(got)         # 這裡的數字 = 還有幾段一列都沒填(CSA 只加了已有的段)
            rows.append(row)
        return {'ok': True, 'columns': IE_CAPACITY_COLS, 'rows': rows}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'columns': IE_CAPACITY_COLS, 'rows': []}
    finally:
        conn.close()


def save_ie_edit(process_id, stage_id, field, value, user):
    conn = get_conn()
    try:
        # 版本控制 Step 2: 鎖定版不可覆蓋，必須另存新版本
        if _process_stage_locked(conn, process_id):
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        old_row = conn.execute(
            f'SELECT {field} FROM ie_process WHERE id=?', (process_id,)
        ).fetchone()
        old_value = str(old_row[0]) if old_row and old_row[0] is not None else None
        # Apply immediately to ie_process so values survive reload/merge
        conn.execute(f'UPDATE ie_process SET {field}=? WHERE id=?', (value, process_id))
        # Record with status='applied' for audit trail
        conn.execute('''
            INSERT INTO ie_edit_log (process_id, stage_id, field, old_value, new_value, user, status)
            VALUES (?,?,?,?,?,?, 'applied')
        ''', (process_id, stage_id, field, old_value, str(value), user))
        conn.commit()
        log_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        return {'ok': True, 'log_id': log_id}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def approve_ie_edit(log_id, approver):
    conn = get_conn()
    try:
        log_row = conn.execute(
            'SELECT process_id, field, new_value FROM ie_edit_log WHERE id=? AND status=?',
            (log_id, 'pending')
        ).fetchone()
        if not log_row:
            return {'ok': False, 'error': 'log not found or already processed'}
        conn.execute(
            f'UPDATE ie_process SET {log_row["field"]}=? WHERE id=?',
            (log_row['new_value'], log_row['process_id'])
        )
        conn.execute(
            'UPDATE ie_edit_log SET status=?, user=? WHERE id=?',
            ('approved', approver, log_id)
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def add_ie_process_row(header_id, segment, zone, process_name, standard_time, stage_id, user='demo', part_name=None, tct=None,
                       mat_cat=None, process_name_zh=None, cut_per_hour=None, qty_per_pair=None, layers_per_cut=None, actual_operators=None,
                       normal_time=None, allowance_pct=None, interlock_cut=None):
    """Add a new process row and log the action."""
    # Auto-compute standard_time for stitching/assembly/STF rows (normal_time × allowance)
    # Cutting type A (裁斷機) intentionally stores NULL — frontend computes live from three fields
    if standard_time is None and normal_time is not None:
        try:
            ap = float(allowance_pct) if allowance_pct is not None else 10.0
            standard_time = round(float(normal_time) * (1 + ap / 100), 4)
        except (TypeError, ValueError):
            pass
    conn = get_conn()
    try:
        # 版本控制: 新工序綁到當前有效版本（stage_id 省略時自動解析）
        eff_stage = _effective_stage_id(conn, header_id, stage_id)
        if _stage_locked(conn, eff_stage):  # Step 2: 鎖定版不可改
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        # Look up art from existing rows for this header
        art_row = conn.execute(
            'SELECT art FROM ie_process WHERE header_id=? LIMIT 1', (header_id,)
        ).fetchone()
        art = art_row['art'] if art_row else str(header_id)
        # Find max seq in this zone (同版)
        max_seq = conn.execute(
            'SELECT MAX(seq) FROM ie_process WHERE header_id=? AND segment=? AND zone=? '
            'AND (stage_id=? OR ? IS NULL)',
            (header_id, segment, zone, eff_stage, eff_stage)
        ).fetchone()[0] or 0
        conn.execute('''
            INSERT INTO ie_process (header_id, art, segment, zone, seq, process_name, part_name, tct, standard_time, flag,
                                    mat_cat, process_name_zh, cut_per_hour, qty_per_pair, layers_per_cut, actual_operators,
                                    normal_time, allowance_pct, interlock_cut, stage_id)
            VALUES (?,?,?,?,?,?,?,?,?, 'new',?,?,?,?,?,?,?,?,?,?)
        ''', (header_id, art, segment, zone, max_seq + 1, process_name, part_name, tct, standard_time,
              mat_cat, process_name_zh, cut_per_hour, qty_per_pair, layers_per_cut, actual_operators,
              normal_time, allowance_pct, (int(interlock_cut) if interlock_cut else 1), eff_stage))
        conn.commit()
        new_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        # Log as edit
        conn.execute('''
            INSERT INTO ie_edit_log (process_id, stage_id, field, old_value, new_value, user, status)
            VALUES (?,?,'_add',NULL,?,?,'pending')
        ''', (new_id, stage_id, process_name, user))
        conn.commit()
        return {'ok': True, 'process_id': new_id}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def insert_ie_process_row_after(after_process_id, process_name, stage_id, user='demo', part_name=None, tct=None,
                                mat_cat=None, process_name_zh=None, cut_per_hour=None, qty_per_pair=None,
                                layers_per_cut=None, actual_operators=None, normal_time=None, allowance_pct=None,
                                standard_time=None):
    """Insert a new process row directly BELOW an existing row (same segment/zone),
    pushing all later rows in that zone down by one seq. Mirrors add_ie_process_row."""
    if standard_time is None and normal_time is not None:
        try:
            ap = float(allowance_pct) if allowance_pct is not None else 10.0
            standard_time = round(float(normal_time) * (1 + ap / 100), 4)
        except (TypeError, ValueError):
            pass
    conn = get_conn()
    try:
        anchor = conn.execute(
            'SELECT header_id, art, segment, zone, seq, stage_id FROM ie_process WHERE id=?', (after_process_id,)
        ).fetchone()
        if not anchor:
            return {'ok': False, 'error': 'anchor row not found'}
        header_id = anchor['header_id']
        art       = anchor['art']
        segment   = anchor['segment']
        zone      = anchor['zone']
        after_seq = anchor['seq'] if anchor['seq'] is not None else 0
        # 版本控制: 新列繼承 anchor 的版本（同版插入）
        eff_stage = anchor['stage_id'] if anchor['stage_id'] is not None else _effective_stage_id(conn, header_id, stage_id)
        if _stage_locked(conn, eff_stage):  # Step 2: 鎖定版不可改
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        # Push later rows in the same zone down by one, so the new row slots in right after anchor (同版)
        conn.execute(
            'UPDATE ie_process SET seq = seq + 1 WHERE header_id=? AND segment=? AND zone=? AND seq > ? '
            'AND (stage_id=? OR ? IS NULL)',
            (header_id, segment, zone, after_seq, eff_stage, eff_stage)
        )
        conn.execute('''
            INSERT INTO ie_process (header_id, art, segment, zone, seq, process_name, part_name, tct, standard_time, flag,
                                    mat_cat, process_name_zh, cut_per_hour, qty_per_pair, layers_per_cut, actual_operators,
                                    normal_time, allowance_pct, stage_id)
            VALUES (?,?,?,?,?,?,?,?,?, 'new',?,?,?,?,?,?,?,?,?)
        ''', (header_id, art, segment, zone, after_seq + 1, process_name, part_name, tct, standard_time,
              mat_cat, process_name_zh, cut_per_hour, qty_per_pair, layers_per_cut, actual_operators,
              normal_time, allowance_pct, eff_stage))
        conn.commit()
        new_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        conn.execute('''
            INSERT INTO ie_edit_log (process_id, stage_id, field, old_value, new_value, user, status)
            VALUES (?,?,'_add',NULL,?,?,'pending')
        ''', (new_id, stage_id, process_name, user))
        conn.commit()
        return {'ok': True, 'process_id': new_id, 'segment': segment, 'zone': zone}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def delete_ie_process_row(process_id, stage_id, user='demo'):
    """Soft-delete: mark flag='deleted' and log."""
    ALLOWED = {'actual_operators', 'standard_time', 'normal_time', 'cut_per_hour',
               'qty_per_pair', 'layers_per_cut', 'process_name', 'process_name_vi',
               'allowance_pct', 'flag', '_add', '_delete'}
    conn = get_conn()
    try:
        if _process_stage_locked(conn, process_id):  # Step 2: 鎖定版不可刪
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        old_row = conn.execute(
            'SELECT process_name, flag FROM ie_process WHERE id=?', (process_id,)
        ).fetchone()
        if not old_row:
            return {'ok': False, 'error': 'row not found'}
        conn.execute("UPDATE ie_process SET flag='deleted' WHERE id=?", (process_id,))
        conn.execute('''
            INSERT INTO ie_edit_log (process_id, stage_id, field, old_value, new_value, user, status)
            VALUES (?,?,'_delete',?,'deleted',?,'pending')
        ''', (process_id, stage_id, old_row['process_name'], user))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def save_ie_process_group(header_id, segment, zone, stage_id, process_ids, headcount, note=''):
    """Save or update a process grouping, then reorder seq so merged rows are adjacent."""
    import json as _json
    conn = get_conn()
    try:
        # 版本控制: 合併綁到當前有效版本
        eff_stage = _effective_stage_id(conn, header_id, stage_id)
        if _stage_locked(conn, eff_stage):  # Step 2: 鎖定版不可改
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        # Remove existing groups that overlap these process_ids (同版)
        existing = conn.execute(
            'SELECT id, process_ids FROM ie_process_group '
            'WHERE header_id=? AND segment=? AND zone=? AND (stage_id=? OR ? IS NULL)',
            (header_id, segment, zone, eff_stage, eff_stage)
        ).fetchall()
        pid_set = set(int(p) for p in process_ids)
        for eg in existing:
            old_pids = set(_json.loads(eg['process_ids']))
            if old_pids & pid_set:
                conn.execute('DELETE FROM ie_process_group WHERE id=?', (eg['id'],))
        conn.execute('''
            INSERT INTO ie_process_group (header_id, segment, zone, stage_id, process_ids, headcount, note)
            VALUES (?,?,?,?,?,?,?)
        ''', (header_id, segment, zone, eff_stage, _json.dumps([int(p) for p in process_ids]), headcount, note))
        # B3-3：新群組的合併人數同步落格（與實際人數並行）。舊欄 headcount 保留不動。
        _sync_group_headcount_cell(conn, conn.execute('SELECT last_insert_rowid()').fetchone()[0],
                                   headcount)

        # Reorder seq so merged processes sit adjacent (at the position of the earliest merged process).
        # actual_operators on each ie_process row is NOT touched — values survive merge/unmerge. (同版)
        all_rows = conn.execute(
            'SELECT id FROM ie_process '
            'WHERE header_id=? AND segment=? AND zone=? AND (flag IS NULL OR flag != \'deleted\') '
            'AND (stage_id=? OR ? IS NULL) '
            'ORDER BY seq ASC, id ASC',
            (header_id, segment, zone, eff_stage, eff_stage)
        ).fetchall()
        all_ids = [r['id'] for r in all_rows]
        if all_ids:
            merged_in_order = [rid for rid in all_ids if rid in pid_set]
            non_merged      = [rid for rid in all_ids if rid not in pid_set]
            # anchor = how many non-merged rows come before the first merged row
            first_merged_pos = all_ids.index(merged_in_order[0])
            anchor = sum(1 for rid in all_ids[:first_merged_pos] if rid not in pid_set)
            new_order = non_merged[:anchor] + merged_in_order + non_merged[anchor:]
            for new_seq, rid in enumerate(new_order, start=1):
                conn.execute('UPDATE ie_process SET seq=? WHERE id=?', (new_seq, rid))

        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def _sync_group_headcount_cell(conn, group_id, headcount):
    """B3-3：合併人數同步落格到 ie_group_headcount(group_id, eolr)——與實際人數並行。

    ★為什麼合併人數也要分格：
      實際人數已經是「版本×ART×EOLR 一格一列」(ie_process_actual)。合併人數若還是
      ie_process_group.headcount 一個單值，同一個群組在 60 / 120 兩種產線下就只能有一個數字，
      分格的意義在它身上等於沒有——兩邊會對不起來，而且是**安靜地**對不起來。

    ★ie_process_group.headcount 保留不動（只加不改）：
      舊欄留著才有東西可對帳（子表逐格 vs 舊欄），也才回得去。同 ie_process.actual_operators。

    ★EOLR 從 group 的 header 取：group 屬於某個 header，header↔ART 1:1、每 ART 今日恰一 EOLR。
      取不到 eolr → 不寫格（不猜座標），舊欄照常寫，不讓主流程失敗。
    """
    row = conn.execute(
        'SELECT h.eolr FROM ie_process_group g JOIN ob_header h ON h.id = g.header_id '
        'WHERE g.id = ?', (group_id,)).fetchone()
    eolr = row['eolr'] if row else None
    if eolr is None:
        return False
    conn.execute(
        'INSERT INTO ie_group_headcount (group_id, eolr, headcount, updated_at) VALUES (?,?,?,?) '
        'ON CONFLICT(group_id, eolr) DO UPDATE SET headcount=excluded.headcount, '
        'updated_at=excluded.updated_at',
        (group_id, int(eolr), headcount, now_iso()))
    return True


def update_ie_process_group(group_id, headcount):
    """Update headcount for an existing group（同步落格 ie_group_headcount，B3-3）。"""
    conn = get_conn()
    try:
        conn.execute('UPDATE ie_process_group SET headcount=? WHERE id=?', (headcount, group_id))
        _sync_group_headcount_cell(conn, group_id, headcount)
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def delete_ie_process_group(group_id):
    """Delete a group. Each process retains its own actual_operators (not cleared)."""
    conn = get_conn()
    try:
        conn.execute('DELETE FROM ie_process_group WHERE id=?', (group_id,))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_ie_process_groups(header_id, segment):
    """Return all groupings for a header/segment."""
    conn = get_conn()
    try:
        rows = conn.execute(
            'SELECT id, zone, process_ids, headcount, note FROM ie_process_group WHERE header_id=? AND segment=?',
            (header_id, segment)
        ).fetchall()
        return {'ok': True, 'groups': [dict(r) for r in rows]}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def create_ie_stage(header_id, stage_name, source_stage_id=None):
    """另存新版本 = 建新 stage + 複製「來源版本」的所有工序與合併到新 stage。
    source_stage_id 省略 → 複製當前有效版本。新版本是來源版的完整獨立副本，
    之後改新版不影響來源版。"""
    conn = get_conn()
    try:
        src_stage = _effective_stage_id(conn, header_id, source_stage_id)

        # ── 命名防呆（後端強制，API 直接呼叫也防；前端擋是輔助）──────────────
        name = (stage_name or '').strip()
        # 1) 空白/純空格 → 有意義的預設名
        if not name:
            from datetime import datetime
            name = '新版本 ' + datetime.now().strftime('%m/%d')
        # 2) 同 header 重名 → 自動加序號區分（DUP → DUP (2) → DUP (3)）
        existing = {r[0] for r in conn.execute(
            'SELECT stage_name FROM ie_stage WHERE header_id=?', (header_id,)).fetchall()}
        if name in existing:
            n = 2
            while f'{name} ({n})' in existing:
                n += 1
            name = f'{name} ({n})'
        stage_name = name

        conn.execute('INSERT INTO ie_stage (header_id, stage_name, is_approved) VALUES (?,?,0)',
                     (header_id, stage_name))
        new_stage = conn.execute('SELECT last_insert_rowid()').fetchone()[0]

        copied_rows = 0
        id_map = {}  # old process id -> new process id（供 group 重新對應）
        if src_stage:
            # 動態欄位清單：複製除 id 外全部欄位，stage_id 換成新版
            cols = [r[1] for r in conn.execute('PRAGMA table_info(ie_process)')]
            copy_cols = [c for c in cols if c != 'id']
            select_list = ', '.join(copy_cols)
            insert_list = ', '.join(copy_cols)
            placeholders = ', '.join('?' * len(copy_cols))
            stage_idx = copy_cols.index('stage_id')

            src_rows = conn.execute(
                f'SELECT id, {select_list} FROM ie_process WHERE header_id=? AND stage_id=?',
                (header_id, src_stage)
            ).fetchall()
            for r in src_rows:
                old_id = r['id']
                vals = [r[c] for c in copy_cols]
                vals[stage_idx] = new_stage  # 綁新版
                conn.execute(
                    f'INSERT INTO ie_process ({insert_list}) VALUES ({placeholders})', vals)
                id_map[old_id] = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
                copied_rows += 1

            # 複製合併群組，process_ids 重新對應到新 rows
            import json as _json
            gcols = [r[1] for r in conn.execute('PRAGMA table_info(ie_process_group)')]
            gcopy = [c for c in gcols if c != 'id']
            g_sel = ', '.join(gcopy)
            g_ph  = ', '.join('?' * len(gcopy))
            src_groups = conn.execute(
                f'SELECT {g_sel} FROM ie_process_group WHERE header_id=? AND stage_id=?',
                (header_id, src_stage)
            ).fetchall()
            for g in src_groups:
                gvals = {c: g[c] for c in gcopy}
                gvals['stage_id'] = new_stage
                try:
                    old_pids = _json.loads(g['process_ids'])
                    gvals['process_ids'] = _json.dumps(
                        [id_map[p] for p in old_pids if p in id_map])
                except Exception:
                    pass
                conn.execute(
                    f'INSERT INTO ie_process_group ({g_sel}) VALUES ({g_ph})',
                    [gvals[c] for c in gcopy])

        conn.commit()
        return {'ok': True, 'stage_id': new_stage, 'stage_name': stage_name,
                'copied_rows': copied_rows, 'source_stage_id': src_stage}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def model_stage_ever_approved(model_id, stage_id, conn=None):
    """★這一版【曾經通過過】嗎(★裁定 5:通過後又反審核的,★仍然算通過過)。

    ★★為什麼不能只看 `model_ie_stage_approved`(★這一條是本函式存在的全部理由):
      ★反審核走 `unapprove_review()` → `unlock_model()`,★它會把
      `model_ie_stage_approved` 那一列★清掉 —— ★只看那張表的話,
      ★「通過後又反審核」的版本會★變成【查無通過紀錄】⇒ ★變成可刪,
      ★而裁定 5 逐字說它★不能刪。
    ★∴ 第二個來源是 `ie_review`:★通過那一筆(`status='approved'` ＋ `model_stage_id`)
      ★反審核★不會改它 —— `unapprove_review()` 是【INSERT 一列 unapproved】,
      ★不是把原本那一列改掉(★該函式 docstring 逐字:「原本那一列是『通過』這件事
      發生過的證據,改掉它等於改帳」)⇒ ★那一列就是「曾通過」的帳。
    """
    own = conn is None
    c = conn or get_conn()
    try:
        r = c.execute('SELECT 1 FROM model_ie_stage_approved '
                      'WHERE model_id=? AND stage_id=?',
                      (model_id, int(stage_id))).fetchone()
        if r:
            return True
        r = c.execute("SELECT 1 FROM ie_review WHERE model_stage_id=? "
                      "AND status='approved'", (int(stage_id),)).fetchone()
        return bool(r)
    except Exception:
        return False
    finally:
        if own:
            c.close()


def delete_model_ie_stage(model_id, stage_id, user=''):
    """★S14 K8 E-15 / ★裁定 5(Jim 2026-08-18):★刪掉一個【沒通過過】的版本。

    ★裁定 5 逐字:「★未審核通過的可刪;★已通過的、以及通過後又反審核的版本,★都不能刪」
      ⇒ 擋的判準是 `model_stage_ever_approved()`(★兩個來源,見該函式)。

    ★刪的範圍 = ★`create_model_ie_stage()` 複製過去的【整組】,★一張不多一張不少:
      `model_ie_process` / `model_ie_row_actual` / `model_ie_post_actual` /
      `model_ie_post_value` / `model_ie_process_group` / `model_ie_group_headcount`
      ＋ 這一版的 `model_ie_stage_snapshot`。
      ★★兩支必須成對:★另存複製了七張、刪只刪一張的話,★孤兒列會掛在
      【已經不存在的 stage】底下 —— ★而下一次 `last_insert_rowid()` 把那個 id 發給別人時,
      ★那些孤兒列會★長回別人的版本裡。
    ★回 `{ok, deleted:{...}}`;★擋下來時回 `{ok:False, code:409, error}`,
      ★由路由把 `code` 換成 HTTP 狀態(★409 = 「這一版的狀態不允許」,不是 400 打錯字)。
    """
    conn = get_conn()
    try:
        r = conn.execute('SELECT id, stage_name FROM model_ie_stage '
                         'WHERE id=? AND model_id=?',
                         (int(stage_id), model_id)).fetchone()
        if not r:
            return {'ok': False, 'code': 404, 'error': '這一版不存在'}
        if model_stage_ever_approved(model_id, stage_id, conn=conn):
            return {'ok': False, 'code': 409,
                    'error': '「%s」已經審核通過過，不能刪除'
                             '（通過後又反審核的版本也一樣）' % (r['stage_name'] or stage_id)}
        rids = [x[0] for x in conn.execute(
            'SELECT id FROM model_ie_process WHERE model_id=? AND stage_id=?',
            (model_id, int(stage_id)))]
        gids = [x[0] for x in conn.execute(
            'SELECT id FROM model_ie_process_group WHERE model_id=? AND stage_id=?',
            (model_id, int(stage_id)))]
        n_pv = n_ra = n_pa = n_hc = 0
        for _rid in rids:
            n_pv += conn.execute('DELETE FROM model_ie_post_value WHERE row_id=?',
                                 (_rid,)).rowcount or 0
            n_ra += conn.execute('DELETE FROM model_ie_row_actual WHERE row_id=?',
                                 (_rid,)).rowcount or 0
            n_pa += conn.execute('DELETE FROM model_ie_post_actual WHERE row_id=?',
                                 (_rid,)).rowcount or 0
        for _gid in gids:
            n_hc += conn.execute(
                'DELETE FROM model_ie_group_headcount WHERE group_id=?',
                (_gid,)).rowcount or 0
        n_g = conn.execute(
            'DELETE FROM model_ie_process_group WHERE model_id=? AND stage_id=?',
            (model_id, int(stage_id))).rowcount or 0
        n_r = conn.execute(
            'DELETE FROM model_ie_process WHERE model_id=? AND stage_id=?',
            (model_id, int(stage_id))).rowcount or 0
        n_sn = conn.execute(
            'DELETE FROM model_ie_stage_snapshot WHERE model_id=? AND stage_id=?',
            (model_id, int(stage_id))).rowcount or 0
        conn.execute('DELETE FROM model_ie_stage WHERE id=? AND model_id=?',
                     (int(stage_id), model_id))
        conn.commit()
        return {'ok': True, 'model_id': model_id, 'stage_id': int(stage_id),
                'stage_name': r['stage_name'],
                'deleted': {'rows': n_r, 'post_values': n_pv, 'row_actual': n_ra,
                            'post_actual': n_pa, 'groups': n_g, 'headcount': n_hc,
                            'snapshots': n_sn}}
    except Exception as ex:
        return {'ok': False, 'code': 400, 'error': str(ex)}
    finally:
        conn.close()


def get_model_ie_stages(model_id):
    """該 Model 的版本清單（新→舊）。對應 header 路的 `get_ie_stages()`。"""
    conn = get_conn()
    try:
        rows = [dict(r) for r in conn.execute(
            'SELECT id, stage_name, is_approved, approved_at, approved_by, '
            '       created_by, created_at '
            '  FROM model_ie_stage WHERE model_id=? ORDER BY id DESC',
            (model_id,))]
        _cnt = {r[0]: r[1] for r in conn.execute(
            'SELECT stage_id, COUNT(*) FROM model_ie_process WHERE model_id=? GROUP BY stage_id', (model_id,))}
        for r in rows:
            r['row_count'] = _cnt.get(r['id'], 0)         # A-2:刪版確認框要指名「這一版有幾道資料」
    finally:
        conn.close()
    # 暫存版不進清單;超過 12 小時沒人認領的(使用者關了頁沒按另存)順手清掉
    _old = [r['id'] for r in rows if str(r['stage_name']).startswith(SCRATCH_PREFIX)
            and _scratch_age_hours(r.get('created_at')) > 12]
    for _sid in _old:
        try:
            delete_model_ie_stage(model_id, _sid, user='system:scratch-purge')
        except Exception:
            pass
    return [r for r in rows if not str(r['stage_name']).startswith(SCRATCH_PREFIX)]


def _scratch_age_hours(created_at):
    try:
        from datetime import datetime as _d
        t = _d.strptime(str(created_at)[:19], '%Y-%m-%d %H:%M:%S')
        return (_d.utcnow() - t).total_seconds() / 3600.0
    except Exception:
        return 0.0


def rename_model_ie_stage(model_id, stage_id, new_name, user=''):
    """把【暫存版】改名成正式草稿(= 鎖定版上「另存新版」的收尾)。只准改暫存版;名字重複就加 (2)。"""
    conn = get_conn()
    try:
        r = conn.execute('SELECT stage_name FROM model_ie_stage WHERE id=? AND model_id=?',
                         (stage_id, model_id)).fetchone()
        if not r:
            return {'ok': False, 'error': '版本不存在'}
        if not str(r[0]).startswith(SCRATCH_PREFIX):
            return {'ok': False, 'error': '只有暫存版可以這樣改名'}
        name = (new_name or '').strip()
        if not name:
            from datetime import datetime as _dt
            name = '新版本 ' + _dt.now().strftime('%m/%d')
        existing = {x[0] for x in conn.execute(
            'SELECT stage_name FROM model_ie_stage WHERE model_id=? AND id<>?', (model_id, stage_id))}
        if name in existing:
            n = 2
            while '%s (%d)' % (name, n) in existing:
                n += 1
            name = '%s (%d)' % (name, n)
        conn.execute('UPDATE model_ie_stage SET stage_name=? WHERE id=?', (name, stage_id))
        conn.commit()
        return {'ok': True, 'stage_id': stage_id, 'stage_name': name}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ★`_model_active_stage()` 原本定義在這裡（「沒指定 → 最新版」）。
#   G2-3 把它上移到寫入路那一段並改成**與 header 路同口徑**（鎖定版優先），
#   兩份會腐爛成兩種答案（D-42），∴ 這裡不留第二份。

# ── Model 路 · 實際人數合併（C-103，B1／G-37）─────────────────────────────
#
#   ★為什麼要有這一段（實得,不是設計偏好）:
#     合併在 header 路是完整的（`ie_process_group` + `ie_group_headcount` + 6 支函式）,
#     ★model 路 **一支都沒有** —— `grep model_ie_process_group` 全庫 0 命中。
#     而【最終界面 = Model 路】（C-063,規格第一~十二部寫了六處）⇒
#     ★員工在新頁上**根本做不到合併**,而規格 3-4／14-2 早就寫了這個功能。
#     這就是 G-37,也是「合併實際人數躺了十天沒被發現」的資料層那一半。


def _model_stage_locked(conn, stage_id):
    """該 Model 版本是不是鎖定版(對外基準,不可改)。

    ★與 header 路的 `_stage_locked()` 同一條紀律(R11／F-062:鎖定版 ＝ trusted source,
      下游編制表就從這裡取數 —— 鎖不住,下游每個數字都不算數)。
    ★`stage_id` 為 None → 回 False(沒有版本可鎖,不擋),不猜。
    """
    if not stage_id:
        return False
    r = conn.execute('SELECT is_approved FROM model_ie_stage WHERE id=?',
                     (stage_id,)).fetchone()
    return bool(r and r['is_approved'])


def model_ie_groups(conn, model_id, stage_id, segment=None, zone=None, eolr=None):
    """讀該 Model 該版的合併群（可再限定段/分區/EOLR）。

    回 [{id, segment, zone, seqs:[int], note, headcount}]。
    ★`headcount` 依 `eolr` 取；沒給 eolr → 回 `None`（呼叫端自己決定要哪一版的人數）。
    ★★群組跨兩版共用、人數每版一列（M039 desc）：∴ 這裡是 LEFT JOIN 不是 JOIN ——
      用 JOIN 會讓「群建了但這一版還沒填人數」的群組**整個消失**,
      而畫面上看起來就像沒合併過（安靜地不見）。
    """
    import json as _json
    # ★M061(工單 20261013 第三項):群組是 per EOLR——`eolr` 給了就只回【這一版自己的群】(成員、人數都是這一版的);
    #   不給 ⇒ 全部版的群(每個帶自己的 `eolr`,人數取該群自己那一版)。
    q = ('SELECT g.id, g.segment, g.zone, g.seqs, g.note, g.eolr, h.headcount '
         'FROM model_ie_process_group g '
         'LEFT JOIN model_ie_group_headcount h '
         '  ON h.group_id = g.id AND h.eolr = g.eolr '
         'WHERE g.model_id = ? AND g.stage_id = ?')
    args = [model_id, stage_id]
    if eolr is not None:
        q += ' AND g.eolr = ?'; args.append(int(eolr))
    if segment:
        q += ' AND g.segment = ?'; args.append(segment)
    if zone:
        q += ' AND g.zone = ?'; args.append(zone)
    out = []
    for r in conn.execute(q, args):
        out.append({'id': r['id'], 'segment': r['segment'], 'zone': r['zone'],
                    'seqs': [int(x) for x in _json.loads(r['seqs'])],
                    'note': r['note'], 'headcount': r['headcount'], 'eolr': r['eolr']})
    return out


def model_save_ie_group(model_id, eolr, segment, zone, seqs, headcount,
                        note='', stage_id=None, user=''):
    """建一個合併群 + 寫該 EOLR 的合計人數（★同一個交易,規格 14-3）。"""
    import json as _json
    _hp = _headcount_problem(headcount)
    if _hp:
        return {'ok': False, 'error': _hp, 'code': 'HEADCOUNT_INVALID'}
    conn = get_conn()
    try:
        # ★★C-323（2026-08-18，S9-2 8-8 真畫面實得）：★這裡原本擋不到【畫面按下去的那個鎖】。
        #   ★★兩份「鎖定」,★不是同一張表:
        #     ① ★畫面那顆「設為鎖定版」→ `lock_model()` → `set_stage_approved()`
        #        → 寫的是 ★**header 路的 `ie_stage.is_approved`**
        #     ② ★本函式原本只呼叫 `_model_stage_locked(conn, st)`
        #        → 查的是 ★**model 路的 `model_ie_stage.is_approved`**
        #   ⇒ ★★兩張不同的表 ⇒ ★①鎖了、②查不到 ⇒ ★這道閘★從來沒有生效過。
        #   ★★S9-2 8-8 真畫面實得(★三層驗,逐層都紅):
        #     畫面層 lockbar=True、★合併鈕與解除鈕★仍然可見
        #     API 層 直打 PATCH → ★**200**(期望 409)
        #     ★資料層 ★回頭查 DB:headcount ★9.0 → **77.0** ⇒ ★★值真的被改了
        #   ★★為什麼嚴重:★鎖定版 = 下游【編制表】的取數來源(F-062)——
        #     ★改得動它 = ★整廠 MP 的來源可以被靜默改掉,★而畫面顯示它是鎖定版。
        #   ★修法:★改用 `_model_frozen_error(model_id, conn, stage_id, eolr)` —— ★與【改一格／整批存／
        #     刪道／插道】四條寫入路★走同一道閘。該函式自己的註解逐字寫著:
        #     「同一條規則有四份表述,★而漏掉一條是**安靜的**」——
        #     ★★合併這三支就是★第五、六、七條路,★當時沒有一起折進來。
        #   ★它同時擋【鎖定】與【待審中】(05 部 #13:四角色皆不可改),★兩種凍結一個入口。
        _fz = _model_frozen_error(model_id, conn, stage_id, eolr)
        if _fz:
            return _fz

        # ★`_model_stage_or_error()` 回的是 **(sid, err) 兩元組**,不是單值。
        #   ★第一版寫成單值 → `st` 是 tuple → 直接被綁進 SQL 參數,
        #     報「type 'tuple' is not supported」。★介面讀錯,不是功能壞。
        st, serr = _model_stage_or_error(conn, model_id, stage_id, user)
        if serr:
            return serr
        if _model_stage_locked(conn, st):
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        seqs = sorted({int(x) for x in (seqs or [])})
        if len(seqs) < 2:
            return {'ok': False, 'error': '合併至少要兩道'}
        # ★與既有群重疊 → 先移除舊群（同 header 路 save_ie_process_group 的作法）
        for g in model_ie_groups(conn, model_id, st, segment, zone, eolr=int(eolr)):      # ★per EOLR:只清掉【這一版】重疊的舊群,另一版的群不動
            if set(g['seqs']) & set(seqs):
                _dissolve_group(conn, g['id'])
        conn.execute(
            'INSERT INTO model_ie_process_group '
            '(model_id, stage_id, segment, zone, seqs, note, created_by, eolr) '
            'VALUES (?,?,?,?,?,?,?,?)',
            (model_id, st, segment, zone, _json.dumps(seqs), note, user or '', int(eolr)))
        gid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        # ★人數與群在同一個交易寫入（14-3）：分開寫會出現「群建了、人數沒寫」的半套,
        #   而畫面上看起來完全正常（規格 8-2 的紅向⑤就是釘這件事）。
        conn.execute(
            'INSERT INTO model_ie_group_headcount '
            '(group_id, eolr, headcount, updated_by, updated_at) VALUES (?,?,?,?,?) '
            'ON CONFLICT(group_id, eolr) DO UPDATE SET headcount=excluded.headcount, '
            'updated_by=excluded.updated_by, updated_at=excluded.updated_at',
            (gid, int(eolr), headcount, user or '', now_iso()))
        conn.commit()
        return {'ok': True, 'group_id': gid, 'seqs': seqs}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def model_update_ie_group(model_id, group_id, eolr, headcount, user=''):
    """改某一版的合計人數。★群內各道的 `actual_operators` 一字不動（規格 8-5）。"""
    _hp = _headcount_problem(headcount)
    if _hp:
        return {'ok': False, 'error': _hp, 'code': 'HEADCOUNT_INVALID'}
    conn = get_conn()
    try:
        # ★★C-323（2026-08-18，S9-2 8-8 真畫面實得）：★這裡原本擋不到【畫面按下去的那個鎖】。
        #   ★★兩份「鎖定」,★不是同一張表:
        #     ① ★畫面那顆「設為鎖定版」→ `lock_model()` → `set_stage_approved()`
        #        → 寫的是 ★**header 路的 `ie_stage.is_approved`**
        #     ② ★本函式原本只呼叫 `_model_stage_locked(conn, st)`
        #        → 查的是 ★**model 路的 `model_ie_stage.is_approved`**
        #   ⇒ ★★兩張不同的表 ⇒ ★①鎖了、②查不到 ⇒ ★這道閘★從來沒有生效過。
        #   ★★S9-2 8-8 真畫面實得(★三層驗,逐層都紅):
        #     畫面層 lockbar=True、★合併鈕與解除鈕★仍然可見
        #     API 層 直打 PATCH → ★**200**(期望 409)
        #     ★資料層 ★回頭查 DB:headcount ★9.0 → **77.0** ⇒ ★★值真的被改了
        #   ★★為什麼嚴重:★鎖定版 = 下游【編制表】的取數來源(F-062)——
        #     ★改得動它 = ★整廠 MP 的來源可以被靜默改掉,★而畫面顯示它是鎖定版。
        #   ★修法:★改用 `_model_frozen_error(model_id, conn)` —— ★與【改一格／整批存／
        #     刪道／插道】四條寫入路★走同一道閘。該函式自己的註解逐字寫著:
        #     「同一條規則有四份表述,★而漏掉一條是**安靜的**」——
        #     ★★合併這三支就是★第五、六、七條路,★當時沒有一起折進來。
        #   ★它同時擋【鎖定】與【待審中】(05 部 #13:四角色皆不可改),★兩種凍結一個入口。
        _fz = _model_frozen_error(model_id, conn)
        if _fz:
            return _fz

        row = conn.execute(
            'SELECT stage_id, eolr FROM model_ie_process_group WHERE id=? AND model_id=?',
            (group_id, model_id)).fetchone()
        if row is None:
            return {'ok': False, 'error': '群組不存在'}
        if int(eolr) != int(row['eolr']):            # ★群組是 per EOLR:這個群屬於另一版,不能用這一版的號碼去改它(靜默寫錯版比擋掉更糟)
            return {'ok': False, 'error': '這個合併群屬於 EOLR %s,不是 EOLR %s;請切到那一版再改合計人數' % (row['eolr'], eolr)}
        st, serr = _model_stage_or_error(conn, model_id, row['stage_id'], user)
        if serr:
            return serr
        # ★★規格 8-8:鎖定版一律擋在**後端**(15-6:不是靠前端灰底)。
        #   `_model_stage_or_error()` 只解析版本,★不驗鎖定 —— 少了這一段,
        #   「鎖定後直打 API 還是改得進去」,而那正是 8-8 紅向要抓的形狀。
        if _model_stage_locked(conn, st):
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        conn.execute(
            'INSERT INTO model_ie_group_headcount '
            '(group_id, eolr, headcount, updated_by, updated_at) VALUES (?,?,?,?,?) '
            'ON CONFLICT(group_id, eolr) DO UPDATE SET headcount=excluded.headcount, '
            'updated_by=excluded.updated_by, updated_at=excluded.updated_at',
            (group_id, int(eolr), headcount, user or '', now_iso()))
        conn.commit()
        return {'ok': True, 'group_id': group_id, 'eolr': int(eolr),
                'headcount': headcount}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def model_delete_ie_group(model_id, group_id, user=''):
    """解除合併:兩張表都刪。★各道原 `actual_operators` 一字不動（規格 8-9）。"""
    conn = get_conn()
    try:
        # ★★C-323（2026-08-18，S9-2 8-8 真畫面實得）：★這裡原本擋不到【畫面按下去的那個鎖】。
        #   ★★兩份「鎖定」,★不是同一張表:
        #     ① ★畫面那顆「設為鎖定版」→ `lock_model()` → `set_stage_approved()`
        #        → 寫的是 ★**header 路的 `ie_stage.is_approved`**
        #     ② ★本函式原本只呼叫 `_model_stage_locked(conn, st)`
        #        → 查的是 ★**model 路的 `model_ie_stage.is_approved`**
        #   ⇒ ★★兩張不同的表 ⇒ ★①鎖了、②查不到 ⇒ ★這道閘★從來沒有生效過。
        #   ★★S9-2 8-8 真畫面實得(★三層驗,逐層都紅):
        #     畫面層 lockbar=True、★合併鈕與解除鈕★仍然可見
        #     API 層 直打 PATCH → ★**200**(期望 409)
        #     ★資料層 ★回頭查 DB:headcount ★9.0 → **77.0** ⇒ ★★值真的被改了
        #   ★★為什麼嚴重:★鎖定版 = 下游【編制表】的取數來源(F-062)——
        #     ★改得動它 = ★整廠 MP 的來源可以被靜默改掉,★而畫面顯示它是鎖定版。
        #   ★修法:★改用 `_model_frozen_error(model_id, conn)` —— ★與【改一格／整批存／
        #     刪道／插道】四條寫入路★走同一道閘。該函式自己的註解逐字寫著:
        #     「同一條規則有四份表述,★而漏掉一條是**安靜的**」——
        #     ★★合併這三支就是★第五、六、七條路,★當時沒有一起折進來。
        #   ★它同時擋【鎖定】與【待審中】(05 部 #13:四角色皆不可改),★兩種凍結一個入口。
        _fz = _model_frozen_error(model_id, conn)
        if _fz:
            return _fz

        row = conn.execute(
            'SELECT stage_id FROM model_ie_process_group WHERE id=? AND model_id=?',
            (group_id, model_id)).fetchone()
        if row is None:
            return {'ok': False, 'error': '群組不存在'}
        st, serr = _model_stage_or_error(conn, model_id, row['stage_id'], user)
        if serr:
            return serr
        if _model_stage_locked(conn, st):
            return {'ok': False, 'error': LOCKED_MSG, 'locked': True}
        n_hc = _dissolve_group(conn, group_id)      # 與「刪合併群內的道」共用同一條路
        conn.commit()
        return {'ok': True, 'group_id': group_id, 'deleted_headcount_rows': n_hc}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def create_model_ie_stage(model_id, stage_name, source_stage_id=None, user=''):
    """★G2-2：Model 路的「另存新檔」＝ 建新版 ＋ 複製來源版的**整組**資料。

    回 `{ok, stage_id, stage_name, copied_rows, copied_post_values, source_stage_id}`。

    ★★為什麼這裡複製**兩張**表，而 header 路的 `create_ie_stage()` 只複製兩張裡的另外兩張：
      兩條路的「整組」組成**本來就不一樣**，逐表比對過（2026-08-13，工單明令）：

          header 路           model 路              複製？
          ie_process       →  model_ie_process      ✅ 兩邊都複製
          ie_process_group →  （model 路沒有這張表） —— 見下
          ie_group_headcount → （同上）              ——
          （header 路沒有）  →  model_ie_post_value  ✅ **本函式複製，舊路沒有這一張**

      ∴ 「照舊路做」在這裡是**做不到也不該做**的：照抄會漏掉 `model_ie_post_value`，
      而那張表是 model 路 post 工序的全部數值。

    ★`model_ie_post_value.row_id` 指向 `model_ie_process(id)`。複製後的新列拿到**新 id**，
      ∴ 必須用 `id_map` 逐列重對應 —— 不重對應的話，新版的 post 值全部指向**舊版的列**，
      畫面看起來有值（讀得到舊列），但改新版的 post 值會**改到舊版**。
      這正是 header 路 `create_ie_stage()` 在 `ie_group_headcount` 上犯的同一個錯
      （它複製了 group、卻沒把 headcount 依新 group_id 搬過去 → 另存後合併人數整組遺失，
        已記入 `_ASK.md` A-07，另案修，本函式不夾帶）。

    ★命名：**editor 自己命名**（C-021），不是系統流水號。空白與重名的防呆照 header 路的作法
      （後端強制，前端擋只是輔助 —— 直接打 API 一樣要防）。
    """
    conn = get_conn()
    try:
        src_stage = _model_active_stage(conn, model_id, source_stage_id)

        name = (stage_name or '').strip()
        if not name:
            from datetime import datetime as _dt
            name = '新版本 ' + _dt.now().strftime('%m/%d')
        existing = {r[0] for r in conn.execute(
            'SELECT stage_name FROM model_ie_stage WHERE model_id=?', (model_id,))}
        if name in existing:
            n = 2
            while f'{name} ({n})' in existing:
                n += 1
            name = f'{name} ({n})'

        conn.execute(
            'INSERT INTO model_ie_stage (model_id, stage_name, is_approved, created_by) '
            'VALUES (?,?,0,?)', (model_id, name, user or ''))
        new_stage = conn.execute('SELECT last_insert_rowid()').fetchone()[0]

        copied_rows = 0
        copied_pv = 0
        id_map = {}
        if src_stage:
            # ── ① model_ie_process：動態取欄，除 id 外全複製，stage_id 換新版 ──
            #    ★動態取欄（不寫死欄名）：這張表有 64 欄且還會再長
            #    （M037 才剛加 26 格 post 欄）。寫死的欄名清單會在下一支遷移之後
            #    **安靜地少複製幾欄** —— 新版看起來建好了，某些數值卻是空的。
            cols = [r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)')]
            copy_cols = [c for c in cols if c != 'id']
            sel = ', '.join('"%s"' % c for c in copy_cols)
            ph = ', '.join('?' * len(copy_cols))
            stage_idx = copy_cols.index('stage_id')
            for r in conn.execute(
                    f'SELECT id, {sel} FROM model_ie_process '
                    'WHERE model_id=? AND stage_id=?', (model_id, src_stage)):
                vals = [r[c] for c in copy_cols]
                vals[stage_idx] = new_stage
                conn.execute(
                    f'INSERT INTO model_ie_process ({sel}) VALUES ({ph})', vals)
                id_map[r['id']] = conn.execute(
                    'SELECT last_insert_rowid()').fetchone()[0]
                copied_rows += 1

            # ── ①之二 ★★C-511:★每版實際人數兩張表也要跟著複製 ──────────────
            #   ★不複製的後果:另存出來的新版★實際人數整片空白,
            #   ★而源頭欄看起來都在 ⇒ ★「另存」看起來成功了,人數卻不見了。
            if id_map:
                for _old, _new in id_map.items():
                    conn.execute(
                        'INSERT OR IGNORE INTO model_ie_row_actual'
                        '(row_id,eolr,actual_operators,updated_by,updated_at)'
                        ' SELECT ?, eolr, actual_operators, updated_by, updated_at'
                        ' FROM model_ie_row_actual WHERE row_id=?', (_new, _old))
                    conn.execute(
                        'INSERT OR IGNORE INTO model_ie_post_actual'
                        '(row_id,post_op_id,legacy_key,eolr,act,updated_by,updated_at)'
                        ' SELECT ?, post_op_id, legacy_key, eolr, act, updated_by, updated_at'
                        ' FROM model_ie_post_actual WHERE row_id=?', (_new, _old))

            # ── ② model_ie_post_value：row_id 依 id_map 重對應 ──────────────
            if id_map:
                pcols = [r[1] for r in
                         conn.execute('PRAGMA table_info(model_ie_post_value)')]
                pcopy = [c for c in pcols if c != 'id']
                psel = ', '.join('"%s"' % c for c in pcopy)
                pph = ', '.join('?' * len(pcopy))
                row_idx = pcopy.index('row_id')
                qmarks = ','.join('?' * len(id_map))
                for r in conn.execute(
                        f'SELECT {psel} FROM model_ie_post_value '
                        f'WHERE row_id IN ({qmarks})', tuple(id_map)):
                    pvals = [r[c] for c in pcopy]
                    pvals[row_idx] = id_map[r['row_id']]
                    conn.execute(
                        f'INSERT INTO model_ie_post_value ({psel}) VALUES ({pph})',
                        pvals)
                    copied_pv += 1

        # ── ③ model_ie_process_group + model_ie_group_headcount（C-103）─────
        #    ★★這是 header 路 `create_ie_stage()` 犯過的錯（本函式 docstring 已點名）:
        #      它複製了 group、卻沒把 headcount 依**新 group_id** 搬過去
        #      → 另存後合併人數整組遺失,而畫面上群組還在（規格 14-4 那個歷史錯誤）。
        #    ∴ 這裡用 `gid_map` 逐群重對應,與 `id_map` 同一個作法。
        #    ★群組存的是 `seqs` 不是 row_id ⇒ **不需要**依 id_map 改內容,直接複製即可。
        copied_groups = copied_hc = 0
        gid_map = {}
        if src_stage:
            for g in conn.execute(
                    'SELECT id, segment, zone, seqs, note, created_by, eolr '
                    'FROM model_ie_process_group WHERE model_id=? AND stage_id=?',
                    (model_id, src_stage)):
                conn.execute(
                    'INSERT INTO model_ie_process_group '
                    '(model_id, stage_id, segment, zone, seqs, note, created_by, eolr) '
                    'VALUES (?,?,?,?,?,?,?,?)',
                    (model_id, new_stage, g['segment'], g['zone'], g['seqs'],
                     g['note'], g['created_by'], g['eolr']))
                gid_map[g['id']] = conn.execute(
                    'SELECT last_insert_rowid()').fetchone()[0]
                copied_groups += 1
            if gid_map:
                qm = ','.join('?' * len(gid_map))
                for h in conn.execute(
                        'SELECT group_id, eolr, headcount, updated_by, updated_at '
                        'FROM model_ie_group_headcount WHERE group_id IN (%s)' % qm,
                        tuple(gid_map)):
                    conn.execute(
                        'INSERT INTO model_ie_group_headcount '
                        '(group_id, eolr, headcount, updated_by, updated_at) '
                        'VALUES (?,?,?,?,?)',
                        (gid_map[h['group_id']], h['eolr'], h['headcount'],
                         h['updated_by'], h['updated_at']))
                    copied_hc += 1

        conn.commit()
        return {'ok': True, 'stage_id': new_stage, 'stage_name': name,
                'copied_rows': copied_rows, 'copied_post_values': copied_pv,
                'copied_groups': copied_groups, 'copied_headcounts': copied_hc,
                'source_stage_id': src_stage}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_ie_header_meta(header_id):
    conn = get_conn()
    try:
        r = conn.execute(
            'SELECT id, model_name, eolr, season, material FROM ob_header WHERE id=?',
            (header_id,)
        ).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def search_ie_headers(q, exclude_header_id=None):
    """Search ob_header by model_name or ob_articles by art (LIKE %q%).
    Returns [{header_id, model_name, art}] deduplicated by header_id."""
    conn = get_conn()
    try:
        # 工單第十五項第 2 件:原 LIKE 對非 ASCII 字母分大小寫、全形對不上 → NFKC + 小寫後 instr 比對
        _reg_search_norm(conn)
        qn = _search_norm(q)
        rows = conn.execute('''
            SELECT DISTINCT h.id AS header_id, h.model_name,
                   (SELECT art FROM ob_articles WHERE header_id=h.id ORDER BY id LIMIT 1) AS art
            FROM ob_header h
            LEFT JOIN ob_articles a ON a.header_id = h.id
            WHERE (instr(nfkc_lower(h.model_name), ?) > 0 OR instr(nfkc_lower(a.art), ?) > 0)
              AND (? IS NULL OR h.id != ?)
            ORDER BY h.model_name
            LIMIT 50
        ''', (qn, qn, exclude_header_id, exclude_header_id)).fetchall()
        return [{'header_id': r['header_id'], 'model_name': r['model_name'] or '', 'art': r['art'] or ''} for r in rows]
    finally:
        conn.close()


def get_ie_import_zones(source_header_id, segment):
    """Return distinct non-deleted zones for a source header+segment."""
    conn = get_conn()
    try:
        rows = conn.execute('''
            SELECT DISTINCT zone FROM ie_process
            WHERE header_id=? AND segment=? AND (flag IS NULL OR flag != 'deleted')
            ORDER BY zone
        ''', (source_header_id, segment)).fetchall()
        _exclude = {'_summary', '待分區', '水蜘蛛'}
        return [r['zone'] for r in rows if r['zone'] and r['zone'] not in _exclude]
    finally:
        conn.close()


def import_ie_zone(target_header_id, source_header_id, segment, zone, overwrite=False):
    """Copy all non-deleted ie_process rows from source zone to target zone.
    If overwrite=False and target zone has existing rows, return need_confirm.
    If overwrite=True (or target is empty), soft-delete target zone rows then insert copies."""
    conn = get_conn()
    try:
        # Check target has existing non-deleted rows
        existing = conn.execute('''
            SELECT COUNT(*) FROM ie_process
            WHERE header_id=? AND segment=? AND zone=? AND (flag IS NULL OR flag != 'deleted')
        ''', (target_header_id, segment, zone)).fetchone()[0]

        if existing > 0 and not overwrite:
            return {'ok': False, 'need_confirm': True}

        # Fetch source rows ordered by seq
        src_rows = conn.execute('''
            SELECT seq, process_name, part_name, tct,
                   normal_time, allowance_pct, standard_time,
                   actual_operators, machine,
                   cut_per_hour, qty_per_pair, layers_per_cut, interlock_cut,
                   process_name_vi, process_name_zh, mat_cat,
                   equipment_type,
                   post_marking_std, post_marking_ops,
                   post_skiving_std, post_skiving_ops,
                   post_attach_std, post_attach_ops,
                   post_edge_std, post_edge_ops,
                   post_heat_std, post_heat_ops,
                   post_polish_std, post_polish_ops,
                   value_type, is_locked, source_sheet, formula, stage
            FROM ie_process
            WHERE header_id=? AND segment=? AND zone=? AND (flag IS NULL OR flag != 'deleted')
            ORDER BY seq ASC, id ASC
        ''', (source_header_id, segment, zone)).fetchall()

        if not src_rows:
            return {'ok': False, 'error': '來源區塊無工序資料'}

        # Get target art
        art_row = conn.execute(
            'SELECT art FROM ie_process WHERE header_id=? LIMIT 1', (target_header_id,)
        ).fetchone()
        if not art_row:
            art_row = conn.execute(
                'SELECT art FROM ob_articles WHERE header_id=? ORDER BY id LIMIT 1', (target_header_id,)
            ).fetchone()
        target_art = art_row['art'] if art_row else str(target_header_id)

        # Soft-delete existing target zone rows
        conn.execute('''
            UPDATE ie_process SET flag='deleted'
            WHERE header_id=? AND segment=? AND zone=? AND (flag IS NULL OR flag != 'deleted')
        ''', (target_header_id, segment, zone))

        # 裁斷機 zone in cutting segment: standard_time stored NULL (frontend computes live)
        is_cutting_machine = (segment == 'cutting' and zone == '裁斷機')

        count = 0
        for i, r in enumerate(src_rows):
            std = None if is_cutting_machine else r['standard_time']
            conn.execute('''
                INSERT INTO ie_process
                  (header_id, art, segment, zone, seq,
                   process_name, part_name, tct, standard_time, flag,
                   mat_cat, process_name_zh, process_name_vi, equipment_type,
                   cut_per_hour, qty_per_pair, layers_per_cut, interlock_cut,
                   actual_operators, normal_time, allowance_pct, machine,
                   post_marking_std, post_marking_ops,
                   post_skiving_std, post_skiving_ops,
                   post_attach_std, post_attach_ops,
                   post_edge_std, post_edge_ops,
                   post_heat_std, post_heat_ops,
                   post_polish_std, post_polish_ops,
                   value_type, is_locked, source_sheet, formula, stage)
                VALUES (?,?,?,?,?,?,?,?,?,NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ''', (
                target_header_id, target_art, segment, zone, i + 1,
                r['process_name'], r['part_name'], r['tct'], std,
                r['mat_cat'], r['process_name_zh'], r['process_name_vi'], r['equipment_type'],
                r['cut_per_hour'], r['qty_per_pair'], r['layers_per_cut'], (r['interlock_cut'] if r['interlock_cut'] else 1),
                r['actual_operators'], r['normal_time'], r['allowance_pct'], r['machine'],
                r['post_marking_std'], r['post_marking_ops'],
                r['post_skiving_std'], r['post_skiving_ops'],
                r['post_attach_std'], r['post_attach_ops'],
                r['post_edge_std'], r['post_edge_ops'],
                r['post_heat_std'], r['post_heat_ops'],
                r['post_polish_std'], r['post_polish_ops'],
                r['value_type'], r['is_locked'], r['source_sheet'], r['formula'], r['stage'],
            ))
            count += 1

        conn.commit()
        return {'ok': True, 'imported_count': count}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def _ie_num(v):
    """數值強健化：把可能是空字串/數字字串/None 的欄位安全轉成 float 或 None。
    ''（真形狀資料實有）與任何非數字 → None（＝視同缺值，與既有 NULL→不計入語意一致）；
    數字或數字字串 → float。**只防崩潰、不改變任何原本就是數字的值。**"""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        s = str(v).strip()
        return float(s) if s != '' else None
    except (ValueError, TypeError):
        return None


def get_ie_sum(header_id, eolr=120):
    """SUM C2B: aggregate actual_operators (fallback to theory) per segment.
    Offline zones: 電腦針車 (stitching), 水蜘蛛 + 成型UV (assembly).
    All water spiders are stored in assembly/水蜘蛛 and excluded from totals.
    """
    eolr = int(eolr)
    target_output = eolr * 8  # pairs / 8-hour shift

    meta = get_ie_header_meta(header_id)
    if not meta:
        return {'ok': False, 'error': f'header {header_id} not found'}

    SEGMENTS = ['cutting', 'stitching', 'assembly', 'stf']
    OFFLINE_ZONES = {
        'stitching': ['電腦針車', '折边'],
        'assembly':  ['水蜘蛛', '成型UV'],  # WS = overhead; 成型UV = UV machine op
    }
    # Segments with comprehensive actual_operators data: use strict actual (NULL=0)
    # cutting uses theory fallback because formula rows rarely have actual filled
    STRICT_ACTUAL_SEGS = {'assembly', 'stitching', 'stf'}

    result = {'ok': True, 'header_id': header_id, 'eolr': eolr,
               'target_output': target_output, 'meta': meta}
    total_ops = 0.0
    offline_list = []
    seg_results = {}

    for seg in SEGMENTS:
        cell = get_ie_cell_data(header_id, seg, eolr)
        ops_sum = 0.0
        tct_sum = 0.0
        offline_zones = OFFLINE_ZONES.get(seg, [])
        strict = seg in STRICT_ACTUAL_SEGS

        for zone_entry in cell.get('zones', []):
            zname = zone_entry['zone']
            if zname == '_summary':
                continue
            zone_ops = 0.0
            zone_tct = 0.0
            for row in zone_entry['rows']:
                # ★數值強健化（2026-07-27 修 500）：真形狀資料的 actual/theory/standard_time 可能是**空字串 `''`**
                #   （全庫實得 actual_operators 41 列＝''，非 NULL）→ 原碼 `t = actual`('') 後 `zone_ops += ''`
                #   會 TypeError 讓整個 /api/ie/<id>/sum 回 500（header 19 實測炸）。`_ie_num` 把 '' / 非數字
                #   視同缺值(None)，與既有「NULL→0 不計入」語意一致；數字字串則正確轉 float。**只修崩潰，不改任何原本算對的值。**
                actual = _ie_num(row.get('actual_operators'))
                theory = _ie_num(row.get('theory_operators'))
                if seg == 'cutting':
                    # cutting：theory 優先（公式基準），水蜘蛛(theory=None) fallback actual
                    t = theory if theory is not None else (actual or 0.0)
                elif actual is not None:
                    t = actual           # assembly/stitching/stf：有 actual 就用
                else:
                    t = 0.0              # 嚴格模式：actual=NULL/'' → 不計入
                zone_ops += t
                zone_tct += (_ie_num(row.get('standard_time')) or 0.0)

            if zname in offline_zones:
                # ★只列**真的有東西**的外移工序（人數或工時任一 > 0）。
                #   `get_ie_cell_data` 會把該段的標準 zone 都列出來（含 0 列的空殼），
                #   照抄會讓 Block③ 對一個根本沒有外移的鞋型也列出四行 0 —— 那不是「有外移 0 人」，
                #   是**根本沒有這道工序**，而兩者在畫面上長得一模一樣。（紅向實證逼出來的，2026-07-24）
                if not zone_ops and not zone_tct:
                    continue
                pph_z = round(target_output / zone_ops / 8, 3) if zone_ops else None
                offline_list.append({
                    'name': f'{seg}/{zname}', 'eolr': eolr,
                    'operators': round(zone_ops, 4),
                    'tct': round(zone_tct, 2),
                    'pph': pph_z,
                })
            else:
                ops_sum += zone_ops
                tct_sum += zone_tct

        pph = round(target_output / ops_sum / 8, 3) if ops_sum else None
        seg_results[seg] = {
            'operators': round(ops_sum, 4),
            'pph': pph,
            'tct_sum': round(tct_sum, 2),
            'target_output': target_output,   # Block2：每段 Target Output 同 ＝ eolr×8（照 Jim SUM.C2B）
        }
        total_ops += ops_sum

    # ★大底課（Stockfitting／STF）**先空白不動**（中樞裁定 2026-07-24 第 2 項；D-23 STF 凍結）：
    #   **不取數、不推算、不預設值** —— 把它當 0 也是一種預設值，而 0 會一路加進 CSA/C2B/總計，
    #   看起來完全正常。故此段一律回 None 並標 `frozen`，由前端留白。
    STF_NOTE = '大底課（Stockfitting）這一段先空白：不取數、不推算、不給預設值'
    seg_results['stf'] = {'operators': None, 'pph': None, 'tct_sum': None,
                          'target_output': target_output, 'frozen': True, 'note': STF_NOTE}

    result['cutting']   = seg_results['cutting']
    result['stitching'] = seg_results['stitching']
    result['assembly']  = seg_results['assembly']
    result['stf']       = seg_results['stf']

    # ── Block2 Total PPH：線平衡合成 ＝ 3600/Σ(3600/PPHᵢ)（照 Jim SUM.C2B N16），非 eolr/total_ops ──
    #   對帳：D16=6.316,G16=2.927,J16=2.353,M16=8 → 3600/Σ(3600/·)=0.952 ＝ 原始檔 N16。
    #   ★但 Total 依 Jim 原始檔**含大底課**，而大底課現在是空白（凍結）→ **Total 一律待定義**，
    #     不用「少算一段」的數字頂替（少一段的合成 PPH 會偏高，而且看起來完全正常）。
    result['total'] = {
        'operators': None, 'pph': None, 'tct_sum': None,
        'pending': True,
        'note': '總計含大底課，而大底課先空白不動 → 總計待定義（不以少算一段的值頂替）',
    }

    # ── Block4 群組 MP/PPH（照 Jim SUM.C2B R25–R29；去外移＝用各段已排除 offline 的 ops）──
    #   E-PPH/Diff/Eff 待定義（去理論後理論MP移除、目標效率0.8來源未定）→ 後端不供假值，前端顯「待定義」。
    def _grp(mp):
        mp = round(mp, 4)
        pph = round((target_output / 8.0) / mp, 3) if mp else None   # ＝eolr/MP（Jim L=120/K）
        return {'mp': mp, 'pph': pph}
    _ops = lambda s: seg_results[s]['operators']
    cut, sti, asm = _ops('cutting'), _ops('stitching'), _ops('assembly')
    _pending = {'mp': None, 'pph': None, 'pending': True, 'note': STF_NOTE}
    result['groups'] = {
        'cut_stitch':   _grp(cut + sti),
        'assembly':     _grp(asm),
        'stockfitting': dict(_pending),                       # 空白不動
        'csa':          _grp(cut + sti + asm),                # ★CSA 不含大底課 → 算得出來
        'c2b':          dict(_pending, note='C2B ＝ CSA + 大底課；大底課空白 → C2B 待定義'),
    }

    # ── Block1 表頭資訊（Jim SUM.C2B 列 1–9；三語）：有就給，沒有的**明講待定義**，不猜 ──
    #   ★`color`／`medium_size`／`outsole_code` 目前資料模型沒有對應欄位 → 一律 None（前端顯「待定義」）
    #     並列進 `pending_fields` 交中樞彙整（中樞裁定 2026-07-24 第 4 項）。
    #   ★ART 與 category 不在 meta 裡 → 直接查（ob_articles／ob_header），查不到就是 None，不掰。
    _c = get_conn()
    try:
        _arts = [r['art'] for r in _c.execute(
            'SELECT art FROM ob_articles WHERE header_id=? ORDER BY art', (header_id,))]
        _cat = (_c.execute('SELECT category FROM ob_header WHERE id=?',
                           (header_id,)).fetchone() or {'category': None})['category']
    finally:
        _c.close()
    result['block1'] = {
        'model_name':   (meta or {}).get('model_name'),
        'article':      ', '.join(_arts) if _arts else None,
        'material':     (meta or {}).get('material'),
        'season':       (meta or {}).get('season'),
        'category':     _cat or None,
        'color':        None,
        'medium_size':  None,
        'outsole_code': None,
    }

    # ── Block3 Offline Labor（Jim SUM.C2B 列 18–22）──────────────────────────
    #   ★這是**獨立的一個區塊**，不是把外移摻回 Block2／Block4：段小計與群組**仍然排除** offline
    #     （中樞前令「去外移」是對彙總說的）。Jim 的原始檔本來就有這一區，六區塊全做即包含它。
    result['block3_offline'] = offline_list

    # ── 待定義清單（單一清單交中樞；不在畫面上顯示假數字）──────────────────
    pending = []
    for k, label in (('color', '顏色 Color'), ('medium_size', '平均尺寸 Medium Size'),
                     ('outsole_code', '大底碼 Outsole Code')):
        if result['block1'].get(k) is None:
            pending.append('Block1 ' + label + '：資料模型無此欄位（來源未定）')
    pending.append('Block2 大底課三欄（標準產量／貼底人員／生產效率）：' + STF_NOTE)
    pending.append('Block2 總計（Total PPH／TCT）：含大底課 → 待定義')
    pending.append('Block4 Stockfitting／C2B 列：同上（含大底課）')
    pending.append('Block4 E-PPH／Diff／Eff：目標效率 0.8 的來源未定')
    result['pending_fields'] = pending
    return result


def list_equipment_types(include_inactive=False):
    """設備種類選項清單（依 sort_order）。預設只回 active=1。"""
    conn = get_conn()
    try:
        q = 'SELECT id, name, sort_order, active FROM equipment_types'
        if not include_inactive:
            q += ' WHERE active=1'
        q += ' ORDER BY sort_order ASC, id ASC'
        return {'ok': True, 'options': [dict(r) for r in conn.execute(q).fetchall()]}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'options': []}
    finally:
        conn.close()


# ★★Q5（Jim 2026-08-10）：IE 段（小寫）↔ `machine_type.segment` 的**對照層**。
#
#   兩邊的字面**本來就對不上**，而且不是大小寫的問題：
#     IE 段：cutting / stitching / assembly / stf
#     機種段：Stitching / Assembly / Stockfitting
#   `stf` ↔ `Stockfitting` 靠 `.title()` 之類的字串把戲**永遠推不出來**。
#   先前沒有這一層，前端只能自己猜或整份 63 列全給 —— 全給等於「成型段能選針車的機器」，
#   而那在畫面上看起來完全正常。
#
#   ★`cutting` 對到 `None` 是**刻意的**，不是漏填：機種字典裡根本沒有裁斷段。
#     ∴ 它要走的是「空清單 ＋ 尚未建機種提示」，**不是**「對照不到 → 報錯 → 擋住輸入」。
#     Jim 定死：**不擋輸入**。裁斷段的人照樣要能把這一格填完送審。
IE_SEGMENT_TO_MACHINE_SEGMENT = {
    'cutting': None,            # ★機種字典無此段 → 空清單＋提示，不擋輸入
    'stitching': 'Stitching',
    'assembly': 'Assembly',
    'stf': 'Stockfitting',
}

# 機種字典裡沒有這一段時，畫面要顯示的話。放這裡而不是前端寫死：
# 前端寫死＝第二份表述，語言表換了它不會跟（D-42）。
MACHINE_TYPE_EMPTY_HINT_KEY = 'hint.no_machine_type'


def machine_label(name_vi, name_zh):
    """★機器在畫面上顯示的那個字 = ★**越文 + 中文**(Jim 2026-08-18)。

    ★★出處(★不是我編的格式):Jim 上傳的《Những_công_cụ_sử_dụng_所用工具.xlsx》
      ★每一格逐字就是「越文 中文」連在一起,例:
        `Máy 1 kim 高单机` / `Máy vi tính trung 中型电脑针车` / `Máy chiếu xạ UV UV照射机`
    ★★`vi == zh` 時★只顯示一次 —— ★逐格實得:`Stockfitting #2` 的
      `name_vi` 與 `name_zh` ★都是 `Auto Buffing`,★而 Jim 的檔★只寫一次。
      ★不收這一條的話,★那一列會顯示成 `Auto Buffing Auto Buffing`
      ⇒ ★★與 Jim 的檔對不上(★本輪逐列比對就是這樣抓到的,★63 列中唯一的一列)。
    ★★這一支是【唯一表述】:★產品碼與比對腳本★吃同一支 —— ★兩邊各寫一份必有一份先腐爛(D-42)。
    """
    vi = (name_vi or '').strip()
    zh = (name_zh or '').strip()
    if not vi:
        return zh
    if not zh or vi == zh:
        return vi
    return '%s %s' % (vi, zh)


# ══════════════════════════════════════════════════════════════════════
# ★★2026-10-07 規格書修正單_20261007_機器名稱:機器名稱維護(管 machine_type 表)
#   規則(第三節):已引用 ⇒ 不准改名、不准刪;停用不受限、可復原;不做合併;排序隨時可改;每次操作記一筆。
MACHINE_SEGMENTS = ('Stitching', 'Assembly', 'Stockfitting')


def _machine_ref_count(conn, name_zh, segment=None):
    """這個機器名稱(存值 = name_zh)被幾道工序引用(所有版本、所有 Model,含草稿與鎖定版)。"""
    if not name_zh:
        return 0
    n = 0
    try:
        _q = 'SELECT COUNT(*) FROM model_ie_process WHERE machine_type=?'
        _a = [name_zh]
        if segment:
            # 同名跨段不合併:只算【屬於這一段】的工序。
            #   新資料記了 machine_segment(第一層選的段)⇒ 以它為準;
            #   舊資料沒有 ⇒ 依本頁那一段(段 → IE 段 靠既有的對照表反查,不另造一份)。
            _ie = [k for k, v in IE_SEGMENT_TO_MACHINE_SEGMENT.items() if v == segment]
            _in = ('segment IN (%s)' % ','.join('?' * len(_ie))) if _ie else '0'
            _q += (" AND (machine_segment=? OR (COALESCE(machine_segment,'')='' AND %s))" % _in)
            _a += [segment] + _ie
        n += conn.execute(_q, _a).fetchone()[0]
    except Exception:
        pass
    return n


def _machine_log(conn, user, action, mid, before, after):
    import json as _j
    conn.execute('INSERT INTO machine_type_log (by_user, action, machine_id, before_json, after_json)'
                 ' VALUES (?,?,?,?,?)',
                 (user or '', action, mid,
                  _j.dumps(before, ensure_ascii=False) if before is not None else None,
                  _j.dumps(after, ensure_ascii=False) if after is not None else None))


def _machine_row(conn, mid):
    r = conn.execute('SELECT id, segment, seq, name_zh, name_vi, COALESCE(active,1) AS active '
                     'FROM machine_type WHERE id=?', (mid,)).fetchone()
    return dict(r) if r else None


def machine_types_admin_list():
    conn = get_conn()
    try:
        rows = conn.execute('SELECT id, segment, seq, name_zh, name_vi, COALESCE(active,1) AS active '
                            'FROM machine_type ORDER BY segment, seq, id').fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d['ref_count'] = _machine_ref_count(conn, d['name_zh'], d['segment'])
            out.append(d)
        return {'ok': True, 'options': out, 'segments': list(MACHINE_SEGMENTS)}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def add_machine_type(segment, seq, name_zh, name_vi, user=''):
    segment = (segment or '').strip()
    name_zh = (name_zh or '').strip()
    name_vi = (name_vi or '').strip()
    if segment not in MACHINE_SEGMENTS:
        return {'ok': False, 'error': '段必填,且只能是 Stitching / Assembly / Stockfitting'}
    if not name_zh:
        return {'ok': False, 'error': '中文名必填'}
    conn = get_conn()
    try:
        if conn.execute('SELECT 1 FROM machine_type WHERE segment=? AND name_zh=? AND name_vi=?',
                        (segment, name_zh, name_vi)).fetchone():
            return {'ok': False, 'error': '這個段底下已有相同的中文名與越南文名'}
        try:
            seq = int(seq)
        except (TypeError, ValueError):
            seq = (conn.execute('SELECT COALESCE(MAX(seq),0) FROM machine_type WHERE segment=?',
                                (segment,)).fetchone()[0]) + 1
        cur = conn.execute('INSERT INTO machine_type (segment, seq, name_zh, name_vi, active) VALUES (?,?,?,?,1)',
                           (segment, seq, name_zh, name_vi))
        mid = cur.lastrowid
        _machine_log(conn, user, 'add', mid, None, _machine_row(conn, mid))
        conn.commit()
        return {'ok': True, 'id': mid}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def update_machine_type(mid, user='', segment=None, seq=None, name_zh=None, name_vi=None, active=None):
    conn = get_conn()
    try:
        cur = _machine_row(conn, mid)
        if not cur:
            return {'ok': False, 'error': '機器不存在'}
        new = dict(cur)
        if segment is not None: new['segment'] = str(segment).strip()
        if name_zh is not None: new['name_zh'] = str(name_zh).strip()
        if name_vi is not None: new['name_vi'] = str(name_vi).strip()
        renamed = any(new[k] != cur[k] for k in ('segment', 'name_zh', 'name_vi'))
        if renamed:
            ref = _machine_ref_count(conn, cur['name_zh'], cur['segment'])
            if ref > 0:
                return {'ok': False, 'referenced': True, 'ref_count': ref,
                        'error': '名稱已被引用,不可修改'}
            if new['segment'] not in MACHINE_SEGMENTS:
                return {'ok': False, 'error': '段必填,且只能是 Stitching / Assembly / Stockfitting'}
            if not new['name_zh']:
                return {'ok': False, 'error': '中文名必填'}
            if conn.execute('SELECT 1 FROM machine_type WHERE segment=? AND name_zh=? AND name_vi=? AND id<>?',
                            (new['segment'], new['name_zh'], new['name_vi'], mid)).fetchone():
                return {'ok': False, 'error': '這個段底下已有相同的中文名與越南文名'}
            conn.execute('UPDATE machine_type SET segment=?, name_zh=?, name_vi=? WHERE id=?',
                         (new['segment'], new['name_zh'], new['name_vi'], mid))
            _machine_log(conn, user, 'rename', mid, cur, _machine_row(conn, mid))
            cur = _machine_row(conn, mid)
        if seq is not None:
            try:
                sq = int(seq)
            except (TypeError, ValueError):
                return {'ok': False, 'error': '順序要是整數'}
            if sq != cur['seq']:
                conn.execute('UPDATE machine_type SET seq=? WHERE id=?', (sq, mid))
                _machine_log(conn, user, 'reorder', mid, cur, _machine_row(conn, mid))
                cur = _machine_row(conn, mid)
        if active is not None:
            a = 1 if int(active) else 0
            if a != int(cur['active']):
                conn.execute('UPDATE machine_type SET active=? WHERE id=?', (a, mid))
                _machine_log(conn, user, 'enable' if a else 'disable', mid, cur, _machine_row(conn, mid))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def delete_machine_type(mid, user=''):
    conn = get_conn()
    try:
        cur = _machine_row(conn, mid)
        if not cur:
            return {'ok': False, 'error': '機器不存在'}
        ref = _machine_ref_count(conn, cur['name_zh'], cur['segment'])
        if ref > 0:
            return {'ok': False, 'referenced': True, 'ref_count': ref,
                    'error': '已被引用,請改用停用'}
        conn.execute('DELETE FROM machine_type WHERE id=?', (mid,))
        _machine_log(conn, user, 'delete', mid, cur, None)
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def log_system(level, source, message):
    """通用系統記錄(規格書修正單_20261007_129取包 條 7)。寫不進去也不得拖垮呼叫端。"""
    try:
        conn = get_conn()
        try:
            conn.execute('INSERT INTO system_log (level, source, message) VALUES (?,?,?)',
                         (level or 'info', source or '', str(message)[:500]))
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass


def system_log_list(limit=200):
    conn = get_conn()
    try:
        rows = conn.execute('SELECT id, at, level, source, message FROM system_log '
                            'ORDER BY id DESC LIMIT ?', (int(limit),)).fetchall()
        return {'ok': True, 'log': [dict(r) for r in rows]}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def machine_type_log_list(limit=200):
    conn = get_conn()
    try:
        rows = conn.execute('SELECT id, at, by_user, action, machine_id, before_json, after_json '
                            'FROM machine_type_log ORDER BY id DESC LIMIT ?', (int(limit),)).fetchall()
        return {'ok': True, 'log': [dict(r) for r in rows]}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def machine_types_grouped():
    """★兩個下拉用:三段的機器一次給齊(啟用的 / 已停用的分開),每段數量現撈、不寫死。"""
    all_ = list_machine_types()
    by, inact = {}, {}
    for o in all_.get('options', []):
        by.setdefault(o.get('segment'), []).append(
            dict(o, label=machine_label(o.get('name_vi'), o.get('name_zh'))))
    try:
        _c = get_conn()
        try:
            for r in _c.execute('SELECT id, segment, seq, name_zh, name_vi FROM machine_type '
                                'WHERE COALESCE(active,1)=0 ORDER BY segment, seq').fetchall():
                inact.setdefault(r['segment'], []).append(
                    dict(dict(r), label=machine_label(r['name_vi'], r['name_zh'])))
        finally:
            _c.close()
    except Exception:
        pass
    return {'ok': True, 'segments': list(MACHINE_SEGMENTS), 'by_segment': by, 'inactive_by_segment': inact,
            'degraded': bool(all_.get('degraded'))}


def machine_types_for_ie_segment(ie_segment):
    """某個 IE 段可選的機種清單（Q5 第一階已由段決定，前端只出第二階）。

    回 `{ok, options, ie_segment, machine_segment, empty, hint_key, degraded?}`。

    ★`options` 的每一筆都帶 **`id`** —— 那是**唯一鍵**（Q5 明令）。
      不可以用 `(segment, name_zh)`：`('Assembly','打磨机')` 在真庫裡**有兩列**
      （越文 `Máy mài thô` 與 `Máy mài thô (mài keo mũi)` ＝ 兩台不同的機器）。
      拿中文名當鍵 → 兩台機器變成一台，選了哪一台**存進去也分不出來**，
      而畫面上看起來就是一個正常的選項。這是紅向①要守的東西。

    ★段對不上（cutting）→ `ok:True` ＋ `options:[]` ＋ `empty:True`，**不是** `ok:False`。
      回 `ok:False` 會讓呼叫端把它當錯誤處理 → 很容易就變成「擋住輸入」，
      而那是紅向②要守的東西。
    """
    seg = (ie_segment or '').strip().lower()
    ms = IE_SEGMENT_TO_MACHINE_SEGMENT.get(seg, None)
    base = {'ok': True, 'ie_segment': seg, 'machine_segment': ms,
            'hint_key': MACHINE_TYPE_EMPTY_HINT_KEY}
    if ms is None:
        # 這一段本來就沒有機種資料（cutting），或是沒見過的段名。
        return dict(base, options=[], empty=True)
    all_ = list_machine_types()
    opts = [dict(o, label=machine_label(o.get('name_vi'), o.get('name_zh')))
            for o in all_.get('options', []) if o.get('segment') == ms]
    out = dict(base, options=opts, empty=not opts)
    # ★修正單 5:停用的機器【新資料選不到】(不在 options),但已引用的舊資料照常顯示 ⇒ 另外回一份給畫面認名字
    try:
        _c = get_conn()
        try:
            out['inactive_options'] = [
                dict(dict(r), label=machine_label(r['name_vi'], r['name_zh']))
                for r in _c.execute('SELECT id, segment, seq, name_zh, name_vi FROM machine_type '
                                    'WHERE segment=? AND COALESCE(active,1)=0 ORDER BY seq', (ms,)).fetchall()]
        finally:
            _c.close()
    except Exception:
        out['inactive_options'] = []
    if all_.get('degraded'):
        # 降級來源沒有真的 id（canonical 常數不是資料列）→ 據實標記，不假造 id。
        out['degraded'] = True
        out['reason'] = all_.get('reason')
    return out


def list_machine_types():
    """機種二階字典（machine_type，M020）：回全部 63 列，依 segment→seq 排序。

    兩階機種下拉的資料來源（源頭參考表，見 FIELD_LINEAGE §4）：
    第一階＝segment(Stitching/Assembly/Stockfitting)、第二階＝機器(name_zh+name_vi)。
    前端依 segment 自行分組並依該列製程段自動過濾第一階(防呆)。

    ★永不空單降級（下拉全空熱修，2026-07-20）：machine_type 是 D-25 源頭參考表，
    63 列為 canonical 常數(migrate.MACHINE_TYPE_SEED)。表缺失(舊庫未升級 no such table)
    或空(seed 失敗/被清空 0 列)時，**絕不回空清單**——空清單會讓前端兩階下拉靜默退化成
    自由輸入、現場一個機種選項都看不到；而「ok:True + 空」與合法空更是無法區分(handoff.py
    D-42 同一教訓：空被讀成『沒有』)。改為回退 canonical 常數(永遠非空)並標記
    degraded=True + reason，讓底層缺陷被看見而非被藏住。
    只有這條表(源頭參考表、全值域已知)適用此策略——空恆為缺陷，故回退恆正確。
    """
    conn = get_conn()
    err = None
    try:
        # ★★Q5：`id` 一定要撈出來 —— 它是**唯一鍵**（Jim 明令）。
        #   先前這裡沒有 id，前端只拿得到 (segment, seq, name_zh, name_vi)，
        #   於是「唯一鍵」只能自己拼；拼成 (segment, name_zh) 就會把
        #   Assembly/打磨机 那兩台不同的機器併成一台（紅向①）。
        try:
            rows = conn.execute(
                'SELECT id, segment, seq, name_zh, name_vi FROM machine_type '
                'WHERE COALESCE(active,1)=1 ORDER BY segment ASC, seq ASC'
            ).fetchall()
        except Exception:          # 舊庫還沒有 active 欄(M050 之前)
            rows = conn.execute(
                'SELECT id, segment, seq, name_zh, name_vi FROM machine_type '
                'ORDER BY segment ASC, seq ASC'
            ).fetchall()
        opts = [dict(r) for r in rows]
        if not opts:
            # 全部都被停用 ≠ 表壞掉:有資料列就照實回空,不要退回 canonical 常數把停用的又變回來
            if conn.execute('SELECT COUNT(*) FROM machine_type').fetchone()[0] > 0:
                return {'ok': True, 'options': [], 'source': 'db', 'count': 0}
    except Exception as e:
        opts, err = [], str(e)      # 舊庫未跑 M020 → no such table 等
    finally:
        conn.close()
    if opts:
        return {'ok': True, 'options': opts, 'source': 'db', 'count': len(opts)}
    # ── 全空 → canonical 回退（永不空單降級）─────────────────────────────────────
    import migrate  # 延遲載入(與 init_db 一致)；migrate 不 import database，無循環
    # ★降級回退**不假造 id**：canonical 常數不是資料列，沒有真的主鍵。
    #   給 `id: None` ＋ `degraded: True`，讓呼叫端知道「這批沒有唯一鍵可用」，
    #   而不是給一個看起來像 id 的序號讓它拿去存檔（存進去就再也分不出真假）。
    #   此時可用的次佳鍵是 `(segment, seq)` —— 實查 63 列全域唯一。
    seed = [{'id': None, 'segment': s, 'seq': q, 'name_zh': zh, 'name_vi': vi}
            for (s, q, zh, vi) in migrate.MACHINE_TYPE_SEED]
    reason = err or 'machine_type table empty (0 rows)'
    try:  # ASCII-only：129 繁中 cp950 stderr 安全（不用中文避免 UnicodeEncodeError 吞輸出）
        sys.stderr.write(
            '[machine_types] WARN dropdown source empty (%s) -> fallback canonical %d rows\n'
            % (reason, len(seed)))
        sys.stderr.flush()
    except Exception:
        pass
    return {'ok': True, 'options': seed, 'source': 'builtin_fallback',
            'degraded': True, 'reason': reason, 'count': len(seed)}


# ── Task K：設備種類管理（manager/admin） ─────────────────────────────────────
def _equip_ref_count(conn, name):
    """該設備種類被 ie_process 幾道未刪除工序引用。"""
    if not name:
        return 0
    return conn.execute(
        "SELECT COUNT(*) FROM ie_process WHERE equipment_type=? AND (flag IS NULL OR flag!='deleted')",
        (name,)).fetchone()[0]

def list_equipment_types_admin():
    """管理頁用：含停用項 + 每項引用筆數（ref_count）。"""
    conn = get_conn()
    try:
        rows = conn.execute(
            'SELECT id, name, sort_order, active FROM equipment_types ORDER BY sort_order ASC, id ASC'
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d['ref_count'] = _equip_ref_count(conn, r['name'])
            out.append(d)
        return {'ok': True, 'options': out}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'options': []}
    finally:
        conn.close()

def add_equipment_type(name, sort_order=0):
    name = (name or '').strip()
    if not name:
        return {'ok': False, 'error': '名稱不可為空'}
    conn = get_conn()
    try:
        if conn.execute('SELECT 1 FROM equipment_types WHERE name=?', (name,)).fetchone():
            return {'ok': False, 'error': '名稱已存在'}
        try:
            so = int(sort_order)
        except (TypeError, ValueError):
            so = 0
        conn.execute('INSERT INTO equipment_types (name, sort_order, active) VALUES (?,?,1)', (name, so))
        conn.commit()
        return {'ok': True, 'id': conn.execute('SELECT last_insert_rowid()').fetchone()[0]}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def update_equipment_type(tid, name=None, sort_order=None, active=None):
    """改名/調排序/停用啟用。改名：若已被引用→拒絕(referenced=True，供 409)。
    排序/停用啟用：不受引用限制。"""
    conn = get_conn()
    try:
        cur = conn.execute('SELECT id, name, sort_order, active FROM equipment_types WHERE id=?', (tid,)).fetchone()
        if not cur:
            return {'ok': False, 'error': '設備種類不存在'}
        # 改名：引用檢查
        if name is not None and name.strip() and name.strip() != cur['name']:
            newname = name.strip()
            ref = _equip_ref_count(conn, cur['name'])
            if ref > 0:
                return {'ok': False, 'referenced': True, 'ref_count': ref,
                        'error': f'已被 {ref} 道工序使用，名稱鎖定不可改'}
            if conn.execute('SELECT 1 FROM equipment_types WHERE name=? AND id!=?', (newname, tid)).fetchone():
                return {'ok': False, 'error': '名稱已存在'}
            conn.execute('UPDATE equipment_types SET name=? WHERE id=?', (newname, tid))
        if sort_order is not None:
            try:
                conn.execute('UPDATE equipment_types SET sort_order=? WHERE id=?', (int(sort_order), tid))
            except (TypeError, ValueError):
                pass
        if active is not None:
            conn.execute('UPDATE equipment_types SET active=? WHERE id=?', (1 if int(active) else 0, tid))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def delete_equipment_type(tid):
    """刪除：若被引用→拒絕(referenced=True，供 409)。未引用→刪除。"""
    conn = get_conn()
    try:
        cur = conn.execute('SELECT id, name FROM equipment_types WHERE id=?', (tid,)).fetchone()
        if not cur:
            return {'ok': False, 'error': '設備種類不存在'}
        ref = _equip_ref_count(conn, cur['name'])
        if ref > 0:
            return {'ok': False, 'referenced': True, 'ref_count': ref,
                    'error': f'已被 {ref} 道工序使用，不可刪除（請改為停用）'}
        conn.execute('DELETE FROM equipment_types WHERE id=?', (tid,))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── Task N：裁斷 standard_time 重算 ×1.0（管理頁一鍵，取代 cmd 腳本派發） ─────────
# 邏輯復用 recalc_cutting_x10.py / rollback_cutting_x10.py（腳本保留為備援，主要路徑=管理頁）。
import threading as _threading
_RECALC_LOCK = _threading.Lock()   # 執行中鎖：擋並發（第二人按→busy）
_RECALC_SCOPE = ("segment='cutting' AND zone='裁斷機' "
                 "AND cut_per_hour>0 AND layers_per_cut>0 AND qty_per_pair>0 "
                 "AND (value_type IS NULL OR value_type != 'manual') "
                 "AND (flag IS NULL OR flag != 'deleted')")
_BACKUP_DIR = os.path.join(os.path.dirname(DB_PATH), '..', 'backup')

def _recalc_new_std(lay, qty, cph, il):
    # 與前端 fmCutA / recalc_cutting_x10.py 一致：3600÷刀÷層×件×1.0÷連刀
    return 3600.0 / cph / lay * qty / (il or 1)

def _recalc_scan():
    conn = get_conn()
    try:
        cols = {r[1] for r in conn.execute('PRAGMA table_info(ie_process)').fetchall()}
        il = 'interlock_cut' if 'interlock_cut' in cols else '1'
        rows = conn.execute(
            f'SELECT id, art, layers_per_cut, qty_per_pair, cut_per_hour, {il} AS il, standard_time '
            f'FROM ie_process WHERE {_RECALC_SCOPE} ORDER BY id').fetchall()
        total_machine = conn.execute(
            "SELECT COUNT(*) FROM ie_process WHERE segment='cutting' AND zone='裁斷機' "
            "AND (flag IS NULL OR flag != 'deleted')").fetchone()[0]
        changes = []
        for r in rows:
            nv = _recalc_new_std(r['layers_per_cut'], r['qty_per_pair'], r['cut_per_hour'], r['il'])
            old = r['standard_time']
            if old is None or abs(old - nv) > 1e-9:
                # 存完整浮點（與 recalc_cutting_x10.py 一致，避免四捨五入後再預覽又被判需變更）
                changes.append({'id': r['id'], 'art': r['art'], 'lay': r['layers_per_cut'],
                                'qty': r['qty_per_pair'], 'cph': r['cut_per_hour'], 'il': r['il'],
                                'old': old, 'new': nv})
        return {'in_scope': len(rows), 'changes': changes, 'excluded_manual': total_machine - len(rows)}
    finally:
        conn.close()

def recalc_cutting_preview():
    s = _recalc_scan()
    return {'ok': True, 'in_scope': s['in_scope'], 'would_change': len(s['changes']),
            'excluded_manual': s['excluded_manual'], 'samples': s['changes'][:10],
            'busy': _RECALC_LOCK.locked()}

def _online_backup(dest):
    src = sqlite3.connect(DB_PATH); dst = sqlite3.connect(dest)
    with dst:
        src.backup(dst)
    src.close(); dst.close()

# GATE-1 CAT3：DB 層原子鎖（跨執行緒/程序），第二發 409。stale>10min 自動接管。
def _recalc_lock_acquire():
    conn = get_conn()
    try:
        conn.execute('INSERT INTO recalc_lock (id, ts) VALUES (1, ?)', (now_iso(),))
        conn.commit(); return True
    except Exception:
        try:
            stale = conn.execute(
                "SELECT (julianday('now')-julianday(ts))*86400 > 600 FROM recalc_lock WHERE id=1").fetchone()
            if stale and stale[0]:
                conn.execute('DELETE FROM recalc_lock WHERE id=1'); conn.commit()
                conn.execute('INSERT INTO recalc_lock (id, ts) VALUES (1, ?)', (now_iso(),))
                conn.commit(); return True
        except Exception:
            pass
        return False
    finally:
        conn.close()

def _recalc_lock_release():
    try:
        conn = get_conn(); conn.execute('DELETE FROM recalc_lock WHERE id=1'); conn.commit(); conn.close()
    except Exception:
        pass

def recalc_cutting_apply(user='admin'):
    if not _recalc_lock_acquire():
        return {'ok': False, 'busy': True, 'error': '重算進行中，請稍候再試'}
    try:
        # 一律先整庫快照：既是安全備援，也建立並發臨界窗口（第二發原子鎖 → 409）
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        os.makedirs(_BACKUP_DIR, exist_ok=True)
        backup = os.path.join(_BACKUP_DIR, f'atlas_precutrecalc_{ts}.db')
        _online_backup(backup)
        s = _recalc_scan()
        changes = s['changes']
        if not changes:
            return {'ok': True, 'changed': 0, 'backup_file': os.path.basename(backup), 'message': '無需變更（公式列已是 ×1.0）'}
        conn = get_conn()
        try:
            for c in changes:
                conn.execute('UPDATE ie_process SET standard_time=? WHERE id=?', (c['new'], c['id']))
            conn.commit()
        finally:
            conn.close()
        return {'ok': True, 'changed': len(changes), 'backup_file': os.path.basename(backup), 'ts': ts}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        _recalc_lock_release()

def recalc_cutting_backups():
    import glob
    os.makedirs(_BACKUP_DIR, exist_ok=True)
    out = []
    for f in sorted(glob.glob(os.path.join(_BACKUP_DIR, 'atlas_precutrecalc_*.db')), reverse=True):
        try:
            out.append({'file': os.path.basename(f), 'size': os.stat(f).st_size})
        except OSError:
            pass
    return {'ok': True, 'backups': out}

def recalc_cutting_rollback(backup_file, user='admin'):
    if not _recalc_lock_acquire():
        return {'ok': False, 'busy': True, 'error': '重算/還原進行中，請稍候再試'}
    try:
        # 白名單：只允許 backup 目錄內、命名合規的備份檔（防路徑穿越）
        if not backup_file or '/' in backup_file or '\\' in backup_file \
           or not backup_file.startswith('atlas_precutrecalc_') or not backup_file.endswith('.db'):
            return {'ok': False, 'error': '無效備份檔名'}
        path = os.path.join(_BACKUP_DIR, backup_file)
        if not os.path.isfile(path):
            return {'ok': False, 'error': '備份檔不存在'}
        # 還原前先保護目前 DB（雙保險）
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        os.makedirs(_BACKUP_DIR, exist_ok=True)
        guard = os.path.join(_BACKUP_DIR, f'atlas_prerollback_{ts}.db')
        _online_backup(guard)
        # 以 ATTACH 從備份逐列還原 standard_time（recalc 只動此欄，避免整檔覆蓋的檔案鎖問題）
        conn = get_conn()
        try:
            conn.execute('ATTACH DATABASE ? AS bak', (path,))
            conn.execute('UPDATE ie_process SET standard_time=('
                         'SELECT b.standard_time FROM bak.ie_process b WHERE b.id=ie_process.id) '
                         'WHERE id IN (SELECT id FROM bak.ie_process)')
            conn.commit()
            conn.execute('DETACH DATABASE bak')
        finally:
            conn.close()
        return {'ok': True, 'restored_from': backup_file, 'guard': os.path.basename(guard)}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        _recalc_lock_release()


def get_db_stats():
    conn = get_conn()
    try:
        return {
            'ok': True,
            'ds01_count':       conn.execute('SELECT COUNT(*) FROM ds01_sp').fetchone()[0],
            'ds02_count':       conn.execute('SELECT COUNT(*) FROM ds02_fob').fetchone()[0],
            'ds03_count':       conn.execute('SELECT COUNT(*) FROM ob_header').fetchone()[0],
            'lookup_count':     conn.execute('SELECT COUNT(*) FROM lookup_viet_zh').fetchone()[0],
            'change_log_count': conn.execute('SELECT COUNT(*) FROM change_log').fetchone()[0],
        }
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# 勾選分配系統 (Allocation Phase 1)
# ══════════════════════════════════════════════════════════════════════════════

# 後製工序 zone → 外移單位
ZONE_TO_UNIT = {
    'ATOM': '同材共裁自動化', 'LASER': '同材共裁自動化', 'EMMA': '同材共裁自動化',
    '裁斷機': '同材共裁自動化', 'YINGHUI': '同材共裁自動化',
    '電腦針車': '電腦針車折邊', '折边': '電腦針車折邊',
    '打粗': '打粗水洗照射', '照射': '打粗水洗照射',
}
# 後製工序 zone → IE 段（用於 CSA MP 扣除歸段）
ZONE_TO_SEGMENT = {
    'ATOM': 'cutting', 'LASER': 'cutting', 'EMMA': 'cutting',
    '裁斷機': 'cutting', 'YINGHUI': 'cutting',
    '電腦針車': 'stitching', '折边': 'stitching',
    '打粗': 'stf', '照射': 'stf',
}
ALLOCATION_UNITS = ['同材共裁自動化', '電腦針車折邊', '打粗水洗照射']
TARGET_ZONES = ['ATOM', 'Laser', 'EMMA', '裁斷機', 'YINGHUI', '電腦針車', '折边', '打粗', '照射']

# 各外移單位顯示的 zone（同材共裁含裁斷機但不可切換外移）
UNIT_DISPLAY_ZONES = {
    '同材共裁自動化': ['ATOM', 'Laser', 'EMMA', 'YINGHUI', '裁斷機'],
    '電腦針車折邊':   ['電腦針車', '折边'],
    '打粗水洗照射':   ['打粗', '照射'],
}
ALL_DISPLAY_ZONES = [z for zones in UNIT_DISPLAY_ZONES.values() for z in zones]
NON_TOGGLEABLE_ZONES = frozenset(['裁斷機'])  # 主裁斷：永遠留CSA，前端不顯示勾選框


def _zone_unit(zone):
    return ZONE_TO_UNIT.get((zone or '').upper(), ZONE_TO_UNIT.get(zone or ''))

def _zone_segment(zone):
    return ZONE_TO_SEGMENT.get((zone or '').upper(), ZONE_TO_SEGMENT.get(zone or ''))


def _ensure_alloc_tables(conn):
    """Create allocation tables on any DB (works even when init_db never ran here)."""
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS allocation_item (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        header_id INTEGER, art TEXT, lean TEXT, zone TEXT, seq INTEGER,
        process_name TEXT, part_name TEXT, post_process TEXT,
        theory_mp REAL, target_unit TEXT,
        is_checked INTEGER DEFAULT 0,
        checked_by TEXT, checked_at TEXT, confirmed_by TEXT, confirmed_at TEXT,
        month TEXT,
        UNIQUE(header_id, art, zone, seq, process_name, part_name, month)
    );
    CREATE TABLE IF NOT EXISTS allocation_summary (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lean TEXT, art TEXT, segment TEXT, unit TEXT, total_mp REAL, month TEXT, confirmed INTEGER DEFAULT 0
    );
    CREATE INDEX IF NOT EXISTS idx_alloc_item_lookup ON allocation_item(month, target_unit, lean, art);
    CREATE INDEX IF NOT EXISTS idx_alloc_item_header ON allocation_item(header_id);
    ''')
    conn.commit()


def _art_order_qty(conn, art):
    """Defensive order-qty lookup (DS-04 ob_articles.ob_qty if present, else DS-01 quantity, else 0)."""
    try:
        cols = [r[1] for r in conn.execute('PRAGMA table_info(ob_articles)').fetchall()]
        if 'ob_qty' in cols:
            r = conn.execute('SELECT SUM(ob_qty) FROM ob_articles WHERE art=?', (art,)).fetchone()
            if r and r[0]:
                return float(r[0])
    except Exception:
        pass
    try:
        r = conn.execute('SELECT SUM(quantity) FROM ds01_sp WHERE article_id=?', (art,)).fetchone()
        if r and r[0]:
            return float(r[0])
    except Exception:
        pass
    return 0.0


# ── 月度參數（單一設定處；中樞紅字令 2026-07-24：與版本制脫鉤，立刻出貨）─────────
#
# ★需求人數 ＝ ΣIE秒 × 當月數量 ÷ 3600 ÷ (工作天 × 日工時)。分母兩項是**源頭欄**（人填）。
#   源頭空著 → 需求人數／移出人數／滿載率一律**不顯示並指名缺項**（fail-loud，絕不預設值靜默算）。

def _has_month_params_table(conn):
    try:
        return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                 "AND name='month_params'").fetchone())
    except sqlite3.Error:
        return False


def get_month_params(month=None):
    """回當月工作天／日工時 + **缺項清單**（fail-loud 的資料來源）。單一資料集，不分版本。"""
    month = month or now_iso()[:7]
    conn = get_conn()
    try:
        if not _has_month_params_table(conn):
            return {'ok': True, 'month': month, 'working_days': None, 'daily_hours': None,
                    'missing': ['當月工作天', '每日工時'],
                    'note': '這份 DB 尚未套 M024 → 請跑 python flask_backend/migrate.py'}
        r = conn.execute('SELECT working_days, daily_hours FROM month_params WHERE month=?',
                         (month,)).fetchone()
        wd = r['working_days'] if r else None
        dh = r['daily_hours'] if r else None
        missing = []
        if wd in (None, ''):
            missing.append('當月工作天')
        if dh in (None, ''):
            missing.append('每日工時')
        return {'ok': True, 'month': month, 'working_days': wd, 'daily_hours': dh,
                'monthly_hours': (float(wd) * float(dh)) if not missing else None,
                'missing': missing}
    finally:
        conn.close()


def set_month_params(month=None, working_days=None, daily_hours=None, updated_by=''):
    """寫當月工作天／日工時（源頭欄）。★0／負數／非數字一律拒收（中樞令第 3 點）。空字串＝清空。"""
    month = month or now_iso()[:7]
    conn = get_conn()
    try:
        if not _has_month_params_table(conn):
            return {'ok': False, 'error': '這份 DB 尚未套 M024 → 請先跑 python flask_backend/migrate.py'}

        def _num(v):
            if v is None:
                return ('keep', None)
            if v == '':
                return ('set', None)
            try:
                f = float(v)
            except (TypeError, ValueError):
                raise ValueError('只能填數字')
            if f <= 0:
                raise ValueError('必須大於 0（不接受 0 或負數）')
            return ('set', f)

        cur = conn.execute('SELECT working_days, daily_hours FROM month_params WHERE month=?',
                           (month,)).fetchone()
        cwd = cur['working_days'] if cur else None
        cdh = cur['daily_hours'] if cur else None
        awd, vwd = _num(working_days)
        adh, vdh = _num(daily_hours)
        nwd = vwd if awd == 'set' else cwd
        ndh = vdh if adh == 'set' else cdh
        ts = now_iso()
        conn.execute(
            'INSERT INTO month_params (month, working_days, daily_hours, updated_by, updated_at) '
            'VALUES (?,?,?,?,?) ON CONFLICT(month) DO UPDATE SET '
            'working_days=excluded.working_days, daily_hours=excluded.daily_hours, '
            'updated_by=excluded.updated_by, updated_at=excluded.updated_at',
            (month, nwd, ndh, updated_by, ts))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at)'
            ' VALUES (?,?,?,?,?,?)',
            ('month_params', month, 'wd=%s,dh=%s' % (cwd, cdh),
             'wd=%s,dh=%s' % (nwd, ndh), updated_by, ts))
        conn.commit()
        return {'ok': True, 'month': month, 'working_days': nwd, 'daily_hours': ndh}
    except ValueError as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_allocation_demand(month=None):
    """勾選表的需求人數／移出人數／滿載率（用月度參數當分母）——中樞紅字令 2026-07-24。

    ★fail-loud：月度參數缺 → 回 `params_missing` 指名，且 demand/moved/滿載率一律 None（不預設）。
    ★口徑：
      需求人數(每 LEAN) ＝ ΣIE秒 × 當月數量 ÷ 3600 ÷ (工作天 × 日工時)
      移出人數 ＝ 需求人數 中被勾選(is_checked)移出的部分（依 theory_mp 佔比拆分）
      滿載率 ＝ 需求人數 ÷ 實際編制（若有）× 100%（無實編則不顯示）
    """
    month = month or now_iso()[:7]
    mp = get_month_params(month)
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        denom = mp.get('monthly_hours')      # 工作天 × 日工時；None＝缺項
        vclause, vparams = version_where(conn, 'd')
        # ★兩個量**分開查**（實得踩過）：把 ie_process 與 allocation_item join 在同一句，
        #   會讓 ie_process 列被 allocation_item 列數放大（笛卡兒積）→ ΣIE秒×qty 灌水。
        #   (1) 每 LEAN 的 ΣIE秒×數量：只 join ie_process（鎖定版），不碰 allocation_item。
        d_rows = conn.execute('''
            SELECT d.lean AS lean, SUM(ip.standard_time * d.qty) AS ie_sec_qty
            FROM ds04_orders d
            JOIN ob_articles oa ON oa.art = d.art
            JOIN ie_process ip ON ip.header_id = oa.header_id
              AND (ip.flag IS NULL OR ip.flag!='deleted') AND ''' + _locked_stage_clause('ip') + '''
            WHERE COALESCE(d.is_deleted,0)=0 ''' + vclause + '''
            GROUP BY d.lean''', vparams).fetchall()
        demand_by_lean = {r['lean']: (r['ie_sec_qty'] or 0) for r in d_rows}
        # (2) 每 LEAN 的移出 MP 佔比：只從 allocation_item 算。
        a_rows = conn.execute('''
            SELECT lean,
                   SUM(CASE WHEN is_checked=1 THEN theory_mp ELSE 0 END) AS moved_mp,
                   SUM(theory_mp) AS all_mp
            FROM allocation_item WHERE month=? GROUP BY lean''', (month,)).fetchall()
        alloc_by_lean = {r['lean']: (r['moved_mp'] or 0, r['all_mp'] or 0) for r in a_rows}
        leans = []
        all_leans = {l for l in (set(demand_by_lean) | set(alloc_by_lean)) if l}  # 濾掉 None/空 lean
        for lean in sorted(all_leans):
            ie_sec_qty = demand_by_lean.get(lean, 0)
            demand = (round(ie_sec_qty / 3600.0 / denom, 2)
                      if denom and ie_sec_qty else (None if not denom else 0.0))
            moved_mp, all_mp = alloc_by_lean.get(lean, (0, 0))
            moved = (round(demand * (moved_mp / all_mp), 2)
                     if (demand is not None and all_mp) else None)
            leans.append({'lean': lean, 'demand': demand, 'moved': moved,
                          'ie_sec_qty': round(ie_sec_qty, 1)})
        return {'ok': True, 'month': month,
                'params': {'working_days': mp.get('working_days'),
                           'daily_hours': mp.get('daily_hours'),
                           'monthly_hours': denom},
                'params_missing': mp.get('missing', []),
                'leans': leans}
    except Exception as e:
        import traceback
        return {'ok': False, 'error': str(e), 'trace': traceback.format_exc()}
    finally:
        conn.close()


def _header_ie_prefill_rows(conn, header_id):
    """Locked／effective header ie_process rows for TARGET_ZONES (legacy bag)."""
    try:
        return conn.execute('''
            SELECT zone, seq, process_name, part_name, standard_time
            FROM ie_process
            WHERE header_id=? AND (flag IS NULL OR flag != 'deleted')
              AND {eff}
              AND zone IN ({ph})
            ORDER BY zone, seq, id
        '''.format(eff=_eff_stage_clause('ie_process'),
                   ph=','.join('?' * len(TARGET_ZONES))),
            [header_id] + TARGET_ZONES).fetchall()
    except Exception:
        return []


def _model_ie_prefill_rows(conn, model_id):
    """Locked model_ie_process TARGET_ZONES — tip bag when header ie_process=0."""
    if not model_id:
        return []
    if not (_table_exists(conn, 'model_ie_process')
            and _col_exists(conn, 'ob_articles', 'model_id')):
        return []
    has_msa = _table_exists(conn, 'model_ie_stage_approved')
    has_mis = _table_exists(conn, 'model_ie_stage')
    if not (has_msa or has_mis):
        return []
    if has_msa:
        stage_ok = (
            'mip.stage_id IN (SELECT a.stage_id FROM model_ie_stage_approved a '
            'WHERE a.model_id=?)'
        )
    else:
        stage_ok = (
            'mip.stage_id IN (SELECT s.id FROM model_ie_stage s '
            'WHERE s.model_id=? AND COALESCE(s.is_approved,0)=1)'
        )
    flag_ok = ''
    if _col_exists(conn, 'model_ie_process', 'flag'):
        flag_ok = " AND (mip.flag IS NULL OR mip.flag != 'deleted')"
    eolr0 = ''
    if _col_exists(conn, 'model_ie_process', 'eolr'):
        eolr0 = ' AND COALESCE(mip.eolr,0)=0'
    ph = ','.join('?' * len(TARGET_ZONES))
    try:
        return conn.execute(
            'SELECT mip.zone AS zone, mip.seq AS seq, mip.process_name AS process_name, '
            '       mip.part_name AS part_name, mip.standard_time AS standard_time '
            'FROM model_ie_process mip '
            'WHERE mip.model_id=? AND ' + stage_ok + eolr0 + flag_ok +
            ' AND mip.zone IN (' + ph + ') '
            'ORDER BY mip.zone, mip.seq, mip.id',
            [model_id, model_id] + TARGET_ZONES).fetchall()
    except Exception:
        return []


def prefill_allocation(header_id=None, month=None):
    """Step 2: seed allocation_item from IE target zones.

    Prefer locked header `ie_process`. When empty (tip live shape:
    ie_process=0／model_ie_process filled), fall back per-ART to locked
    `model_ie_process` — same bag as moved_out join (PR#5).
    Idempotent (INSERT OR IGNORE on unique key).
    """
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        month = month or now_iso()[:7]
        if header_id:
            hdr_ids = [header_id]
        else:
            hdr_ids = [r[0] for r in conn.execute('SELECT id FROM ob_header').fetchall()]

        inserted = 0
        source = 'ie_process'
        for hid in hdr_ids:
            meta = conn.execute('SELECT eolr FROM ob_header WHERE id=?', (hid,)).fetchone()
            if not meta:
                continue
            eolr = int(meta['eolr'] or 120)
            divisor = 3600.0 / eolr
            if _col_exists(conn, 'ob_articles', 'model_id'):
                art_rows = conn.execute(
                    'SELECT art, model_id FROM ob_articles WHERE header_id=? ORDER BY id',
                    (hid,)).fetchall()
            else:
                art_rows = conn.execute(
                    'SELECT art, NULL AS model_id FROM ob_articles WHERE header_id=? ORDER BY id',
                    (hid,)).fetchall()
            if not art_rows:
                art_rows = [{'art': None, 'model_id': None}]
            header_rows = _header_ie_prefill_rows(conn, hid)
            if header_rows:
                source = 'ie_process'
            for art_row in art_rows:
                art = art_row['art']
                model_id = art_row['model_id']
                rows = list(header_rows)
                if not rows:
                    rows = _model_ie_prefill_rows(conn, model_id)
                    if rows:
                        source = 'model_ie_process'
                # look up lean from ds04_orders for this art
                lean_row = conn.execute(
                    'SELECT lean FROM ds04_orders WHERE art=? AND COALESCE(is_deleted,0)=0 LIMIT 1',
                    (art,)).fetchone() if art else None
                lean_val = lean_row['lean'] if lean_row else ''
                for r in rows:
                    zone = r['zone']
                    st = r['standard_time']
                    theory_mp = round(st / divisor, 4) if st else None
                    # 裁斷機 stays in CSA (0); all other zones default to moved-out (1)
                    default_checked = 0 if zone in NON_TOGGLEABLE_ZONES else 1
                    cur = conn.execute('''
                        INSERT OR IGNORE INTO allocation_item
                        (header_id, art, lean, zone, seq, process_name, part_name,
                         post_process, theory_mp, target_unit, is_checked, month)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                    ''', (hid, art, lean_val, zone, r['seq'], r['process_name'], r['part_name'],
                          zone, theory_mp, _zone_unit(zone), default_checked, month))
                    inserted += cur.rowcount
        conn.commit()
        return {'ok': True, 'inserted': inserted, 'month': month,
                'headers': len(hdr_ids), 'source': source}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_allocation_items(month=None, unit=None, lean=None, art=None, header_id=None):
    """Step 3: return allocation items grouped by ART for the 勾選 grid."""
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        month = month or now_iso()[:7]
        where = ['month=?']
        params = [month]
        if unit:      where.append('target_unit=?'); params.append(unit)
        if lean:      where.append('lean=?');         params.append(lean)
        if art:       where.append('art=?');          params.append(art)
        if header_id: where.append('header_id=?');    params.append(header_id)
        rows = conn.execute(
            'SELECT * FROM allocation_item WHERE ' + ' AND '.join(where) +
            ' ORDER BY art, zone, seq, id', params).fetchall()

        groups = {}
        for r in rows:
            d = dict(r)
            a = d['art'] or '(無ART)'
            g = groups.setdefault(a, {'art': a, 'lean': d['lean'], 'items': [],
                                      'allocated_mp': 0.0, 'csa_mp': 0.0, 'total_mp': 0.0})
            g['items'].append(d)
            mp = d['theory_mp'] or 0.0
            g['total_mp'] += mp
            if d['is_checked']:
                g['allocated_mp'] += mp
            else:
                g['csa_mp'] += mp
        out = []
        for g in groups.values():
            g['allocated_mp'] = round(g['allocated_mp'], 4)
            g['csa_mp'] = round(g['csa_mp'], 4)
            g['total_mp'] = round(g['total_mp'], 4)
            out.append(g)
        out.sort(key=lambda x: x['art'])
        return {'ok': True, 'month': month, 'unit': unit, 'groups': out,
                'item_count': len(rows)}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'groups': []}
    finally:
        conn.close()


def get_allocation_item(item_id):
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        r = conn.execute('SELECT * FROM allocation_item WHERE id=?', (item_id,)).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def set_allocation_check(item_id, is_checked, user='demo'):
    """Toggle 外移/留CSA for one allocation item."""
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        old = conn.execute('SELECT is_checked FROM allocation_item WHERE id=?', (item_id,)).fetchone()
        new_val = 1 if is_checked else 0
        conn.execute(
            'UPDATE allocation_item SET is_checked=?, checked_by=?, checked_at=? WHERE id=?',
            (new_val, user, now_iso(), item_id))
        conn.execute(
            'INSERT INTO alloc_edit_log (item_id,action,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
            (item_id, 'check', str(old['is_checked'] if old else ''), str(new_val), user, now_iso()))
        conn.commit()
        return {'ok': True, 'id': item_id, 'is_checked': new_val}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_allocation_leans(month=None):
    """Return all assigned LEANs from ob_header (month-independent)."""
    conn = get_conn()
    try:
        rows = conn.execute(
            'SELECT DISTINCT lean FROM ob_header WHERE lean IS NOT NULL ORDER BY lean'
        ).fetchall()
        return {'ok': True, 'leans': [r[0] for r in rows]}
    finally:
        conn.close()


def _seg_ie_mp(conn, header_id, segment, divisor):
    try:
        r = conn.execute(
            "SELECT SUM(standard_time) FROM ie_process WHERE header_id=? AND segment=? "
            "AND (flag IS NULL OR flag != 'deleted') AND " + _eff_stage_clause('ie_process'),
            (header_id, segment)).fetchone()
        s = r[0] if r else None
        return round((s or 0.0) / divisor, 4) if s else 0.0
    except Exception:
        return 0.0


def get_csa_mp(lean=None, art=None, eolr=120, month=None):
    """Step 4: per-segment IE / allocated / CSA MP for one ART."""
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        eolr = int(eolr)
        divisor = 3600.0 / eolr
        month = month or now_iso()[:7]
        hdr = conn.execute(
            'SELECT header_id FROM ob_articles WHERE art=? ORDER BY header_id DESC LIMIT 1',
            (art,)).fetchone()
        header_id = hdr['header_id'] if hdr else None

        SEGS = ['cutting', 'stitching', 'assembly', 'stf']
        out = {'ok': True, 'art': art, 'lean': lean, 'eolr': eolr, 'header_id': header_id}
        for seg in SEGS:
            ie_mp = _seg_ie_mp(conn, header_id, seg, divisor) if header_id else 0.0
            seg_zones = [z for z in TARGET_ZONES if _zone_segment(z) == seg]
            allocated = 0.0
            if seg_zones:
                ar = conn.execute(
                    'SELECT SUM(theory_mp) FROM allocation_item '
                    'WHERE art=? AND is_checked=1 AND month=? AND zone IN ({})'.format(
                        ','.join('?' * len(seg_zones))),
                    [art, month] + seg_zones).fetchone()
                allocated = round((ar[0] or 0.0), 4) if ar and ar[0] else 0.0
            out[f'{seg}_ie_mp'] = ie_mp
            out[f'{seg}_allocated_mp'] = allocated
            out[f'{seg}_csa_mp'] = round(ie_mp - allocated, 4)
        return out
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_allocation_parts(month=None, unit=None, lean=None):
    """LEAN → model×ART → parts, filtered by unit display zones (excluding 裁斷機 from toggle)."""
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        month = month or now_iso()[:7]

        # Zone whitelist: filter by unit's display zones, not target_unit
        display_zones = UNIT_DISPLAY_ZONES.get(unit, ALL_DISPLAY_ZONES) if unit else ALL_DISPLAY_ZONES
        zone_ph = ','.join('?' * len(display_zones))

        where_clauses = ['ai.month=?', f'ai.zone IN ({zone_ph})']
        params_after = [month] + list(display_zones)
        if lean:
            where_clauses.append('ai.lean=?')
            params_after.append(lean)

        # CTE dedup: same art×zone×seq×process_name can appear in multiple
        # ob_header rows (different EOLRs).  Pick MIN(id) to get one row each.
        cte_where = f'ai.month=? AND ai.zone IN ({zone_ph})'
        if lean:
            cte_where += ' AND ai.lean=?'

        eff_ip2 = _eff_stage_clause('ip2')  # 版本控制: 有效版本過濾

        rows = conn.execute(f'''
            WITH ai_dedup AS (
                SELECT MIN(ai.id) AS id
                FROM allocation_item ai
                WHERE {cte_where}
                GROUP BY ai.lean, ai.art, ai.zone, ai.seq, ai.process_name, ai.month
            )
            SELECT
                ai.id, ai.art, ai.lean, ai.zone, ai.seq,
                ai.process_name, ai.part_name,
                ai.theory_mp, ai.is_checked, ai.target_unit,
                ip.cut_per_hour, ip.layers_per_cut, ip.qty_per_pair, ip.standard_time,
                h.model_name, h.eolr,
                COALESCE(s.qty, 0) AS order_qty
            FROM ai_dedup d
            JOIN allocation_item ai ON ai.id = d.id
            LEFT JOIN (
                SELECT oa.art, ip2.zone, ip2.seq,
                       MAX(ip2.cut_per_hour)   AS cut_per_hour,
                       MAX(ip2.layers_per_cut) AS layers_per_cut,
                       MAX(ip2.qty_per_pair)   AS qty_per_pair,
                       MAX(ip2.standard_time)  AS standard_time
                FROM ie_process ip2
                JOIN ob_articles oa ON oa.header_id = ip2.header_id
                WHERE (ip2.flag IS NULL OR ip2.flag != 'deleted') AND {eff_ip2}
                GROUP BY oa.art, ip2.zone, ip2.seq
            ) ip ON ip.art=ai.art AND ip.zone=ai.zone AND ip.seq=ai.seq
            LEFT JOIN ob_header h ON h.id=ai.header_id
            LEFT JOIN (
                SELECT art, SUM(qty) AS qty
                FROM ds04_orders WHERE COALESCE(is_deleted,0)=0 GROUP BY art
            ) s ON s.art=ai.art
            ORDER BY
                CASE WHEN ai.lean IS NULL THEN 1 ELSE 0 END,
                ai.lean, h.model_name, ai.art,
                CASE ai.zone WHEN '裁斷機' THEN 1 ELSE 0 END,
                ai.zone, ai.seq, ai.id
        ''', params_after).fetchall()

        lean_groups = {}
        lean_order = []

        for r in rows:
            d = dict(r)
            lk = d.get('lean') or None
            label = lk if lk else '—'
            if label not in lean_groups:
                lean_groups[label] = {
                    'lean': lk,
                    'allocated_mp': 0.0, 'csa_mp': 0.0, 'ie_mp': 0.0,
                    '_models': {}
                }
                lean_order.append(label)

            lg = lean_groups[label]
            model_raw = d.get('model_name') or ''
            model = model_raw.split('Target Output')[0].strip()
            art = d.get('art') or '(無ART)'
            mk = f'{art}||{model}'

            if mk not in lg['_models']:
                lg['_models'][mk] = {
                    'model_name': model,
                    'art': art,
                    'eolr': d.get('eolr') or 120,
                    'order_qty': float(d.get('order_qty') or 0),
                    'allocated_mp': 0.0, 'csa_mp': 0.0, 'ie_mp': 0.0,
                    'items': []
                }

            mg = lg['_models'][mk]
            raw_mp = d.get('theory_mp')          # None when CT is NULL
            mp = float(raw_mp or 0.0)            # 0.0 for totals arithmetic
            zone = d.get('zone') or ''
            is_csa_locked = zone in NON_TOGGLEABLE_ZONES
            is_checked = 0 if is_csa_locked else (1 if d.get('is_checked') else 0)
            ct = d.get('standard_time')
            qty_pp = d.get('qty_per_pair')
            order_qty = float(d.get('order_qty') or 0)

            mg['ie_mp'] += mp
            lg['ie_mp'] += mp
            if is_checked and not is_csa_locked:
                mg['allocated_mp'] += mp
                lg['allocated_mp'] += mp
            else:
                mg['csa_mp'] += mp
                lg['csa_mp'] += mp

            mg['items'].append({
                'id': d['id'],
                'seq': d['seq'],
                'zone': zone,
                'part_name': d.get('process_name') or d.get('part_name') or '',
                'cut_per_hour': d.get('cut_per_hour'),
                'layers': d.get('layers_per_cut'),
                'qty_per_pair': qty_pp,
                'total_pieces': round(order_qty * float(qty_pp)) if qty_pp and order_qty else None,
                'ct_sec': round(float(ct), 3) if ct else None,
                'output': round(3600.0 / float(ct), 1) if ct else None,
                'theory_mp': round(raw_mp, 4) if raw_mp is not None else None,
                'is_checked': is_checked,
                'is_csa_locked': is_csa_locked,
                'target_unit': d.get('target_unit'),
            })

        out = []
        for lk in lean_order:
            lg = lean_groups[lk]
            models_list = []
            for mg in lg.pop('_models').values():
                mg['allocated_mp'] = round(mg['allocated_mp'], 4)
                mg['csa_mp'] = round(mg['csa_mp'], 4)
                mg['ie_mp'] = round(mg['ie_mp'], 4)
                models_list.append(mg)
            lg['models'] = models_list
            lg['allocated_mp'] = round(lg['allocated_mp'], 4)
            lg['csa_mp'] = round(lg['csa_mp'], 4)
            lg['ie_mp'] = round(lg['ie_mp'], 4)
            out.append(lg)

        return {'ok': True, 'month': month, 'unit': unit, 'leans': out}
    except Exception as e:
        import traceback
        return {'ok': False, 'error': str(e), 'trace': traceback.format_exc(), 'leans': []}
    finally:
        conn.close()


def get_allocation_export_rows(unit, month=None):
    """Step 5: rows for a unit's reference xlsx (checked items only)."""
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        month = month or now_iso()[:7]
        rows = conn.execute('''
            SELECT ai.lean, ai.art, ai.part_name, ai.zone AS process, ai.theory_mp,
                   ip.standard_time AS tct
            FROM allocation_item ai
            LEFT JOIN ie_process ip
              ON ip.header_id=ai.header_id AND ip.zone=ai.zone AND ip.seq=ai.seq
             AND ip.process_name=ai.process_name AND ''' + _eff_stage_clause('ip') + '''
            WHERE ai.target_unit=? AND ai.month=? AND ai.is_checked=1
            ORDER BY ai.lean, ai.art, ai.zone, ai.seq
        ''', (unit, month)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d['order_qty'] = _art_order_qty(conn, d['art']) if d['art'] else 0.0
            tct = d.get('tct') or 0.0
            # 打粗水洗：需求人力 = 訂單 ÷ (3600 ÷ TCT) ÷ 222
            d['headcount'] = round(d['order_qty'] / (3600.0 / tct) / 222.0, 4) if tct else None
            out.append(d)
        return {'ok': True, 'unit': unit, 'month': month, 'rows': out}
    finally:
        conn.close()


# ── DS-04 Production Schedule Orders ────────────────────────────────────────

DS04_DEPT_ORDER = ['1部','2部','3部','5部','6部','7部','8部','9部','10部','11部','11部 (2)','12部']
DS04_LEAN_ORDER = [
    '1A','1B','1C','2A','2B','2C','3A','3B','3C','4A','4B','4C',
    '5A','5B','5C','6A','6B','6C','7A','7B','7C','8A','8B','8C',
    '9A','9B','9C','10A','10B','10C','11A1','11A2','11B1','11B2','11C',
]

def _ds04_dept_key(d): return DS04_DEPT_ORDER.index(d) if d in DS04_DEPT_ORDER else 999
def _ds04_lean_key(l): return DS04_LEAN_ORDER.index(l) if l in DS04_LEAN_ORDER else 999

def _ensure_ds04_ext(conn):
    """Add estimated_completion / per_hour_output columns if they don't exist yet."""
    existing = {r[1] for r in conn.execute('PRAGMA table_info(ds04_orders)').fetchall()}
    changed = False
    if 'estimated_completion' not in existing:
        conn.execute("ALTER TABLE ds04_orders ADD COLUMN estimated_completion TEXT DEFAULT ''")
        changed = True
    # d24（M025）：小時排量源頭欄。防禦式補欄——舊庫未跑 M025 也能用（與上同型）。
    # tip php import: parse_ds04 說明表「小時排量」→ this col (no invent).
    if 'per_hour_output' not in existing:
        conn.execute("ALTER TABLE ds04_orders ADD COLUMN per_hour_output REAL")
        changed = True
    if changed:
        conn.commit()

def _ds04_php_value(r):
    """Map record 小時排量 / per_hour_output → float or None. No invent."""
    v = r.get('小時排量', r.get('per_hour_output'))
    if v is None or v == '':
        return None
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None

def ds04_import(records, user='', version_name=None):
    """匯入 DS-04：**寫一個版本名稱＝建立一個版本**（M021 接線；中樞裁定 2026-07-24#4）。

    ★行為已改（Jim 2026-07-20 本人推翻舊決策①）：
      舊：`DELETE FROM ds04_orders` 整表覆蓋 —— **七月那次就是這樣被蓋掉的**，而且蓋掉之後
          沒有任何東西看得出來原本有什麼。
      新：**建一個新版本、把這批列標到那一版、切成現用版**。舊版**原地不動**（還在，只是不現用）。
          → 「覆蓋」這個動作在資料層**不再存在**，要回去看上一版隨時切得回去。
    ★`version_name` 為必填（沒有名字的版本，日後沒有人分得出哪一版是哪一版）。
      舊庫未套 M021 → 沒有 `ds04_version` 表 → **退回舊的覆蓋行為並在回傳裡明講**（相容，但不隱瞞）。
    ★變更記錄照舊：與**前一個現用版**逐鍵比對數量差異（reimport／_add／_remove）——
      版本化之後這份差異記錄仍然有用（它回答「這次改了什麼」，版本回答「上次長什麼樣」）。
    per_hour_output: from record 小時排量 (說明表 rate_right join); null if absent.
    """
    conn = get_conn()
    try:
        _ensure_ds04_ext(conn)
        ts = now_iso()
        versioned = _has_version_table(conn)
        vid = None
        if versioned:
            name = (version_name or '').strip()
            if not name:
                return {'ok': False, 'error': '版本名稱必填：匯入 DS-04 ＝ 建立一個版本，'
                                              '請寫一個看得懂的名字（例如「2026-08 排程 第1版」）'}
            if conn.execute('SELECT 1 FROM ds04_version WHERE name=?', (name,)).fetchone():
                return {'ok': False, 'error': '版本名稱「%s」已存在 → 請換一個名字'
                                              '（版本不覆蓋版本；要看舊版請用版本選單切過去）' % name}
        # ── 覆蓋前快照（＝與**目前現用版**比對，供變更記錄）──
        old_map = {}
        vclause, vparams = version_where(conn)
        for r in conn.execute(
            'SELECT dept,lean,art,order_no,qty FROM ds04_orders WHERE COALESCE(is_deleted,0)=0'
            + vclause, vparams).fetchall():
            k = (r['dept'] or '', r['lean'] or '', r['art'] or '', r['order_no'] or '')
            old_map[k] = old_map.get(k, 0) + int(r['qty'] or 0)
        new_map = {}
        for r in records:
            k = (r['部門'] or '', r['LEAN'] or '', r['ART'] or '', r['訂單號'] or '')
            new_map[k] = new_map.get(k, 0) + int(r['數量'] or 0)

        if versioned:
            cur = conn.execute(
                'INSERT INTO ds04_version (name, working_days, daily_hours, created_at, created_by,'
                ' is_current) VALUES (?,?,?,?,?,0)',
                ((version_name or '').strip(), None, None, ts, user or ''))
            vid = cur.lastrowid
            conn.executemany(
                '''INSERT INTO ds04_orders
                   (dept, lean, model_name, art, order_no, qty, delivery_date, is_outsource_upper,
                    per_hour_output, created_at, version_id)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                [(r['部門'], r['LEAN'], r['鞋型名稱'], r['ART'], r['訂單號'],
                  int(r['數量'] or 0), r['交期'], 1 if r['外包鞋面'] == 'Y' else 0,
                  _ds04_php_value(r), ts, vid)
                 for r in records])
            # 切成現用版（★放在插入之後：切早了，中途失敗會留下一個空的現用版）
            conn.execute('UPDATE ds04_version SET is_current=0')
            conn.execute('UPDATE ds04_version SET is_current=1 WHERE id=?', (vid,))
        else:
            conn.execute('DELETE FROM ds04_orders')       # 相容路徑：舊庫（未套 M021）維持舊行為
            conn.executemany(
                '''INSERT INTO ds04_orders
                   (dept, lean, model_name, art, order_no, qty, delivery_date, is_outsource_upper,
                    per_hour_output, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)''',
                [(r['部門'], r['LEAN'], r['鞋型名稱'], r['ART'], r['訂單號'],
                  int(r['數量'] or 0), r['交期'], 1 if r['外包鞋面'] == 'Y' else 0,
                  _ds04_php_value(r), ts)
                 for r in records])

        # ── 決策①: 比對差異寫變更記錄 (僅在有前一版基準時) ──
        changes = 0
        if old_map:
            def _log(action, key, old_v, new_v):
                conn.execute(
                    '''INSERT INTO ds04_edit_log
                       (order_id,action,field_name,old_value,new_value,user_name,created_at)
                       VALUES (?,?,?,?,?,?,?)''',
                    (0, action, '/'.join(key) + ' qty', old_v, new_v, user, ts)
                )
            for k, nq in new_map.items():
                oq = old_map.get(k)
                if oq is None:
                    _log('reimport_add', k, '', str(nq)); changes += 1
                elif oq != nq:
                    _log('reimport', k, str(oq), str(nq)); changes += 1
            for k, oq in old_map.items():
                if k not in new_map:
                    _log('reimport_remove', k, str(oq), ''); changes += 1

        conn.commit()
        return {'ok': True, 'count': len(records), 'changes': changes,
                'versioned': versioned, 'version_id': vid,
                'version_name': (version_name or '').strip() if versioned else None,
                'note': None if versioned else
                        '★這份 DB 尚未套 M021 → 本次走的是**舊的整表覆蓋**行為（不是版本化）。'
                        '請跑 python flask_backend/migrate.py 後再匯入。'}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

# ── DS-04 版本制接線（M021 基石 → 全鏈；中樞裁定 2026-07-24#4）────────────────
#
# ★一句話規格：**匯入寫名稱＝建立一個版本**（不再整表覆蓋），**現用版驅動全鏈**，
#   **月度參數（工作天／日工時）隨版本存**，沒填就 **fail-loud**（紅點＋指名缺項，絕不靜默預設）。
#
# ★為什麼「不再整表覆蓋」是重點（Jim 2026-07-20 推翻自己的舊決策）：
#   舊行為是 `DELETE FROM ds04_orders` 再插——**七月那次就是這樣被蓋掉的**，而且蓋掉之後
#   沒有任何東西看得出來原本有什麼。版本化之後，舊版還在，只是不是「現用版」。
#
# ★D-25 分類：`ds04_version.name`／`working_days`／`daily_hours`／`is_current` ＝ **源頭欄**（人填/人選）；
#   `ds04_orders.version_id` ＝ **歸屬指標**（匯入時寫；不改內容）；本段不產生任何衍生欄。

def _has_version_table(conn):
    try:
        return bool(conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ds04_version'").fetchone())
    except sqlite3.Error:
        return False


def current_version_id(conn):
    """現用版 id；沒有版本表（舊庫未套 M021）或沒有現用版 → None。

    ★回 None 的語義是「**不要過濾**」（等同版本制上線前的行為），不是「一筆都不給」——
      前者是相容，後者會讓舊庫的畫面整個空掉，而空畫面會被讀成「這個月還沒資料」。
    """
    if not _has_version_table(conn):
        return None
    r = conn.execute('SELECT id FROM ds04_version WHERE is_current=1 ORDER BY id DESC LIMIT 1').fetchone()
    return r['id'] if r else None


def version_where(conn, alias=''):
    """回 (sql_fragment, params)：把查詢限縮到現用版。無版本制 → 空片段（相容舊庫）。"""
    vid = current_version_id(conn)
    if vid is None:
        return '', []
    col = ('%s.version_id' % alias) if alias else 'version_id'
    # ★`OR version_id IS NULL` 只在「該版是補標版」時才需要；補標 migration 已把舊列指過去，
    #   所以這裡**不放寬**——放寬等於「舊列永遠混進每一版」，那就不是版本制了。
    return ' AND %s = ?' % col, [vid]


def list_ds04_versions():
    """所有版本 + 每版列數（供版本選單）。"""
    conn = get_conn()
    try:
        if not _has_version_table(conn):
            return {'ok': True, 'versions': [], 'note': '這份 DB 尚未套 M021（版本制未上線）'}
        has_status = 'status' in [r[1] for r in conn.execute('PRAGMA table_info(ds04_version)')]
        rows = conn.execute('''
            SELECT v.id, v.name, v.working_days, v.daily_hours, v.is_current,
                   v.created_at, v.created_by, %s AS status,
                   (SELECT COUNT(*) FROM ds04_orders o
                     WHERE o.version_id = v.id AND COALESCE(o.is_deleted,0)=0) AS orders
            FROM ds04_version v ORDER BY v.id DESC''' % ('v.status' if has_status else 'NULL')).fetchall()
        return {'ok': True, 'versions': [dict(r) for r in rows]}
    finally:
        conn.close()


DS04_VERSION_STATUSES = ('未確認', '已確認', '已鎖定')   # M2 v3 b §⑮ C167「★下拉:未確認 / 已確認 / 已鎖定」


def set_ds04_version_status(version_id, status, user=''):
    """編制表第二批第 9 條:DS-04 版本狀態三態(只存狀態;不改既有月份鎖定行為 —— 規格沒寫三態各自觸發什麼)。"""
    if status not in DS04_VERSION_STATUSES:
        return {'ok': False, 'error': '狀態只能是:%s' % ' / '.join(DS04_VERSION_STATUSES)}
    conn = get_conn()
    try:
        if 'status' not in [r[1] for r in conn.execute('PRAGMA table_info(ds04_version)')]:
            return {'ok': False, 'error': '這份 DB 尚未套 M063(版本狀態欄)'}
        old = conn.execute('SELECT status FROM ds04_version WHERE id=?', (version_id,)).fetchone()
        if not old:
            return {'ok': False, 'error': '版本不存在'}
        conn.execute('UPDATE ds04_version SET status=? WHERE id=?', (status, version_id))
        conn.execute('INSERT INTO ds04_edit_log (order_id, action, field_name, old_value, new_value, user_name, created_at) VALUES (NULL,?,?,?,?,?,?)',
                     ('version_status', 'status', old['status'] or '', status, user, now_iso()))
        conn.commit()
        return {'ok': True, 'version_id': version_id, 'status': status}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_current_version_info():
    """現用版 + **月度參數缺項清單**（fail-loud 的資料來源；缺什麼要指名，不能只說「沒有」）。"""
    conn = get_conn()
    try:
        if not _has_version_table(conn):
            return {'ok': True, 'version': None, 'missing_params': [],
                    'note': '這份 DB 尚未套 M021（版本制未上線）'}
        r = conn.execute('SELECT * FROM ds04_version WHERE is_current=1 ORDER BY id DESC LIMIT 1').fetchone()
        if not r:
            return {'ok': True, 'version': None, 'missing_params': ['尚未建立任何版本（請於匯入時命名）']}
        v = dict(r)
        missing = []
        if v.get('working_days') in (None, ''):
            missing.append('當月工作天（working_days）')
        if v.get('daily_hours') in (None, ''):
            missing.append('每日工時（daily_hours）')
        return {'ok': True, 'version': v, 'missing_params': missing}
    finally:
        conn.close()


def create_ds04_version(name, user='', make_current=True):
    """建立一個版本（名稱唯一）。★不接受空名：版本沒有名字，日後沒有人分得出哪一版是哪一版。"""
    name = (name or '').strip()
    if not name:
        return {'ok': False, 'error': '版本名稱必填（匯入時要寫一個看得懂的名字，例如「2026-08 排程 第1版」）'}
    conn = get_conn()
    try:
        if not _has_version_table(conn):
            return {'ok': False, 'error': '這份 DB 尚未套 M021 → 請先跑 python flask_backend/migrate.py'}
        if conn.execute('SELECT 1 FROM ds04_version WHERE name=?', (name,)).fetchone():
            return {'ok': False, 'error': '版本名稱「%s」已存在 → 請換一個名字（版本不覆蓋版本）' % name}
        cur = conn.execute(
            'INSERT INTO ds04_version (name, working_days, daily_hours, created_at, created_by, is_current)'
            ' VALUES (?,?,?,?,?,0)', (name, None, None, now_iso(), user or ''))
        vid = cur.lastrowid
        if make_current:
            conn.execute('UPDATE ds04_version SET is_current=0')
            conn.execute('UPDATE ds04_version SET is_current=1 WHERE id=?', (vid,))
        # 留痕（版本異動全留審計軌跡；與 set_current/params 同一張 log）
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at)'
            ' VALUES (?,?,?,?,?,?)',
            ('ds04_version_create', '%s:%s' % (vid, name), '',
             'name=%s,make_current=%s' % (name, bool(make_current)), user or '', now_iso()))
        conn.commit()
        return {'ok': True, 'version_id': vid, 'name': name, 'is_current': bool(make_current)}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def rename_ds04_version(version_id, new_name, user=''):
    """改版本名（名稱唯一；留痕）。★不接受空名、不接受撞名（版本不覆蓋版本）。"""
    new_name = (new_name or '').strip()
    if not new_name:
        return {'ok': False, 'error': '版本名稱必填（不能改成空白）'}
    conn = get_conn()
    try:
        r = conn.execute('SELECT id, name FROM ds04_version WHERE id=?', (version_id,)).fetchone()
        if not r:
            return {'ok': False, 'error': '版本 %s 不存在' % version_id}
        if r['name'] == new_name:
            return {'ok': True, 'version_id': version_id, 'name': new_name, 'note': '名稱未變'}
        dup = conn.execute('SELECT 1 FROM ds04_version WHERE name=? AND id!=?', (new_name, version_id)).fetchone()
        if dup:
            return {'ok': False, 'error': '版本名稱「%s」已存在 → 請換一個名字（版本不覆蓋版本）' % new_name}
        conn.execute('UPDATE ds04_version SET name=? WHERE id=?', (new_name, version_id))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at)'
            ' VALUES (?,?,?,?,?,?)',
            ('ds04_version_rename', str(version_id), r['name'], new_name, user or '', now_iso()))
        conn.commit()
        return {'ok': True, 'version_id': version_id, 'name': new_name, 'old_name': r['name']}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def delete_ds04_version(version_id, user=''):
    """刪版本。★三道防線（版本＝資料集，刪版＝刪資料，絕不靜默毀資料）：
       ① 現用版不得直刪（先切到其他版）；② 唯一版不得刪（刪光就沒有資料集了）；
       ③ 版內有製令不得直刪（此版有 N 筆，刪版＝毀那 N 筆）——只允許刪**空版**。留痕。
    """
    conn = get_conn()
    try:
        r = conn.execute('SELECT id, name, is_current FROM ds04_version WHERE id=?', (version_id,)).fetchone()
        if not r:
            return {'ok': False, 'error': '版本 %s 不存在' % version_id}
        if r['is_current']:
            return {'ok': False, 'error': '現用版不得直接刪除 → 請先在版本選單切換到其他版本，再刪這一版'}
        total = conn.execute('SELECT COUNT(*) FROM ds04_version').fetchone()[0]
        if total <= 1:
            return {'ok': False, 'error': '這是唯一的版本，不能刪（刪掉就沒有任何資料集了）'}
        norders = conn.execute(
            'SELECT COUNT(*) FROM ds04_orders WHERE version_id=? AND COALESCE(is_deleted,0)=0',
            (version_id,)).fetchone()[0]
        if norders > 0:
            return {'ok': False, 'error': '此版有 %d 筆製令，不可直接刪除（版本＝資料集，刪版＝毀那 %d 筆）→ '
                                          '若要清空請以匯入建立新版取代' % (norders, norders)}
        conn.execute('DELETE FROM ds04_version WHERE id=?', (version_id,))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at)'
            ' VALUES (?,?,?,?,?,?)',
            ('ds04_version_delete', str(version_id), r['name'], '(deleted, was empty)', user or '', now_iso()))
        conn.commit()
        return {'ok': True, 'version_id': version_id, 'name': r['name']}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def set_current_ds04_version(version_id, user=''):
    """切換現用版（＝切換整個畫面看到的資料集）。留痕到 bianche_edit_log。"""
    conn = get_conn()
    try:
        r = conn.execute('SELECT name FROM ds04_version WHERE id=?', (version_id,)).fetchone()
        if not r:
            return {'ok': False, 'error': '版本 %s 不存在' % version_id}
        old = conn.execute('SELECT id, name FROM ds04_version WHERE is_current=1').fetchone()
        conn.execute('UPDATE ds04_version SET is_current=0')
        conn.execute('UPDATE ds04_version SET is_current=1 WHERE id=?', (version_id,))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at)'
            ' VALUES (?,?,?,?,?,?)',
            ('ds04_current_version', str(version_id), (old['name'] if old else ''), r['name'],
             user or '', now_iso()))
        conn.commit()
        return {'ok': True, 'version_id': version_id, 'name': r['name']}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def set_ds04_version_params(version_id, working_days=None, daily_hours=None, user=''):
    """月度參數**隨版本存**（源頭欄）。空字串視為清空 → 回到 fail-loud 狀態（刻意允許）。"""
    conn = get_conn()
    try:
        r = conn.execute('SELECT * FROM ds04_version WHERE id=?', (version_id,)).fetchone()
        if not r:
            return {'ok': False, 'error': '版本 %s 不存在' % version_id}

        def _num(v, cur):
            if v is None:
                return cur
            if v == '':
                return None
            try:
                f = float(v)
            except (TypeError, ValueError):
                raise ValueError('只能填數字')
            if f <= 0:
                raise ValueError('必須大於 0')
            return f

        wd = _num(working_days, r['working_days'])
        dh = _num(daily_hours, r['daily_hours'])
        conn.execute('UPDATE ds04_version SET working_days=?, daily_hours=? WHERE id=?',
                     (wd, dh, version_id))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at)'
            ' VALUES (?,?,?,?,?,?)',
            ('ds04_version_params', '%s:%s' % (version_id, r['name']),
             'wd=%s,dh=%s' % (r['working_days'], r['daily_hours']),
             'wd=%s,dh=%s' % (wd, dh), user or '', now_iso()))
        conn.commit()
        return {'ok': True, 'version_id': version_id, 'working_days': wd, 'daily_hours': dh}
    except ValueError as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def ds04_get_orders(dept=None, lean=None, outsource=None):
    """Query ds04_orders with optional filters, sorted by spec order."""
    conn = get_conn()
    try:
        _ensure_ds04_ext(conn)
        where, params = [], []
        if dept:
            where.append('dept=?'); params.append(dept)
        if lean:
            where.append('lean=?'); params.append(lean)
        if outsource == 'Y':
            where.append('is_outsource_upper=1')
        elif outsource == 'N':
            where.append('is_outsource_upper=0')
        where.append('COALESCE(is_deleted,0)=0')
        # ★現用版驅動：明細列表與編製表看到的是同一版（兩邊不同版＝同一頁面兩個真相）
        vid = current_version_id(conn)
        if vid is not None:
            where.append('version_id=?'); params.append(vid)
        sql = 'SELECT * FROM ds04_orders'
        if where:
            sql += ' WHERE ' + ' AND '.join(where)
        sql += ' ORDER BY dept, lean, model_name, id'
        rows = conn.execute(sql, params).fetchall()
        result = [dict(r) for r in rows]
        result.sort(key=lambda r: (_ds04_dept_key(r.get('dept','')),
                                   _ds04_lean_key(r.get('lean','')),
                                   r.get('model_name',''), r.get('id',0)))
        # ── d24 衍生欄（讀取端即算，不落表；D-25 灰底鎖死＝前端唯讀，真相在此）──
        #   完成時數＝數量÷小時排量；累積完成時數＝同一 LEAN 內逐筆累加（已按 spec 排序）。
        #   ★fail-loud：小時排量未填/≤0 → complete_hours=None＋complete_hours_pending=True，
        #     指名缺「小時排量」；累積遇 None 該筆不累加也不中斷（其餘筆照算，缺口顯性）。
        cum = {}
        for r in result:
            php = r.get('per_hour_output')
            qty = r.get('qty') or 0
            if php is not None and php > 0:
                # ★ RULING-0728D（中樞裁定，A1 對帳當場抓到）：
                #   **完整精度累加，只在顯示層取整。**
                #   舊碼是「先取整再累加」，而且累加後又取整一次——**雙重**取整：
                #       ch = round(qty/php, 2)                    ← 每筆先進位
                #       cum = round(cum + ch, 2)                  ← 拿進位後的值再累加再進位
                #   後果不是「差幾分」：**完成日期＝實際累積 ≥ 排程累積的第一天**，
                #   誤差逐列累積放大 → **可能整天算錯，也就是交期判斷錯**，而畫面看起來完全正常。
                #   實得（1454 筆全覆蓋對帳）：336÷135 精確 2.4888888889，舊碼給 2.49；
                #   121÷135 精確 0.8962962963，舊碼給 0.90 —— 1398/1454 筆與真檔精度不符。
                ch = qty / php                       # 完整精度，不取整
                r['complete_hours'] = ch
                r['complete_hours_display'] = round(ch, 2)      # ← 顯示層專用
                r['complete_hours_pending'] = False
                key = (r.get('dept', ''), r.get('lean', ''))
                cum[key] = cum.get(key, 0.0) + ch    # 完整精度累加，不取整
                r['cumulative_complete_hours'] = cum[key]
                r['cumulative_complete_hours_display'] = round(cum[key], 2)
            else:
                r['complete_hours'] = None
                r['complete_hours_pending'] = True
                r['complete_hours_missing'] = '小時排量'
                r['cumulative_complete_hours'] = None
        return {'ok': True, 'rows': result}
    finally:
        conn.close()

def ds04_get_filters():
    """Return distinct dept and lean values sorted by spec order."""
    conn = get_conn()
    try:
        raw_depts = [r[0] for r in conn.execute(
            'SELECT DISTINCT dept FROM ds04_orders WHERE COALESCE(is_deleted,0)=0'
        ).fetchall()]
        raw_leans = [r[0] for r in conn.execute(
            'SELECT DISTINCT lean FROM ds04_orders WHERE COALESCE(is_deleted,0)=0'
        ).fetchall()]
        depts = sorted(raw_depts, key=_ds04_dept_key)
        leans = sorted(raw_leans, key=_ds04_lean_key)
        return {'ok': True, 'depts': depts, 'leans': leans}
    finally:
        conn.close()

def ds04_get_lock_status(month):
    conn = get_conn()
    try:
        r = conn.execute('SELECT month, locked_at, locked_by FROM ds04_lock WHERE month=?', (month,)).fetchone()
        if r:
            return {'ok': True, 'locked': True, 'month': r['month'],
                    'locked_at': r['locked_at'], 'locked_by': r['locked_by']}
        return {'ok': True, 'locked': False, 'month': month}
    finally:
        conn.close()

def ds04_lock_month(month, locked_by=''):
    conn = get_conn()
    try:
        ts = now_iso()
        conn.execute(
            '''INSERT INTO ds04_lock (month, locked_at, locked_by)
               VALUES (?,?,?)
               ON CONFLICT(month) DO UPDATE SET locked_at=excluded.locked_at, locked_by=excluded.locked_by''',
            (month, ts, locked_by)
        )
        conn.commit()
        return {'ok': True, 'month': month, 'locked_at': ts}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def ds04_unlock_month(month):
    conn = get_conn()
    try:
        conn.execute('DELETE FROM ds04_lock WHERE month=?', (month,))
        conn.commit()
        return {'ok': True, 'month': month}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def _check_ds04_lock(month):
    """Return error dict if month is locked, else None."""
    if not month:
        return None
    status = ds04_get_lock_status(month)
    if status.get('locked'):
        return {'ok': False, 'error': f'本月 {month} 已確認鎖定，無法修改。如需解鎖請聯繫管理員。'}
    return None

def ds04_add_order(data):
    lock_err = _check_ds04_lock(data.get('month', ''))
    if lock_err:
        return lock_err
    # d24：小時排量源頭欄——填了就必須是正數（fail-loud：0/負/非數字拒收，絕不靜默存成 NULL/0）。
    #   未填（空/None）容許 → 完成時數屆時於讀取端回 None＋pending 指名（見 ds04_get_orders）。
    php_raw = data.get('per_hour_output', None)
    per_hour_output = None
    if php_raw not in (None, ''):
        try:
            per_hour_output = float(php_raw)
        except (TypeError, ValueError):
            return {'ok': False, 'error': '小時排量必須是數字'}
        if per_hour_output <= 0:
            return {'ok': False, 'error': '小時排量必須大於 0'}
    conn = get_conn()
    try:
        _ensure_ds04_ext(conn)
        ts = now_iso()
        # ★版本制（M021 接線後必做）：新製令要標到**現用版**，否則它 version_id=NULL →
        #   編製表/明細/勾選表都以現用版過濾 → 新增的訂單**會看不見**（Jim 新增了卻沒出現）。
        #   舊庫（未套 M021）→ current_version_id 回 None → 走無版本欄的舊插入（相容）。
        vid = current_version_id(conn)
        cols_have_version = 'version_id' in {r[1] for r in conn.execute('PRAGMA table_info(ds04_orders)')}
        if vid is not None and cols_have_version:
            cur = conn.execute(
                '''INSERT INTO ds04_orders
                   (dept, lean, model_name, art, order_no, qty, delivery_date,
                    is_outsource_upper, estimated_completion, per_hour_output, created_at, version_id)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
                (data.get('dept', ''), data.get('lean', ''), data.get('model_name', ''),
                 data.get('art', ''), data.get('order_no', ''), int(data.get('qty', 0)),
                 data.get('delivery_date', ''), 1 if data.get('is_outsource_upper') else 0,
                 data.get('estimated_completion', ''), per_hour_output, ts, vid))
        else:
            cur = conn.execute(
                '''INSERT INTO ds04_orders
                   (dept, lean, model_name, art, order_no, qty, delivery_date,
                    is_outsource_upper, estimated_completion, per_hour_output, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                (data.get('dept', ''), data.get('lean', ''), data.get('model_name', ''),
                 data.get('art', ''), data.get('order_no', ''), int(data.get('qty', 0)),
                 data.get('delivery_date', ''), 1 if data.get('is_outsource_upper') else 0,
                 data.get('estimated_completion', ''), per_hour_output, ts))
        conn.execute(
            'INSERT INTO ds04_edit_log (order_id,action,user_name,new_value,created_at) VALUES (?,?,?,?,?)',
            (cur.lastrowid, 'add', data.get('user',''), str(data), ts)
        )
        conn.commit()
        return {'ok': True, 'id': cur.lastrowid}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def ds04_update_order(order_id, data):
    lock_err = _check_ds04_lock(data.get('month', ''))
    if lock_err:
        return lock_err
    # ★ 回補 CRUD（2026-07-28，跨批 e2e 當場抓到）：
    #   d24 批把「小時排量」源頭欄加進了 **新增**（ds04_add_order）與前端表單
    #   （ds04.html:524 編輯時回填、:541 送出時帶著），**但 UPDATE 的 SET 子句沒有這一欄**。
    #   後果：使用者編輯製令、改小時排量、按存 → **API 回 ok:true，DB 一個字沒動**，
    #   重整後值又變回舊的。沒有任何錯誤訊息——**靜默不生效**，正是最難被發現的那種。
    #   校驗規則與新增**逐字同源**（fail-loud：填了就必須是正數，不靜默存 0/NULL）。
    php_present = 'per_hour_output' in data
    php_val = None
    if php_present:
        raw = data.get('per_hour_output')
        if raw in (None, ''):
            php_val = None                      # 明確清空 → 完成時數回 pending（非 0）
        else:
            try:
                php_val = float(raw)
            except (TypeError, ValueError):
                return {'ok': False, 'error': '小時排量必須是數字'}
            if php_val <= 0:
                return {'ok': False, 'error': '小時排量必須大於 0'}
    conn = get_conn()
    try:
        _ensure_ds04_ext(conn)                  # 舊庫可能還沒有這欄
        ts = now_iso()
        old = conn.execute('SELECT * FROM ds04_orders WHERE id=?', (order_id,)).fetchone()
        if not old:
            return {'ok': False, 'error': 'not found'}
        old_ec = old['estimated_completion'] if 'estimated_completion' in old.keys() else ''
        old_php = old['per_hour_output'] if 'per_hour_output' in old.keys() else None
        conn.execute(
            '''UPDATE ds04_orders SET dept=?,lean=?,model_name=?,art=?,order_no=?,
               qty=?,delivery_date=?,is_outsource_upper=?,estimated_completion=?,
               per_hour_output=? WHERE id=?''',
            (data.get('dept', old['dept']), data.get('lean', old['lean']),
             data.get('model_name', old['model_name']), data.get('art', old['art']),
             data.get('order_no', old['order_no']), int(data.get('qty', old['qty'])),
             data.get('delivery_date', old['delivery_date']),
             1 if data.get('is_outsource_upper') else 0,
             data.get('estimated_completion', old_ec),
             (php_val if php_present else old_php), order_id)
        )
        conn.execute(
            'INSERT INTO ds04_edit_log (order_id,action,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
            (order_id, 'update', str(dict(old)), str(data), data.get('user',''), ts)
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()

def ds04_delete_order(order_id, month=''):
    lock_err = _check_ds04_lock(month)
    if lock_err:
        return lock_err
    conn = get_conn()
    try:
        ts = now_iso()
        old = conn.execute('SELECT * FROM ds04_orders WHERE id=?', (order_id,)).fetchone()
        if not old:
            return {'ok': False, 'error': 'not found'}
        conn.execute('UPDATE ds04_orders SET is_deleted=1 WHERE id=?', (order_id,))
        conn.execute(
            'INSERT INTO ds04_edit_log (order_id,action,old_value,user_name,created_at) VALUES (?,?,?,?,?)',
            (order_id, 'soft_delete', str(dict(old)), '', ts)
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── EOLR Settings ─────────────────────────────────────────────────────────────

def get_eolr_settings(month):
    """Return all LEAN eolr settings for given month. Missing leans inherit 120."""
    conn = get_conn()
    try:
        # All leans from ds04_orders
        all_leans = [r[0] for r in conn.execute(
            'SELECT DISTINCT lean FROM ds04_orders WHERE COALESCE(is_deleted,0)=0 ORDER BY lean'
        ).fetchall()]
        # Existing settings for this month
        rows = conn.execute(
            'SELECT lean, eolr, updated_by, updated_at FROM lean_eolr_settings WHERE month=?', (month,)
        ).fetchall()
        setting_map = {r['lean']: dict(r) for r in rows}
        result = []
        for lean in all_leans:
            s = setting_map.get(lean)
            result.append({
                'lean': lean,
                'eolr': s['eolr'] if s else 120,
                'updated_by': s['updated_by'] if s else '',
                'updated_at': s['updated_at'] if s else '',
                'is_default': s is None,
            })
        return {'ok': True, 'month': month, 'settings': result}
    finally:
        conn.close()

def set_eolr_setting(lean, month, eolr, updated_by=''):
    conn = get_conn()
    try:
        ts = now_iso()
        conn.execute(
            '''INSERT INTO lean_eolr_settings (lean, month, eolr, updated_by, updated_at)
               VALUES (?,?,?,?,?)
               ON CONFLICT(lean, month) DO UPDATE SET eolr=excluded.eolr,
               updated_by=excluded.updated_by, updated_at=excluded.updated_at''',
            (lean, month, int(eolr), updated_by, ts)
        )
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ── 廠務編制表 計算 ────────────────────────────────────────────────────────────

CUTTING_ZONES   = {'裁斷機', '裁斷手工', 'ATOM', 'Laser', 'EMMA', 'YINGHUI'}  # Task H: 裁斷手工=手工標時裁斷區，計入裁斷理論
AUTO_ZONES      = {'ATOM', 'Laser', 'EMMA', 'YINGHUI'}   # can be checked out


def _zone_norm(s):
    """與前端 atlasNorm 同一規則:NFKC + 小寫(往來 029 第四項:分流兩邊一律先過這一道再比)。"""
    import unicodedata
    return unicodedata.normalize('NFKC', str(s or '')).lower()


# 往來 029 第四項(C-1568):外移 P / Q / R 分流。折邊歸 Q(Jim 2026-10-24「電腦針車」);P 不再收折邊。
#   Q 繁簡兩種寫法都列(NFKC 不做繁簡轉換,邊 / 边 是兩個字)。
MOVED_P_ZONES = {_zone_norm(z) for z in AUTO_ZONES | {'同材共裁', '自動化'}}
MOVED_Q_ZONES = {_zone_norm(z) for z in ('電腦針車', 'CNC', '电脑针车', '折边', '折邊')}
MOVED_R_ZONES = {_zone_norm(z) for z in ('成型', '貼底', '大底課')}


def _moved_bucket(zone):
    z = _zone_norm(zone)
    if z in MOVED_P_ZONES:
        return 'P'
    if z in MOVED_Q_ZONES:
        return 'Q'
    if z in MOVED_R_ZONES:
        return 'R'
    return None
STITCH_ZONES    = {'電腦針車', '折边'}
ASSEMBLY_ZONES  = {'成型主區', '成型UV', '水蜘蛛'}
STF_ZONES       = {'打粗', '照射'}

def get_bianche_data(month='2026-06'):
    conn = get_conn()
    try:
        # 1. EOLR map per LEAN for this month (default 120)
        eolr_rows = conn.execute(
            'SELECT lean, eolr FROM lean_eolr_settings WHERE month=?', (month,)
        ).fetchall()
        eolr_map = {r['lean']: r['eolr'] for r in eolr_rows}

        # 2. DS-04 orders grouped by lean + model + art
        order_rows = conn.execute(
            '''SELECT lean, model_name, art, SUM(qty) AS qty, MAX(is_outsource_upper) AS is_outsource
               FROM ds04_orders WHERE COALESCE(is_deleted,0)=0
               GROUP BY lean, model_name, art
               ORDER BY lean, model_name, art'''
        ).fetchall()

        # 3. IE process data: art → zone → [(std_time, actual_operators)]
        # 版本控制 Step 4a: 只讀鎖定版 IE；Step 4b: 一併抓 actual_operators
        ie_rows = conn.execute(
            '''SELECT oa.art, ip.zone, ip.standard_time, ip.actual_operators
               FROM ie_process ip
               JOIN ob_articles oa ON oa.header_id = ip.header_id
               WHERE (ip.flag IS NULL OR ip.flag != 'deleted')
                 AND (ip.standard_time > 0 OR ip.actual_operators > 0)
                 AND ''' + _locked_stage_clause('ip') + '''
               ORDER BY oa.art, ip.zone''',
        ).fetchall()
        locked_arts = _locked_arts(conn)
        ie_data = {}   # art → zone → [(std, act)]
        for r in ie_rows:
            a = r['art']
            z = r['zone']
            ie_data.setdefault(a, {}).setdefault(z, []).append(
                (r['standard_time'] or 0, r['actual_operators']))

        # 4. Checked (moved-out) allocation_item: art → zone → moved_mp
        # 版本控制 Step 4c: 外移人力改用實際人數(即時抓鎖定版)，勾選邏輯不變
        moved_data = _moved_actual_by_art_zone(conn, month)

        # 4b. ★取數改接（中樞總單 A1）：C/S/A MP 的**來源**改成 ART→所屬 Model→Model.MP。
        #     舊的「從 ie_process 算」不刪、原樣續算進 *_legacy_ie_mp（只加不改／才對得了帳）。
        mp_map = _model_mp_map(conn)

        # 5. Manual bianche fields (manager_mp, headcount)
        manual_rows = conn.execute(
            'SELECT lean, manager_mp, headcount FROM bianche_manual WHERE month=?', (month,)
        ).fetchall()
        manual_map = {r['lean']: {'manager_mp': r['manager_mp'], 'headcount': r['headcount']} for r in manual_rows}

        # 6. Compute per order
        # 裁斷(cutting)：理論(standard_time×eolr/3600) — 裁斷機公式列多半沒填實際人數
        def zone_theory(art, zones, eolr):
            d = ie_data.get(art, {})
            return round(sum(s for z in zones for (s, a) in d.get(z, [])) * eolr / 3600.0, 4)
        # 針車/成型/STF：實際人數(actual_operators)加總，NULL 當 0
        def zone_actual(art, zones):
            d = ie_data.get(art, {})
            return round(sum((a or 0) for z in zones for (s, a) in d.get(z, [])), 4)

        def zone_moved(art, zones):
            d = moved_data.get(art, {})
            return round(sum(d.get(z, 0) for z in zones), 4)

        results = []
        for ord_row in order_rows:
            lean   = ord_row['lean']
            art    = ord_row['art']
            qty    = ord_row['qty'] or 0
            eolr   = eolr_map.get(lean, 120)
            is_out = ord_row['is_outsource'] or 0
            has_ie = art in ie_data

            if has_ie:
                cut_lg   = zone_theory(art, CUTTING_ZONES, eolr)   # 裁斷維持理論
                cut_mv   = zone_moved(art, AUTO_ZONES)
                stch_lg  = zone_actual(art, STITCH_ZONES)          # Step 4b: 針車實際人數
                stch_mv  = zone_moved(art, STITCH_ZONES)
                asm_lg   = zone_actual(art, ASSEMBLY_ZONES)        # Step 4b: 成型實際人數
                asm_mv   = zone_moved(art, ASSEMBLY_ZONES)
                stf_mp   = zone_actual(art, STF_ZONES)             # Step 4b: STF 實際人數
            else:
                cut_lg = stch_lg = asm_lg = 0.0
                cut_mv = stch_mv = asm_mv = 0.0
                stf_mp = None

            # 版本控制 Step 4a: 沒鎖定版 → 舊算法欄全空（原樣保留，才對得了帳）
            has_locked = art in locked_arts
            if not has_locked:
                cut_lg = stch_lg = asm_lg = None
                cut_mv = stch_mv = asm_mv = None
                stf_mp = None

            # ★取數改接：C/S/A 的 MP 一律取自 Model（源頭欄），不再由 ie_process 推算。
            #   未掛 Model／該段未填 → None ＋ mp_missing 指名（fail-loud，不填 0 不沿用舊值）。
            mvals, mp_source, mp_missing = _model_mp_for(mp_map, art)
            cut_ie, stch_ie, asm_ie = mvals['cutting'], mvals['stitching'], mvals['assembly']

            def _act(v, mv):
                """實際 MP ＝ Model MP − 已勾選移出（衍生欄）。源頭沒有值就沒有衍生值。"""
                if v is None:
                    return None
                return round(v - (mv or 0), 4)

            if is_out:
                cut_act  = 0.0 if cut_ie is not None else None
                stch_act = 0.0 if stch_ie is not None else None
            else:
                cut_act  = _act(cut_ie, cut_mv)
                stch_act = _act(stch_ie, stch_mv)
            asm_act = _act(asm_ie, asm_mv)

            results.append({
                'lean': lean,
                'model_name': ord_row['model_name'],
                'art': art,
                'qty': qty,
                'is_outsource': is_out,
                'has_ie': has_ie,
                'has_locked': has_locked,
                'eolr': eolr,
                # ★源頭 MP（來自所屬 Model；D-25 源頭欄）
                'cutting_ie_mp':   cut_ie,
                'stitching_ie_mp': stch_ie,
                'assembly_ie_mp':  asm_ie,
                'mp_source':       mp_source,     # model / model_partial / unmounted
                'mp_missing':      mp_missing,    # fail-loud 指名缺哪一項
                'model_key':       (mp_map.get(art) or {}).get('model_key'),
                'model_id':        (mp_map.get(art) or {}).get('model_id'),
                # 舊算法（從 ie_process 推）——保留對帳用，**不再是顯示值**
                'cutting_legacy_ie_mp':   cut_lg,
                'stitching_legacy_ie_mp': stch_lg,
                'assembly_legacy_ie_mp':  asm_lg,
                # Moved out
                'cutting_moved':   cut_mv,
                'stitching_moved': stch_mv,
                'assembly_moved':  asm_mv,
                # Actual (None = no IE data)
                'cutting_mp':   cut_act,
                'stitching_mp': stch_act,
                'assembly_mp':  asm_act,
                'stf_mp':       stf_mp,
                'total_mp':     round((cut_act or 0) + (stch_act or 0) + (asm_act or 0) + (stf_mp or 0), 4),
                # Manual
                'manager_mp':  manual_map.get(lean, {}).get('manager_mp', 0),
                'headcount':   manual_map.get(lean, {}).get('headcount', 0),
            })

        def _s(r, k): return r[k] if r[k] is not None else 0
        totals = {
            'cutting':   round(sum(_s(r,'cutting_mp')   for r in results), 2),
            'stitching': round(sum(_s(r,'stitching_mp') for r in results), 2),
            'assembly':  round(sum(_s(r,'assembly_mp')  for r in results), 2),
            'stf':       round(sum(_s(r,'stf_mp')       for r in results), 2),
        }
        totals['grand'] = round(sum(totals.values()), 2)

        return {'ok': True, 'month': month, 'rows': results, 'totals': totals}
    except Exception as e:
        # GATE-1 補丁：合法月份的內部資料例外，不得外拋成 400/500。
        # 回 200 空集 + 明確狀態，前端顯示「本月無/資料異常」而非白畫面。
        import traceback; traceback.print_exc()
        return {'ok': True, 'month': month, 'rows': [],
                'totals': {'cutting': 0, 'stitching': 0, 'assembly': 0, 'stf': 0, 'grand': 0},
                'empty': True, 'warning': f'本月資料為空或無法計算（{type(e).__name__}）'}
    finally:
        conn.close()

def set_bianche_manual(lean, month, manager_mp, headcount, updated_by=''):
    conn = get_conn()
    try:
        ts = now_iso()
        old = conn.execute('SELECT manager_mp, headcount FROM bianche_manual WHERE lean=? AND month=?', (lean, month)).fetchone()
        conn.execute(
            '''INSERT INTO bianche_manual (lean, month, manager_mp, headcount, updated_by, updated_at)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(lean, month) DO UPDATE SET manager_mp=excluded.manager_mp,
               headcount=excluded.headcount, updated_by=excluded.updated_by, updated_at=excluded.updated_at''',
            (lean, month, float(manager_mp or 0), float(headcount or 0), updated_by, ts)
        )
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
            ('manual', f'{lean}:{month}', str(dict(old)) if old else '', f'manager_mp={manager_mp},hc={headcount}', updated_by, ts))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# 廠務編制 CSA (model-level) + OCS/RB/QC dept headcount + Allocation lock
# ══════════════════════════════════════════════════════════════════════════════

OCS_DAODI_GROUPS = ['贴1','贴2','贴3','贴5','贴6','贴7','贴8','贴9',
                    '贴10','贴11','贴12','贴20','贴21','贴22','贴23']

RB_GROUPS = [
    '預備組','生管','倉庫生管','出半成品','模具',
    '密練A','密練B','混A','混B','混C',
    '熱A','熱B','熱C','整理A','整理B','整理C','技術組','硫化組',
]

QC_GROUPS_MAIN = [
    'OCPT','實驗室','課部助理','協理助理','QA','樣品室QC','開發QA',
    '檢驗真皮組','檢驗副料組','收料組','底料檢驗組','EVC檢驗',
    'T2中底廠商','T3外包底料','印刷高周波QC','外包QC部件','QCRB','外包RBQC',
    '自動化中心','電腦針車QC','QC貼底課','外包QC貼底',
    'QC1','QC2','QC3','QC5','QC6','QC7','QC8','QC9','QC10','QC11','QC12','QC YH',
    'QC YH（針車鞋面）','美城QC','驗貨員','包裝員','驗貨員（專員）',
    '美興QC','JIATAI','美君','品包1組','品包2組','品包3組','掃描組','貼外箱標組','QC入庫和領料樣品室',
]

DEPT_GROUPS = {
    'OCS': [
        ('大底課', OCS_DAODI_GROUPS),
        ('組底配套', ['組底倉庫','整理組','外包組','打粗組','UV水洗組','配套組']),
        ('自動化', ['同材共裁1,2組','自動裁斷1,2組','鞋墊手工組','保全技術組','倉庫']),
        ('電腦針車', ['折邊','電腦針車','倉庫','保全技術組']),
        ('印刷', ['高周波','印刷組','配套組','網板組','印刷房','印刷開發','加工組']),
        ('設備工程', ['保全','西工']),
        ('副總室', ['副總室']),
        ('現場技轉/KTHT', ['現場技轉/KTHT']),
    ],
    'RB': [('RB', RB_GROUPS)],
    'QC': [
        ('QC', QC_GROUPS_MAIN),
        ('設備工程', ['保全','西工','副總室','現場技轉']),
    ],
}


# ── 編制表 72 格第一批(工單_20261017_編制表72格分批修正;M2 v3 `b §④~§⑦`、`§⑪`、`b §①`)──
# 單位 = v3 的單位明細分頁。④大底課那一頁同時含「大底課」與「組底配套」兩段(N10 =SUM 16 格,含 M62 組底倉庫、M67 配套組)。
OCS_UNIT_SECTIONS = [
    ('大底課', ['大底課', '組底配套']),      # v3 b §④大底課
    ('自動化', ['自動化']),                  # v3 b §⑤自動化
    ('電腦針車', ['電腦針車']),              # v3 b §⑥電腦針車
    ('印刷高周波', ['印刷']),                # v3 b §⑦印刷高周波
    ('設備工程', ['設備工程']),              # v3 b §⑪設備工程
]
# v3 b §①區塊A D12~D14:直工-本月 = 該單位小計 N10 − 點名的組(逐格照 xlsx 公式)
UNIT_DIRECT_FORMULA = {
    '大底課': [('組底配套', '組底倉庫'), ('組底配套', '配套組')],    # D12 ='④大底課'!N10-M62-M67
    '自動化': [('自動化', '保全技術組'), ('自動化', '倉庫')],        # D13 ='⑤自動化'!N10-M13-M14
    '電腦針車': [('電腦針車', '倉庫'), ('電腦針車', '保全技術組')],  # D14 ='⑥電腦針車'!N10-M12-M13
}


def _dept_group_keys(dept):
    """儲存鍵:組名在本分頁只出現一次 → 照舊用組名;同名出現在多個單位 → 用「單位／組名」各自存
    (第一批第 1 條:保全技術組 / 倉庫 / 配套組 原本跨單位共用同一個值,總數重複計算)。重名清單由 DEPT_GROUPS 自動算,不寫死。"""
    from collections import Counter
    cnt = Counter(g for _, gs in DEPT_GROUPS.get(dept, []) for g in gs)
    to_key, from_key = {}, {}
    for sec, gs in DEPT_GROUPS.get(dept, []):
        for g in gs:
            k = g if cnt[g] == 1 else '%s／%s' % (sec, g)
            to_key[(sec, g)] = k
            from_key[k] = (sec, g)
    return to_key, from_key


class BiancheSchemaError(RuntimeError):
    """編制表所需的表不存在。刻意獨立成一類，讓呼叫端能明確回報「缺表」而不是含糊的 Exception。"""


_BIANCHE_TABLES = ('bianche_model_manual', 'bianche_dept_hc', 'bianche_lean_hc', 'alloc_lock')


def _ensure_bianche_ext(conn):
    """要求編制表相關的表存在；缺表＝大聲失敗，**絕不自己補建**（坑2-3）。

    ★這支原本是 CREATE TABLE IF NOT EXISTS ×4，為什麼改掉：
      指到一份缺表的 DB 時，舊寫法會安靜地補出四張空表，於是編制表查出 0 筆、
      頁面顯示 0 人——看起來像「這個月還沒填」，實際上是「你連到了錯的 DB」。
      實測（2026-07-16）：把真庫的 bianche_* 刪掉再呼叫 get_bianche_lean_hcs('6.2026')，
      舊寫法回 {"ok": true, "lean_hc": {}} ——完全正常的成功回應，數字是錯的，沒有任何訊號。
      廠務編制表回 0 人是會被當成「資料還沒進來」的，不會有人去查 DB 對不對。
      安靜的錯比大聲的錯危險得多，所以這裡寧可整頁報錯。

    ★建表的責任移到哪：migrate.py M013（單一真相來源）。
      建庫 → init_db 呼叫 apply_all 建齊；既有庫 → 人工跑 migrate.py 升級。
      執行期只「要求」不「建立」——執行期建表正是兩條血脈的來源：
      守門的期望 schema 不知道這些表，執行期卻偷偷把它們生出來。
    """
    missing = []
    for t in _BIANCHE_TABLES:
        r = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)
        ).fetchone()
        if not r:
            missing.append(t)
    if missing:
        raise BiancheSchemaError(
            '編制表所需的表不存在：%s。這通常代表連到了錯的 DB，或這份 DB 尚未升級。'
            '請確認 ATLAS_DB 指向正確的正式庫，或執行 python flask_backend/migrate.py 升級。'
            % ', '.join(missing)
        )


def get_bianche_lean_hcs(month):
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        rows = conn.execute('SELECT lean, headcount FROM bianche_lean_hc WHERE month=?', (month,)).fetchall()
        return {'ok': True, 'lean_hc': {r['lean']: r['headcount'] for r in rows}}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def set_bianche_lean_hc(lean, month, headcount):
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        old = conn.execute('SELECT headcount FROM bianche_lean_hc WHERE lean=? AND month=?', (lean, month)).fetchone()
        ts_now = now_iso()
        conn.execute(
            'INSERT INTO bianche_lean_hc (lean,month,headcount,updated_at) VALUES(?,?,?,?) '
            'ON CONFLICT(lean,month) DO UPDATE SET headcount=excluded.headcount, updated_at=excluded.updated_at',
            (lean, month, float(headcount or 0), ts_now)
        )
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
            ('lean_hc', f'{lean}:{month}', str(old['headcount'] if old else ''), str(headcount), '', ts_now))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_bianche_csa_data(month='2026-06'):
    """CSA tab: per LEAN per model_name, multiple ARTs merged."""
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        eolr_map = {r['lean']: r['eolr'] for r in conn.execute(
            'SELECT lean, eolr FROM lean_eolr_settings WHERE month=?', (month,)).fetchall()}

        # ★取數鍵＝Model（中樞令 2026-07-24）：與畫面（get_bianzhi_detail）**共用同一份合併鍵**。
        #   不共用的話，匯出的 xlsx 會用另一套規則合併 → 螢幕與檔案兩個版本的真相，
        #   而且沒有人會發現是哪一份錯（D-42 的形狀）。
        order_seq, groups, name_groups = model_merge_groups(conn)

        # IE data per art
        ie_data = {}
        for r in conn.execute(
            '''SELECT oa.art, ip.zone, ip.standard_time FROM ie_process ip
               JOIN ob_articles oa ON oa.header_id=ip.header_id
               WHERE (ip.flag IS NULL OR ip.flag!='deleted') AND ip.standard_time>0
                 AND ''' + _eff_stage_clause('ip') + '''  '''):
            a, z = r['art'], r['zone']
            ie_data.setdefault(a, {}).setdefault(z, []).append(r['standard_time'] or 0)

        # Moved out per art+zone
        moved_data = {}
        for r in conn.execute(
            '''SELECT art, zone, SUM(theory_mp) AS moved FROM allocation_item
               WHERE is_checked=1 AND month=? GROUP BY art, zone''', (month,)):
            moved_data.setdefault(r['art'], {})[r['zone']] = r['moved'] or 0

        # ★取數改接（中樞總單 A1）：C/S/A MP 來源改成 ART→所屬 Model→Model.MP。
        mp_map = _model_mp_map(conn)
        row_eolr = _row_ie_eolr_map(conn, month)      # 第三批第 10 條:與畫面同一份每列 IE EOLR
        _ie_cache = {}

        # Manual per-model
        manual_map = {}
        for r in conn.execute(
            'SELECT lean, model_name, manager_mp, headcount FROM bianche_model_manual WHERE month=?', (month,)):
            manual_map[(r['lean'], r['model_name'])] = {'manager_mp': r['manager_mp'] or 0, 'headcount': r['headcount'] or 0}

        results = []
        for gk in order_seq:
            g = groups[gk]
            lean = g['lean']
            model = (sorted(g['ds04_names'])[0] if g['ds04_names'] else g['model_display'])
            arts = g['arts']
            qty = g['qty']
            is_out = g['is_out']
            eolr = eolr_map.get(lean, 120)
            first_art = next((a for a in arts if a in ie_data), None)
            has_ie = first_art is not None

            def _mv(zones): return round(sum(moved_data.get(a, {}).get(z, 0) for a in arts for z in zones), 4)
            if has_ie:
                d = ie_data[first_art]
                def _lg(zones): return round(sum(sum(d.get(z, [])) for z in zones) * eolr / 3600.0, 4)
                cut_lg  = _lg(CUTTING_ZONES);  cut_mv  = _mv(AUTO_ZONES)
                stch_lg = _lg(STITCH_ZONES);   stch_mv = _mv(STITCH_ZONES)
                asm_lg  = _lg(ASSEMBLY_ZONES); asm_mv  = _mv(ASSEMBLY_ZONES)
            else:
                cut_lg = stch_lg = asm_lg = None
                cut_mv = _mv(AUTO_ZONES); stch_mv = _mv(STITCH_ZONES); asm_mv = _mv(ASSEMBLY_ZONES)

            # ★取數改接：MP 取自群內 ART 所屬的 Model。同 Model 全 ART 共用同一組 MP，
            #   故群內任一掛到 Model 的 ART 都該給出相同的值——**給不出相同的就是碰撞**，
            #   標 mp_conflict 讓它現形（靜默取第一個＝把不同儲存鍵壓成一列，紅線②的形狀）。
            seen_mp, mp_source, mp_missing = {}, 'unmounted', ['ART 未掛 Model']
            for a in arts:
                v, src, miss = _model_mp_for(mp_map, a)
                if src != 'unmounted':
                    seen_mp[(v['cutting'], v['stitching'], v['assembly'])] = (v, src, miss)
            mp_conflict = len(seen_mp) > 1
            if seen_mp:
                mvals, mp_source, mp_missing = list(seen_mp.values())[0]
            else:
                mvals = {'cutting': None, 'stitching': None, 'assembly': None}
            if mp_conflict:
                mp_missing = list(mp_missing) + [
                    '同群 %d 個 ART 的 Model MP 不一致（合併鍵與 Model 歸屬不一致）' % len(seen_mp)]
            # ★第三批第 10 條:匯出與畫面同一套取數(D-42)—— IE 該列 IE EOLR 版的 MP;Model 原值續放 *_model_legacy
            cut_ml, stch_ml, asm_ml = mvals['cutting'], mvals['stitching'], mvals['assembly']
            rim = row_ie_mp(g, row_eolr, _ie_cache)
            cut_ie, stch_ie, asm_ie = rim['mp']['cutting'], rim['mp']['stitching'], rim['mp']['assembly']
            if rim['ie_eolr_missing']:
                mp_source, mp_missing = 'ie_eolr_missing', [rim['ie_eolr_missing']]

            def _act2(v, mv):
                return None if v is None else round(v - (mv or 0), 4)
            cut_act  = (0.0 if cut_ie is not None else None) if is_out else _act2(cut_ie, cut_mv)
            stch_act = (0.0 if stch_ie is not None else None) if is_out else _act2(stch_ie, stch_mv)
            asm_act  = _act2(asm_ie, asm_mv)

            # 手填值同畫面的規矩：分列後同名多列 → 不沿用（不猜、不複製）
            solo = [nm for nm in (g['ds04_names'] or {model})
                    if len(name_groups.get((lean, nm), [])) == 1]
            m = manual_map.get((lean, solo[0]), {}) if solo else {}
            results.append({
                'lean': lean, 'model_name': model, 'arts': ','.join(arts),
                'model_key': g['model_key'], 'model_id': g['model_id'],
                'unclassified': g['unclassified'], 'merge_note': g['note'],
                'manual_ambiguous': bool(g['ds04_names']) and not solo,
                'qty': qty, 'is_outsource': is_out, 'has_ie': has_ie, 'eolr': eolr, 'ie_eolr': rim['ie_eolr'],
                'cutting_model_legacy': cut_ml, 'stitching_model_legacy': stch_ml, 'assembly_model_legacy': asm_ml,
                'cutting_ie_mp': cut_ie, 'cutting_moved': cut_mv, 'cutting_mp': cut_act,
                'stitching_ie_mp': stch_ie, 'stitching_moved': stch_mv, 'stitching_mp': stch_act,
                'assembly_ie_mp': asm_ie, 'assembly_moved': asm_mv, 'assembly_mp': asm_act,
                'mp_source': mp_source, 'mp_missing': mp_missing, 'mp_conflict': mp_conflict,
                'cutting_legacy_ie_mp': cut_lg,
                'stitching_legacy_ie_mp': stch_lg,
                'assembly_legacy_ie_mp': asm_lg,
                'manager_mp': m.get('manager_mp', 0),
            })
        lean_hc = {r['lean']: r['headcount'] for r in conn.execute(
            'SELECT lean, headcount FROM bianche_lean_hc WHERE month=?', (month,)).fetchall()}
        return {'ok': True, 'month': month, 'rows': results, 'lean_hc': lean_hc}
    except Exception as e:
        import traceback; return {'ok': False, 'error': str(e), 'trace': traceback.format_exc()}
    finally:
        conn.close()


def set_bianche_model_manual(lean, model_name, month, manager_mp=None, headcount=None, updated_by=''):
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        ex = conn.execute(
            'SELECT manager_mp, headcount FROM bianche_model_manual WHERE lean=? AND model_name=? AND month=?',
            (lean, model_name, month)).fetchone()
        mgr = float(manager_mp) if manager_mp is not None else (float(ex['manager_mp']) if ex else 0)
        hc  = float(headcount)  if headcount  is not None else (float(ex['headcount'])  if ex else 0)
        ts_now = now_iso()
        conn.execute(
            '''INSERT INTO bianche_model_manual (lean,model_name,month,manager_mp,headcount,updated_by,updated_at)
               VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(lean,model_name,month) DO UPDATE SET
               manager_mp=excluded.manager_mp,headcount=excluded.headcount,
               updated_by=excluded.updated_by,updated_at=excluded.updated_at''',
            (lean, model_name, month, mgr, hc, updated_by, ts_now))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
            ('model_manual', f'{lean}:{model_name}:{month}', str(dict(ex)) if ex else '', f'mgr={mgr},hc={hc}', updated_by, ts_now))
        conn.commit(); return {'ok': True}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def set_bianzhi_group_manual(lean, group_key, month, manager_mp=None, headcount=None, updated_by='',
                             clear_manager_mp=False, clear_headcount=False, last_actual=None, clear_last_actual=False):
    """寫編製表手填值——**以合併群鍵為鍵**（M023；中樞令 2026-07-24 取數鍵＝Model）。

    ★為什麼不再用鞋型名當鍵：一個鞋名會依 Model 分成多列，用名字存會讓兩列互相覆蓋，
      而畫面上兩列的數字都「看起來正常」——這正是 D-25 要防的形狀（分不出誰改的）。
    ★舊表 `bianche_model_manual` **不動**（R2 只加不改）：留著對帳、也回得去。
    """
    if not (group_key or '').strip():
        return {'ok': False, 'error': 'group_key 必填（它是這一列的身分）'}
    conn = get_conn()
    try:
        _has_la = 'last_actual' in {c[1] for c in conn.execute('PRAGMA table_info(bianzhi_group_manual)')}
        ex = conn.execute('SELECT manager_mp, headcount%s FROM bianzhi_group_manual '
                          'WHERE lean=? AND group_key=? AND month=?' % (', last_actual' if _has_la else ''),
                          (lean, group_key, month)).fetchone()
        # 編制表第二批第 0 條:空白 = 未填 → 存 NULL,不得存成 0(clear_* 是「這一格被清空」,None 仍是「這次沒送這一格」)
        _keep = lambda col: (None if (not ex or ex[col] is None) else float(ex[col]))
        mgr = None if clear_manager_mp else (float(manager_mp) if manager_mp is not None else _keep('manager_mp'))
        hc = None if clear_headcount else (float(headcount) if headcount is not None else _keep('headcount'))
        # 第三批第 11 條(v3 b §② O 欄「上月實際人數」,手填):沒套 M064 的庫送了這格 → 照實回失敗,不安靜吞掉
        if (last_actual is not None or clear_last_actual) and not _has_la:
            return {'ok': False, 'error': '這份 DB 尚未套 M064(上月實際欄)'}
        la = (None if clear_last_actual else (float(last_actual) if last_actual is not None else _keep('last_actual'))) if _has_la else None
        if ex is None and mgr is None and hc is None and la is None:
            # 第二批第 0 條(Z3):游標經過空白格就離開(沒打字)→ 庫裡不得多出任何一筆(第一批 L3 回歸抓到上月實際格會多寫一筆全空列)
            return {'ok': True, 'noop': True, 'lean': lean, 'group_key': group_key}
        ts = now_iso()
        conn.execute(
            '''INSERT INTO bianzhi_group_manual (lean,group_key,month,manager_mp,headcount,updated_by,updated_at)
               VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(lean,group_key,month) DO UPDATE SET
               manager_mp=excluded.manager_mp, headcount=excluded.headcount,
               updated_by=excluded.updated_by, updated_at=excluded.updated_at''',
            (lean, group_key, month, mgr, hc, updated_by, ts))
        if _has_la:
            conn.execute('UPDATE bianzhi_group_manual SET last_actual=? WHERE lean=? AND group_key=? AND month=?',
                         (la, lean, group_key, month))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at)'
            ' VALUES (?,?,?,?,?,?)',
            ('bianzhi_group_manual', f'{lean}:{group_key}:{month}',
             str(dict(ex)) if ex else '', f'mgr={mgr},hc={hc},last_actual={la}', updated_by, ts))
        conn.commit()
        return {'ok': True, 'lean': lean, 'group_key': group_key, 'manager_mp': mgr, 'headcount': hc, 'last_actual': la}
    except sqlite3.Error as e:
        conn.rollback()
        return {'ok': False, 'error': '寫入失敗（這份 DB 可能尚未套 M023）：%s' % e}
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_bianche_dept(dept, month):
    """OCS/RB/QC: groups with last_month and this_month headcounts."""
    if dept not in DEPT_GROUPS:
        return {'ok': False, 'error': f'unknown dept: {dept}'}
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        y, m = int(month[:4]), int(month[5:7])
        m -= 1
        if m == 0: m = 12; y -= 1
        prev = f'{y:04d}-{m:02d}'

        curr_map = {r['group_name']: {'hc': r['headcount'], 'shoe': r['shoe_detail'] or ''} for r in conn.execute(
            'SELECT group_name, shoe_detail, headcount FROM bianche_dept_hc WHERE dept=? AND month=?', (dept, month))}
        prev_map = {r['group_name']: r['headcount'] for r in conn.execute(
            'SELECT group_name, headcount FROM bianche_dept_hc WHERE dept=? AND month=?', (dept, prev))}

        to_key, _ = _dept_group_keys(dept)
        sections = []
        for section_name, groups in DEPT_GROUPS[dept]:
            gl = []
            for g in groups:
                k = to_key[(section_name, g)]
                # 重名組改用「單位／組名」存;新鍵還沒有值時才讀舊的共用那一筆(舊資料不刪、畫面現值不變)
                cm = curr_map.get(k) if k in curr_map else curr_map.get(g, {})
                prev_hc = prev_map.get(k) if k in prev_map else prev_map.get(g)
                curr_hc = (cm or {}).get('hc')
                # 編制表第二批第 0 條(v3 各分頁 A4「手填格空著的就是空著」):本月沒填就是未填(None),
                #   不再拿上月的值或 0 頂替 —— 原寫法 `curr if not None else (prev if not None else 0)` 保留在此註記供對照
                this_hc = curr_hc
                gl.append({'group': g, 'key': k, 'shoe_detail': (cm or {}).get('shoe', ''),
                           'last_month_hc': prev_hc, 'this_month_hc': this_hc})
            sections.append({'section': section_name, 'groups': gl})
        # 第一批第 4 條:各單位小計 —— N10 直工小計 = 該單位各列本月加總、P10 上月小計 = 各列上月加總(v3 b §④~§⑦、§⑪;RB/QC 各段)
        sec_map = {s['section']: s for s in sections}
        unit_defs = OCS_UNIT_SECTIONS if dept == 'OCS' else [(s, [s]) for s, _ in DEPT_GROUPS[dept]]
        unit_subtotals = []
        for unit, secs in unit_defs:
            rows = [g for s in secs if s in sec_map for g in sec_map[s]['groups']]
            unit_subtotals.append({'unit': unit, 'sections': secs, 'last_section': secs[-1],
                                   'direct_subtotal': round(sum(float(g['this_month_hc'] or 0) for g in rows), 1),
                                   'last_month_subtotal': round(sum(float(g['last_month_hc'] or 0) for g in rows), 1),
                                   'n_rows': len(rows)})
        return {'ok': True, 'dept': dept, 'month': month, 'sections': sections, 'unit_subtotals': unit_subtotals}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def set_bianche_dept_hc(dept, group_name, month, headcount, shoe_detail='', updated_by='', section=None):
    if dept not in DEPT_GROUPS:
        return {'ok': False, 'error': f'unknown dept: {dept}'}
    # 第一批第 1 條:存檔鍵帶單位。畫面送 section + 組名;匯入送儲存鍵(get_bianche_dept 回的 key)。
    #   同名出現在多個單位、又沒指明單位 → 回錯(不得默默寫進共用的那一格)
    to_key, from_key = _dept_group_keys(dept)
    if section:
        if (section, group_name) not in to_key:
            return {'ok': False, 'error': '本部門沒有「%s」單位下的「%s」組' % (section, group_name)}
        group_name = to_key[(section, group_name)]
    elif group_name not in from_key:
        return {'ok': False, 'error': '「%s」不是本部門的組名,或同名出現在多個單位:請指明是哪個單位' % group_name}
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        old_hc = conn.execute('SELECT headcount FROM bianche_dept_hc WHERE dept=? AND group_name=? AND month=?', (dept, group_name, month)).fetchone()
        ts_now = now_iso()
        if headcount is None or (isinstance(headcount, str) and not headcount.strip()):
            # 編制表第二批第 0 條:空白 = 未填 → 清掉那一格(不存 0);變更紀錄照記
            conn.execute('DELETE FROM bianche_dept_hc WHERE dept=? AND group_name=? AND month=?', (dept, group_name, month))
            conn.execute(
                'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
                ('dept_hc', f'{dept}:{group_name}:{month}', str(old_hc['headcount'] if old_hc else ''), '', updated_by, ts_now))
            conn.commit()
            return {'ok': True, 'cleared': True}
        conn.execute(
            '''INSERT INTO bianche_dept_hc (dept,group_name,shoe_detail,month,headcount,updated_by,updated_at)
               VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(dept,group_name,month) DO UPDATE SET
               shoe_detail=excluded.shoe_detail,headcount=excluded.headcount,
               updated_by=excluded.updated_by,updated_at=excluded.updated_at''',
            (dept, group_name, shoe_detail or '', month, float(headcount), updated_by, ts_now))
        conn.execute(
            'INSERT INTO bianche_edit_log (target_type,target_key,old_value,new_value,user_name,created_at) VALUES (?,?,?,?,?,?)',
            ('dept_hc', f'{dept}:{group_name}:{month}', str(old_hc['headcount'] if old_hc else ''), str(headcount), updated_by, ts_now))
        conn.commit(); return {'ok': True}
    except Exception as e:
        conn.rollback(); return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def alloc_fix_default_checked(month):
    """One-time: set all non-裁斷機 items for month to is_checked=1 (moved out by default)."""
    conn = get_conn()
    try:
        _ensure_alloc_tables(conn)
        n = conn.execute(
            "UPDATE allocation_item SET is_checked=1 WHERE month=? AND zone != '裁斷機'",
            (month,)
        ).rowcount
        conn.commit()
        return {'ok': True, 'updated': n}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def alloc_get_lock(month):
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        r = conn.execute('SELECT locked_at, locked_by FROM alloc_lock WHERE month=?', (month,)).fetchone()
        return {'ok': True, 'locked': bool(r), 'locked_at': r['locked_at'] if r else None, 'locked_by': r['locked_by'] if r else None}
    except Exception as e:
        # 本函式原本只有 try/finally，沒有 except——在 _ensure_bianche_ext 還是
        # 「靜默建表」的年代不會出事。改成缺表即 raise 之後，這裡會讓例外直接往上竄成
        # 500 traceback（同批其餘 11 個呼叫點都有接，只有這支漏了）。
        # 與其他呼叫點一致：回 ok:False，把原因講清楚。
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def alloc_lock_month(month, locked_by=''):
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        ts = now_iso()
        conn.execute('INSERT OR REPLACE INTO alloc_lock (month,locked_at,locked_by) VALUES(?,?,?)', (month, ts, locked_by))
        conn.commit(); return {'ok': True, 'locked_at': ts}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def alloc_unlock_month(month):
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        conn.execute('DELETE FROM alloc_lock WHERE month=?', (month,))
        conn.commit(); return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_bianche_export_data(month):
    """Collect all 4 tabs for xlsx export."""
    csa = get_bianche_csa_data(month)
    ocs = get_bianche_dept('OCS', month)
    rb  = get_bianche_dept('RB',  month)
    qc  = get_bianche_dept('QC',  month)
    return {'ok': True, 'month': month, 'csa': csa, 'ocs': ocs, 'rb': rb, 'qc': qc}


# ── 廠務組織編制表 (bianzhi) — 上半總表 + 下半CSA明細 ─────────────────────────────

BIANZHI_UNITS = ['CSA','大底課','自動化','電腦針車','品包','C2B合計','品管','RB','印刷高周波','設備工程部','副總室','現場技轉/KTHT']

BIANZHI_MONTHLY_KEYS = [
    'total_qty',       # 本月進度表總量 (calculated)
    'avg_lc',          # 本月平均LC (manual)
    'direct_planned',  # 本月預計直工數 (= C2B合計直工本月)
    'working_hours',   # 本月平均上班時數 (manual)
    'total_manhours',  # 預計總工時 (= direct_planned * working_hours)
    'external_hours',  # 本月預計發外工時 (manual)
    'deduct_hours',    # 本月預計扣減工時 (manual)
    'planned_eff',     # 本月預計效率 (calculated)
    'target80_direct', # 達80%效率需直工數 (calculated)
    'actual_direct',   # 本月實際直工數 (manual)
    'actual_eff',      # 本月實際效率 (calculated)
]

def _ensure_bianzhi_ext(conn):
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS bianzhi_unit_manual (
        month   TEXT NOT NULL,
        unit    TEXT NOT NULL,
        field   TEXT NOT NULL,
        value   REAL DEFAULT 0,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (month, unit, field)
    );
    CREATE TABLE IF NOT EXISTS bianzhi_monthly_manual (
        month   TEXT NOT NULL,
        key     TEXT NOT NULL,
        value   REAL DEFAULT 0,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (month, key)
    );
    ''')
    conn.commit()


def _lean_major(lean):
    """Extract major LEAN number from lean name ('1A'→'1', '3A1'→'3', '11B2'→'11')."""
    import re
    m = re.match(r'^(\d+)', str(lean or ''))
    return m.group(1) if m else ''


def get_bianzhi_detail(month):
    """CSA LEAN detail: per lean, per model_name row with calculated + manual values."""
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        _ensure_bianzhi_ext(conn)

        eolr_map = {r['lean']: r['eolr'] for r in conn.execute(
            'SELECT lean, eolr FROM lean_eolr_settings WHERE month=?', (month,)).fetchall()}

        # DS-04 orders —— ★取數鍵改 **Model**（中樞令 2026-07-24）：合併鍵見 model_merge_groups。
        #   ★舊行為（GROUP BY lean, model_name）在真形狀庫上把 434 個 (lean,ART) 併成 137 列，
        #     其中 88 個鞋名對到多個 Model（實得：ds02_fob 251 鞋名 → 682 個 Model）——
        #     也就是**不同 Model 的訂單量被加在同一列並共用一份 IE 人力**，而且是安靜地。

        # 版本控制 Step 4a: 編制表只讀「鎖定版」的 IE（沒鎖定版→該 art 無數據）
        # Step 4b: 一併抓 actual_operators（針車/成型改用實際人數）
        ie_data = {}          # art → zone → [(std, act)]
        art_has_actual = {}   # art → 主線(針車+成型) 有沒有填實際人數
        for r in conn.execute(
            '''SELECT oa.art, ip.zone, ip.standard_time, ip.actual_operators FROM ie_process ip
               JOIN ob_articles oa ON oa.header_id=ip.header_id
               WHERE (ip.flag IS NULL OR ip.flag!='deleted')
                 AND (ip.standard_time>0 OR ip.actual_operators>0)
                 AND ''' + _locked_stage_clause('ip') + '''  '''):
            ie_data.setdefault(r['art'], {}).setdefault(r['zone'], []).append(
                (r['standard_time'] or 0, r['actual_operators']))
            if r['actual_operators'] is not None and (r['zone'] in STITCH_ZONES or r['zone'] in ASSEMBLY_ZONES):
                art_has_actual[r['art']] = True
        locked_arts = _locked_arts(conn)   # 有鎖定版的 art（供 has_locked 判斷）

        # Allocation moved per art+zone type
        # 版本控制 Step 4c: 外移人力改用實際人數(即時抓鎖定版)，勾選(is_checked)邏輯不變
        moved_p = {}  # P: same-cut / auto / fold — stays in CSA as ext
        moved_q = {}  # Q: computer stitching
        moved_r = {}  # R: sole attachment / 大底課
        moved_av = _moved_actual_by_art_zone(conn, month)
        for a, zmap in moved_av.items():
          for z, mp in zmap.items():
            z = z or ''
            # ★往來 029 第四項(C-1568):下面這一段【已被 Jim 2026-10-24「電腦針車」取代】—— 原文不刪,改走 _moved_bucket():
            # # P: cutting moved (auto zones in allocation)
            # if z in AUTO_ZONES or z in {'同材共裁', '折邊', '自動化'}:
            #     moved_p[a] = moved_p.get(a, 0) + mp
            # # Q: computer stitching
            # elif z in {'電腦針車', 'CNC', '电脑针车', '折边'}:
            #     moved_q[a] = moved_q.get(a, 0) + mp
            # # R: sole / 大底
            # elif z in {'成型', '貼底', '大底課'}:
            #     moved_r[a] = moved_r.get(a, 0) + mp
            b = _moved_bucket(z)
            if b == 'P':
                moved_p[a] = moved_p.get(a, 0) + mp
            elif b == 'Q':
                moved_q[a] = moved_q.get(a, 0) + mp
            elif b == 'R':
                moved_r[a] = moved_r.get(a, 0) + mp

        # Manual bianzhi（+ Task BZ：协理给 K 欄，手工，存 manager_mp）
        # ★兩層來源（中樞令 2026-07-24 取數鍵改 Model 之後）：
        #   ① **新表 bianzhi_group_manual**：鍵＝(lean, 合併群鍵, month) —— 這是唯一正確的鍵，
        #      因為鞋型名已不是鍵（同名會依 Model 分成多列）。往後所有寫入都走這裡。
        #   ② 舊表 bianche_model_manual：鍵＝(lean, 鞋型名, month) —— **只讀不寫**，且只在
        #      「該鞋名分列後仍只有一列」時沿用（多列時無從判斷屬於哪一列 → 不猜、留空）。
        #   舊表原地保留（R2 只加不改：才有東西對帳、也回得去）。
        manual_map = {}; xie_map = {}
        for r in conn.execute(
            'SELECT lean, model_name, headcount, manager_mp FROM bianche_model_manual WHERE month=?', (month,)):
            manual_map[(r['lean'], r['model_name'])] = r['headcount'] or 0
            xie_map[(r['lean'], r['model_name'])] = r['manager_mp'] or 0
        #   ③ **A2 之後多一層**：合併鍵拿掉 FOB → 群鍵字串由 `M:<model_key>|csa:c/s/a`
        #      改成 `M:<model_key>|out:0|1`。舊格式落格的手填值**用新鍵查不到**，
        #      若不管它就是**安靜地把人填過的編制人數弄丟**（畫面看起來只是「還沒填」）。
        #      沿用既有那套精神（同名多列時不猜）：只有「該 (lean, Model) 舊值唯一、
        #      且新鍵下也只剩一列」時才沿用，否則留空並標 `manual_ambiguous` 要求重填。
        gmanual, gmanual_legacy = {}, {}
        last_actual_map = {}    # 第三批第 11 條:上月實際(v3 b §② O 欄),手填
        try:
            if 'last_actual' in {c[1] for c in conn.execute('PRAGMA table_info(bianzhi_group_manual)')}:
                last_actual_map = {(r['lean'], r['group_key']): r['last_actual'] for r in conn.execute(
                    'SELECT lean, group_key, last_actual FROM bianzhi_group_manual WHERE month=?', (month,))}
            for r in conn.execute('SELECT lean, group_key, headcount, manager_mp '
                                  'FROM bianzhi_group_manual WHERE month=?', (month,)):
                gmanual[(r['lean'], r['group_key'])] = (r['headcount'], r['manager_mp'])
                gk = r['group_key'] or ''
                if gk.startswith('M:') and '|csa:' in gk:      # ← A2 之前的舊格式
                    gmanual_legacy.setdefault((r['lean'], gk.split('|csa:')[0][2:]), []).append(
                        (r['headcount'], r['manager_mp']))
        except sqlite3.Error:
            gmanual, gmanual_legacy = {}, {}   # 舊庫尚未套 M023 → 退回只讀舊表（行為＝改造前，不會靜默丟值）

        # ── 合併鍵（中樞令②③）：唯一實作在 model_merge_groups，畫面與匯出共用 ──────
        # 舊手填值（bianche_model_manual）以 (lean, 鞋型名) 為鍵。分列之後一個鞋名可能對到多列
        # → **不猜**：只有「該 (lean,鞋名) 只剩一列」時才沿用舊值，否則留空並標示需重填。
        # ★為什麼不平均分、不複製到每一列：手填的編制人數是**一個決定**，不是可分割的量。
        #   複製到三列會憑空多出兩份人力，而且看起來完全正常。
        order_seq, groups, name_groups = model_merge_groups(conn)

        # A2 舊群鍵沿用的守衛：同一 (lean, Model) 在新鍵下有幾列（>1 就不敢沿用舊值）。
        model_rows = {}
        for _gk in order_seq:
            _g = groups[_gk]
            if _g['model_key']:
                _mk = (_g['lean'], _g['model_key'])
                model_rows[_mk] = model_rows.get(_mk, 0) + 1

        # ★取數改接（中樞總單 A1）：C/S/A 三欄的來源改成 ART→所屬 Model→Model.MP。
        #   舊的「從 ie_process 推」不刪、原樣續算進 *_legacy（只加不改／才對得了帳）。
        mp_map = _model_mp_map(conn)
        # ★第三批第 10、11 條:每列 IE EOLR(手動切換值;沒有 = 預設)與 IE 該 EOLR 版 MP 的快取
        row_eolr = _row_ie_eolr_map(conn, month)
        _ie_cache = {}
        moved_av_arts = set(moved_av)      # 本月有被勾走(is_checked=1)的 ART

        # Build lean → model rows
        lean_map = {}
        for gk in order_seq:
            g = groups[gk]
            lean = g['lean']
            arts = g['arts']
            qty = g['qty']
            is_out = g['is_out']
            model = (sorted(g['ds04_names'])[0] if g['ds04_names'] else g['model_display'])
            eolr = eolr_map.get(lean, 120)
            first_art = next((a for a in arts if a in ie_data), None)
            has_ie = first_art is not None

            if has_ie:
                d = ie_data[first_art]
                # 裁斷：理論(公式基準)；針車/成型：實際人數(actual_operators)加總，NULL 當 0
                def _theory(zones): return round(sum(s for z in zones for (s, a) in d.get(z, [])) * eolr / 3600.0, 1)
                def _actual(zones): return round(sum((a or 0) for z in zones for (s, a) in d.get(z, [])), 1)
                cut_lg = 0.0 if is_out else _theory(CUTTING_ZONES)
                stch_lg = 0.0 if is_out else _actual(STITCH_ZONES)   # Step 4b: 針車實際人數
                asm_lg  = _actual(ASSEMBLY_ZONES)                    # Step 4b: 成型實際人數
            else:
                cut_lg = stch_lg = asm_lg = None

            # ★取數改接：C/S/A 一律取自所屬 Model（源頭欄）。同群任一掛到 Model 的 ART
            #   都該給出同一組 MP——給不出同一組就是碰撞，標 mp_conflict 讓它現形。
            seen_mp, mp_source, mp_missing = {}, 'unmounted', ['ART 未掛 Model']
            for a in arts:
                v, src, miss = _model_mp_for(mp_map, a)
                if src != 'unmounted':
                    seen_mp[(v['cutting'], v['stitching'], v['assembly'])] = (v, src, miss)
            mp_conflict = len(seen_mp) > 1
            if seen_mp:
                mvals, mp_source, mp_missing = list(seen_mp.values())[0]
            else:
                mvals = {'cutting': None, 'stitching': None, 'assembly': None}
            if mp_conflict:
                mp_missing = list(mp_missing) + [
                    '同群 %d 個 ART 的 Model MP 不一致（合併鍵與 Model 歸屬不一致）' % len(seen_mp)]
            # ★第三批第 10 條(v3 e1 條 2、e2 §四):C/S/A 改取 IE 該 Model「該列 IE EOLR 版」算好的 MP;
            #   原本讀的是 /models 上不分 EOLR 的 Model MP —— 只加不改,原值續放在 *_model_legacy 對帳。
            cut_ml, stch_ml, asm_ml = mvals['cutting'], mvals['stitching'], mvals['assembly']
            rim = row_ie_mp(g, row_eolr, _ie_cache)
            cut, stch, asm = rim['mp']['cutting'], rim['mp']['stitching'], rim['mp']['assembly']
            mp_source = 'ie_eolr' if not rim['ie_eolr_missing'] else 'ie_eolr_missing'
            mp_missing = ([rim['ie_eolr_missing']] if rim['ie_eolr_missing'] else
                          ['IE %d 版 %s 段沒有資料' % (rim['ie_eolr'], zh) for zh, v in (('裁斷', cut), ('針車', stch), ('成型', asm)) if v is None])
            # 外包 upper：裁斷/針車不在本廠算（沿用既有口徑），但沒有源頭值就還是沒有值。
            if is_out:
                cut = 0.0 if cut is not None else None
                stch = 0.0 if stch is not None else None

            # Task BZ：K 欄 协理给（手工，默認0）；合計 L = SUM(H:K) = 裁斷+針車+成型+协理给
            # ★鍵的優先序：新表（群鍵）＞ 舊表（鞋名，且僅在分列後仍只有一列時）＞ 無。
            gm = gmanual.get((lean, g['group_key']))
            # A2：新鍵查不到 → 回頭找**舊群鍵格式**（`M:<model_key>|csa:…`）落格的值。
            #   只在「舊值唯一 ∧ 新鍵下該 Model 也只有一列」時沿用——兩者缺一就無從判斷
            #   那個值原本屬於哪一列。**不猜、不平均分**：手填的編制人數是一個決定，不是可分割的量。
            gk_legacy = gmanual_legacy.get((lean, g['model_key'])) if g['model_key'] else None
            legacy_group_stale = False
            if gm is None and gk_legacy:
                if len(gk_legacy) == 1 and model_rows.get((lean, g['model_key'])) == 1:
                    gm = gk_legacy[0]
                else:
                    legacy_group_stale = True      # 有舊值但不敢沿用 → 下面標 ambiguous 要求重填
            solo = [nm for nm in (g['ds04_names'] or {model})
                    if len(name_groups.get((lean, nm), [])) == 1]
            legacy_key = (lean, solo[0]) if solo else None
            # 舊值對不上（同名多列／舊群鍵對到多列）且新表也還沒有值
            # → 據實標示「舊值未沿用」，不猜、不平均分。
            manual_ambiguous = (gm is None) and (
                (bool(g['ds04_names']) and not solo) or legacy_group_stale)
            if gm is not None:
                bz, xie = gm[0], (gm[1] or 0)
            else:
                xie = (xie_map.get(legacy_key, 0) or 0) if legacy_key else 0
                bz = manual_map.get(legacy_key) if legacy_key else None
            # 合計 L ＝ 裁斷+針車+成型+协理给。★三段缺任何一段 → 合計 None（fail-loud）：
            #   把未填當 0 加進去，會算出一個看起來正常、其實少了一整段人力的合計。
            k = (round(cut + stch + asm + (xie or 0), 1)
                 if None not in (cut, stch, asm) else None)
            # ★第三批第 11 條(v3 b §② A4「手填格空著的就是空著」):編制沒填就是沒填,不再拿合計 L 預設顯示(原本顯示 45)
            #   原寫法 `if bz is None and k is not None: bz = k` 保留在此註記供對照

            # tip-3／06600e4：QRS＝移出人數正名（舊 p_ext/q_ext → moved_out_*；畫面／API 去 c2b／p_ext）
            # 成型移出恆 0（SG／五欄）；針車＝折边＋電腦針車勾選量；裁斷＝同材／自動／折邊勾選量
            moved_out_cutting = round(sum(moved_p.get(a, 0) for a in arts), 1)
            moved_out_stitching = round(sum(moved_q.get(a, 0) for a in arts), 1)
            moved_out_assembly = 0.0  # 成型移出恆 0

            def _final_hc(ie_v, moved_v):
                if ie_v is None:
                    return None
                return round(float(ie_v) - float(moved_v or 0), 1)
            final_cutting = _final_hc(cut, moved_out_cutting)
            final_stitching = _final_hc(stch, moved_out_stitching)
            final_assembly = _final_hc(asm, moved_out_assembly)
            ie_headcount = (round(cut + stch + asm, 1)
                            if None not in (cut, stch, asm) else None)
            moved_out_total = round(
                (moved_out_cutting or 0) + (moved_out_stitching or 0) + (moved_out_assembly or 0), 1)
            final_headcount = (round(
                (final_cutting or 0) + (final_stitching or 0) + (final_assembly or 0), 1)
                if None not in (final_cutting, final_stitching, final_assembly) else None)
            # ★2026-11-26 Jim 四點③：編制＝最終裁斷+偵測(=針車)+成型+協理給（計算；不用手填 headcount）
            #   協理給未填當 0；最終三段缺任一 → 編制 None（fail-loud）
            xie_for_bz = 0.0 if xie is None else float(xie)
            bianzhi_computed = (
                round(final_cutting + final_stitching + final_assembly + xie_for_bz, 1)
                if None not in (final_cutting, final_stitching, final_assembly) else None)

            # 版本控制 Step 4a: 該 model 的 art 是否有鎖定版 IE
            has_locked = any(a in locked_arts for a in arts)
            if not has_locked:
                # tip-3：沒鎖定版 → 舊 legacy 欄清空；移出／最終／編制一併清空（成型移出仍恆 0）
                cut_lg = stch_lg = asm_lg = None
                moved_out_cutting = moved_out_stitching = None
                moved_out_assembly = 0.0
                moved_out_total = None
                final_cutting = final_stitching = final_assembly = None
                # 48h Model-MP 路徑仍可顯示 IE；鎖定紅底由前端 has_locked 處理
                # 但 tip-3 產品：最終／編制隨移出清空
                final_headcount = bianzhi_computed = None

            if lean not in lean_map:
                lean_map[lean] = {
                    'lean': lean, 'lean_major': _lean_major(lean),
                    'eolr': eolr, 'models': [],
                    # 2026-11-26 四點④：畫面「本月編制」（原「上月實際」）；仍存 #LEAN.last_actual，手填
                    'last_actual': last_actual_map.get((lean, LEAN_ROW_KEY)),
                    'month_bianzhi': last_actual_map.get((lean, LEAN_ROW_KEY)),
                }
            # Step 4b: 該 model 主線(針車/成型)有沒有填實際人數（沒填→前端可淡色提示）
            has_actual = has_locked and any(art_has_actual.get(a) for a in arts)
            lean_map[lean]['models'].append({
                # ★取數鍵＝Model；`model_name`（鞋型名）自此**只是顯示**（中樞令①）
                'model_key': g['model_key'], 'model_id': g['model_id'],
                'group_key': g['group_key'],              # 手填值的鍵（寫回時帶它）
                'model_source': g['model_source'],       # assigned＝人指派／ds02_fob＝來源檔對照
                'unclassified': g['unclassified'],       # True → 前端標「未分類」
                'merge_note': g['note'],
                'fob_csa': list(g['csa']) if g['csa'] else None,
                'manual_ambiguous': manual_ambiguous,    # 舊手填值對到多列 → 需重填，不猜
                'model_name': model, 'arts': ','.join(arts),
                'qty': qty, 'is_outsource': bool(is_out), 'has_ie': has_ie,
                'has_locked': has_locked, 'has_actual': has_actual,
                'cutting': cut, 'stitching': stch, 'assembly': asm,
                # ★取數來源／fail-loud 指名（前端據此顯示「未填」而不是空白）
                'mp_source': mp_source, 'mp_missing': mp_missing, 'mp_conflict': mp_conflict,
                'cutting_legacy': cut_lg, 'stitching_legacy': stch_lg, 'assembly_legacy': asm_lg,
                'cutting_model_legacy': cut_ml, 'stitching_model_legacy': stch_ml, 'assembly_model_legacy': asm_ml,
                # ★第三批第 10、11 條:IE EOLR(實際用的 / 預設 / 手動 / 沒資料的理由)與上月實際
                'ie_eolr': rim['ie_eolr'], 'ie_eolr_chosen': rim['ie_eolr_chosen'], 'ie_eolr_default': rim['ie_eolr_default'],
                'ie_eolr_manual': rim['ie_eolr_manual'], 'ie_eolr_why': rim['ie_eolr_why'], 'ie_eolr_missing': rim['ie_eolr_missing'],
                'prog_eolr': [v for v in g.get('prog_eolr', []) if v is not None],
                'xieligei': xie,                          # Task BZ：协理给 K 欄（手填）
                'total_k': k,
                'bianzhi': bianzhi_computed,             # 2026-11-26：計算欄＝最終三段+協理給
                'bianzhi_manual': bz,                    # 舊手填 headcount 留底對帳，畫面不用
                # tip-3：三大塊 IE人數／移出人數／最終人數；無 c2b／p_ext（舊外移欄不回傳）
                'ie_cutting': cut, 'ie_stitching': stch, 'ie_assembly': asm,
                'ie_headcount': ie_headcount,
                'moved_out_cutting': moved_out_cutting,
                'moved_out_stitching': moved_out_stitching,
                'moved_out_assembly': moved_out_assembly,
                'moved_out_total': moved_out_total,
                'final_cutting': final_cutting,
                'final_stitching': final_stitching,
                'final_assembly': final_assembly,
                'final_headcount': final_headcount,
            })

        # Sort leans, compute totals
        def _lean_sort(l):
            import re
            m = re.match(r'^(\d+)([A-Za-z]+)(\d*)', l)
            if m:
                return (int(m.group(1)), m.group(2), int(m.group(3) or 0))
            return (999, l, 0)

        leans_sorted = sorted(lean_map.values(), key=lambda x: _lean_sort(x['lean']))
        for lg in leans_sorted:
            # 直工小計 N = SUM(編制)；人力小計 P = SUM(最終人數)
            lg['total_bianzhi'] = round(sum(
                (m['bianzhi'] or 0) for m in lg['models'] if m['bianzhi'] is not None), 1)
            lg['labor_subtotal'] = round(sum(
                (m['final_headcount'] or 0) for m in lg['models']
                if m.get('final_headcount') is not None), 1)

        return {'ok': True, 'leans': leans_sorted}
    except Exception as e:
        import traceback; return {'ok': False, 'error': str(e), 'trace': traceback.format_exc()}
    finally:
        conn.close()


def get_bianzhi_summary(month):
    """Upper summary: unit table + monthly metrics."""
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn)
        _ensure_bianzhi_ext(conn)

        # Unit manual values
        unit_manual = {}
        for r in conn.execute('SELECT unit, field, value FROM bianzhi_unit_manual WHERE month=?', (month,)):
            unit_manual.setdefault(r['unit'], {})[r['field']] = r['value']

        # Monthly manual values
        monthly_manual = {r['key']: r['value'] for r in conn.execute(
            'SELECT key, value FROM bianzhi_monthly_manual WHERE month=?', (month,))}

        # CSA direct this month = sum of all lean bianzhi
        csa_lean_hc = conn.execute(
            'SELECT SUM(headcount) FROM bianche_lean_hc WHERE month=?', (month,)).fetchone()[0] or 0
        # ★第一批第 2 條(v3 b §①區塊A D11 ='②區塊B_鞋型明細'!N9):CSA 直工-本月 = 區塊B 明細的編制 M 加總(各 LEAN 直工小計 N 相加),
        #   不再讀 bianche_lean_hc(明細畫面從不寫那張表 → 明細 46、總表 0)。上一行保留不刪,只是不再拿來當 D11。
        _det = get_bianzhi_detail(month)
        csa_direct = (round(sum((lg.get('total_bianzhi') or 0) for lg in _det.get('leans', [])), 1)
                      if _det.get('ok') else None)
        # D12~D14:大底課 / 自動化 / 電腦針車 = 該單位小計 N10 − 點名的組(UNIT_DIRECT_FORMULA,逐格照 v3 xlsx 公式)
        _ocs = get_bianche_dept('OCS', month)
        unit_formula_direct = {}
        if _ocs.get('ok'):
            _sub = {u['unit']: u['direct_subtotal'] for u in _ocs.get('unit_subtotals', [])}
            _cell = {(s['section'], g['group']): float(g['this_month_hc'] or 0) for s in _ocs['sections'] for g in s['groups']}
            for _u, _minus in UNIT_DIRECT_FORMULA.items():
                unit_formula_direct[_u] = round(_sub[_u] - sum(_cell[x] for x in _minus), 1)

        # Total qty from DS04
        total_qty = conn.execute(
            'SELECT SUM(qty) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0').fetchone()[0] or 0

        def _um(unit, field, default=None):
            return unit_manual.get(unit, {}).get(field, default)

        def _mm(key, default=None):
            return monthly_manual.get(key, default)

        # Build unit rows
        def _unit(name, direct_last=None, direct_this=None, ind_last=None, ind_this=None, formula_direct=False):
            dl = _um(name, 'direct_last', direct_last)
            if name == 'CSA' and formula_direct:
                dt = csa_direct
            elif formula_direct:
                dt = unit_formula_direct.get(name)
            else:
                dt = _um(name, 'direct_this', direct_this)
            il = _um(name, 'indirect_last', ind_last)
            it = _um(name, 'indirect_this', ind_this)
            rl = round(dl / il, 3) if (dl and il and isinstance(dl,(int,float)) and isinstance(il,(int,float)) and il != 0) else None
            rt = round(dt / it, 3) if (dt and it and isinstance(dt,(int,float)) and isinstance(it,(int,float)) and it != 0) else None
            if name in ('品包', '副總室'):
                rl = rt = '-'      # 編制表第二批第 8 條:v3 b §① G15/H15、G21/H21 = 「-」(不算直間比)
            return {'unit': name, 'direct_last': dl, 'direct_this': dt,
                    'indirect_last': il, 'indirect_this': it,
                    'ratio_last': rl, 'ratio_this': rt,
                    'formula_direct': formula_direct}

        units = [
            _unit('CSA', formula_direct=True),
            _unit('大底課', formula_direct=True),      # v3 ① D12 是公式(不是手填)
            _unit('自動化', formula_direct=True),      # v3 ① D13
            _unit('電腦針車', formula_direct=True),    # v3 ① D14
            _unit('品包'),                             # v3 ① D15 手填 125(A12:硬打的值)
        ]
        # C2B 合計 = SUM of above 5
        c2b_dl = sum((u['direct_last'] or 0) for u in units if isinstance(u['direct_last'], (int, float)))
        c2b_dt = sum((u['direct_this'] or 0) for u in units if isinstance(u['direct_this'], (int, float)))
        c2b_il = sum((u['indirect_last'] or 0) for u in units if isinstance(u['indirect_last'], (int, float)))
        c2b_it = sum((u['indirect_this'] or 0) for u in units if isinstance(u['indirect_this'], (int, float)))
        c2b_rl = round(c2b_dl / c2b_il, 3) if c2b_il else None
        c2b_rt = round(c2b_dt / c2b_it, 3) if c2b_it else None
        units.append({'unit': 'C2B合計', 'direct_last': c2b_dl or None, 'direct_this': c2b_dt or None,
                      'indirect_last': c2b_il or None, 'indirect_this': c2b_it or None,
                      'ratio_last': c2b_rl, 'ratio_this': c2b_rt, 'is_subtotal': True})

        for u_name in ['品管', 'RB', '印刷高周波', '設備工程部', '副總室', '現場技轉/KTHT']:
            units.append(_unit(u_name))

        # Grand total
        all_units = [u for u in units if u['unit'] != 'C2B合計']
        t_dl = sum((u['direct_last'] or 0) for u in all_units if isinstance(u['direct_last'], (int, float)))
        t_dt = sum((u['direct_this'] or 0) for u in all_units if isinstance(u['direct_this'], (int, float)))
        t_il = sum((u['indirect_last'] or 0) for u in all_units if isinstance(u['indirect_last'], (int, float)))
        t_it = sum((u['indirect_this'] or 0) for u in all_units if isinstance(u['indirect_this'], (int, float)))
        units.append({'unit': '合計', 'direct_last': t_dl or None, 'direct_this': t_dt or None,
                      'indirect_last': t_il or None, 'indirect_this': t_it or None,
                      'ratio_last': None, 'ratio_this': None, 'is_total': True})

        # ── Monthly metrics ──────────────────────────────────────────────────
        # ★月度參數**隨版本**（M021／中樞裁定 2026-07-24#4）：當月工作天 × 每日工時 ＝ 本月上班時數。
        #   **沒填就 fail-loud**：`working_hours=None` → 下游全部 None，並回 `missing_params` 指名缺項。
        #   ★為什麼不留舊的預設值 239.5：拿一個**上個月的、或某個人隨手填的**數字去算這個月的效率，
        #     數字看起來完全正常，**沒有人會發現**（R12 明文；D-51 同精神）。
        #     舊庫（未套 M021、沒有版本表）才走相容路徑，並在回傳裡標明 param_source。
        param_source, missing_params = 'ds04_version', []
        ver = None
        if _has_version_table(conn):
            ver = conn.execute(
                'SELECT id, name, working_days, daily_hours FROM ds04_version '
                'WHERE is_current=1 ORDER BY id DESC LIMIT 1').fetchone()
            if not ver:
                missing_params.append('尚未建立任何 DS-04 版本（匯入時要命名）')
                working_hrs = None
            else:
                wd, dh = ver['working_days'], ver['daily_hours']
                if wd in (None, ''):
                    missing_params.append('當月工作天（版本「%s」）' % ver['name'])
                if dh in (None, ''):
                    missing_params.append('每日工時（版本「%s」）' % ver['name'])
                working_hrs = (float(wd) * float(dh)) if (wd not in (None, '') and dh not in (None, '')) else None
        else:
            param_source = 'legacy_monthly_manual'
            working_hrs = _mm('working_hours', None) or None
            if working_hrs is None:
                missing_params.append('本月平均上班時數（舊制月度參數）')

        direct_planned = c2b_dt or 0
        total_mh       = round(direct_planned * working_hrs, 1) if working_hrs else None
        ext_hrs        = _mm('external_hours', 0)
        ded_hrs        = _mm('deduct_hours', 0)
        avg_lc         = _mm('avg_lc', 0)
        # 編制表第二批第 7 條(a1 §區塊C「本月進度表總量(N2) 手工(從進度表帶入)」;⑯ #16「系統版不能假設進度表總量 = Σ訂單數量」):
        #   N2 改吃手填;沒填就是未填(None)→ 效率鏈不算(fail-loud),不再拿 DS-04 訂單數量加總頂替(上面 total_qty 保留不刪,不再當 N2)
        tq             = _mm('total_qty', None)

        # 預計效率 = ((avg_lc/233 * tq) / (total_mh + ext_hrs - ded_hrs))   ← v3 b §③區塊C N16 `=((N10/233*N9)/(N13+N14-N15))`
        #   ★第一批第 3 條:原本分母多減一個寫死的 60*240(= 14,400),規格公式沒有這一項 → 拿掉
        # 達80%直工 = (((avg_lc/233*tq)/0.8) - ext_hrs + ded_hrs) / working_hrs
        # ★缺月參 → 這三個衍生值一律 None（不猜、不用預設值頂替）
        eff_denom = ((total_mh + (ext_hrs or 0) - (ded_hrs or 0))
                     if total_mh is not None else None)
        plan_eff = (round(((avg_lc / 233 * tq) / eff_denom), 4)
                    if (avg_lc and tq and eff_denom) else None)
        target80 = (round((((avg_lc / 233 * tq) / 0.8) - (ext_hrs or 0) + (ded_hrs or 0)) / working_hrs, 1)
                    if (avg_lc and tq and working_hrs) else None)
        actual_direct = _mm('actual_direct', 0)
        act_eff_denom = (((actual_direct or 0) * working_hrs + (ext_hrs or 0) - (ded_hrs or 0))
                         if working_hrs else None)
        actual_eff = (round((avg_lc / 233 * tq) / act_eff_denom, 4)
                      if (avg_lc and tq and act_eff_denom) else None)

        # 編制表第二批第 0 條:手填的月度格回傳「原值」—— 沒填就是 None(畫面顯示未填),不回 0。
        #   上面計算用的 avg_lc / ext_hrs / ded_hrs / actual_direct 預設 0 只給公式用,不顯示。
        monthly = {
            'total_qty': tq, 'avg_lc': _mm('avg_lc', None),
            'direct_planned': direct_planned, 'working_hours': working_hrs,
            'total_manhours': total_mh, 'external_hours': _mm('external_hours', None),
            'deduct_hours': _mm('deduct_hours', None), 'planned_eff': plan_eff,
            'target80_direct': target80, 'actual_direct': _mm('actual_direct', None),
            'actual_eff': actual_eff,
            # ★fail-loud 的三個欄位：來源、缺什麼、以及「這些數字為什麼是空的」
            'param_source': param_source,
            'missing_params': missing_params,
            'version': ({'id': ver['id'], 'name': ver['name'],
                         'working_days': ver['working_days'], 'daily_hours': ver['daily_hours']}
                        if ver else None),
        }
        # Task S-2：本月各單位匯入狀態（供頁頂顯著顯示「N 有資料 / M 未匯入」）。
        # 有資料 = 本月 bianzhi_unit_manual 有該單位任一欄；CSA 另計 bianche_lean_hc。
        TRACKED_UNITS = ['CSA','大底課','自動化','電腦針車','品包','品管','RB',
                         '印刷高周波','設備工程部','副總室','現場技轉/KTHT']
        def _has_data(u):
            if u == 'CSA':
                return bool(csa_lean_hc) or (u in unit_manual)
            return u in unit_manual
        unit_status = [{'unit': u, 'has_data': _has_data(u)} for u in TRACKED_UNITS]
        missing = [s['unit'] for s in unit_status if not s['has_data']]
        return {'ok': True, 'units': units, 'monthly': monthly, 'month': month,
                'unit_status': unit_status,
                'units_total': len(TRACKED_UNITS),
                'units_with_data': len(TRACKED_UNITS) - len(missing),
                'units_missing': missing}
    except Exception as e:
        import traceback; return {'ok': False, 'error': str(e), 'trace': traceback.format_exc()}
    finally:
        conn.close()


def get_bianzhi_flow_state(month):
    """Task Y：編制表五步流程狀態（狀態看得見、可回退）。
    步驟：①匯入DS-04 ②EOLR確認 ③部件調度(勾選) ④計算編制 ⑤導出。
    每步 status ∈ todo(未開始)/doing(進行中)/locked(已鎖定)/error(有誤)。"""
    conn = get_conn()
    try:
        _ensure_bianche_ext(conn); _ensure_bianzhi_ext(conn)
        n_orders = conn.execute("SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0").fetchone()[0]
        n_leans  = conn.execute("SELECT COUNT(DISTINCT lean) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0").fetchone()[0]
        n_eolr   = conn.execute("SELECT COUNT(DISTINCT lean) FROM lean_eolr_settings WHERE month=?", (month,)).fetchone()[0]
        n_alloc  = conn.execute("SELECT COUNT(*) FROM allocation_item WHERE month=?", (month,)).fetchone()[0]
        n_alloc_chk = conn.execute("SELECT COUNT(*) FROM allocation_item WHERE month=? AND is_checked=1", (month,)).fetchone()[0]
        # ④ 計算編制：本月有無 unit/lean 編制資料 + 有無「缺鎖定版 IE」的已排程 art（→ error 提示）
        n_unit = conn.execute("SELECT COUNT(*) FROM bianzhi_unit_manual WHERE month=?", (month,)).fetchone()[0]
        n_leanhc = conn.execute("SELECT COUNT(*) FROM bianche_lean_hc WHERE month=?", (month,)).fetchone()[0]
        locked_arts = _locked_arts(conn)
        sched_arts = set()
        for r in conn.execute("SELECT DISTINCT art FROM ds04_orders WHERE COALESCE(is_deleted,0)=0"):
            for a in str(r['art'] or '').split(','):
                a = a.strip()
                if a: sched_arts.add(a)
        missing_ie = sorted(a for a in sched_arts if a not in locked_arts)

        def st(done, doing):
            return 'locked' if done else ('doing' if doing else 'todo')
        s1 = st(n_orders > 0, False)
        # s2 = st(n_eolr >= n_leans and n_leans > 0, 0 < n_eolr < n_leans)
        # ★往來 029 第二項(C-1567):上面那一行【已被 `e1 §全檔` 條 5 取代 · Jim 2026-10-15「不維護對應關係,簡化流程」】
        #   原文不刪。卡 2 不再數 LEAN × EOLR(`lean_eolr_settings` 自 C-1516 起寫不進 ⇒ 舊判準永遠 0/N);
        #   改判【該月要用的 ART 都取得到核准鎖定版】(`KA §二` 條 6 前半句,未被取代的那半)。沒有要用的 ART ⇒ 不算完成(不靠空集合變綠)。
        n_sched_ok = len(sched_arts) - len(missing_ie)
        s2 = st(bool(sched_arts) and not missing_ie, bool(sched_arts) and 0 < n_sched_ok < len(sched_arts))
        s3 = st(n_alloc > 0 and n_alloc_chk == n_alloc, n_alloc > 0 and n_alloc_chk < n_alloc)
        s4_done = (n_unit > 0 or n_leanhc > 0)
        s4 = 'error' if (s4_done and missing_ie) else st(s4_done, False)
        s5 = 'ready' if s4 in ('locked', 'error') else 'todo'

        steps = [
            {'id': 1, 'key': 'import', 'name': '匯入 DS-04', 'status': s1,
             'detail': f'{n_orders} 筆訂單 / {n_leans} LEAN', 'page': '/ds04'},
            # {'id': 2, 'key': 'eolr', 'name': 'EOLR 確認', 'status': s2,   ← 往來 038 第三項第 1 點取代(名稱改「IE 版本確認」),原文不刪
            # 'detail': f'{n_eolr}/{n_leans} LEAN 已設 EOLR', 'page': '/eolr-settings'},   ← 往來 029 第二項取代,原文不刪
            # 'detail': f'{n_sched_ok}/{len(sched_arts)} ART 有核准鎖定版', 'page': '/eolr-settings'},   ← 往來 038 第三項第 2 點取代(拿掉連結:那一頁 C-1516 起回 410),原文不刪
            {'id': 2, 'key': 'eolr', 'name': 'IE 版本確認', 'status': s2,
             'detail': f'{n_sched_ok}/{len(sched_arts)} ART 有核准鎖定版', 'page': None,
             'note': '這一步看的是 IE 核准鎖定版,沒有要維護的設定'},
            {'id': 3, 'key': 'allocate', 'name': '部件調度', 'status': s3,
             'detail': (f'{n_alloc_chk}/{n_alloc} 已勾選' if n_alloc else '本月尚無勾選項'), 'page': '/allocation'},
            {'id': 4, 'key': 'compute', 'name': '計算編制', 'status': s4,
             'detail': (f'{len(missing_ie)} 型體缺鎖定版 IE' if missing_ie else '編制已計算'),
             'page': None},
            {'id': 5, 'key': 'export', 'name': '導出', 'status': s5,
             'detail': '可導出 Excel' if s5 == 'ready' else '需先完成計算', 'page': None},
        ]
        return {'ok': True, 'month': month, 'steps': steps,
                'missing_ie': missing_ie[:50], 'missing_ie_count': len(missing_ie)}
    except Exception as e:
        import traceback
        return {'ok': False, 'error': str(e), 'trace': traceback.format_exc()}
    finally:
        conn.close()


def set_bianzhi_unit_manual(month, unit, field, value):
    conn = get_conn()
    try:
        _ensure_bianzhi_ext(conn)
        if value is None or (isinstance(value, str) and not value.strip()):
            # 編制表第二批第 0 條:空白 = 未填 → 清掉那一格(不存 0)
            conn.execute('DELETE FROM bianzhi_unit_manual WHERE month=? AND unit=? AND field=?', (month, unit, field))
            conn.commit()
            return {'ok': True, 'cleared': True}
        conn.execute(
            'INSERT INTO bianzhi_unit_manual (month,unit,field,value,updated_at) VALUES(?,?,?,?,?) '
            'ON CONFLICT(month,unit,field) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at',
            (month, unit, field, float(value), now_iso()))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def set_bianzhi_monthly_manual(month, key, value):
    conn = get_conn()
    try:
        _ensure_bianzhi_ext(conn)
        if key == 'working_hours' and _has_version_table(conn):
            # 編制表第二批第 5 條(⑨系統基本功能 第 5 條 回應碼不得說謊):版本制下本月平均上班時數 = DS-04 現用版 工作天 × 每日工時,
            #   這裡存了也不會生效 → 照實回失敗,不得回「已儲存」。要不要讓它在編制表可填,撞 S2(月參唯一入口,待 Jim 裁),本批不動。
            return {'ok': False, 'error': '本月平均上班時數由 DS-04 現用版的「工作天 × 每日工時」決定,請到 DS-04 頁改;這裡存不進'}
        if value is None or (isinstance(value, str) and not value.strip()):
            # 編制表第二批第 0 條:空白 = 未填 → 清掉那一格(不存 0)
            conn.execute('DELETE FROM bianzhi_monthly_manual WHERE month=? AND key=?', (month, key))
            conn.commit()
            return {'ok': True, 'cleared': True}
        conn.execute(
            'INSERT INTO bianzhi_monthly_manual (month,key,value,updated_at) VALUES(?,?,?,?) '
            'ON CONFLICT(month,key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at',
            (month, key, float(value), now_iso()))
        conn.commit()
        return {'ok': True}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()


def get_bianzhi_months():
    """Available months in ds04_orders (YYYYMM → YYYY-MM)."""
    conn = get_conn()
    try:
        return {'ok': True, 'months': ['2026-05', '2026-06', '2026-07']}
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    finally:
        conn.close()



# ══════════════════════════════════════════════════════════════════════════════════════════
# 2026-10-08 規格書修正單_20261008_總表頁簽與總結欄位 —— IE 總表的頁簽制總結欄位 + 導入表
#   一列 = Model + ART + EOLR(Jim ①)。數字一律取【已核准鎖定版】;沒有鎖定版 → 全部 None(畫面「—」),不取草稿值。
#   算術只有這一份:人數/標時走 list_ie_models()(= zone_rollup,與編輯頁同源),PPH/Eff/E-PPH/Diff 在這裡算。
#   ★60 與 120 的 PPH 相同、標時相同、人數成比例是【正確結果】(人數同比例放大,商不變)——不得「修正」。
# ══════════════════════════════════════════════════════════════════════════════════════════
import math as _math

SUMMARY_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'summary_config.json')


def summary_config():
    """常數 233、0.8 一律從設定檔讀(規格第四節:寫在設定檔,不寫死在程式)。讀不到就明講,不退回寫死的值。"""
    try:
        with open(SUMMARY_CONFIG_PATH, encoding='utf-8-sig') as f:
            c = json.load(f)
        return {'eff_divisor': float(c['eff_divisor']), 'target_ratio': float(c['target_ratio'])}
    except Exception as e:
        raise RuntimeError('總結欄位的常數設定檔讀不到或格式不對(%s):%s' % (SUMMARY_CONFIG_PATH, e))


# 導入表欄名(第一列)→ 庫欄名。欄名固定、順序不限、多出來的欄忽略(規格 6-8)。
SUMMARY_IMPORT_COLS = [
    ('季度', 'season', 'text'), ('材料類', 'material', 'text'), ('Category', 'category', 'text'),
    ('顏色', 'color', 'text'), ('中碼數', 'mid_size', 'text'), ('大底碼', 'outsole_size', 'text'),
    ('編制人數_CS', 'hc_cs', 'num'), ('編制人數_Assembly', 'hc_assembly', 'num'),
    ('編制人數_Stockfitting', 'hc_stf', 'num'), ('Labor count', 'labor_count', 'text'),
]
_SUMMARY_LABEL = {f: lab for lab, f, _t in SUMMARY_IMPORT_COLS}


def _ceil_int(v):
    """無條件進位到整數(只有人數頁簽的 CSA、C2B 用)。先 round 到 6 位:45.0000000001 這種浮點雜訊不得被進成 46。"""
    return None if v is None else int(_math.ceil(round(float(v), 6)))


def _sum_all(vals):
    """四捨五入以外的唯一規則:有任何一段沒有值 → 整個合計沒有值(None),不拿缺的當 0。"""
    return None if any(v is None for v in vals) else float(sum(vals))


def _div(a, b):
    return None if (a is None or b is None or float(b) == 0.0) else float(a) / float(b)


def summary_row_values(eolr, locked, actual, std, info, cfg):
    """一列的全部頁簽數字(純函式:只看傳進來的東西,不查庫 —— 自檢與畫面用的是同一支)。
    actual / std:{'cutting','stitching','assembly','stf'} → 實際人數 / 標時(秒);info:導入表那一列(或 {})。"""
    none5 = lambda keys: {k: None for k in keys}
    out = {
        'hc': none5(('cutting', 'stitching', 'assembly', 'stf', 'csa', 'c2b')),
        'pph': none5(('cs', 'assembly', 'stf', 'csa', 'c2b')),
        'std': none5(('cutting', 'stitching', 'assembly', 'stf', 'total')),
        'eff': none5(('hc_cs', 'hc_assembly', 'hc_stf', 'hc_csa', 'hc_c2b', 'e_pph_csa', 'e_pph_c2b', 'diff_csa', 'diff_c2b')),
        'eff_csa': None, 'eff_c2b': None,
    }
    if not locked or eolr is None:
        return out                                   # 沒有鎖定版:固定區 Eff 與右側全部「—」,不取草稿值
    a = actual or {}
    t = std or {}
    cut, sti, asm, stf = a.get('cutting'), a.get('stitching'), a.get('assembly'), a.get('stf')
    csa_raw = _sum_all([cut, sti, asm])
    c2b_raw = _sum_all([cut, sti, asm, stf])
    out['hc'] = {'cutting': cut, 'stitching': sti, 'assembly': asm, 'stf': stf,
                 'csa': _ceil_int(csa_raw), 'c2b': _ceil_int(c2b_raw)}      # ★只有這兩欄進位;其餘一律保留小數
    out['std'] = {'cutting': t.get('cutting'), 'stitching': t.get('stitching'), 'assembly': t.get('assembly'), 'stf': t.get('stf'),
                  'total': _sum_all([t.get('cutting'), t.get('stitching'), t.get('assembly'), t.get('stf')])}
    e = float(eolr)
    # ★PPH 的分母是各段【自己的人數】(Jim ⑩),且用未進位的人數 —— 進位只是人數頁簽 CSA/C2B 兩欄的顯示規則
    cs_den = _sum_all([cut, sti])
    out['pph'] = {'cs': _div(e, cs_den), 'assembly': _div(e, asm), 'stf': _div(e, stf),
                  'csa': _div(e, csa_raw), 'c2b': _div(e, c2b_raw)}
    inf = info or {}
    hcs, hca, hcf = inf.get('hc_cs'), inf.get('hc_assembly'), inf.get('hc_stf')
    hc_csa = _sum_all([hcs, hca])
    hc_c2b = _sum_all([hcs, hca, hcf])
    div_, ratio = cfg['eff_divisor'], cfg['target_ratio']
    e_csa = None if hc_csa in (None, 0) else (ratio / hc_csa) * div_
    e_c2b = None if hc_c2b in (None, 0) else (ratio / hc_c2b) * div_
    out['eff'] = {'hc_cs': hcs, 'hc_assembly': hca, 'hc_stf': hcf, 'hc_csa': hc_csa, 'hc_c2b': hc_c2b,
                  'e_pph_csa': e_csa, 'e_pph_c2b': e_c2b,
                  'diff_csa': (None if (out['pph']['csa'] is None or e_csa is None) else out['pph']['csa'] - e_csa),
                  'diff_c2b': (None if (out['pph']['c2b'] is None or e_c2b is None) else out['pph']['c2b'] - e_c2b)}
    out['eff_csa'] = (None if (out['pph']['csa'] is None or hc_csa is None) else out['pph']['csa'] * hc_csa / div_)
    out['eff_c2b'] = (None if (out['pph']['c2b'] is None or hc_c2b is None) else out['pph']['c2b'] * hc_c2b / div_)
    return out


def _summary_info_map(conn):
    m = {}
    try:
        for r in conn.execute('SELECT * FROM model_art_info'):
            m[(r['model_id'], r['art'])] = dict(r)
    except sqlite3.OperationalError:
        pass                                          # 舊庫還沒跑 M057 → 視同「還沒導入任何東西」
    return m


def compose_ie_number(model_key, art, eolr, version_name):
    """Jim 2026-12-12 硬鎖：IE編號／輸出頁首＝Model + ART + EOLR + 版本號（字串相接，不另發明分隔）。"""
    return '%s%s%s%s' % (
        (model_key or '').strip(),
        (art or '').strip(),
        '' if eolr is None else str(eolr).strip(),
        (version_name or '').strip(),
    )


def lc_outsole_tooling(conn, model_key, art):
    """底模模号＝LC「Update Outsole Tooling」→ `lc_cost.tooling`。

    路徑：lc_cost UNIQUE(model, art)；model 為 LC 文字鍵（對 tip `model.model_key`）。
    先 model_key+art 精準；找不到再 art-only（恰一筆才取）。無表／無命中 → None。
    """
    art = (art or '').strip()
    mk = (model_key or '').strip()
    if not art:
        return None
    try:
        if mk:
            row = conn.execute(
                'SELECT tooling FROM lc_cost WHERE model=? AND art=? LIMIT 1',
                (mk, art),
            ).fetchone()
            if row and (row['tooling'] or '').strip():
                return (row['tooling'] or '').strip()
        rows = conn.execute(
            'SELECT tooling FROM lc_cost WHERE art=? AND tooling IS NOT NULL AND TRIM(tooling)!=\'\'',
            (art,),
        ).fetchall()
        if len(rows) == 1:
            return (rows[0]['tooling'] or '').strip()
    except sqlite3.OperationalError:
        return None
    return None


def _stage_name_for_summary(conn, model_id, eolr, locked):
    """鞋型資訊 IE編號用版本名：鎖定列取通過版；否則有效版；皆無 → 空。"""
    if model_id is None:
        return ''
    try:
        if locked and eolr is not None:
            row = conn.execute(
                '''SELECT s.stage_name FROM model_ie_stage_approved a
                     JOIN model_ie_stage s ON s.id=a.stage_id
                    WHERE a.model_id=? AND a.eolr=?
                    ORDER BY a.approved_at DESC LIMIT 1''',
                (model_id, int(eolr)),
            ).fetchone()
            if row and (row['stage_name'] or '').strip():
                return (row['stage_name'] or '').strip()
        sid = _model_active_stage(conn, model_id)
        if sid:
            row = conn.execute(
                'SELECT stage_name FROM model_ie_stage WHERE id=?', (sid,)
            ).fetchone()
            if row:
                return (row['stage_name'] or '').strip()
    except sqlite3.OperationalError:
        pass
    return ''


def save_model_art_handfill(actor, model_id, art, color=None, last_no=None):
    """鞋型資訊手填：颜色／楦号（Jim 2026-12-12；未指來源＝手填）。寫 model_art_info。"""
    try:
        mid = int(model_id)
    except (TypeError, ValueError):
        return {'ok': False, 'error': 'model_id required', 'code': 400}
    art = (art or '').strip()
    if not art:
        return {'ok': False, 'error': 'art required', 'code': 400}
    conn = get_conn()
    try:
        m = conn.execute('SELECT id FROM model WHERE id=?', (mid,)).fetchone()
        if not m:
            return {'ok': False, 'error': 'Model 不存在', 'code': 404}
        cur = conn.execute(
            'SELECT id FROM model_art_info WHERE model_id=? AND art=?', (mid, art)
        ).fetchone()
        if not cur:
            conn.execute(
                'INSERT INTO model_art_info (model_id, art, updated_at, updated_by) '
                'VALUES (?,?,datetime(\'now\',\'localtime\'),?)',
                (mid, art, actor or ''),
            )
        # 只更新呼叫端有帶的鍵（None＝略過；空字串＝清成空）
        sets = []
        args = []
        if color is not None:
            sets.append('color=?')
            args.append(str(color).strip() or None)
        if last_no is not None:
            sets.append('last_no=?')
            args.append(str(last_no).strip() or None)
        if not sets:
            return {'ok': False, 'error': 'no fields', 'code': 400}
        sets.append("updated_at=datetime('now','localtime')")
        sets.append('updated_by=?')
        args.append(actor or '')
        args.extend([mid, art])
        conn.execute(
            'UPDATE model_art_info SET %s WHERE model_id=? AND art=?' % (', '.join(sets)),
            args,
        )
        conn.commit()
        row = conn.execute(
            'SELECT color, last_no FROM model_art_info WHERE model_id=? AND art=?',
            (mid, art),
        ).fetchone()
        return {
            'ok': True,
            'model_id': mid,
            'art': art,
            'color': row['color'] if row else None,
            'last_no': row['last_no'] if row else None,
        }
    except sqlite3.OperationalError as e:
        conn.rollback()
        return {'ok': False, 'error': str(e), 'code': 500}
    finally:
        conn.close()


def ie_summary():
    """IE 總表的頁簽資料:一列 = Model + ART + EOLR。回 {ok, rows[], config}。"""
    cfg = summary_config()
    base = list_ie_models()
    conn = get_conn()
    try:
        info = _summary_info_map(conn)
        # LC tooling map：model_key|art → tooling；art-only fallback if unique
        tooling_by_ma = {}
        tooling_by_art = {}
        try:
            for r in conn.execute('SELECT model, art, tooling FROM lc_cost'):
                t = (r['tooling'] or '').strip()
                if not t:
                    continue
                tooling_by_ma[((r['model'] or '').strip(), (r['art'] or '').strip())] = t
                tooling_by_art.setdefault((r['art'] or '').strip(), []).append(t)
        except sqlite3.OperationalError:
            pass
        stage_cache = {}
        rows = []
        for b in base['models']:
            arts = b['arts'] or ['']
            mk = (b.get('model_key') or '').strip()
            for art in arts:
                inf = info.get((b['model_id'], art)) or {}
                for r in b['rows']:
                    locked = bool(r.get('locked'))
                    v = summary_row_values(r['eolr'], locked, r.get('actual'), r.get('std'), inf, cfg)
                    # Jim 四欄：颜色／楦号＝手填（不跟鎖定閘）；底模＝LC；IE編號＝公式
                    color = inf.get('color')
                    last_no = inf.get('last_no')
                    t = tooling_by_ma.get((mk, art))
                    if t is None:
                        alts = tooling_by_art.get(art) or []
                        t = alts[0] if len(alts) == 1 else None
                    sk = (b['model_id'], r['eolr'], locked)
                    if sk not in stage_cache:
                        stage_cache[sk] = _stage_name_for_summary(
                            conn, b['model_id'], r['eolr'], locked)
                    stage_name = stage_cache[sk]
                    ie_no = compose_ie_number(mk, art, r['eolr'], stage_name)
                    rows.append({
                        'model_id': b['model_id'], 'model_key': b['model_key'], 'shoe': b['shoe'], 'art': art,
                        'arts': b['arts'], 'header_ids': b['header_ids'], 'eolr': r['eolr'], 'locked': locked,
                        'season': inf.get('season'), 'labor_count': inf.get('labor_count'),
                        # ★規格 1-6 / 驗收 (h):沒有鎖定版的列,「右側全部欄位」(含鞋型資訊頁簽)一律「—」;
                        #   季度、Labor count 在固定區,不屬於那一句,照導入表顯示。
                        'material': inf.get('material') if locked else None,
                        'category': inf.get('category') if locked else None,
                        'mid_size': inf.get('mid_size') if locked else None,
                        'outsole_size': inf.get('outsole_size') if locked else None,
                        # Jim 2026-12-12 四欄（鞋型資訊）
                        'color': color,
                        'last_no': last_no,
                        'outsole_tooling': t,
                        'ie_number': ie_no or None,
                        'stage_name': stage_name or None,
                        'has_import': bool(inf), **v})
        return {'ok': True, 'rows': rows, 'config': cfg}
    finally:
        conn.close()


# ───────────────────────────── 導入表(規格第六節 6-7 ~ 6-17)─────────────────────────────
def summary_import_template_bytes():
    """「下載空白範本」:一個只有第一列欄名的 .xlsx,欄名與規格第六節那一行一字不差(Model、ART 在最前面)。"""
    import io as _io
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = '導入表'
    ws.append(['Model', 'ART'] + [lab for lab, _f, _t in SUMMARY_IMPORT_COLS])
    for i in range(1, ws.max_column + 1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = 18
    buf = _io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _cell_text(v):
    if v is None:
        return None
    if isinstance(v, float) and v == int(v):
        v = int(v)
    t = str(v).strip()
    return t or None


def _parse_import_xlsx(data):
    """讀 .xlsx → ({'rows':[{row, model, art, values:{庫欄:值}}], 'bad':[...], 'dups':[...], 'ignored_cols':[...], 'missing_cols':[...]}).
    第一列是欄名;一列一個 Model + ART;必要欄只有 Model、ART;其餘欄缺了就那一格不導入(不整張退回)。空白格 = 沒給值,不清掉庫裡的舊值。"""
    import io as _io
    import openpyxl
    wb = openpyxl.load_workbook(_io.BytesIO(data), data_only=True, read_only=True)
    ws = wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    try:
        head = next(it)
    except StopIteration:
        raise ValueError('檔案是空的:第一列要放欄名')
    names = [(_cell_text(h) or '') for h in head]
    idx = {}
    for i, n in enumerate(names):
        if n and n.casefold() not in idx:
            idx[n.casefold()] = i
    if 'model' not in idx or 'art' not in idx:
        raise ValueError('第一列找不到必要欄名「Model」或「ART」(欄名要一字不差;順序不限)')
    cols = []
    for lab, f, typ in SUMMARY_IMPORT_COLS:
        if lab.casefold() in idx:
            cols.append((lab, f, typ, idx[lab.casefold()]))
    known = {'model', 'art'} | {lab.casefold() for lab, _f, _t in SUMMARY_IMPORT_COLS}
    ignored = [n for n in names if n and n.casefold() not in known]
    missing = [lab for lab, f, typ in SUMMARY_IMPORT_COLS if lab.casefold() not in idx]
    rows, bad, seen, dups = [], [], {}, []
    for n, r in enumerate(it, start=2):
        if r is None or all(c is None or str(c).strip() == '' for c in r):
            continue
        model = _cell_text(r[idx['model']]) if idx['model'] < len(r) else None
        art = _cell_text(r[idx['art']]) if idx['art'] < len(r) else None
        if not model or not art:
            bad.append({'row': n, 'col': 'Model / ART', 'value': '', 'why': 'Model 或 ART 是空的,這一列跳過', 'why_key': 'imp.why.nokey'})
            continue
        vals = {}
        for lab, f, typ, ci in cols:
            raw = r[ci] if ci < len(r) else None
            if raw is None or str(raw).strip() == '':
                continue
            if typ == 'num':
                try:
                    x = float(str(raw).strip().replace(',', ''))
                    if x < 0 or x != x:
                        raise ValueError
                    vals[f] = x
                except ValueError:
                    bad.append({'row': n, 'col': lab, 'value': str(raw)[:30], 'why': '不是有效的數字,這一格不導入', 'why_key': 'imp.why.badnum'})
            else:
                vals[f] = _cell_text(raw)
        key = (model, art)
        if key in seen:
            dups.append({'row': n, 'model': model, 'art': art, 'same_as_row': seen[key]})
            rows = [x for x in rows if (x['model'], x['art']) != key]      # 同一 Model+ART 出現多列:以最後一列為準
        seen[key] = n
        rows.append({'row': n, 'model': model, 'art': art, 'values': vals})
    wb.close()
    return {'rows': rows, 'bad': bad, 'dups': dups, 'ignored_cols': ignored, 'missing_cols': missing}


def summary_import_preview(actor, filename, data):
    """上傳 → 比對 → 預覽(★不寫任何資料;只存一份暫存等 manager 確認)。回 {ok, token, summary, unmatched, changes, ...}。"""
    import secrets
    try:
        parsed = _parse_import_xlsx(data)
    except Exception as e:
        return {'ok': False, 'error': '讀不懂這個檔案:%s' % e, 'error_key': 'imp.err.parse', 'error_args': {'e': str(e)}, 'code': 400}
    conn = get_conn()
    try:
        mid = {}
        for r in conn.execute('SELECT id, model_key FROM model'):
            mid[r['model_key']] = r['id']
        artset = {(r['model_id'], r['art']) for r in conn.execute('SELECT model_id, art FROM ob_articles WHERE model_id IS NOT NULL')}
        info = _summary_info_map(conn)
        matched, unmatched, changes = [], [], []
        for rec in parsed['rows']:
            m = mid.get(rec['model'])
            if m is None:
                unmatched.append({'row': rec['row'], 'model': rec['model'], 'art': rec['art'], 'why': '系統裡沒有這個 Model', 'why_key': 'imp.why.nomodel'})
                continue
            if (m, rec['art']) not in artset:
                unmatched.append({'row': rec['row'], 'model': rec['model'], 'art': rec['art'], 'why': '這個 Model 底下沒有掛這個 ART', 'why_key': 'imp.why.noart'})
                continue
            old = info.get((m, rec['art'])) or {}
            ch = []
            for f, newv in rec['values'].items():
                ov = old.get(f)
                same = (ov is not None and newv is not None and ((float(ov) == float(newv)) if isinstance(newv, float) else str(ov) == str(newv)))
                if not same:
                    ch.append({'row': rec['row'], 'model': rec['model'], 'art': rec['art'], 'field': f, 'label': _SUMMARY_LABEL[f],
                               'old': ov, 'new': newv, 'had_old': ov is not None})
            matched.append({'model_id': m, 'model': rec['model'], 'art': rec['art'], 'values': rec['values'], 'row': rec['row']})
            changes.extend(ch)
        token = secrets.token_hex(16)
        payload = {'matched': matched, 'changes': changes, 'unmatched': unmatched, 'total': len(parsed['rows']),
                   'bad': parsed['bad'], 'dups': parsed['dups']}
        conn.execute('DELETE FROM summary_import_pending WHERE created_at < datetime(\'now\',\'localtime\',\'-1 day\')')
        conn.execute('INSERT INTO summary_import_pending (token, actor, filename, payload) VALUES (?,?,?,?)',
                     (token, actor, filename, json.dumps(payload, ensure_ascii=False)))
        conn.commit()
    finally:
        conn.close()
    overwrite_n = sum(1 for c in changes if c['had_old'])
    return {'ok': True, 'token': token, 'filename': filename,
            'summary': {'total_rows': len(parsed['rows']), 'matched_rows': len(matched), 'unmatched_rows': len(unmatched),
                        'changed_cells': len(changes), 'overwrite_cells': overwrite_n, 'new_cells': len(changes) - overwrite_n,
                        'bad_cells': len(parsed['bad']), 'duplicate_rows': len(parsed['dups'])},
            'unmatched': unmatched[:300], 'changes': changes[:500], 'changes_total': len(changes),
            'bad': parsed['bad'][:100], 'dups': parsed['dups'][:50],
            'ignored_cols': parsed['ignored_cols'], 'missing_cols': parsed['missing_cols']}


def summary_import_commit(actor, role, token, mode):
    """manager / admin 確認後才真的寫入。mode:'overwrite'(整批覆蓋)| 'skip'(整批跳過已有值的格,只補空的)。
    ★匯入前自動備份整庫(備份不成就不寫);★整筆一個交易,任何一步失敗全部不寫入;★留匯入記錄。"""
    if mode not in ('overwrite', 'skip'):
        return {'ok': False, 'error': '請選「整批覆蓋」或「整批跳過」', 'error_key': 'imp.err.mode', 'code': 400}
    conn = get_conn()
    try:
        row = conn.execute('SELECT * FROM summary_import_pending WHERE token=?', (token or '',)).fetchone()
        if not row:
            return {'ok': False, 'error': '找不到這次的預覽(可能已經確認過、或已過期)。請重新上傳檔案。', 'error_key': 'imp.err.nopending', 'code': 404}
        pl = json.loads(row['payload'])
        filename = row['filename']
    finally:
        conn.close()
    # ① 先備份整庫(失敗就不往下寫 —— 規格 6-17)
    try:
        import db_backup
        bk = db_backup.backup(src=DB_PATH)
    except Exception as e:
        return {'ok': False, 'error': '匯入前自動備份沒成功,所以沒有匯入任何東西(%s)' % type(e).__name__, 'error_key': 'imp.err.backup', 'error_args': {'e': type(e).__name__}, 'code': 500}
    # ② 整筆交易
    conn = get_conn()
    try:
        conn.execute('BEGIN IMMEDIATE')
        applied = []
        by_key = {}
        for c in pl['changes']:
            by_key.setdefault((c['model'], c['art']), []).append(c)
        for rec in pl['matched']:
            mine = by_key.get((rec['model'], rec['art']), [])
            todo = [c for c in mine if (mode == 'overwrite' or not c['had_old'])]
            if not todo:
                continue
            cur = conn.execute('SELECT id FROM model_art_info WHERE model_id=? AND art=?', (rec['model_id'], rec['art'])).fetchone()
            if not cur:
                conn.execute('INSERT INTO model_art_info (model_id, art, updated_at, updated_by) VALUES (?,?,datetime(\'now\',\'localtime\'),?)',
                             (rec['model_id'], rec['art'], actor))
            for c in todo:
                f = c['field']
                assert f in _SUMMARY_LABEL                    # 欄名只能是白名單裡的(組 SQL 用)
                conn.execute('UPDATE model_art_info SET %s=?, updated_at=datetime(\'now\',\'localtime\'), updated_by=? WHERE model_id=? AND art=?' % f,
                             (c['new'], actor, rec['model_id'], rec['art']))
                applied.append(c)
        conn.execute("""INSERT INTO summary_import_log (actor, actor_role, filename, mode, total_rows, matched_rows, unmatched_rows, changed_cells, detail)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                     (actor, role, filename, mode, pl['total'], len(pl['matched']), len(pl['unmatched']), len(applied),
                      json.dumps({'changes': applied[:2000], 'unmatched': pl['unmatched'][:500], 'skipped_cells': len(pl['changes']) - len(applied),
                                  'backup': os.path.basename(str(bk.get('path', '')))}, ensure_ascii=False)))
        conn.execute('DELETE FROM summary_import_pending WHERE token=?', (token,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': '匯入失敗,整筆都沒有寫入(%s)' % type(e).__name__, 'error_key': 'imp.err.rollback', 'error_args': {'e': type(e).__name__}, 'code': 500}
    finally:
        conn.close()
    return {'ok': True, 'mode': mode, 'matched_rows': len(pl['matched']), 'unmatched_rows': len(pl['unmatched']),
            'changed_cells': len(applied), 'skipped_cells': len(pl['changes']) - len(applied),
            'backup': os.path.basename(str(bk.get('path', '')))}


def summary_import_log_list(limit=100):
    conn = get_conn()
    try:
        out = []
        for r in conn.execute('SELECT id, at, actor, actor_role, filename, mode, total_rows, matched_rows, unmatched_rows, changed_cells, detail '
                              'FROM summary_import_log ORDER BY id DESC LIMIT ?', (int(limit),)):
            d = dict(r)
            try:
                dd = json.loads(d.pop('detail') or '{}')
            except Exception:
                dd = {}
            d['changes'] = dd.get('changes', [])
            d['unmatched'] = dd.get('unmatched', [])
            d['skipped_cells'] = dd.get('skipped_cells', 0)
            out.append(d)
        return {'ok': True, 'log': out}
    except sqlite3.OperationalError:
        return {'ok': True, 'log': []}
    finally:
        conn.close()

# ══ LC 成本表(往來 008 / 009 / 010;2-10 第六節 條 7 改版、12-LC、13-LC)══════════════════════════════════
#   外部資料第二張表。上傳格式與流程照條 8~19(與上面導入表同一套:上傳 → 預覽不寫 → manager / admin 確認 → 先備份整庫 → 整筆交易 → 留記錄)。
#   與導入表不同的只有 12-LC:對不上的 Model + ART 照樣新增進 LC 表(不建 Model);LC 表有、這次檔案沒有的 → 不刪、不清值,列為「本次未提供」。
#   上傳檔本體不存(010 第四節):暫存只放解析結果,確認後刪;記錄只留檔名與 sha256。
LC_KEY_COLS = ('Model', 'Article ID')            # 對應鍵 = C 欄 Model + D 欄 Article ID(= ART;條 10)
LC_COLS = [                                      # 原檔 A~L 欄名逐字(第 2 列;008 第二項)→ 庫欄
    ('Update Outsole Tooling', 'tooling', 'text'), ('Article DESC', 'art_desc', 'text'),
    ('Total LC', 'total_lc', 'num'), ('Bottom', 'bottom', 'num'), ('Treatment', 'treatment', 'num'), ('CTB', 'ctb', 'num'),
    ('Cut', 'cut', 'num'), ('Stitching', 'stitching', 'num'), ('Stockffiting', 'stockfitting', 'num'), ('Assembly', 'assembly', 'num'),
]
LC_HEADERS = ['Update Outsole Tooling', 'Article DESC', 'Model', 'Article ID', 'Total LC', 'Bottom', 'Treatment', 'CTB',
              'Cut', 'Stitching', 'Stockffiting', 'Assembly']           # 範本 / 查詢表欄序 = 原檔 A~L,不重排(009 第二節)
_LC_LABEL = {f: lab for lab, f, _t in LC_COLS}
LC_SHEET = 'Sheet 1'                              # 008 第二節規則 1:只取 Sheet 1


def lc_template_bytes():
    """LC 表自己的空白範本(條 18):只有一列欄名,欄名 = A~L 第 2 列逐字。"""
    import io as _io
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = LC_SHEET
    ws.append(LC_HEADERS)
    for i in range(1, ws.max_column + 1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = 18
    buf = _io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _lc_cell_text(c):
    """一格 → 文字。數字格若格式是全 0(例 `00000`)→ 照格式補前導零(A 欄 Update Outsole Tooling 是代碼,不是數量)。"""
    v = c.value
    if v is None:
        return None
    fmt = getattr(c, 'number_format', '') or ''
    if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v) == int(v):
        s = str(int(v))
        if fmt and set(fmt) == {'0'}:
            s = s.zfill(len(fmt))
        return s
    t = str(v).strip()
    return t or None


def _lc_parse_xlsx(data):
    """讀 LC .xlsx。欄名列 = 第 1 列;第 1 列找不到 Model + Article ID 而第 2 列有 → 第 2 列(品牌原檔第 1 列是分組標題,008 第二節規則 2)。
    只取 A~L 那 12 個欄名(其餘忽略,條 8 / 規則 1);C 欄 Model 空白 → 不匯(規則 3);A 欄 = 00000 → 不匯(規則 4)。
    同一 Model + ART 重複 → 以最後一列為準;數值格解析不了 → 跳過該格列進預覽;空白格 = 沒給值(不清掉舊值)。"""
    import io as _io
    import openpyxl
    wb = openpyxl.load_workbook(_io.BytesIO(data), data_only=True, read_only=True)
    ws = wb[LC_SHEET] if LC_SHEET in wb.sheetnames else wb.worksheets[0]
    rows = list(ws.iter_rows())
    wb.close()
    if not rows:
        raise ValueError('檔案是空的:欄名列要有 Model 與 Article ID')
    hdr_row, idx = None, None
    for hr in (0, 1):
        if hr >= len(rows):
            break
        names = [(_lc_cell_text(c) or '') for c in rows[hr]]
        m = {}
        for i, n in enumerate(names):
            if n and n.casefold() not in m:
                m[n.casefold()] = i
        if all(k.casefold() in m for k in LC_KEY_COLS):
            hdr_row, idx = hr, m
            break
    if idx is None:
        raise ValueError('第 1、2 列都找不到必要欄名「Model」與「Article ID」(欄名要一字不差;順序不限)')
    names = [(_lc_cell_text(c) or '') for c in rows[hdr_row]]
    known = {h.casefold() for h in LC_HEADERS}
    ignored = [n for n in names if n and n.casefold() not in known]
    missing = [lab for lab, _f, _t in LC_COLS if lab.casefold() not in idx]
    cols = [(lab, f, typ, idx[lab.casefold()]) for lab, f, typ in LC_COLS if lab.casefold() in idx]
    im, ia = idx['model'], idx['article id']
    it = idx.get('update outsole tooling')
    out, bad, seen, dups = [], [], {}, []
    ex_model, ex_zero = [], []
    for n, r in enumerate(rows[hdr_row + 1:], start=hdr_row + 2):
        cells = list(r)
        if all(c.value is None or str(c.value).strip() == '' for c in cells):
            continue
        get = lambda i: _lc_cell_text(cells[i]) if (i is not None and i < len(cells)) else None
        model, art = get(im), get(ia)
        if not model:
            ex_model.append(n)                                   # 規則 3:Model 空白不匯
            continue
        if it is not None and get(it) == '00000':
            ex_zero.append(n)                                    # 規則 4:A 欄 00000 不匯
            continue
        if not art:
            bad.append({'row': n, 'col': 'Article ID', 'value': '', 'why': 'Article ID 是空的,這一列跳過', 'why_key': 'lc.why.noart'})
            continue
        vals = {}
        for lab, f, typ, ci in cols:
            c = cells[ci] if ci < len(cells) else None
            raw = None if c is None else c.value
            if raw is None or str(raw).strip() == '':
                continue
            if typ == 'num':
                try:
                    x = float(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else float(str(raw).strip().replace(',', ''))
                    if x != x or x in (float('inf'), float('-inf')):
                        raise ValueError
                    vals[f] = x
                except ValueError:
                    bad.append({'row': n, 'col': lab, 'value': str(raw)[:30], 'why': '不是有效的數字,這一格不匯入', 'why_key': 'imp.why.badnum'})
            else:
                vals[f] = _lc_cell_text(c)
        key = (model, art)
        if key in seen:
            dups.append({'row': n, 'model': model, 'art': art, 'same_as_row': seen[key]})
            out = [x for x in out if (x['model'], x['art']) != key]
        seen[key] = n
        out.append({'row': n, 'model': model, 'art': art, 'values': vals})
    return {'rows': out, 'bad': bad, 'dups': dups, 'ignored_cols': ignored, 'missing_cols': missing,
            'header_row': hdr_row + 1, 'excluded_model_blank': ex_model, 'excluded_tooling_zero': ex_zero}


def _lc_existing(conn):
    try:
        return {(r['model'], r['art']): dict(r) for r in conn.execute('SELECT * FROM lc_cost')}
    except sqlite3.OperationalError:
        return {}


def _lc_same(ov, nv):
    if ov is None or nv is None:
        return ov is None and nv is None
    if isinstance(nv, float):
        try:
            return float(ov) == nv                              # 存值逐位元比:不四捨五入
        except (TypeError, ValueError):
            return False
    return str(ov) == str(nv)


def lc_import_preview(actor, filename, data):
    """上傳 → 比對 → 預覽(★不寫 LC 表;只存一份解析結果等 manager 確認)。12-LC 四種情形逐列分類。"""
    import hashlib
    import secrets
    sha = hashlib.sha256(data).hexdigest()
    try:
        parsed = _lc_parse_xlsx(data)
    except Exception as e:
        return {'ok': False, 'error': '讀不懂這個檔案:%s' % e, 'error_key': 'imp.err.parse', 'error_args': {'e': str(e)}, 'code': 400}
    conn = get_conn()
    try:
        old = _lc_existing(conn)
        try:
            ie_keys = {(r['model_key'], r['art']) for r in conn.execute(
                'SELECT m.model_key AS model_key, a.art AS art FROM ob_articles a JOIN model m ON m.id = a.model_id')}
        except sqlite3.OperationalError:
            ie_keys = set()
        added, changes, upd_keys, unchanged = [], [], set(), 0
        for rec in parsed['rows']:
            key = (rec['model'], rec['art'])
            o = old.get(key)
            if o is None:
                added.append({'row': rec['row'], 'model': rec['model'], 'art': rec['art'], 'values': rec['values'],
                              'in_ie': key in ie_keys})
                continue
            ch = [{'row': rec['row'], 'model': rec['model'], 'art': rec['art'], 'field': f, 'label': _LC_LABEL[f],
                   'old': o.get(f), 'new': nv, 'had_old': o.get(f) is not None}
                  for f, nv in rec['values'].items() if not _lc_same(o.get(f), nv)]   # 13-LC:只比值欄,鍵不在 values 裡
            if ch:
                changes.extend(ch)
                upd_keys.add(key)
            else:
                unchanged += 1
        fkeys = {(r['model'], r['art']) for r in parsed['rows']}
        not_provided = [{'model': k[0], 'art': k[1]} for k in sorted(old) if k not in fkeys]   # 不刪、不清值、不標作廢
        token = secrets.token_hex(16)
        payload = {'added': added, 'changes': changes, 'updated_rows': len(upd_keys), 'unchanged_rows': unchanged,
                   'not_provided': not_provided, 'total': len(parsed['rows']), 'bad': parsed['bad'], 'dups': parsed['dups']}
        conn.execute('DELETE FROM lc_import_pending WHERE created_at < datetime(\'now\',\'localtime\',\'-1 day\')')
        conn.execute('INSERT INTO lc_import_pending (token, actor, filename, sha256, payload) VALUES (?,?,?,?,?)',
                     (token, actor, filename, sha, json.dumps(payload, ensure_ascii=False)))
        conn.commit()
    finally:
        conn.close()
    overwrite_n = sum(1 for c in changes if c['had_old'])
    return {'ok': True, 'token': token, 'filename': filename, 'sha256': sha, 'header_row': parsed['header_row'],
            'summary': {'total_rows': len(parsed['rows']), 'added_rows': len(added), 'updated_rows': len(upd_keys),
                        'unchanged_rows': unchanged, 'not_provided_rows': len(not_provided),
                        'changed_cells': len(changes), 'overwrite_cells': overwrite_n, 'new_cells': len(changes) - overwrite_n,
                        'not_in_ie_rows': sum(1 for a in added if not a['in_ie']),
                        'bad_cells': len(parsed['bad']), 'duplicate_rows': len(parsed['dups']),
                        'excluded_model_blank': len(parsed['excluded_model_blank']),
                        'excluded_tooling_zero': len(parsed['excluded_tooling_zero'])},
            'added': [{k: a[k] for k in ('row', 'model', 'art', 'in_ie')} for a in added[:300]],
            'changes': changes[:500], 'changes_total': len(changes),
            'not_provided': not_provided[:300],
            'bad': parsed['bad'][:100], 'dups': parsed['dups'][:50],
            'ignored_cols': parsed['ignored_cols'], 'missing_cols': parsed['missing_cols']}


def lc_import_commit(actor, role, token, mode):
    """manager / admin 確認後才寫。新增列一律寫;已有值的格照 mode(條 13:'overwrite' 整批覆蓋 | 'skip' 整批跳過已有值、只補空的)。
    ★先備份整庫(不成就不寫,條 17);★整筆一個交易;★「本次未提供」的列一筆都不碰(12-LC);★留記錄(條 14),上傳檔不存。"""
    if mode not in ('overwrite', 'skip'):
        return {'ok': False, 'error': '請選「整批覆蓋」或「整批跳過」', 'error_key': 'imp.err.mode', 'code': 400}
    conn = get_conn()
    try:
        row = conn.execute('SELECT * FROM lc_import_pending WHERE token=?', (token or '',)).fetchone()
        if not row:
            return {'ok': False, 'error': '找不到這次的預覽(可能已經確認過、或已過期)。請重新上傳檔案。', 'error_key': 'imp.err.nopending', 'code': 404}
        pl = json.loads(row['payload'])
        filename, sha = row['filename'], row['sha256']
    finally:
        conn.close()
    try:
        import db_backup
        bk = db_backup.backup(src=DB_PATH)
    except Exception as e:
        return {'ok': False, 'error': '匯入前自動備份沒成功,所以沒有匯入任何東西(%s)' % type(e).__name__, 'error_key': 'imp.err.backup', 'error_args': {'e': type(e).__name__}, 'code': 500}
    conn = get_conn()
    try:
        conn.execute('BEGIN IMMEDIATE')
        for a in pl['added']:
            fs = [f for f in a['values'] if f in _LC_LABEL]
            conn.execute('INSERT INTO lc_cost (model, art, %s created_at, created_by, updated_at, updated_by) VALUES (?, ?, %s '
                         'datetime(\'now\',\'localtime\'), ?, datetime(\'now\',\'localtime\'), ?)'
                         % (''.join(f + ', ' for f in fs), ''.join('?, ' for _ in fs)),
                         [a['model'], a['art']] + [a['values'][f] for f in fs] + [actor, actor])
        applied = []
        for c in pl['changes']:
            if mode == 'skip' and c['had_old']:
                continue
            f = c['field']
            assert f in _LC_LABEL                                   # 欄名只能是白名單(組 SQL 用);鍵欄不在白名單 → 13-LC 改不到鍵
            conn.execute('UPDATE lc_cost SET %s=?, updated_at=datetime(\'now\',\'localtime\'), updated_by=? WHERE model=? AND art=?' % f,
                         (c['new'], actor, c['model'], c['art']))
            applied.append(c)
        conn.execute("""INSERT INTO lc_import_log (actor, actor_role, filename, sha256, mode, total_rows, added_rows, updated_rows,
                        unchanged_rows, not_provided_rows, changed_cells, detail) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (actor, role, filename, sha, mode, pl['total'], len(pl['added']), len({(c['model'], c['art']) for c in applied}),
                      pl['unchanged_rows'], len(pl['not_provided']), len(applied),
                      json.dumps({'changes': applied[:2000], 'added': [{'model': a['model'], 'art': a['art']} for a in pl['added'][:2000]],
                                  'not_provided': pl['not_provided'][:2000], 'skipped_cells': len(pl['changes']) - len(applied),
                                  'backup': os.path.basename(str(bk.get('path', '')))}, ensure_ascii=False)))
        conn.execute('DELETE FROM lc_import_pending WHERE token=?', (token,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        return {'ok': False, 'error': '匯入失敗,整筆都沒有寫入(%s)' % type(e).__name__, 'error_key': 'imp.err.rollback', 'error_args': {'e': type(e).__name__}, 'code': 500}
    finally:
        conn.close()
    return {'ok': True, 'mode': mode, 'added_rows': len(pl['added']), 'updated_rows': len({(c['model'], c['art']) for c in applied}),
            'unchanged_rows': pl['unchanged_rows'], 'not_provided_rows': len(pl['not_provided']),
            'changed_cells': len(applied), 'skipped_cells': len(pl['changes']) - len(applied),
            'backup': os.path.basename(str(bk.get('path', '')))}


def lc_import_log_list(limit=100):
    conn = get_conn()
    try:
        out = []
        for r in conn.execute('SELECT id, at, actor, actor_role, filename, sha256, mode, total_rows, added_rows, updated_rows, unchanged_rows, '
                              'not_provided_rows, changed_cells, detail FROM lc_import_log ORDER BY id DESC LIMIT ?', (int(limit),)):
            d = dict(r)
            try:
                dd = json.loads(d.pop('detail') or '{}')
            except Exception:
                dd = {}
            d['changes'] = dd.get('changes', [])
            d['skipped_cells'] = dd.get('skipped_cells', 0)
            out.append(d)
        return {'ok': True, 'log': out}
    except sqlite3.OperationalError:
        return {'ok': True, 'log': []}
    finally:
        conn.close()


def lc_query(model='', art='', desc=''):
    """查詢表(009 第二節):三個條件任一可空、可併用(交集);各自「包含比對、不分大小寫」。
    排序 Model 升冪、同 Model 內 Article ID 升冪。數值原樣回(不四捨五入、不補零);空值回 None(畫面顯示「—」)。"""
    conds = [(f, (v or '').strip().casefold()) for f, v in (('model', model), ('art', art), ('art_desc', desc))]
    conn = get_conn()
    try:
        try:
            allrows = [dict(r) for r in conn.execute('SELECT model, art, tooling, art_desc, total_lc, bottom, treatment, ctb, cut, stitching, '
                                                     'stockfitting, assembly FROM lc_cost')]
        except sqlite3.OperationalError:
            allrows = []
    finally:
        conn.close()
    hit = [r for r in allrows if all((not q) or (q in (r.get(f) or '').casefold()) for f, q in conds)]
    hit.sort(key=lambda r: (r['model'], r['art']))
    return {'ok': True, 'total': len(allrows), 'count': len(hit), 'rows': hit, 'headers': LC_HEADERS}


def __getattr__(name):
    """模組層動態屬性(PEP 562):`CUTTING_ZONES_SPEC` / `ZONES_FALLBACK` 不再是常數,而是即時從分區清單來源導出(1045 條 3)。"""
    if name == 'CUTTING_ZONES_SPEC':
        return list(ie_zones_for('cutting'))
    if name == 'ZONES_FALLBACK':
        return {sg: list(ie_zones_for(sg)) for sg in ('stitching', 'assembly', 'stf')}
    raise AttributeError('module %r has no attribute %r' % (__name__, name))
