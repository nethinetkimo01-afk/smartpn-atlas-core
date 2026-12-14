"""
SmartPN Atlas — first-knife package (logic shell).

Formal SaaS instance = none yet. This package carries KEEP page jobs,
37 Demo form-labels, #102 field×account allowlist, and find-same / find-similar
judgment. No invented HTTP endpoints, ports, URLs, or match scores.
"""

from atlas.fields import DEMO_FORM_LABELS, field_count
from atlas.find_match import MatchKind, classify_match
from atlas.page_jobs import KEEP_PAGE_JOBS, page_job_count
from atlas.share_allowlist import (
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
    "MatchKind",
    "classify_match",
]

__version__ = "0.1.0-first-knife"
