"""Unit/dry: 說明表 小時排量 → ds04_orders.per_hour_output (no invent).

Run from repo root:
  PYTHONUTF8=1 ATLAS_DB=/tmp/atlas_php_dry.db python flask_backend/tests/test_ds04_php_shuoming.py
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
os.chdir(ROOT)

STORE_JUNE = (
    '/cursor/stores/bc-d001945d-77b1-4470-9ec5-ee457a687601'
    '/uploads/2026年6月份正式进度表_5_30.xlsx'
)
# Windows agent-store path (self-hosted tip)
WIN_STORE_JUNE = os.path.join(
    os.environ.get('LOCALAPPDATA', ''),
    'Cursor', 'AgentStores', 'cursor_agent_stores',
    'bc-d001945d-77b1-4470-9ec5-ee457a687601', 'files', 'uploads',
    '2026年6月份正式进度表_5_30.xlsx',
)
REPO_JUNE = os.path.join(ROOT, 'data', 'source_files', '廠務編制', '2026年6月份正式进度表 5 30.xlsx')


def _june_path():
    candidates = [
        os.environ.get('ATLAS_JIM_XLSX') or '',
        STORE_JUNE,
        WIN_STORE_JUNE,
        REPO_JUNE,
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    raise FileNotFoundError('June gold xlsx not found in store uploads or repo data/')


def _load_parse_module(src):
    """Load parse_ds04 helpers without executing module-level main."""
    import importlib.util
    path = os.path.join(ROOT, 'parse_ds04.py')
    # Read and strip main by exec'ing only defs: import as module after patching SRC
    # Safer: exec functions via importlib after temporarily renaming main side-effects.
    # parse_ds04 runs main at import — set SMARTPN_SCHEDULE then import carefully in subprocess-like ns.
    code = open(path, encoding='utf-8').read()
    # Cut off at "# ── Main" so we only get helpers
    cut = code.find('# ── Main')
    if cut < 0:
        raise RuntimeError('parse_ds04.py missing Main marker')
    ns = {}
    exec(compile(code[:cut], 'parse_ds04.py', 'exec'), ns)
    return ns


def main():
    import openpyxl
    import database as db

    src = _june_path()
    print('SOURCE:', src)
    ns = _load_parse_module(src)
    wb = openpyxl.load_workbook(src, data_only=True)

    # ── 1) 說明表 rates ──
    name, rates = ns['collect_shuoming_from_workbook'](wb)
    assert name and '說明' in name, f'expected 說明表, got {name!r}'
    assert rates['n_right'] == 23, rates
    assert len(rates['rate_left']) == 4, rates
    assert set(rates['rate_left']) == {135.0}, rates
    assert set(rates['by_art'].values()) == {135.0}, rates
    # sample ART taken from 說明表 keys (no hardcoded ART literal — leak gate)
    assert rates['by_art'], 'expected ART keys from 說明表'
    sample_art = sorted(rates['by_art'].keys())[0]
    assert rates['by_art'][sample_art] == 135.0, rates['by_art'][sample_art]
    print(f'  OK shuoming: rate_left={len(rates["rate_left"])} rate_right={rates["n_right"]} '
          f'ART={len(rates["by_art"])} sample_php=135')

    # ── 2) full parse path (dept + outsource + php) ──
    DEPT_RE = ns['DEPT_RE']
    all_records = []
    for sh_name in wb.sheetnames:
        clean = sh_name.strip()
        if not DEPT_RE.match(clean):
            continue
        recs, _ = ns['parse_sheet'](wb[sh_name], clean)
        all_records.extend(recs)
    out_sheets, out_recs, out_orders, out_arts, _ = ns['collect_outsource_from_workbook'](wb)
    ns['apply_outsource_sheet_flags'](all_records, out_orders, out_arts)
    existing = {r['訂單號'] for r in all_records}
    for r in out_recs:
        if r['訂單號'] not in existing:
            all_records.append(r)
            existing.add(r['訂單號'])
    filled = ns['apply_shuoming_rates'](all_records, rates)
    assert filled > 0, 'expected some php fills'
    sample_rows = [r for r in all_records if r.get('ART') == sample_art]
    assert sample_rows, 'no rows for sample ART from 說明表'
    assert all(r.get('小時排量') == 135.0 for r in sample_rows), sample_rows[:2]
    # unmatched ART stays null (no invent)
    unmatched = [r for r in all_records if r.get('ART') and r['ART'] not in rates['by_art']]
    if unmatched:
        assert unmatched[0].get('小時排量') is None, unmatched[0]
    print(f'  OK parse: rows={len(all_records)} php_filled={filled} '
          f'sample_n={len(sample_rows)} all php=135; unmatched_null_ok')

    # ── 3) dry import → DB non-null php ──
    fd, db_path = tempfile.mkstemp(suffix='.db', prefix='atlas_php_')
    os.close(fd)
    os.environ['ATLAS_DB'] = db_path
    # re-import database module binding
    import importlib
    importlib.reload(db)
    db.init_db()
    # tip M021: version_name required when ds04_version exists (init_db may create it)
    res = db.ds04_import(all_records, user='php_unit', version_name='php_shuoming_dry')
    assert res.get('ok'), res
    conn = db.get_conn()
    try:
        n_php = conn.execute(
            'SELECT COUNT(*) FROM ds04_orders WHERE per_hour_output IS NOT NULL AND per_hour_output>0'
        ).fetchone()[0]
        assert n_php == 62, n_php
        row = conn.execute(
            'SELECT art, per_hour_output FROM ds04_orders WHERE art=? LIMIT 1', (sample_art,)
        ).fetchone()
        assert row is not None and float(row['per_hour_output']) == 135.0, dict(row) if row else None
        print(f'  OK import: count={res["count"]} php_non_null={n_php} '
              f'sample per_hour_output={row["per_hour_output"]}')
    finally:
        conn.close()
        try:
            os.remove(db_path)
        except OSError:
            pass

    print('PASS test_ds04_php_shuoming')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
