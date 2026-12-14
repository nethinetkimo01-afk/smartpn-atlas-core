"""
Demo / sim fixtures for the order-chain page-job shell.

All IDs and field sets are **模擬用** (cite #102 plain-sim / order-chain skeleton).
Not formal schema. Not invented product endpoints.
Supplier Demo labels (#1–#37) are cited as display anchors only.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Tuple

# --- #102 plain-sim accounts / field sets (模擬用) ---
SUPPLIER_A = "Supplier-A"
BUYER_X = "Buyer-X"
BUYER_Y = "Buyer-Y"
BUYER_Z = "Buyer-Z"

PRIVATE_LIBRARY: Dict[str, str] = {
    "F1": "discoverable-narrative",
    "F2": "authorized-physical-narrative",
    "F3": "sensitive-commercial",
    "F4": "core-private",
}

# Allowlist grants (cite share-allowlist-plain-sim §2)
ALLOWLIST_GRANTS: Dict[str, Tuple[str, ...]] = {
    BUYER_X: ("F1", "F2"),
    BUYER_Y: ("F1",),
    # Buyer-Z: none → PRIVATE-by-default
}

# --- Order-chain journey fixtures (cite acceptance-order-chain-skeleton) ---

# Step 1 Register — Demo labels #1–#6 (基本資料) as display anchors
REGISTER_ORG: Dict[str, str] = {
    "公司名稱 (中)": "模擬供應商甲",
    "Company Name (EN)": "Sim Supplier A",
    "國家 Country": "TW",
    "DUNS": "模擬用-DUNS",
    "地址 Address": "模擬用地址",
    "簡介 Description": "Atlas order-chain fixture · 模擬用",
}

# Step 2 Create material ID — physical props from Demo #18–#21 + #33–#35
# SmartPN Code format narrative from Demo regenSpn / SPA-COMP (cite #85) — fixture value only
MATERIAL_OWN: Dict[str, str] = {
    "SmartPN Code": "SPA-MAT-SIM01",
    "產品名稱 Name": "RPET Mesh",
    "分類 Category": "Knit",
    "成分 Composition": "RPET",
    "版本 Version": "1",
    "顏色 Color": "Black",
    "幅寬 Width": "150",
    "重量 Weight": "200",
    "visibility": "PRIVATE",  # new materials default PRIVATE
}

# Candidate catalog for Find-Same (fixture rows · 模擬用)
MATERIAL_IDENTICAL: Dict[str, str] = {
    "SmartPN Code": "SPA-MAT-SIM02",
    "產品名稱 Name": "RPET Mesh",
    "分類 Category": "Knit",
    "成分 Composition": "RPET",
    "版本 Version": "1",
    "顏色 Color": "Black",
    "幅寬 Width": "150",
    "重量 Weight": "200",
}

MATERIAL_SIMILAR: Dict[str, str] = {
    "SmartPN Code": "SPA-MAT-SIM03",
    "產品名稱 Name": "RPET Mesh",
    "分類 Category": "Knit",
    "成分 Composition": "RPET",
    "版本 Version": "1",
    "顏色 Color": "Black",
    "幅寬 Width": "150",
    "重量 Weight": "180",  # partial different → 找相似
}

MATERIAL_UNRELATED: Dict[str, str] = {
    "SmartPN Code": "SPA-MAT-SIM99",
    "產品名稱 Name": "Cotton Twill",
    "分類 Category": "Woven",
    "成分 Composition": "Cotton",
    "版本 Version": "3",
    "顏色 Color": "White",
    "幅寬 Width": "160",
    "重量 Weight": "240",
}

# Keys used for find-same / find-similar (物性 · no Price — CLEAN B #4)
FIND_COMPARE_KEYS = frozenset(
    {"產品名稱 Name", "分類 Category", "成分 Composition", "版本 Version", "顏色 Color", "幅寬 Width", "重量 Weight"}
)

# Step 5 Exchange request — narrative fixture (≠成交／下單)
EXCHANGE_REQUEST: Dict[str, Any] = {
    "intent": "exchange_request",
    "not": "成交／下單",
    "mapping_signed": True,  # unsigned batches must not participate
    "receipt_opt_in": False,  # OPT-IN default off
    "fields_for_buyer": list(ALLOWLIST_GRANTS[BUYER_X]),
    "buyer": BUYER_X,
}

# BOSS-VIEW mock KPI shell names only (cite #85 view-bi · numbers = 【mock】)
BOSS_SHELL_LABELS: Tuple[str, ...] = (
    "總營業額【mock】",
    "產品銷售佔比【mock】",
    "各公司營收佔比【mock】",
    "現金流明細【mock】",
    "應收帳款帳齡【mock】",
    "客戶集中度（前三大）【mock】",
    "報價成交率【mock】",
)


def catalog_rows() -> List[Mapping[str, str]]:
    return [MATERIAL_IDENTICAL, MATERIAL_SIMILAR, MATERIAL_UNRELATED]


def fixture_banner() -> str:
    return (
        "fixture＝模擬用 · ≠正式 schema · ≠ HTTP endpoint · "
        "Install=NO · PRIVATE-by-default · #102 wholesale＝報廢"
    )
