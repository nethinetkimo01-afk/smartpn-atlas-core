"""
#102 Anti-exfil / Share API — field×account allowlist (testable logic).

Jim HARD:
  - PRIVATE-by-default
  - wholesale / full-table / one-shot scrape = ProtectionModelFailed (報廢)
  - supplier adapter-only (existing CRUD unchanged)
  - do NOT invent endpoint path / port / URL / formal schema names

Sim placeholders F1–F4 are narrative stand-ins (cite #102 §5), not Demo field #38+.

Field folders (欄位資料夾) — REQUIRED for permission UX (cite menu-map /
drive extract §2.4 / gold-align):
  「資料夾 → 勾選欄位 → 授權給（公司 · 單位 · 帳號）」
  「授權以「資料夾」為單位，授權對象 = 公司 + 單位 + 個人帳號。」
  「新增欄位資料夾」
Authorize by folder (folder → fields → account), not field-by-field only.
Demo folder evidence (permissions-wire): 財務資料夾 Financial #7–11 ·
關務資料夾 Customs #12–15. No invented formal API schema names.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, FrozenSet, Iterable, Mapping, Optional, Set, Tuple


class ProtectionModelFailed(Exception):
    """Wholesale take = whole protection model FAILED / 報廢. Not a soft warn."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"PROTECTION_MODEL_FAILED: {reason}")


class ShareVerdict(str, Enum):
    PASS = "PASS"
    FAIL_WHOLESALE = "FAIL_WHOLESALE"


@dataclass(frozen=True)
class FieldFolder:
    """
    欄位資料夾 — permission UX unit (REQUIRED).

    label_cite = Demo / extract wording only · folder_key = internal narrative
    key (not a formal API schema name).
    """

    folder_key: str
    label_cite: str
    field_keys: FrozenSet[str]


@dataclass(frozen=True)
class GrantTarget:
    """
    授權對象 = 公司 + 單位 + 個人帳號 (cite extract §2.4 / menu-map).

    Not a formal API schema — narrative carry for folder grant UX.
    Share resolution still keys by account (field×account #102).
    """

    company: str
    unit: str
    account: str


# Demo evidence folders (permissions-wire §3.3) — cite only, ≠ native schema PASS
DEMO_FIELD_FOLDERS: Tuple[FieldFolder, ...] = (
    FieldFolder(
        folder_key="financial",
        label_cite="財務資料夾 Financial",
        field_keys=frozenset({"#7", "#8", "#9", "#10", "#11"}),
    ),
    FieldFolder(
        folder_key="customs",
        label_cite="關務資料夾 Customs",
        field_keys=frozenset({"#12", "#13", "#14", "#15"}),
    ),
)


@dataclass
class ShareAllowlist:
    """
    Supplier-owned field×account allowlist inside the SmartPN API adapter layer.

    owner_account always sees own fields via existing system (not via share path).
    Unlisted account+field = PRIVATE (not shared).

    Permission UX: folders are REQUIRED — grant_folder expands folder→fields→account.
    Direct grant(fields) remains for #102 A/B/C field×account sim; production UX
    path is folder-based (cite extract).
    """

    owner_account: str
    # account -> frozenset of field keys allowed for share via SmartPN API
    grants: Dict[str, FrozenSet[str]] = field(default_factory=dict)
    # narrative: all private-library field keys held by supplier (sim)
    private_library_fields: FrozenSet[str] = field(default_factory=frozenset)
    # folder_key -> FieldFolder
    folders: Dict[str, FieldFolder] = field(default_factory=dict)
    # account -> frozenset of folder_keys granted (UX unit)
    folder_grants: Dict[str, FrozenSet[str]] = field(default_factory=dict)

    def define_folder(self, folder: FieldFolder) -> None:
        """Register a 欄位資料夾 (e.g. after 「新增欄位資料夾」)."""
        self.folders[folder.folder_key] = folder

    def allowed_fields_for(self, account: str) -> FrozenSet[str]:
        if account == self.owner_account:
            # Owner self-maintain path is outside buyer share; share_request still
            # uses grants only for buyer accounts.
            return frozenset(self.private_library_fields)
        return self.grants.get(account, frozenset()) | self._fields_from_folders(
            account
        )

    def _fields_from_folders(self, account: str) -> FrozenSet[str]:
        keys: Set[str] = set()
        for folder_key in self.folder_grants.get(account, frozenset()):
            folder = self.folders.get(folder_key)
            if folder is not None:
                keys |= set(folder.field_keys)
        return frozenset(keys)

    def grant(self, account: str, fields: Iterable[str]) -> None:
        """Direct field×account grant (#102 A/B/C sim). UX prefers grant_folder."""
        self.grants[account] = frozenset(fields)

    def grant_folder(self, target: GrantTarget, folder_key: str) -> None:
        """
        Authorize by folder (REQUIRED permission UX).

        Expands folder → fields → account into the allowlist.
        Target = 公司 + 單位 + 個人帳號 (cite extract); share keys by account.
        """
        if folder_key not in self.folders:
            raise KeyError(
                f"unknown field folder (define_folder first): {folder_key}"
            )
        account = target.account
        prev = self.folder_grants.get(account, frozenset())
        self.folder_grants[account] = prev | frozenset({folder_key})
        # Materialize into field grants so share_request / Scenario A stay unified
        expanded = self.grants.get(account, frozenset()) | self.folders[
            folder_key
        ].field_keys
        self.grants[account] = frozenset(expanded)

    def revoke_folder(self, target: GrantTarget, folder_key: str) -> None:
        """Revoke one folder grant (cite menu-map Revoke). Recompute field grants."""
        account = target.account
        prev = self.folder_grants.get(account, frozenset())
        self.folder_grants[account] = prev - frozenset({folder_key})
        # Rebuild field grants from remaining folders only (drop direct-only? keep
        # intersection: remove this folder's fields unless still covered).
        remaining_folder_fields = self._fields_from_folders(account)
        # Fields that were only from this folder drop; keep fields still in other
        # folders. Direct grant() fields that are not in any remaining folder and
        # not in the revoked folder's exclusive set are ambiguous — for UX path
        # we treat grants as folder-derived after folder revoke of that key:
        revoked_fields = self.folders.get(
            folder_key, FieldFolder(folder_key, "", frozenset())
        ).field_keys
        kept_direct = self.grants.get(account, frozenset()) - revoked_fields
        self.grants[account] = frozenset(kept_direct | remaining_folder_fields)

    def permission_ux_requires_folder(self) -> bool:
        """Hard product UX rule: 欄位資料夾 required for permission authorize path."""
        return True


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
    # Buyers: field grants ∪ folder→fields (欄位資料夾 UX REQUIRED).
    # Owner: allowed_fields_for returns private library (self path · not buyer share).
    if account != allowlist.owner_account:
        allowed = allowlist.allowed_fields_for(account)
    else:
        allowed = frozenset(allowlist.private_library_fields)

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
