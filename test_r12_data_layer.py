# -*- coding: utf-8 -*-
r"""R12 資料層 D1–D4 驗收 —— 在**真形狀庫拋棄式副本**上實跑，不是在空庫上演。

跑法（cwd ＝ 工作樹根）：
    set ATLAS_FIXTURE_DB=C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db
    python test_r12_data_layer.py

★**側算基準（oracle）從哪來**（TEST_DOCTRINE 問一）：
  不從系統回應反推。三個基準各有獨立來源——
  ① **零損失的 oracle ＝ 動手之前的自己**：先在唯讀連線上算好 S0（逐表列數＋逐格 sha256，
     只取「動手前就存在的欄」），之後每一個狀態都回頭跟 S0 對，而不是跟系統事後回報的數字對。
  ② **孤兒數的 oracle ＝ 獨立 SQL 反查**（`NOT EXISTS (SELECT 1 FROM 父 WHERE …)`），
     不讀 `PRAGMA foreign_key_check`——那是被測物自己的說法。
  ③ **「該不該有 FK」的 oracle ＝ `RELATIONS` 這張機械枚舉的關聯清單**（R25 不變式），
     不是「掃到幾張表有 FK」這種會隨實作漂移的數字。

★**紅向怎麼做**（TEST_DOCTRINE 問二）：本檔內建三條（D1-前d 遷移前孤兒確實寫得進去、
  D2-6 回退後保護確實消失、D2-10 S1/S2 的 DDL 必須不同），
  檔外另有 `_qc11_redproof_r12.py` 做**檔案層真突變**（抽掉 FK／搬漏一列／拿掉回退順序保護／
  拿掉還原來源閘），每一個突變都必須讓對應斷言轉紅，還原後 sha256 逐位元複驗。

★口徑（R10，先講清楚免得被當成真庫統計）：
  下面所有「實得列數」都是 **`me129_atlas.db.db` 這份 129 現場庫快照**的數字，
  不是本機資料、也不是即時的正式庫。副本一律建在 **repo 外**（R1：真資料不進工作區），
  跑完刪除；來源以 `mode=ro&immutable=1` 開，全程零寫入（X-1 逐項舉證）。

★為什麼一定要用真形狀庫而不是合成庫（本檔由來）：
  D1 一開始是在**空的全新庫**上探的，結論是「ob_articles 的孤兒擋得住」。
  搬到 129 真形狀庫上實得是**擋不住**——129 的 `ob_articles` DDL 是
  `CREATE TABLE "ob_articles"`（引號 ＝ 曾被 ALTER TABLE RENAME 重建），**FK 已經掉了**。
  同一支探針、同一份程式碼，兩個環境兩個答案。R21：**換環境視同未測。**

★關於「零損失」的口徑（第一版寫錯過，記在這裡免得下一棒再錯一次）：
  第一版拿「apply_all 之後」直接比「apply_all 之前」的整表指紋，判紅。
  **判紅是對的，但紅的是斷言不是系統**——apply_all 同時套了 M022/M030/M031/M032，
  那幾支本來就會 `ADD COLUMN`（ob_articles.model_id、ie_process 的 post_*_act…），
  欄變了指紋當然變。R2 的原文是「**逐格對舊欄**」——∴ 正確口徑是
  **只比對「動手之前就存在的那些欄」**。本版即照此比。
  兩個狀態要能比，前提是它們**可公度**；拿不可公度的兩份去比，紅得再大聲也沒有意義。
"""
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
FIXTURE = os.environ.get(
    'ATLAS_FIXTURE_DB',
    r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
_SB = r'D:\smartpn-secrets\sandbox'
WORKDIR = os.path.join(_SB if os.path.isdir(_SB) else tempfile.gettempdir(),
                       'r12_%d' % os.getpid())
DB = os.path.join(WORKDIR, 'r12_work.db')
BK = os.path.join(WORKDIR, 'backup')

R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
OBS_PRE = []    # 遷移前真塞孤兒的實際結果(紅向 D1-前d 的觀測值)
OBS_POS = []    # 遷移後 D1-4 的實際結果(正向觀測值)


def _orow(lab, wrote, m):
    return ('D1-4:' + lab, (not wrote) and 'FOREIGN KEY' in m.upper(), (bool(wrote), 'FOREIGN KEY' in m.upper()))


def _v(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('  <- %s' % detail) if detail else ''))
    return bool(ok)


def h(title):
    print('\n' + '-' * 96)
    print('-- %s' % title)
    print('-' * 96)


# ── 關聯清單：機械枚舉（R25 不變式，不是手寫快照）──────────────────────────────
RELATIONS = [
    ('ob_articles', 'header_id', 'ob_header', 'id'),
    ('ob_epph', 'header_id', 'ob_header', 'id'),
    ('ob_rows', 'header_id', 'ob_header', 'id'),
    ('ie_stage', 'header_id', 'ob_header', 'id'),
    ('ie_process', 'header_id', 'ob_header', 'id'),
    ('ie_process', 'stage_id', 'ie_stage', 'id'),
    ('ie_process_group', 'header_id', 'ob_header', 'id'),
    ('ie_process_group', 'stage_id', 'ie_stage', 'id'),
    ('ie_edit_log', 'process_id', 'ie_process', 'id'),
    ('ie_edit_log', 'stage_id', 'ie_stage', 'id'),
    ('ie_review', 'header_id', 'ob_header', 'id'),
    ('ie_review', 'stage_id', 'ie_stage', 'id'),
    ('lock_history', 'header_id', 'ob_header', 'id'),
    ('lock_history', 'stage_id', 'ie_stage', 'id'),
    ('ie_assignments', 'header_id', 'ob_header', 'id'),
    ('ie_assignments', 'user_id', 'sys_users', 'id'),
    ('allocation_item', 'header_id', 'ob_header', 'id'),
    ('model_ie_process', 'model_id', 'model', 'id'),
]

REBUILT = ['ob_articles', 'ob_epph', 'ob_rows', 'ie_stage', 'ie_process',
           'ie_process_group', 'ie_edit_log', 'ie_review', 'lock_history',
           'ie_assignments', 'allocation_item', 'model_ie_process']

# 塞孤兒列時，帶 CHECK 的欄要給合法值——不然擋下它的是 CHECK 不是 FK，
# 那條斷言就變成「測到別的東西」（假綠的近親：測對了結果、測錯了原因）。
PROBE_VALUES = {('ie_process', 'segment'): 'cutting'}

NO_PARENT = {
    'model': '頂層實體（鞋型名→Model→ART 的中間層，其上無表可指）',
    'ob_header': '頂層實體（版本×ART×EOLR 的儲存鍵本體）',
    'sys_users': '頂層實體（帳號表）',
    'ds04_orders': '匯入來的製令；R15 明定「對不到 IE 紅底但**不擋單**」→ '
                   '對 art 加 FK 會把「不擋單」這條規則反過來，是錯的',
}


def fp(conn, table, cols=None):
    """(列數, 逐格 sha256)。cols 給了就只比那些欄（R2「逐格對舊欄」）。"""
    have = [r[1] for r in conn.execute('PRAGMA table_info("%s")' % table)]
    if not have:
        return None, None
    use = [c for c in (cols or have) if c in have]
    d = hashlib.sha256()
    d.update(('|'.join(use) + '\n').encode('utf-8'))
    n = 0
    for row in conn.execute('SELECT %s FROM "%s" ORDER BY rowid'
                            % (','.join('"%s"' % c for c in use), table)):
        d.update(repr(tuple(row)).encode('utf-8'))
        d.update(b'\x1e')
        n += 1
    return n, d.hexdigest()


def cols_of(conn, tables):
    return {t: [r[1] for r in conn.execute('PRAGMA table_info("%s")' % t)]
            for t in tables}


def snap(conn, tables, colmap=None):
    return {t: fp(conn, t, (colmap or {}).get(t)) for t in tables}


def ddl_sha(conn, tables):
    out = {}
    for t in tables:
        r = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
                         (t,)).fetchone()
        out[t] = hashlib.sha256((r[0] or '').encode('utf-8')).hexdigest() if r else None
    return out


def tables_of(conn):
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def orphan_counts(conn, only=None):
    out = {}
    tabs = tables_of(conn)
    for ct, cc, pt, pc in RELATIONS:
        if only is not None and (ct, cc) not in only:
            continue
        if ct not in tabs or pt not in tabs:
            continue
        if cc not in [r[1] for r in conn.execute('PRAGMA table_info("%s")' % ct)]:
            continue
        out[(ct, cc)] = conn.execute(
            'SELECT COUNT(*) FROM "%s" x WHERE x."%s" IS NOT NULL AND NOT EXISTS'
            ' (SELECT 1 FROM "%s" p WHERE p."%s"=x."%s")' % (ct, cc, pt, pc, cc)
        ).fetchone()[0]
    return out


def has_fk(conn, ct, cc, pt):
    return any(f[3] == cc and f[2] == pt
               for f in conn.execute('PRAGMA foreign_key_list("%s")' % ct))


def try_orphan(conn, ct, cc):
    """真塞一筆孤兒列。回傳 (寫進去了?, 訊息)。一律 rollback，不留痕。"""
    BOGUS = 987654321
    names, vals = [], []
    for r in conn.execute('PRAGMA table_info("%s")' % ct):
        nm, typ, notnull, dflt, pk = r[1], (r[2] or ''), r[3], r[4], r[5]
        if pk:
            continue
        if nm == cc:
            names.append(nm); vals.append(BOGUS); continue
        if notnull and dflt is None:
            names.append(nm)
            if (ct, nm) in PROBE_VALUES:
                vals.append(PROBE_VALUES[(ct, nm)])
            elif 'INT' in typ.upper() or 'REAL' in typ.upper():
                vals.append(1)
            else:
                vals.append('R12PROBE')
    try:
        conn.execute('INSERT INTO "%s" (%s) VALUES (%s)'
                     % (ct, ','.join('"%s"' % n for n in names),
                        ','.join('?' * len(names))), vals)
        conn.rollback()
        return True, '★寫得進去'
    except sqlite3.IntegrityError as e:
        conn.rollback()
        return False, str(e)[:70]
    except Exception as e:
        conn.rollback()
        return True, '%s: %s（★不是 FK 擋的）' % (type(e).__name__, str(e)[:60])


def main():
    os.makedirs(WORKDIR, exist_ok=True)
    os.makedirs(BK, exist_ok=True)
    print('=' * 96)
    print('R12 資料層 D1–D4 驗收（真形狀庫拋棄式副本）')
    print('=' * 96)
    print('  來源 fixture : %s' % FIXTURE)
    print('  工作副本     : %s' % DB)

    h('前提自證（前提不成立的話，底下每一條都是空測）')
    if not ck('P-1 真形狀庫 fixture 存在', os.path.exists(FIXTURE), FIXTURE):
        print('\n★fixture 不在 → 本檔無法舉證，據實判紅，不改用空庫假裝測過。')
        return 1
    ck('P-2 ★工作副本在 repo 外（R1：真資料不進工作區）',
       not os.path.abspath(DB).lower().startswith(ROOT.lower()), 'ROOT=%s' % ROOT)

    src_mtime, src_size = os.path.getmtime(FIXTURE), os.path.getsize(FIXTURE)
    shutil.copy2(FIXTURE, DB)
    for s in ('-wal', '-shm'):
        if os.path.exists(DB + s):
            os.remove(DB + s)

    os.environ['ATLAS_DB'] = DB
    os.environ['ATLAS_BACKUP_DIR'] = BK
    sys.path.insert(0, FB)
    import importlib
    import migrate
    import database as db
    importlib.reload(migrate)
    importlib.reload(db)
    ck('P-3 migrate/database 都指到副本（不是正式庫）',
       migrate.DB == DB and db.DB_PATH == DB, 'migrate.DB=%s' % migrate.DB)
    ck('P-4 migrate 備份目錄指到 repo 外（否則真資料會被備份進工作區）',
       migrate.BACKUP == BK, migrate.BACKUP)

    # ══ S0：動手之前 ═══════════════════════════════════════════════════════
    h('D1-前 遷移前的現況（＝缺口的基準線）')
    c = sqlite3.connect(DB)
    c.execute('PRAGMA foreign_keys=ON')
    tabs0 = tables_of(c)
    present0 = [t for t in REBUILT if t in tabs0]
    COLS0 = cols_of(c, present0)                  # ★「舊欄」＝日後逐格對帳的口徑
    S0 = snap(c, present0, COLS0)
    S0_ddl = ddl_sha(c, present0)
    orph0 = orphan_counts(c)
    fk0 = sum(1 for t in tabs0
              if c.execute('PRAGMA foreign_key_list("%s")' % t).fetchall())
    ck('D1-前a 遷移前有 FK 定義的表數（基準線）', True, '%d 張 / 共 %d 張表' % (fk0, len(tabs0)))
    ck('D1-前b ★遷移前既有孤兒列（不是本批造成的，是本批要**保住**的證據）', True,
       '共 %d 筆：%s' % (sum(orph0.values()),
                       {'%s.%s' % k: v for k, v in orph0.items() if v}))
    noblock = ['%s.%s' % (ct, cc) for ct, cc, pt, pc in RELATIONS
               if ct in tabs0 and pt in tabs0 and not has_fk(c, ct, cc, pt)]
    ck('D1-前c ★遷移前沒有 FK 定義的關聯數（＝孤兒寫得進去的那些）', True,
       '%d 條' % len(noblock))
    wrote0 = []
    for lab in ('ie_stage.header_id', 'ie_process.header_id'):
        _w, _m = try_orphan(c, *lab.split('.'))
        OBS_PRE.append(_orow(lab, _w, _m))
        if _w:
            wrote0.append(lab)
    ck('D1-前d ★遷移前真塞孤兒列：確實寫得進去（＝這批不是在修一個不存在的病）',
       len(wrote0) == 2, '寫得進去的：%s' % wrote0)
    c.close()

    # ══ S1：套用全部 migration ═════════════════════════════════════════════
    h('D1 補外鍵（真塞孤兒列，不只看 schema）')
    migrate._backup()
    conn = sqlite3.connect(DB)
    migrate.apply_all(conn, verbose=False)
    conn.commit()
    conn.close()

    c = sqlite3.connect(DB)
    c.execute('PRAGMA foreign_keys=ON')
    tabs1 = tables_of(c)
    present1 = [t for t in REBUILT if t in tabs1]

    S1_old = snap(c, present0, COLS0)
    lost = [t for t in present0 if S1_old[t] != S0[t]]
    ck('D1-1 ★零損失：重建表**逐格對舊欄**（列數＋sha256）前後完全相同',
       not lost, ('對不上：%s' % lost) if lost else
       '逐表實得 ' + ', '.join('%s=%d列' % (t, S1_old[t][0]) for t in present0))

    orph1 = orphan_counts(c, only=set(orph0))
    ck('D1-2 ★既有孤兒列原地保留（R2 只加不改：刪掉＝抹掉證據、也回不去）',
       orph1 == orph0, '前 %d 筆 → 後 %d 筆（逐條相同 ＝ %s）'
       % (sum(orph0.values()), sum(orph1.values()), orph1 == orph0))

    miss_fk = ['%s.%s' % (ct, cc) for ct, cc, pt, pc in RELATIONS
               if ct in tabs1 and pt in tabs1 and not has_fk(c, ct, cc, pt)]
    ck('D1-3 ★關聯清單逐條都有 FK 定義（共 %d 條）' % len(RELATIONS),
       not miss_fk, ('仍缺：%s' % miss_fk) if miss_fk else '全數到位')

    h('D1-4 逐條關聯真塞孤兒列 —— 每一條都必須被 FK 擋')
    for ct, cc, pt, pc in RELATIONS:
        if ct not in tabs1 or pt not in tabs1:
            ck('D1-4[%s.%s → %s.%s]' % (ct, cc, pt, pc), False, '表不存在，無法舉證')
            continue
        wrote, m = try_orphan(c, ct, cc)
        OBS_POS.append(_orow('%s.%s' % (ct, cc), wrote, m))
        ck('D1-4[%s.%s → %s.%s] 孤兒被擋' % (ct, cc, pt, pc),
           (not wrote) and 'FOREIGN KEY' in m.upper(), m)
    # 紅向框架:D1-前d = 「沒有本批 FK(遷移前)」那個狀態下同一支 try_orphan 的實際結果
    _base = RF.observations(OBS_POS)
    for lab in ('ie_stage.header_id', 'ie_process.header_id'):
        _v(RF.judge('D1-前d 遷移前(無 FK)真塞孤兒 %s' % lab, 'D1-4:' + lab, _base, OBS_PRE))

    h('D1-5 唯一鍵 ／ D1-6 CASCADE ／ D1-7 例外清單自證')
    hid, nm = c.execute('SELECT header_id, stage_name FROM ie_stage LIMIT 1').fetchone()
    try:
        c.execute('INSERT INTO ie_stage (header_id,stage_name) VALUES (?,?)', (hid, nm))
        c.rollback()
        ck('D1-5 ie_stage 同 header 同名版本被唯一鍵擋', False, '★寫得進去')
    except sqlite3.IntegrityError as e:
        c.rollback()
        ck('D1-5 ie_stage 同 header 同名版本被唯一鍵擋',
           'UNIQUE' in str(e).upper(), str(e)[:70])

    c.execute("INSERT INTO ob_header (model_name,eolr,run,created_at,updated_at) "
              "VALUES ('R12-CASCADE-PROBE',60,1,datetime('now'),datetime('now'))")
    nh = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    c.execute("INSERT INTO ie_stage (header_id,stage_name) VALUES (?,'探針版')", (nh,))
    ns = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    c.execute("INSERT INTO ie_process (header_id,art,segment,zone,stage,seq,stage_id) "
              "VALUES (?,'R12ART','cutting','裁斷機',1,1,?)", (nh, ns))
    c.execute("INSERT INTO ob_articles (header_id,art) VALUES (?,'R12ART')", (nh,))
    c.commit()
    kids = ('ie_stage', 'ie_process', 'ob_articles')
    pre = {t: c.execute('SELECT COUNT(*) FROM "%s" WHERE header_id=?' % t,
                        (nh,)).fetchone()[0] for t in kids}
    ck('D1-6a 前提：探針 header 底下真的有子列（沒有的話下一條是空測）',
       all(v > 0 for v in pre.values()), str(pre))
    c.execute('DELETE FROM ob_header WHERE id=?', (nh,))
    c.commit()
    post = {t: c.execute('SELECT COUNT(*) FROM "%s" WHERE header_id=?' % t,
                         (nh,)).fetchone()[0] for t in kids}
    ck('D1-6b ★刪父列 → 子列 CASCADE 零殘留（先前刪了會留孤兒）',
       all(v == 0 for v in post.values()), str(post))

    for t, why in NO_PARENT.items():
        if t not in tabs1:
            ck('D1-7[%s] 例外自證' % t, False, '表不存在，無法舉證')
            continue
        n = len(c.execute('PRAGMA foreign_key_list("%s")' % t).fetchall())
        ck('D1-7[%s] 例外自證：確實無父表可指 → FK 數 ＝ 0' % t, n == 0,
           '實得 %d；理由：%s' % (n, why))

    S1_ddl = ddl_sha(c, present1)
    C1 = cols_of(c, present1)
    c.close()

    # ══ D2：回退 ═════════════════════════════════════════════════════════
    h('D2 migration 回退（先前完全沒有這個機制）')
    # 紅向修理(工單 20261017 第一段 預防一;fix_C 第 10、11 筆):
    #   本段寫成時 M033 是最後一支,D2 直接對「套完全部 migration」的庫回退一支。
    #   之後 MIGRATIONS 一路長到 M064(migrate.py M034 起,commit 7ce82d8 起陸續加入),而:
    #     · M060/M061/M062 的 down 明文為空(migrate.py desc「可回退:down 為空」)→ rollback_one 照合約拒絕;
    #     · M063/M064 的 down 是 DROP COLUMN / DROP TABLE,被 _check_safe 擋 → rollback_one 直接丟 ValueError
    #       (上一輪就是在這裡中斷,D2-6 / D2-10 兩個紅向沒跑到)。
    #   ⇒ 「在全套庫上回退到 M033」在現行碼下結構上不可能,舊前提「M033 是最後一支」是測試落後於 MIGRATIONS。
    #   修法:D2 改在【同一份 fixture 的另一個拋棄式副本】上只套到 M033 為止(測試端暫時截短 migrate.MIGRATIONS,
    #   產品碼一字不動),讓 M033 真的是最後一支;正向觀測值也在同一份副本、回退前取,破壞 = 產品 rollback_one 本身。
    #   D1 / D3 / D4 照舊在全套庫 DB 上跑,不受影響。
    DB2 = os.path.join(WORKDIR, 'r12_d2_upto_M033.db')
    shutil.copy2(FIXTURE, DB2)
    for s in ('-wal', '-shm'):
        if os.path.exists(DB2 + s):
            os.remove(DB2 + s)
    _ALL_MIG = migrate.MIGRATIONS
    _cut = next(i for i, m in enumerate(_ALL_MIG) if m['id'] == 'M033')
    _later = [m['id'] for m in _ALL_MIG[_cut + 1:]]
    ck('D2-pre 前提：MIGRATIONS 裡 M033 之後還有 %d 支(＝為什麼不能在全套庫上回退 M033)' % len(_later),
       True, '之後:%s…%s' % (_later[:2], _later[-2:]))
    migrate.MIGRATIONS = _ALL_MIG[:_cut + 1]
    try:
        conn = sqlite3.connect(DB2)
        migrate.apply_all(conn, verbose=False)
        conn.commit()
        conn.close()
        c = sqlite3.connect(DB2)
        c.execute('PRAGMA foreign_keys=ON')
        tabs2 = tables_of(c)
        present2 = [t for t in REBUILT if t in tabs2]
        S1_ddl = ddl_sha(c, present2)
        C1 = cols_of(c, present2)
        w_pos, m_pos = try_orphan(c, 'ie_stage', 'header_id')
        OBS_D2 = [_orow('ie_stage.header_id', w_pos, m_pos)]       # 正向:同一副本、回退前
        ck('D2-pre2 前提：只套到 M033 的副本上,孤兒 ie_stage.header_id 被 FK 擋(正向)',
           (not w_pos) and 'FOREIGN KEY' in m_pos.upper(), m_pos)
        c.close()

        conn = sqlite3.connect(DB2)
        ids1 = migrate.applied_ids(conn)
        ck('D2-0 前提：M033 目前是已套用的最後一支', ids1[-1] == 'M033', '尾三支 %s' % ids1[-3:])
        ok, msg = migrate.rollback_one(conn, 'M001')
        ck('D2-1 ★拒絕跳號回退（只准退最後一支）', (not ok) and 'M001' in msg, msg[:80])
        ok, msg = migrate.rollback_one(conn)
        rb_ok, rb_msg = ok, msg
        ck('D2-2 ★實際演練回退一次：M033 回退成功', ok, msg)
        conn.close()

        c = sqlite3.connect(DB2)
        c.execute('PRAGMA foreign_keys=ON')
        S2_ddl = ddl_sha(c, present2)
        S2 = snap(c, present2, C1)
        still = ['%s.%s' % (ct, cc) for ct, cc, pt, pc in RELATIONS
                 if ct in tabs2 and has_fk(c, ct, cc, pt)]
        ck('D2-3 回退後：本批加的 FK 全部消失（不是「說退了」而已）',
           not still, ('殘留：%s' % still) if still else '%d 條全數移除' % len(RELATIONS))
        ck('D2-4 回退零損失：資料**逐格對舊欄**與回退前相同',
           all(S2[t] == snap(c, [t], C1)[t] for t in present2)
           and all(fp(c, t, COLS0.get(t))[1] == S0[t][1] for t in present0),
           '與 S0 逐格相同')
        ck('D2-5 schema_migrations 內 M033 已移除',
           'M033' not in set(migrate.applied_ids(c)))
        wrote, m = try_orphan(c, 'ie_stage', 'header_id')
        _v(RF.judge('D2-6 回退一支 migration 後真塞孤兒 ie_stage.header_id', 'D1-4:ie_stage.header_id',
                    RF.observations(OBS_D2), [_orow('ie_stage.header_id', wrote, m)],
                    None if rb_ok else '破壞沒下成功:rollback_one 沒回退成功(%s)' % str(rb_msg)[:80]))
        ck('D2-6 ★紅向：回退**真的**把保護拿掉了（孤兒又寫得進去 → 前面那些綠不是永遠綠）',
           wrote, m)
        c.close()

        conn = sqlite3.connect(DB2)
        ok, msg = migrate.rollback_one(conn)
        ck('D2-7 ★沒有宣告 down 的 migration → 明講拒絕（不是靜默當成功）',
           (not ok) and ('down' in msg), msg[:90])
        conn.close()

        conn = sqlite3.connect(DB2)
        migrate.apply_all(conn, verbose=False)
        conn.commit()
        conn.close()
        c = sqlite3.connect(DB2)
        c.execute('PRAGMA foreign_keys=ON')
        S3_ddl = ddl_sha(c, present2)
        ck('D2-8 ★再前進：DDL 與第一次套用後**逐位元相同**（可前進→可回退→可再前進）',
           S3_ddl == S1_ddl, '%d 張表 DDL sha256 全等' % len(present2))
        ck('D2-9 ★三趟之後資料仍逐格對得上舊欄（零損失不是只在第一趟成立）',
           all(fp(c, t, COLS0.get(t))[1] == S0[t][1] for t in present0))
        _v(RF.judge('D2-10 回退後 DDL', 'DDL==S1', RF.observations([('DDL==S1', True, S1_ddl)]),
                    [('DDL==S1', S2_ddl == S1_ddl, S2_ddl)],
                    None if rb_ok else '破壞沒下成功:rollback_one 沒回退成功(%s)' % str(rb_msg)[:80]))
        ck('D2-10 ★S1 與 S2 的 DDL 必須不同（相同就代表回退根本沒作用 ＝ 前面全是空測）',
           S1_ddl != S2_ddl,
           '不同的表 %d 張' % sum(1 for t in present2 if S1_ddl[t] != S2_ddl[t]))
        c.close()
    finally:
        migrate.MIGRATIONS = _ALL_MIG        # 截短只限 D2;之後 D3/D4 用回完整清單
    c = sqlite3.connect(DB)                  # D4 段開頭會 c.close() 這個連線(沿用原結構)

    # ══ D4：交易一致性 ═══════════════════════════════════════════════════
    h('D4 交易一致性（先定義「整筆 rollback」的邊界，再驗）')
    print('   邊界定義（實查後才寫，不是推定）：')
    print('     ① **單列原子性** ＝ 一次 PUT 內部的多個寫入要嘛全進要嘛全不進。')
    print('     ② **整張表原子性** ＝ 畫面按一次「儲存」的 N 列要嘛全進要嘛全不進。')
    src = open(os.path.join(ROOT, 'ie_model_edit.html'), encoding='utf-8').read()
    flat = ''.join(src.split())          # 去掉全部空白再比，才不會被換行/縮排騙
    per_row = ('for(constrofrows){' in flat
               and "'/api/model/'+MODEL_ID+'/ie_row',{method:'PUT'" in flat)
    ck('D4-0a 實查：`saveAll()` 是**逐列 PUT**（一列一個 request）', per_row,
       '原文：for(const r of rows){ await api(…/ie_row, {method:"PUT"}) }')
    app = open(os.path.join(FB, 'app.py'), encoding='utf-8').read()
    batch = [k for k in ('ie_rows', 'ie_row_batch', 'ie_rows_bulk', 'bulk_ie_row')
             if "'/api/model/<int:model_id>/%s'" % k in app]
    ck('D4-0b ★實查：**現行沒有批次端點** → 「整張表原子性」在結構上不存在（缺口，回報）',
       not batch, '掃到的批次端點：%s（空 ＝ 沒有）' % batch)

    c.close()
    conn = sqlite3.connect(DB)
    conn.execute('PRAGMA foreign_keys=ON')
    hdr = conn.execute('SELECT id FROM ob_header LIMIT 1').fetchone()[0]
    sid = conn.execute('SELECT id FROM ie_stage WHERE header_id=?', (hdr,)).fetchone()
    n_stage_before = conn.execute('SELECT COUNT(*) FROM ie_stage WHERE header_id=?',
                                  (hdr,)).fetchone()[0]
    n_proc_before = conn.execute('SELECT COUNT(*) FROM ie_process WHERE header_id=?',
                                 (hdr,)).fetchone()[0]
    # 用真的 DB 觸發器在**交易中途**引爆：這是真拋錯，不是 mock
    conn.execute("CREATE TRIGGER r12_boom BEFORE INSERT ON ie_process "
                 "WHEN NEW.header_id=%d BEGIN SELECT RAISE(ABORT,'R12 injected'); END"
                 % hdr)
    conn.commit()
    conn.close()
    ck('D4-1a 前提：該 header 底下真的有版本與工序可複製（沒有的話下一條是空測）',
       sid is not None and n_proc_before > 0,
       'stage=%s, ie_process=%d 列' % (sid and sid[0], n_proc_before))

    importlib.reload(db)
    res = db.create_ie_stage(hdr, 'R12-中途拋錯版')
    conn = sqlite3.connect(DB)
    n_stage_after = conn.execute('SELECT COUNT(*) FROM ie_stage WHERE header_id=?',
                                 (hdr,)).fetchone()[0]
    leftover = conn.execute("SELECT COUNT(*) FROM ie_stage WHERE stage_name=?",
                            ('R12-中途拋錯版',)).fetchone()[0]
    n_proc_after = conn.execute('SELECT COUNT(*) FROM ie_process WHERE header_id=?',
                                (hdr,)).fetchone()[0]
    ck('D4-1b 前提：中途真的炸了（沒炸的話下面「零殘留」是空測）',
       (not res.get('ok')) and 'R12 injected' in str(res.get('error', '')),
       '回傳 %s' % str(res)[:90])
    ck('D4-2 ★單列/單次呼叫的整筆 rollback：中途拋錯後**庫內零殘留**（新版本沒留下）',
       leftover == 0 and n_stage_after == n_stage_before,
       'ie_stage %d→%d 列、同名殘留 %d 筆' % (n_stage_before, n_stage_after, leftover))
    ck('D4-3 ★中途拋錯後 ie_process 也零殘留（複製到一半的工序沒留下）',
       n_proc_after == n_proc_before, '%d → %d 列' % (n_proc_before, n_proc_after))
    conn.execute('DROP TRIGGER r12_boom')
    conn.commit()
    conn.close()

    # 逐列 PUT 的實得：證明「整張表原子性」現在確實沒有
    conn = sqlite3.connect(DB)
    conn.execute("INSERT INTO model (model_key,display_name) VALUES ('R12-MK','R12')")
    mid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    conn.commit()
    conn.close()
    importlib.reload(db)
    r1 = db.upsert_model_ie_row(mid, 60, 'cutting', '裁斷機', 1, normal_time='10')
    r2 = db.upsert_model_ie_row(mid, 60, 'cutting', '裁斷機', 2, normal_time='不是數字')
    conn = sqlite3.connect(DB)
    got = conn.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                       (mid,)).fetchone()[0]
    conn.close()
    ck('D4-4a 前提：第 1 列成功、第 2 列失敗（模擬 saveAll 逐列 PUT 的中途失敗）',
       r1.get('ok') and not r2.get('ok'), 'r2.error=%s' % str(r2.get('error'))[:50])
    ck('D4-4b ★實得缺口：第 1 列**已經進庫**（＝按一次儲存失敗時，前面幾列留在庫裡）',
       got == 1, 'model_ie_process 實得 %d 列' % got)
    print('     ★這一條是**缺口的實證**，不是壞掉：`saveAll()` 逐列 PUT，'
          '第 N 列失敗時第 1..N-1 列已 commit，')
    print('       而畫面訊息寫的是「沒有存進去：…」——**訊息與實得不符**。'
          '要「整張表原子性」必須新增批次端點，')
    print('       屬規格層變更，已列入回報，未自行擴大範圍。')

    # ══ D3：備份／還原演練 ════════════════════════════════════════════════
    h('D3 備份／還原實際演練（備份機制已存在，本項只演練還原）')
    bks = sorted(f for f in os.listdir(BK) if f.startswith('pre_migrate_'))
    ck('D3-1 前提：migration 前的自動備份確實產生了實檔（不是「應該有」）',
       len(bks) >= 1, '%d 個：%s' % (len(bks), bks[:2]))

    conn = sqlite3.connect(DB)
    before_dirty = fp(conn, 'ie_process', COLS0.get('ie_process'))
    conn.execute("UPDATE ie_process SET actual_operators=99999 "
                 "WHERE id=(SELECT MIN(id) FROM ie_process)")
    conn.execute("INSERT INTO ob_header (model_name,eolr,run,created_at,updated_at) "
                 "VALUES ('R12-應該被還原掉',60,1,datetime('now'),datetime('now'))")
    conn.commit()
    after_dirty = fp(conn, 'ie_process', COLS0.get('ie_process'))
    conn.close()
    ck('D3-2 前提：還原前確實把庫改壞了（改不壞的話下一條是空測）',
       before_dirty != after_dirty,
       'ie_process 指紋 %s → %s' % (before_dirty[1][:8], after_dirty[1][:8]))

    rc = subprocess.run(
        [sys.executable, os.path.join(FB, 'restore.py'), '--latest-pre-migrate'],
        capture_output=True, encoding='utf-8', errors='replace',
        env=dict(os.environ, ATLAS_DB=DB, ATLAS_BACKUP_DIR=BK))
    print('     [restore.py 原始輸出]')
    for ln in (rc.stdout or '').splitlines():
        print('       %s' % ln)
    ck('D3-3 ★實際演練還原一次：restore.py 退出碼 ＝ 0', rc.returncode == 0,
       'rc=%d %s' % (rc.returncode, (rc.stderr or '')[:120]))

    c = sqlite3.connect(DB)
    rest = snap(c, present0, COLS0)
    bad_t = [t for t in present0 if rest[t] != S0[t]]
    ck('D3-4 ★還原後逐表指紋 ＝ 動手之前（改壞的東西真的退回去了）', not bad_t,
       '對不上的：%s' % bad_t)
    ck('D3-5 還原後那筆假鞋型不見了',
       c.execute("SELECT COUNT(*) FROM ob_header WHERE model_name='R12-應該被還原掉'"
                 ).fetchone()[0] == 0)
    ck('D3-6 ★還原後 DDL 也回到動手之前（＝還原的是整份庫，不是只有資料）',
       ddl_sha(c, present0) == S0_ddl)
    guard = snap(c, ['ob_header'])
    c.close()

    bad = os.path.join(BK, 'pre_migrate_99999999_999999.db')
    with open(bad, 'wb') as f:
        f.write(b'this is not a sqlite database')
    rc2 = subprocess.run(
        [sys.executable, os.path.join(FB, 'restore.py'), '--latest-pre-migrate'],
        capture_output=True, encoding='utf-8', errors='replace',
        env=dict(os.environ, ATLAS_DB=DB, ATLAS_BACKUP_DIR=BK))
    ck('D3-7 ★壞掉的備份不得被還原（來源先驗過再動目標）', rc2.returncode != 0,
       'rc=%d；%s' % (rc2.returncode, ((rc2.stdout or '').strip().splitlines() or [''])[-1]))
    c = sqlite3.connect(DB)
    ck('D3-8 ★被拒絕時目標庫零觸碰（不是「驗不過但也蓋過去了」）',
       snap(c, ['ob_header']) == guard)
    c.close()
    os.remove(bad)

    h('R1 來源零寫入舉證')
    ck('X-1 fixture 的 mtime／size 全程未變（唯讀開、全部在副本上做）',
       os.path.getmtime(FIXTURE) == src_mtime and os.path.getsize(FIXTURE) == src_size)

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('R12 資料層 D1–D4： %d 綠 / %d 紅' % (g, b))
    print('紅向框架:' + RF.summary(VERDICTS))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    shutil.rmtree(WORKDIR, ignore_errors=True)
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


EXPECTED_REDS = [('D1-前d 遷移前(無 FK)真塞孤兒 ie_stage.header_id', 'D1-4:ie_stage.header_id'),
                 ('D1-前d 遷移前(無 FK)真塞孤兒 ie_process.header_id', 'D1-4:ie_process.header_id'),
                 ('D2-6 回退一支 migration 後真塞孤兒 ie_stage.header_id', 'D1-4:ie_stage.header_id'),
                 ('D2-10 回退後 DDL', 'DDL==S1')]


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as _e:
        # 紅向框架:中斷 = 沒跑到的紅向一律判無效(不得當成沒有這個紅向)
        import traceback
        traceback.print_exc()
        _done = {v.name for v in VERDICTS}
        for _nm, _t in EXPECTED_REDS:
            if _nm not in _done:
                _vv = RF.Verdict(_nm, _t, RF.INVALID, '測試在此紅向之前中斷(%s: %s),紅向沒跑到' % (type(_e).__name__, str(_e)[:80]))
                VERDICTS.append(_vv)
                print('  ' + _vv.line())
        print('紅向框架:' + RF.summary(VERDICTS))
        shutil.rmtree(WORKDIR, ignore_errors=True)
        sys.exit(1)
