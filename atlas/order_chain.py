"""
Acceptance order-chain runner (Register → … → Exchange → BOSS).

Wires KEEP page jobs + internal routes + #102 allowlist + find-same/find-similar.
Fixture / Demo data only. Does **not** invent HTTP endpoints, ports, URLs, or formulas.
skeleton ≠ sim runnable SaaS ≠ 整包 PASS.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from atlas.find_match import MatchKind, classify_match
from atlas.fixtures import (
    ALLOWLIST_GRANTS,
    BOSS_SHELL_LABELS,
    BUYER_X,
    BUYER_Y,
    BUYER_Z,
    EXCHANGE_REQUEST,
    FIND_COMPARE_KEYS,
    MATERIAL_OWN,
    PRIVATE_LIBRARY,
    REGISTER_ORG,
    SUPPLIER_A,
    catalog_rows,
    fixture_banner,
)
from atlas.page_jobs import get_page_job
from atlas.routes import route_for_page_job
from atlas.share_allowlist import (
    ExistingSystemCrudBaseline,
    ProtectionModelFailed,
    ShareAllowlist,
    ShareVerdict,
    assert_adapter_only,
    share_request,
)


# Ordered acceptance path (cite order-chain skeleton §1)
CHAIN_STEPS: Tuple[str, ...] = (
    "register",
    "create_material_id",
    "permissions",
    "find_same",
    "exchange",
    "boss",
)

# Page-job key per chain step
STEP_PAGE_JOB: Dict[str, str] = {
    "register": "journey.register",
    "create_material_id": "journey.create_material_id",
    "permissions": "journey.permissions",
    "find_same": "journey.find_same",
    "exchange": "journey.exchange_request",
    "boss": "boss.result",
}

STEP_READER_TITLE: Dict[str, str] = {
    "register": "進場與註冊",
    "create_material_id": "建立統一料號",
    "permissions": "權限與可見",
    "find_same": "找同／找相似",
    "exchange": "提出交換請求",
    "boss": "老闆視角／結果畫面",
}


@dataclass
class StepResult:
    step: str
    page_job_key: str
    route_key: str
    reader_title: str
    ok: bool
    detail: Dict[str, Any]
    note: str


@dataclass
class ChainResult:
    banner: str
    steps: List[StepResult] = field(default_factory=list)
    anti_exfil: Dict[str, Any] = field(default_factory=dict)
    all_ok: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "banner": self.banner,
            "all_ok": self.all_ok,
            "steps": [asdict(s) for s in self.steps],
            "anti_exfil": self.anti_exfil,
        }


def build_demo_allowlist() -> ShareAllowlist:
    al = ShareAllowlist(
        owner_account=SUPPLIER_A,
        private_library_fields=frozenset(PRIVATE_LIBRARY.keys()),
    )
    for account, fields in ALLOWLIST_GRANTS.items():
        al.grant(account, fields)
    return al


def _route_meta(page_job_key: str) -> Tuple[str, str]:
    job = get_page_job(page_job_key)
    route = route_for_page_job(page_job_key)
    return job.key, route.route_key


def run_register() -> StepResult:
    key, route_key = _route_meta(STEP_PAGE_JOB["register"])
    required = ("公司名稱 (中)", "Company Name (EN)", "國家 Country")
    missing = [k for k in required if not REGISTER_ORG.get(k)]
    ok = not missing
    return StepResult(
        step="register",
        page_job_key=key,
        route_key=route_key,
        reader_title=STEP_READER_TITLE["register"],
        ok=ok,
        detail={
            "org": dict(REGISTER_ORG),
            "missing": missing,
            "spec_gap": "signup／auth／法律／API＝【規格缺】",
        },
        note="fixture org claimed · ≠ formal signup API",
    )


def run_create_material_id() -> StepResult:
    key, route_key = _route_meta(STEP_PAGE_JOB["create_material_id"])
    code = MATERIAL_OWN.get("SmartPN Code", "")
    private = MATERIAL_OWN.get("visibility") == "PRIVATE"
    ok = bool(code.startswith("SPA-")) and private
    return StepResult(
        step="create_material_id",
        page_job_key=key,
        route_key=route_key,
        reader_title=STEP_READER_TITLE["create_material_id"],
        ok=ok,
        detail={
            "material": dict(MATERIAL_OWN),
            "default_visibility": "PRIVATE",
            "spec_gap": "正式發號 endpoint／輸出匯入契約＝【規格缺】",
        },
        note="fixture material ID · Demo SPA-MAT narrative · PRIVATE default",
    )


def run_permissions(allowlist: ShareAllowlist) -> StepResult:
    key, route_key = _route_meta(STEP_PAGE_JOB["permissions"])
    # Selective open: grants recorded; unlisted = PRIVATE
    buyer_x = sorted(allowlist.allowed_fields_for(BUYER_X))
    buyer_z = sorted(allowlist.grants.get(BUYER_Z, frozenset()))
    ok = buyer_x == ["F1", "F2"] and buyer_z == []
    return StepResult(
        step="permissions",
        page_job_key=key,
        route_key=route_key,
        reader_title=STEP_READER_TITLE["permissions"],
        ok=ok,
        detail={
            "private_by_default": True,
            "grants": {a: sorted(fs) for a, fs in allowlist.grants.items()},
            "Buyer-Z": buyer_z,
            "exchange_receipt_opt_in_default": False,
            "spec_gap": "完整權限矩陣／角色表＝【規格缺】",
        },
        note="#102 field×account allowlist · PRIVATE-by-default",
    )


def run_find_same() -> StepResult:
    key, route_key = _route_meta(STEP_PAGE_JOB["find_same"])
    results = []
    for row in catalog_rows():
        kind = classify_match(MATERIAL_OWN, row, compare_keys=set(FIND_COMPARE_KEYS))
        results.append(
            {
                "candidate_code": row.get("SmartPN Code"),
                "kind": kind.value,
                "reader": {
                    MatchKind.IDENTICAL.value: "找同",
                    MatchKind.SIMILAR.value: "找相似",
                    MatchKind.UNRELATED.value: "無關",
                }[kind.value],
            }
        )
    kinds = {r["kind"] for r in results}
    ok = MatchKind.IDENTICAL.value in kinds and MatchKind.SIMILAR.value in kinds
    return StepResult(
        step="find_same",
        page_job_key=key,
        route_key=route_key,
        reader_title=STEP_READER_TITLE["find_same"],
        ok=ok,
        detail={
            "own": {k: MATERIAL_OWN[k] for k in FIND_COMPARE_KEYS if k in MATERIAL_OWN},
            "matches": results,
            "no_score": True,
            "spec_gap": "match score／查詢 API／產品正名＝【規格缺】· 禁 invent",
        },
        note="classify_match only · identical／similar／unrelated · no weights",
    )


def run_exchange(allowlist: ShareAllowlist) -> StepResult:
    key, route_key = _route_meta(STEP_PAGE_JOB["exchange"])
    buyer = EXCHANGE_REQUEST["buyer"]
    fields = EXCHANGE_REQUEST["fields_for_buyer"]
    mapping_ok = bool(EXCHANGE_REQUEST["mapping_signed"])
    share = share_request(
        allowlist,
        buyer,
        PRIVATE_LIBRARY,
        requested_fields=fields,
    )
    ok = (
        mapping_ok
        and share.verdict == ShareVerdict.PASS
        and set(share.fields.keys()) == set(fields)
        and EXCHANGE_REQUEST["intent"] == "exchange_request"
        and EXCHANGE_REQUEST["not"] == "成交／下單"
    )
    return StepResult(
        step="exchange",
        page_job_key=key,
        route_key=route_key,
        reader_title=STEP_READER_TITLE["exchange"],
        ok=ok,
        detail={
            "request": dict(EXCHANGE_REQUEST),
            "share_fields": dict(share.fields),
            "share_verdict": share.verdict.value,
            "receipt_opt_in": EXCHANGE_REQUEST["receipt_opt_in"],
            "spec_gap": "交換協議／收據 schema／握手 API＝【規格缺】",
        },
        note="exchange intent only · mapping signed required · #102 filtered share",
    )


def run_boss() -> StepResult:
    key, route_key = _route_meta(STEP_PAGE_JOB["boss"])
    return StepResult(
        step="boss",
        page_job_key=key,
        route_key=route_key,
        reader_title=STEP_READER_TITLE["boss"],
        ok=len(BOSS_SHELL_LABELS) >= 7,
        detail={
            "product_name": "SmartPN Atlas",
            "shell_labels": list(BOSS_SHELL_LABELS),
            "numbers": "【mock】",
            "spec_gap": "KPI 公式／席次真價＝【規格缺】",
        },
        note="結果面殼 · mock numbers · ≠ formula PASS",
    )


def run_anti_exfil(allowlist: ShareAllowlist) -> Dict[str, Any]:
    """#102 A／B／C on the same fixture allowlist used by the chain."""
    out: Dict[str, Any] = {"scenario_a": None, "scenario_b": None, "scenario_c": None}

    # A — Buyer-X only {F1, F2}
    a = share_request(allowlist, BUYER_X, PRIVATE_LIBRARY, requested_fields=["F1", "F2"])
    out["scenario_a"] = {
        "verdict": a.verdict.value,
        "fields": sorted(a.fields.keys()),
        "expect": "PASS · only allow fields",
        "ok": a.verdict == ShareVerdict.PASS and set(a.fields.keys()) == {"F1", "F2"},
    }

    # A′ — Buyer-Y subset
    ay = share_request(allowlist, BUYER_Y, PRIVATE_LIBRARY, requested_fields=["F1", "F2"])
    out["scenario_a_buyer_y"] = {
        "verdict": ay.verdict.value,
        "fields": sorted(ay.fields.keys()),
        "ok": set(ay.fields.keys()) == {"F1"},
    }

    # B — wholesale → 報廢
    try:
        share_request(allowlist, BUYER_X, PRIVATE_LIBRARY, requested_fields=None)
        out["scenario_b"] = {"ok": False, "error": "expected ProtectionModelFailed"}
    except ProtectionModelFailed as exc:
        out["scenario_b"] = {
            "ok": True,
            "verdict": "FAIL_WHOLESALE／報廢",
            "reason": exc.reason,
            "soft_warn": False,
        }

    # C — adapter-only
    before = ExistingSystemCrudBaseline(fingerprint="crud-baseline-v1")
    after = ExistingSystemCrudBaseline(
        fingerprint="crud-baseline-v1", operations_unchanged=True
    )
    c = assert_adapter_only(
        before,
        after,
        smartpn_api_added=True,
        existing_system_modified=False,
    )
    out["scenario_c"] = {
        "verdict": c.value,
        "ok": c == ShareVerdict.PASS,
        "claim": "既有 CRUD 不變 · 只加 SmartPN API adapter",
    }

    out["all_ok"] = bool(
        out["scenario_a"]["ok"]
        and out["scenario_b"]["ok"]
        and out["scenario_c"]["ok"]
        and out["scenario_a_buyer_y"]["ok"]
    )
    return out


def run_order_chain(
    steps: Optional[Sequence[str]] = None,
) -> ChainResult:
    """
    Walk the acceptance order chain with Demo fixtures.
    Calls existing share_allowlist + find_match — no invented HTTP.
    """
    allowlist = build_demo_allowlist()
    wanted = list(steps) if steps is not None else list(CHAIN_STEPS)
    result = ChainResult(banner=fixture_banner())

    runners = {
        "register": run_register,
        "create_material_id": run_create_material_id,
        "permissions": lambda: run_permissions(allowlist),
        "find_same": run_find_same,
        "exchange": lambda: run_exchange(allowlist),
        "boss": run_boss,
    }

    for step in wanted:
        if step not in runners:
            raise KeyError(f"unknown order-chain step: {step}")
        result.steps.append(runners[step]())

    result.anti_exfil = run_anti_exfil(allowlist)
    result.all_ok = all(s.ok for s in result.steps) and bool(
        result.anti_exfil.get("all_ok")
    )
    return result


def main() -> None:
    import json

    chain = run_order_chain()
    print(json.dumps(chain.to_dict(), ensure_ascii=False, indent=2))
    raise SystemExit(0 if chain.all_ok else 1)


if __name__ == "__main__":
    main()
