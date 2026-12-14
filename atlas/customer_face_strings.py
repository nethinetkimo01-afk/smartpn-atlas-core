"""Customer-face shell strings (UX wire · first-viewport · BOSS money language).

HARD:
  - Customer face ≠ Supplier gold (view-* not canonical here)
  - Numbers / money language = 【mock】 · no invent formula / endpoint / price
  - Install = NO · wire ≠ PASS
Cite: customer-ui-ux-cut / customer-ui-ux-wire / first-viewport-wire / KEEP #104
"""

from __future__ import annotations

from typing import Tuple

# Entry / surface separation from Supplier Portal
TITLE = "SmartPN Atlas — 客戶面"
SURFACE = "Customer Face"
ENTRY_FILE = "customer/index.html"
SUPPLIER_TITLE = "SmartPN Atlas — Supplier Portal"  # must NOT be customer title

# First viewport · five-piece budget (cite first-viewport wire)
BRAND = "SmartPN Atlas"
HEADLINE = "少摩擦交換，身分對得上，規則說得清"
SUPPORTING = "本屏＝賣點情境 mock · SaaS 形已鎖 · 可跑實例尚未建"
CTA_PRIMARY = "註冊／進場"
CTA_SECONDARY = "看老闆結果"
VISUAL_PLANE_MARK = "dominant-visual-plane"
MOCK_BANNER = "UI＝【mock】· SaaS＝none yet · Install=NO · ≠正式實例"

# Register mock（步 1 · 短進場殼 · 一步一職）
REGISTER_TITLE = "進場與註冊"
REGISTER_JOB = "組織／供應身分能主張進來；席次計價主張可見"
REGISTER_SPEC_GAP = "【規格缺】auth／email／法律／開戶 API · 禁 invent"
REGISTER_SEATS_NOTE = "席次計價主張可見 · 真價＝【規格缺】"

# BOSS 錢語／結果面（結果先開 · 四柱可切 · 金額【mock】）
BOSS_TITLE = "老闆結果"
BOSS_OPENING = "結果先開"
PILLARS: Tuple[str, ...] = (
    "為何換（Motivation）",
    "身分對齊（Identity）",
    "規則清楚（Governance）",
    "怎麼決定（Decision）",
)
MONEY_BLOCKS: Tuple[str, ...] = (
    "交換摩擦成本【mock】",
    "對齊後可決策額【mock】",
    "規則說清節省【mock】",
)
MONEY_VALUES: Tuple[str, ...] = (
    "【mock】$128k",
    "【mock】$420k",
    "【mock】$36k",
)

# Forbidden as customer canonical (role-page-cite-gate)
FORBIDDEN_SUPPLIER_CANONICAL: Tuple[str, ...] = (
    'id="view-raw"',
    'id="view-secondary"',
    'id="view-company"',
    'id="view-pricing"',
    "SPA-MAT-",
    "SPA-COMP-XXXX",
    "function regenSpn",
)

FIRST_VIEWPORT_CELLS: Tuple[str, ...] = (
    TITLE,
    BRAND,
    HEADLINE,
    SUPPORTING,
    CTA_PRIMARY,
    CTA_SECONDARY,
    VISUAL_PLANE_MARK,
    MOCK_BANNER,
)

BOSS_CELLS: Tuple[str, ...] = (
    BOSS_TITLE,
    BOSS_OPENING,
    *PILLARS,
    *MONEY_BLOCKS,
    *MONEY_VALUES,
)

REGISTER_CELLS: Tuple[str, ...] = (
    REGISTER_TITLE,
    REGISTER_JOB,
    REGISTER_SPEC_GAP,
    REGISTER_SEATS_NOTE,
)


def all_customer_cells() -> Tuple[str, ...]:
    return (*FIRST_VIEWPORT_CELLS, *REGISTER_CELLS, *BOSS_CELLS)
