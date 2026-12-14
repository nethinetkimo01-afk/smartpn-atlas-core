"""
Route skeleton = KEEP page-job keys only.

HARD: endpoint path / port / URL = 【規格缺】 · do NOT invent HTTP paths.
These are internal route keys for wiring page jobs later — not a public API.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

from atlas.page_jobs import KEEP_PAGE_JOBS, PageJob


@dataclass(frozen=True)
class InternalRoute:
    """Internal shell route keyed by page job. Not an HTTP endpoint."""

    route_key: str
    page_job_key: str
    pillar: str  # Identity / Governance / Decision / Motivation / shell / surface
    note: str


# Map KEEP jobs → internal keys. pillar tags follow four pillars where applicable.
_PILLAR_BY_KEY: Dict[str, str] = {
    "journey.register": "Identity",
    "journey.create_material_id": "Identity",
    "journey.permissions": "Governance",
    "journey.find_same": "Decision",
    "journey.exchange_request": "Decision",
    "boss.result": "Motivation",
    "menu.shell": "shell",
    "menu.identity": "Identity",
    "menu.governance": "Governance",
    "menu.decision": "Decision",
    "menu.motivation": "Motivation",
    "surface.device": "surface",
    "surface.menu": "surface",
    "surface.button": "surface",
    "surface.review": "surface",
}


def build_route_skeleton() -> Tuple[InternalRoute, ...]:
    routes = []
    for job in KEEP_PAGE_JOBS:
        routes.append(
            InternalRoute(
                route_key=f"atlas.page.{job.key}",
                page_job_key=job.key,
                pillar=_PILLAR_BY_KEY[job.key],
                note="internal page-job key only · HTTP path/port/URL = 【規格缺】",
            )
        )
    return tuple(routes)


ROUTE_SKELETON: Tuple[InternalRoute, ...] = build_route_skeleton()


def route_for_page_job(page_job_key: str) -> InternalRoute:
    for route in ROUTE_SKELETON:
        if route.page_job_key == page_job_key:
            return route
    raise KeyError(f"no internal route for page job: {page_job_key}")


def resolve_page_job(route_key: str) -> PageJob:
    from atlas.page_jobs import get_page_job

    for route in ROUTE_SKELETON:
        if route.route_key == route_key:
            return get_page_job(route.page_job_key)
    raise KeyError(f"unknown internal route key: {route_key}")
