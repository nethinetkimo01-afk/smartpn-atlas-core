"""DB dry: prefill_allocation seeds from locked model IE when ie_process=0.

Tip live gap: allocation_item=0 because prefill only scanned empty ie_process.
Does NOT remove tip `_closed_endpoint` (tip-only). No live DB write.

Run from repo root:
  PYTHONUTF8=1 python3 flask_backend/tests/test_prefill_model_ie.py
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
os.chdir(ROOT)

MONTH = '6.2026'
ART = 'JH6149'
LEAN = '1A'
MODEL_NAME = 'TIP-PREFILL-MIE'


def _seed_model_ie_only(conn):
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
    ''')
    cols = [r[1] for r in conn.execute('PRAGMA table_info(ob_articles)').fetchall()]
    if 'model_id' not in cols:
        conn.execute('ALTER TABLE ob_articles ADD COLUMN model_id INTEGER')

    conn.execute(
        'INSERT INTO model(id, model_key, display_name) VALUES (1,?,?)',
        ('PF-MIE', MODEL_NAME))
    cur = conn.execute(
        'INSERT INTO ob_header(model_name, season, material, category, eolr, run, '
        'created_at, updated_at) VALUES (?,?,?,?,?,?,datetime("now"),datetime("now"))',
        (MODEL_NAME, 'SS26', '', '', 120, 1))
    hid = cur.lastrowid
    conn.execute(
        'INSERT INTO ob_articles(header_id, art, model_id) VALUES (?,?,?)',
        (hid, ART, 1))
    assert conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0] == 0

    cur = conn.execute(
        'INSERT INTO model_ie_stage(model_id, stage_name, is_approved) VALUES (1,?,1)',
        ('鎖定',))
    sid = cur.lastrowid
    conn.execute(
        'INSERT INTO model_ie_stage_approved(model_id, art, eolr, stage_id) '
        'VALUES (1,?,?,?)', (ART, 120, sid))

    # TARGET_ZONES only — 貼底 excluded from prefill (same as legacy)
    procs = [
        ('YINGHUI', 1, '移印A', 'cutting', 36.0),
        ('折边', 1, '折边A', 'stitching', 36.0),
        ('電腦針車', 1, '電腦花樣', 'stitching', 108.0),
    ]
    for zone, seq, name, seg, st in procs:
        conn.execute(
            'INSERT INTO model_ie_process'
            '(model_id, eolr, segment, zone, seq, process_name, part_name, '
            ' standard_time, stage_id) VALUES (1,0,?,?,?,?,?,?,?)',
            (seg, zone, seq, name, name, st, sid))

    conn.execute(
        'INSERT INTO ds04_orders'
        '(dept, lean, model_name, art, order_no, qty, delivery_date, '
        ' is_outsource_upper, estimated_completion, per_hour_output, created_at) '
        'VALUES (?,?,?,?,?,?,?,?,?,?,datetime("now"))',
        ('1部', LEAN, MODEL_NAME, ART, 'ORD-PF-1', 1000, '', 0, '', 135.0))
    conn.commit()
    return hid


def main():
    import importlib
    import database as db

    fd, db_path = tempfile.mkstemp(suffix='.db', prefix='atlas_prefill_mie_')
    os.close(fd)
    os.environ['ATLAS_DB'] = db_path
    importlib.reload(db)
    db.init_db()
    conn = db.get_conn()
    try:
        hid = _seed_model_ie_only(conn)
        n_ip = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
        n_mip = conn.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        assert n_ip == 0, n_ip
        assert n_mip == 3, n_mip
        print(f'  fixture: ie_process={n_ip} model_ie_process={n_mip} hid={hid}')
    finally:
        conn.close()

    # Before prefill: zero allocation_item
    conn = db.get_conn()
    try:
        n0 = conn.execute('SELECT COUNT(*) FROM allocation_item').fetchone()[0]
        assert n0 == 0, n0
    finally:
        conn.close()

    out = db.prefill_allocation(header_id=hid, month=MONTH)
    assert out.get('ok'), out
    assert out.get('inserted') == 3, out
    assert out.get('source') == 'model_ie_process', out
    print(f'  OK prefill: inserted={out["inserted"]} source={out["source"]}')

    conn = db.get_conn()
    try:
        rows = conn.execute(
            'SELECT zone, seq, process_name, is_checked, theory_mp, lean '
            'FROM allocation_item WHERE month=? AND art=? ORDER BY zone, seq',
            (MONTH, ART)).fetchall()
        assert len(rows) == 3, rows
        zones = {r['zone'] for r in rows}
        assert zones == {'YINGHUI', '折边', '電腦針車'}, zones
        assert all(r['lean'] == LEAN for r in rows), rows
        # default checked=1 for non-裁斷機
        assert all(int(r['is_checked']) == 1 for r in rows), rows
        # theory_mp = standard_time / (3600/120) = st / 30
        by_zone = {r['zone']: r for r in rows}
        assert abs(float(by_zone['YINGHUI']['theory_mp']) - 1.2) < 1e-6, by_zone
        assert abs(float(by_zone['折边']['theory_mp']) - 1.2) < 1e-6, by_zone
        assert abs(float(by_zone['電腦針車']['theory_mp']) - 3.6) < 1e-6, by_zone
        print(f'  OK allocation_item rows={len(rows)} zones={sorted(zones)}')

        # Idempotent second call
        out2 = db.prefill_allocation(header_id=hid, month=MONTH)
        assert out2.get('ok') and out2.get('inserted') == 0, out2
        n = conn.execute('SELECT COUNT(*) FROM allocation_item').fetchone()[0]
        assert n == 3, n
        print('  OK idempotent second prefill inserted=0')
    finally:
        conn.close()

    print('PASS: prefill_allocation model_ie fallback')
    try:
        os.remove(db_path)
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
