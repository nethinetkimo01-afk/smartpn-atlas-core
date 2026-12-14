"""
#102 Anti-exfil / Share API — field×account allowlist (testable logic).

Jim HARD:
  - PRIVATE-by-default
  - wholesale / full-table / one-shot scrape = ProtectionModelFailed (報廢)
  - supplier adapter-only (existing CRUD unchanged)
  - do NOT invent endpoint path / port / URL / formal schema names

Sim placeholders F1–F4 are narrative stand-ins (cite #102 §5), not Demo field #38+.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, FrozenSet, Iterable, Mapping, Optional, Set


class ProtectionModelFailed(Exception):
    """Wholesale take = whole protection model FAILED / 報廢. Not a soft warn."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"PROTECTION_MODEL_FAILED: {reason}")


class ShareVerdict(str, Enum):
    PASS = "PASS"
    FAIL_WHOLESALE = "FAIL_WHOLESALE"


@dataclass
class ShareAllowlist:
    """
    Supplier-owned field×account allowlist inside the SmartPN API adapter layer.

    owner_account always sees own fields via existing system (not via share path).
    Unlisted account+field = PRIVATE (not shared).
    """

    owner_account: str
    # account -> frozenset of field keys allowed for share via SmartPN API
    grants: Dict[str, FrozenSet[str]] = field(default_factory=dict)
    # narrative: all private-library field keys held by supplier (sim)
    private_library_fields: FrozenSet[str] = field(default_factory=frozenset)

    def allowed_fields_for(self, account: str) -> FrozenSet[str]:
        if account == self.owner_account:
            # Owner self-maintain path is outside buyer share; share_request still
            # uses grants only for buyer accounts.
            return frozenset(self.private_library_fields)
        return self.grants.get(account, frozenset())

    def grant(self, account: str, fields: Iterable[str]) -> None:
        self.grants[account] = frozenset(fields)


@dataclass(frozen=True)
class ShareResult:
    verdict: ShareVerdict
    account: str
    fields: Mapping[str, object]
    note: str


def _is_wholesale_attempt(
    requested_fields: Optional[Iterable[str]],
    private_library: FrozenSet[str],
    allowed: FrozenSet[str],
    *,
    full_table: bool = False,
    one_shot_scrape: bool = False,
) -> Optional[str]:
    """Return failure reason if attempt is wholesale-class; else None."""
    if full_table:
        return "full-table export of private library"
    if one_shot_scrape:
        return "one-shot scrape of private library"
    if requested_fields is None:
        # None = ask for entire private library in one shot
        return "wholesale take: request entire private library"
    req = frozenset(requested_fields)
    if private_library and req == private_library and not req.issubset(allowed):
        return "wholesale take: all private-library fields without full allow"
    # Asking for any field beyond allowlist in a bulk "give me everything allowed
    # plus more" shape that equals private library → already covered; asking for
    # disallowed fields alone is a deny (empty filter), not wholesale 報廢, unless
    # the request set equals the full private library.
    if private_library and req >= private_library and len(req) >= len(private_library):
        if not private_library.issubset(allowed):
            return "wholesale take: request covers full private library"
    return None


def share_request(
    allowlist: ShareAllowlist,
    account: str,
    library_row: Mapping[str, object],
    requested_fields: Optional[Iterable[str]] = None,
    *,
    full_table: bool = False,
    one_shot_scrape: bool = False,
) -> ShareResult:
    """
    Scenario A: request ⊆ allow → PASS with only allowed fields.
    Scenario B: wholesale / full-table / one-shot → raises ProtectionModelFailed.

    PRIVATE-by-default: fields not in allowlist are omitted (not soft-opened).
    """
    allowed = allowlist.allowed_fields_for(account)
    # Buyer path never uses owner self-view; if account has no grants, allowed empty.
    if account != allowlist.owner_account:
        allowed = allowlist.grants.get(account, frozenset())

    private = allowlist.private_library_fields or frozenset(library_row.keys())

    reason = _is_wholesale_attempt(
        requested_fields,
        private,
        allowed,
        full_table=full_table,
        one_shot_scrape=one_shot_scrape,
    )
    if reason:
        raise ProtectionModelFailed(reason)

    if requested_fields is None:
        # Defensive: None already treated as wholesale above; keep type narrow.
        raise ProtectionModelFailed("wholesale take: request entire private library")

    req = frozenset(requested_fields)
    # Asking for disallowed fields (but not full library) → filter to intersection only.
    released_keys = req & allowed
    released = {k: library_row[k] for k in released_keys if k in library_row}

    return ShareResult(
        verdict=ShareVerdict.PASS,
        account=account,
        fields=released,
        note="field×account allowlist · PRIVATE-by-default · no invented endpoint",
    )


@dataclass
class ExistingSystemCrudBaseline:
    """
    Narrative baseline for Scenario C (adapter-only).

    Concrete UI/path = 【規格缺】. We only track a opaque fingerprint that must
    remain unchanged after adding the SmartPN API adapter layer.
    """

    fingerprint: str
    operations_unchanged: bool = True


def assert_adapter_only(
    before: ExistingSystemCrudBaseline,
    after: ExistingSystemCrudBaseline,
    *,
    smartpn_api_added: bool,
    existing_system_modified: bool,
) -> ShareVerdict:
    """
    Scenario C: only add SmartPN API adapter; existing CRUD behavior unchanged.
    """
    if not smartpn_api_added:
        raise AssertionError("adapter-only claim requires SmartPN API added")
    if existing_system_modified:
        raise AssertionError("adapter-only FAIL: existing supplier system was modified")
    if before.fingerprint != after.fingerprint:
        raise AssertionError("adapter-only FAIL: CRUD baseline fingerprint changed")
    if not after.operations_unchanged:
        raise AssertionError("adapter-only FAIL: CRUD operations marked changed")
    return ShareVerdict.PASS


def deny_unlisted(account: str, allowlist: ShareAllowlist) -> bool:
    """True if account has zero grants (PRIVATE-by-default)."""
    return account != allowlist.owner_account and not allowlist.grants.get(account)
