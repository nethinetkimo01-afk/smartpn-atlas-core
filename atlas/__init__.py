"""
SmartPN Atlas — first-knife package (logic shell) + K2 composite pricing.

Formal SaaS instance = none yet. This package carries KEEP page jobs,
37 Demo form-labels, #102 field×account allowlist (+ 欄位資料夾 UX),
find-same / find-similar judgment, and composite pricing / LT / Requests
locked rules. No invented HTTP endpoints, ports, URLs, or match scores.
"""

from atlas.composite_pricing import (
    CompositeMaterial,
    FinishedProductIdentity,
    build_composite,
    carry_actual_into_requests,
)
from atlas.fields import DEMO_FORM_LABELS, field_count
from atlas.find_match import MatchKind, classify_match
from atlas.page_jobs import KEEP_PAGE_JOBS, page_job_count
from atlas.share_allowlist import (
    DEMO_FIELD_FOLDERS,
    FieldFolder,
    GrantTarget,
    ProtectionModelFailed,
    ShareAllowlist,
    assert_adapter_only,
    share_request,
)

__all__ = [
    "DEMO_FORM_LABELS",
    "field_count",
    "KEEP_PAGE_JOBS",
    "page_job_count",
    "ShareAllowlist",
    "share_request",
    "ProtectionModelFailed",
    "assert_adapter_only",
    "FieldFolder",
    "GrantTarget",
    "DEMO_FIELD_FOLDERS",
    "MatchKind",
    "classify_match",
    "CompositeMaterial",
    "FinishedProductIdentity",
    "build_composite",
    "carry_actual_into_requests",
]

__version__ = "0.2.0-k2-composite-pricing"
