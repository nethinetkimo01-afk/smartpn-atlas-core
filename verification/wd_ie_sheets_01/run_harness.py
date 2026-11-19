# -*- coding: utf-8 -*-
"""WD-IE-SHEETS-01 / CHG-20261119-07 mechanical checks.

Local only: temp DB, no prod, no live ME129 deploy.
Root cause: DISTINCT + ORDER BY MIN(id) → SQLite misuse of aggregate → /sheets 500.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

OUT = Path(__file__).resolve().parent
TREE = Path(r"D:\smartpn-mp-model-wt")
FB = TREE / "flask_backend"
sys.path.insert(0, str(FB))
os.chdir(FB)

tmpdir = Path(tempfile.mkdtemp(prefix="wd_ie_sheets01_"))
dbpath = tmpdir / "atlas_sheets01.db"
os.environ["ATLAS_DB"] = str(dbpath)

import database as db  # noqa: E402
import sqlite3

checks = []


def ck(name, ok, detail=None):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def seed_schema_and_rows():
    conn = sqlite3.connect(str(dbpath))
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ie_sheet_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            header_id INTEGER NOT NULL,
            sheet_name TEXT NOT NULL,
            row INTEGER NOT NULL,
            col INTEGER NOT NULL,
            value TEXT,
            formula TEXT,
            cell_type TEXT
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_ie_sheet_data_hdr "
        "ON ie_sheet_data(header_id, sheet_name)"
    )
    # Insert order A→B→C; later extra A/B rows must not reorder names.
    rows = [
        (100083, "Cutting", 1, 1, "c1"),
        (100083, "Stitching", 1, 1, "s1"),
        (100083, "Assembly", 1, 1, "a1"),
        (100083, "Cutting", 2, 1, "c2"),
        (100083, "Stitching", 2, 1, "s2"),
        (100083, "SUM", 1, 1, "sum"),
        (999001, "OnlyOne", 1, 1, "x"),
    ]
    conn.executemany(
        "INSERT INTO ie_sheet_data "
        "(header_id, sheet_name, row, col, value) VALUES (?,?,?,?,?)",
        rows,
    )
    conn.commit()
    conn.close()


def bad_sql_still_fails():
    """Document live root cause still reproduces on same data with old SQL."""
    conn = sqlite3.connect(str(dbpath))
    try:
        conn.execute(
            "SELECT DISTINCT sheet_name FROM ie_sheet_data "
            "WHERE header_id=? ORDER BY MIN(id)",
            (100083,),
        ).fetchall()
        return False, "old SQL unexpectedly succeeded"
    except sqlite3.OperationalError as e:
        return True, str(e)
    finally:
        conn.close()


try:
    ck(
        "ATLAS_DB is temp (not prod / not ME129)",
        "wd_ie_sheets01_" in os.environ.get("ATLAS_DB", "")
        and "ME129" not in os.environ.get("ATLAS_DB", ""),
        os.environ.get("ATLAS_DB"),
    )
    ck("symbol get_ie_sheet_names", hasattr(db, "get_ie_sheet_names"))

    src = (FB / "database.py").read_text(encoding="utf-8", errors="replace")
    # Function body must use GROUP BY, not DISTINCT+ORDER BY MIN
    fn_start = src.find("def get_ie_sheet_names")
    fn_end = src.find("\ndef ", fn_start + 1)
    body = src[fn_start:fn_end]
    ck(
        "source: get_ie_sheet_names uses GROUP BY sheet_name",
        "GROUP BY sheet_name" in body and "ORDER BY MIN(id)" in body,
        body[body.find("SELECT") : body.find("SELECT") + 160] if "SELECT" in body else body[:200],
    )
    ck(
        "source: no DISTINCT+ORDER BY MIN in get_ie_sheet_names",
        "DISTINCT sheet_name" not in body,
        "DISTINCT present" if "DISTINCT sheet_name" in body else "cleared",
    )
    # Align with detail helper already known-good
    det = src[src.find("def get_ie_model_detail") : src.find("def get_ie_model_detail") + 900]
    ck(
        "source: get_ie_model_detail still GROUP BY sheet_name ORDER BY MIN(id)",
        "GROUP BY sheet_name ORDER BY MIN(id)" in det,
    )

    seed_schema_and_rows()

    bad_ok, bad_detail = bad_sql_still_fails()
    ck("root-cause: old DISTINCT+ORDER BY MIN still raises", bad_ok, bad_detail)
    ck(
        "root-cause message mentions aggregate/MIN",
        bad_ok and ("MIN" in (bad_detail or "").upper() or "aggregate" in (bad_detail or "").lower()),
        bad_detail,
    )

    empty = db.get_ie_sheet_names(424242)
    ck(
        "empty header → ok + sheets=[]",
        empty.get("ok") is True and empty.get("sheets") == [],
        empty,
    )

    named = db.get_ie_sheet_names(100083)
    sheets = named.get("sheets") or []
    ck("seeded header → ok", named.get("ok") is True, named)
    ck(
        "sheet order = first-insert order Cutting→Stitching→Assembly→SUM",
        sheets == ["Cutting", "Stitching", "Assembly", "SUM"],
        sheets,
    )
    ck("distinct names only (no duplicate Cutting)", len(sheets) == len(set(sheets)), sheets)

    one = db.get_ie_sheet_names(999001)
    ck(
        "single-sheet header → ['OnlyOne']",
        one.get("ok") is True and one.get("sheets") == ["OnlyOne"],
        one,
    )

    # Flask route shape (no live): ensure route still delegates to fixed helper
    app_src = (FB / "app.py").read_text(encoding="utf-8", errors="replace")
    ck(
        "route /api/ie/<id>/sheets calls get_ie_sheet_names",
        "/api/ie/<int:header_id>/sheets" in app_src
        and "get_ie_sheet_names(header_id)" in app_src,
    )

except Exception as e:
    ck("harness exception", False, {"err": str(e), "tb": traceback.format_exc()})

passed = sum(1 for c in checks if c["ok"])
failed = sum(1 for c in checks if not c["ok"])
result = {
    "change_id": "CHG-20261119-07",
    "work_order_id": "WD-IE-SHEETS-01",
    "branch_tip_base": "895860a",
    "atlas_db": os.environ.get("ATLAS_DB"),
    "passed": passed,
    "failed": failed,
    "total": len(checks),
    "checks": checks,
}

out_json = OUT / "mechanical-result.json"
out_txt = OUT / "mechanical-console.txt"
out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
lines = [f"{'PASS' if c['ok'] else 'FAIL'}\t{c['name']}\t{c.get('detail')}" for c in checks]
lines.append(f"\nTOTAL {passed}/{len(checks)} (failed={failed})")
out_txt.write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
sys.exit(0 if failed == 0 else 1)
