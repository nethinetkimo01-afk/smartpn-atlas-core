"""
Bake order-chain + KEEP page-job data into shell/chain_state.json.

Run from repo root:
  python3 -m atlas.shell.build_shell_data

No HTTP product endpoint invented — this only writes a static JSON file
consumed by the clickable page-job mock (hash routes).
"""

from __future__ import annotations

import json
from pathlib import Path

from atlas.order_chain import (
    CHAIN_STEPS,
    STEP_PAGE_JOB,
    STEP_READER_TITLE,
    run_order_chain,
)
from atlas.page_jobs import KEEP_PAGE_JOBS
from atlas.routes import ROUTE_SKELETON, route_for_page_job


HERE = Path(__file__).resolve().parent


def build_payload() -> dict:
    chain = run_order_chain()
    pages = []
    for job in KEEP_PAGE_JOBS:
        route = route_for_page_job(job.key)
        pages.append(
            {
                "key": job.key,
                "job_plain": job.job_plain,
                "coverage": job.coverage.value,
                "cite": job.cite,
                "group": job.group,
                "route_key": route.route_key,
                "pillar": route.pillar,
                "chain_step": next(
                    (s for s, pj in STEP_PAGE_JOB.items() if pj == job.key), None
                ),
            }
        )
    return {
        "product": "SmartPN Atlas",
        "knife": "hub-acceptance-supplier-gold-shell",
        "hard": {
            "install": "NO",
            "invent_http": False,
            "ui_column_order_change": False,
            "section_6_intent": "建碼＝對齊 Supplier 金樣 view-raw／view-secondary（§6.2）· 禁客人旅程亂殼",
            "private_by_default": True,
            "f6_f7": "park",
            "surface": "Supplier Portal",
            "create_id_role": "supplier",
        },
        "routes_note": "hash = internal route_key only · ≠ HTTP path／port／URL",
        "chain_steps": [
            {
                "step": s,
                "reader_title": STEP_READER_TITLE[s],
                "page_job_key": STEP_PAGE_JOB[s],
                "route_key": route_for_page_job(STEP_PAGE_JOB[s]).route_key,
            }
            for s in CHAIN_STEPS
        ],
        "pages": pages,
        "route_skeleton": [
            {
                "route_key": r.route_key,
                "page_job_key": r.page_job_key,
                "pillar": r.pillar,
                "note": r.note,
            }
            for r in ROUTE_SKELETON
        ],
        "chain_run": chain.to_dict(),
    }


def main() -> None:
    payload = build_payload()
    out = HERE / "chain_state.json"
    out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {out} · chain all_ok={payload['chain_run']['all_ok']}")


if __name__ == "__main__":
    main()
