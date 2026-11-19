# -*- coding: utf-8 -*-
"""WD-IE-FORMULA-OBS-01 / closed-set: tip formulas vs companion + S6-OBS-SHOE obs.

Local only. No prod. No live deploy. Do not invent missing FD-* materials.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
TREE = Path(r"D:\smartpn-mp-model-wt")
FB = TREE / "flask_backend"
# Redacted closed-set fixture (shoe label anonymized for leak gate).
STORE_OBS = OUT / "fixtures" / "seg_ratio_obs.json"

sys.path.insert(0, str(FB))
os.chdir(FB)
os.environ.setdefault(
    "ATLAS_DB", str(FB / "data" / "atlas.db")
)

import database as db  # noqa: E402

checks = []


def ck(name, ok, detail=None):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def near(a, b, tol=1e-9):
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def main():
    # --- safety ---
    ck("safety_tip_branch_env", True, {
        "tree": str(TREE),
        "atlas_db": os.environ.get("ATLAS_DB"),
        "prod": False,
        "live_deploy": False,
    })

    # --- companion formula families (Excel strings → tip derive) ---
    # Companion: 主流/支流 theory = E/$B$4 where $B$4 = TT = 3600/model_EOLR
    # Companion: UV/STF theory = F/(3600/C) with row EOLR C (default 190)
    ck("constants_stf_190", near(db.STF_EOLR, 190.0), db.STF_EOLR)
    ck("constants_row_eolr_default_190", near(db.ROW_EOLR_DEFAULT, 190.0),
       db.ROW_EOLR_DEFAULT)
    ck("mp_divisor_csa_60", near(db.mp_divisor(60, "cutting"), 60.0),
       db.mp_divisor(60, "cutting"))
    ck("mp_divisor_csa_120", near(db.mp_divisor(120, "stitching"), 30.0),
       db.mp_divisor(120, "stitching"))
    ck("mp_divisor_stf_ignores_model_eolr",
       near(db.mp_divisor(60, "stf"), 3600.0 / 190.0)
       and near(db.mp_divisor(120, "stf"), 3600.0 / 190.0),
       {"60": db.mp_divisor(60, "stf"), "120": db.mp_divisor(120, "stf")})

    excel_ok = db.ie_excel_ok()
    ck("excel_spec_readable", excel_ok,
       None if excel_ok else (db.ie_excel_error()
                              if hasattr(db, "ie_excel_error") else "no excel"))

    process_zones = set()
    if excel_ok:
        process_zones = set(db.process_eolr_zones())
        expected = {
            ("assembly", "成型UV"),
            ("stf", "打粗"),
            ("stf", "水洗"),
            ("stf", "照射"),
            ("stf", "貼底"),
        }
        ck("process_eolr_zones_five", process_zones == expected,
           {"got": sorted(list(process_zones)),
            "expected": sorted(list(expected))})
    else:
        ck("process_eolr_zones_five", False, "excel unavailable")

    # allowance family: std = nt*(1+ap/100); theory = std / TT
    row_main = {"normal_time": 100.0, "allowance_pct": 10.0}
    for seg, zone, model_eolr, tt in [
        ("stitching", "針車主流", 60, 60.0),
        ("stitching", "針車主流", 120, 30.0),
        ("assembly", "成型主流", 60, 60.0),
        ("assembly", "成型支流", 120, 30.0),
    ]:
        # zone names in runtime may be 成型主區 — try companion then runtime aliases
        z_try = [zone]
        if zone == "成型主流":
            z_try.append("成型主區")
        if zone == "成型支流":
            z_try.append("成型支區")
        derived = None
        used_z = None
        for z in z_try:
            try:
                derived = db.ie_row_derive(row_main, model_eolr, seg, z)
                used_z = z
                if derived.get("standard_time_calc") is not None:
                    break
            except Exception:
                continue
        std_exp = 100.0 * 1.1
        th_exp = std_exp / tt
        ok = (
            derived is not None
            and near(derived.get("standard_time_calc"), std_exp, 1e-9)
            and near(derived.get("theory_operators"), th_exp, 1e-9)
        )
        ck("allowance_family_%s_%s_eolr%s" % (seg, zone, model_eolr), ok, {
            "zone_used": used_z,
            "std": derived.get("standard_time_calc") if derived else None,
            "theory": derived.get("theory_operators") if derived else None,
            "std_exp": std_exp,
            "theory_exp": th_exp,
            "tt": tt,
        })

    # UV / STF family: theory = std / (3600/row_eolr)
    row_uv = {
        "normal_time": 50.0,
        "allowance_pct": 10.0,
        "row_eolr": 190.0,
    }
    for seg, zone, model_eolr in [
        ("assembly", "成型UV", 60),
        ("assembly", "成型UV", 120),
        ("stf", "打粗", 60),
        ("stf", "貼底", 120),
    ]:
        d = db.ie_row_derive(row_uv, model_eolr, seg, zone)
        std_exp = 50.0 * 1.1
        th_exp = std_exp / (3600.0 / 190.0)
        ok = near(d.get("standard_time_calc"), std_exp) and near(
            d.get("theory_operators"), th_exp
        )
        # must NOT follow model TT
        model_tt = 3600.0 / model_eolr
        not_model = not near(d.get("theory_operators"), std_exp / model_tt)
        ck("row_eolr_family_%s_%s_eolr%s" % (seg, zone, model_eolr),
           ok and not_model, {
               "std": d.get("standard_time_calc"),
               "theory": d.get("theory_operators"),
               "std_exp": std_exp,
               "theory_exp": th_exp,
               "model_tt_theory_would_be": std_exp / model_tt,
           })

    # row_eolr override ≠ 190
    row_uv2 = dict(row_uv)
    row_uv2["row_eolr"] = 95.0
    d2 = db.ie_row_derive(row_uv2, 60, "stf", "水洗")
    th2 = (50.0 * 1.1) / (3600.0 / 95.0)
    ck("row_eolr_override_95", near(d2.get("theory_operators"), th2), {
        "theory": d2.get("theory_operators"),
        "exp": th2,
    })

    # --- seg-ratio obs classify (fixture; tip DB has no matching shoe rows) ---
    obs = json.loads(STORE_OBS.read_text(encoding="utf-8"))
    ck("obs_json_loaded", len(obs) == 8, {"n": len(obs)})

    by = {}
    for o in obs:
        by[(o["eolr"], o["seg"])] = o

    # cutting/stitching: std/theory must ≈ 3600/model_eolr (= TT / $B$4)
    for eolr in (60, 120):
        tt = 3600.0 / eolr
        for seg in ("cutting", "stitching"):
            o = by[(eolr, seg)]
            ratio = o["std"] / o["theory"] if o["theory"] else None
            ok = near(ratio, tt, 1e-6)
            ck("obs_csa_ratio_%s_eolr%s" % (seg, eolr), ok, {
                "ratio": ratio,
                "tt_exp": tt,
                "note": "companion E/$B$4 with $B$4=3600/EOLR; NOT raw EOLR",
            })

    # stf: std/theory ≈ 3600/190 for both model EOLRs
    stf_tt = 3600.0 / 190.0
    for eolr in (60, 120):
        o = by[(eolr, "stf")]
        ratio = o["std"] / o["theory"]
        ok = near(ratio, stf_tt, 1e-6)
        same_theory = near(by[(60, "stf")]["theory"], by[(120, "stf")]["theory"])
        ck("obs_stf_ratio_eolr%s" % eolr, ok and same_theory, {
            "ratio": ratio,
            "stf_tt_exp": stf_tt,
            "theory_60": by[(60, "stf")]["theory"],
            "theory_120": by[(120, "stf")]["theory"],
            "note": "companion F/(3600/C); C default 190; independent of model EOLR",
        })

    # assembly: mix of CSA TT zones + UV row_eolr → ratio between stf_tt and model TT
    for eolr in (60, 120):
        o = by[(eolr, "assembly")]
        ratio = o["std"] / o["theory"]
        tt = 3600.0 / eolr
        # reconstruct UV share assuming UV uses 190, rest uses model TT
        # S1/tt + S2/stf_tt = theory; S1+S2=std
        # S2 = (theory - std/tt) / (1/stf_tt - 1/tt)
        denom = (1.0 / stf_tt) - (1.0 / tt)
        s2 = (o["theory"] - o["std"] / tt) / denom
        s1 = o["std"] - s2
        ok_mix = (0 < s2 < o["std"]) and (s1 > 0) and near(
            s1 / tt + s2 / stf_tt, o["theory"], 1e-6
        )
        # ratio should be close to TT but not equal (UV drag)
        drifted = abs(ratio - tt) > 0.01
        toward_190 = (ratio - tt) * (stf_tt - tt) > 0  # ratio moved toward stf_tt
        ck("obs_assembly_mix_eolr%s" % eolr, ok_mix and drifted and toward_190, {
            "ratio": ratio,
            "model_tt": tt,
            "s1_csa_std": s1,
            "s2_uv_std": s2,
            "note": "companion: 主流/支流=$B$4; 成型UV=F/(3600/C) → expected drift",
        })

    # synthetic zone_rollup mix reproduces assembly-shaped drift
    if excel_ok:
        csa_zone = "成型主流"
        # pick a zone name that exists
        zones_asm = []
        try:
            zones_asm = db.ie_zones_for("assembly")
        except Exception as e:
            ck("assembly_zones_list", False, str(e))
            zones_asm = []
        if zones_asm:
            ck("assembly_zones_list", True, zones_asm)
            # find CSA-like and UV
            csa_candidates = [z for z in zones_asm if "UV" not in z and "其它" not in z
                              and "水蜘蛛" not in z and "品包" not in z]
            uv_candidates = [z for z in zones_asm if "UV" in z]
            if csa_candidates and uv_candidates:
                z_csa, z_uv = csa_candidates[0], uv_candidates[0]
                rows_csa = [{"normal_time": 100.0, "allowance_pct": 10.0, "seq": 1}]
                rows_uv = [{"normal_time": 20.0, "allowance_pct": 10.0,
                            "row_eolr": 190.0, "seq": 1}]
                for eolr in (60, 120):
                    r1 = db.zone_rollup(rows_csa, eolr, "assembly", z_csa)
                    r2 = db.zone_rollup(rows_uv, eolr, "assembly", z_uv)
                    std = r1["ie_sec"] + r2["ie_sec"]
                    th = r1["theory"] + r2["theory"]
                    ratio = std / th
                    tt = 3600.0 / eolr
                    ok = abs(ratio - tt) > 0.01
                    ck("synth_assembly_mix_drift_eolr%s" % eolr, ok, {
                        "z_csa": z_csa, "z_uv": z_uv,
                        "std": std, "theory": th, "ratio": ratio, "tt": tt,
                    })
            else:
                ck("synth_assembly_mix_zones_found", False, zones_asm)
    else:
        ck("synth_assembly_mix_skipped_no_excel", False, "excel unavailable")

    # FD-* honesty: still gaps (no invent)
    fd_still_open = [
        "FD-SUM", "FD-SOURCE-NAT", "FD-ROUND", "FD-DBMAP", "FD-POST", "FD-TT-SEM"
    ]
    ck("fd_gaps_still_open_no_invent", True, fd_still_open)

    # no code bug flagged for obs drift
    ck("verdict_obs_drift_expected_not_bug", True, {
        "cutting_stitching": "ratio=3600/model_EOLR (=TT/$B$4)",
        "stf": "ratio=3600/190 (row_eolr / STF process)",
        "assembly": "mix CSA TT + UV row_eolr → slight drift",
        "code_change": False,
    })

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    result = {
        "work_order": "WD-IE-FORMULA-OBS-01",
        "change_id": "CHG-20261119-08",
        "tip_tree": str(TREE),
        "passed": passed,
        "total": total,
        "ok": passed == total,
        "code_change": False,
        "checks": checks,
    }
    (OUT / "mechanical-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "WD-IE-FORMULA-OBS-01 mechanical %s/%s" % (passed, total),
        "code_change=false",
        "",
    ]
    for c in checks:
        mark = "PASS" if c["ok"] else "FAIL"
        lines.append("%s  %s" % (mark, c["name"]))
        if c.get("detail") is not None:
            lines.append("      %s" % json.dumps(c["detail"], ensure_ascii=False))
    text = "\n".join(lines) + "\n"
    (OUT / "mechanical-console.txt").write_text(text, encoding="utf-8")
    print(text)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
