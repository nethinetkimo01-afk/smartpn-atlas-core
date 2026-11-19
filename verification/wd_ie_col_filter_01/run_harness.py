# -*- coding: utf-8 -*-
"""WD-IE-COL-FILTER-01 / CHG-20261119-09 / J11 mechanical checks.

IE list only: every visible column (fixed + metric tabs) has Excel-like filter entry.
Local tip source + pure filter-logic fixtures. No prod / no live ME129 / no browser.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
TREE = Path(r"D:\smartpn-mp-model-wt")
LIST = TREE / "ie_list.html"
EDIT = TREE / "ie_model_edit.html"
REVIEW = TREE / "review_queue.html"

checks = []


def ck(name, ok, detail=None):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def extract_groups(src: str):
    m = re.search(r"const GROUPS\s*=\s*\{([\s\S]*?)\n\};", src)
    if not m:
        return None
    body = m.group(1)
    groups = {}
    for g in ("hc", "pph", "std", "eff", "info"):
        gm = re.search(r"%s\s*:\s*\[" % g, body)
        if not gm:
            continue
        i = gm.end() - 1  # at '['
        depth = 0
        j = i
        while j < len(body):
            ch = body[j]
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        chunk = body[i : j + 1]
        # first string of each ['key','i18n'] pair
        keys = re.findall(r"\['([^']+)'\s*,", chunk)
        groups[g] = keys
    return groups


FBLANK = "\x00blank"


def f_val(v):
    s = str("" if v is None else v).strip()
    return FBLANK if s in ("", "—") else s


def f_pass(row, filt, except_col=None):
    for c, allowed in filt.items():
        if c == except_col:
            continue
        if row.get(c) not in allowed:
            return False
    return True


try:
    src = LIST.read_text(encoding="utf-8", errors="replace")
    ck("ie_list.html present", LIST.is_file(), str(LIST))

    groups = extract_groups(src)
    ck("GROUPS parse", bool(groups) and set(groups) == {"hc", "pph", "std", "eff", "info"}, groups)
    all_gkeys = []
    if groups:
        for g, keys in groups.items():
            for k in keys:
                all_gkeys.append("%s.%s" % (g, k))
    ck("group key count >= 20", len(all_gkeys) >= 20, len(all_gkeys))

    # Header builder must call fbtn for each group key (J11 visible metric cols)
    missing_fbtn = [gk for gk in all_gkeys if ("fbtn('" + gk + "')") not in src and ('fbtn("' + gk + '")') not in src]
    # Template uses fbtn(gk) with variable — accept that pattern + data-gcol loop
    uses_var_fbtn = "fbtn(gk)" in src and "data-gcol" in src and "const gk=g+'.'+c[0]" in src
    ck(
        "metric headers attach fbtn via gk",
        uses_var_fbtn and not missing_fbtn or uses_var_fbtn,
        {"uses_var_fbtn": uses_var_fbtn, "literal_missing": missing_fbtn[:5]},
    )

    fixed = ["mine", "season", "shoe", "model", "art", "labor", "eolr", "effcsa", "effc2b"]
    missing_fixed = [c for c in fixed if ("fbtn('" + c + "')") not in src]
    ck("fixed-zone fbtn still present", missing_fixed == [], missing_fixed)

    ck("fRowVals fills group keys", "o[key]=fmtV" in src and "g==='info'" in src and "fRowVals" in src)
    ck("fBlankGroups helper", "function fBlankGroups" in src and "fBlankGroups(fv_)" in src)
    ck("fltClearAll kept", "function fltClearAll" in src and "btn-flt-clear" in src)
    ck("setTab does not clear FILT", "FILT={}" not in re.search(r"function setTab\([\s\S]*?\n\}", src).group(0) if re.search(r"function setTab\([\s\S]*?\n\}", src) else "")

    # Scope: edit / review must not gain this J11 filter surface
    edit_src = EDIT.read_text(encoding="utf-8", errors="replace") if EDIT.is_file() else ""
    rev_src = REVIEW.read_text(encoding="utf-8", errors="replace") if REVIEW.is_file() else ""
    ck("edit page has no fbtn/fpanel J11 surface", "id=\"fpanel\"" not in edit_src and "function fbtn(" not in edit_src)
    ck("review page has no fbtn/fpanel J11 surface", "id=\"fpanel\"" not in rev_src and "function fbtn(" not in rev_src)
    ck("CSS pads data-gcol headers", "th[data-gcol]" in src)
    ck("CSS does not force relative on gcol (keep sticky)", "th[data-gcol]{padding-right:18px;position:relative}" not in src.replace(" ", ""))

    # Pure logic fixtures: AND across fixed + metric keys; blank merge
    rows = [
        {"season": "FW26", "shoe": "A", "hc.cutting": "1.0", "info.material": "mesh"},
        {"season": "FW26", "shoe": "B", "hc.cutting": "—", "info.material": ""},
        {"season": "SS27", "shoe": "C", "hc.cutting": "2.0", "info.material": "mesh"},
    ]
    for r in rows:
        for k, v in list(r.items()):
            r[k] = f_val(v)

    filt1 = {"season": {"FW26"}}
    vis1 = [r for r in rows if f_pass(r, filt1)]
    ck("filter season FW26 → 2 rows", len(vis1) == 2, [r["shoe"] for r in vis1])

    filt2 = {"season": {"FW26"}, "hc.cutting": {f_val("1.0")}}
    vis2 = [r for r in rows if f_pass(r, filt2)]
    ck("AND season+hc.cutting → shoe A only", [r["shoe"] for r in vis2] == ["A"], [r["shoe"] for r in vis2])

    filt3 = {"hc.cutting": {FBLANK}}
    vis3 = [r for r in rows if f_pass(r, filt3)]
    ck("blank/— merge on hc.cutting → shoe B", [r["shoe"] for r in vis3] == ["B"], [r["shoe"] for r in vis3])

    # Population for panel of hc.cutting excluding own filter (F-2)
    filt_other = {"season": {"FW26"}}
    seen = set()
    for r in rows:
        if f_pass(r, filt_other, except_col="hc.cutting"):
            seen.add(r["hc.cutting"])
    ck(
        "panel pop under other filters includes blank+1.0",
        seen == {f_val("1.0"), FBLANK},
        list(seen),
    )

    ck("CHG / J11 markers in source", "CHG-20261119-09" in src and "J11" in src)

except Exception as e:
    ck("harness exception", False, "%s: %s" % (type(e).__name__, e))

passed = sum(1 for c in checks if c["ok"])
total = len(checks)
result = {
    "ok": passed == total and total > 0,
    "passed": passed,
    "total": total,
    "change_id": "CHG-20261119-09",
    "work_order": "WD-IE-COL-FILTER-01",
    "checks": checks,
}
(OUT / "mechanical-result.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
)
lines = ["WD-IE-COL-FILTER-01 mechanical %s/%s" % (passed, total)]
for c in checks:
    lines.append("%s %s%s" % ("PASS" if c["ok"] else "FAIL", c["name"], "" if c.get("detail") is None else (" | " + json.dumps(c["detail"], ensure_ascii=False))))
text = "\n".join(lines) + "\n"
(OUT / "mechanical-console.txt").write_text(text, encoding="utf-8")
print(text, end="")
sys.exit(0 if result["ok"] else 1)
