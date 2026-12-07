"""DB dry: moved_out joins locked model IE bag when ie_process is empty.

Proves tip gap: allocation is_checked=1 + model_ie_process only →
moved_out_cutting / moved_out_stitching non-zero; moved_out_assembly=0.
Does NOT reopen allocation HTTP. No invent IE numbers beyond fixture seeds.

Run from repo root:
  PYTHONUTF8=1 python3 flask_backend/tests/test_moved_out_model_ie_join.py
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
os.chdir(ROOT)

MONTH = '6.2026'
ART = 'TIPPF1'
LEAN = '1A'
MODEL_NAME = 'TIP-MO-JOIN'
# Fixture actuals (explicit seeds — not gold invent)
ACT_YINGHUI = 1.0
ACT_FOLD = 1.0
ACT_CNC = 3.5
ACT_SOLE = 9.0  # 貼底 — must NOT lift moved_out_assembly


def _seed_model_ie_only(conn):
    """Tip-shaped tables: model IE + approved; zero ie_process rows."""
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS ie_stage (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        header_id INTEGER, stage_name TEXT, is_approved INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS ie_process (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        header_id INTEGER, stage_id INTEGER, zone TEXT, seq INTEGER,
        process_name TEXT, part_name TEXT, actual_operators REAL,
        standard_time REAL, flag TEXT, segment TEXT
    );
    CREATE TABLE IF NOT EXISTS model (
        id INTEGER PRIMARY KEY, model_key TEXT, display_name TEXT
    );
    CREATE TABLE IF NOT EXISTS model_ie_stage (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_id INTEGER NOT NULL,
        stage_name TEXT,
        is_approved INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS model_ie_stage_approved (
        model_id INTEGER NOT NULL,
        art TEXT,
        eolr INTEGER NOT NULL,
        stage_id INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS model_ie_process (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_id INTEGER NOT NULL,
        eolr INTEGER DEFAULT 0,
        segment TEXT,
        zone TEXT,
        seq INTEGER,
        process_name TEXT,
        part_name TEXT,
        standard_time REAL,
        stage_id INTEGER,
        flag TEXT
    );
    CREATE TABLE IF NOT EXISTS model_ie_row_actual (
        row_id INTEGER NOT NULL,
        eolr INTEGER NOT NULL,
        actual_operators REAL,
        PRIMARY KEY (row_id, eolr)
    );
    ''')
    # ob_articles.model_id (tip mount key)
    cols = [r[1] for r in conn.execute('PRAGMA table_info(ob_articles)').fetchall()]
    if 'model_id' not in cols:
        conn.execute('ALTER TABLE ob_articles ADD COLUMN model_id INTEGER')

    conn.execute(
        'INSERT INTO model(id, model_key, display_name) VALUES (1,?,?)',
        ('MO-JOIN', MODEL_NAME))
    cur = conn.execute(
        'INSERT INTO ob_header(model_name, season, material, category, eolr, run, '
        'created_at, updated_at) VALUES (?,?,?,?,?,?,datetime("now"),datetime("now"))',
        (MODEL_NAME, 'SS26', '', '', 120, 1))
    hid = cur.lastrowid
    conn.execute(
        'INSERT INTO ob_articles(header_id, art, model_id) VALUES (?,?,?)',
        (hid, ART, 1))
    # No ie_stage / ie_process — tip live shape
    assert conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0] == 0

    cur = conn.execute(
        'INSERT INTO model_ie_stage(model_id, stage_name, is_approved) VALUES (1,?,1)',
        ('鎖定',))
    sid = cur.lastrowid
    conn.execute(
        'INSERT INTO model_ie_stage_approved(model_id, art, eolr, stage_id) '
        'VALUES (1,?,?,?)', (ART, 120, sid))

    procs = [
        # zone, seq, name, segment, actual
        ('YINGHUI', 1, '移印A', 'cutting', ACT_YINGHUI),
        ('折边', 1, '折边A', 'stitching', ACT_FOLD),
        ('電腦針車', 1, '電腦花樣', 'stitching', ACT_CNC),
        ('貼底', 1, '貼底A', 'stf', ACT_SOLE),
    ]
    for zone, seq, name, seg, act in procs:
        c = conn.execute(
            'INSERT INTO model_ie_process'
            '(model_id, eolr, segment, zone, seq, process_name, part_name, '
            ' standard_time, stage_id) VALUES (1,0,?,?,?,?,?,?,?)',
            (seg, zone, seq, name, name, 10.0, sid))
        rid = c.lastrowid
        conn.execute(
            'INSERT INTO model_ie_row_actual(row_id, eolr, actual_operators) '
            'VALUES (?,?,?)', (rid, 120, act))

    # allocation checked (DB write — no HTTP)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS allocation_item (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            header_id INTEGER, art TEXT, lean TEXT, zone TEXT, seq INTEGER,
            process_name TEXT, part_name TEXT, post_process TEXT,
            theory_mp REAL, target_unit TEXT,
            is_checked INTEGER DEFAULT 0,
            checked_by TEXT, checked_at TEXT, confirmed_by TEXT, confirmed_at TEXT,
            month TEXT,
            UNIQUE(header_id, art, zone, seq, process_name, part_name, month)
        )
    ''')
    for zone, seq, name, _seg, _act in procs:
        conn.execute(
            'INSERT INTO allocation_item'
            '(header_id, art, lean, zone, seq, process_name, part_name, '
            ' post_process, theory_mp, target_unit, is_checked, month) '
            'VALUES (?,?,?,?,?,?,?,?,?,?,1,?)',
            (hid, ART, LEAN, zone, seq, name, name, zone, None, 'unit', MONTH))

    # ds04 order so get_bianzhi_detail builds a row
    conn.execute(
        'INSERT INTO ds04_orders'
        '(dept, lean, model_name, art, order_no, qty, delivery_date, '
        ' is_outsource_upper, estimated_completion, per_hour_output, created_at) '
        'VALUES (?,?,?,?,?,?,?,?,?,?,datetime("now"))',
        ('1部', LEAN, MODEL_NAME, ART, 'ORD-MO-1', 1000, '', 0, '', 135.0))
    conn.commit()
    return hid


def main():
    import importlib
    import database as db

    fd, db_path = tempfile.mkstemp(suffix='.db', prefix='atlas_moved_mie_')
    os.close(fd)
    os.environ['ATLAS_DB'] = db_path
    importlib.reload(db)
    db.init_db()
    conn = db.get_conn()
    try:
        _seed_model_ie_only(conn)
        n_ip = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
        n_mip = conn.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        n_ai = conn.execute(
            'SELECT COUNT(*) FROM allocation_item WHERE is_checked=1 AND month=?',
            (MONTH,)).fetchone()[0]
        assert n_ip == 0, n_ip
        assert n_mip == 4, n_mip
        assert n_ai == 4, n_ai
        print(f'  fixture: ie_process={n_ip} model_ie_process={n_mip} '
              f'checked_alloc={n_ai} art={ART}')

        # low-level join
        moved_av = db._moved_actual_by_art_zone(conn, MONTH)
        assert ART in moved_av, moved_av
        assert abs(float(moved_av[ART].get('YINGHUI', 0)) - ACT_YINGHUI) < 1e-6, moved_av
        assert abs(float(moved_av[ART].get('折边', 0)) - ACT_FOLD) < 1e-6, moved_av
        assert abs(float(moved_av[ART].get('電腦針車', 0)) - ACT_CNC) < 1e-6, moved_av
        # 貼底 still in zone map (bucketed to R) but assembly moved_out hard-coded 0
        assert abs(float(moved_av[ART].get('貼底', 0)) - ACT_SOLE) < 1e-6, moved_av
        print(f'  OK _moved_actual_by_art_zone: {dict(moved_av[ART])}')

        moved_p, moved_q, moved_r = db._moved_buckets_from_actual(moved_av)
        assert abs(moved_p.get(ART, 0) - ACT_YINGHUI) < 1e-6, moved_p
        assert abs(moved_q.get(ART, 0) - (ACT_FOLD + ACT_CNC)) < 1e-6, moved_q
        assert abs(moved_r.get(ART, 0) - ACT_SOLE) < 1e-6, moved_r
        print(f'  OK buckets P={moved_p.get(ART)} Q={moved_q.get(ART)} R={moved_r.get(ART)}')

        locked = db._locked_arts(conn)
        assert ART in locked, locked
        print(f'  OK _locked_arts includes {ART} via model_ie_stage_approved')
    finally:
        conn.close()

    # get_bianzhi_detail: moved_out_* API shape
    detail = db.get_bianzhi_detail(MONTH)
    assert detail.get('ok'), detail
    models = []
    for lg in detail.get('leans') or []:
        models.extend(lg.get('models') or [])
    row = next((m for m in models if ART in (m.get('arts') or '')), None)
    assert row is not None, {'leans': detail.get('leans')}
    cut = row.get('moved_out_cutting')
    stch = row.get('moved_out_stitching')
    asm = row.get('moved_out_assembly')
    print(f'  detail moved_out: cutting={cut} stitching={stch} assembly={asm} '
          f'has_locked={row.get("has_locked")}')
    assert row.get('has_locked') is True
    assert cut is not None and float(cut) > 0, cut
    assert abs(float(cut) - ACT_YINGHUI) < 1e-6, cut
    assert stch is not None and float(stch) > 0, stch
    assert abs(float(stch) - (ACT_FOLD + ACT_CNC)) < 1e-6, stch
    assert asm == 0.0 or float(asm) == 0.0, asm
    # 針車 only 折边+電腦針車 (主流 not in fixture); 成型移出恒 0
    print('PASS test_moved_out_model_ie_join')
    try:
        os.remove(db_path)
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
