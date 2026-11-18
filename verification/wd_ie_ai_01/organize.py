# -*- coding: utf-8 -*-
"""WD-IE-AI-01 / CHG-20261118-16 — deterministic organize (mock, no live API).

Input must be clean-labeled rows (fixture or caller-supplied). Output is text only.
Never writes back to IE tables / DB.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "clean_sample_rows.json"

# Stable demand presets (reproducible); free text falls back to summary.
DEMAND_GROUP_MODEL = ("依 model 分組", "依model分組", "group by model", "分組")
DEMAND_LIST_ART = ("列出 art", "列出art", "list art", "art 清單")
DEMAND_COMPARE_EOLR = ("比較 eolr", "比較eolr", "compare eolr", "eolr")
DEMAND_APPROVED_ONLY = ("只看通過", "approved", "通過版")


def load_clean_fixture(path: Optional[Path] = None) -> Dict[str, Any]:
    p = Path(path) if path else FIXTURE_PATH
    data = json.loads(p.read_text(encoding="utf-8"))
    meta = data.get("meta") or {}
    if str(meta.get("hygiene", "")).lower() != "clean" and str(meta.get("label", "")).lower() != "clean":
        raise ValueError("fixture not labeled clean (hygiene/label)")
    if str(meta.get("layer", "")).upper() not in ("L3", "CLEAN"):
        raise ValueError("fixture layer must be L3/clean")
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("fixture rows empty")
    return data


def _norm(s: str) -> str:
    return "".join((s or "").strip().lower().split())


def _match_any(demand: str, keys: Sequence[str]) -> bool:
    d = _norm(demand)
    return any(_norm(k) in d for k in keys)


def _fmt_num(v: Any) -> str:
    if v is None:
        return "—"
    try:
        return "%.1f" % float(v)
    except (TypeError, ValueError):
        return str(v)


def _row_line(r: Mapping[str, Any]) -> str:
    return (
        f"{r.get('model','—')}／{r.get('shoe') or '—'}  ART {r.get('art','—')}  "
        f"EOLR {r.get('eolr','—')}  [{r.get('status','—')}]  "
        f"裁 {_fmt_num(r.get('cutting'))}／針 {_fmt_num(r.get('stitching'))}／成 {_fmt_num(r.get('assembly'))}"
    )


def organize(demand: str, rows: Sequence[Mapping[str, Any]], *, source_label: str = "clean fixture") -> Dict[str, Any]:
    """Return deterministic text organize result. Pure function; no I/O side effects."""
    q = (demand or "").strip()
    if not q:
        raise ValueError("demand empty")
    if not rows:
        raise ValueError("rows empty")

    working: List[Mapping[str, Any]] = list(rows)
    notes: List[str] = []

    if _match_any(q, DEMAND_APPROVED_ONLY):
        working = [r for r in working if str(r.get("status", "")).lower() == "approved"]
        notes.append("filter=approved")

    if _match_any(q, DEMAND_GROUP_MODEL):
        groups: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
        for r in working:
            groups[str(r.get("model") or "—")].append(r)
        lines = ["【依 Model 分組】", f"來源：{source_label}", f"需求：{q}", ""]
        for model in sorted(groups.keys()):
            lines.append(f"## {model}（{len(groups[model])} 列）")
            for r in groups[model]:
                lines.append("- " + _row_line(r))
            lines.append("")
        text = "\n".join(lines).rstrip() + "\n"
        style = "text"
        mode = "group_by_model"
    elif _match_any(q, DEMAND_LIST_ART):
        arts = sorted({str(r.get("art") or "—") for r in working})
        lines = ["【ART 清單】", f"來源：{source_label}", f"需求：{q}", ""]
        for a in arts:
            models = sorted({str(r.get("model") or "—") for r in working if str(r.get("art") or "—") == a})
            lines.append(f"- {a}（Model: {', '.join(models)}）")
        text = "\n".join(lines) + "\n"
        style = "text"
        mode = "list_art"
    elif _match_any(q, DEMAND_COMPARE_EOLR):
        by_key: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
        for r in working:
            by_key[f"{r.get('model')}::{r.get('art')}"].append(r)
        lines = ["【同 Model+ART 的 EOLR 比較】", f"來源：{source_label}", f"需求：{q}", ""]
        for key in sorted(by_key.keys()):
            items = by_key[key]
            eolrs = sorted({str(r.get("eolr") or "—") for r in items})
            lines.append(f"## {key.replace('::', ' / ART ')}")
            lines.append(f"EOLR 值：{', '.join(eolrs)}（{len(items)} 列）")
            for r in items:
                lines.append("- " + _row_line(r))
            lines.append("")
        text = "\n".join(lines).rstrip() + "\n"
        style = "text"
        mode = "compare_eolr"
    else:
        lines = ["【整理摘要】", f"來源：{source_label}", f"需求：{q}", f"列數：{len(working)}", ""]
        for r in working:
            lines.append("- " + _row_line(r))
        text = "\n".join(lines) + "\n"
        style = "text"
        mode = "summary"

    return {
        "ok": True,
        "style": style,
        "mode": mode,
        "notes": notes,
        "text": text,
        "row_count": len(working),
        "source_label": source_label,
        "write_back": False,
        "live_api": False,
        "mock": True,
    }


def organize_from_fixture(demand: str, path: Optional[Path] = None) -> Dict[str, Any]:
    data = load_clean_fixture(path)
    meta = data.get("meta") or {}
    label = f"clean L3 sample ({meta.get('source', 'fixture')})"
    return organize(demand, data["rows"], source_label=label)
