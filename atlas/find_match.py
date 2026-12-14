"""
Find-same / find-similar judgment (Jim plain cut 2026-12-14).

  - 欄位跟內容都一樣＝找同 (identical)
  - 部分不同＝找相似 (similar)

HARD: do NOT invent scores, weights, thresholds, or product codes.
Brand Demo Identical/Alternative evidence = DIRTY companion only (not algorithm).
Physical-property match rule name = CLEAN B #2; formula = 【規格缺】.
"""

from __future__ import annotations

from enum import Enum
from typing import Mapping, Optional, Set


class MatchKind(str, Enum):
    """Categorical judgment only — not a scored ranking."""

    IDENTICAL = "identical"  # 找同 · 全同
    SIMILAR = "similar"  # 找相似 · 部分不同
    UNRELATED = "unrelated"  # no overlapping equal field · formal name still park


def _normalize(row: Mapping[str, object], keys: Optional[Set[str]]) -> dict:
    if keys is None:
        return dict(row)
    return {k: row[k] for k in keys if k in row}


def classify_match(
    left: Mapping[str, object],
    right: Mapping[str, object],
    *,
    compare_keys: Optional[Set[str]] = None,
) -> MatchKind:
    """
    Compare two material property maps.

    If compare_keys is given, only those keys participate (caller chooses which
    Demo labels / sim keys to include — no invented weight table).

    identical: same key set (within scope) and every value equal
    similar: not identical, but at least one key present on both with equal value,
             AND at least one difference (missing key or unequal value)
    unrelated: no key with equal value on both sides
    """
    a = _normalize(left, compare_keys)
    b = _normalize(right, compare_keys)

    keys_a = set(a)
    keys_b = set(b)
    shared = keys_a & keys_b

    equal_shared = {k for k in shared if a[k] == b[k]}
    unequal_shared = shared - equal_shared
    only_a = keys_a - keys_b
    only_b = keys_b - keys_a

    if keys_a == keys_b and not unequal_shared and keys_a:
        return MatchKind.IDENTICAL

    # Empty both → treat as identical empty maps (edge); empty vs non-empty → unrelated
    if not keys_a and not keys_b:
        return MatchKind.IDENTICAL

    if equal_shared and (unequal_shared or only_a or only_b):
        return MatchKind.SIMILAR

    # Same keys all unequal, or disjoint keys with no equal overlap
    if equal_shared and not unequal_shared and not only_a and not only_b:
        # Defensive: should have returned IDENTICAL
        return MatchKind.IDENTICAL

    return MatchKind.UNRELATED


def is_find_same(left: Mapping[str, object], right: Mapping[str, object], **kw) -> bool:
    return classify_match(left, right, **kw) == MatchKind.IDENTICAL


def is_find_similar(left: Mapping[str, object], right: Mapping[str, object], **kw) -> bool:
    return classify_match(left, right, **kw) == MatchKind.SIMILAR
